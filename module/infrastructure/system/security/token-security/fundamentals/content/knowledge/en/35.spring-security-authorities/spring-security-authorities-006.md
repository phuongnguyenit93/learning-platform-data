# Principal and Subject in Spring Security

## 1. The Problem: Who Is Calling the API and What Does the API Trust?

In authentication and authorization systems using OAuth 2.0/OpenID Connect (OIDC), the **Authorization Server (AS)** issues access tokens; the **Resource Server (RS)** verifies access tokens and decides whether to allow requests. In Java applications using **Spring Security**, successful authentication details are typically represented by an `Authentication` object containing the **principal**, **authorities**, and other attributes from the authentication process.

Two concepts are frequently conflated:

- **Principal** is the representation of *the authenticated entity within the Spring Security context*. This may be a `Jwt`, `OAuth2AuthenticatedPrincipal`, `UserDetails`, or `OidcUser` depending on the login type and configuration.
- **Subject** is usually the value of the `sub` claim in a JWT or the corresponding attribute from the AS. It identifies *the subject the token refers to* according to the issuer's identifier rules. `sub` is not the entire principal object.
- **GrantedAuthority** is a permission/permission label that Spring Security uses when evaluating `hasAuthority`, `hasRole`, and method security. A subject is not automatically a permission.

Example access token issued by a trusted AS:

```json
{
  "iss": "https://id.example.com/realms/customers",
  "sub": "usr-7c9f",
  "aud": "https://api.example.com/orders",
  "client_id": "shopping-web",
  "scope": "orders:read orders:create",
  "exp": 1893456000
}
```

At the Orders API, after successful JWT verification:

- `sub=usr-7c9f` helps identify **the subject within the verified issuer**.
- `client_id=shopping-web` identifies the **OAuth client** issued the token, not necessarily the user.
- `scope=orders:read orders:create` can be mapped to `SCOPE_orders:read` and `SCOPE_orders:create`.
- `aud` and `iss` determine whether the token comes from the right issuer and is intended for this API.
- Permission to read a **specific order** must still be checked in the business system, such as which user or organization owns the order.

**Lesson goal:** use `principal` and `sub` accurately in Spring Security, avoid confusing user identity with client/role, construct safe identity keys across multiple issuers/tenants, and connect token validation with record-level authorization.

## 2. Spring Security's `Authentication` Model

An `Authentication` object represents an authentication result or request within the current security context. Common methods:

| API | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| `getPrincipal()` | Object representing the identity/subject per the authentication mechanism | Do not assume it is `String`, email, or the `sub` claim |
| `getName()` | Convenient name determined by the `Authentication` implementation | Do not assume it is an immutable, globally unique business identifier |
| `getAuthorities()` | Set of `GrantedAuthority` instances supplied after authentication | Not every authority is issued directly by the AS; mappings can be app-configured |
| `getCredentials()` | Credential from the authentication process, depending on implementation | Never use as an API to extract bearer tokens for logging or long-term storage |
| `getDetails()` | Request/context details, depending on implementation | Not automatically a trusted identity source |
| `isAuthenticated()` | Flag indicating the implementation's state | Does not replace token verification, session checks, or authorization |

In the servlet model, Spring Security typically places `Authentication` into `SecurityContext` for requests that pass through the security filter chain:

```mermaid
flowchart TD
    A[HTTP request carrying access token] --> B[Security filter chain]
    B --> C[JWT decoder or opaque introspector]
    C --> D{Token valid?}
    D -->|No| E[401 / rejected]
    D -->|Yes| F[Authenticated Authentication]
    F --> G[principal + authorities + token attributes]
    G --> H[SecurityContext]
    H --> I[URL/method and business authorization]
    I --> J[Allow or 403]
```

**Never create a trusted principal merely by parsing a JWT payload.** Claims can be read before signature verification, yet should become trusted data only after verifying the issuer, signature/introspection, timestamps, audience, and appropriate token profile.

### `SecurityContextHolder` and Request Lifecycle

In a typical Servlet application:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

This can be useful in infrastructure code, yet controllers/services should generally **receive `Authentication` or the verified principal via dependency/method arguments** to avoid implicit thread-local coupling. `SecurityContextHolder` defaults to a thread-bound strategy in servlets; for async processing, queues, scheduled jobs, or reactive pipelines, use appropriate context propagation rather than **assuming the context exists on every thread**.

