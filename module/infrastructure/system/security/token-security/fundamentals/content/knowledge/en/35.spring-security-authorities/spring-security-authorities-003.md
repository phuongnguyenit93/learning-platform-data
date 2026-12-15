# The ROLE_ Prefix and Differences from Scope

In **Spring Security**, an authenticated principal can hold a list of **`GrantedAuthority`** instances. Common values include **`ROLE_ADMIN`**, **`ROLE_USER`**, **`SCOPE_orders:read`**, or **`SCOPE_profile`**. Although Spring represents all of them as **authority strings**, they **do not carry the same meaning**:

- **`ROLE_`** is the **role prefix convention** in Spring Security. For example, `hasRole("ADMIN")` typically checks the **`ROLE_ADMIN`** authority.
- **`SCOPE_`** is the **default prefix** added by several Spring Security OAuth2 Resource Server converters to **OAuth access-token scopes**. For example, an access token with `scope=orders:read` can be converted into the **`SCOPE_orders:read`** authority.
- **OAuth scope** is the scope of permissions granted by the Authorization Server (AS) to a **client/access token** per an OAuth grant; a scope is **not a user role** and does not inherently grant the user access to every record.
- **Authority** is how Spring Security places verified permission evidence into **`Authentication`** for URL, method, or object authorization checks.

The lesson **"The ROLE_ Prefix and Differences from Scope"** belongs to the **Spring Security authorities** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects to trust models/token lifecycles, JWT and opaque tokens, access/refresh/ID tokens, claims, scopes, audiences, OAuth 2.0/OIDC, token issuance, verification, storage, and revocation, as well as defending against stolen or replayed tokens.

> **Quick reminder:** `hasRole("ADMIN")` looks by default for **`ROLE_ADMIN`**, whereas `hasAuthority("SCOPE_orders:read")` matches **the exact authority string**. **Never** turn `SCOPE_orders:read` into `ROLE_ADMIN`, **never** substitute `ROLE_ADMIN` for checking a JWT's `aud`/`iss`/`exp`, and **never** take roles from a client-set header.

## 1. Four Layers: Token → Identity → Authorities → Authorization

A Spring Security API acting as an OAuth 2.0 Resource Server typically follows these steps:

~~~mermaid
flowchart TD
    A["HTTP request + Bearer access token"] --> B["Authentication filter / provider"]
    B --> C{"JWT verify or opaque introspection?"}
    C -->|"Invalid / missing"| D["401 + Bearer challenge"]
    C -->|"Trusted access token"| E["Verify issuer, audience, type, time, sender binding"]
    E -->|"Wrong"| D
    E -->|"Right"| F["JwtAuthenticationConverter / trusted mapping"]
    F --> G["GrantedAuthority: SCOPE_orders:read, ROLE_SUPPORT ..."]
    G --> H{"Route/method checks?"}
    H -->|"Missing scope/authority"| I["403 Forbidden"]
    H -->|"Pass"| J{"Tenant + object-level policy?"}
    J -->|"No"| K["403 or 404 per privacy policy"]
    J -->|"Yes"| L["Business operation"]
~~~

**Order matters:** Spring must never use a `ROLE_ADMIN` value taken from an **unverified** JWT to make permission decisions. A token with a valid signature yet the **wrong audience** is still not an access token accepted by the current Resource Server.

### Distinguishing Three Questions

| Layer | Question | Example |
|---|---|---|
| **Authentication / token validation** | Is this credential valid for the **Orders API**? | `iss`, `aud`, `typ`, `exp`, signature, or `active:true` |
| **Authority mapping** | Which scopes/roles does the trusted credential carry per **contract**? | `orders:read` → `SCOPE_orders:read`; app role `ADMIN` → `ROLE_ADMIN` if mapping is approved |
| **Authorization** | Is this request permitted to act on this specific object? | `hasAuthority`, `hasRole`, tenant/owner, ABAC, transaction rules |

An API can **succeed at authentication** yet **deny authorization**. That is why **401** typically appears for invalid tokens and **403** appears for valid tokens lacking permissions.

## 2. What Is `GrantedAuthority`?

In Spring Security, `GrantedAuthority` is an interface representing a permission/authority attached to `Authentication`. A common implementation is `SimpleGrantedAuthority`, holding an **authority string**.

~~~java
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public final class AuthorityStringsDemo {
    public static void main(String[] args) {
        List<GrantedAuthority> authorities = List.of(
                new SimpleGrantedAuthority("ROLE_ADMIN"),
                new SimpleGrantedAuthority("SCOPE_orders:read"),
                new SimpleGrantedAuthority("orders:export")
        );

        for (GrantedAuthority authority : authorities) {
            System.out.println(authority.getAuthority());
        }
        // ROLE_ADMIN
        // SCOPE_orders:read
        // orders:export
    }

    private AuthorityStringsDemo() {}
}
~~~

**Spring does not verify the provenance of a `SimpleGrantedAuthority` from its string alone.** You can instantiate `new SimpleGrantedAuthority("ROLE_ADMIN")` in Java, yet doing so **does not prove the user is actually an admin**; evidence must come from **`UserDetailsService`**, internal identity policies, or **verified AS claims authorized for mapping**.

`Authentication.getAuthorities()` returns the authorities the system uses for permission checks. Never assume **every string is a role**, or **every `SCOPE_`-prefixed authority was definitely granted via OAuth** if an application converter constructed that string from an untrusted source.

## 3. `ROLE_` Is a Spring Convention, Not a Standard OAuth Claim

Under the default convention of many Spring Security mechanisms:

~~~text
Spring expression: hasRole("ADMIN")
                ↓ prepends default role prefix
GrantedAuthority required: "ROLE_ADMIN"

Spring expression: hasRole("USER")
                ↓
GrantedAuthority required: "ROLE_USER"
~~~

**`ROLE_` is not a mandatory keyword in RFC 6749, RFC 9068, or OIDC Core**. It is an **authority naming convention** used by Spring security expressions and certain authorization managers.

Example:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public final class RoleAuthorityDemo {
    public static void main(String[] args) {
        var admin = new SimpleGrantedAuthority("ROLE_ADMIN");
        var support = new SimpleGrantedAuthority("ROLE_SUPPORT");
        System.out.println(admin.getAuthority());
        System.out.println(support.getAuthority());
    }

    private RoleAuthorityDemo() {}
}
~~~

Prefixes like `ROLE_` and `SCOPE_` **are not cryptographic proof**, and Spring **does not automatically link** them to database role tables or AS policies. **Naming conventions are effective only when backed by a trusted authority-issuance source and consistent mapping rules.**

### When Can the Prefix Change?

Spring supports settings that change the **default role prefix** (e.g., `GrantedAuthorityDefaults` where applicable). However, behavior can **vary by API**:

- Some method expressions process the role prefix through an expression handler.
- `AuthorityAuthorizationManager.hasRole` prepends `ROLE_` by default and validates arguments.
- Some applications define **custom authorization managers**/role hierarchies.

**Never drop `ROLE_` or change the app-wide prefix merely to "fix `hasRole` not working."** Any change must be tested across **request rules, method security, hierarchies, custom annotations, and library versions**. In most projects, **keeping the default convention and mapping data properly** is far easier to audit.

## 4. How Does `hasRole` Differ from `hasAuthority`?

**`hasRole("ADMIN")`** is a convenient way to check a **role authority** using the default role prefix. **`hasAuthority("ROLE_ADMIN")`** compares the **exact, unmodified string**. Similarly, `hasAuthority("SCOPE_orders:read")` checks the exact scope authority.

