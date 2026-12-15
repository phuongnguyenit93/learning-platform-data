# Mapping Scope to Authority

In OAuth 2.0, **scope** describes the access boundary granted by an authorization server to an access token, such as `invoices.read` or `invoices.write`. In a Java application using **Spring Security**, access decisions typically rely on a set of **`GrantedAuthority`** instances attached to the `Authentication` object. Therefore, the resource server needs a reliable conversion step: **verified scope in the access token → authority used by the application to enforce policy**.

For example, an access token is granted the `invoices.read` scope; Spring Security can create the `SCOPE_invoices.read` authority. The invoice-reading endpoint checks `hasAuthority("SCOPE_invoices.read")`. This mapping step looks simple, yet if issuer, audience, token type, invoice ownership, or tenant context is skipped, a valid scope can still be misused.

In the **Scope** chapter of the token security module, this lesson focuses on mapping rules, configuring **JWT/opaque tokens** in Spring Security, distinguishing scope from role/permission, verifying permissions at the API, and mistakes that can cause privilege escalation or cross-resource access.

## 1. Scope and Authority Live at Two Different Layers

**OAuth scope** is an **authorization protocol** concept. It is typically requested by the client at the authorization server, after which the server decides which permissions are actually granted in the token. **`GrantedAuthority`** is an **application security framework** concept: a permission string/object used by Spring Security in expressions such as `hasAuthority(...)`.

| Concept | Where Formed/Used | Example | Meaning |
| --- | --- | --- | --- |
| **Requested scope** | Client sends to authorization server | `scope=invoices.read invoices.write` | Permissions the client **proposes**, not guaranteed to be granted |
| **Granted scope** | Authorization server approves and attaches to access token | `invoices.read` | Permissions the token actually holds after applying policy |
| **JWT `scope` / `scp` claim** | Represents granted rights per issuer profile | `"scope": "invoices.read"` | Data is trustworthy only after token validation |
| **GrantedAuthority** | Resource server builds inside `Authentication` | `SCOPE_invoices.read` | Permission checked by Spring Security at endpoints |
| **Role** | Organizational/application role policy | `ROLE_ACCOUNTANT` | May encompass multiple business rights, usually needs tenant constraints |
| **Permission/business rule** | API and data logic | "May view only invoices in the current tenant" | Checked on **real resources**, beyond scope |

Scope answers closer to **"what category of operation was the access token granted at which resource?"**; authority answers **"which permissions does Spring Security see when making a decision?"**. Neither answers **"does the user own this exact record?"** on its own.

### 1.1. Why Map?

A Spring Security API should not let controllers parse raw JWT strings manually on every request. Instead, the resource server layer performs:

1. Receive credentials, typically from `Authorization: Bearer <access-token>`.
2. Verify the token, checking issuer, audience, expiry, token type, and applicable policies.
3. Extract **granted scopes** from the verified source.
4. Convert each scope under **server-controlled** rules into a `GrantedAuthority`.
5. Place authorities into `Authentication` inside `SecurityContext`.
6. Apply endpoint rules, method security, and **data-level authorization**.

~~~mermaid
flowchart LR
    C["OAuth client"] -->|"Bearer access token"| API["Resource server"]
    API --> V{"Verify token:\niss, aud, exp, signature / introspection"}
    V -->|"Invalid"| E1["401"]
    V -->|"Valid"| S["Extract granted scopes"]
    S --> M["Map scope → GrantedAuthority"]
    M --> P{"Endpoint policy +\nresource permissions"}
    P -->|"Insufficient"| E2["403 / 404 per policy"]
    P -->|"Sufficient"| OK["Authorized data access"]
~~~

**No mapping can make an unverified token trustworthy.** A `SCOPE_invoices.read` authority built from an attacker-crafted payload remains unsafe, even if the authority string looks right.

## 2. How Does Scope Appear in OAuth 2.0?

### 2.1. Requested Scope Differs from Granted Scope

A client may propose:

~~~http
GET /authorize?response_type=code&client_id=invoice-web&scope=openid%20invoices.read%20invoices.write&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

The authorization server checks client registration, grant, consent/user, policy, and target resource. It **may grant only a subset** such as `invoices.read`. The resource server **must rely on the issued token**, not on `scope` in the initial request URL or a client-declared field.

