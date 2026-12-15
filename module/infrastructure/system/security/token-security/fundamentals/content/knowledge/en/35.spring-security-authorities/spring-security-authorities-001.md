# GrantedAuthority from Scope

Suppose an Invoice API in a Java system uses **Spring Security 6** to protect the `GET /api/invoices/INV-42` endpoint. The Authorization Server (AS) issues an **access token** with the scope `invoice:read`. The Resource Server (RS) validates the token, Spring converts this scope into a `GrantedAuthority` named **`SCOPE_invoice:read`**, and then checks permissions at the route or method level:

~~~java
@PreAuthorize("hasAuthority('SCOPE_invoice:read')")
public InvoiceDto findInvoice(String invoiceId) {
    // Still must check that the user has permission for THIS specific invoice.
    return invoiceService.loadAuthorizedInvoice(invoiceId);
}
~~~

This code is meaningful **only when** the user/application has been authenticated by a trusted access-token validation pipeline, Spring has **method security** enabled, and the business code enforces object-level authorization. A token containing `scope=invoice:read` **does not mean** the token bearer may view every invoice of every tenant.

The lesson **"GrantedAuthority from Scope"** belongs to the **Spring Security authorities** chapter of the **Security Token Security Fundamentals** module. The focus is the path from **OAuth 2.0 scopes in a JWT or opaque token** to **`GrantedAuthority`/`Authentication`** in Spring Security, configuring `JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`, opaque introspection, `hasAuthority` vs. `hasRole`, handling multi-issuer/multi-tenant setups, and testing authorization flaws.

**Overarching principle:** **A scope is a permission granted by the Authorization Server to an access token; a `GrantedAuthority` is how Spring Security represents a permission within an authentication session.** Mapping scope → authority must rely on a **verified token**, aligned with **issuer, audience, token type, and the API's own policy**. Correct mapping does not replace object authorization, token verification, scope minimization, revocation, or protection against stolen/replayed tokens.

## 1. Four Layers to Distinguish: Token, Scope, Authority, and Business Permission

A request to the Invoice API passes through independent layers:

~~~mermaid
flowchart TD
    A["Client sends access token"] --> B{"RS verifies JWT or introspection"}
    B -- "Invalid/expired/inactive token" --> X["401 Unauthorized / invalid_token"]
    B -- "Valid" --> C["Extract trusted scope/scp metadata"]
    C --> D["Converter: scope -> GrantedAuthority SCOPE_*"]
    D --> E["Authentication in SecurityContext"]
    E --> F{"Route/method requires matching authority?"}
    F -- "No" --> Y["403 Forbidden / insufficient_scope when appropriate"]
    F -- "Yes" --> G{"Tenant, ownership, and object policy?"}
    G -- "No" --> Y
    G -- "Yes" --> H["Execute API and audit"]
~~~

| Concept | Belongs To | Example | Question It Answers |
|---|---|---|---|
| **Access token** | OAuth 2.0, issued by AS | JWT JWS, JWE, or opaque string | Which credential is being presented to the RS? |
| **Scope** | Granted by AS for grant/token, interpreted by RS per contract | `invoice:read`, `invoice:write` | Which **category of operations** is the token permitted to perform? |
| **`GrantedAuthority`** | Spring Security | `SimpleGrantedAuthority("SCOPE_invoice:read")` | How did Spring map the claim into an application permission? |
| **`Authentication`** | Spring Security | `JwtAuthenticationToken` / `BearerTokenAuthentication` | Which principal was authenticated and what authorities does it hold? |
| **Domain/business permission** | Application/Resource Server | "An may view invoice INV-42 of tenant A" | Does the actor have permission on **the specific object**? |

**Never equate `scope` with a `ROLE_ADMIN` role**, and never treat `Authentication.isAuthenticated() == true` as proof that the user is authorized to perform every operation.

### Two Different Decisions

~~~text
Route-level permission:
  Does Authentication have "SCOPE_invoice:read"?

Object-level permission:
  Does current issuer+subject/client+tenant have read access
  to invoice INV-42?
~~~

The first can be checked with Spring's `hasAuthority`. The second typically requires a domain service, an owner/tenant-scoped repository query, or an authorization policy engine. Skipping the second layer can introduce **BOLA/IDOR** even when the OAuth token is completely valid.

## 2. What Is an OAuth 2.0 Scope and Why Do Only Granted Scopes Count?

Under OAuth 2.0, `scope` describes the scope of access requested and granted by the AS per policy. A client can *request* a scope, yet **the AS decides the final grant**. Request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=invoice%3Aread
~~~

It is not a self-fulfilling claim where "Client asks for `invoice:admin` and immediately receives `invoice:admin`." The AS must evaluate client registration, grant type, user consent/delegation when present, resource/audience, and policy before issuing a token.

### Illustrative JWT Access Token

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": ["invoice-api"],
  "client_id": "invoice-web",
  "scope": "invoice:read invoice:export",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "token-id-illustrative-001"
}
~~~

This is an **illustrative payload**, not yet a signed JWT. Anyone can write JSON like that; the RS must trust claims **only after** signature/issuer/audience/time/token-type verification or trusted introspection.

### Scope Syntax Is Usually a Space-Delimited String

~~~text
scope = "invoice:read invoice:export"

Parsed scopes:
  "invoice:read"
  "invoice:export"

DO NOT:
  "invoice:read" in "invoice:read-all" by substring
~~~

In RFC 6749, a scope string is a **list of space-separated scope-tokens**; each token has its own distinct identifier. `invoice:read-all` does not automatically equal `invoice:read`. Scopes **may look hierarchical by AS convention**, yet **neither OAuth nor Spring provides default "admin implies read" inheritance**.

### Scope, Audience, and Resource Indicator

Two tokens with identical scopes yet different audiences:

~~~text
Token A:
  iss=https://auth.example.test
  aud=invoice-api
  scope=read

Token B:
  iss=https://auth.example.test
  aud=payroll-api
  scope=read
~~~

**The Invoice API must reject Token B**, even though `read` looks matching. Scopes are interpreted within the **context of issuer + resource/audience + API contract**. RFC 8707 Resource Indicators help the AS issue tokens scoped to the right resource; the RS must still validate audience.

### Client Credentials Do Not Represent an End User

A token from `client_credentials` may represent a **workload/client identity**, not `sub=user:an`. If it carries `invoice:read`, the API may let the **service** read invoices under a dedicated workload permission; never automatically attribute it to user An or bypass tenant isolation.

## 3. `GrantedAuthority`: Permission Values Understood by Spring

In Spring Security, the `GrantedAuthority` interface represents an authority attached to `Authentication`. For simple permissions, the framework commonly uses `SimpleGrantedAuthority`:

~~~java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

GrantedAuthority readInvoice =
    new SimpleGrantedAuthority("SCOPE_invoice:read");

String value = readInvoice.getAuthority();
// value = "SCOPE_invoice:read"
~~~

### `Authentication` Wraps Principal and Authorities

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    for (GrantedAuthority authority :
            authentication.getAuthorities()) {
        // Log only sanitized decision categories if needed;
        // never log raw bearer tokens or principal secrets.
        String name = authority.getAuthority();
    }
}
~~~

**Never construct an `Authentication` with `authenticated=true` from a `scope` sent by a browser in a JSON body.** The framework must create the principal through a trusted authentication provider: JWT verification, opaque introspection, session authentication, or a reviewed mechanism.

### `GrantedAuthority` Does Not Automatically Come from Every JWT Claim

A JWT may contain:

~~~json
{
  "scope": "invoice:read",
  "custom_permissions": ["print"],
  "role": "superadmin"
}
~~~

Spring Security **does not convert every claim into an authority by default**. Mapping depends on the converter and token profile. A custom converter can add roles/permissions, yet must never turn claims **not authorized by the AS and agreed upon by the RS** into admin rights.

### Authorities Are Usually Strings, Not Complete ACLs

`SCOPE_invoice:read` is just an authority name. That string carries no information about record `INV-42`, tenant `A`, beneficiary, amount, or time conditions. Packing every object ID into scopes causes tokens and authorities to bloat, complicates revocation, and fails to reflect dynamic permissions. Use domain authorization where needed.

## 4. Default Mapping: From `scope`/`scp` to `SCOPE_*` in JWT

In Spring Security OAuth2 Resource Server, **`JwtGrantedAuthoritiesConverter`** reads common claims `scope` or `scp` from a `Jwt` and creates `GrantedAuthority` instances with the **default prefix `SCOPE_`**.

~~~json
{
  "sub": "user:an",
  "scope": "invoice:read invoice:export",
  "aud": ["invoice-api"]
}
~~~

Expected authorities with the default converter:

~~~text
SCOPE_invoice:read
SCOPE_invoice:export
~~~

A token may use `scp` depending on the issuer/contract:

~~~json
{
  "sub": "user:an",
  "scp": ["invoice:read", "invoice:export"]
}
~~~

Across common Spring Security 6.x versions, the converter supports well-known authority claims including `scope` and `scp`, handling strings or collections per contract. **Do not rely on guesswork if an AS emits both claims with differing values**: explicitly select one authoritative source in configuration, verify the dependency/version, and write tests.

### Default Flow of a JWT Resource Server

~~~text
HTTP request:
  Authorization: Bearer <signed-jwt-access-token>
       |
       v
BearerTokenAuthenticationFilter
       |
       v
JwtAuthenticationProvider
       |
       +-- JwtDecoder.decode(token):
       |      verify JWS + configured issuer/expiry/audience validators
       |
       +-- JwtAuthenticationConverter:
              JwtGrantedAuthoritiesConverter -> SCOPE_invoice:read
       |
       v