| Present Authorities | Check | Default Result | Why? |
|---|---|---|---|
| `ROLE_ADMIN` | `hasRole("ADMIN")` | **True** | Expects `ROLE_ADMIN` |
| `ROLE_ADMIN` | `hasAuthority("ROLE_ADMIN")` | **True** | Exact string |
| `ROLE_ADMIN` | `hasAuthority("ADMIN")` | **False** | Does not auto-prepend prefix |
| `ADMIN` | `hasRole("ADMIN")` | **False** | Missing `ROLE_` |
| `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` | **True** | Exact authority |
| `SCOPE_orders:read` | `hasRole("orders:read")` | **False** | Expects `ROLE_orders:read` |
| `ROLE_orders:read` | `hasAuthority("SCOPE_orders:read")` | **False** | Different prefix |
| `ROLE_ADMIN` | `hasRole("admin")` | **False** | Authority strings are case-sensitive |
| `ROLE_ADMIN`, `SCOPE_orders:read` | `hasRole("ADMIN") and hasAuthority("SCOPE_orders:read")` | **True** | Both conditions met |

**Do not pass `"ROLE_ADMIN"` into `hasRole(...)` out of habit.** In some Spring Security APIs such as `AuthorityAuthorizationManager.hasRole("ROLE_ADMIN")`, doing so throws `IllegalArgumentException` because the argument is expected **without the prefix**. Use `hasRole("ADMIN")` or `hasAuthority("ROLE_ADMIN")` to avoid ambiguity.

### `hasAnyRole` and `hasAnyAuthority`

~~~text
hasAnyRole("ADMIN", "SUPPORT")
    => by default checks for ROLE_ADMIN or ROLE_SUPPORT

hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:write")
    => exact match for either authority string

hasAuthority("ROLE_ADMIN")
    => not the way to check OAuth scope orders:read
~~~

In Spring Security expressions and their Java DSL counterparts, treat **roles as a subset of authorities following a prefixed convention**, not a separate token type.

## 5. Why Does `SCOPE_` Appear When Using JWT Resource Server?

An OAuth 2.0 scope is a space-separated string in token responses/profiles expressing **the granted scope of access**. In JWT access tokens, the AS may place scopes into the `scope` or `scp` claim per contract.

Illustrative access-token payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "exp": 1800003600
}
~~~

This is illustrative JSON only, **not a signed JWT**. In Spring Security OAuth2 Resource Server, **`JwtGrantedAuthoritiesConverter`** under default configuration typically:

1. Looks for well-known authority claims such as `scope` or `scp`.
2. Splits a `scope` string by the profile's default separator, or handles collection claims via its adapter.
3. Prepends the default authority prefix **`SCOPE_`**.
4. Places the results into `Authentication.getAuthorities()`.

~~~text
JWT claim scope = "orders:read orders:write"
                  ↓ JwtGrantedAuthoritiesConverter
GrantedAuthorities = [
    "SCOPE_orders:read",
    "SCOPE_orders:write"
]
~~~

Thus:

~~~java
.hasAuthority("SCOPE_orders:read")
~~~

will work **provided** the JWT is properly verified and the converter actually emits that authority.

**Never say "OAuth 2.0 defines `SCOPE_orders:read`."** The real OAuth scope name is `orders:read`; the `SCOPE_` prefix is **Spring's internal representation**, which can be configured differently or may not exist in other frameworks.

## 6. Scope and Role Are Two Independent Decisions

### Role

A role describes a **principal's function/role inside an application or organization**: `ADMIN`, `SUPPORT`, `CUSTOMER`. Many systems assign roles via **user directories, IAM, or database role assignments**, sometimes embedding roles into signed tokens.

### Scope

A scope describes **permissions granted to a token/client** under OAuth grants/resource policies: `orders:read`, `orders:write`, `profile`. Scopes are typically used to constrain **delegation and API actions**.

| Property | Role | OAuth Scope |
|---|---|---|
| Primary subject | User/service principal in app/organization | Client/access-token grant, resource/API |
| Common source | IAM/DB/IdP app roles | Authorization Server + grant/consent/policy |
| Sample values | `ADMIN`, `SUPPORT` | `orders:read`, `orders:write` |
| Sample Spring authority | `ROLE_ADMIN` | `SCOPE_orders:read` |
| Typical check | `hasRole("ADMIN")` | `hasAuthority("SCOPE_orders:read")` |
| Automatically implies object permissions? | **No** | **No** |
| Automatically proves right token issuer/aud? | **No** | **No** |
| Can change/be revoked? | Yes, per IAM/app state | Yes, per grant/token lifecycle and AS policy |
| Mandatory on every OAuth AT? | **No** | **Not every grant/profile mandates the same claim** |

**Scopes and roles do not have a mandatory 1-to-1 relationship.** One role may require multiple scopes when calling an API; one scope may be granted to multiple client types/roles. An **ADMIN** user does not automatically hold a token with `orders:write`; an `orders:write` token does not automatically make the user an ADMIN.

### Apply "AND", Not "OR", When Risk Is High

Example refund-approval endpoint:

~~~text
Required:
    access token valid for payments-api
    AND scope contains "refunds:approve"
    AND principal has application role "FINANCE_APPROVER"
    AND request amount within current policy
    AND transaction belongs to allowed tenant
~~~

If code uses `hasRole("FINANCE_APPROVER") OR hasAuthority("SCOPE_refunds:approve")`, a caller **holding only one of the two** can bypass policy. When business rules require both delegated scope **and** internal privileges, use **AND** and add object-level checks.

## 7. A Valid JWT Is Not Necessarily Intended for the API Being Called

Example Billing token with role `ADMIN`:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://billing-api.example.test",
  "client_id": "orders-web",
  "scope": "billing:read",
  "app_roles": ["ADMIN"],
  "exp": 1800003600
}
~~~

If **Orders API** merely reads `app_roles` and maps `ADMIN → ROLE_ADMIN`, this token could be misused against the wrong resource. **Right role does not replace `aud`.**

The RS must verify **signature and `iss` from a trusted AS, exact `aud` for Orders, token purpose/`typ` matching access token, `exp`/`nbf`, and sender proof if any** before turning claims into authorities.

**A self-contained JWT may carry still-valid role claims after the DB has changed permissions.** Have a strategy using short TTLs, introspection/denylists/epochs, or DB authorization depending on sensitivity; **never expect instant role revocation merely because Spring reads JWTs**.

## 8. Distinguishing User Authentication, Client Credentials, and OIDC ID Tokens

Not every access token represents a logged-in user:

| Token / Use Case | Who Is Typically the Principal? | Where Should Authorities Come From? |
|---|---|---|
| **Authorization Code + PKCE for user** | User, via OAuth client | Granted scopes; app roles/user permissions if verified by AS/RS |
| **`client_credentials`** | Client/service workload | Client-granted scopes/workload permissions; never assign user roles automatically |
| **OIDC ID token** | Proof of user authentication for the **Relying Party** | Used per OIDC validation at RP; **never** used as an OAuth API bearer token |
| **Refresh token** | Credential at the **AS/token endpoint** | Never used as a resource-server `Authentication` |
| **Opaque access token** | Per introspection result/context | Validated scopes, token type, audience, AS–RS contract |
| **JWT access token** | Per AS-issued profile | Claims validated by verifier and mapped per contract |

For example, a service calls `POST /orders/123/dispatch` using `client_credentials` and `scope=orders:dispatch`. It may be authorized under a **service identity**, without needing and **without ever auto-receiving a user's `ROLE_ADMIN`**.

**`client_id` does not equal a user's `sub`**, and `sub` does not prove a valid authority if the token has the wrong audience. At an OIDC RP, an ID token with `aud=client_id` cannot substitute for an Orders API access token.

## 9. How Is `Authentication` Built in Spring Security?

An `Authentication` object in `SecurityContext` can hold:

- **Principal**: `Jwt`, `UserDetails`, OIDC user, or an application-defined principal type.
- **Credentials**: authentication credential depending on mechanism; avoid storing/exposing secrets in logs.
- **Authorities**: `Collection<? extends GrantedAuthority>`, built by the provider/converter from a **trusted source**.
- **Authenticated state**: result of the authentication pipeline, not universal permission across every API.

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as OAuth Client
    participant Filter as BearerTokenAuthenticationFilter
    participant Provider as JwtAuthenticationProvider
    participant Decoder as JwtDecoder
    participant Conv as JwtAuthenticationConverter
    participant Policy as AuthorizationManager / Method Security

    Client->>Filter: Authorization: Bearer <ACCESS_TOKEN>
    Filter->>Provider: Authentication request
    Provider->>Decoder: Decode + verify JWS/issuer/audience/time
    Decoder-->>Provider: Validated Jwt or error
    Provider->>Conv: Convert validated Jwt
    Conv-->>Provider: JwtAuthenticationToken + GrantedAuthorities
    Provider-->>Filter: Authenticated principal or failure
    Filter->>Policy: SecurityContext Authentication
    Policy->>Policy: hasAuthority / hasRole / object ACL
~~~

With opaque tokens, replace the decoder with authenticated **token introspection**/adapters, while **keeping the principle of separating token validation from authority mapping intact**.

**Never let a controller manually Base64url-parse a JWT, read a `roles` claim, and populate `SecurityContextHolder`.** Bypassing validators lets users tamper with payloads or supply wrong-issuer/wrong-audience tokens.

## 10. What Are the Limits of Default `JwtGrantedAuthoritiesConverter`?

`JwtGrantedAuthoritiesConverter` is a converter for **scope-like claims** of a verified JWT. A default configuration **does not automatically understand**:

- App role claims named `app_roles`, `roles`, or `groups`.
- Provider-specific nested claims such as `realm_access.roles` or `resource_access.<client>.roles`.
- Tenant-local roles, RBAC hierarchies, or database object ACLs.
- Users locked/revoked after the JWT was signed if the RS does not look up fresh state.
- Scopes intended strictly for another Resource Server.

Default converter example:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

public class ScopeConverterDemo {
    public static JwtGrantedAuthoritiesConverter defaultScopes() {
        JwtGrantedAuthoritiesConverter converter =
                new JwtGrantedAuthoritiesConverter();
        converter.setAuthorityPrefix("SCOPE_");
        return converter;
    }
}
~~~

`setAuthorityPrefix("SCOPE_")` in this example **highlights the default convention explicitly**; it does not force the AS to pre-prefix the `scope` claim. **Never** call `setAuthorityPrefix("ROLE_")` on scopes just to turn every OAuth scope into a role: that can accidentally grant a client holding scope `admin` the `ROLE_admin` authority, causing privilege escalation wherever developers use `hasRole`.

If an AS emits proprietary claims, design a **dedicated converter with an explicit allowlist** and **matching token profile**.

## 11. Spring Security 6: JWT Resource Server with Scope Checks

Example configuration for a **Bearer-only API**. Routes `/api/orders/**` require scopes; admin routes require both role and scope per policy.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {
    @Bean
    SecurityFilterChain ordersApiChain(
            HttpSecurity http,
            JwtAuthenticationConverter jwtAuthenticationConverter
    )
            throws Exception {
        http
            .securityMatcher("/api/**")
            // Safe only when this chain strictly never authenticates
            // via browser session cookies; use a separate chain for web UI.
            .csrf(csrf -> csrf.disable())
            .cors(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.OPTIONS, "/api/**")
                    .permitAll() // CORS allowlist must still be configured.
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .requestMatchers("/api/admin/**")
                    .access((authentication, context) -> {
                        var authorities =
                            authentication.get().getAuthorities();
                        boolean admin = authorities.stream()
                            .anyMatch(a -> "ROLE_ADMIN".equals(
                                    a.getAuthority()));
                        boolean manageScope = authorities.stream()
                            .anyMatch(a -> "SCOPE_admin:manage".equals(
                                    a.getAuthority()));
                        return new AuthorizationDecision(admin && manageScope);
                    })
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(jwt -> jwt
                    .jwtAuthenticationConverter(
                        jwtAuthenticationConverter
                    )
                )
            );
        return http.build();
    }
}
~~~

**The example shows how to combine an AND condition**, not an endorsement of writing long custom lambdas in production. For simpler policies, use method security `@PreAuthorize("hasRole('ADMIN') and hasAuthority('SCOPE_admin:manage')")` or a separately tested custom `AuthorizationManager`.

**Important limitations:**

1. This `HttpSecurity` chain suits only **Bearer-token APIs** that do not use cookie sessions as authentication. **Never disable CSRF** in mixed-mode web apps merely because OAuth is present.
2. CORS `OPTIONS permitAll` **does not mean allowing every origin**; CORS configuration must still enforce an allowlist.
3. Always configure **issuer/audience/key/type validation**, not just authority mapping.
4. If token roles are not mapped by a converter, `ROLE_ADMIN` **will not exist**, making admin routes return 403. That is a configuration bug to fix in **trusted mapping**, not a reason to delete role checks.
5. Across other Spring Security 6 APIs/versions, `AuthorizationManager` syntax may differ; test compilation and runtime behavior in your real app.
6. Endpoints outside `/api/**` need **dedicated security filter chains** with proper ordering and deny-by-default; do not assume this example locks down the entire application.

## 12. Spring Security 6: Mapping Scopes and App Roles from JWT

Suppose a trusted AS issues:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "app_roles": ["SUPPORT"],
  "exp": 1800003600
}
~~~

**`app_roles` is a proprietary claim agreed between AS/RS**, not a standard mandatory claim of OAuth or RFC 9068. The code below maps only **allowlisted roles** from a **validated JWT**; never generate roles from arbitrary client-sent claims.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Configuration
public class JwtAuthoritiesMapping {
    private static final Set<String> ALLOWED_APP_ROLES =
            Set.of("USER", "SUPPORT", "ADMIN");

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter scopeConverter =
                new JwtGrantedAuthoritiesConverter();
        scopeConverter.setAuthorityPrefix("SCOPE_");

        Converter<Jwt, Collection<GrantedAuthority>> converter =
                jwt -> {
                    Set<GrantedAuthority> result =
                            new LinkedHashSet<>();

                    Collection<GrantedAuthority> scopes =
                            scopeConverter.convert(jwt);
                    if (scopes != null) {
                        result.addAll(scopes);
                    }

                    Object claim = jwt.getClaim("app_roles");
                    if (claim instanceof Collection<?> roles) {
                        for (Object candidate : roles) {
                            if (candidate instanceof String role
                                    && ALLOWED_APP_ROLES.contains(role)) {
                                result.add(
                                    new SimpleGrantedAuthority(
                                        "ROLE_" + role
                                    )
                                );
                            }
                        }
                    }
                    // Missing, malformed, or unknown roles:
                    // never escalate privileges. Per AS contract, you can
                    // proactively reject the token in a separate validator.

                    return new ArrayList<>(result);
                };

        JwtAuthenticationConverter jwtConverter =
                new JwtAuthenticationConverter();
        jwtConverter.setJwtGrantedAuthoritiesConverter(converter);
        return jwtConverter;
    }
}
~~~

**Security constraints:**

- `JwtAuthenticationConverter` receives `Jwt` only from a provider that already **verified signature and profile**, yet the converter does not enforce `aud`/`iss` itself: configure decoder validators separately.
- Only **allowlisted** roles are added; a `"ROLE_ADMIN"` value inside the claim will not become `"ROLE_ROLE_ADMIN"` because it is absent from the allowlist.
- If `app_roles` violates schema, the code **grants no roles** (fail privilege-closed). Depending on the AS–RS contract, **reject the token** in a validator rather than silently dropping roles so data quality/security incidents are surfaced.
- Scope mapping must align with the AS's `scope`/`scp`. `JwtGrantedAuthoritiesConverter` does not check whether a scope belongs to the right resource; the AS must issue appropriately and the RS must validate audience.
- The code **does not bind user roles to tenants**; an `ADMIN` role in tenant A **must never implicitly hold rights in tenant B**.
- Never read roles from `X-Role`, `role` request parameters, query strings, unsigned JWTs, or client-asserted config.