Example token endpoint response:

~~~json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "invoices.read"
}
~~~

Under OAuth 2.0, scope is typically a **space-delimited list of values**. Names like `read`, `invoices.read`, or `api://example/invoices.read` **have no universal semantics across all providers**. The API and authorization server must establish a **contract on the naming, meaning, and audience** of each scope.

### 2.2. Scope in JWT Access Tokens

Illustrative JWT access token payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/invoices",
  "client_id": "invoice-web",
  "scope": "invoices.read invoices.write",
  "iat": 1795410600,
  "exp": 1795411500
}
~~~

This is **not a valid signed JWT**. The JSON merely illustrates how scope is carried. In the **JWT Profile for OAuth 2.0 Access Tokens (RFC 9068)**, the `scope` claim when present is represented as a **space-separated scope string**. Some providers use an `scp` claim (which may be a string or an array depending on the system) or other names. Spring Security has default converters supporting common claim names, yet **claim shape and semantics must be configured per issuer**.

### 2.3. Scope in Opaque Access Tokens

An opaque token is a string whose structure the client need not know. The API can obtain metadata from the authorization server via **token introspection (RFC 7662)**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "client_id": "invoice-web",
  "aud": "https://api.example.com/invoices",
  "scope": "invoices.read",
  "exp": 1795411500
}
~~~

Only when introspection results arrive over a **trusted channel**, the token is active, and audience and metadata match may the application convert scopes into authorities. **Never take an opaque string and try to decode or guess scopes yourself.**

## 3. Default Rules in Spring Security

In Spring Security Resource Server using JWTs, the default `JwtGrantedAuthoritiesConverter` looks for familiar scope claims (typically `scope` or `scp`) and turns each value into a `GrantedAuthority` prefixed with **`SCOPE_`**.

Example:

~~~text
JWT claim:
  "scope": "invoices.read invoices.write"

Default Spring Security authorities:
  SCOPE_invoices.read
  SCOPE_invoices.write
~~~

Basic sequence:

~~~text
JwtDecoder: Valid JWT
     ↓
JwtAuthenticationConverter
     ↓
JwtGrantedAuthoritiesConverter
     ↓
JwtAuthenticationToken(principal, authorities)
     ↓
hasAuthority("SCOPE_invoices.read")
~~~

### 3.1. `hasAuthority` Differs from `hasRole`

| Spring Security Expression | Authority Actually Required | Notes |
| --- | --- | --- |
| `hasAuthority("SCOPE_invoices.read")` | `SCOPE_invoices.read` | Matches default scope mapping |
| `hasAnyAuthority("SCOPE_invoices.read", "SCOPE_invoices.admin")` | Either authority | "OR" logic for the endpoint |
| `hasRole("ADMIN")` | `ROLE_ADMIN` per default role prefix | Checks role, **not** scope |
| `hasAuthority("ROLE_ADMIN")` | Exact `ROLE_ADMIN` | Equivalent to default role in this case |
| `hasAuthority("invoices.read")` | Exact `invoices.read` | **Does not match** `SCOPE_invoices.read` when using default converter |

Both `SCOPE_` and `ROLE_` prefixes are **application/framework conventions**; they are **not** a required part of scope values inside OAuth tokens.

Common mistake:

~~~java
// JWT has scope = "invoices.read" and Spring produces SCOPE_invoices.read.
// WRONG: by default there is no ROLE_invoices.read.
.hasRole("invoices.read")

// RIGHT when using the default converter:
.hasAuthority("SCOPE_invoices.read")
~~~

Never arbitrarily attach `ROLE_ADMIN` simply because a token contains an `admin` scope. **Business administrative roles and OAuth scopes are two different policy layers.**

## 4. Configuring a JWT Resource Server in Spring Security

Suppose the invoice API trusts issuer `https://auth.example.com` and requires:

- `GET /api/invoices/**` needs `invoices.read`.
- `POST /api/invoices/**` needs `invoices.write`.
- Other requests require the caller to hold valid credentials; specific policies are added at controller/service layers.

In Spring Boot, declare the trusted issuer via the corresponding configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com
~~~

**Issuer URI alone is insufficient as an access-permission contract.** The resource server must also verify the token **matches the API's exact audience**, token type, and profile constraints. Building an audience validator must align with how the AS issues tokens; see the next section.