JwtAuthenticationToken(principal=Jwt, authorities)
       |
       v
AuthorizationManager / @PreAuthorize / business authorization
~~~

**Ordering is a security factor:** Never read `scope` from an unverified `Jwt` payload and grant `SimpleGrantedAuthority`. First the RS must authenticate the JWT against the right issuer/JWKS/algorithm/time/audience/token type, and only then map scopes.

### The `SCOPE_` Prefix Is Added by Spring, Not an OAuth Claim

~~~text
JWT claim:      scope = "invoice:read"
Spring authority:     "SCOPE_invoice:read"

JWT claim:      scope = "invoice:write"
Spring authority:     "SCOPE_invoice:write"
~~~

OAuth scopes **do not inherently contain the string `SCOPE_`**. If a token unexpectedly carries `scope="SCOPE_invoice:read"`, the default converter may produce `SCOPE_SCOPE_invoice:read`; that typically signals a contract/claim-mapping bug. Never patch around it by switching to substring comparisons.

## 5. How Do `hasAuthority`, `hasRole`, and `ROLE_` Differ?

`hasAuthority` checks the **exact authority name**. `hasRole` typically applies the **`ROLE_` role prefix** per Spring Security conventions; systems can configure a different role prefix, so always inspect application configuration.

~~~java
// Scope authority:
@PreAuthorize("hasAuthority('SCOPE_invoice:read')")

// Role authority:
@PreAuthorize("hasRole('ADMIN')")
// Typically checks authority "ROLE_ADMIN".

// Exact name:
@PreAuthorize("hasAuthority('ROLE_ADMIN')")
~~~

| Condition | What Is Typically Checked | Does a Token with Only `scope=invoice:read` Satisfy It? |
|---|---|---|
| `hasAuthority("SCOPE_invoice:read")` | Exact string authority | **Yes**, if the converter mapped it properly |
| `hasAuthority("invoice:read")` | Authority without prefix | **No** under the default converter |
| `hasRole("invoice:read")` | Typically `ROLE_invoice:read` | **No**, because scopes do not become roles |
| `hasRole("ADMIN")` | Typically `ROLE_ADMIN` | **No**, unless the app grants controlled roles |
| `isAuthenticated()` | Authentication considered authenticated by framework | **Does not prove the required scope is present** |
| `permitAll()` | Skips authentication/authorization checks on this matcher | **Not** appropriate for private business APIs |

### Common Anti-Pattern

~~~java
// WRONG with default JWT scope -> SCOPE_invoice:read.
@PreAuthorize("hasRole('invoice:read')")
public InvoiceDto getInvoice(String id) { /* ... */ }
~~~

Common mistakes take two forms:

1. **False deny:** The token carries the scope, yet the method checks the wrong prefix, resulting in 403.
2. **Privilege escalation:** A developer sees the failure and changes it to `permitAll()` or alters the global prefix without auditing the full role policy, accidentally exposing the endpoint.

**Right fix:** determine the source claim and converter output, then use `hasAuthority("SCOPE_invoice:read")` or a custom mapping **designed and tested consistently**.

### Never Infer Roles Automatically from Scopes

`scope=invoice:admin` **does not automatically produce** `ROLE_ADMIN`. If the system has a policy mapping an OAuth scope to an application role, declare an **explicit policy per issuer/resource/client** rather than using `replace("SCOPE_", "ROLE_")` for "convenience."

## 6. Do Not Let the Converter Become an Authorization Vulnerability

The converter runs after authentication, yet **the input scope still reflects grants issued by the AS under a contract**. Risks emerge when:

- The RS trusts the **wrong issuer**, skips audience validation, or accepts ID tokens in place of access tokens.
- The AS grants scopes unconstrained by client/resource while the RS treats them as global rights.
- The converter maps a custom claim such as `user_supplied_roles` to `ROLE_ADMIN`.
- A multi-issuer RS merges scopes from two providers that do not share the same meaning.
- Code puts `SCOPE_*` into authentication before the token is verified.
- The application maps `scope=read` to `read-all-tenants` permission without tenant binding.
- Permissions are revoked yet **an old JWT remains before `exp`**, and the converter keeps mapping old claims.

### Brief Threat Model

~~~text
AS-A issues JWT for Payroll API:
  aud=payroll-api
  scope=admin

Invoice API mistakenly validates signature only:
  decode token -> map "admin" -> SCOPE_admin
  route checks SCOPE_admin
  -> unauthorized cross-API access

Correct:
  verify trusted issuer, exact invoice-api audience,
  token purpose and lifetime BEFORE authority mapping.
~~~

**The trustworthiness of `GrantedAuthority` depends on the entire chain**: the AS issued valid grants, the token was properly verified, the converter mapped semantics faithfully, and the RS enforces resource-level rights. A syntactically valid claim from the wrong source or wrong audience must still be rejected.

## 7. Spring Security 6: Configuring JWT Resource Server and Route Authorities

In this example, the Invoice API **accepts access tokens exclusively via the `Authorization: Bearer` header**, never accepting `HttpSession`/cookies as authentication on API routes. This is a critical assumption when configuring CSRF and stateless sessions.

### Trusted Issuer and JWKS

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
          jwk-set-uri: https://auth.example.test/oauth2/jwks
~~~

Both URIs are **examples only**; production must obtain them from trusted issuer registration/discovery. When setting both `issuer-uri` and `jwk-set-uri`, compatible Spring Boot/Security versions may use the JWKS URI directly while still validating the issuer; **verify actual config/version behavior**. Even when properly configured, **the Invoice API's audience is not inferred from the issuer name**: a dedicated audience validator is required whenever the API contract demands it.