### Wiring the Converter into the JWT DSL

In the **Section 11 `SecurityFilterChain` example**, `ordersApiChain` accepts the `JwtAuthenticationConverter` bean and passes it into `jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthenticationConverter))`. That bean is produced by `JwtAuthoritiesMapping` in Section 12, so the pipeline retains the **default scope converter** while adding **allowlisted app roles**. If a project uses another configuration layout, ensure the converter is wired into the **right filter chain**. **Verify authorities in integration tests**, not by turning on raw JWT logging.

## 13. Spring `JwtDecoder`: Issuer/Audience Must Match Before Roles Exist

A JWT with `app_roles=["ADMIN"]` yet the wrong audience must never be accepted at Orders API. Example decoder configuring issuer and audience:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtDecoderConfig {
    private static final String ISSUER =
            "https://auth.example.test";
    private static final String AUDIENCE =
            "https://orders-api.example.test";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                        new OAuth2Error(
                            "invalid_token",
                            "Token audience mismatch",
                            null
                        )
                );

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    JwtValidators.createDefaultWithIssuer(ISSUER),
                    audience
                )
        );
        return decoder;
    }
}
~~~

**This is a Spring Security 6 example**, not complete profile enforcement. If using **RFC 9068**, also enforce JOSE `typ` matching the allowed access-token profile (e.g., `at+jwt`), allowed `alg`, mandatory claims, and profile contract to prevent ID token confusion. `withIssuerLocation` loads metadata from a **trusted configured issuer**, never a URL taken from untrusted input.

**Never** drop `JwtValidators.createDefaultWithIssuer` when adding an audience validator, or you lose framework issuer/time checks. **Never** plug arbitrary issuers from token claims into JWKS URL lookups or bypass validation on network failure.

## 14. `@PreAuthorize`: Role and Scope in Method Security

Enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {}
~~~

Example service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class RefundService {
    @PreAuthorize(
        "hasRole('FINANCE_APPROVER') and " +
        "hasAuthority('SCOPE_refunds:approve')"
    )
    public void approveRefund(String refundId) {
        // MUST verify tenant, owner, and business policy
        // against server-side data before committing.
    }

    @PreAuthorize("hasAuthority('SCOPE_refunds:read')")
    public String getRefundSummary(String refundId) {
        return "Demo only";
    }
}
~~~

**The first case requires both `ROLE_FINANCE_APPROVER` and `SCOPE_refunds:approve`.** The second case has only a scope gate; it **does not prove** the user may read that `refundId`. For sensitive object permissions, add a trusted bean:

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "@orderPermission.canRead(authentication, #orderId)"
)
~~~

`@orderPermission` must consult **verified database/tenant bindings** rather than comparing a client-passed user ID. That belongs to **authorization business logic**, not JWT signature checking.

### Why Method Security Matters

URL matching easily misses internal call paths, batch jobs, service methods, or GraphQL resolvers. A well-designed service-level decision reduces cases where endpoint A enforces ACLs while endpoint B calls the same service unprotected. Yet adding annotations **without enabling `@EnableMethodSecurity`** leaves `@PreAuthorize` inactive.

## 15. How Does Traditional `UserDetails`/Login Create `ROLE_`?

Not every Spring Security app is an OAuth Resource Server. With **username/password + session** login, roles can be constructed when loading users from a database or `UserDetailsService`.

~~~java
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;

public final class UserDetailsRoleDemo {
    public static UserDetails demo() {
        return User.withUsername("demo-user")
            // DEMO ONLY; never use noop/plaintext passwords in production.
            .password("{noop}demo-only-password")
            .roles("ADMIN", "USER")
            .build();
    }

    private UserDetailsRoleDemo() {}
}
~~~

`roles("ADMIN", "USER")` on this builder generates authorities following the **`ROLE_ADMIN` and `ROLE_USER`** convention. Do not pass `roles("ROLE_ADMIN")` thinking it is safer; many builders auto-prepend the prefix and validate against pre-prefixed inputs.

If you want to specify the exact strings:

~~~java
User.withUsername("demo-user")
    .password("{noop}demo-only-password")
    .authorities("ROLE_ADMIN", "SCOPE_orders:read")
    .build();
~~~

**`authorities(...)` assigns the exact authority strings**, whereas `roles(...)` implies the role prefix. In database-backed systems, **load roles from server-controlled assignments**, never accepting a role list submitted in a login form. In production, require a secure password encoder—never `{noop}`.

### `UserDetails` Roles Do Not Automatically Appear in JWTs

A user logging in via `UserDetailsService` in one app **does not cause every Spring Resource Server reading a Bearer JWT to automatically receive `ROLE_ADMIN`**. Systems may have **two completely separate authentication providers and authority-mapping pipelines**. Test them independently per route, token type, and user state.

## 16. Use `@Secured` and `@RolesAllowed` Only When You Understand Prefixes

Spring Security supports several styles of method authorization:

- `@PreAuthorize("hasRole('ADMIN')")`: Spring expression, able to combine scopes and object permissions.
- `@Secured("ROLE_ADMIN")`: when enabled, checks the authority string under that annotation mechanism.
- `@RolesAllowed("ADMIN")` from JSR-250/Jakarta: role/prefix semantics depend on Spring Security support and configuration.
- Java DSL `.hasRole("ADMIN")` and `.hasAuthority("ROLE_ADMIN")`: follows the rules already distinguished.

**Never convert annotations mechanically without testing.** In particular, `@EnableMethodSecurity` enables annotations like `@PreAuthorize` by default, while `@Secured`/JSR-250 have **separate enable flags** depending on Spring version. Never assume placing an annotation in code guarantees the security engine enforces it.

**Practical recommendation:** pick one clear convention (e.g., `@PreAuthorize` + `hasAuthority`/`hasRole`) instead of mixing multiple styles without documenting evaluators and role prefixes.

## 17. Role Hierarchies Do Not Automatically Grant OAuth Scopes

Some applications define a hierarchy:

~~~text
ROLE_ADMIN
    > ROLE_MANAGER
        > ROLE_USER
~~~

If policy configures a matching `RoleHierarchy`, `ROLE_ADMIN` may be interpreted as holding effective roles `ROLE_MANAGER` and `ROLE_USER` in authorization managers/expressions that support hierarchies.

**However**:

~~~text
ROLE_ADMIN != SCOPE_orders:read
ROLE_MANAGER != SCOPE_orders:write
ROLE_USER != SCOPE_profile
~~~

A role hierarchy is an **internal role-resolution rule**, not a mechanism for the AS to mint new scopes. Never write a rule saying "admin has all scopes" when the OAuth grant and Resource Server audience do not permit it.

### When Are Hierarchies Useful?

- Defining stable internal functional tiers (`ADMIN > SUPPORT > VIEWER`).
- Reducing policy repetition, e.g., admin APIs letting Admin inherit certain read permissions.
- Standardizing role checks across web/backend layers sharing a single role model.

### When Should They Be Avoided?

- Multi-tenant: a tenant A Admin **must not** automatically inherit privileges in tenant B.
- Delegated OAuth: an Admin user whose token was granted **read-only**; scopes must still block writes.
- Temporary/resource-conditional roles: a global hierarchy can erase time or object constraints.
- Admin from **`client_credentials`** is not equivalent to an admin human user.

## 18. Mapping Roles from JWT: Where Privilege Escalation Easily Happens

An unsafe converter:

~~~java
// CONTRAINDICATED: role taken from a client-set request header.
String role = request.getHeader("X-Role");
authentication = authenticatedWith(
    new SimpleGrantedAuthority("ROLE_" + role)
);
~~~

Another risky converter:

~~~java
// CONTRAINDICATED: no allowlist and no binding of
// claim roles to issuer/audience/tenant/application.
for (String role : tokenRoles) {
    authorities.add(
        new SimpleGrantedAuthority("ROLE_" + role)
    );
}
~~~

Even in a signed JWT, a `roles` claim may:

- Belong to **another resource** (Billing Admin is not Orders Admin).
- Belong to **another tenant**.
- Be a **realm-wide role** rather than an application role.
- Be issued for **`client_credentials`** and not represent a user.
- Be **stale** after an admin revoked the role.
- Have an unexpected schema misinterpreted by the converter (string vs. array, nested map).
- Map to overprivileged roles via uncontrolled prefix stripping/adding.

### Safe Role Mapping Contract

1. **Use only verified JWT access tokens** matching issuer/audience/type/expiry.
2. Select a **specific claim** bound to the resource/tenant (`app_roles` or an AS-guaranteed provider structure).
3. **Allowlist role names**, case-sensitivity, namespace, schema validation, and policy version.
4. Never infer roles from token scopes without an explicit, threat-modeled rule.
5. When roles are dynamic/sensitive, fetch from a **server-controlled DB/IAM** or check auth epoch/entitlement version.
6. Test cross-tenant admin, client credentials, stale roles, role-name injection, and unknown claim values.

## 19. Provider-Specific Roles Are Not a Mandatory RFC

For example, an IdP might emit JSON:

~~~json
{
  "iss": "https://login.example.test/realms/retail",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "realm_access": {
    "roles": ["customer", "support"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-reviewer"]
    }
  }
}
~~~

This is an **illustrative provider-specific structure**, not a mandate that every AS include `realm_access` or `resource_access`. If an app maps `realm_access.roles` into all `ROLE_...` authorities on Orders API, a realm-wide role can be over-interpreted. If roles are truly meant for **orders-api**, mapping should rely on the **AS-attested resource-specific claim** and tenant boundaries.

### Should Provider-Provided Prefixes Be Kept?

If the AS sends `"ROLE_ADMIN"` and the converter also prepends `"ROLE_"`, the result can become `"ROLE_ROLE_ADMIN"` — failing `hasRole("ADMIN")`. Pick **one convention** and verify inputs with tests; never apply heuristics like "if the string contains ADMIN, grant access."

### Provider Scopes May Be an Array

A provider may send:

~~~json
{
  "scp": [
    "orders:read",
    "profile"
  ]
}
~~~

If that is the approved contract, configure the converter with the exact claim, separator, or list handling. Never use `String.contains("orders:read")`, because `orders:read:any` is not `orders:read`.

## 20. Opaque Tokens and Introspection Also Perform Authority Mapping

With **opaque access tokens**, the RS does not parse JWTs locally. It can use **RFC 7662 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Example AS response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "sub": "user-42",
  "exp": 1800003600
}
~~~

A Spring Security **opaque-token introspector/converter** can map `scope=orders:read` to `SCOPE_orders:read`, though exact mapping depends on the Spring/provider profile.

**`active:true` is not enough to accept arbitrary permissions**:

- The RS must be authorized to introspect; the AS must return metadata suited to the **RS context**.
- Bind exact token **purpose**, issuer/audience/resource, and expiry or equivalent contract.
- Never use `token_type_hint` as proof that the credential is actually an access token.
- Internal roles should be granted only from **trusted** claims and mappings per RS/grant/tenant policy.
- If the AS returns `active:false`, the RS creates no privileged Authentication, typically **401 invalid_token** on Bearer-protected APIs.
- If the AS times out or RS credentials fail, that is a **dependency error**, not the user losing roles; **fail closed** and classify operationally.

Opaque vs. JWT is a **representation difference**; both still require a **clear authority model** and business authorization after token validation.

## 21. 401 or 403 When Role/Scope Is Wrong?

| Request State | Typically Appropriate HTTP | Reason |
|---|---:|---|
| No Bearer token on a protected API | **401** | Missing credentials |
| Wrong JWT signature/issuer/audience | **401** | No valid access credential for the RS |
| Expired JWT or opaque `active:false` | **401** | Credential invalid/inactive |
| Valid token yet **lacking `SCOPE_orders:write`** | **403** | Missing required OAuth scope |
| Valid token with scope yet missing `ROLE_ADMIN` | **403** | Missing role/policy; do not default to `insufficient_scope` |
| Token has right role/scope yet order belongs to another tenant | **403 or 404** | Object/tenant policy |
| JWT has right role yet Billing-audience AT sent to Orders | **401** | Wrong recipient token |
| Introspection timeout, no verdict | **503/5xx** per policy | Dependency failure; **do not** blame missing role |
| Missing CSRF token on cookie-authenticated web endpoint | Common **403** | CSRF policy, not OAuth `insufficient_scope` |

With **OAuth 2.0 Bearer** per RFC 6750:

- **`401 + WWW-Authenticate: Bearer error="invalid_token"`** is typical for invalid access tokens.
- **`403 + WWW-Authenticate: Bearer error="insufficient_scope"`** is typical when the token is valid yet **missing an OAuth scope**, optionally including the `scope` parameter when appropriate.
- **403 due to role/object ACL** can return a generic Forbidden; **never attach `insufficient_scope` automatically** if adding scopes would not solve the denial.

**Never map every `AccessDeniedException` to 401**, causing the frontend to loop refreshing tokens endlessly. Clients must distinguish **reauthentication** from **requesting new permissions** and **object-policy denials**.

## 22. Runtime Roles Can Become Stale Due to JWT/AS Caching

Suppose user `U42` holds role `ADMIN` when the AS issues a JWT access token:

~~~text
10:00  AS issue JWT AT:
       aud=orders-api, app_roles=["ADMIN"], exp=10:15

10:05  Security admin revokes ADMIN role from U42 in IAM
10:06  Orders RS verifies JWT offline:
       signature valid, exp future, role claim still ADMIN

Without fresh permission checks:
       ROLE_ADMIN may remain present until exp
~~~

**Spring Security does not automatically synchronize IAM role revocations when using offline self-contained JWTs.**

Options:

| Approach | What It Achieves | Trade-off |
|---|---|---|
| Short JWT TTL | Limits role staleness window | Not instantaneous; increases refresh requests |
| Opaque token introspection | AS can return active/metadata per current grant | AS dependency, cache TTL |
| JWT + entitlement version/auth epoch | RS compares user/grant version | Additional state queries/caching |
| JWT + denylist/revocation events | Blocks JWT before `exp` once event reaches RS | Event consistency/latency, requires retries |
| Query DB/IAM for sensitive roles | Near real-time authorization per system of record | Latency/availability and transactional consistency |
| Admin step-up/reauthentication | Lowers risk on high-privilege actions | Extra UX and auth flows |

**Role revocation and token revocation are related yet not identical.** Revoking a **refresh-token family** stops **minting new ATs**, yet does not ensure already-issued JWT ATs **immediately lose `ROLE_ADMIN`** if the RS only verifies offline.

## 23. Multi-Tenant: `ROLE_ADMIN` Is Not Automatically Global Admin

Consider a SaaS with two tenants:

~~~text
User U42:
   tenant shop-A: role ADMIN
   tenant shop-B: role VIEWER

AT for shop-A:
   aud = orders-api
   scope = orders:read orders:write
   tenant = shop-A
   app_roles = [ADMIN]
~~~

If Orders API uses only `hasRole("ADMIN")` and permits `/tenants/shop-B/orders`, shop-A's token can be used to administer shop-B.

### Proper Policy