### 4.1. Illustrative SecurityFilterChain

Java example in **Spring Security 6** style:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

        // Claim the AS committed to using. This is the OAuth scope string.
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter jwtAuthentication =
            new JwtAuthenticationConverter();
        jwtAuthentication.setJwtGrantedAuthoritiesConverter(scopes);

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoices.read")
                .requestMatchers(HttpMethod.POST, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoices.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthentication))
            )
            .build();
    }
}
~~~

This snippet illustrates **scope mapping and authorization rules**; to run in an application, Resource Server/JwtDecoder dependencies/configs and other appropriate HTTP settings are needed. For **APIs accepting only Bearer headers and not using login cookies**, CSRF configuration is evaluated differently from session-cookie web apps; if a POST endpoint returns `403` due to the CSRF filter, **do not rush to conclude the scope is wrong**. Disable CSRF only when certain the architecture does not rely on automatically sent browser credentials and other request paths have been evaluated.

Note `requestMatchers` precedence: specific rules must come before `.anyRequest()`. Endpoints without explicit scopes should have a fixed policy per business requirements; `.authenticated()` only requires credential authentication and **does not replace resource authorization**.

### 4.2. Do Not Forget Audience and Issuer

A JWT validly signed by the issuer can still be intended for **another API**. For instance, `aud=https://api.example.com/profile` should not be accepted at `https://api.example.com/invoices` even if the token contains the `invoices.read` string.

Assuming configuration uses `NimbusJwtDecoder`, an audience validator can be added:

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
class TrustedJwtConfig {
    private static final String ISSUER = "https://auth.example.com";
    private static final String API_AUDIENCE =
        "https://api.example.com/invoices";

    @Bean
    JwtDecoder jwtDecoder() {
        // JWKS URI comes from trusted issuer configuration;
        // do not fetch from a URL supplied by an unverified JWT header.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri("https://auth.example.com/.well-known/jwks.json")
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience() != null &&
                    jwt.getAudience().contains(API_AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Unexpected audience", null)
            );
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator
        ));
        return decoder;
    }
}
~~~

This example **intentionally** demonstrates both issuer/time checks and audience validation. Real applications must add/retain checks per the access token profile used, such as matching JWT `typ`, allowed signing algorithms, required claims, tenant rules, and principal type. The JWKS URL in the example is a hypothetical endpoint; for real providers obtain it from trusted metadata/registration.

**Never create authorities before the decoder/introspector verifies the token.** The order of validation and mapping is a security boundary, not just an architectural preference.

## 5. When the Issuer Uses `scp` or a Custom Scope Format

Not every provider places scopes in the `scope` claim. An issuer might return:

~~~json
{
  "iss": "https://login.partner.example",
  "aud": "https://api.example.com/invoices",
  "sub": "user-42",
  "scp": ["invoices.read", "invoices.write"],
  "exp": 1795411500
}
~~~

In this case, after verifying format/token per the issuer contract, the resource server can configure:

~~~java
JwtGrantedAuthoritiesConverter converter =
    new JwtGrantedAuthoritiesConverter();
converter.setAuthoritiesClaimName("scp");
converter.setAuthorityPrefix("SCOPE_");

JwtAuthenticationConverter authentication =
    new JwtAuthenticationConverter();
authentication.setJwtGrantedAuthoritiesConverter(converter);
~~~

`JwtGrantedAuthoritiesConverter` supports common scope claims per library rules, yet **does not arbitrarily infer** from custom claims like `permissions`, `roles`, or `tenant`. Naming a claim `scp` does not guarantee it is always a list; read the issuer profile and test actual data types.

### 5.1. When Both `scope` and `scp` Are Present

A token carrying both claims can create ambiguity, especially when they differ:

~~~json
{
  "scope": "invoices.read",
  "scp": ["invoices.write"]
}
~~~

**Do not merge them into all permissions** unless the profile explicitly defines that behavior. A converter may pick one claim by precedence, diverging from API expectations. Establish **one primary authority source** per issuer/token profile, and reject or log misconfiguration when data conflicts per policy.

### 5.2. Changing the Prefix Can Break the Entire Policy

If configured as:

~~~java
converter.setAuthorityPrefix("PERM_");
~~~