Specifically, `AnonymousAuthenticationToken` can have `isAuthenticated() = true` depending on the implementation. Never write logic assuming "having authentication and isAuthenticated means a real user" while bypassing anonymous types or framework security policy. Endpoints requiring login must be protected by properly configured `authenticated()`/method security rules and verify subjects per the expected token type.

## 3. What Is the `sub` Claim, and Why Must It Be Tied to the Issuer?

According to JWT (RFC 7519), the **subject – `sub`** claim is a string identifying the principal that is the subject of the JWT claims. Uniqueness may be **scoped to the issuer** or global depending on the issuer; applications must never assume two unrelated ASes issue distinct `sub` values.

The following two tokens share the same `sub` yet are **not necessarily the same person**:

```json
{
  "iss": "https://id.example.com/realms/customers",
  "sub": "12345"
}
```

```json
{
  "iss": "https://id.partner.example/tenant-a",
  "sub": "12345"
}
```

Therefore, with multiple issuers, use an external identity key such as:

```text
ExternalSubjectKey = (verified_issuer, subject)
```

If a single issuer serves multiple tenant namespaces with separate subject spaces, you may also need the **AS-verified tenant** or a system-defined mapping:

```text
ExternalSubjectKey = (verified_issuer, verified_tenant, subject)
```

Never add a tenant from a client-supplied `?tenant=...` and trust it by default. Allowed issuers/tenants and token-issuance relationships must be enforced by RS policy.

### `sub` Should Not Be Replaced by Email or Display Name

| Data | Typical Purpose | Should It Serve as Owner/User Key? |
| --- | --- | --- |
| `sub` paired with verified issuer | Stable subject identifier per AS | **Yes**, when the AS identity contract and internal mapping are controlled |
| `email` | Contact/display | **No**: can change, be reassigned, or be unverified; `email_verified` also depends on source |
| `preferred_username` | Username or display name | **No**: can change and is not unique across issuers |
| `name` | Display name | No |
| `client_id` | OAuth client identifier | Never replaces user ID; usable in client-specific policies |
| `jti` | ID of the **token**, not the user | No |
| `sid` in OIDC | Session identifier for certain OIDC features | Does not replace `sub` |
| `scope`/`roles` | Permissions expressed via claims | No; not a subject identifier |

Likewise, never coerce `sub` into an integer or UUID when the issuer only guarantees it is a **string**. For example, `sub="00123"` and `sub="123"` can be two distinct identifiers.

## 4. The Principal Changes Depending on the Authentication Type

Spring Security uses different principal objects depending on which pipeline actually ran.

| App Type / Mechanism | Common `Authentication` | `getPrincipal()` Usually Holds | Where to Get Subject? |
| --- | --- | --- | --- |
| OAuth2 Resource Server, JWT access token | `JwtAuthenticationToken` | Verified `Jwt` | `Jwt.getSubject()` / `sub` claim |
| OAuth2 Resource Server, opaque access token | `BearerTokenAuthentication` | `OAuth2AuthenticatedPrincipal` from introspection | `sub` attribute if provided by AS and required by contract |
| Web app `oauth2Login()` with OIDC | `OAuth2AuthenticationToken` | `OidcUser` or its implementation | `OidcUser.getSubject()` from **verified ID Token** |
| Web app `oauth2Login()` non-OIDC OAuth2 | `OAuth2AuthenticationToken` | `OAuth2User` | User-name attribute configured per provider; no OIDC `sub` by default |
| Username/password + session | Typically `UsernamePasswordAuthenticationToken` | `UserDetails` or custom principal | Internal ID in user model, not necessarily a JWT `sub` |
| Anonymous route or unauthenticated request | Possible anonymous principal / no authentication | Does not represent an authenticated user | Never assign a trusted user ID |

Conclusion: when writing code taking `Object principal = authentication.getPrincipal()`, you must know **which `SecurityFilterChain` authenticated the request**. Never blindly cast `(UserDetails) principal` in a JWT API, nor inject `@AuthenticationPrincipal Jwt` into a controller using OAuth2 Login/session if a different pipeline handles it.

### 4.1. JWT Resource Server

With `oauth2ResourceServer().jwt()`, the default principal of a `JwtAuthenticationToken` is `Jwt`. The name from `authentication.getName()` typically comes from `sub`, unless configured otherwise. `getAuthorities()` typically extracts from `scope` or `scp` by default and generates `SCOPE_`-prefixed authorities.