### Route-Level Authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class InvoiceJwtRouteSecurity {

    @Bean
    SecurityFilterChain invoiceJwtRoutes(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/api/invoices/**")
            // Only for Bearer-header-only endpoints.
            // If browser auth cookies are accepted, keep CSRF defenses.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoice:read")
                .requestMatchers(HttpMethod.POST, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoice:write")
                .requestMatchers(HttpMethod.DELETE, "/api/invoices/**")
                    .hasAuthority("SCOPE_invoice:delete")
                .anyRequest().denyAll())
            .oauth2ResourceServer(rs -> rs.jwt(withDefaults()));

        return http.build();
    }
}
~~~

**Reading the configuration accurately:** `requestMatchers(HttpMethod.GET, ...).hasAuthority(...)` evaluates the authority on requests **after the Resource Server has verified the JWT**. `STATELESS` only means HTTP sessions are not used to store authentication state across these routes; it **does not** exempt requests from issuer/audience/expiry validation.

### Filter Chain Notes

- `securityMatcher("/api/invoices/**")` scopes the **filter chain**, while `requestMatchers` scopes permissions **within the chain**.
- **Another filter chain** must protect remaining routes; without a safe catch-all, endpoints can bypass security filters depending on configuration.
- If a BFF in the same process uses browser cookies at `/web/**`, it needs a separate chain with **CSRF enabled**, session protection, and proper matcher ordering.
- Disable CSRF only because **credentials on this route are not auto-attached by browsers**. If another gateway/filter accepts cookies as authentication, re-evaluate.
- Having a granted scope does not replace ownership checks in services/repositories.

### `401` or `403`?

~~~text
No Bearer token / invalid signature / expired token / wrong audience:
  401 Unauthorized (invalid_token when appropriate)

Valid access token but missing SCOPE_invoice:write:
  403 Forbidden (insufficient_scope when appropriate)

Valid scope but invoice belongs to another user:
  403 or 404 according to privacy / resource policy
~~~

Responses and `WWW-Authenticate` details must follow **RFC 6750** and resource-concealment policies. Never turn missing-permission failures into `permitAll()` to "fix 403s."

## 8. `JwtGrantedAuthoritiesConverter`: Actively Choosing Claim and Prefix

Sometimes an AS issues tokens with `scp` instead of `scope` or requires a **different prefix** because the application already follows a distinct naming convention.

### When the AS Uses `scp`

~~~json
{
  "iss": "https://auth.example.test",
  "aud": ["invoice-api"],
  "sub": "user:an",
  "scp": ["invoice:read", "invoice:export"],
  "exp": 1800000900
}
~~~

Explicit mapping:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Configuration
class InvoiceScopeMapping {

    @Bean
    JwtAuthenticationConverter invoiceJwtAuthenticationConverter() {
        JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

        // Do not rely on auto-detecting "scope" or "scp"
        // when the AS token follows an explicit contract.
        scopes.setAuthoritiesClaimName("scp");
        scopes.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(scopes);
        return converter;
    }
}
~~~

The converter bean takes effect only when **wired into the Resource Server JWT authentication pipeline**; an explicit way within the same `SecurityFilterChain`:

~~~java
.oauth2ResourceServer(rs -> rs
    .jwt(jwt -> jwt.jwtAuthenticationConverter(
        invoiceJwtAuthenticationConverter
    )))
~~~

In this snippet, `invoiceJwtAuthenticationConverter` is an **injected variable/bean** passed into the configuration method (not a built-in framework name). The lines above are **a DSL fragment to attach to the chain**, not a standalone Java file.

**Never configure `scp` when the AS actually returns only `scope`**, otherwise every request may receive empty authorities and 403. Likewise, if the AS emits both `scope` and `scp` with differing values, choose the **authoritative source** per the AS/RS contract; do not union everything and unintentionally widen permissions.

### What Are the Risks of Changing the Prefix?

~~~java
scopes.setAuthorityPrefix("PERM_");
// scope "invoice:read" -> authority "PERM_invoice:read"
~~~

When changing the prefix, all old `hasAuthority("SCOPE_invoice:read")` rules **stop matching**. To stay aligned with Spring Resource Server conventions, keep `SCOPE_` unless there is a clear reason and all method/web rules are tested.

An empty prefix can be set in profiles that require it, yet doing so invites **naming collisions** between scopes and roles or internal authorities. Namespace intentionally rather than dropping prefixes merely to type fewer characters in `@PreAuthorize`.

### When `scope` Is a Space-Delimited String

~~~text
scope="invoice:read invoice:export"

Expected:
  SCOPE_invoice:read
  SCOPE_invoice:export
~~~

Some Spring Security versions support customizing the converter's delimiter; do not rely on that option if your dependency/version lacks it. For claims with unusual schemas, **normalize in an explicit, tested converter** rather than calling `split(",")` on data with unclear semantics.

### Never Infer Scope from `aud` or `sub`

~~~text
aud = invoice-api
sub = user:an
scope = invoice:read

Wrong mapping:
  aud=invoice-api -> SCOPE_invoice:admin

Correct:
  scope claim -> SCOPE_invoice:read
  aud claim   -> validated resource binding
  sub claim   -> validated principal identity
~~~

The three claims serve distinct purposes; never turn a token's target API into an admin scope.

## 9. `JwtAuthenticationConverter`: Principal Name and Authorities Are Two Separate Settings

`JwtAuthenticationConverter` builds `JwtAuthenticationToken` from a verified JWT, containing principal and authorities. Beyond authority mapping, it lets you select which claim serves as the principal name:

~~~java
JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
converter.setJwtGrantedAuthoritiesConverter(scopes);
converter.setPrincipalClaimName("sub");
~~~

For user-delegated access tokens, `sub` typically describes the end user per issuer. For `client_credentials`, `sub` may be the client/workload or carry no user semantics, depending on the AS profile.

### Choosing `client_id` as the Principal Name Can Cause Confusion

If changed:

~~~java
converter.setPrincipalClaimName("client_id");
~~~

then `Authentication.getName()` may become `invoice-web`, **no longer `user:an`**. If a domain service uses `getName()` to check ownership, it may compare a client ID against a user ID and introduce authorization bugs. **Never change the principal claim merely to display a prettier name in logs**; distinguish actor vs. client vs. subject clearly.

### Multi-Issuer and Subject Mapping

`sub` is typically unique **only within an issuer's scope**. Two ASes can issue `sub="123"` for two different people:

~~~text
AS A: iss=https://login-a.example.test, sub=123  -> Alice
AS B: iss=https://login-b.example.test, sub=123  -> Bob

Unsafe identity key:
  subject = "123"

Safer identity key:
  issuer + subject + tenant/trust context
~~~

If an application relies solely on `Authentication.getName()` and ignores the issuer in a multi-issuer setup, object permissions can collide. A trusted identity adapter should preserve **issuer, subject, clientId, tenant, and grant type**.

### Rule for Custom Principals

Never build a principal from `X-User-Id`, `tenant` in a request body, or an unverified JWT payload. Spring converters must read claims exclusively from **trusted decoder output**; business authorization takes identity from the framework-managed `SecurityContext`.

## 10. JwtDecoder Must Verify the Token **Before** the Mapper Grants Scope Authorities

If the token is a JWS access token, a self-contained payload claiming `scope=invoice:admin` is **untrusted data** until the RS verifies:

1. **JWS signature** with a trusted AS verification key and algorithm allowlist.
2. **Exact `iss` match**, rejecting self-asserted issuers.
3. **`aud` containing `invoice-api`**, matching this RS's exact resource.
4. **`exp`, `nbf`**, and `iat`/max lifetime when required by policy.
5. **Token type/purpose** is an OAuth access token, not an OIDC ID token or refresh token.
6. **Sender binding** if the token is DPoP/mTLS-bound.
7. **Revocation/state** if security policy requires blocking prior to expiry.

### Illustrative Spring JWT Validator

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class TrustedInvoiceJwtValidation {
    private static final String ISSUER =
        "https://auth.example.test";
    private static final String JWKS =
        "https://auth.example.test/oauth2/jwks";

    @Bean
    JwtDecoder invoiceJwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience() != null &&
                jwt.getAudience().contains("invoice-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Unexpected token audience",
                    null));
        };

        // Example skew=10s; choose in production based on clock drift and TTL.
        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                new JwtIssuerValidator(ISSUER),
                new JwtTimestampValidator(Duration.ofSeconds(10)),
                audience));

        return decoder;
    }
}
~~~

**Important:** `setJwtValidator` can **replace** the default validator chain; when customizing, retain all required issuer/time/audience/profile validators. This snippet shows three concrete validators and **does not yet** implement every `typ`/RFC 9068, DPoP/mTLS, and revocation requirement. Missing controls must be implemented per the token contract.

### Why Can't Scope Mapping Replace Signature and Audience Checks?

~~~text
Attacker sends:
  JWT payload:
    scope = "invoice:write"
    iss   = "https://evil.invalid"
    aud   = "invoice-api"

UNSAFE:
  parse payload
  map scope -> SCOPE_invoice:write
  allow POST

SAFE:
  verify trusted AS signature + issuer + aud + time + token purpose
  reject before any scope mapping.
~~~

### Accept Only an Agreed Token Profile

Never route a token into `JwtDecoder` merely because it has three dot-separated segments; an **opaque token** can also contain dot characters. Token format must be selected by trusted issuer/resource/client contract, never by attacker input, to prevent authentication fallback/downgrade attacks.

## 11. Opaque Tokens: Scope Becomes Authority After Introspection `active=true`

With opaque/reference access tokens, the RS calls **RFC 7662 Token Introspection** to verify token state:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <redacted-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<percent-encoded-access-token>&token_type_hint=access_token
~~~

**Illustrative** valid response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "client_id": "invoice-web",
  "aud": ["invoice-api"],
  "scope": "invoice:read invoice:export",
  "exp": 1800000900,
  "token_type": "Bearer"
}
~~~

In Spring Security Opaque Token Resource Server, `OpaqueTokenIntrospector` processes introspection results and builds the principal; scopes can be mapped to `GrantedAuthority` with the **`SCOPE_`** prefix per the corresponding pipeline. There is no JWS signature verification at the RS for an **opaque reference token**, yet strict **TLS/AS authentication/trusted endpoint** requirements apply.

### `active=false` Must Always Be Rejected

~~~json
{"active": false}
~~~

An introspection HTTP **200 OK** with `active=false` **grants zero permissions**. Never construct an authenticated principal and authorities merely because the HTTP status was 200. If JSON `active` is absent, `null`, or the string `"true"` instead of a boolean, **reject per schema/contract** rather than coercing loosely.

### Optional Fields in RFC 7662

`iss`, `aud`, `scope`, and `exp` may be **optional** in responses depending on the AS. If the Invoice API requires audience isolation or expiry enforcement, **the AS/RS contract must supply sufficient evidence**; never treat missing `aud` as "usable on every API." An active token lacking the route's required scope **must never automatically map to read/write permissions**.

### Opaque Pipeline

~~~text
Authorization: Bearer <opaque-token>
        |
        v
BearerTokenAuthenticationFilter
        |
        v
OpaqueTokenAuthenticationProvider
        |
        v
OpaqueTokenIntrospector.introspect(token)
  trusted AS + RS credential + active check + attributes
        |
        v
Authenticated principal + SCOPE_invoice:read
        |
        v
Route/method authorization + tenant/object ACL
~~~

**Never use a converter to bypass `active=false` or trust claims from a client body.** `GrantedAuthority` must be created **after** successful introspection and policy validation.

## 12. Spring Security Opaque Configuration and Authority Mapping

Example Boot properties for **an opaque-token-only API**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: invoice-resource-server
          client-secret: <secret-from-protected-config>
~~~

Never commit **real introspection client secrets** into Git or Java source. This is the **RS's credential used at the AS**, distinct from Invoice Web's `client_id` and distinct from the access token presented by browsers.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class InvoiceOpaqueRouteSecurity {
    @Bean
    SecurityFilterChain invoiceOpaqueRoutes(HttpSecurity http)
            throws Exception {
        http
            .securityMatcher("/opaque-api/invoices/**")
            // For Bearer header only; does not accept auth cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/opaque-api/invoices/**")
                    .hasAuthority("SCOPE_invoice:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(rs -> rs
                .opaqueToken(withDefaults()));
        return http.build();
    }
}
~~~

Spring `OpaqueTokenIntrospector` and mappings can be customized for proprietary AS claim schemas. Any custom introspector must uphold **`active`, issuer/trust, audience, expiry, and scope normalization** per contract; never return an authority like `ROLE_ADMIN` to every caller for testing convenience.

### JWT and Opaque Do Not Necessarily Share the Same Principal Class

Typically:

~~~text
JWT:
  JwtAuthenticationToken
  principal = Jwt
  authorities from JwtAuthenticationConverter

Opaque:
  BearerTokenAuthentication
  principal implements OAuth2AuthenticatedPrincipal
  authorities from introspection results
~~~

**Business code should not blindly depend on `@AuthenticationPrincipal Jwt` if routes also support opaque tokens.** Use a trusted adapter producing a unified domain identity (issuer, subject, clientId, tenant, authorities) after token validation, never parsing token strings inside controllers.

## 13. Custom `OpaqueTokenIntrospector`: Check Token State First, Then Map Scope

Suppose the AS returns scopes in the introspection response as a string:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": "invoice-api",
  "sub": "user:an",
  "scope": "invoice:read invoice:export",
  "exp": 1800000900
}
~~~

The RS wants to enforce a policy **mapping only scopes recognized by the Invoice API**: `invoice:read`, `invoice:write`, and `invoice:export`. The decorator example below **assumes `delegate` is a trusted introspector that already handles `active` and calls the right AS**. Never use a delegate that returns a principal from the caller's HTTP body.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class TrustedInvoiceScopeIntrospector
        implements OpaqueTokenIntrospector {

    private static final String ISSUER = "https://auth.example.test";
    private static final String AUDIENCE = "invoice-api";
    private static final Set<String> ALLOWED_SCOPES =
        Set.of("invoice:read", "invoice:write", "invoice:export");

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    TrustedInvoiceScopeIntrospector(
            OpaqueTokenIntrospector delegate,
            Clock clock) {
        this.delegate = delegate;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String accessToken) {
        // Delegate: HTTPS + RS client authentication,
        // validate active=true (Boolean) with trusted AS.
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(accessToken);

        if (!ISSUER.equals(principal.getAttribute("iss"))) {
            throw invalid("Unexpected token issuer");
        }
        if (!audienceMatches(principal.getAttribute("aud"))) {
            throw invalid("Unexpected token audience");
        }

        Instant exp = normalizedExp(principal.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw invalid("Token expired or missing exp");
        }

        // Example contract requires scope string, not arbitrarily
        // accepting a JSON array or another type.
        Object rawScope = principal.getAttribute("scope");
        if (!(rawScope instanceof String scopesText)) {
            throw invalid("Unexpected scope schema");
        }

        Set<GrantedAuthority> authorities = new LinkedHashSet<>();
        for (String scope : scopesText.trim().split("\\s+")) {
            if (ALLOWED_SCOPES.contains(scope)) {
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // Never auto-promote custom roles from user-controlled claims.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities);
    }

    private static boolean audienceMatches(Object raw) {
        if (raw instanceof String value) {
            return AUDIENCE.equals(value);
        }
        return raw instanceof Collection<?> values &&
            values.contains(AUDIENCE);
    }

    private static Instant normalizedExp(Object raw) {
        if (raw instanceof Instant instant) return instant;
        if (raw instanceof Number epochSeconds) {
            return Instant.ofEpochSecond(epochSeconds.longValue());
        }
        return null;
    }

    private static OAuth2AuthenticationException invalid(String reason) {
        return new OAuth2AuthenticationException(
            new OAuth2Error("invalid_token", reason, null));
    }
}
~~~

### Understanding the Limits of the Example

1. The delegate **must already have verified `active=true`**, AS credentials, and TLS. The decorator does not re-check `active` here nor send HTTP requests itself; a broken delegate breaks the security model.
2. This section assumes the AS contract **mandates returning `iss`, `aud`, `exp`, and `scope`**. RFC 7662 does not make all those claims mandatory; if an AS uses a different schema, **adapt the adapter/contract deliberately** rather than defaulting to wildcards.
3. Some introspectors **normalize `scope` to a collection** and `exp` to an `Instant`; this snippet intentionally requires a `scope` string. When your framework/provider differs, test empirically and support the approved type.
4. If `scope` is empty, the converter generates **zero SCOPE authorities**. APIs protected by `hasAuthority("SCOPE_invoice:read")` will reject requests.
5. Scopes outside `ALLOWED_SCOPES` are **ignored** and never mapped to roles. Choosing the allowlist is an **Invoice API** policy; redesign for other resources.
6. `exp` may vary in precision/NumericDate type; production must validate schema/overflow/clock skew per policy. The snippet illustrates strict expiration.
7. The converter does not verify `client_id`/subject/tenant, DPoP/mTLS, or object ownership. Those constraints must be enforced separately.
8. **Never let introspection HTTP 401/5xx/timeout errors turn into an `active=true` principal.** Fail closed or use still-valid cache entries per policy.

### Wiring the Decorator to Avoid Circular Dependencies

In Spring, a `@Bean OpaqueTokenIntrospector` must not inject a bean of **the exact same type** it provides without `@Qualifier`/explicit instantiation, or a circular dependency occurs. Construct the **trusted delegate** via a provider-supported builder/class, or register a separate qualified bean, then wrap it:

~~~text
Trusted AS HTTP introspector (qualified "trustedDelegate")
   |
   v
TrustedInvoiceScopeIntrospector(trustedDelegate, Clock.systemUTC())
   |
   v
OAuth2 Resource Server opaqueToken authentication
~~~

Classes/builders for creating delegates vary across **Spring Security versions**; confirm exact signatures and authentication methods (Basic/mTLS/other) rather than copying a constructor missing from your dependency. When writing tests, **mock the delegate to return a verified principal**, ensuring decorator tests do not accidentally skip testing the provider's HTTP `active=false` handling.

### Auditing the Mapping from Scope to Authority

~~~text
AS scope (trusted):    invoice:read invoice:export
RS allowlisted scopes: invoice:read, invoice:write, invoice:export
Mapped authorities:   SCOPE_invoice:read, SCOPE_invoice:export

Not mapped:
  ROLE_ADMIN
  SCOPE_payroll:write
  SCOPE_invoice:write   (not granted by AS)
~~~

**Never automatically add `SCOPE_invoice:write` simply because the client holds `invoice:read`.** Write permission is a separate grant that must be issued by the AS or explicitly granted by a distinct domain policy.

## 14. Method Security: `@PreAuthorize` Using Authorities and Policy Objects

Route-level checks block requests missing required scopes. **Method security** places conditions closer to business operations, even when methods are invoked from multiple endpoints.

### Enabling Method Authorization

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodAuthorizationConfiguration {}
~~~

In Spring Security 6, `@EnableMethodSecurity` activates method-security mechanisms, including `@PreAuthorize`. **Never assume annotations take effect without enabling the mechanism** in the application.

### Checking Scopes at the Service Boundary

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class InvoiceQueryService {

    @PreAuthorize("hasAuthority('SCOPE_invoice:read')")
    public InvoiceDto getInvoiceSummary(
            @P("invoiceId") String invoiceId) {
        // Insufficient alone: must check ownership/tenant during data access.
        return readWithOwnerAndTenantConstraint(invoiceId);
    }
}
~~~

`@P("invoiceId")` ensures the parameter name is available to Spring Security expressions when compiled Java parameter metadata is absent; you can also enable `-parameters` per verified build settings.

### Combining Scope with Object Authorization

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;

@PreAuthorize(
    "hasAuthority('SCOPE_invoice:read') and " +
    "@invoicePolicy.canRead(authentication, #invoiceId)")
public InvoiceDto findInvoice(@P("invoiceId") String invoiceId) {
    return invoiceRepository.load(invoiceId);
}
~~~

`invoicePolicy` is a **registered** Spring bean with a `canRead(Authentication, invoiceId)` method checking trusted identity and object permissions. The snippet is a **method-level illustration**, not a standalone class with a prebuilt `invoiceRepository`.

Example policy for a **single trusted issuer, user-delegated route**:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

interface InvoiceOwnershipRepository {
    boolean ownerCanRead(
        String invoiceId, String trustedUserSubject);
}

@Component("invoicePolicy")
final class InvoicePolicy {
    private final InvoiceOwnershipRepository ownership;

    InvoicePolicy(InvoiceOwnershipRepository ownership) {
        this.ownership = ownership;
    }

    public boolean canRead(Authentication authentication,
                           String invoiceId) {
        if (authentication == null ||
            !authentication.isAuthenticated() ||
            invoiceId == null || invoiceId.isBlank()) {
            return false;
        }

        // VALID ONLY WHEN authentication.getName() has been
        // configured as the trusted user sub from the right issuer.
        return ownership.ownerCanRead(
            invoiceId, authentication.getName());
    }
}
~~~

**Multi-tenant/multi-issuer production systems should not rely solely on `getName()`**. Pass the full domain identity `(issuer, subject, tenant, delegatedActor...)` from a trusted adapter and query **matching tenant + owner**. `client_credentials` is not a user subject.

### Proxies and Self-Invocation

With AOP proxy-based method security, **internal `this.method()` calls within the same object** can bypass the proxy and thus skip `@PreAuthorize` under default behavior. Never place the entire permission check solely in an annotation and invoke it via internal helpers. Verify implementation mode/proxy behavior and keep **object-level authorization at the point of data execution**.

### Choosing Where to Place Checks

| Layer | What to Check | What Not to Infer |
|---|---|---|
| `SecurityFilterChain`/request matcher | Which scope a route needs, token authenticated | URL matcher implies permission on every object |
| `@PreAuthorize` on service | Scope + policy invoked with parameters | Every internal call passes through a proxy |
| Domain service/repository | Tenant/owner, invoice status, delegation | Token with `invoice:read` implies default ownership |
| Database authorization constraints | Row/tenant/resource constraints | UI filtering alone is sufficient |

For list-returning APIs, **filter by principal/tenant inside the query** rather than loading all records and relying on the frontend to hide rows. Scopes determine only the type of access, not row isolation.

## 15. Scope Is Not Role, Role Hierarchy, or Permission Inheritance

A model can include all three:

~~~text
OAuth scope:   invoice:read
Spring auth:   SCOPE_invoice:read

Application role: InvoiceReviewer
Spring auth:     ROLE_INVOICE_REVIEWER

Domain permission:
  canApproveInvoice(invoiceId, amount, tenant)
~~~

**They are not automatically equivalent.** An internal role may represent multiple domain permissions, whereas OAuth scopes govern what API operations a client/app is authorized by the AS to perform.

### If Custom Role Claims Must Be Mapped

Suppose the AS issues an `app_roles` claim **under a reviewed contract**, not a user-editable profile field:

~~~json
{
  "iss": "https://auth.example.test",
  "aud": "invoice-api",
  "scope": "invoice:read",
  "app_roles": ["invoice_reviewer"]
}
~~~

A converter may add `ROLE_INVOICE_REVIEWER` **only when** trusted issuer/resource/client/claim semantics permit it. For custom claims:

- Enforce a role-name allowlist and dedicated namespace rather than turning every claim string into `ROLE_*`.
- Define mappings in a versioned security policy.
- Never allow roles from ID tokens or self-asserted user profiles to substitute for an access-token contract.
- Never let AS-B's `app_roles=admin` automatically equal AS-A's `ROLE_ADMIN`.
- Check role expiration/revocation policies alongside scopes when roles change post-issuance.

### Role Hierarchy Is Not OAuth Scope Hierarchy

Spring Security supports authority/role hierarchies per configuration. An internal declaration such as:

~~~text
ROLE_INVOICE_ADMIN > ROLE_INVOICE_REVIEWER
~~~

does not mean OAuth `scope=invoice:admin` automatically grants `invoice:read`. When hierarchies are needed, design and test them **strictly within the right namespace, resource, and issuer**. Never allow role hierarchies to cross tenant boundaries or bypass financial/approval rules.

### Never Map via String Replacement

~~~text
UNSAFE:
  authority = "ROLE_" + rawScope

  rawScope could be "ADMIN" from an AS profile
  where ADMIN has a different or untrusted meaning.

SAFER:
  explicitly grant SCOPE_... from trusted AS scope.
  explicitly grant ROLE_... only from reviewed role contract.
~~~

**Fail closed on unknown claims:** Just because an AS adds a new field does not mean the RS should map it to an authority. Missing authorities cause 403s that call for updating the contract, never "fixing" by opening all roles.

## 16. Multi-Issuer and Multi-Resource: Identical Scope Names May Not Mean Identical Rights

A Resource Server serving multiple tenants/issuers may receive:

~~~text
AS-A:
  iss = https://auth-a.example.test
  aud = invoice-api
  scope = read
  meaning = read own invoices

AS-B:
  iss = https://auth-b.example.test
  aud = invoice-api
  scope = read
  meaning = read shared reports only
~~~

If both converters emit `SCOPE_read` and the route checks `hasAuthority("SCOPE_read")`, the system can **wrongly conflate permissions** across two security domains.

### Mitigations

1. Use a **trusted issuer allowlist** and dedicated decoders/introspectors or explicitly configured resolvers per issuer.
2. Ensure token `aud` matches the resource, `typ` matches the profile, and client/grant are allowed.
3. Map scopes to **internal capabilities** keyed by `issuer + resource + token profile` rather than dumping all scope strings into one flat namespace.
4. For tenants with differing policies, check tenant authorities separately alongside **row-level constraints**.
5. Prevent AS mix-up, key confusion, and remote JWKS fetches from unverified tokens.
6. Audit mapping changes: an issuer introducing a new scope must never unlock permissions on another API merely due to name collision.

### Never Let Callers Choose the Verifier via Self-Asserted Input

~~~text
Attacker-controlled request:
  X-Issuer: https://evil.invalid
  ?validationMode=opaque

UNSAFE:
  choose issuer/JWKS/introspection endpoint directly from header/query.

SAFER:
  trusted route + allowlisted issuer registration
  + token cryptographic/trust validation
  + normalized authorities per issuer/resource policy.
~~~

A filter selecting an issuer from an `iss` read out of an **unverified** JWT may use it solely as an **untrusted routing hint into a small allowlist**, never expanding trust to fetch arbitrary new issuers from the Internet. After routing, the issuer must be verified precisely by the trusted verifier.

### Identity Models Should Capture Full Dimensions

~~~java
record VerifiedActor(
    String issuer,
    String subject,
    String clientId,
    String tenantId,
    java.util.Set<String> capabilities
) {}
~~~

For user routes, `subject` is the authenticated user; for service-to-service `client_credentials`, the actor may be a workload with operations having no end user. Never force every access token into "current human user" to avoid confused deputy flaws.

## 17. Authorities in a JWT Are a **Snapshot**: Changing Scopes/Roles Does Not Rewrite Old Tokens

A JWT access token signed by the AS contains:

~~~json
{
  "scope": "invoice:read invoice:approve",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

If an administrator revokes `invoice:approve` at minute two, **the previously signed JWT does not alter its payload**. `JwtGrantedAuthoritiesConverter` can continue mapping `SCOPE_invoice:approve` for the old token until expiry unless the RS enforces **additional policy state/revocation**.

### Revocation Across Token Types

| Condition | Offline-Verified JWT RS | Opaque RS Using Introspection |
|---|---|---|
| Scope/role removed in AS | Old JWT still carries the snapshot authority | AS can return inactive or updated metadata per state/policy |
| User logs out of RP | RP cookie/session expires; bearer JWT may remain valid | Token can be revoked by AS if flow/policy does so |
| Access token revoked | RS cannot know automatically if checking JWS only | AS can return `active=false` on the next check |
| RS decision cache | JWT `exp` and denylist state must be checked | Caching `active=true` can extend revocation lag |
| Key rotation | Old public signing key may still verify JWTs | Introspection usually does not depend on RS caching JWS keys |

### Principles for Sensitive Permission Changes

- **Short access-token TTLs** shrink the stale-authority window yet **do not revoke immediately**.
- **Refresh token rotation/grant revocation** blocks minting new tokens via old credentials, without automatically invalidating already-issued JWT access tokens.
- **Opaque introspection** or JWT denylists/event-driven revocation can enforce policies sooner if cache/revocation propagation meets SLOs.
- **Dynamic domain permission checks** in services/repositories can block actions immediately when ACLs change, though latency/consistency/caching must be managed.
- For highly sensitive actions, require **step-up authentication, transaction approval**, narrow audiences/scopes, and live policy state at commit time.

### Never Cache `Authentication` Indefinitely

In a stateless bearer RS, each new request must be authenticated per token/policy; storing `GrantedAuthority` from an initial request in an unbounded singleton/static cache bypasses expiration and revocation.

If authorization decisions must be cached, key caches by **verified issuer + subject/client + tenant + resource + policy version + expiry/revocation semantics**, with bounded TTLs. Never use raw tokens in metrics or logged cache keys.

## 18. GrantedAuthority Alone Does Not Prevent CSRF, Bearer Replay, or Token Substitution

A valid `GrantedAuthority` is a **permission condition**, not proof that the current sender legitimately holds the token.

### Bearer Token Theft/Replay

~~~text
T0: AS issues access token A1:
    scope=invoice:read, aud=invoice-api, exp=T0+5min.

T1: Attacker obtains A1 from client logs.

T2: Attacker sends Authorization: Bearer A1.
    JwtDecoder verifies signature and claims.
    Converter maps -> SCOPE_invoice:read.
    Route authorizes GET /api/invoices/INV-42.

Risk:
    If A1 remains valid and unbound to client key,
    attacker can reuse identical bearer token.
~~~

Shortening token lifetimes narrows the replay window; it does not prevent immediate use after theft. For higher risk levels, consider:

- **DPoP (RFC 9449):** RS verifies the request's DPoP proof JWT, key thumbprint `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay store, `ath`, and nonce when required.
- **mTLS-bound tokens (RFC 8705):** verify the connection's client certificate and `cnf.x5t#S256`.
- **Revocation/introspection/denylists** when access tokens must be blocked prior to `exp`.
- **Protect TLS, logs, storage, and gateway headers** so bearer tokens never leak.

**Never assume enabling `oauth2ResourceServer().jwt()` or `opaqueToken()` automatically verifies DPoP/mTLS.** Sender proof is a **distinct token validation layer per profile and framework version**, executed before accepting mapped authorities.

### CSRF When Access Tokens Reside in Cookies

If a server lets browsers automatically send **JWT access tokens in an `HttpOnly` cookie**, cross-site requests can include that cookie per `SameSite`/cookie policies. A JWT signature and `SCOPE_invoice:write` **do not confirm the browser request was intentionally initiated by the user**.

~~~text
Browser -> BFF:
  Cookie: __Host-session=<opaque>
  Requires CSRF proof / Origin policy for unsafe requests.

BFF -> Resource Server:
  Authorization: Bearer <access token>
  Requires issuer/audience/scope/object authorization.
~~~

In a BFF architecture, **CSRF guards at the BFF** must execute **before downstream side effects**. Never disable CSRF globally because "we use JWTs"; only truly **Bearer-header-only** routes free of ambient browser credentials have a different threat model.

### Never Use OIDC ID Tokens to Grant Resource Server Authorities

~~~text
ID token:
  aud = invoice-web
  purpose = authenticate user to relying party

Access token:
  aud = invoice-api
  purpose = authorize API request
~~~

ID tokens can contain custom roles or scope-like claims, yet must never be accepted as **OAuth access tokens** at the Invoice API simply because the OP's signature is valid. The RS must verify token purpose/profile and audience; otherwise an ID token meant for an RP can be misused as an API credential.

### Gateway Header Propagation

A gateway can forward identity to a backend via trusted headers (after verifying JWT/introspection), provided:

- The gateway **strips/overwrites caller-supplied headers** such as `X-User`, `X-Scopes`, and `X-Roles`.
- The backend accepts those headers solely over a **trusted mTLS/network path** or verified signed internal assertion.
- The gateway checks proper issuer/audience/token type while the backend still enforces **domain permissions**, or performs end-to-end token verification per architecture.
- Never map `X-Scope: invoice:admin` straight from the Internet into `SCOPE_invoice:admin`.

**An authority is trustworthy only if both the claim source and the path to its point of use are trustworthy.**

## 19. Testing Scope Mapping: Unit, Web, and Integration

Testing must be split into **three tiers**, because some Spring Security mock tests inject a fake `Authentication` into context and **bypass `JwtDecoder` or live AS introspection**.

### Tier 1 — Unit Testing `JwtGrantedAuthoritiesConverter`

With a `Jwt` **constructed solely in test**, test conversion in isolation:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

class InvoiceScopeConverterTest {
    @Test
    void mapsSpaceSeparatedScopeWithPrefix() {
        Jwt jwt = Jwt.withTokenValue("test-only-token")
            .header("alg", "RS256")
            .issuer("https://auth.example.test")
            .audience(java.util.List.of("invoice-api"))
            .issuedAt(Instant.parse("2026-11-23T00:00:00Z"))
            .expiresAt(Instant.parse("2026-11-23T00:15:00Z"))
            .claim("scope", "invoice:read invoice:export")
            .build();

        JwtGrantedAuthoritiesConverter converter =
            new JwtGrantedAuthoritiesConverter();

        assertThat(converter.convert(jwt))
            .extracting(authority -> authority.getAuthority())
            .containsExactlyInAnyOrder(
                "SCOPE_invoice:read",
                "SCOPE_invoice:export");
    }
}
~~~

**Crucial:** `Jwt.withTokenValue("test-only-token")` **does not sign the JWT**, and a converter unit test **does not prove a forged bearer token would be rejected by the RS**. This tests mapping only. Because no trusted AS signature/key is involved, never cite its pass as proof of end-to-end token security.

### Tier 2 — Web Authorization Testing via Spring Security Test

`MockMvc` example using the `jwt()` request post-processor:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Example inside a @SpringBootTest/@AutoConfigureMockMvc test class:
// mockMvc is the injected MockMvc.
//
// This test puts a mock JWT Authentication onto the request;
// it DOES NOT run JwtDecoder signature validation.

mockMvc.perform(get("/api/invoices/INV-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_invoice:read"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/invoices/INV-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_invoice:export"))))
    .andExpect(status().isForbidden());
~~~

**Note:** This snippet is a **test fragment** requiring imports/fixtures (`MockMvc`, `SimpleGrantedAuthority`, invoice test data, and mock repositories) in a real test class. Returning **200** also depends on the invoice existing and matching owner/tenant policy for the test actor; otherwise assert status/decision per fixture.

The `jwt()` test helper assists in verifying route/method authorization by authorities, yet **skips the decoder, signing, issuer, audience, `alg`, and expiry**. To prove those are enforced, write integration tests using **tokens signed by a test AS key** and a test-trusted JWKS endpoint rather than `jwt()` alone.

### Tier 3 — End-to-End JWT or Opaque Validation

**JWT integration tests** should:

1. Generate test AS key pairs/JWKS in test fixtures **without production secrets**.
2. Sign JWS access tokens with realistic `iss`, `aud`, `scope`, `exp`, and profile.
3. Send `Authorization: Bearer` to an app context running the **real `JwtDecoder`**.
4. Test bad signatures, unexpected `alg`, unknown `kid`, wrong issuer/audience, ID tokens, and expired tokens.
5. Verify **401 on authentication failure**, **403 when scope is missing**, and **denial** on wrong object ownership.

**Opaque integration tests** should:

1. Host a **test-owned fake/mock Authorization Server introspection endpoint** verifying RS client authentication and form encoding.
2. Return `{"active":true}`, `{"active":false}`, malformed JSON, missing fields, 401, 429, 503, and timeouts.
3. Verify mapped authorities appear in `Authentication` only when responses are **trusted and active**.
4. Test exact scope parsing and all audience/issuer/expiry contract checks.
5. Test cache TTL never exceeding `exp` and revocation SLOs; simulate a revoke event + stale response race.

**Never run these tests against production AS/token endpoints** and never store real tokens in test snapshots or console logs.

### Checking Default `scope`/`scp` via Unit Tests

~~~text
JWT scope claim string:
  "invoice:read invoice:write"
Expected:
  SCOPE_invoice:read
  SCOPE_invoice:write

JWT scp claim list:
  ["invoice:read", "invoice:export"]
Expected with supported/default or explicit converter:
  SCOPE_invoice:read
  SCOPE_invoice:export

JwtAuthenticationConverter configured for claim "scp":
  JWT only has "scope" -> no SCOPE authorities.

Wrongly configured prefix "":
  authority="invoice:read" not "SCOPE_invoice:read".
~~~

**Do not treat tests running solely with `@WithMockUser(roles="ADMIN")` as testing OAuth scope mapping.** `@WithMockUser(roles="ADMIN")` produces role-style authorities (typically `ROLE_ADMIN`), not `SCOPE_invoice:read` mapped from a verified access token.

## 20. Negative Testing and Permission Boundary Matrix

Assumptions:

~~~text
Trusted AS issuer:     https://auth.example.test
Invoice Resource:      aud=invoice-api
JWT profile:           signed RS256 / expected access token type
Opaque profile:        RFC7662 introspection active=true
Default converter:     scope/scp -> SCOPE_*
GET invoice route:     requires SCOPE_invoice:read
POST invoice route:    requires SCOPE_invoice:write
DELETE invoice route:  requires SCOPE_invoice:delete
User-subject:          user:an
Invoice INV-42:        owner=user:an, tenant=org-A
Invoice INV-99:        owner=user:binh, tenant=org-B
~~~

| Test Case | Input / State | Expectation |
|---|---|---|
| **Single valid scope** | `scope=invoice:read` | Has `SCOPE_invoice:read` |
| **Multiple scopes in string** | `scope="invoice:read invoice:export"` | Two distinct `SCOPE_*` authorities |
| **`scp` as collection** | `["invoice:read","invoice:export"]` | Mapped properly per converter/contract |
| **No `scope`/`scp`** | Valid JWT with no scope | Does not auto-grant `SCOPE_invoice:read` |
| **Empty scope** | `scope=""` | No read/write permissions |
| **Duplicate scope** | `scope="invoice:read invoice:read"` | Grants no extra rights; set semantics |
| **Scope substring** | `invoice:read-all` instead of `invoice:read` | Does not match `SCOPE_invoice:read` |
| **Scope casing** | `Invoice:Read` vs `invoice:read` | Not treated as equal when contract is case-sensitive |
| **Pre-prefixed scope** | `scope=SCOPE_invoice:read` | Do not strip/add prefixes arbitrarily; test contract mismatch |
| **Custom `scp` only** | Converter forces `scope`, token has only `scp` | Unmapped, exposes config bug, never `permitAll` |
| **Conflicting `scope` and `scp`** | One claims read, other claims admin | Choose authoritative claim explicitly, never union |
| **Unknown scope** | `scope=finance:superuser` | Does not auto-map to Invoice admin |
| **Role-like scope** | `scope=ADMIN` | Does not implicitly grant `ROLE_ADMIN` |
| **`hasAuthority` right prefix** | Authentication holds `SCOPE_invoice:read` | GET passes authority guard |
| **`hasAuthority` wrong prefix** | Guard demands `invoice:read` | 403, do not drop the guard |
| **`hasRole` instead of scope** | Guard `hasRole("invoice:read")` | 403 under default `ROLE_` convention |
| **`hasRole("ADMIN")`** | Token has only read scope | 403 |
| **`isAuthenticated()` used for writes** | Token has only read, POST checks only authenticated | Test fails; POST must require write |
| **Accidental `permitAll()` on route** | Private endpoint exposed publicly | Test fails; deny-by-default |
| **Invalid JWT signature** | Attacker edits payload scope to admin | 401 before authority mapping |
| **JWT `alg=none`** | Unsigned header | 401, no fallback |
| **Attacker-signed JWT key** | JWS signed by untrusted key | 401 |
| **Unknown JWT `kid`** | References key outside JWKS allowlist | 401, no remote fetch |
| **JWT wrong issuer** | Token from another OP/AS | 401 |
| **JWT wrong audience** | `aud=payroll-api` | 401 before scope mapping |
| **JWT missing audience** | Missing `aud` per required contract | 401 |
| **Expired JWT** | `now >= exp` with skew=0 | 401 |
| **Future JWT not-before** | `nbf` not yet reached | 401 |
| **JWT with huge `exp`** | Exceeds max lifetime policy | Reject if RS contract caps lifetime |
| **ID token used as access token** | Valid signature yet `aud=invoice-web` | 401, token purpose/audience |
| **Refresh token at RS** | Outside access-token profile | 401 |
| **JWE sent to JWT-only decoder** | Encrypted access token outside profile | Reject/route per trusted config |
| **Opaque `active=true` and read** | Trusted AS, valid `aud`/`iss` | `SCOPE_invoice:read`, proceed to ACL |
| **Opaque `active=false`** | HTTP 200 with `{"active":false}` | 401, zero authorities |
| **Opaque HTTP 200 confusion** | Body `active=false` | Never equate HTTP success with valid token |
| **Opaque string `active`** | `{"active":"true"}` | Reject JSON schema |
| **Opaque null `active`** | `{"active":null}` | Reject |
| **Opaque missing issuer/audience** | Required by contract yet metadata missing | Fail closed |
| **Opaque wrong `scope` type** | Object instead of string/allowed list | Reject schema or normalize per explicit contract |
| **Opaque unexpected admin scope** | `scope=invoice:admin` outside allowlist | Does not auto-grant `ROLE_ADMIN` |
| **Opaque introspection 401** | Wrong RS client secret | Fail closed, alert, map no authorities |
| **Opaque introspection 5xx** | AS unavailable | Never build principal from expired cache |
| **Opaque stale cache** | Cached `active=true` expired, AS revoked | Revalidate or reject per policy |
| **Opaque cache past `exp`** | Cache entry exists yet `exp` passed | Reject |
| **Opaque response from another RS** | Cross-RS cache reuse | Never carry audience/authority to wrong resource |
| **Wrong token type** | Response represents refresh or other token | Never map to API access rights |
| **Wrong user object ACL** | An's token reads INV-99 | 403/404 per policy despite read scope |
| **Broken tenant isolation** | Org-B record on Org-A route | Denied |
| **`client_credentials` on user route** | Service token has read scope yet no user subject | Denied if route requires delegated user |
| **Missing delegation** | User token lacks delegated access to another user | Denied |
| **Attacker role claim** | Body/query sends `role=ADMIN` | Does not create `ROLE_ADMIN` |
| **Subdomain cookie CSRF** | Browser auto-sends JWT auth cookie | CSRF guard blocks unsafe requests |
| **Bearer token replay** | Attacker holds unexpired access token | Risk of acceptance if plain Bearer; test shows need for DPoP/mTLS/revocation |
| **Missing DPoP proof** | Token has `cnf.jkt` yet caller omits proof | Reject |
| **Duplicate DPoP proof `jti`** | Replayed proof inside freshness window | Reject per profile |
| **Wrong mTLS cert** | Certificate-bound token with different cert | Reject |
| **Authority snapshot after downgrade** | User loses scope yet old JWT unexpired | May retain authority; enforce revocation/dynamic ACL per SLO |
| **Method security not enabled** | `@PreAuthorize` present yet inactive | Integration test catches bypass |
| **Self-invocation bypass** | Internal `this.approveInvoice()` call | Test fails if annotation bypassed; use proxy/place guard properly |
| **Misordered multiple chains** | Permissive catch-all matches before JWT chain | Test catches route skipping expected validation |
| **Default scope parser changes** | Spring version upgrade | Regression test authorities/prefix output |
| **Mapped authority in logs** | Raw principal/session/token present | Redaction test fails |
| **`jwt()` test replacing real tests** | `jwt()` post-processor on unsigned token | Never treat mock mapping pass as crypto integration PASS |
| **Multi-issuer same scope** | AS-A/AS-B `read` with differing semantics | Explicit issuer/resource authority translation |
| **New custom role claim** | AS adds `roles=superadmin` outside contract | Does not auto-map to admin |

### Test Suite Isolating Each Verification Path

~~~text
Unit:
  JwtGrantedAuthoritiesConverter -> exact authorities.

Web:
  MockMvc jwt()/opaqueToken() helpers -> route/method authorization.

JWT integration:
  real signed JWS + trusted JWKS + issuer/audience/time/token purpose.

Opaque integration:
  trusted test AS introspection + active=true/false
  + RS authentication + schema + cache/revoke.

Domain:
  ownership/tenant/approval and database side-effect checks.
~~~

**Never mark a test as PASS merely because the response returned 403 after the database was already wrongly modified.** For denied cases, tests must assert **zero business side effects** and no privileged downstream calls.

## 21. Applied Scenario: Invoice API, Payroll API, and Two Authorization Servers

An enterprise operates:

~~~text
AS-A:
  issuer = https://auth-a.example.test
  grant = authorization_code + PKCE
  token = JWT access token RS256

AS-B:
  issuer = https://auth-b.example.test
  grant = client_credentials
  token = opaque reference token

Invoice API:
  expected audience = invoice-api
  GET /api/invoices/{id} -> SCOPE_invoice:read
  POST /api/invoices   -> SCOPE_invoice:write
  owner/tenant checks  -> always required

Payroll API:
  expected audience = payroll-api
  GET /api/payslips   -> SCOPE_payslip:read

User An:
  subject=user:an, tenant=org-A

Invoice INV-42:
  owner=user:an, tenant=org-A

Invoice INV-99:
  owner=user:binh, tenant=org-B
~~~

### Step 1: AS-A Issues a JWT Access Token for Invoice API

Claims:

~~~json
{
  "iss": "https://auth-a.example.test",
  "sub": "user:an",
  "aud": ["invoice-api"],
  "client_id": "invoice-web",
  "scope": "invoice:read invoice:export",
  "tenant_id": "org-A",
  "iat": 1800000000,
  "exp": 1800000300
}
~~~

Invoice RS verifies the JWT against AS-A keys/issuer/audience/time/profile, then the converter maps:

~~~text
SCOPE_invoice:read
SCOPE_invoice:export
~~~

### Step 2: Client Calls Three API Operations

| Request | Route Authority | Domain Data | Outcome |
|---|---|---|---|
| `GET /api/invoices/INV-42` | Has `SCOPE_invoice:read` | INV-42 belongs to An/org-A | Allowed when all validations pass |
| `GET /api/invoices/INV-99` | Has `SCOPE_invoice:read` | INV-99 belongs to Binh/org-B | Denied due to ownership/tenant |
| `POST /api/invoices` | Missing `SCOPE_invoice:write` | Even with valid payload | Denied for missing scope |

### Step 3: Another Token Issued by AS-A for Payroll

~~~json
{
  "iss": "https://auth-a.example.test",
  "aud": ["payroll-api"],
  "scope": "invoice:read",
  "iat": 1800000000,
  "exp": 1800000300
}
~~~

The token has scope name `invoice:read`, yet **its audience is not Invoice API**. Invoice RS must reject it **before** `JwtGrantedAuthoritiesConverter` can grant route-usable authorities.

### Step 4: AS-B Issues an Opaque Token for a Batch Worker

Introspection:

~~~json
{
  "active": true,
  "iss": "https://auth-b.example.test",
  "client_id": "billing-worker",
  "aud": ["invoice-api"],
  "scope": "invoice:read",
  "exp": 1800000300
}
~~~

If the Invoice API **trusts only AS-A**, opaque tokens from AS-B **are not automatically accepted**, even if `active=true` at AS-B. If the Invoice API **registered trust in AS-B for a specific M2M route**, it must have a trusted AS-B introspection client, audience/scope normalization, and **workload-specific business authorization**, never assuming the worker is `user:an`.

### Step 5: User Loses Permission in AS-A

An admin removes `invoice:export` while the access token from Step 1 has not yet expired. The signed JWT can still carry `SCOPE_invoice:export` until `exp`. If exporting data is sensitive, the Invoice API needs:

- Appropriate access token lifetimes.
- Grant/token revocation and RS enforcement per SLO to block before expiry.
- Dynamic export permission checks in domain ACLs or policy stores when needed.
- Reauthentication/step-up mechanisms for sensitive actions.

You cannot ask `JwtGrantedAuthoritiesConverter` to retroactively update a signed JWT payload from the past.

### Questions and Answers

**Q1. Why does scope `invoice:read` become `SCOPE_invoice:read` instead of `ROLE_invoice:read`?**

Because Spring Security OAuth2 Resource Server uses the **`SCOPE_` authority prefix** in its default converter to represent OAuth scopes. The `ROLE_` namespace serves distinct role conventions and is not automatically generated from scopes.

**Q2. If code uses `hasRole("invoice:read")` with the JWT above, will the request succeed?**

Not under default configuration; `hasRole` typically requires `ROLE_invoice:read`, whereas the converter yields `SCOPE_invoice:read`. Use exact `hasAuthority` or configure an explicit mapping and test it.

**Q3. If a JWT has `scope=invoice:read invoice:export`, does `hasAuthority("SCOPE_invoice:write")` pass?**

No. Write scope is a separate permission; never infer it from read/export.

**Q4. If a token is validly signed yet has `aud=payroll-api` and `scope=invoice:read`, should authorities be created to allow Invoice GET?**

No. The RS must **reject wrong audiences** at authentication/validation. Scopes do not replace resource isolation.

**Q5. Why can't An view INV-99 despite having the read authority?**

`SCOPE_invoice:read` only permits the read operation type under the grant; INV-99 does not belong to the authorized user/tenant. Business authorization must enforce object ownership/tenant.

**Q6. If a user sends JSON `{"scope":"invoice:admin"}`, will the converter map it into an authority?**

No. Converters read scopes **from trusted authenticated tokens/AS introspection**, never from caller-controlled request bodies.

**Q7. Does AS-B opaque introspection returning `active=true` suffice for Invoice API to accept the token?**

No. Invoice API must have a **trust registration for AS-B**, check audience, token purpose, timestamps, scopes, and M2M actor policy. `active=true` only means AS-B considers the token active within its own contract.

**Q8. A BFF receives a session cookie from a browser and then sends a JWT to Invoice API. Is there still a CSRF risk?**

Yes, on **browser → BFF**. The BFF needs CSRF defenses for unsafe cookie-authenticated requests. Invoice API still validates bearer tokens and authorities at its boundary.

**Q9. Why does an already-issued JWT still carry the export authority right after an admin revokes the permission?**

A JWT is a **claims snapshot**; the converter maps claims at request time from whatever token the RS currently accepts. Revocation state/introspection/dynamic authorization is needed to block early.

**Q10. What if an attacker steals An's JWT without having the private DPoP key?**

If the token is genuinely **DPoP-bound** and the RS enforces full proof/`cnf.jkt` checks, a stolen token copy alone is insufficient. However, if the API accepts it as plain **Bearer**, scope authorities alone do not stop replay.

**Q11. What if `JwtGrantedAuthoritiesConverter` is switched to claim `scp` while AS-A still emits only `scope`?**

The converter will fail to extract scopes, resulting in missing `SCOPE_*` and 403s. Check claim schemas and converter output; never use `permitAll()` as a workaround.

**Q12. If both AS-A and AS-B issue `scope=read`, should both map to `SCOPE_read`?**

Not by default. Check **issuer/resource/client/grant semantics**. Identical scope names do not guarantee identical privileges across two security domains.

**Q13. Why doesn't `jwt()` in MockMvc tests prove JWT signature validation works?**

Because the test helper injects a mock authentication into context and bypasses `JwtDecoder`. It is useful for authority authorization tests, whereas testing cryptographic validation requires signed JWS tokens and a trusted test JWKS.

**Q14. Can object ACLs be skipped if the scope is `invoice:admin`?**

Not automatically. `invoice:admin` is just a scope string; any permission to cross tenants or ownership must be defined by an **explicit business policy**, with dedicated auditing and limits.

**Q15. If an access token has read scope yet the caller tampers with `tenant_id` in header `X-Tenant-ID`, which value should be trusted?**

Never trust a self-asserted tenant header as an authority. Tenant context must bind to verified identity/allowed memberships and be checked against resource owners; caller-selected paths/headers are merely **request selectors**.

**Q16. During an AS introspection outage when a cached `active=true` entry expires, should the API still emit `SCOPE_invoice:read` to preserve availability?**

No. Fail closed or rely on a cache/status mechanism **still valid under security policy**; never promote a stale principal to authenticated simply because upstream is unavailable.

## 22. Checklist for Implementing `GrantedAuthority` from Scope

1. **Define scope contract:** Are `scope/scp` names, string/list types, delimiters, and semantics clearly registered between AS/RS?
2. **AS decides the grant:** Client-requested scope is not an automatic entitlement; does the AS verify registration, consent, grant, and resource?
3. **Separate token classes:** Are access tokens, ID tokens, and refresh tokens prevented from being confused at the Resource Server?
4. **Verify JWT before mapping:** Are signatures/keys/algorithms from a trusted AS rather than Base64 decoding alone?
5. **Exact issuer:** Does `iss` match a trusted issuer, with multi-issuer registries never auto-trusting arbitrary input?
6. **Exact audience:** Does `aud` contain the right API/resource, rejecting Payroll tokens at Invoice?
7. **Lifetimes:** Are `exp`, `nbf`, `iat`/max lifetimes, and clock skew checked per profile?
8. **Token purpose:** Are `typ`/RFC 9068 access-token profiles enforced when required by contract?
9. **Opaque AS trust:** Are HTTPS, RS credentials, and introspection endpoints pinned, never using caller tokens as introspection auth?
10. **Strict `active`:** Are opaque `active=false`/missing/null/string values rejected from mapping authorities?
11. **Claims schema:** Is `scope` string or `scp` collection matched to AS contract without ignoring malformed types?
12. **Consistent prefix:** Does `scope=invoice:read` -> `SCOPE_invoice:read` when default mapping is chosen?
13. **Accurate `hasAuthority`:** Do routes/methods use exact `SCOPE_*` without confusing `hasRole`/`ROLE_*`?
14. **No substring scope matching:** Does `invoice:read-all` fail to match `invoice:read`?
15. **Clear custom converters:** Does `JwtGrantedAuthoritiesConverter` pick authoritative claims/prefixes and pass regression tests after Spring upgrades?
16. **Proper `JwtAuthenticationConverter`:** Is the principal claim clearly set, avoiding switching `sub` to `client_id` and breaking user ownership?
17. **Retain JWT validators:** When overriding `setJwtValidator`, are issuer, expiry, audience, and profile checks preserved?
18. **Allowlist role mappings:** Are `scope=ADMIN` or custom user profile fields blocked from auto-mapping to `ROLE_ADMIN`?
19. **No implicit scope/role inheritance:** Are hierarchies active only under explicit security policy, never inferring "admin implies read" from OAuth?
20. **Right actor for client credentials:** Are service identities prevented from posing as end users, with M2M and delegated routes separated?
21. **Multi-issuer namespacing:** Are identically named scopes from different ASes kept distinct with explicit issuer+resource+tenant policies?
22. **Preserve domain identity:** Do you rely on trusted issuer, subject, client, tenant, and grant context rather than unverified request bodies/headers?
23. **Deny-by-default route security:** Do `SecurityFilterChain` matchers, ordering, and catch-alls guard every private API?
24. **Transport-aligned CSRF:** Are Bearer-only routes kept distinct from cookie/BFF routes without disabling CSRF on cookie-authenticated flows?
25. **Method security enabled:** Are `@EnableMethodSecurity` and `@PreAuthorize` genuinely active in production?
26. **Proxies/self-invocation tested:** Are there zero business-method call paths accidentally bypassing security annotations?
27. **Object-level authorization:** Are owner/tenant/ACL/transaction constraints enforced even after scope checks pass?
28. **Do not rely on UI for permissions:** Frontend hidden buttons do not replace RS authorization; are DB queries tenant-bound?
29. **Measure revocation/expiry:** Do JWT authority snapshots stay bounded by `exp` and revoke SLOs, with properly bounded opaque caches?
30. **Per-RS opaque caching:** Is `active=true` kept from outliving `exp`/security SLOs or leaking across AS/RS clients?
31. **Sender constraints:** When using DPoP/mTLS, does the RS verify proofs/certificates rather than treating `SCOPE_*` as replay protection?
32. **Protect Bearer tokens:** Are TLS, header transport, log redaction, and secure storage enforced with zero tokens in queries/metrics?
33. **Distinguish 401/403:** Invalid/inactive token → 401; missing scope/permission → 403 per RFC/policy?
34. **Never fail open:** Do AS introspection/JWKS failures avoid creating authenticated principals with fake scopes?
35. **Converter unit tests:** Are `scope`, `scp`, prefixes, empty/malformed/duplicate/unknown scopes tested?
36. **Web authorization tests:** Do GET/POST/DELETE enforce right scopes, without mistaking `jwt()`/`opaqueToken()` mocks for cryptographic validation?
37. **Real integration tests:** Do signed test-AS JWT + JWKS and opaque test-AS tests cover `active=false`/timeouts/scopes/issuer/aud?
38. **Zero side effects on failure paths:** Is data prevented from being written or executed downstream before tokens and object rights are verified?
39. **Controlled audit/observability:** Are authority mapping failures, issuer aliases, and correlation IDs logged without raw tokens or unnecessary PII?
40. **Review on AS/Spring changes:** Are claim schemas, authority prefixes, scope semantics, issuer trust, and role hierarchies regression-tested?

**Key takeaway:** In Spring Security OAuth2 Resource Server, **verified token scopes typically map to `GrantedAuthority("SCOPE_" + scope)`**. `JwtGrantedAuthoritiesConverter` handles JWT `scope`/`scp` claims, whereas the opaque-token pipeline uses **trusted introspection** to obtain scopes and build authorities. `hasAuthority("SCOPE_invoice:read")` differs from `hasRole("ADMIN")`, and no scope automatically grants rights across **all records or tenants**. Before mapping, verify **issuer, audience, signature/token state, expiration, and token purpose**; after mapping, enforce **scopes, principal/client semantics, object ACLs, revocation, and sender binding as needed**. True authorization exists only when **the entire chain of trust and authorization** holds.

### Standards and References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scopes, authorization grants, clients, and AS/RS roles; client-requested scope vs. granted scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token transport, `invalid_token`, `insufficient_scope`, `401/403` errors, and token theft.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access-token claims/type, audience/issuer, signature, and scope.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`/`scope`/`aud`/`iss`/`exp`, endpoint auth, state, optional claims, and caching.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation, distinct from authority mapping on old JWTs.
- **RFC 7519 — JSON Web Token (JWT):** `iss`/`aud`/`sub`/`iat`/`nbf`/`exp` and NumericDate.
- **RFC 7515 — JSON Web Signature (JWS)** and **RFC 7517 — JSON Web Key (JWK):** signatures, trusted verification keys, `kid`, and JWKS.
- **RFC 8725 — JSON Web Token Best Current Practices:** token purpose confusion, algorithm/key trust, substitution, and JWT verification.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay, scopes, resource binding, audience, refresh protection, and sender constraints.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding access tokens to the exact Resource Server.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** `cnf.jkt`, proof `jti/iat/htm/htu/ath`, and replay detection.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** `cnf.x5t#S256` and certificate-bound bearer protection.
- **OpenID Connect Core 1.0:** ID tokens serve Relying Party authentication and do not replace OAuth API access tokens.
- **Spring Security Reference — OAuth2 Resource Server JWT:** `JwtDecoder`, `NimbusJwtDecoder`, `JwtGrantedAuthoritiesConverter`, `JwtAuthenticationConverter`, default `SCOPE_` mapping, and validators.
- **Spring Security Reference — OAuth2 Resource Server Opaque Token:** `OpaqueTokenIntrospector`, principal authorities, and customization.
- **Spring Security Reference — Authorization & Method Security:** `GrantedAuthority`, `SimpleGrantedAuthority`, `hasAuthority`/`hasRole`, `@EnableMethodSecurity`, and `@PreAuthorize`.
- **Spring Security Reference — Testing Servlet Security:** `MockMvc`, `jwt()`/`opaqueToken()` request post-processors, and distinguishing mocks from real token validation.
- **OWASP Authorization Cheat Sheet and OWASP API Security Top 10:** BOLA/IDOR, least privilege, role/permission mapping, and tenancy.
- **OWASP OAuth 2.0 Cheat Sheet:** scopes, audience, bearer token protection, refresh/revocation, and OAuth trust boundaries.