Scope `invoices.read` becomes `PERM_invoices.read`; `hasAuthority("SCOPE_invoices.read")` **no longer matches**. When changing the prefix, update endpoint rules, method security, tests, and contract docs in lockstep. Avoid using an empty prefix if it risks scope collisions with roles/authorities produced by other sources.

## 6. Direct Mapping or Mapping via Internal Permissions?

Two common strategies:

**A. Direct mapping:** `invoices.read → SCOPE_invoices.read`. Suitable when scope names are stable, tied to one API, and endpoint policies can check them directly.

**B. Allowlisted mapping:** `invoices.read → invoice:read` per rules owned by the resource server. Useful when business permission vocabulary differs from external scope names or to avoid direct vendor coupling.

Neither strategy is automatically safer. Risk lies in **data origin, spoofing possibilities, overly broad mappings, and forgetting resource checks**.

| Scope Received from Issuer | Illustrative Internal Authority | Meaning |
| --- | --- | --- |
| `invoices.read` | `invoice:read` | Permitted to call invoice-reading features |
| `invoices.write` | `invoice:write` | Permitted to call create/edit features within policy |
| `invoices.approve` | `invoice:approve` | Eligible for invoice approval evaluation |
| `profile` | *Do not map to business authority* | OIDC scope related to profile claims |
| `unrecognized.scope` | *Ignore or reject per policy* | Never self-grant permissions outside contract |

### 6.1. Java Allowlist Converter Example

The snippet illustrates supporting only `scope` **as a space-delimited string** per the chosen JWT profile contract. Invalid claims or scopes outside the allowlist **must never automatically become permissions**:

~~~java
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

public final class InvoiceAuthorityConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private static final Map<String, String> ALLOWED_MAPPINGS = Map.of(
        "invoices.read",    "invoice:read",
        "invoices.write",   "invoice:write",
        "invoices.approve", "invoice:approve"
    );

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        Object rawClaim = jwt.getClaims().get("scope");
        if (!(rawClaim instanceof String rawScope) ||
                rawScope.isBlank()) {
            return Set.of();
        }

        return Arrays.stream(rawScope.strip().split("\\s+"))
            .map(ALLOWED_MAPPINGS::get)
            .filter(java.util.Objects::nonNull)
            .map(name -> (GrantedAuthority) new SimpleGrantedAuthority(name))
            .collect(Collectors.toCollection(LinkedHashSet::new));
    }
}
~~~

To use the converter:

~~~java
JwtAuthenticationConverter jwtAuth = new JwtAuthenticationConverter();
jwtAuth.setJwtGrantedAuthoritiesConverter(
    new InvoiceAuthorityConverter()
);

// After configuring jwtAuthenticationConverter(jwtAuth):
// .hasAuthority("invoice:read")
// .hasAuthority("invoice:approve")
~~~

The advantage of an allowlist is that **anomalous claim changes in a token never generate arbitrary authorities** like `ROLE_SUPER_ADMIN`. However, if the API needs to know whether a token has a malformed scope claim, the system should **reject the token per contract** rather than silently ignoring it. *Ignoring unknown scopes* can suit compatibility policies; *rejecting tokens containing out-of-contract scopes* can suit stricter policies. Both must **fail closed on permissions**.

### 6.2. Do Not Blindly Merge Roles and Scopes

Suppose a token contains:

~~~json
{
  "scope": "invoices.read",
  "roles": ["tenant-admin"],
  "tenant_id": "tenant-acme"
}
~~~

Do not automatically map `tenant-admin` to a **system-wide `ROLE_ADMIN`**, because that privilege may apply only **within `tenant-acme`**. If role mapping is needed, use a dedicated converter/authorization service grounded in issuer, token profile, tenant context, and resource permissions; evaluate whether roles inside tokens can grow stale after membership changes.

## 7. Scope, Role, and Object-Level Authorization

**Scope sufficient to reach an endpoint is not necessarily sufficient to read or edit a specific record.** This is the core distinction between permission to call an **API function** and permission on a **data object**.

Suppose user `user-42` holds:

~~~text
Verified Bearer access token:
  sub       = user-42
  tenant_id = tenant-acme
  scope     = invoices.read

Request:
  GET /api/invoices/inv-123
~~~

The API must verify:

- Token is valid, with right issuer/audience and token type.
- Authority `SCOPE_invoices.read` (or equivalent internal mapping) is present.
- `inv-123` exists and belongs to `tenant-acme`.
- User has appropriate membership/role or ownership for that invoice.
- Invoice is in a viewable state and not locked by other business rules.

### 7.1. Combining Method Security with Resource Checks

Method security can be enabled:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}
~~~

Example service enforcing policy in both authority and repository query:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {
    private final InvoiceRepository repository;
    private final TenantPolicy tenantPolicy;

    public InvoiceService(
            InvoiceRepository repository,
            TenantPolicy tenantPolicy) {
        this.repository = repository;
        this.tenantPolicy = tenantPolicy;
    }

    @PreAuthorize("hasAuthority('SCOPE_invoices.read')")
    public InvoiceDto readInvoice(
            String invoiceId,
            VerifiedPrincipal principal) {
        String tenantId = tenantPolicy.requireActiveTenant(principal);
        return repository.findVisibleInvoice(
                tenantId, invoiceId, principal.subject()
            )
            .orElseThrow(ResourceNotFoundException::new);
    }
}
~~~

`VerifiedPrincipal`, `TenantPolicy`, `InvoiceRepository`, `InvoiceDto`, and `ResourceNotFoundException` here are **application-specific illustrative types**, not built-in Spring Security classes. In implementation, `VerifiedPrincipal` must come from the authenticated security context; never accept a self-declared principal object in a JSON body.

Example tenant-scoped query:

~~~sql
SELECT i.*
FROM invoices AS i
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND (
      i.owner_user_id = :verified_subject
      OR EXISTS (
          SELECT 1
          FROM tenant_invoice_permissions AS p
          WHERE p.tenant_id = i.tenant_id
            AND p.invoice_id = i.id
            AND p.user_id = :verified_subject
            AND p.permission = 'read'
      )
  );
~~~

Here both `verified_tenant_id` and `verified_subject` are taken by the server layer from **verified credentials and authoritative permission sources**, never from client-sent `X-User-Id` or `X-Tenant-Id` headers. If an API only has `hasAuthority` while the repository queries by `invoice_id` without checking owner/tenant, that creates **Broken Object Level Authorization (BOLA/IDOR)**.

### 7.2. Can One Scope Map to Multiple Business Permissions?

Yes, **if that is an explicit policy defined by the API owner**. For example, `invoices.manage` may include `invoice:read` and `invoice:write`, yet one should never **implicitly assume** `invoices.read` subsumes `invoices.approve` or `admin`. The broader a scope, the stricter the least-privilege and risk-review requirements.

Avoid inventing wildcards from scope names if the AS does not guarantee those semantics:

~~~text
WRONG: invoices.* automatically grants all future admin permissions
RIGHT: scopes and capabilities are granted/mapped via a published allowlist
~~~

## 8. User, Application, and Tenant Context

### 8.1. Delegated User Tokens

Authorization Code + PKCE usually involves a user. An `invoices.write` scope on the access token indicates the client was granted the ability to invoke write operations within the grant boundaries; the resource server must still check **user, tenant, role, and data state**.

**A user logging in successfully does not automatically give the token every scope.** The authorization server may deny requested scopes due to client registration, consent, or user policy.

### 8.2. App-Only Tokens from Client Credentials

A scheduled service might receive:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "billing-batch-service",
  "client_id": "billing-batch-service",
  "aud": "https://api.example.com/invoices",
  "scope": "invoices.export",
  "exp": 1795411500
}
~~~

That token may hold the `SCOPE_invoices.export` authority, yet **does not prove any human user logged in**. The API should distinguish **app-only** from **delegated user** via trusted token profile/claims; never treat `sub` as definitely a human user. The service may only be allowed to export data for tenants that granted authorization.

### 8.3. Scope Does Not Span All Tenants

A user is an admin at Acme yet a viewer at Globex. If a token has `scope=invoices.write` in **tenant-acme**, the API **must not** use that scope to edit invoices in **tenant-globex**.

Pass tenant context via issuer-verified claims/access-token metadata or a server-side authorization source, then match against the resource tenant. If the token carries no tenant, the API can use a trusted lookup to determine membership; never accept self-declared `X-Tenant-Id` as proof of authorization.

### 8.4. OIDC Scopes and Business Scopes