```java
@GetMapping("/api/me")
public Map<String, String> me(@AuthenticationPrincipal Jwt jwt) {
    if (jwt == null || jwt.getSubject() == null) {
        throw new AccessDeniedException("Verified JWT subject required");
    }

    return Map.of(
        "subject", jwt.getSubject(),
        "issuer", jwt.getIssuer().toString()
    );
}
```

This example is solely for a JWT-only endpoint whose issuer is validated by the decoder. Avoid exposing issuer/subject publicly if the product does not need to display them; `/me` is used here to demonstrate the principal-access API.

### 4.2. Opaque Resource Server

In the opaque token flow, the RS calls introspection at a **configured and authenticated** AS, and Spring Security can build a `BearerTokenAuthentication`. The principal may contain attributes returned by the AS, though RFC 7662 does not mandate that every introspection response includes `iss` or `sub`.

```java
// Snippet inside a service/controller protected by opaque tokens:
if (!(authentication instanceof BearerTokenAuthentication bearer)) {
    throw new AccessDeniedException("Opaque bearer authentication required");
}

OAuth2AuthenticatedPrincipal principal = bearer.getPrincipal();
String subject = principal.getAttribute("sub");
if (subject == null || subject.isBlank()) {
    throw new AccessDeniedException("Opaque token has no subject");
}

// Trusted issuer comes from the selected introspector/tenant configuration,
// not inferred from the opaque token string or a client-supplied query param.
String trustedIssuer = configuredIssuerForThisIntrospector;
SubjectKey key = new SubjectKey(trustedIssuer, subject);
```

This is a core snippet, not a standalone Java file. If the system uses **client credentials** where a token's subject is a service identifier, apply a dedicated **service-principal policy** rather than requiring the subject to be a human user account.

### 4.3. OIDC Login in a Web Application

`oauth2Login()` is a mechanism for logging users into an application, **distinct** from `oauth2ResourceServer()`, which verifies access tokens. With OIDC:

```java
@GetMapping("/account")
public String account(@AuthenticationPrincipal OidcUser user) {
    if (user == null) {
        throw new AccessDeniedException("OIDC login required");
    }

    String subject = user.getSubject();
    String issuer = user.getIdToken().getIssuer().toString();

    // Use the (issuer, subject) pair to map to an internal user.
    return "account";
}
```

`OidcUser` receives an ID Token to verify login at the RP. **Never use an ID Token to call an API as an access token.** When a web backend/BFF calls an RS, the backend must use an **access token** with the appropriate audience and scopes.

## 5. Data Flow from Token to Owner in the Database

Consider an Orders API serving users across two tenants. A valid request can flow as follows:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Spring Resource Server
    participant A as AS/JWKS or introspection
    participant D as Database
    C->>R: GET /api/orders/900, Bearer token
    R->>A: Verify via trusted source when needed
    A-->>R: Keys/claims or introspection response
    R->>R: Validate signature, iss, aud, exp, type, scope
    R->>R: Build Authentication with principal + authorities
    R->>D: Look up owner by (verified issuer, subject)
    D-->>R: Internal subject and permissions for order 900
    R-->>C: 200 if authorized; 403/404 otherwise
```

Things to keep separate:

1. **Authentication:** Is the token still valid and issued by the right AS for this RS?
2. **Identity resolution:** Which internal user or service account does the AS subject map to?
3. **Authorization:** Is this principal allowed to access **order 900**? Checking scopes/roles is insufficient when record ownership is required.
4. **Session/revocation:** How do disabling the internal user, revoking a grant, or expiring a token affect the next request?

A token with `sub=user-7`, `scope=orders:read` where the user does not own order 900 must be **rejected** despite being a valid token. This is an essential defense against **IDOR/BOLA (Broken Object Level Authorization)**.

## 6. Spring Security: Configuring JWT and Principal Mapping

Example for Spring Security 6+ for **Orders Resource Server**. URL values are illustrative data. To avoid misconfiguring issuer/audience in deployment, place them in controlled configuration rather than reading from requests.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {

    private static final String ISSUER =
        "https://id.example.com/realms/customers";
    private static final String AUDIENCE =
        "https://api.example.com/orders";
    private static final String JWKS_URI =
        "https://id.example.com/realms/customers/keys";

    @Bean
    JwtDecoder jwtDecoder() {
        // jwks_uri is taken from trusted issuer metadata/configuration,
        // NOT from an unverified jku header or iss in the JWT.
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS_URI)
            .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token", "Wrong audience", null)
                );

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(ISSUER),
            audienceValidator
        ));
        return decoder;
    }

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setPrincipalClaimName("sub");
        // Scope/scp -> SCOPE_... via Spring Security's default converter.
        return converter;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:create")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt ->
                jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())
            ));
        return http.build();
    }
}
```

