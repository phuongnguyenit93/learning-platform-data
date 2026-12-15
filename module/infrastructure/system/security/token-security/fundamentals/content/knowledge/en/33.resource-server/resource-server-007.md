# Mapping Claims to Authorities in a Resource Server

A Java API receives a valid JWT access token:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read orders:create",
  "roles": ["order-operator"],
  "tenant_id": "tenant-A",
  "exp": 1893456600
}
```

Yet when a developer writes `hasAuthority("orders:read")`, Spring Security returns `403 Forbidden`. Changing it to `hasRole("order-operator")` fails as well. The developer is puzzled: the token clearly contains `scope` and `roles`, so why is the API rejecting it?

The issue is that **a claim in a token does not automatically become a Spring Security `GrantedAuthority`**. The Resource Server must **verify the access token**, **interpret claims per its contract with the Authorization Server (AS)**, **convert allowed values into authorities**, and only then apply authorities in authorization policies. An authority is *a privilege the system decides to accept from trusted evidence*, not an arbitrary string appearing in JSON.

Within the **Resource server** chapter of **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, this lesson connects the OAuth 2.0/OIDC trust model, JWT/opaque tokens, access/refresh tokens, `iss`, `aud`, `scope`, storage, verification, revocation, and token theft/replay defenses to **Spring Security `GrantedAuthority`**, role-based authorization (RBAC), and attribute-based authorization (ABAC). The goal is to know **which claims to map**, **for whom to map them**, **under which trust policy**, and **when authorities must not be created**.

> **Principle:** **Validate first, map second, authorize last.** Never map authorities from a JWT that was only decoded without verifying signature and audience; never derive API permissions from an ID token; never trust roles or headers self-asserted by clients. Authority mapping turns already-trusted data into **explicitly defined local permissions**.

## 1. The Big Picture: Claims, Authorities, and Authorization

### 1.1. A Claim Is Data; an Authority Is How the Resource Server Interprets It

A **claim** is an attribute inside a JWT or trusted metadata from token introspection, such as:

- `iss`: the issuer that issued the token.
- `sub`: subject scoped to the issuer and token profile.
- `aud`: intended recipient of the token.
- `exp`, `nbf`, `iat`: expiration and issuance timestamps.
- `scope` or `scp`: OAuth scopes granted per profile.
- `client_id`: corresponding OAuth client when included by the profile.
- `roles` or `groups`: roles/groups per **AS-specific contract**, not standard on every OAuth access token by default.
- `tenant_id`, `department`, `entitlements`: organization-specific attributes.

An **authority** in Spring Security is typically a string exposed by `GrantedAuthority.getAuthority()`, for example:

```text
SCOPE_orders:read
SCOPE_orders:create
APP_ORDER_OPERATOR
TENANT_REPORT_VIEWER
```

Authorities are evaluated with `hasAuthority(...)`, `hasAnyAuthority(...)`, or custom authorization managers. Policies must understand what each authority means; **a claim named `admin` does not automatically grant system-wide ADMIN power**.

### 1.2. Trust Flow

```mermaid
flowchart TD
    C["OAuth client: Bearer/DPoP access token"] --> F["Spring Security Resource Server filter"]
    F --> V{"Token validation succeeds?"}
    V -->|"No: signature, issuer, audience, expiry, inactive..."| U["401 Unauthorized"]
    V -->|"Yes"| CL["Verified claims / trusted introspection attributes"]
    CL --> M["Issuer/client/profile-aware authority converter"]
    M --> GA["GrantedAuthority collection"]
    GA --> P{"Authorization policy"}
    P -->|"Missing required authority"| D["403 Forbidden"]
    P -->|"Authority present"| O{"Resource/tenant/owner/business rule"}
    O -->|Denied| D
    O -->|Allowed| H["Controller/service executes operation"]
```

A `403` may stem from misconfigured mapping or missing policy permissions, yet **must never be "fixed" by skipping token validation** or blindly granting broader authorities.

### 1.3. Separating Authentication from Authorization

| Question | Layer of responsibility | Example |
| --- | --- | --- |
| "Is this token genuine, from the right issuer, and meant for this API?" | Authentication / token validation at RS | Verify JWT signature or introspection `active=true`; `iss`, `aud`, `exp` |
| "At what level was the client/user granted access?" | AS issues token and claims | `scope=orders:read` |
| "Which authority does that scope map to in this API?" | **Authority mapping** at RS | `orders:read` → `SCOPE_orders:read` |
| "Which authority does the endpoint require?" | RS authorization policy | GET `/orders` requires `SCOPE_orders:read` |
| "Does this user have permission on order 42 in tenant B?" | Business authorization / object-level check | Subject, tenant, ownership, order status |
| "Were permissions revoked after the token was issued?" | Revocation / entitlement freshness | Short TTL, introspection, policy DB, denylist |

Mapping **does not** replace object-level authorization. Holding `SCOPE_orders:read` permits only *the order-reading operation class*; it does not automatically permit reading **every order across every tenant**.

### 1.4. Identity vs. Authority

`sub` is a subject identifier, **not a role**. `preferred_username`, `email`, and `name` are also neither authorities nor reliable cross-issuer identity keys. In Spring, the default principal name of `JwtAuthenticationToken` typically comes from `sub`; developers can customize display names, yet authorization should rely on **stable issuer+subject** combined with business tenant bindings.

`client_id` identifies an OAuth client, **and does not prove an end user holds an admin role**. With `client_credentials`, the subject/principal may represent a workload/client identity per profile; do not force every access token into a user-profile mold.

## 2. Before Mapping: The Resource Server Must Verify the Token

### 2.1. JWT Access Tokens Must Be Verified, Not Merely Decoded

A JWT has three segments `header.payload.signature`. Anyone holding the token string can Base64URL-decode the payload; **decoding does not prove the claims are trustworthy**. The RS must:

1. Verify the token matches the **access token type/profile** accepted by the RS, never confusing it with an ID token or DPoP proof.
2. Use a **pre-registered issuer/JWKS trust configuration**, never fetching keys from arbitrary URLs injected by an attacker into headers.
3. Verify the signature and `alg` allowlist; reject `alg=none` and algorithm confusion.
4. Check `iss` equals the expected issuer and `aud` contains this RS's resource identifier.
5. Check `exp`/`nbf`, clock skew, and profile conditions like `typ` and `client_id` where needed.
6. Check token revocation/denylists and session/grant state if policy requires freshness beyond offline JWT validation.
7. If the access token is sender-constrained, verify the DPoP/mTLS proof and `cnf` before granting API access.

**Only after the token passes all mandatory validations** should the RS convert claims into authorities for authorization.

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

Never treat a caller-supplied `X-Roles: ADMIN` header as a replacement for `scope`/`roles` from a verified token.

### 2.2. Opaque Tokens via Introspection

An opaque token is typically a handle from which the RS cannot read claims offline. The RS uses **RFC 7662 Token Introspection** under a trust contract to obtain metadata, for example:

```json
{
  "active": true,
  "iss": "https://login.example.test",
  "sub": "user-123",
  "client_id": "shop-web",
  "aud": ["orders-api"],
  "scope": "orders:read orders:create",
  "exp": 1893456600
}
```

Take metadata only from a **configured introspection endpoint** authenticated by the RS over TLS; never accept a JSON body from a browser masquerading as an introspection response. `active=true` alone is **insufficient** if the AS returned an active token for a different audience or the RS did not receive the required scope/issuer; an explicit profile/contract is required.

If introspection times out, treat the state as **unavailable/unknown**—never automatically treat it as `active=true` or generate authorities from unverified data.

### 2.3. Access Tokens Differ from ID Tokens and Refresh Tokens

| Token | Primary recipient | Used as API Resource Server credentials? |
| --- | --- | --- |
| **Access token** | RS per `aud`/resource | **Yes**, per token format/profile and validation |
| **ID token** | OIDC Relying Party to prove authentication event | **No**, never use as an OAuth access token for APIs |
| **Refresh token** | AS token endpoint to obtain new access tokens | **No**, never send to RS as an API bearer |
| **Authorization code** | AS token endpoint for one-time token exchange | **No**, never use as an API token |
| **DPoP proof** | AS/RS to prove sender possession | **No**, does not replace access token; verified alongside bound token |

An ID token may contain `roles` or `groups` for the RP application, yet **an RS must never accept an ID token as an access token** to grant API permissions. An ID token's `aud` is normally the client ID, not the API resource audience.

### 2.4. An Unexpired JWT Does Not Mean Permissions Never Change

An offline-signed JWT carries roles/scopes from issuance time. If an admin revokes a privilege at 10:05 while the token expires at 10:20, an RS checking only signature/`exp` will still see the old role. Freshness options include:

- Short-lived access tokens requiring fresh token issuance when needed.
- Online introspection/authorization checks or session/grant denylists.
- Entitlement/policy DB checks for sensitive operations.
- Revocation events and cache invalidation with explicit SLAs.

**Authority mapping is a snapshot from evidence at request time**, and will not automatically reflect external privilege changes unless the RS checks an updated source.

## 3. Spring Security: Authorities and Default Mapping Mechanisms

### 3.1. `GrantedAuthority` and Naming Conventions

Spring Security represents an authority through `GrantedAuthority`. A simple implementation:

```java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

GrantedAuthority readOrders =
    new SimpleGrantedAuthority("SCOPE_orders:read");

GrantedAuthority operator =
    new SimpleGrantedAuthority("APP_ORDER_OPERATOR");
```

Spring **has no built-in knowledge** of what `APP_ORDER_OPERATOR` permits; your application defines `hasAuthority("APP_ORDER_OPERATOR")` policies and tests them.

### 3.2. Default `scope`/`scp` Mapping in JWT Resource Server

In standard Spring Security OAuth2 Resource Server JWT setups, `JwtGrantedAuthoritiesConverter` reads **standard/framework-supported scope claims** (typically `scope` or `scp`) and generates authorities with the **`SCOPE_` prefix**.

| Access token claim | Example claim value | Typical default authority generated |
| --- | --- | --- |
| `scope` as string | `"orders:read orders:create"` | `SCOPE_orders:read`, `SCOPE_orders:create` |
| `scp` as collection | `["orders:read", "orders:create"]` | `SCOPE_orders:read`, `SCOPE_orders:create` |
| Custom `roles` | `["admin"]` | **Not mapped automatically to `ROLE_admin`** by the default scope converter |
| Custom `groups` | `["finance"]` | **Not turned into roles/authorities** without a custom converter |
| `tenant_id` | `"tenant-A"` | **Not turned into an authority**; enforce via dedicated tenant authorization |

Do not assume the converter *merges both `scope` and `scp`* when both appear; it selects a single well-known claim according to framework logic and configuration. If your system must support both sources, define explicit precedence or merge rules **with conflict checks** and test thoroughly.

### 3.3. `hasAuthority` Differs from `hasRole`

```java
// Exact string inside the authority:
.hasAuthority("SCOPE_orders:read")