1. AS/RS verify `iss`, `aud`, token type, and timestamps.
2. Establish **trusted tenant context** per grant/policy and request target.
3. Map roles **per tenant**, never turning tenant-local roles into global `ROLE_ADMIN`.
4. Check `scope` for the API action.
5. Query **user–tenant membership**, owner/ACL, and object relationships from a trusted source.
6. Never accept `X-Tenant-Role` or `tenant_id` in the body as proof of permission.

An app might represent tenant roles like `TENANT_shop-A_ADMIN` or use a custom `AuthorizationManager` to evaluate the binding. **There is no single universal role-prefix convention for multi-tenancy**; rules must be consistent, preventing dynamic authority string injection and tenant ID leaks in logs.

## 24. Service-to-Service: User Roles Do Not Automatically Travel with Delegated Tokens

When Orders API needs to call Shipping API:

~~~text
Client user token:
  aud = orders-api
  scope = orders:read
  app_roles = ["SUPPORT"]

Orders API -> Shipping API:
  Do not forward AT_ORDERS directly as an access token for Shipping.
~~~

Correct approaches:

- Request an **access token targeted to Shipping API** via the AS, with the target audience and scopes.
- If acting on behalf of a user is required, use **OAuth Token Exchange RFC 8693** or an On-Behalf-Of mechanism per provider contract, binding subject, actor, resource, and scope.
- If the task is independent of a user, use `client_credentials` with workload identity and service-specific permissions.
- Shipping API still validates issuer/audience/scope/service policy and object authorization per contract.

**Never propagate `ROLE_ADMIN` via HTTP headers between services** without an explicitly designed **authenticated internal trust boundary** (mTLS/service identity, header stripping, signed context, route restrictions). Accepting `X-User-Roles: ADMIN` straight from the network lets attackers self-grant privileges.

A role in one application does not necessarily carry meaning in another. **Delegation semantics** are required rather than assuming "forwarding the JWT is enough."

## 25. Role Hierarchy, Scope, and the Principle of Least Privilege

Consider an illustrative policy matrix:

| Action | Access Token Scope | App Role | Object Rule |
|---|---|---|---|
| View own order | `orders:read` | `CUSTOMER` or `SUPPORT` | Owner/tenant |
| View order for support | `orders:read` | `SUPPORT` | Assigned ticket/tenant |
| Cancel order | `orders:cancel` | `CUSTOMER` or `OPERATIONS` | Status/time/ownership |
| Approve refund adjustment | `refunds:approve` | `FINANCE_APPROVER` | Amount limit and dual approval |
| Manage policy | `admin:manage` | `ADMIN` | Step-up, tenant scope, and audit |

In a real system, not every action needs both role and scope like the example; what matters is that **role and scope are two independent signals** and policies are **intentional**.

**Never accidentally grant roles based on matching scope names**, e.g.:

~~~text
scope="admin"        -- DOES NOT automatically => ROLE_ADMIN
scope="support"      -- DOES NOT automatically => ROLE_SUPPORT
scope="orders:read"  -- DOES NOT automatically => ROLE_ORDERS_READ
~~~

An OAuth client might be issued scope `admin` under a legacy profile, yet **that provides zero proof of a user holding the ADMIN role** unless the AS/RS designed an explicit binding.

## 26. Observing Authorities Without Leaking Tokens

To debug 403s, collect **safe reasons** rather than logging raw `Authorization`/JWTs.

Example event:

~~~json
{
  "event_type": "authorization.denied",
  "occurred_at": "2026-11-23T10:20:00Z",
  "resource_server": "orders-api",
  "route_template": "POST /api/orders/{id}/cancel",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "reason": "MISSING_REQUIRED_SCOPE",
  "required_authority": "SCOPE_orders:cancel",
  "authority_mapping_version": "v3",
  "token_ref": "hmac-pseudonym-not-raw-token",
  "raw_token_logged": false
}
~~~

**`raw_token_logged=false` is an audit goal**, not a guarantee that reverse proxies, tracing, APM, or exception handlers have redacted everything. Data such as `sub`, tenant, privileged roles, and object IDs may be PII/business secrets; restrict fields, access permissions, and retention.

Useful reason categories:

- `INVALID_TOKEN_SIGNATURE`, `WRONG_ISSUER`, `WRONG_AUDIENCE`.
- `TOKEN_EXPIRED`, `REVOKED_OR_INACTIVE`.
- `SCOPE_NOT_MAPPED`, `ROLE_CLAIM_UNKNOWN`, `MISSING_REQUIRED_SCOPE`.
- `ROLE_NOT_GRANTED`, `TENANT_CONTEXT_DENIED`, `OBJECT_PERMISSION_DENIED`.
- `AUTHENTICATION_PROVIDER_UNAVAILABLE`, `INTROSPECTION_FAILURE`.

**Do not assume every HTTP 403 is a role-prefix issue.** It could be a missing scope, wrong tenant, method security, CSRF, DB policy, or AS token contract mismatch.

## 27. Troubleshooting: Why Is `hasRole` Always False?

| Symptom | Common Cause | What to Check |
|---|---|---|
| `hasRole("ADMIN")` is false yet JWT has `"roles":["ADMIN"]` | Default Spring JWT converter maps only scope-like claims | Missing trusted role-claim converter |
| `hasRole("ADMIN")` is false; authorities contain `ADMIN` | Missing `ROLE_` prefix | Map to `ROLE_ADMIN` or intentionally use `hasAuthority("ADMIN")` |
| `hasRole("ADMIN")` is false; authorities contain `ROLE_ROLE_ADMIN` | Prefix added twice | Normalize claim/input and allowlist |
| `hasAuthority("SCOPE_orders:read")` is false; JWT `scope` is right | Custom converter replaced default scope mapping | Merge scopes + roles without dropping scopes |
| `hasAuthority("orders:read")` is false | Spring maps to `SCOPE_orders:read` | Use the right prefix or configure converter explicitly |
| User has role in IAM yet RS returns 403 | Token lacks role yet or AS/RS cache is stale | Token issuance, `roles` claim, version/epoch, IAM source |
| User has `ROLE_ADMIN` yet Orders returns 401 | JWT wrong `aud`/`iss`/expired | Authentication precedes authority checks |
| `@PreAuthorize` does not run | Method security not enabled or call bypasses proxy | `@EnableMethodSecurity`, proxy/self-invocation, tests |
| Call from another method in same class skips annotation | Proxy-based method interception not triggered | Extract to separate bean or check invocation model |
| Role valid in tenant A; tenant B operation denied | Tenant-object authorization | Intended security behavior |
| Scope case mismatch | `orders:read` differs from `Orders:Read` | Match authority strings exactly |
| `@Secured` does not work | Support for that annotation not enabled | Method security settings/version |
| 403 after enabling CORS/CSRF | CSRF token/Origin policy fails | Distinguish browser CSRF 403 from OAuth missing authority |
| Opaque introspection active yet authorities empty | AS response lacks scope or adapter contract mismatches | Check RS-specific introspection/mapping |
| JWT role claim is a string instead of array | Converter expects a list | Fix AS schema; reject/ignore per contract |
| Login session has `ROLE_ADMIN`, API JWT does not | Two distinct authentication providers | `UserDetails` mapper vs. JWT converter |
| Changed `GrantedAuthorityDefaults`, some checks break | Inconsistent prefix defaults across APIs | Test all routes/methods/`AuthorizationManager`s |
| Client credentials unexpectedly receive `ROLE_ADMIN` | Mapping user roles onto service tokens | Separate workload vs. user authorities |
| Role changed yet old token keeps privileges | Offline JWT still unexpired | TTL/epoch/denylist/DB entitlements |
| Service boundary adds `X-Role: ADMIN` | Header not stripped/verified | Gateway mTLS, header stripping, authz contract |

### Safe Debugging Workflow