**Limitations of this example:**

- Issuer and audience validation are included; in production, also enforce **JWT access-token profile**, token type (e.g., `typ=at+jwt` when using RFC 9068), signature algorithm allowlist, key management, and AS-agreed rules.
- `NimbusJwtDecoder` configuration must restrict algorithms and JWKS sources per organizational policy; this example focuses on subject and authorities and does not replace full hardening.
- URL-level `hasAuthority` is only one layer. `GET /api/orders/900` still needs owner/tenant checks in the service. `anyRequest().authenticated()` is insufficient for other sensitive endpoints; add explicit rules as the API grows.
- Header-only bearer APIs have a different CSRF model from cookie-auth endpoints. Never disable CSRF globally if the same application also uses sessions/cookies.
- `setPrincipalClaimName("sub")` affects **`Authentication.getName()`**, while `getPrincipal()` for JWTs remains the `Jwt` object. It does not replace internal user mapping.

### 6.1. When Should the Principal Name Be Changed?

`JwtAuthenticationConverter` can take a different principal claim name:

```java
JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
converter.setPrincipalClaimName("preferred_username");
```

Now `authentication.getName()` may return the display name or username from that claim, **no longer `sub`**. Changing this is useful for display or specialized integrations, yet **`getName()` should not be used as the data-ownership key**. Retrieve `Jwt.getSubject()` from the verified principal, paired with the issuer, to perform identity mapping.

If the chosen name claim is missing from a token, define explicit behavior per contract; never fall back to pulling an email/username from the request.

## 7. Java: Normalizing the Identity Key and Mapping to an Internal User

Below is a pattern using `(iss, sub)` as an **external identity key**; the application uses that key to look up an internal ID independent of token values.

```java
import java.net.URI;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

// Place this record and SubjectKeyResolver in the same package;
// in a single-file example, only SubjectKeyResolver is public.
record SubjectKey(String issuer, String subject) {
    public SubjectKey {
        if (issuer == null || issuer.isBlank() ||
            subject == null || subject.isBlank()) {
            throw new IllegalArgumentException("Issuer and subject required");
        }
    }
}

public final class SubjectKeyResolver {
    private SubjectKeyResolver() {}

    public static SubjectKey fromVerifiedJwt(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth) ||
            !authentication.isAuthenticated()) {
            throw new AccessDeniedException("Verified JWT required");
        }

        Jwt jwt = jwtAuth.getToken();
        URI issuer = jwt.getIssuer();
        String subject = jwt.getSubject();

        if (issuer == null || subject == null || subject.isBlank()) {
            throw new AccessDeniedException("Missing verified issuer/subject");
        }
        return new SubjectKey(issuer.toString(), subject);
    }
}
```

**Crucial point:** the resolver class should only be called when requests pass through a **`SecurityFilterChain` with a `JwtDecoder` enforcing full validators**. The resolver itself does not verify signatures/issuer/audience; the name `fromVerifiedJwt` states a precondition, not independent proof.

An internal mapping table might look like:

| internal_user_id | external_issuer | external_subject | status |
| --- | --- | --- | --- |
| `u-812` | `https://id.example.com/realms/customers` | `usr-7c9f` | ACTIVE |
| `u-913` | `https://id.partner.example/tenant-a` | `usr-7c9f` | ACTIVE |

Rows one and two have the same `sub` yet represent **two distinct external identities**. The database should place a unique constraint on the columns representing **trust domain + subject** per policy, not on `external_subject` alone.

### 7.1. Identity Mapping Does Not Automatically Grant Permissions

After resolving the internal user, the API needs to:

- Verify the user is active, not locked, and belongs to the tenant being accessed.
- Check the user's organization/roles and permissions on the specific resource (e.g., whether the user owns the order).
- Never accept `internal_user_id` directly from the request and assign it to the principal without verified mapping.
- If the system supports account linking across multiple issuers, require a mutually authenticated linking flow; **never merge two accounts merely because their emails match**.
- For sensitive operations, define a permission-refresh policy and handle disabled users properly. Old JWTs may remain unexpired if the RS verifies only offline.

## 8. Subject Is Not Authorities, Scope Is Not Data Ownership