// hasRole automatically prepends ROLE_:
.hasRole("ADMIN")  // requires authority ROLE_ADMIN

// Custom non-ROLE_ authority:
.hasAuthority("APP_ORDER_OPERATOR")
```

If the converter generates `SCOPE_orders:read`, then `hasAuthority("orders:read")` **will not match**. If the converter generates `APP_ORDER_OPERATOR`, `hasRole("ORDER_OPERATOR")` **will not match**.

**Never "fix a 403" by adding `ROLE_ADMIN` to every token.** Inspect which authorities the converter actually produced and which authorities the endpoint policy expects—without logging raw tokens.

### 3.4. Authentication Principal in Spring

After verification, a JWT can become a `JwtAuthenticationToken`:

```text
Authentication:
  principal: verified Jwt
  name:      sub (default in many configurations)
  authorities:
    SCOPE_orders:read
    SCOPE_orders:create
  authenticated: true
```

`authenticated=true` means Spring built a trusted `Authentication` via the security chain, **not** that the user holds every permission. Authorization Managers and method security proceed to evaluate authorities and resource context.

### 3.5. Minimal Spring Boot JWT Resource Server Config

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.test
```

This is an **issuer-trust configuration example**, and does not guarantee by itself that the RS checks your API's `aud`. Configure **audience validation** matching your profile and framework version. When the AS changes claim formats, update converters carefully rather than turning arbitrary JSON claims into privileges.

## 4. Example: Proper Scope Mapping in a Resource Server

### 4.1. API Policy

Suppose:

| HTTP request | Required authority | Additional business check |
| --- | --- | --- |
| `GET /api/orders/{id}` | `SCOPE_orders:read` | Subject has access to that order ID |
| `POST /api/orders` | `SCOPE_orders:create` | Client/subject may create orders in that tenant |
| `PATCH /api/orders/{id}` | `SCOPE_orders:write` | Order is still in an editable state |
| `POST /api/orders/{id}/refund` | `SCOPE_orders:refund` and business role if required by policy | Approver authorization, amount limits, step-up |

A scope is a **privilege scope granted by the AS**, not automatically a business role. `orders:refund` may still require approval workflows, monetary caps, and explicit delegation checks.

### 4.2. Spring Security Filter Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:create")
                .requestMatchers(HttpMethod.PATCH, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(
                org.springframework.security.config.Customizer.withDefaults()
            ))
            .build();
    }
}
```

This is a **minimal URL authorization example** in Spring Security 6 lambda DSL style. Path patterns and ordering depend on route matching and matcher order; if `POST /api/orders/{id}/refund` exists, place specific rules before broad ones and ensure sensitive endpoints never fall into `permitAll`. Production applications need issuer/audience validators, proper error handling, CSRF matching the auth model, and business ownership checks.

### 4.3. Results for Two Access Tokens

**Token A:**

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456600
}
```

The converter produces `SCOPE_orders:read`. `GET` order passes the scope check, while `POST` to create an order must return `403` because `SCOPE_orders:create` is missing.

**Token B:**

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "payments-api",
  "scope": "orders:read orders:create",
  "exp": 1893456600
}
```

Even with `scope=orders:read`, Token B has `aud=payments-api`, **not intended for `orders-api`**. The RS must reject it during **token validation (401)** before authority mapping; inspecting scopes and allowing it through would break audience isolation.

## 5. Designing a Clear Authority Vocabulary

### 5.1. Distinguishing Scope, Role, Group, and Entitlement

| Claim type | Question it answers | Example | How the RS uses it |
| --- | --- | --- | --- |
| OAuth `scope`/`scp` | Which operation scopes were granted to the token? | `orders:read` | `SCOPE_orders:read` via converter |
| Business role | Which functional role is assigned to the user/client per issuer/app policy? | `order-operator` | Map to `APP_ORDER_OPERATOR` if issuer is trusted |
| Group | Which team/group does the user belong to? | `finance-team` | Map groups only when group semantics are clearly governed |
| Entitlement | Fine-grained, potentially resource-specific permission | `approve-invoice` | Map as authority or check online depending on freshness |
| Tenant membership | Which tenant does the user belong to? | `tenant-A` | Verify membership and resource tenant; **not just string equality** |
| Subject/actor/client | Who is acting? | `sub`, `client_id` | Identity/ownership/delegation checks; never a role |

### 5.2. Suggested Naming Conventions

```text
SCOPE_orders:read       -> OAuth scope
SCOPE_orders:refund     -> OAuth scope
APP_ORDER_OPERATOR      -> application role
APP_ORDER_APPROVER      -> application role
SYSTEM_REPORT_EXPORTER  -> workload authority per client registration
```

These names are **internal conventions**, not all mandated by OAuth standards. Recommended practices:

- Avoid letting the same `"admin"` string mean different things across APIs or tenants.
- Use clear namespaces/prefixes for authorities coming from different sources.
- Never conflate a global `ROLE_ADMIN` with a local `APP_ORDER_ADMIN`.
- Never grant admin rights just because a claim contains a substring like `"admin"`.

### 5.3. Default Deny and Allowlist Mapping

If a token contains:

```json
{
  "roles": ["order-operator", "unknown-experimental-role"]
}
```

A well-designed converter maps only policy-recognized roles:

```text
order-operator            -> APP_ORDER_OPERATOR
unknown-experimental-role -> no authority granted (or reject if strict schema policy)
```

**Never automatically prepend `ROLE_` to every raw role string of unknown provenance.** When an AS adds a new group or claim, the RS must never implicitly elevate privileges.

## 6. Customizing Converters for `scope`/`scp` in Spring Security

When the AS uses a claim name other than `scope`/`scp`, or the API needs a custom prefix, configure `JwtGrantedAuthoritiesConverter`.

### 6.1. Specifying a Claim Name and Prefix

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter scopeConverter =
        new JwtGrantedAuthoritiesConverter();

    // Example where AS always emits scp as the scope list claim.
    scopeConverter.setAuthoritiesClaimName("scp");
    scopeConverter.setAuthorityPrefix("SCOPE_");

    JwtAuthenticationConverter authConverter =
        new JwtAuthenticationConverter();
    authConverter.setJwtGrantedAuthoritiesConverter(scopeConverter);
    return authConverter;
}
```

Conditions for success:

- The `scp` claim actually has a type supported by the converter (collection or string per configuration and version).
- The name/prefix aligns with controller and method security policies.
- The issuer/client token format is validated properly before the converter runs.
- If the AS emits both `scope` and `scp`, never assume the converter automatically merges them.

### 6.2. Keeping the Default Prefix

Example token:

```json
{
  "scp": ["orders:read", "orders:create"]
}
```

Converter produces:

```text
SCOPE_orders:read
SCOPE_orders:create
```

Endpoint checks:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
```

If a developer sets `scopeConverter.setAuthorityPrefix("")`, policies must change to `hasAuthority('orders:read')`. Changing prefixes is a **policy migration**, not a harmless formatting tweak; every endpoint must be tested.

### 6.3. Scope String vs. Scope Array

For a string:

```json
{ "scope": "orders:read orders:create" }
```

the delimiter is normally a **space**. For an array:

```json
{ "scp": ["orders:read", "orders:create"] }
```

the converter reads the collection directly. Do not split `"orders:read,orders:create"` into two scopes when the AS contract uses space-separated OAuth scope strings; accepting arbitrary delimiters can create unintended authorities.

Some Spring Security versions provide `setAuthoritiesClaimDelimiter(...)` for string-claim converters; check your project's API version. Never depend on a method introduced in a newer framework version without verifying build compatibility.

### 6.4. Avoiding Conflation Between Scope and Role

An AS might issue:

```json
{
  "scope": "roles:read",
  "roles": ["admin"]
}
```

`scope=roles:read` does not mean the client has ADMIN rights—it may grant permission only **to read the list of roles**. Likewise, `roles=["admin"]` is a custom claim that is meaningful only once the API validates issuer, profile, tenant, and proper app-role mapping.

## 7. Custom Converter: Merging Scopes with Allowlisted Roles

An implementation may need both OAuth scopes and business roles. You can combine the default `JwtGrantedAuthoritiesConverter` with a **fixed, strict** mapping for the `roles` claim.

### 7.1. Explicit Mapping Design

```text
Verified JWT:
  scope: "orders:read orders:create"
  roles: ["order-operator", "order-approver"]

Mapping:
  scope orders:read       -> SCOPE_orders:read
  scope orders:create     -> SCOPE_orders:create
  role order-operator     -> APP_ORDER_OPERATOR
  role order-approver     -> APP_ORDER_APPROVER

Unknown role / malformed schema:
  -> Do not generate authority, or reject token if policy is strict
```

### 7.2. Illustrative Java Implementation

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

public final class OrdersAuthorityConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private static final Map<String, String> ALLOWED_ROLES = Map.of(
        "order-operator", "APP_ORDER_OPERATOR",
        "order-approver", "APP_ORDER_APPROVER"
    );

    private final JwtGrantedAuthoritiesConverter scopes =
        new JwtGrantedAuthoritiesConverter();

    public OrdersAuthorityConverter() {
        // Configuration targets a profile that uses only the "scope" claim.
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");
    }

    @Override
    public Collection<GrantedAuthority> convert(Jwt verifiedJwt) {
        Set<GrantedAuthority> result = new LinkedHashSet<>();
        Collection<GrantedAuthority> scopeAuthorities =
            scopes.convert(verifiedJwt);
        if (scopeAuthorities != null) {
            result.addAll(scopeAuthorities);
        }

        Object raw = verifiedJwt.getClaims().get("roles");
        if (raw == null) {
            return List.copyOf(result); // roles optional
        }

        if (!(raw instanceof List<?> roles) || roles.size() > 40) {
            throw new BadCredentialsException(
                "Unexpected roles claim shape"
            );
        }

        for (Object value : roles) {
            if (!(value instanceof String role) || role.isBlank()) {
                throw new BadCredentialsException(
                    "Unexpected role element"
                );
            }
            String authority = ALLOWED_ROLES.get(role);
            if (authority != null) {
                result.add(new SimpleGrantedAuthority(authority));
            }
        }

        return List.copyOf(result);
    }
}
```