1. Check HTTP **401 vs. 403**. If 401, verify **issuer, audience, signature, type, expiry** before touching `hasRole`.
2. For 403, determine whether **route, method, or object/tenant** denied it.
3. In **staging**, inspect **authority names** on the authenticated `SecurityContext` post-converter; **never dump raw JWTs**.
4. Compare `hasRole(...)` and `hasAuthority(...)` against actual authority strings with exact prefixes and casing.
5. Check the **AS claim schema** and token audience, `scope`/`scp` converter, and role allowlist.
6. Check role data sources and **staleness** (JWT TTL, DB membership, cache, revocation events).
7. Add positive/negative regression tests: **role-only**, **scope-only**, **both**, **neither**, **wrong audience**, **cross-tenant**.

## 28. Case Study: Refund API with Three Permission Layers

An illustrative system has:

- Client `finance-portal` using OAuth Authorization Code + PKCE.
- AS `https://auth.example.test` issuing JWT access tokens for **Refund API** audience `https://refunds-api.example.test`.
- Refund approval policy requiring **scope `refunds:approve`**, **role `FINANCE_APPROVER`**, and **amount limit / two-person approval**.
- User `U42` is a Finance Approver **in tenant A**, not tenant B.

### Token A: Right Scope Without Role

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "U42",
  "aud": "https://refunds-api.example.test",
  "scope": "refunds:approve",
  "app_roles": [],
  "tenant": "A",
  "exp": 1800003600
}
~~~

Spring's converter produces **`SCOPE_refunds:approve`** without **`ROLE_FINANCE_APPROVER`**. When the endpoint requires **AND**, the request returns **403** — by design.

### Token B: Right Role Without Scope

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "U42",
  "aud": "https://refunds-api.example.test",
  "scope": "refunds:read",
  "app_roles": ["FINANCE_APPROVER"],
  "tenant": "A",
  "exp": 1800003600
}
~~~

With mapping permitting `FINANCE_APPROVER`, **`ROLE_FINANCE_APPROVER`** is present yet **`SCOPE_refunds:approve` is missing**. Never bypass simply because the role is privileged: the request returns **403 insufficient_scope**.

### Token C: Right Role and Scope Yet Wrong Audience

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "U42",
  "aud": "https://billing-api.example.test",
  "scope": "refunds:approve",
  "app_roles": ["FINANCE_APPROVER"],
  "tenant": "A",
  "exp": 1800003600
}
~~~

Refund API must return **401 invalid_token** for **audience mismatch** before mapping roles or executing `@PreAuthorize`.

### Token D: Right Role, Scope, and Audience Yet Wrong Tenant

The token holds valid scope and role for tenant A, yet requests a refund belonging to tenant B. **403 or 404** per privacy policy; the token **cannot** cross tenant boundaries via `ROLE_FINANCE_APPROVER`.

### Token E: Eligible Yet Missing Dual Approval

A user is authorized for the amount within limits, yet policy mandates **two independent approvers**. This is **authorization/business policy**; never fake an OAuth `invalid_token` error or add `ROLE_SUPER_ADMIN` to bypass dual approval.

**Case summary:** `ROLE_` describes functional capacity, `SCOPE_` describes access-token delegation, **`aud`** identifies the target RS, and **tenant/object constraints** protect specific data. Every layer must be checked and audited independently.

## 29. Role Prefix and Scope Mapping Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| **T1 — hasRole positive** | Authorities `ROLE_ADMIN`, `hasRole("ADMIN")` | **Allow** per role check |
| **T2 — hasRole negative** | Authorities `ADMIN`, `hasRole("ADMIN")` | **Deny** per default prefix |
| **T3 — hasAuthority exact** | Authorities `ROLE_ADMIN`, `hasAuthority("ROLE_ADMIN")` | Allow |
| **T4 — hasAuthority without prefix** | Authorities `ROLE_ADMIN`, `hasAuthority("ADMIN")` | Deny |
| **T5 — Wrong case** | `ROLE_ADMIN` vs `hasRole("admin")` | Deny |
| **T6 — Wrong hasRole argument** | `hasRole("ROLE_ADMIN")` on API requiring bare role name | Fails config/test; never strip prefix blindly |
| **T7 — hasAnyRole** | `ROLE_SUPPORT`, `hasAnyRole("ADMIN","SUPPORT")` | Allow |
| **T8 — Scope default** | JWT `scope="orders:read"` | Has `SCOPE_orders:read` |
| **T9 — Multiple scopes** | `scope="orders:read orders:write"` | Two `SCOPE_` authorities |
| **T10 — Scope array** | `scp=["orders:read","profile"]` per AS contract | Maps elements properly |
| **T11 — Unknown scope claim** | AS uses unconfigured custom claim | Deny until mapped by trusted contract |
| **T12 — Scope exact** | `orders:read:any` instead of `orders:read` | No substring match |
| **T13 — Scope case** | `Orders:Read` instead of `orders:read` | Exact deny |
| **T14 — Scope vs role** | Only `SCOPE_admin`, method `hasRole("ADMIN")` | Deny |
| **T15 — Role vs scope** | Only `ROLE_ADMIN`, method `hasAuthority("SCOPE_admin:manage")` | Deny |
| **T16 — AND** | `ROLE_ADMIN` + `SCOPE_admin:manage` | Passes both checks; object policy remains |
| **T17 — Role only missing scope** | `ROLE_ADMIN`, missing required scope | 403 |
| **T18 — Scope only missing role** | `SCOPE_refunds:approve`, missing `ROLE_FINANCE_APPROVER` | 403 |
| **T19 — Role claim allowlist** | `app_roles=["SUPPORT"]` issued by AS | Maps `ROLE_SUPPORT` |
| **T20 — Unknown role** | `app_roles=["GLOBAL_ROOT"]` | Grants no role; schema policy rejects/alerts |
| **T21 — Double prefix** | `app_roles=["ROLE_ADMIN"]` | Never creates `ROLE_ROLE_ADMIN` |
| **T22 — Wrong role claim type** | `app_roles="ADMIN"` when contract expects array | Grants no permissions; rejects/alerts per policy |
| **T23 — Forged HTTP header** | Client sends `X-Role: ADMIN` | No `ROLE_ADMIN` from header |
| **T24 — Unsigned JWT** | Payload claims `app_roles=["ADMIN"]` | 401 invalid_token |
| **T25 — Tampered signature** | Role claim altered post-signing | 401 invalid_token |
| **T26 — Wrong issuer** | Token trusted elsewhere, wrong `iss` | 401 |
| **T27 — Wrong audience** | Billing AT with admin role sent to Orders | 401 |
| **T28 — ID token substitution** | OIDC ID token with role claim sent to RS | 401, wrong token purpose |
| **T29 — Refresh token substitution** | RT presented as access token | 401 |
| **T30 — Expired JWT** | `now >= exp` | 401 before authorization |
| **T31 — Revoked opaque** | Introspection `active:false` | 401 |
| **T32 — Introspection active** | `active:true` and valid contract | Maps scopes, then route checks |
| **T33 — Introspection wrong aud** | Active token meant for another API | 401/deny |
| **T34 — AS outage** | Introspection timeout | Fail closed; dependency 5xx, never auto-role |
| **T35 — RS credential invalid** | AS introspection returns 401 | Dependency/auth service error; do not blame user |
| **T36 — Client credentials grant** | Service AT `scope=orders:dispatch` | Does not auto-create user admin role |
| **T37 — Cross-tenant admin** | Tenant A admin operates on tenant B | Deny ACL 403/404 |
| **T38 — Same role different app** | Billing ADMIN role used against Orders policy | Does not auto-map to Orders ADMIN |
| **T39 — App role stale** | IAM revokes ADMIN, old JWT unexpired | Test TTL/epoch/denylist behavior per SLA |
| **T40 — Scope revoked** | AS revokes grant, RS caches introspection | Test propagation/cache TTL |
| **T41 — Missing @EnableMethodSecurity** | `@PreAuthorize` annotation not enabled | Integration test catches failure |
| **T42 — Self invocation** | Secured method called internally bypassing proxy | Test catches unintercepted path |
| **T43 — URL permitAll** | Public endpoint has its own policy | Never auto-creates authenticated roles |
| **T44 — Default deny routes** | Unknown API path | Deny by default |
| **T45 — OPTIONS CORS** | Preflight from trusted origin without Bearer | Handled by CORS policy; grants no business rights |
| **T46 — CSRF mixed app** | Cookie-auth endpoint missing CSRF token | Deny; never disable CSRF app-wide |
| **T47 — Role hierarchy** | Configured `ROLE_ADMIN > ROLE_USER` | Role inherited where manager supports it |
| **T48 — No implicit scope hierarchy** | `ROLE_ADMIN` yet missing `SCOPE_orders:write` | Grants no new scope |
| **T49 — Custom prefix** | App changes `defaultRolePrefix` | Test routes + methods + Java managers |
| **T50 — Multiple authentication providers** | Session `UserDetails` roles differ from JWT roles | Test authority mapping per flow |
| **T51 — Nested IdP role claim** | `resource_access.orders-api.roles` | Reads only the matching resource contract |
| **T52 — Wrong realm claim** | Realm role not meant for the app | Never maps to app admin |
| **T53 — String injection** | Role contains whitespace/weird prefix/colon | Blocked by allowlist/schema |
| **T54 — Role mapping removed scopes** | Custom converter returns roles only | Test fails due to dropped `SCOPE_` authorities |
| **T55 — Wrong JWT typ** | ID-token/unknown `typ` sent to RFC9068 API | Reject token per profile |
| **T56 — Object ownership** | Right role/scope yet wrong owner | Object policy denies |
| **T57 — Fine-grained ABAC** | Refund amount exceeds limit | Denied per transaction policy |
| **T58 — Token exchange** | Orders calls Shipping | Uses only token with Shipping audience and delegated scopes |
| **T59 — Header forgery gateway** | Client sends `X-User-Roles` | Strip/verify internal context |
| **T60 — Unknown kid** | JWT header has unknown key ID | No attacker URL fetch, fail closed |
| **T61 — 401 invalid token** | Wrong audience or expired token | `WWW-Authenticate: Bearer invalid_token` |
| **T62 — 403 insufficient scope** | Valid token missing scope | 403, no infinite refresh loop |
| **T63 — 403 role deny** | Valid token has scope, lacks app role | Generic 403, do not fake `insufficient_scope` |
| **T64 — 404 conceal** | Unauthorized to know whether object exists | Consistent 404 per policy |
| **T65 — Log canary** | Fake token through staging APM/proxy | Zero raw JWT/RT/client secret logged |
| **T66 — Authorization audit** | Route denies role/scope/tenant | Distinct event reasons with correlation ID |
| **T67 — Role-specific regression** | New role added in AS | Never grant production role before allowlist/policy review |
| **T68 — Cross-service user role** | Service B receives role header from A | Untrusted without authenticated boundary |
| **T69 — Legit admin success** | Valid AT, right aud, scope, role, ACL | 2xx matching business operation |
| **T70 — Method check AND** | Refund approval requires role + scope | Passes only when both and object rule hold |