Spring Security uses **`GrantedAuthority`** to represent permissions convenient for URL/method checks. In a JWT Resource Server, the default `JwtGrantedAuthoritiesConverter` typically reads `scope`/`scp` and adds the `SCOPE_` prefix.

Example:

```json
{
  "iss": "https://id.example.com/realms/customers",
  "sub": "usr-7c9f",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read orders:create"
}
```

This can map to:

```text
principal  = Jwt (sub = "usr-7c9f")
name       = "usr-7c9f" (if converter uses sub)
authorities:
  SCOPE_orders:read
  SCOPE_orders:create
```

| Question | Mechanism Answering It |
| --- | --- |
| Who issued the token, and for which API? | Signature/introspection verification, `iss`, `aud` |
| Which subject does the token refer to? | `sub` bound to trusted issuer/tenant |
| Which scopes did the token grant? | `scope`/`scp` and AS/RS policy |
| Does Spring allow calling this method? | `hasAuthority(...)`, `@PreAuthorize(...)`, or policy |
| May the caller read a **specific order**? | Check owner/tenant/record-level permissions |
| Is the subject a human user or an app? | Grant type, token profile, client identity, and AS contract |

### `hasAuthority` and `hasRole` Are Not Interchangeable

- `hasAuthority("SCOPE_orders:read")` checks the exact authority string.
- `hasRole("ADMIN")` checks `ROLE_ADMIN` under default conventions (prefix is configurable).
- Claim `roles=["ADMIN"]` **does not automatically** become `ROLE_ADMIN` in every JWT Resource Server setup.
- Never treat a `roles` claim appearing in a token as trustworthy without verifying the token and confirming the issuer is authorized to issue that role.
- Never map every `scope` to a higher-privilege role simply because the names look similar. Roles belong to the application/organization model; scopes belong to OAuth token delegation.

### If Custom Role Mapping Is Needed

Use `JwtGrantedAuthoritiesConverter` with a controlled claim name and prefix:

```java
JwtGrantedAuthoritiesConverter scopes = new JwtGrantedAuthoritiesConverter();
scopes.setAuthoritiesClaimName("scope");
scopes.setAuthorityPrefix("SCOPE_");

JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
converter.setJwtGrantedAuthoritiesConverter(scopes);
```

Use `roles` claims or AS metadata to create `ROLE_` authorities only with an **explicit issuance contract, issuer/audience validation, and clear role mapping**. Across multiple issuers, the same role name can carry different meanings; never merge roles from all issuers into global privileges unintentionally.

## 9. Record-Level Authorization: Connecting the Principal to the Real Owner

Consider an endpoint retrieving order details. An unsafe design checks only `SCOPE_orders:read` and returns any order ID chosen by the client:

```java
// INSUFFICIENTLY SECURE: missing ownership/tenant check.
@GetMapping("/api/orders/{id}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(@PathVariable long id) {
    return orderRepository.findDtoById(id); // Ignores owner.
}
```

A better pattern combines scope with ownership/tenant verification in the service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;

@GetMapping("/api/orders/{id}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(
        @PathVariable long id,
        Authentication authentication) {

    SubjectKey key = SubjectKeyResolver.fromVerifiedJwt(authentication);

    // Repository must enforce policy by issuer + subject/tenant.
    // The method below is project-defined, shown for illustration only.
    return orderService.loadVisibleOrder(id, key);
}
```

Inside `loadVisibleOrder`, query with owner/tenant filters, check that the user is active, and apply organization policy; never fetch the order blindly and compare `sub` text arbitrarily. If an administrative role is permitted to view others' orders, express that branch via an **explicit policy**, avoiding implicit cross-tenant "ADMIN" access.

**Note on ordering:** authenticate the token first, check scopes second, then enforce business permissions. Never let data in URLs/headers choose a new principal or issuer.

## 10. Subject in Client Credentials and Delegation

Not every access token represents a **human**.

### 10.1. Client Credentials Flow

In `client_credentials`, an application/service represents itself. The token may carry `client_id` and a `sub` representing the client or service account per the AS profile; it cannot be treated as a logged-in human user ID.

Illustrative example:

```json
{
  "iss": "https://id.example.com/realms/services",
  "sub": "billing-batch-job",
  "client_id": "billing-batch-job",
  "aud": "https://api.example.com/payments",
  "scope": "settlement:submit"
}
```

The Payment API must enforce a **machine identity** policy: which applications may run batch jobs, which organization accounts they may act on, and what transaction limits apply. Never search for a "user profile" record solely from a machine token's `sub`.

### 10.2. Delegated / On-Behalf-Of and Token Exchange

In flows where a user delegates access to a client calling an API, `sub` usually describes the user while `client_id` identifies the OAuth client; some profiles also include an actor claim like `act` to represent a delegation chain. Exact semantics follow the profile and AS contract.

Do not conflate:

- **User subject**: who the resource owner or authenticated user is.
- **OAuth client**: the application holding and exercising granted permissions.
- **Actor/delegating service**: the party actually executing the call on behalf of the user when provided by the profile.
- **Resource owner in DB**: the person/organization owning the record, determined by business policy.

The same `sub` does not prove identical permissions across every client, resource, tenant, or moment in time.

## 11. Multi-Issuer, Multi-Tenant, and Identity Confusion Risks

If an RS accepts tokens from multiple issuers, maintain an explicit mapping **issuer → decoder/introspection endpoint → audience/tenant policy**. Never trust `iss` from an unverified payload to fetch JWKS from an arbitrary URL. For opaque tokens, never guess the introspection endpoint from the token string.

Example policy:

```text
issuer Customers:
  trusted jwks_uri: dedicated configuration
  allowed audience: orders-api
  subject type: human customer
  allowed tenant namespace: customer tenants