**Security properties of this code:**

1. `roles` **is never parsed as an arbitrary JSON object**. Policy accepts only an array of at most 40 non-blank strings; this bound is illustrative and should match the real token profile.
2. Any role **not in `ALLOWED_ROLES`** produces no authority—*deny by default*.
3. `LinkedHashSet` deduplicates authorities and preserves deterministic order helpful for tests; **order does not grant privilege**.
4. Scopes are converted by `JwtGrantedAuthoritiesConverter` with `SCOPE_`; roles use the `APP_` namespace.
5. The converter must run **after** JWT validation; the parameter name `verifiedJwt` holds true only when wired into an authenticated Resource Server chain.
6. If unknown roles must reject the entire token, replace the ignore branch with strict schema validation/rejection; **never fall back to adding an admin role**.

**Limitation:** this code assumes the API trusts only one issuer/profile emitting `roles` with these semantics. If the same JWT processor accepts multiple issuers with differing schemas, never share this converter across them without binding issuer, client, and tenant.

### 7.3. Wiring the Converter into Spring Security

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;

@Configuration
public class OrdersResourceServerConfiguration {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(
            new OrdersAuthorityConverter()
        );
        return converter;
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            JwtAuthenticationConverter converter) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/ops/**")
                    .hasAuthority("APP_ORDER_OPERATOR")
                .requestMatchers("/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(jwt ->
                    jwt.jwtAuthenticationConverter(converter)
                )
            )
            .build();
    }
}
```

**Do not copy two example `SecurityFilterChain` beans into the same application assuming match order works automatically.** In real projects, design either a single chain or multiple chains clearly separated by `securityMatcher` and `@Order` so broad chains never shadow narrow ones. GET/POST/method matchers also need per-endpoint precision.

### 7.4. Converters Must Define Policy for Missing Claims

| Input | Reasonable decision for this API |
| --- | --- |
| Missing `scope` | No `SCOPE_...` created; endpoints requiring scope return 403 |
| `scope=""` | No scope authorities created |
| Missing `roles` | No role authorities created; scopes remain |
| `roles=[]` | No role authorities created |
| `roles=123` | Reject token/mapping for schema violation per strict policy |
| `roles=["order-operator"]` | Maps cleanly to `APP_ORDER_OPERATOR` |
| `roles=["unknown"]` | Grant no privilege; optionally audit schema drift |
| `roles=["admin"]` | Never map automatically to `ROLE_ADMIN` |
| `roles=["order-operator", 42]` | Reject due to invalid element type |
| Huge `roles` array | Reject / enforce size cap to prevent CPU/memory abuse |

An application may choose to **ignore malformed optional claims** instead of rejecting; either way, define the policy explicitly and test against fail-open bugs. **Never default a parse failure to "grant privilege."**

## 8. Checking Issuer, Audience, and Token Profile Before Mapping

### 8.1. Why Configuring `issuer-uri` Alone Is Insufficient for Every RS

One AS may issue tokens for multiple resources:

```text
orders-api
payments-api
profile-api
```

Two tokens with the same issuer and signature:

```json
{"iss":"https://login.example.test","aud":"orders-api","scope":"orders:read"}
```

and:

```json
{"iss":"https://login.example.test","aud":"payments-api","scope":"payments:refund"}
```

should be accepted by different Resource Servers. If `orders-api` checks only issuer and skips audience, it risks accepting tokens **not meant for it**. A converter cannot fix that trust flaw by merely assigning prefixes properly.

### 8.2. Java Validator Adding Audience Validation

Example using Spring Security's `NimbusJwtDecoder` from a **trusted configured JWKS URI**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

public class OrdersJwtValidationConfig {
    private static final String ISSUER =
        "https://login.example.test";
    private static final String TRUSTED_JWKS =
        "https://login.example.test/.well-known/jwks.json";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(TRUSTED_JWKS).build();

        OAuth2TokenValidator<Jwt> audienceValidator = token ->
            token.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token audience is not accepted by orders-api",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audienceValidator
            )
        );
        return decoder;
    }
}
```

**Important notes:**

- `TRUSTED_JWKS` is an illustrative URL; the real URI must come from **trusted issuer registration/discovery** configured beforehand, never from an attacker-supplied JWT `jku` header.
- `JwtValidators.createDefaultWithIssuer` provides default checks per Spring profile/version, yet **never assume it enforces all RFC 9068 rules** (`at+jwt` token type, `client_id`, profile constraints, token binding). Add validators matching the real contract.
- When customizing a decoder, **preserve** signature/`exp`/`nbf`/issuer verification rather than overriding and dropping defaults.
- An AS may emit `aud` as a string or array per JWT profile; `Jwt.getAudience()` normalizes it into a list for checking in Spring.
- Passing audience validation is not enough on its own; scope/role/resource policies and revocation freshness are still required.

### 8.3. Distinguishing `401` and `403`

| Scenario | Recommended outcome | Why |
| --- | --- | --- |
| Missing token on a protected endpoint | `401 Unauthorized` | No authentication evidence |
| Invalid JWT signature, wrong issuer/audience, expired | `401` / `invalid_token` | Token invalid for RS |
| Opaque introspection reports `active=false` | `401` | Inactive token |
| Valid token lacking `SCOPE_orders:read` | `403 Forbidden`; per OAuth Bearer profile may use `insufficient_scope` | Authenticated, insufficient privileges |
| Sufficient scope, invalid tenant/order ownership | `403` or `404` per non-disclosure policy | Business authorization |
| Introspection unavailable/timeout | Never assume active; return appropriate dependency error such as `503` | No trustworthy verdict |

Per RFC 6750, bearer-token errors include `invalid_token` and `insufficient_scope` in `WWW-Authenticate` by context. **Never expose raw tokens or private claims in error details.** A system may choose `404` to hide resource existence per policy without skipping authorization.

## 9. Nested Claims: Realm Roles, Resource Roles, and Groups

Not every AS emits `roles` at the top level. Some IAM providers use nested claims, vendor-specific names, or group ID collections.

### 9.1. Example Profile with Nested Claims

```json
{
  "iss": "https://login.example.test/realms/acme",
  "aud": ["orders-api"],
  "sub": "user-123",
  "scope": "orders:read",
  "realm_access": {
    "roles": ["authenticated-user", "tenant-support"]
  },
  "resource_access": {
    "orders-api": {
      "roles": ["order-operator", "order-approver"]
    },
    "inventory-api": {
      "roles": ["inventory-admin"]
    }
  }
}
```

This illustrates **a Keycloak-style profile**, not a mandatory OAuth 2.0 structure. The `orders-api` Resource Server must not map **every role across every resource** into its own authorities.

### 9.2. What Should Be Mapped?

| Claim path | Example | Decision by `orders-api` |
| --- | --- | --- |
| `scope` | `orders:read` | `SCOPE_orders:read` |
| `realm_access.roles` | `authenticated-user` | Usually not mapped to a privileged authority |
| `realm_access.roles` | `tenant-support` | Map only if the profile defines its meaning and trust |
| `resource_access.orders-api.roles` | `order-operator` | `APP_ORDER_OPERATOR` if allowlisted |
| `resource_access.orders-api.roles` | `order-approver` | `APP_ORDER_APPROVER` if allowlisted |
| `resource_access.inventory-api.roles` | `inventory-admin` | **Never** map into an `orders-api` admin |

An API should define an explicit **resource-specific role source**. An admin role meant for `inventory-api` must never grant admin rights in `orders-api`.

### 9.3. Custom Converter Reading Nested Claims

Java pseudocode for parsing **after JWT verification**:

```java
List<String> extractOrdersRoles(Jwt jwt) {
    Object rawAccess = jwt.getClaim("resource_access");
    if (!(rawAccess instanceof Map<?, ?> resources)) {
        return List.of();
    }

    Object rawOrders = resources.get("orders-api");
    if (!(rawOrders instanceof Map<?, ?> orders)) {
        return List.of();
    }

    Object rawRoles = orders.get("roles");
    if (!(rawRoles instanceof List<?> values) || values.size() > 40) {
        throw new BadCredentialsException(
            "Invalid orders-api roles claim"
        );
    }

    List<String> result = new ArrayList<>();
    for (Object value : values) {
        if (!(value instanceof String role)) {
            throw new BadCredentialsException("Invalid role element");
        }
        result.add(role);
    }
    return List.copyOf(result);
}
```

**This snippet shows only the extractor, not a complete converter.** Real implementations must decide missing/empty claim handling, map roles via an allowlist (`order-operator` → `APP_ORDER_OPERATOR`), enforce size/string-length bounds, and check token profile/issuer/audience; never prepend `ROLE_` directly to raw role strings.

### 9.4. Group Claims Are Not Default Roles

Example:

```json
{
  "groups": ["finance", "support", "users"]
}
```

A `support` group in IAM may include agents supporting multiple products who lack permission to approve refunds. Never map:

```text
groups contains "support" -> ROLE_ADMIN
```

without an owned policy and governance mechanism. You can use a **mapping table**:

```text
(issuer, groupId, appResource, tenantScope)
     -> internal role/entitlement
```

and address: who may edit group memberships, sync delays, nested groups, group overage, claim sizes, and revocation latency.

### 9.5. Claims Across Different IAMs Can Share Names with Different Meanings

A system might receive:

- `scope` string for delegated permissions.
- `scp` array/string per provider profile.
- `roles` for application roles or workload permissions per registration.
- `groups` containing group identifiers that do not directly express API permissions.
- `permissions`, `entitlements`, or URI-namespaced claims.

**Never generalize a claim name into a single security meaning across all issuers.** When supporting multiple AS instances, use **issuer-specific mapping policies** with explicit audience and token-type constraints.

## 10. Multi-Issuer and Multi-Tenant: Identical Role Strings Do Not Imply Identical Privileges

### 10.1. Dangerous Scenario

Two Authorization Servers:

```text
Issuer A: https://login.enterprise-a.test
Issuer B: https://login.enterprise-b.test
```

both emit:

```json
{"roles":["admin"],"sub":"user-123"}
```

Yet `"admin"` at issuer A means team A's admin, while `"admin"` at issuer B means tenant B's admin. If the RS maps every token with `roles=["admin"]` to a global `ROLE_ADMIN`, a user can escalate across tenants or issuers.

### 10.2. Identity Keys Must Include the Issuer

```text
PrincipalIdentity = (trustedIssuer, subject)
TenantContext = (trustedIssuer, tenantId, membership)
ClientContext = (trustedIssuer, clientId, grantType, intendedResource)
```

`sub=user-123` is not a global account key across OPs. Email and username are even less stable because they can change, collide, be reused, or be unverified.

### 10.3. Separate Authority Vocabularies per Issuer / Trust Contract

Suppose:

```text
Issuer A:
    roles.admin -> APP_TENANT_ADMIN (within tenant A only)

Issuer B:
    roles.admin -> not mapped in orders-api
    roles.orders_operator -> APP_ORDER_OPERATOR
```

**If issuer B is not trusted for `orders-api`, the RS must reject the token right in the validator**, rather than mapping empty authorities and letting an authenticated principal reach services.

If both issuers are trusted, Spring Security can use issuer-aware authentication manager resolution via the **multi-tenant JWT Resource Server** model, provided the resolver **restricts issuers to trusted registrations**. Never trust an arbitrary issuer merely because an attacker put `iss` in a JWT.

### 10.4. Trust a Tenant Claim Only When the Issuer Is Authoritative

A JWT:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-B",
  "roles": ["tenant-admin"]
}
```

does not guarantee the user may administer **all data in `tenant-B`** if:

- The claim came from an issuer that does not govern `tenant-B`.
- Tenant membership was revoked after token issuance.
- The API fails to check which tenant the order/payment actually belongs to.
- The claim came from client headers/body rather than a verified token.
- The role is a global app role not scoped to that tenant.

**Role mapping and tenant authorization must share the same trust model.** An authority like `APP_TENANT_ADMIN` is usually **insufficient** unless business checks verify which tenant the user is operating on.

### 10.5. Avoid Authority Explosion by Tenant ID

One design generates thousands of authorities:

```text
ROLE_TENANT_1001_ADMIN
ROLE_TENANT_1002_ADMIN
ROLE_TENANT_1003_VIEWER
...
```

This causes:

- Bloated JWTs/`Authentication` objects, increasing network and memory load.
- Difficulty revoking a single tenant's role.
- Long, hard-to-review policies.
- Risk of leaking topology/tenant identifiers.

It is usually cleaner for authorities to represent **operation-level roles** while checking tenant and owner via an **attribute/entitlement service**:

```text
APP_TENANT_ADMIN
    AND canAdministerTenant(issuer, sub, requestedTenantId)
```

However, if the entitlement cache is stale or the policy service is unavailable, enforce **fail closed and a freshness SLA**; never reduce tenant verification to arbitrary claim string comparisons.

## 11. OAuth Scopes, Business Roles, and ABAC Must Work Together

### 11.1. Three Layers for an Order Read Request

```text
Authentication:
  Is access token valid for orders-api?

Coarse-grained authorization:
  Does Authentication contain SCOPE_orders:read?

Fine-grained authorization:
  Is subject allowed to read this particular order?
  Does order belong to allowed tenant?
  Is sharing/delegation/business state still valid?
```

A request with the right scope for an order in the wrong tenant **must still be denied**.

### 11.2. Method Security Combining Scope and Business Policy

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') " +
        "and @orderAccess.canRead(authentication, #orderId)"
    )
    public OrderDto getOrder(String orderId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(NotFoundException::new);
        return OrderDto.from(order);
    }
}
```

For `@PreAuthorize` to take effect, **method security** must be enabled (e.g., `@EnableMethodSecurity` in Spring Security 6), and the `orderAccess` bean must evaluate permissions using the **verified `Authentication` principal** and actual tenant/resource data from the DB or policy service. `orderAccess` must never trust caller-supplied `tenantId`/`userId` as proof of membership.

### 11.3. Why Endpoint Checks Alone Are Not Enough

Suppose:

```text
Token: user-123, SCOPE_orders:read, tenant-A
Request: GET /api/orders/order-999
DB: order-999 belongs to tenant-B
```

If the controller checks only `hasAuthority('SCOPE_orders:read')`, the user can read tenant B's order if the repository queries by ID without filtering by tenant. Object-level policy is required:

```sql
SELECT *
FROM orders
WHERE order_id = :orderId
  AND tenant_id = :trustedTenantId;
```

This is an illustrative query only; if users have multi-tenant access or delegation, policies must check actual memberships and entitlements. Never take `tenant_id` from a query parameter without validating membership.

### 11.4. Check Permissions Immediately Before Sensitive Side Effects

For refunds or privilege changes, you may need:

- Sufficient token scope and valid approver role.
- Resource belonging to an allowed tenant/organization.
- Amount under limits, approval sequence, and segregation of duties.
- Authentication freshness / step-up if required by policy.
- Transaction-level authorization recheck right before commit if entitlements can change rapidly.
- Business idempotency so retries do not execute twice.

**`SCOPE_orders:refund` does not mean "consent exists for any arbitrary refund."** Scopes are coarse-grained; the RS remains responsible for business authorization.

### 11.5. RBAC vs. ABAC — Not Rivals

| Mechanism | Input | Question it answers |
| --- | --- | --- |
| **OAuth scopes** | Verified `scope`/`scp` | Is the token allowed to call this kind of API? |
| **RBAC** | App roles from trust policy | Which functional role group does the principal belong to? |
| **ABAC/ReBAC** | Subject, tenant, resource owner, relation, amount, time, risk | Is the principal authorized on **this specific object and context**? |
| **Transaction authorization** | Step-up, multi-approval, business rules | Are all conditions met to execute this sensitive action? |

A resilient system typically combines **scope + role (where needed) + object policy**, rather than cramming transient permissions into `ROLE_...` strings.

## 12. Client Credentials, User Delegation, and Actor Claims

### 12.1. Machine-to-Machine Tokens Differ from User Tokens

With OAuth `client_credentials`:

```json
{
  "iss": "https://login.example.test",
  "aud": ["reports-api"],
  "client_id": "daily-exporter",
  "scope": "reports:export",
  "exp": 1893456600
}
```

This typically represents a **service principal** with no human user subject in the usual sense. If the RS accepts the token and maps `SCOPE_reports:export`, it must still check client/grant/profile, workload identity, and resource policies.

**Never assume a service has access to `user-123`'s data** just because a `client_credentials` token carries `scope=reports:export`. A backend acting for a user requires explicit delegated authorization or an authorized service-principal policy.

### 12.2. Never Map a Client ID into a User Role

```text
client_id = "admin-console"
```

does not automatically grant `ROLE_ADMIN`. A client name comes from registration; only an AS/RS-governed **client-specific entitlement policy** dictates what the workload may do.

If `client_id=admin-console` lacks the right scope or admin entitlement, an endpoint requiring `APP_ORDER_APPROVER` must still deny it.

### 12.3. Delegated Tokens and Token Exchange

Systems using **RFC 8693 Token Exchange** or delegation may carry context about:

- The ultimate subject.
- The acting service or actor.
- The scopes, audience, and resources granted to the token.
- Delegation bounds and which permissions the actor may exercise.

For example, an `act` claim or token-exchange metadata can describe the actor chain per profile, yet **must never automatically grant `service-A` all permissions of the subject**. The RS must enforce actor policy, trust source, audience, scope, delegation limits, and resource ownership.

### 12.4. User vs. Service Identity in Audits

A strong audit log (containing no raw tokens) might record:

```text
trusted_issuer: https://login.example.test
subject:       user-123 (if present)
client_id:     admin-console
actor:         proxy-service-A (if delegated)
audience:      orders-api
operation:     refund:request
resource_id:   order-42
decision:      DENY
reason:        missing_required_approver_role
```

Avoid logging only `username` or `ROLE_ADMIN` without issuer/tenant/resource context; investigating privilege bugs becomes very hard.

## 13. Mapping Authorities from Opaque Token Introspection

### 13.1. Why Not Use `JwtAuthenticationConverter` Directly?

In an OAuth2 Resource Server using opaque tokens, Spring Security typically invokes `OpaqueTokenIntrospector` to obtain an **`OAuth2AuthenticatedPrincipal`** with attributes and authorities. This is a **different pipeline from a JWT decoder**:

```mermaid
flowchart LR
    A["Bearer opaque access token"] --> I["Trusted AS introspection endpoint"]
    I --> V{"active / issuer / audience / expiry valid?"}
    V -->|"No"| N["401 / fail closed"]
    V -->|"Yes"| AT["Trusted OAuth2AuthenticatedPrincipal attributes"]
    AT --> MC["Opaque authority policy mapping"]
    MC --> G["GrantedAuthority collection"]
    G --> O["Spring AuthorizationManager + object policy"]
```

Never feed an opaque token into Base64URL JWT decoding to read `roles`. Metadata is trustworthy only when retrieved by an **AS-authorized introspection client** over TLS with contract-validated responses.

### 13.2. Introspection Results Need More Than `active=true`

```json
{
  "active": true,
  "iss": "https://login.example.test",
  "aud": ["orders-api"],
  "sub": "user-123",
  "client_id": "shop-web",
  "scope": "orders:read orders:create",
  "roles": ["order-operator"],
  "exp": 1893456600
}
```

**RFC 7662 defines standard fields and allows extensions**, yet does not guarantee every AS includes `iss`, `aud`, and `roles` in every response. If the RS needs audience/issuer to construct authorities, **an explicit introspection profile contract is required**. Never fall back to "missing audience = valid for all APIs."

### 13.3. Policy-Enforcing Delegating Introspector

The Java snippet below wraps an `OpaqueTokenIntrospector` configured elsewhere as a **trusted delegate**. Never send introspection requests to URLs taken from a token.

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersOpaqueIntrospector
        implements OpaqueTokenIntrospector {

    private static final String ISSUER =
        "https://login.example.test";
    private static final String AUDIENCE = "orders-api";
    private static final Set<String> KNOWN_SCOPES = Set.of(
        "orders:read", "orders:create", "orders:write"
    );

    private final OpaqueTokenIntrospector trustedDelegate;

    public OrdersOpaqueIntrospector(OpaqueTokenIntrospector delegate) {
        this.trustedDelegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate already handled introspection protocol, client auth,
        // TLS, and inactive responses from the AS.
        OAuth2AuthenticatedPrincipal p =
            trustedDelegate.introspect(token);

        Object rawIssuer = p.getAttribute("iss");
        if (!ISSUER.equals(rawIssuer)) {
            throw new BadOpaqueTokenException("Issuer not accepted");
        }

        Object rawAudience = p.getAttribute("aud");
        boolean hasAudience =
            (rawAudience instanceof String value
                && AUDIENCE.equals(value))
            || (rawAudience instanceof Collection<?> values
                && values.contains(AUDIENCE));
        if (!hasAudience) {
            throw new BadOpaqueTokenException("Audience not accepted");
        }

        // Example internal profile accepts scope only as a string.
        Object rawScope = p.getAttribute("scope");
        if (!(rawScope instanceof String scopes)) {
            throw new BadOpaqueTokenException("Invalid scope format");
        }

        Set<GrantedAuthority> mapped = new LinkedHashSet<>();
        for (String scope : scopes.trim().split("\\s+")) {
            if (KNOWN_SCOPES.contains(scope)) {
                mapped.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope)
                );
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            p.getName(),
            p.getAttributes(),
            List.copyOf(mapped)
        );
    }
}
```

**Limitations of this example:**

- **`trustedDelegate` must be constructed separately per AS registration** with client credentials, TLS, and expected issuer; never accidentally inject `OrdersOpaqueIntrospector` into itself causing infinite recursion.
- This converter **maps only allowlisted scopes**; supporting roles requires policy and validation equivalent to Section 7.
- Missing/malformed `scope` is rejected per this example profile; another app might allow public requests with empty authorities, yet **protected APIs** must deny per policy.
- In reality an AS may return `scope` as an array; lock down the contract rather than forcing a string converter when the provider emits collections.
- Never trust `active=true` alone when client/issuer/audience bindings required by RS policy are absent.
- Preserving `p.getAttributes()` in the principal does not make every attribute an authority; `AuthorizationManager` evaluates only the mapped collection.

### 13.4. Spring Security Opaque Token Configuration

```java
@Bean
SecurityFilterChain opaqueApiSecurity(
    HttpSecurity http,
    OrdersOpaqueIntrospector introspector
) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(introspector)
            )
        )
        .build();
}
```

This is an **alternative to the JWT resource server chain**, not meant to run alongside the earlier JWT chain directly. If an RS must support **both JWT and opaque tokens**, design safe resolver/profile detection rather than taking any bearer string, guessing its type by parsing, and skipping validation. Many systems standardize on a single token format per issuer/resource to keep trust simpler.

### 13.5. Introspection Caching and Role Freshness

Caching `OAuth2AuthenticatedPrincipal` reduces AS calls, yet also caches **authorities from an old snapshot**. If an admin revokes `orders:write`, the RS may keep serving cached `active=true` with old scopes/roles until the entry's TTL expires.

Requirements:

- Cache TTL must not exceed `exp` or revocation/role-freshness requirements.
- Invalidate by grant/session/subject on trusted revocation events where supported.
- Distinguish `INACTIVE` from `UNAVAILABLE`; never fail open on AS timeouts.
- Scope cache keys by issuer and client context rather than using a single opaque handle across AS/resource trust boundaries.
- Never store raw tokens in public logs or cache keys; use protected keyed lookups or fingerprints when needed.

## 14. Do Authorities Change After Token Issuance?

### 14.1. Privileges at Issuance Time vs. Current Privileges

Suppose:

```text
09:00 AS issues access token T:
      scope=orders:read
      roles=order-approver
      exp=09:15

09:05 Admin revokes user's order-approver role.

09:06 User sends T to RS:
      signature/exp still valid
      roles inside T unchanged
```

If the RS validates JWTs offline and maps `roles`, authority `APP_ORDER_APPROVER` can keep appearing until token expiration. This is **stale authorization**; a pure Java converter cannot detect changes in the DB or AS.

### 14.2. Freshness Options

| Approach | Strength | Limitation |
| --- | --- | --- |
| Short-lived JWT + refresh grant policy | Fewer round trips at RS | Old privileges persist for TTL |
| Opaque introspection with short cache | Centralized AS active-state check | Latency, AS dependency, cache staleness |
| JWT + denylist / session version | Faster revocation of specific tokens/sessions | Needs shared state/distribution and cache invalidation |
| Online authorization/policy check at use time | Fresher entitlements | Latency/availability; must fail closed |
| Event-driven entitlement cache invalidation | Lower online dependency | Event lag/loss, replay/out-of-order delivery |
| Re-authentication / step-up for sensitive actions | Higher assurance at action time | Does not replace resource permissions or grant revocation |

A low-sensitivity public read API can tolerate a different TTL than a refund or IAM privilege-grant API. **No single universal TTL** fits every business workflow.

### 14.3. Mapping Errors from Stale Group Membership

Suppose a system maps `groups=["finance-team"]` to `APP_APPROVER`. The user is removed from `finance-team` at the IdP, yet their unexpired token still holds `groups`. Without online policy checks or short TTLs, the user retains the old authority.

For sensitive permissions:

- Define the **source of truth** for groups/roles and update SLAs.
- Map claims only when freshness matches risk tolerance, or re-check entitlements online.
- Ensure caches are not used past revocation SLAs.
- Maintain audits, user/issuer/tenant correlation, and steps to revoke affected tokens/grants.

### 14.4. Logout Does Not Automatically Revoke All JWT Authorities

A user logging out of an RP and deleting cookies does not alter an already-copied JWT access token. Offline RSs can keep accepting token T until `exp` unless denylists or online state checks exist. Therefore, **never advertise "logout ⇒ all authorities stop immediately"** unless tokens, RSs, and sessions actually enforce it.

## 15. Authority Mapping and Defense Against Token Theft/Replay

### 15.1. A Stolen Token Still Generates the Same Authorities

A stolen **bearer access token** replayed to the RS carries the exact same `scope` and `roles`. If the RS verifies only JWT signature/claims/authorities, the attacker obtains **all privileges for which the token remains valid**. Accurate mapping does not prove the sender is legitimate.

**Complementary defenses:**

- TLS; keep tokens out of query strings, logs, and unnecessary browser storage.
- Short expiration, narrow audience, minimal scope.
- DPoP-bound or mTLS-bound access tokens when client and RS support them; verify `cnf` and proof/certificate.
- Revocation, denylists/introspection, and response playbooks when token theft is detected.
- Least-privilege authorization at object/tenant level, rate limits, and anomaly detection.

### 15.2. DPoP and Authority Mapping Are Two Separate Things

With DPoP:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <access-token>
DPoP: <signed-proof-jwt>
```

The RS must verify:

```text
Access token:
  signature/iss/aud/exp/scope/profile
  cnf.jkt bound to DPoP proof public key

DPoP proof:
  typ/signature/key thumbprint
  htm, htu, iat, jti, ath
  nonce if configured
  replay detection for proof jti

Authority mapping:
  scope orders:read -> SCOPE_orders:read

Authorization:
  SCOPE_orders:read AND permitted order ownership
```

**Never map authorities from a `scope` claim inside a DPoP proof.** The proof demonstrates sender possession, **not an access token authorization grant**.

### 15.3. mTLS and Issuer/Client Binding

With certificate-bound tokens, the RS/gateway must verify the mTLS peer certificate and match `cnf.x5t#S256` against the token. **Never trust an `X-Client-Cert` sent by an internet caller.** After verifying sender binding, map authorities from the verified token/introspection and still check scopes and tenant.

### 15.4. OAuth Token Exchange and Confused Deputy

When service A exchanges a token to call service B per RFC 8693, RS B must verify:

- The new token was issued **for `aud=service-B`**, never reusing a raw token meant for service A.
- Scopes, roles, and actor delegation carry B-specific meaning.
- AS policy prevents the actor from escalating privileges beyond delegated scopes.
- B's mapping never blindly copies `ROLE_ADMIN` from A's identity context.

A downstream service trusting roles passed by a gateway or actor in plain headers risks **confused-deputy / privilege escalation**, even if the original token was verified properly at the gateway.

## 16. Gateways and Microservices: Whose Authorities Are They?

### 16.1. Never Let Clients Inject Permissions via Unprotected Headers

Dangerous example:

```http
GET /api/admin/refunds HTTP/1.1
Host: orders.example.test
Authorization: Bearer <token>
X-User-Id: user-123
X-User-Roles: ADMIN
```

If a backend trusts `X-User-Roles` from direct callers, an attacker can grant themselves admin rights. A gateway may verify tokens and propagate identity/authorities downstream **only across a protected trust boundary**:

- The gateway strips/overwrites inbound identity headers from the internet.
- Service-to-service mTLS and an allowlisted gateway identity prevent direct bypass.
- When propagation is needed, use signed internal assertions/tokens with dedicated audience, short expiry, issuer trust, and an explicit claim contract.
- Sensitive backends can verify the access token or properly exchanged internal token themselves.
- Service B maps authorities **per B's business policy**, rather than copying every role from A.

### 16.2. Check Audience at Every RS

```text
Client -> Gateway (aud=public-api)
Gateway -> orders-api (aud=orders-api or trusted assertion)
Gateway -> payments-api (aud=payments-api or trusted assertion)
```

If a bearer token only carries `aud=public-api`, downstream `payments-api` must not automatically accept it without an explicit trust/delegation architecture. Having the gateway verify the signature does not rewrite the token's audience.

### 16.3. A Shared Security Library Does Not Mean Shared Authority Semantics

A central library can safely share:

- JWT signature/issuer/audience validators.
- DPoP/mTLS proof validation.
- Typed claim extraction and schema checks.
- Common audit and error handling.

However, **role-to-authority mapping** still needs resource-specific configuration. `admin` in the finance service may have nothing to do with `admin` in the IAM service. Reusing a single global `ROLE_ADMIN` without namespacing can grant unintended privileges.

## 17. Case Study 1: Orders API Receives a JWT with Valid Scope but Wrong Tenant

### 17.1. Context

```text
Authorization Server:
  https://login.example.test

Resource Server:
  orders-api

Tenant:
  tenant-A, tenant-B

API:
  GET /api/orders/{orderId}
  POST /api/orders
  POST /api/orders/{orderId}/refund
```

Token T:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": "orders:read orders:create",
  "roles": ["order-operator"],
  "tenant_id": "tenant-A",
  "exp": 1893456600
}
```

After signature/issuer/audience/lifetime validation, the converter produces:

```text
SCOPE_orders:read
SCOPE_orders:create
APP_ORDER_OPERATOR
```

### 17.2. Request A: Reading an Order in `tenant-A`

```http
GET /api/orders/order-42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <T>
```

The RS verifies `SCOPE_orders:read`, and DB/policy confirms `order-42.tenant_id=tenant-A` with valid user membership → **permitted if all other checks pass**.

### 17.3. Request B: Reading an Order in `tenant-B`

```http
GET /api/orders/order-99 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <T>
```

`SCOPE_orders:read` **is still present**, yet `order-99` belongs to `tenant-B` and the user lacks membership or delegated permission. The RS must return **403 or 404 per non-disclosure policy**, never allowing reads merely because of the coarse authority.

### 17.4. Request C: Refund

```http
POST /api/orders/order-42/refund HTTP/1.1
Host: orders.example.test
Authorization: Bearer <T>
Idempotency-Key: refund-42-001
Content-Type: application/json

{"amount":250000,"currency":"VND"}
```

The token lacks `SCOPE_orders:refund` and `APP_ORDER_APPROVER`, so even though the user holds `APP_ORDER_OPERATOR`, **refund is denied**. Never map `order-operator` to approver just to make a test pass.

### 17.5. What If `roles` Is Modified in the Request Body?

The client adds:

```json
{"amount":250000,"roles":["order-approver"]}
```

Authorities do not change: roles in the **request body** are caller-asserted input, not claims from a verified access token. If an administrative endpoint truly updates roles, **that endpoint requires its own admin authorization, transactions/audits, and authoritative policy source**.

## 18. Case Study 2: Migrating from Scope to IAM Provider Roles

### 18.1. Before Migration

The old AS issued:

```json
{
  "scope": "orders:read orders:write",
  "roles": ["ORDER_MANAGER"]
}
```

The RS used Spring Security defaults:

```text
SCOPE_orders:read
SCOPE_orders:write
```

`roles` was not mapped by the default converter. An endpoint annotated with:

```java
@PreAuthorize("hasRole('ORDER_MANAGER')")
```

requires `ROLE_ORDER_MANAGER`, so returning `403` is **consistent with the configuration**, not a JWT signature bug.

### 18.2. After Migration

The new AS issues:

```json
{
  "scp": ["orders:read", "orders:write"],
  "resource_access": {
    "orders-api": {
      "roles": ["order-operator"]
    }
  }
}
```

Safe migration steps:

1. Identify the profile, issuer, `aud`, and where signed role claims reside.
2. Choose a converter reading array `scp` and resource roles strictly from `resource_access.orders-api.roles`.
3. Map explicitly `order-operator` → `APP_ORDER_OPERATOR`.
4. Keep the `SCOPE_` prefix or migrate policies with versioning and tests.
5. Test both old and new token formats during the **rollout window** if the AS issues both in parallel; never leave unknown schemas accepted indefinitely.
6. Canary deploy, watch `403` missing-authority metrics, audit schema drift, and monitor for false-positive privileges.
7. Remove the legacy compatibility path once all old access tokens expire and the AS finishes migrating.

### 18.3. Danger of Fixing Code Just to "Stop Getting 403"

**Wrong:**

```java
String roles = jwt.getClaimAsString("roles");
return Set.of(new SimpleGrantedAuthority("ROLE_ADMIN"));
```

This grants admin irrespective of actual role values—a severe privilege escalation.

**Right:** strict schema converter + issuer/resource-aware allowlist; deny unknown; endpoint policies check both app authorities and object access.

## 19. Case Study 3: Backend Jobs Using `client_credentials`

### 19.1. Workload Token

A service `invoice-exporter` calls `reports-api` via client credentials:

```json
{
  "iss": "https://login.example.test",
  "aud": ["reports-api"],
  "client_id": "invoice-exporter",
  "scope": "reports:export",
  "exp": 1893456600
}
```

The RS can map:

```text
SCOPE_reports:export
```

via the scope converter and additionally check **client registration, tenant, and workload permissions**. Never assign:

```text
ROLE_USER
ROLE_FINANCE_ADMIN
```

simply because the service "exports invoices" or because the access token lacks a human `sub`.

### 19.2. Valid Request Under Workload Permission

```http
POST /api/reports/export HTTP/1.1
Host: reports.example.test
Authorization: Bearer <service-access-token>
Content-Type: application/json

{"reportType":"monthly-invoices","tenantId":"tenant-A"}
```

If the workload is permitted to export only `tenant-A`, the RS must validate `tenantId` in the request **against trusted client entitlements/policy** rather than letting the client pass `tenant-B` to broaden access.

### 19.3. Token Issued for Another Service

A token with `aud=orders-api, scope=orders:read` must not be accepted at `reports-api` even if code could map `SCOPE_orders:read`. Audience validation must reject it first.

### 19.4. Token Exchange and Actor Chain

If a job receives delegated user access and exchanges it for a token targeting `reports-api`:

- The new token must have `aud=reports-api`.
- The new token's scopes must not exceed delegated permissions or AS policy.
- Actor/workload identity must be recognized by the RS from a trusted source.
- If the report contains private user data, enforce resource/tenant authorization and consent/grant semantics.

**Never use `client_credentials` to impersonate a user**, and never blindly map `client_id=invoice-exporter` to full read access across every tenant's invoices.

## 20. Unit Testing and Integration Testing Authority Mapping

### 20.1. Converter Unit Tests: Directly Asserting Authority Strings

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

class OrdersAuthorityConverterTest {

    private final OrdersAuthorityConverter converter =
        new OrdersAuthorityConverter();

    @Test
    void scopeAndRoleAreMappedThroughDistinctNamespaces() {
        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .claim("scope", "orders:read orders:create")
            .claim("roles", List.of("order-operator"))
            .build();

        Set<String> names = converter.convert(jwt).stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());

        assertThat(names).containsExactlyInAnyOrder(
            "SCOPE_orders:read",
            "SCOPE_orders:create",
            "APP_ORDER_OPERATOR"
        );
    }

    @Test
    void unknownRoleDoesNotBecomeAdministrator() {
        Jwt jwt = Jwt.withTokenValue("unit-test-only")
            .header("alg", "RS256")
            .claim("scope", "orders:read")
            .claim("roles", List.of("admin", "some-unknown-role"))
            .build();

        Set<String> names = converter.convert(jwt).stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());

        assertThat(names).contains("SCOPE_orders:read");
        assertThat(names).doesNotContain(
            "ROLE_ADMIN", "APP_ORDER_APPROVER"
        );
    }
}
```

**Limitation:** `Jwt.withTokenValue(...)` in a unit test builds a `Jwt` object to test the **converter**; it **does not verify signature, token expiration, issuer, or audience**. This is not an end-to-end Resource Server authentication test.

### 20.2. Integration Tests: Covering Full HTTP and JWT Validation

In Spring Security Test, `MockMvc` supports request post-processors such as `jwt()`:

```java
// Illustrative example for testing URL authorization.
mockMvc.perform(get("/api/orders/order-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
    .andExpect(status().isOk());
```

**Extremely important:** `jwt().authorities(...)` **injects prebuilt authorities and bypasses the real converter**; therefore, this test covers only URL/method authorization and **does not prove claim mapping or JWT signature validation works**.

To test the entire chain:

- Mock a `JwtDecoder` returning **scenario-specific verified `Jwt` objects**, or use an integration profile with a test AS signer/JWKS.
- Let the **real `JwtAuthenticationConverter`** execute rather than injecting authorities directly.
- Add tests confirming invalid signature/issuer/audience/lifetime returns 401.
- Add tests confirming valid claims missing scope/role return 403.
- Add tests confirming missing owner/tenant entitlement returns 403/404.
- For opaque tokens, mock a trusted introspector returning `active=true/false` and varied claim shapes, alongside full endpoint integration tests.
- When using DPoP/mTLS, test token confirmation binding and proof/certificate checks, not scopes alone.

### 20.3. Testing Method Security Separately

A controller might pass `hasAuthority("SCOPE_orders:read")`, yet a service method could be invoked via another path (scheduler, direct call, another controller). For durable protection, combine:

- `@EnableMethodSecurity` with `@PreAuthorize` on **public service methods** intercepted by Spring proxies.
- Domain authorization in the service and data-access layer.
- Tests for both normal invocations and potential internal self-invocation / proxy-bypass paths.

Never allow internal callers to silently bypass all security simply because endpoint A checked a scope on one route.

## 21. Test Matrix for Mapping Claims to Authorities in a Resource Server

### 21.1. Mapping Schema and Authority Naming

| Test case | Access token claim/setting | Expected result |
| --- | --- | --- |
| Standard scope string | `scope="orders:read orders:create"` | Produces exact two `SCOPE_...` authorities |
| Empty scope string | `scope=""` | Grants no scope authorities |
| Missing scope | Neither `scope` nor `scp` | Scope-protected endpoints deny access |
| Array scope per profile | `scp=["orders:read"]` | Mapped when converter is configured for it |
| Wrong scope delimiter | `"orders:read,orders:create"` | Does not split into two scopes if contract uses spaces |
| Scope casing | `"Orders:Read"` | Does not silently lowercase to `orders:read` when case-sensitive |
| Duplicate scopes | `"orders:read orders:read"` | Deduplicates authorities per policy without inventing new rights |
| Both `scope` and `scp` present | Two different sets | Applies agreed precedence/merge rules without escalating rights |
| Valid top-level role | `["order-operator"]` | `APP_ORDER_OPERATOR` |
| Valid approver role | `["order-approver"]` | `APP_ORDER_APPROVER` |
| Unknown role | `["experimental-admin"]` | Never mapped automatically to admin |
| Wrong-type roles claim | `roles=123` | Reject or deny per strict schema policy |
| Role array containing number | `["order-operator", 42]` | Reject per strict schema policy |
| Map instead of role list | `roles={"admin":true}` | Not read as a valid role |
| Huge role array | Tens of thousands of elements | Size guard/reject to prevent memory DoS |
| Repeated role | `["order-operator", "order-operator"]` | Does not create meaningful duplicate authorities |
| Differing role casing | `"ADMIN"` vs. `"admin"` | Never matches via arbitrary substring or case folding |
| `hasAuthority` with right prefix | `SCOPE_orders:read` | `hasAuthority('SCOPE_orders:read')` passes |
| `hasAuthority` missing prefix | `orders:read` | Fails if converter emits `SCOPE_...` |
| `hasRole('ADMIN')` | Has `ROLE_ADMIN` | Passes if role and policy match |
| `hasRole('ADMIN')` with `APP_ORDER_OPERATOR` | Different namespace | Fails |
| `sub` is `"admin"` | `sub="admin"` | Does not generate `ROLE_ADMIN` |
| `email` has `"admin"` substring | `email="admin@..."` | Does not generate admin authority |
| `client_id` named `admin-console` | No app-role entitlement | Does not grant admin |

### 21.2. Trust, JWT, and Opaque Tokens

| Test case | Scenario | Expected result |
| --- | --- | --- |
| Valid JWT signature | Right issuer/audience/expiry | Proceeds to authority converter |
| Invalid JWT signature | Attacker alters `roles` | Reject token before converter |
| `alg=none` | No valid signature | Reject |
| Unknown JWKS `jku` header | Attacker URL | Never fetch arbitrary keys |
| Wrong issuer | AS-B sends token to RS trusting only AS-A | 401 |
| Wrong audience | Token `aud=payments-api` hits `orders-api` | 401; never map scopes despite identical names |
| Expired token | `exp` in the past | 401 |
| Future `nbf` token | Not-before not yet reached | 401 |
| Wrong access token profile | ID token sent in `Authorization` | Reject per token type/audience |
| Refresh token sent to RS | Token-endpoint credential sent as API token | Reject |
| DPoP proof sent as access token | Proof JWT instead of AT | Reject |
| Array `aud` | Contains `orders-api` among allowed resources | Validate audience; check scopes separately |
| String `aud` | `orders-api` | Accepted by profile validator where appropriate |
| Allowlisted issuer with wrong audience | Valid AS token for another API | Still 401 |
| Unknown multi-issuer token | Unregistered `iss` | Never auto-fetch JWKS or trust issuer |
| Opaque `active=true` | Right issuer/aud/scope per contract | Map from trusted introspection attributes |
| Opaque `active=false` | Revoked/expired token | 401; retain no authorities |
| Opaque introspection timeout | No verdict | Fail closed / dependency unavailable |
| Opaque missing required `aud` | Provider omits resource metadata | Reject or run contract-specific check; never auto-allow |
| Malformed opaque `scope` | Claim has wrong profile type | Never grant authority via unsafe cast |
| Stale opaque cache after role revoke | Cached principal still holds role | Test detects revocation freshness gap |
| Stale access-token cache | JWT/opaque revoked, cache warm | Never promise instant revocation outside SLA |

### 21.3. Nested Roles, Issuer, Client, and Tenant

| Test case | Data | Expected result |
| --- | --- | --- |
| `resource_access.orders-api.roles` | `order-operator` | Maps allowlisted orders role |
| `resource_access.inventory-api.roles` | `inventory-admin` | Never grants admin on `orders-api` |
| `realm_access.roles` | `tenant-support` | Mapped only under explicit trust policy |
| Uncontracted `groups` | `["finance"]` | Never implies approver |
| Stale group membership | User removed from group | Online policy/TTL/revocation per SLA |
| Pairwise subject | Same user has different `sub` across issuers | Never auto-merge identities |
| Issuers A/B with same `sub` | `user-123` at two OPs | Distinct principal identities |
| Issuers A/B with same `admin` role | `roles=["admin"]` | Apply issuer-specific mapping |
| Token `tenant-A`, object `tenant-B` | Valid `SCOPE_orders:read` | Object authorization denies |
| Token has `tenant-admin` role, unknown tenant | Unverified membership | Role never bypasses tenant policy |
| Borrowing another client's rights | `client_id` policy mismatch | Reject/restrict per contract |
| Userless `client_credentials` | Valid service principal | Never invent user roles |
| Actor `act` lacking delegation | Service acting for user | Cannot exceed delegated audience/scope |
| Token exchange wrong audience | New token not for this RS | RS rejects |
| Spoofed gateway `X-User-Roles: ADMIN` | Attacker sets header | Backend ignores/rejects |
| Gateway identity context missing mTLS | Header from unknown source | Never accept as authenticated principal |
| Stale multi-region policy cache | Tenant role revoked, pod B stale | Bounded lag / fail closed per policy |

### 21.4. API Authorization and Operations

| Test case | Endpoint/scenario | Expected result |
| --- | --- | --- |
| GET order, right scope, right owner | `SCOPE_orders:read` | 200 when all conditions pass |
| GET order, missing scope | Valid token lacking read | 403 |
| GET order, wrong owner | Valid scope, another user's order | 403/404 per policy |
| POST order, missing create scope | Token has only `orders:read` | 403 |
| Refund, has scope without approver role | `orders:refund` insufficient | 403 |
| Refund, has approver, over amount limit | Token/role right | Denied by business policy |
| Two-step approval | User approves own created transaction | Denied by segregation of duties |
| JWT expires after CORS preflight passes | Browser passed CORS | Actual API returns 401 |
| Logout with unexpired old token | Offline JWT RS | Revocation gap measured against SLA |
| Replayed access token lacking DPoP key | DPoP-bound AT | Rejected for sender mismatch |
| DPoP proof `jti` replay | Same proof twice | Reject proof replay; never grant privileges from proof |
| Wrong mTLS cert | Token bound to different certificate | Reject |
| Method security disabled | `@PreAuthorize` inactive | Integration test catches it |
| Service self-invocation | Bypasses Spring AOP proxy | Domain guard/transaction check still enforces |
| Internal service direct call | Skips controller filter | Service/policy check protects resource |
| JWT converter unit test | `Jwt.withTokenValue` unsigned test object | Verifies mapping only; never mistaken for signature test |
| MockMvc `jwt().authorities(...)` | Injects synthetic `GrantedAuthority` | Tests URL rules; does not claim converter was tested |
| Introspection cache outage | AS timeout / circuit breaker open | Never creates broad fallback authorities |
| Unknown role after AS migration | New claim value | No privilege escalation; alert schema drift |
| Role rename rollout | Old/new tokens coexist | Controlled mapping/version policy |
| Security debug logging | Token sent in API request | Never logs raw bearer/refresh tokens or PII |

### 21.5. Intentional Fault-Injection and Negative Scenarios

To prove policies never fail open:

1. Make AS introspection return `503`/timeout and confirm the RS never maps authorities from empty or stale responses arbitrarily.
2. Perform both valid and invalid JWKS rotations, confirming the RS pulls keys solely from configured issuers.
3. Issue a validly signed JWT with the wrong `aud`; confirm `JwtAuthenticationConverter` **is never used to legitimize** cross-resource tokens.
4. Send a huge `roles` JSON array, unexpected nested objects, or numeric elements to exercise schema guards.
5. Disable `@EnableMethodSecurity` in a test fixture and verify a service method would otherwise execute without role checks.
6. Change tenant membership between initial check and commit to test authorization freshness/transaction policy on sensitive endpoints.
7. Test direct backend access bypassing the gateway, spoofing identity/role headers, and confirming zero privilege escalation.
8. Test logout/revocation with offline JWTs and cached opaque tokens to measure actual lag before the RS rejects old roles.

## 22. Common Anti-Patterns

| Anti-pattern | Consequence | Right approach |
| --- | --- | --- |
| Decoding JWT and mapping roles immediately | Attackers alter claims freely | Validate signature/`iss`/`aud`/type/lifetime first |
| Using ID tokens at a Resource Server API | Wrong purpose and audience | Accept only proper access token profiles |
| Seeing `scope` and allowing all endpoints | Bypasses permission and resource policies | Map exact scopes and enforce route/owner checks |
| Verifying issuer only, skipping `aud` | Tokens meant for other APIs accepted | Audience validator on every RS |
| Mapping all `roles` to `ROLE_...` | Privilege injection on claim schema changes | Explicit allowlist and namespacing |
| Treating `roles=["admin"]` as org-wide admin | Cross-issuer / cross-tenant escalation | Issuer/app/tenant-specific policy |
| Mapping `inventory-api` roles into `orders-api` | Cross-resource privilege escalation | Read only resource-specific roles |
| Parsing `roles` without type checks | ClassCastException / empty / fail-open | Strict typed schema and size bounds |
| Reading roles from request body or headers | Caller grants themselves privileges | Take only from trusted claims/policy |
| Treating `sub` as a role | Identity confusion | Stable issuer+subject as principal |
| Using email as authorization identity | Emails change or collide | Issuer+subject and membership source |
| Trusting `client_id` named `admin` | Registration name is not user permission | Client entitlement policy |
| Confusing `SCOPE_` and `ROLE_` | `hasRole`/`hasAuthority` mismatch | Clear authority vocabulary and tests |
| Using `hasAuthority('orders:read')` when converter produces `SCOPE_...` | Legitimate requests get 403 | Align prefix and policy |
| Changing prefix without migrating policies | Widespread denials or privilege drift | Versioned migration and tests |
| Using `hasRole('ADMIN')` when token only carries `roles` | Roles unmapped by default | Custom converter with allowlist |
| Merging scopes and roles uniformly across all issuers | Trust confusion | Issuer/profile-specific converters |
| Generating tens of thousands of `ROLE_TENANT_X_ADMIN` | Authority explosion and stale rights | RBAC + tenant ABAC |
| Skipping owner checks after scope | IDOR / cross-tenant leaks | Resource-level authorization |
| Checking only in controllers | Services/jobs can bypass | Method/domain authorization |
| Forgetting `@EnableMethodSecurity` | Annotations silently ignored | Enable and integration test |
| Treating opaque `active=true` as enough | Accepts wrong-audience/client tokens | Check trusted issuer/aud/profile |
| Allowing on introspection timeout | Fail-open during auth outage | Fail closed / unavailable |
| Caching roles indefinitely | Revoked rights stay alive | Bounded freshness / revocation |
| Deleting cookie on logout while JWT stays accepted | Token theft/replay window | Token lifecycle / revocation strategy |
| Treating DPoP header as an authority | Sender proof confused with grant | Verify proof; map scopes from AT |
| Trusting `X-User-Roles` from internet | Header spoofing | Protected gateway trust boundary |
| Copying service A roles to service B | Confused deputy | Audience/token exchange + B policy |
| Using `MockMvc jwt().authorities()` to test converter | Skips mapping implementation | Unit-test converter and integration-test filter |
| Debug-logging full tokens or private claims | Leaks credentials/PII | Redaction and metadata-only audits |

## 23. Production Implementation Checklist

1. **Trust before mapping:** Does the Resource Server generate authorities only after JWT signature/issuer/audience/expiry/token-profile validation or trusted opaque introspection?
2. **Right token type:** Are ID tokens, refresh tokens, authorization codes, and DPoP proofs rejected as API access tokens?
3. **Issuer registration:** Are JWKS and introspection endpoints sourced from trusted registration rather than attacker-supplied URLs?
4. **Audience:** Does every RS verify `aud` targeting itself, even when the AS issues tokens across multiple APIs?
5. **Scope contract:** Are `scope` string vs. `scp` array, delimiter, case sensitivity, `SCOPE_` prefix, and profile version agreed upon?
6. **Authority vocabulary:** Are `SCOPE_`, `APP_`, and `ROLE_` clearly named, and are Spring `hasRole` vs. `hasAuthority` usages tested?
7. **Custom roles:** Are `roles`/`groups`/`resource_access` mapped strictly through an issuer/resource-specific allowlist with schema, size, and type checks?
8. **Unknown values:** Are unknown roles, mistyped claims, and missing required fields explicitly denied/rejected without failing open?
9. **Multi-issuer:** Do identical `sub` or `roles=admin` across two issuers stay isolated in identity and permissions, with allowlisted issuers?
10. **Multi-tenant:** Do roles and tenant memberships come from authoritative sources rather than caller query parameters or headers?
11. **Scopes vs. object policy:** Do endpoints check operation authorities **and** business owner/tenant/amount/state/relationships?
12. **Machine-to-machine:** Are `client_credentials` tokens kept free of arbitrary user roles, checking client entitlements and workload identity properly?
13. **Delegation:** Do token exchange and actor chains stay within resource/audience/scope bounds without copying upstream roles downstream?
14. **Opaque tokens:** Is the introspection client AS-authorized over TLS, validating `active`, issuer/audience/scope contracts, and failing closed on timeouts?
15. **Freshness:** Are stale JWT roles/scopes and introspection cache TTLs measured against revocation/role-change SLAs, with online checks for high-risk actions?
16. **Replay/token theft:** Are copied bearer tokens mitigated via DPoP/mTLS sender constraints, short TTLs, and revocation/denylists per threat model?
17. **Gateways:** Are inbound identity/role headers stripped, gateway-to-service channels authenticated, and backends protected against direct bypass?
18. **Method security:** Are `@EnableMethodSecurity`/`@PreAuthorize` and domain checks tested, guarding against self-invocation proxy bypasses and non-HTTP entry points?
19. **CORS and CSRF:** Does CORS preflight stay clear of JWT checks while cookie-based endpoints keep CSRF protection, never mistaking `Origin` for authentication?
20. **Tests:** Are there converter unit tests, real `JwtDecoder`/integration tests, negative authorization cases, tenant IDOR tests, issuer/audience mismatches, and opaque outages?
21. **Migrations:** When changing AS `roles`/`scp` formats, are versioning, phased rollouts, dual-format tests, telemetry, and deprecation deadlines in place?
22. **Observability:** Are 401 vs. 403, unknown roles, malformed claims, scope mismatches, tenant denials, and revocation lag logged/metered without raw credentials?
23. **Incident response:** If authority mapping breaks, is there a plan to update policies, revoke tokens, clear caches, and audit privileged actions taken?

## 24. Troubleshooting `403` Errors Caused by Authority Mapping

When an API returns `403`, never "fix" it by switching to `permitAll()` or granting admin everywhere. Follow this sequence:

```mermaid
flowchart TD
    A["API returns 403"] --> B{"Authentication actually valid?"}
    B -->|"No / 401"| C["Check signature, iss, aud, exp, token type, introspection"]
    B -->|"Yes"| D{"Expected authority exists?"}
    D -->|"No"| E["Inspect safe authority names and claims schema"]
    E --> F{"Scope/role mapping matches contract?"}
    F -->|"No"| G["Fix mapping/prefix/issuer profile, add regression test"]
    F -->|"Yes"| H["Client may lack legitimate grant/role -> deny"]
    D -->|"Yes"| I{"Resource/tenant/owner/business policy passes?"}
    I -->|"No"| J["Expected 403/404; review entitlement safely"]
    I -->|"Yes"| K["Check method security, matcher order, hidden policy"]
```

### 24.1. Inspecting Effective Authorities Without Exposing Tokens

In test environments with synthetic data, you can log **normalized authority names** emitted by the converter:

```text
request_id=trace-123
issuer=https://login.example.test
audience=orders-api
principal_fingerprint=<keyed-hash>
authority_names=[SCOPE_orders:read, APP_ORDER_OPERATOR]
operation=POST /api/orders
authorization_result=DENY
reason=missing_required_scope
```

Never log raw JWTs, refresh tokens, DPoP proofs, full PII, session cookies, or `Authorization` header values. Logging authority names also requires appropriate retention and access controls, especially for sensitive roles.

### 24.2. When the Token Lacks the Expected Claim

Classify the root cause:

- **AS omitted the claim:** misconfigured client registration, mappers, scopes, consent, or client policy.
- **RS read the wrong field:** token carries `scp`, yet the converter reads only `scope`.
- **RS read the wrong nesting level:** role sits under `resource_access.orders-api.roles`, yet the converter checks top-level `roles`.
- **RS rightly filtered untrusted claims:** role came from a disallowed resource or issuer, so 403 is the **intended result**.
- **User genuinely lacks permission:** the backend must never invent privileges; use the authoritative entitlement source and approval workflow.
- **Token was issued before the privilege change:** stale token/cache; handle via reissuance, revocation, or online checks per SLA.

**Never alter `scope`/`roles` on the browser side:** JWT claims are signed, so modifying the payload breaks the signature. When a UI needs new permissions, the AS must issue a fresh token/grant under policy, and the RS verifies it independently.

### 24.3. Response Flow When a Role Changes

```mermaid
sequenceDiagram
    participant Admin as IAM Admin
    participant AS as Authorization Server
    participant RS as Resource Server
    participant DB as Entitlement/Policy DB

    Admin->>AS: Remove order-approver from user-123
    AS->>AS: Persist new role/grant state
    Note over RS: Old JWT may still carry role until exp
    alt RS uses online entitlement checks
        RS->>DB: Can user-123 approve order-42 now?
        DB-->>RS: No
        RS-->>Admin: Deny sensitive operation
    else RS trusts JWT snapshot until expiry
        RS->>RS: Old role may remain visible
        Note over RS: Must quantify risk and revocation delay
    end
```

## 25. Quick Glossary and Misconceptions to Avoid

| Term | Brief definition |
| --- | --- |
| **Claim** | Data inside a JWT or trusted introspection metadata |
| **GrantedAuthority** | Spring Security permission unit evaluated during authorization |
| **Scope** | OAuth scope granted to a token, typically mapped to `SCOPE_...` |
| **Role** | Functional permission group whose definition and mapping belong to the app/issuer contract |
| **Group** | Membership in IAM; does not automatically equal an application role |
| **RBAC** | Role-Based Access Control |
| **ABAC/ReBAC** | Attribute- or Relationship-Based Access Control (subject–resource–context) |
| **JwtAuthenticationConverter** | Spring component converting a verified `Jwt` into an `Authentication` |
| **JwtGrantedAuthoritiesConverter** | Component converting `scope`/`scp` claims into `GrantedAuthority` instances |
| **OpaqueTokenIntrospector** | Interface querying a trusted AS for token state/metadata and producing an opaque principal |
| **Authority prefix** | Convention such as `SCOPE_`/`ROLE_`/`APP_`; must align with policy |
| **Issuer (`iss`)** | AS/OP issuing the token; part of the trust boundary |
| **Audience (`aud`)** | Target recipient/resource for the token; must be checked by the RS |
| **Subject (`sub`)** | Identity within the issuer's namespace; not a global role |
| **Revocation freshness** | Delay from privilege change/revocation until RSs reject old privileges or tokens |

## Summary

**Mapping claims to authorities** is the step where a Resource Server converts **verified authorization metadata** into `GrantedAuthority` objects for Spring Security `hasAuthority`, `hasRole`, `@PreAuthorize`, and authorization policies. This step **does not verify tokens on its own** and **does not replace business authorization**.

In Spring Security, access-token `scope`/`scp` values typically map to `SCOPE_...` via `JwtGrantedAuthoritiesConverter`. Custom claims such as `roles`, `groups`, or `resource_access.orders-api.roles` **do not automatically become API roles**: they require issuer/resource-contract converters with schema validation, allowlists, and explicit namespaces. `hasRole("ADMIN")` normally checks `ROLE_ADMIN`, whereas `hasAuthority("APP_ORDER_OPERATOR")` matches that exact string.

**Safe sequence:** validate the JWT or opaque access token (signature/introspection, `iss`, `aud`, token profile, lifetime, revocation/sender binding), **map scopes/roles strictly**, then enforce operation authorities **and** object/tenant/owner/business policies. Multi-issuer, multi-tenant, `client_credentials`, token exchange, stale entitlements, and gateway forwarding each require distinct trust boundaries; never rely on `"admin"` or `"scope"` strings alone.

Finally, **accurate authority mapping does not stop a stolen bearer token from being replayed** and does not erase revoked privileges from already-issued JWTs. Token lifetimes, introspection/denylists, DPoP/mTLS, logout/session enforcement, event/cache freshness, and domain authorization must work together to satisfy real security requirements.

**References:** Spring Security Reference (OAuth 2.0 Resource Server JWT and Opaque Tokens; `JwtAuthenticationConverter`, `JwtGrantedAuthoritiesConverter`, Method Security); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Access Token Profile); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 8705 (OAuth mTLS and Certificate-Bound Tokens); RFC 9449 (DPoP); RFC 8693 (Token Exchange); OpenID Connect Core 1.0 (ID token validation and claims); OWASP Authorization Cheat Sheet and API Security Top 10 (Broken Object Level Authorization).