OIDC defines scopes such as `openid`, `profile`, and `email` to request user authentication and claims. They **should not** be treated as `invoices.read`, `payments.write`, or `users.admin` permissions. **ID tokens** target the OIDC client, whereas **access tokens** target the API per granted audience.

A resource server must not accept a client's ID token merely because it carries `sub`, `email`, or `acr` claims. Every token has its own **purpose and intended audience**.

## 9. Scope and Audience Must Always Go Together

Suppose the authorization server issues two access tokens:

~~~text
Token A:
  aud   = https://api.example.com/invoices
  scope = invoices.read

Token B:
  aud   = https://api.example.com/reports
  scope = invoices.read
~~~

The invoice API **must accept only tokens intended for the invoice API** per profile, even though Token B carries the exact same scope name. Sharing a scope name between two resource servers does not create cross-service usability.

With OAuth 2.0 **Resource Indicators (RFC 8707)**, clients can indicate the target resource when requesting tokens if supported by the AS. The AS determines the valid audience and boundaries for that resource; the API never accepts an access token simply because the client self-declared `resource` in the request.

### 9.1. Multiple Audiences and Shared Scopes

Some systems issue multi-audience tokens. This can be valid per profile, yet increases difficulty around least privilege and cross-API token replay. Each resource server must verify it is a **valid audience**, that scopes have appropriate semantics, and check its own additional requirements; never assume every API interprets a broad scope identically.

For complex systems, consider **per-resource/per-audience tokens**, downscoping, or token exchange per policy. Small tokens with the exact audience and minimal permissions are usually easier to verify than "every API, every scope" tokens.

## 10. Opaque Tokens and Authority Mapping

In Spring Security Resource Server, opaque access tokens are typically processed through `OpaqueTokenIntrospector`; the introspection result supplies the principal/attributes/authorities used by the framework to build authentication. Basic configuration might look like:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: invoice-api-introspection
          client-secret: <secret-from-protected-configuration>
~~~

The example illustrates only **the configuration keys**; never commit real secrets to repositories. Introspection requires TLS, protected resource-server credentials, and verification of `active`, audience, token type, and permissions per policy.

Depending on version/framework, introspection scopes may map to authorities with the `SCOPE_` prefix; for special needs, applications can customize how principals/authorities are converted after authenticating the introspection response. Never assume every opaque-token provider returns identical `scope`, `scp`, `roles`, or tenant formats.

### 10.1. Why Not Use an `X-Scope` Header?

Suppose a client sends:

~~~http
GET /api/invoices HTTP/1.1
Authorization: Bearer <token>
X-Scope: invoices.write
~~~

If the API creates authorities from `X-Scope` without verifying origin, an attacker can escalate privileges by editing the header. Internal headers added by an API gateway **can only be trusted when transport, origin, hop stripping, mTLS, and network policies ensure clients cannot spoof them**; a simpler, safer model is usually having the API verify tokens directly or consume identity assertions with clear trust boundaries.

## 11. When to Return 401, 403, or `insufficient_scope`?

| Scenario | Typical Response | Meaning |
| --- | --- | --- |
| No Bearer token on an endpoint requiring authentication | `401 Unauthorized` | Credentials required |
| Token has invalid signature/issuer/audience or is expired | `401 Unauthorized`, optionally `WWW-Authenticate: Bearer error="invalid_token"` | Credential not accepted |
| Token is valid, yet lacks required scope | `403 Forbidden`, optionally `WWW-Authenticate: Bearer error="insufficient_scope"` | Credential accepted yet lacks granted permissions |
| Sufficient scope, yet user does not own invoice | `403` or `404` per resource-hiding policy | Lacks permission on specific object |
| Token lacks required tenant information | Reject per policy, typically `403` if token is valid | Never guess a default tenant |
| POST blocked by CSRF filter in cookie-based web app | Typically `403` | Not necessarily related to scope |

Example requesting additional scope per Bearer protocol:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
  scope="invoices.write"
~~~

The scope in the challenge is a **necessary condition for the operation**, not a promise that the authorization server will grant that scope to the client/user. The client must never insert scope strings into the token itself, nor retry infinitely to bypass consent or administrative policies.

If requiring the user to **authenticate more strongly or recently**, that is **step-up authentication** with its own challenge mechanism (e.g., `insufficient_user_authentication` per RFC 9470); changing scopes does not change `acr` or `auth_time`.