issuer Services:
  trusted jwks_uri: dedicated configuration
  allowed audience: orders-api, billing-api per service policy
  subject type: machine/client credential
  allowed roles: configured machine permission set
```

If `"user-7"` appears in both issuers, the RS must not merge them into the same user. If one issuer serves multiple tenants, verify the tenant–subject relationship and token–tenant binding rather than trusting a client-selected tenant in a path or header without verification.

Related risks:

| Mistake | Consequence |
| --- | --- |
| Using `sub` alone as a global user ID | Subject collision across issuers/tenants |
| Using `email` to auto-link accounts | Account takeover when emails change, are reassigned, or unverified |
| Trusting `tenant_id` from the request without checking token/DB | Cross-tenant access |
| Mapping every `ROLE_ADMIN` from any issuer to system-wide admin | Privilege escalation across trust domains |
| Selecting JWKS dynamically from an unallowed `iss` | Accepting self-signed tokens from fake issuers or SSRF |
| Skipping `aud` because `sub` matched | Tokens issued for another API access the RS |
| Failing to check disabled users in DB | Locked users can keep using unexpired access JWTs under current policy |

**Remember:** both identity resolution and authorization must rely on the **issuer + audience + subject + tenant + client + scope** context, though each element serves a distinct role; they do not all have to form a single database key.

## 12. OAuth2 Login, Web Sessions, and Resource Server: Don't Mix Principals

A Spring Boot application may simultaneously use:

- `oauth2Login()` for users logging in on the web via OIDC;
- server-managed application session cookies;
- `oauth2ResourceServer()` so certain API endpoints accept bearer access tokens.

In this setup, **the principal depends on the security filter chain and request type**:

```text
Browser /admin:
  Cookie session → OAuth2AuthenticationToken / OidcUser
  ID Token (verified) reflects the RP login session