**Tests must include validly signed tokens with the wrong audience**, not just broken signatures; and cover **scope-only / role-only / both / neither**. Unit tests mocking plain authority strings **are insufficient** to prove `JwtDecoder` + converter + method security + gateway actually work together.

## 30. Production Readiness Checklist

1. **Define authority vocabulary**: `ROLE_` for application roles; `SCOPE_` for OAuth scopes; never conflate them.
2. Maintain **`hasRole("ADMIN")` ↔ `ROLE_ADMIN`** and exact `hasAuthority("...")` per convention; never double-prefix.
3. **Document the AS token contract**: JWT/opaque, issuer, audience, token type, `scope`/`scp`, role claim schema, and tenant/resource namespace.
4. **Map authorities only after trusted token verification** covering signature/introspection, issuer/audience/expiry/purpose.
5. **Never treat role claims as RFC-mandatory**; for provider-specific claims, select the right path/resource.
6. **Map scopes with a consistent converter**, avoiding substring matching and avoiding dropping scopes when adding role converters.
7. **Allowlist app roles**, validate schema/case/prefix, and never grant dynamic roles from untrusted input.
8. **Never take roles from client-set headers/body/query**; even a JWT signature is insufficient if `aud`/tenant is wrong.
9. **Never assume `scope=admin` creates `ROLE_ADMIN`**, nor grant `ROLE_ADMIN` every scope automatically.
10. **Combine role + scope + ACL when policy requires**; never swap AND for OR out of coding convenience.
11. **Separate user roles from service client-credentials permissions**, never impersonating a human principal.
12. **Enforce tenant isolation**: roles in tenant A never apply to tenant B.
13. **Actually enable method security**, testing `@PreAuthorize`/proxies/self-invocation and deny-by-default.
14. **Use tightly scoped `SecurityFilterChain`s**: Bearer-only APIs have different CSRF policies from cookie-auth web apps; never disable CSRF system-wide.
15. **Configure CORS allowlists and `OPTIONS` preflight** explicitly; never treat `permitAll` as unrestricted cross-origin access.
16. **Validate token purpose/`typ` per AS profile**; never accept ID tokens or refresh tokens as API access tokens.
17. **Bound token staleness**: lifetimes, revocation, role epochs/denylists/DB entitlements proportional to risk.
18. **Separate 401 authentication failures from 403 authorization failures**, plus object policies 403/404.
19. **Never attach `insufficient_scope` to every 403** caused by role/tenant/CSRF/object ACLs.
20. **Run integration tests through gateway/RS**, covering positive/negative cases for scope/role/audience.
21. **Safe auditing and monitoring**: reason categories, mapping version, zero raw tokens/secrets.
22. **Never silently widen permissions** when an IdP changes schema, claims, or role names.
23. **Document role hierarchies** and effective scope; hierarchies never create new OAuth scopes.
24. **Test multi-tenant, microservice delegation, and `client_credentials`** prior to release.
25. **Review method/route/object authorization when adding endpoints**, not only when editing token converters.

### References

- [Spring Security — Authorization architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorities, role prefix, and authorization decision model.
- [Spring Security — Authorize HTTP requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasRole`, `hasAuthority`, and route policies.
- [Spring Security — Method security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, role/authority expressions.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`, and JWT validation.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, authorities, and token validation.
- [Spring Security — Authentication architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `SecurityContext`, `Authentication`, `GrantedAuthority`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, OAuth roles, access/refresh tokens, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token usage, `invalid_token`, `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/metadata for opaque tokens.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims/type, `scope`/`aud` validation.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token replay, audience restriction, grant security.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs and cross-JWT confusion.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): actor/delegation and audiences across services.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting of access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and distinction from OAuth access tokens.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant ACLs.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): access tokens and OAuth threat controls.

**Conclusion:** In Spring Security, **`ROLE_` is the convention for role authorities**, whereas **`SCOPE_` is the converter convention commonly used with OAuth scopes**. `hasRole("ADMIN")` normally looks for **`ROLE_ADMIN`**, while `hasAuthority("SCOPE_orders:read")` requires the exact **`SCOPE_orders:read`**. The two authority types are not interchangeable and are not automatically created by every token. To authorize accurately, **verify the access token first, map claims from a trusted AS/DB, bind issuer/audience/tenant, check scope and role per policy, and then enforce object ACLs**. Following this exact order prevents cross-resource token confusion, role injection, mistaking scopes for admin privileges, and hard-to-debug 403s in Spring Security.