## 12. Token Lifecycle Affects Scope Mapping

### 12.1. Scope Revocation While a JWT Remains Valid

A user loses the `invoice-editor` role at 10:00; a JWT issued at 09:50 still carries `scope=invoices.write` until 10:30. With offline JWT verification, the resource server may continue generating `SCOPE_invoices.write` until the token expires unless revocation detection exists.

Options:

- Issue short-lived access tokens with minimal scopes.
- Use opaque tokens with introspection/lookup and proper cache control.
- Use version/denylist or current permission lookup for sensitive operations.
- Bind role/tenant at the business-policy check step rather than trusting long-lived permission claims completely.

**Deleting client cookies or refresh tokens does not necessarily invalidate a stolen JWT access token.** Lifecycle/revocation must be designed for each credential type.

### 12.2. Refresh Tokens Do Not Grant Extra Scopes

A client holding a refresh token issued for `invoices.read` must not ask to expand it to `invoices.write` without a new grant/consent/policy. The authorization server is responsible for constraining scopes on refresh. The API trusts only **scopes on the actually issued access token**, not scope names in a refresh request.

### 12.3. Replay and Bearer Tokens

A Bearer access token carrying `invoices.write` can be reused by an attacker if leaked, until expiration/revocation per design. Mapping to `GrantedAuthority` does not prevent that. TLS, short lifetimes, avoiding token logs, proper storage, XSS/CSRF defenses per architecture, and **sender-constrained tokens** like DPoP or mTLS where appropriate are needed.

## 13. Testing Scope-to-Authority Mapping

**Do not test only successful requests with valid-scope tokens.** Test various failure contexts:

| Test Case | Expectation |
| --- | --- |
| Valid JWT, `scope="invoices.read"`, GET invoice list | Creates `SCOPE_invoices.read`; proceeds to data permission checks |
| Valid JWT with only `scope="invoices.read"`, POST invoice | Lacks `SCOPE_invoices.write`; rejected |
| JWT with `scope="invoices.read invoices.write"` | Creates exactly the 2 supported authorities, no extra privileges |
| Token uses `scp` while converter only reads `scope` | Does not self-grant privileges; fix claim config per issuer |
| Token has conflicting `scope` and `scp` | Follows explicit policy; never merges to escalate |
| Unknown scope `admin` or `ROLE_SUPER_ADMIN` | Never mapped to admin privileges outside allowlist |
| JWT with invalid signature yet right payload scope | Rejected **before mapping** |
| JWT with valid signature yet wrong `aud` | Rejected before mapping |
| OIDC ID token with custom `scope` claim | Never accepted as an API access token |
| App-only token with `invoices.export` | Enters service policy only, never treated as a user |
| Acme token with `invoices.write`, Globex request | Rejected due to tenant/resource mismatch |
| Unexpired access token after user role revocation | Handled per revocation/membership policy |
| `hasRole("ADMIN")` with only `SCOPE_admin` | Does not match |
| Opaque introspection returns `active=false` | Rejected before building authorities |
| Endpoint requires `invoices.read` while user guesses another's ID | Must not return unauthorized data |

### 13.1. Notes on Using Spring Security Mock Tests

In unit/web-layer tests, mock JWTs can **skip real signature verification** to focus on rules. That is useful for policies, yet **does not prove the decoder checks issuer, audience, and algorithms**.

Illustrative MockMvc example with Spring Security test support:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

// Inside a test class with MockMvc configured with Spring Security:
JwtGrantedAuthoritiesConverter scopes =
    new JwtGrantedAuthoritiesConverter();

mockMvc.perform(get("/api/invoices")
        .with(jwt()
            .jwt(token -> token.claim("scope", "invoices.read"))
            .authorities(scopes)))
    .andExpect(status().isOk());
~~~

This test is valid only with proper endpoint and fixture data; the mock produced by Spring Security test **is not a real AS access token**. Supplement with integration/security tests using a real or fully validating decoder/introspector to confirm tokens with invalid `iss`, `aud`, signature, `exp`, or `typ` are rejected as designed.

### 13.2. Observing Logs Without Leaking Tokens