API /api/**:
  Authorization: Bearer access-token
  → JwtAuthenticationToken / Jwt
    or BearerTokenAuthentication / OAuth2AuthenticatedPrincipal

Internal service:
  Client credentials → Authentication carrying service subject
```

**Never use a login session's ID Token as an access token for APIs.** ID Tokens are for OIDC clients; an RS requires an access token with the right issuer/audience and token type/profile. If a BFF calls downstream APIs, the BFF must manage the corresponding access tokens and enforce server-side authorization.

For APIs supporting both bearer and cookie auth, clearly design **how `Authentication` is chosen and how security chains are ordered**. Never extract `sub` from an ID Token to bypass access token checks or grant API permissions not authorized by the AS. Cookie-authenticated endpoints also introduce a **CSRF** surface, unlike bearer headers that clients attach explicitly.

## 13. Permission Updates, Token Revocation, and Policy Enforcement Timing

A subject normally remains stable longer than a single login; however, **authorities can change over time**:

- A user is locked or leaves the organization.
- Roles or order ownership change.
- An access token's scopes expire and are reissued under a new grant.
- A refresh token is rotated or revoked.
- An access token is stolen, or a device is no longer trusted.

If JWTs are verified **offline** by the RS, `scope`/role claims inside a JWT can continue to be accepted until `exp` unless extra checks—such as a denylist, permission version, user-status lookup, or introspection—exist per architecture. Checking the DB for sensitive actions reflects current record permissions, though query cost must be designed for.

**Never cache a principal built from an old token and reuse it indefinitely for new requests.** Each request must go through the proper authentication flow; web sessions require managing TTLs, session fixation protection, and logout/revocation.

For **refresh tokens**, exchanging tokens is the responsibility of the AS token endpoint, not the Resource Server. Never accept refresh tokens to read API data.

## 14. Logging and Error Handling Without Leaking Identities/Tokens

Authentication and identity data are sensitive. Logs should record:

- Request/correlation ID, API, 401/403 outcome, and reason category.
- `issuer` only after verification; mark unverified strings as untrusted and sanitize them.
- **Internal user ID or controlled fingerprint** when genuinely needed for investigation; consider privacy and retention limits.
- Events such as `invalid_audience`, `invalid_issuer`, `missing_subject`, `user_disabled`, `insufficient_scope`, `forbidden_object`.

Never log raw access tokens, refresh tokens, ID Tokens, `Authorization` headers, session cookies, or private keys. Avoid dumping full `Authentication`/`Jwt` `toString()` output into logs, which can expose more claims or personal data than necessary.

Distinguish outcomes:

| Scenario | Typical Outcome |
| --- | --- |
| Missing, expired, wrong issuer/audience/signature token | **401 Unauthorized** with appropriate `WWW-Authenticate` |
| Valid token lacking required scope/role | **403 Forbidden** |
| User not permitted to access specific record | **403** or **404** per resource-concealment policy |
| Opaque token missing `sub` on an endpoint requiring a human user | Reject per policy; never invent a user from request data |
| Machine token sent to a human-only endpoint | Reject, even if the token has a valid signature |

## 15. Testing Principal, Subject, and Authorities

A solid test suite proves more than "supplying a token gets through"; it verifies **the subject is bound properly to the issuer and business permissions**.

| Case | Expectation |
| --- | --- |
| Valid JWT from issuer A, `sub=user-1`, right aud, sufficient scope | Principal is `Jwt`, subject from verified claim; permissions granted per rules |
| Validly signed JWT yet `aud` targets another API | RS rejects with 401; no session permitted into the API |
| JWT with `sub=user-1` from a different issuer B | Does not map to issuer A's user |
| JWT missing `sub` on endpoint requiring human subject | Rejected per policy |
| JWT with `preferred_username` matching another user | Does not replace the `(iss, sub)` identity key |
| JWT with `scope=orders:read` lacking `orders:write` | Write endpoint rejected with 403 |
| JWT with read scope yet not owning the specified order | 403/404; returns no data |
| JWT with `roles=ADMIN` from an issuer not granted admin | Does not automatically convert into `ROLE_ADMIN` |
| OAuth2 Login with OIDC | Principal is `OidcUser`; not cast to `Jwt` |
| Opaque introspection `active=true`, valid `sub` | Principal is `OAuth2AuthenticatedPrincipal` under standard configuration |
| Opaque introspection without `iss` | Identity receives issuer from trust configuration, not from request |
| Client credentials with service `sub` | Does not look up customer user profile; applies service policy |
| `Authentication.getName()` changed to username | Ownership still queried via verified `sub`, not name |
| Internal user disabled after JWT issuance | Sensitive endpoint checks status per active policy |
| Access token expired or revoked per system mechanism | RS rejects per validation/revocation policy |

### Spring Security Testing: Understanding the Scope of `jwt()`

`spring-security-test` provides the `jwt()` request post-processor to inject a **mock Authentication** into MockMvc tests. Example:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/orders/900")
        .with(jwt()
            .jwt(token -> token
                .claim("iss", "https://id.example.com/realms/customers")
                .claim("sub", "usr-7c9f")
                .claim("aud", "https://api.example.com/orders"))
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

This illustrates policy testing and **assumes order 900 belongs to the subject and test dependencies are configured**; add imports such as `SimpleGrantedAuthority`, MockMvc setup, and mock DB fixtures. `jwt()` in MockMvc **does not prove real-world JWTs have valid signatures or that the decoder checks issuer/audience**, because it directly supplies authentication for the test.

Therefore, add integration tests routed through a **real or faithfully simulated `JwtDecoder`/opaque introspector** to verify signatures, issuer, audience, expiration, and token type. For business authorization, always assert that data state remains **unchanged** when a request is rejected.

## 16. Common Design Mistakes

1. **Casting `(UserDetails) authentication.getPrincipal()` in a JWT API.** The principal in that pipeline is normally `Jwt`.
2. **Equating `getName()` with `sub` across all mechanisms.** The name can be configured to read `preferred_username` or another implementation.
3. **Using `sub` as a global user ID without the issuer.** Subjects can collide across ASes/tenants.
4. **Using email to merge accounts across issuers.** Emails may not be unique/durable and require verification before linking.
5. **Treating `sub` as a permission.** Identity does not answer which resources may be read.
6. **Using only `hasAuthority` while skipping record-level checks.** Leads to IDOR/BOLA.
7. **Trusting roles in any JWT.** Restrict issuer, audience, claim mapping, and role namespaces.
8. **Trusting claims from a decoded yet unverified JWT.** Payloads are untrusted prior to validation.
9. **Validating only signature while skipping issuer/audience.** Accepts validly signed tokens issued for the wrong resource/issuer.
10. **Assuming `sub` is always a human user.** Client credentials can represent machines/clients.
11. **Using ID Tokens in place of access tokens.** Wrong purpose and usually wrong RS audience.
12. **Honoring stale JWT roles forever** even after a user is disabled or resource ownership changes.
13. **Trusting `AnonymousAuthenticationToken.isAuthenticated()` as proof of user login.** Enforce proper authorization policies/auth types.
14. **Letting multiple issuers share a principal store without separating trust domains.** Increases account confusion risk.
15. **Writing full `Authentication`/JWTs to logs.** Can leak tokens/claims and personal data.

## 17. Self-Check Questions

**Question 1.** In `JwtAuthenticationToken`, what is the difference between `authentication.getPrincipal()`, `authentication.getName()`, and `jwt.getSubject()`? What happens when the principal claim name is configured to `preferred_username`?

**Question 2.** Two different issuers both issue `sub=12345`. Why must the system not assume they are the same user? When should a tenant also be included in the identity key?

**Question 3.** A verified JWT has `scope=orders:read`, yet the user does not own order 900. Why is `hasAuthority("SCOPE_orders:read")` insufficient to return the data?

**Question 4.** On an endpoint using opaque tokens, AS introspection returns `active=true` and `sub` without `iss`. Where must the RS obtain the trust domain/issuer from?

**Question 5.** Client Credentials Flow carries `sub=billing-batch-job`. Why shouldn't you automatically create a human user profile from this subject? What policy applies to service identities?

**Question 6.** A MockMvc test using `jwt()` returns 200. Does that test prove an arbitrary JWT with the wrong audience will be rejected by `JwtDecoder`? What additional test type is needed?

**Question 7.** Why doesn't rotating JWT signing keys or changing `getName()` automatically resolve access control when a user is disabled or data changes owner?

## 18. Key Takeaways

- **Principal** is the identity object per Spring Security's authentication mechanism; **subject `sub`** is an identifier issued by the AS inside the token. **Authorities** represent permissions evaluated by Spring.
- In a JWT Resource Server, the principal is typically `Jwt`; in an opaque Resource Server, `OAuth2AuthenticatedPrincipal`; in OIDC Login, `OidcUser`. Never cast a single type across all flows.
- `authentication.getName()` is a convenience value and can vary by converter; business authorization keys should rely on **verified issuer + subject**, plus verified tenant when required.
- Verify **signature/introspection, issuer, audience, lifetime, token type, scope/role, and record-level permissions**. A valid `sub` claim alone grants no permissions.
- For client credentials, the subject may be a **machine identity**, not a user. Never use ID Tokens in place of access tokens at Resource Servers.
- Policy tests using MockMvc `jwt()` must be complemented by real tests through the decoder/introspector. Protecting data, preventing token theft/replay, and tracking permission changes are system-wide responsibilities.

**Standards and references:** JWT (RFC 7519); JSON Web Token Best Current Practices (RFC 8725); OAuth 2.0 (RFC 6749); OAuth 2.0 Bearer Token Usage (RFC 6750); OAuth 2.0 Token Introspection (RFC 7662); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); OAuth 2.0 Security Best Current Practice (RFC 9700); OpenID Connect Core 1.0; Spring Security Reference — Servlet Authentication Architecture, OAuth 2.0 Resource Server (JWT/Opaque Token), OAuth2 Login, Method Security, and Testing OAuth 2.0.