You may log **normalized issuer, audience, client ID, internal subject, scope/authority count, policy decision, and correlation ID** per data-protection policy. Never log the full `Authorization` header, JWT, refresh token, or client secret merely to debug a `hasAuthority` mismatch.

When troubleshooting a "scope mismatch" error, check in order: **is the token valid → right audience/token type → which claim does the issuer use → which authorities does the converter produce → which authority does the endpoint demand → does the resource policy allow it**. This separates mapping errors from validation, CSRF, or BOLA bugs.

## 14. Common Mistakes

| Statement | Problem | Fix |
| --- | --- | --- |
| "Whatever scope the client requests, the API grants." | Requested scopes may be denied/limited by AS | Read scopes from the **verified** access token |
| "Having a scope claim in the JWT is enough; skip aud." | Tokens from other APIs can be replayed | Verify issuer, audience, and token type |
| "`hasRole('invoices.read')` will match `SCOPE_invoices.read`." | `hasRole` expects `ROLE_` by default | Use `hasAuthority("SCOPE_invoices.read")` |
| "An admin scope equals an admin role." | OAuth rights differ from app roles/tenants | Define explicit mapping policy, allowlist, and tenant boundaries |
| "`scope=read` lets you read every record." | Missing object-level authorization | Check owner/tenant/permission on each resource |
| "An ID token has sub and scope, so send it straight to the API." | ID token is for the OIDC client | API requires an access token with the right audience |
| "Just change the prefix to match every library." | Rules and converter can drift out of sync | Test converter + `hasAuthority` together |
| "A freshly refreshed token means all rights are up to date." | Issuance/cache policies vary by AS | Check granted scopes and revocation/membership |
| "Client's `X-Scope` header is trustworthy." | Client can forge/edit headers | Trust only credentials/metadata from verified boundaries |
| "One authority is enough; no need to check the object." | Leads to BOLA/IDOR | Add resource/tenant/ownership policies |

## 15. Design and Implementation Checklist

1. **Define the scope contract:** names, audience/resource, purpose, principal type, tenant context, and corresponding business permissions.
2. **Register proper grants/clients:** Authorization Code + PKCE for users; Client Credentials for app-only; AS decides granted scopes.
3. **Verify token before mapping:** signature or introspection, `iss`, `aud`, timestamps, token type/profile, and active status.
4. **Choose source claim:** `scope`, `scp`, or custom per issuer; check string/array types and conflicting data.
5. **Choose authority rules:** default `SCOPE_` or internal permission allowlist; never expose `ROLE_` via arbitrary mapping.
6. **Align configuration with policies:** `JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`, `hasAuthority`, `@PreAuthorize`, and unit tests.
7. **Distinguish 401 and 403:** invalid/missing token vs. valid token lacking rights; use `insufficient_scope` per Bearer protocol when appropriate.
8. **Check resource permissions:** owner, tenant, membership, business state, and real data; scope does not replace this logic.
9. **Handle permission changes/revocation:** token TTL, opaque introspection cache, denylist/version, and policies requiring current permissions.
10. **Protect credentials:** TLS, avoid tokens in URLs/logs, prevent replay, and use appropriate storage for browser/mobile/backend.
11. **Test failure paths:** invalid signature, wrong audience, wrong claim, unknown scope, app-only spoofing user, ID token sent to API, cross-tenant, and guessable resource IDs.
12. **Operational monitoring:** alert on mapping mismatches, unusual scope denials, and token validation failures; log redacted metadata rather than credentials.

## 16. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), Section 3.3: how scopes are requested and interpreted in OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing Bearer tokens and `invalid_token`, `insufficient_scope` responses.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, `scope` claim, and validation requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and scopes via trusted metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target resources/audiences.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): permission management, tokens, and OAuth 2.0 controls.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): `JwtGrantedAuthoritiesConverter`, `SCOPE_`, and resource server configuration.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, checking authorities at the method layer.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level authorization in resource APIs.

**Key takeaway:** Mapping scope to authority is the **step converting verified authorization data into the resource server's policy language**. In Spring Security, the `invoices.read` scope usually becomes `SCOPE_invoices.read`, yet this conversion is meaningful only when the token has the right issuer, audience, type, and lifetime. After `hasAuthority`, the API must still check principal, tenant, ownership, and real resources; **scope lets an action be considered, not automatically granted across all objects**.
