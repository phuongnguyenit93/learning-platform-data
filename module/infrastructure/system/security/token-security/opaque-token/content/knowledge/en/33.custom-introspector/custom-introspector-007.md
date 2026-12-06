# Adding Authorities

## 1. Why Add Authorities in an Opaque Token Resource Server?

In OAuth 2.0, a client presents an **opaque access token** to a Resource Server (RS). Unlike a self-contained JWT carrying claims, an opaque token is typically just a string that does not tell the RS the user, scopes, audience, or status. The RS can call the **Authorization Server (AS)** via the **token introspection endpoint** per RFC 7662 to verify the token and receive permitted metadata.

Spring Security Servlet typically turns the introspection response into an `OAuth2AuthenticatedPrincipal` object, containing attributes and `GrantedAuthority` instances. From the `scope` claim, Spring typically maps to authorities with the `SCOPE_` prefix, for example `orders.read` into `SCOPE_orders.read`. However, an application may need certain permissions **derived from trusted policy** such as `PERMISSION_ORDER_EXPORT` or `ROLE_ORDER_MANAGER`, which do not coincide completely with OAuth scopes.

**Adding authorities** is the step of **enriching the authentication result with valid and bounded application permissions**, after the token and source metadata have been verified. It is not an operation of taking an arbitrary string from JSON and attaching `ROLE_ADMIN`.

For example, the AS returns:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

The RS can produce a set of authorities after full validation:

~~~text
SCOPE_orders.read
SCOPE_orders.export
PERMISSION_ORDER_EXPORT  # Chỉ khi scope + role + policy cùng hợp lệ
~~~

When a controller or service checks:

~~~java
@PreAuthorize("hasAuthority('PERMISSION_ORDER_EXPORT')")
public ExportFile exportOrders(...) { /* ... */ }
~~~

then the added authority can represent an **internal condition of the Orders API**. However, the export permission **must still be constrained by tenant, owner, record scope, business state, and data policy** if those conditions apply.

This is the **Adding Authorities** lesson in the **Custom introspector** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on extending `OpaqueTokenIntrospector` in Spring Boot while preserving the requirements for opaque token validation via RFC 7662, scope, audience, lifetime, revocation, caching, privacy, and fail-closed behavior.

### 1.1. Learning Objectives

After this lesson, the learner can:

1. Distinguish **scope, authority, role, permission, claim, and business ACL**.
2. Explain the flow `BearerTokenAuthenticationFilter → OpaqueTokenIntrospector → OAuth2AuthenticatedPrincipal → Authentication → AuthorizationFilter`.
3. Preserve default `SCOPE_*` authorities and add authorities via an **allowlist**, without arbitrary privilege escalation.
4. Create a new `DefaultOAuth2AuthenticatedPrincipal` while preserving the trusted name, attributes, and authorities.
5. Bind added authorities to **issuer, audience, token lifetime, AS contract, client/subject, and tenant**.
6. Distinguish introspection errors from tokens lacking permissions; understand when to return HTTP 401, 403, and AS dependency errors.
7. Test the custom introspector, authority grant/management lifecycle, revocation/cache, and negative security cases.

## 2. Where Does Authority Sit in the Opaque Token Verification Flow?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant BF as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant CI as Custom OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as Authorization / Business ACL
    C->>BF: Authorization Bearer T1
    BF->>P: BearerTokenAuthenticationToken(T1)
    P->>CI: introspect(T1)
    CI->>AS: POST introspect + RS credentials
    AS-->>CI: active, scopes, aud, iss, roles, exp
    CI->>CI: Delegate validates; policy checks; authority mapping
    CI-->>P: OAuth2AuthenticatedPrincipal + GrantedAuthority
    P-->>BF: BearerTokenAuthentication
    BF->>AZ: Authenticated principal + authorities
    AZ-->>C: Allow / 401 / 403 theo kết quả
~~~

**Critical trust point:** A custom introspector **must not create a principal before the token is verified by the AS**. A token string with a valid prefix or JSON sent directly by the client is not yet trusted data.

### 2.1. Five Easily Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **OAuth scope** | Delegation scope granted by the AS to the token, per the API contract | `orders.read`, `orders.export` |
| **Spring `GrantedAuthority`** | Value checked by `AuthorizationManager` / `hasAuthority` | `SCOPE_orders.read`, `PERMISSION_ORDER_EXPORT` |
| **Application role** | Permission group per internal policy, possibly provided by the AS as a custom claim | `ORDER_MANAGER` |
| **Business permission** | Specific business action permission, possibly conditioned on data | Export permitted orders of a tenant |
| **ACL/ABAC policy** | Permission decision on a *specific object and context* | user-42 is allowed to export order 123 in tenant-A |

A scope can produce an authority, but **not every authority is an OAuth scope**; a role can unlock permissions, but **a role usually does not by itself prove permission on every record**.

### 2.2. Authorization Differs from Authentication

~~~text
Authentication:
    token T1 là active, đúng issuer/audience/time, principal=user-42

Authority enrichment:
    thêm PERMISSION_ORDER_EXPORT theo policy đã duyệt

Authorization:
    endpoint yêu cầu permission đó

Business ACL:
    user-42 có quyền export đúng tenant/order được chọn không?
~~~

If a system skips the first step and maps a role from an `X-Role: ADMIN` header sent by the client, that is **privilege escalation** rather than “custom introspection”.

## 3. Default Spring Security Already Provides `SCOPE_*`

With opaque tokens, Spring Security's default introspection configuration typically:

1. Calls the AS using the RS credentials.
2. Accepts only tokens confirmed active by the AS.
3. Reads the `scope` claim and maps each scope into a `GrantedAuthority` with the `SCOPE_` prefix.
4. Creates `OAuth2AuthenticatedPrincipal` and `BearerTokenAuthentication`.
5. Attaches the Authentication to `SecurityContext` for authorization.

For example:

~~~json
{
  "active": true,
  "scope": "orders.read orders.export"
}
~~~

typically produces authorities:

~~~text
SCOPE_orders.read
SCOPE_orders.export
~~~

Some Spring Security versions add an **authentication-factor authority** such as `FACTOR_BEARER` on the Authentication. Therefore, when testing, assert **the presence of the required authorities**, rather than assuming `authentication.getAuthorities()` contains exactly two elements and nothing else.

### 3.1. No Need to Map Scopes a Second Time

If you only want:

~~~java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
~~~

then usually **no custom introspector is needed**: Spring already understands `scope`. Only extend when there is a sufficiently clear distinct requirement, such as:

- Scope combined with a trusted role to form a report export permission.
- The AS has an approved custom claim that the default framework does not convert into an authority.
- The application uses an internal authority namespace and needs to map from contracted semantics.
- Roles need to be constrained by a verified resource/tenant/client ID.
- Permissions returned by the AS need to be filtered or narrowed for the specific RS.

Do not add custom code at the authentication boundary just to rename a `hasAuthority` if you can write a clear authorization rule using standard APIs.

### 3.2. `hasAuthority` and `hasRole` Are Not Equivalent

~~~java
hasAuthority("SCOPE_orders.read")
hasAuthority("PERMISSION_ORDER_EXPORT")
hasAuthority("ROLE_ORDER_MANAGER")
hasRole("ORDER_MANAGER")
~~~

With the commonly used default role prefix, `hasRole("ORDER_MANAGER")` checks for the `ROLE_ORDER_MANAGER` authority, **not** `ORDER_MANAGER` or `SCOPE_ORDER_MANAGER`.

Meanwhile, `hasAuthority("PERMISSION_ORDER_EXPORT")` checks the **exact string**. Do not arbitrarily prepend `ROLE_` / `SCOPE_` prefixes to untrusted claims.

### 3.3. Do Not Infer Write from Read, or Delete from Write

OAuth scopes are **independent values** per system. An AS may define `orders.write` separately from `orders.read`, `orders.delete`, and `orders.refund`. A mapper like:

~~~text
if scope == orders.write:
    add ROLE_ADMIN
~~~

is dangerous without an explicit contract and approval, because it turns a narrow write permission into a broad system administrator privilege.

## 4. Introspection Response: What Data Can Be Used to Grant Authorities?

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

**RFC 7662 only requires `active`** in a successful introspection response. Fields such as `scope`, `iss`, `aud`, and `exp` are optional per the specification but may be **mandatory per a specific AS–RS contract**. `roles` is a **custom claim**, not a standard required role field in RFC 7662.

### 4.1. Classify Claims Before Using Them

| Field | Purpose | Risk If Handled Incorrectly |
| --- | --- | --- |
| `active` | Indicates the token is evaluated as active by the AS | HTTP 200 mistaken as active despite `active:false` |
| `iss` | Identifies the trusted AS | Accepting a forged/different-tenant issuer and mapping high privileges |
| `aud` | Constrains the resource allowed to use the token | Using a Payments token to obtain roles at Orders |
| `exp`, `nbf` | Token validity window | Expired or not-yet-active token still granted authorities |
| `scope` | Granted OAuth permissions | Parsing by substring or inventing a hierarchy |
| `roles` | Role extension per a private contract | Granting `ROLE_ADMIN` from a client-controlled string |
| `permissions` | Extension describing permissions | Trusting permissions without audience/tenant boundaries |
| `sub` | Token subject | Confusing subjects across two issuers/tenants or using username instead of subject |
| `client_id` | Original OAuth client issued the token | Confusing with the RS introspection client ID |
| `tenant_id` | AS-verified tenant if guaranteed by contract | Trusting raw `X-Tenant-ID`, causing cross-tenant access |
| `cnf` | Sender binding metadata per profile | Claim present but RS ignores DPoP/mTLS proof |

**The only source must not be self-declared by the HTTP client**: custom roles/permissions used to elevate privileges must come from a **trusted AS or an internal trusted authorization service queried with authentication by the RS**, not from request JSON, URL query, or headers that an attacker can modify.

### 4.2. Do Not Create Authorities When `active:false`

~~~json
{"active": false}
~~~

A proper custom `OpaqueTokenIntrospector` must **let the delegate reject inactive tokens**, rather than returning a principal “without roles yet” or rewriting the response to `active:true`. Per RFC 7662, the AS should not disclose additional metadata when a token is inactive.

### 4.3. Role of Claim Conversion

In Spring, the JSON response may be normalized into Java types:

- `scope` → collection of scope strings.
- `aud` → collection in some implementations.
- `exp` / `iat` / `nbf` → `Instant` if normalized by the delegate.
- `iss` → String or `URI` depending on implementation/version.
- custom `roles` → `List`, `String`, or another structure depending on the AS contract.

Do not write:

~~~java
String scope = (String) principal.getAttribute("scope");
~~~

and assume it always works. When using data **already validated by Spring**, to check scopes prefer `principal.getAuthorities()` with exact `SCOPE_*` matching. For custom claims, **check the data type** before interpreting them.

## 5. Trust Boundary: Add Authorities Only After Which Checks?

~~~mermaid
flowchart TD
    T["Opaque Bearer token từ client"] --> AS["Trusted AS introspection qua TLS"]
    AS --> I{"active là Boolean true?"}
    I -->|"Không"| DENY["Không tạo principal"]
    I -->|"Có"| ISS{"Issuer đáng tin?"}
    ISS -->|"Không"| DENY
    ISS -->|"Có"| AUD{"Audience đúng Orders?"}
    AUD -->|"Không"| DENY
    AUD -->|"Có"| TIME{"exp / nbf / binding policy đạt?"}
    TIME -->|"Không"| DENY
    TIME -->|"Có"| M["Giữ SCOPE_* mặc định"]
    M --> R{"Role đúng kiểu, allowlist, scope guard?"}
    R -->|"Có"| ADD["Thêm authority hẹp đã phê duyệt"]
    R -->|"Không"| KEEP["Không thêm quyền cao"]
    ADD --> P["OAuth2AuthenticatedPrincipal"]
    KEEP --> P
    P --> AUTHZ["Route & Method security"]
    AUTHZ --> ACL["Tenant/record ownership & business rules"]
~~~

### 5.1. Minimum Boundaries

1. **The AS endpoint must be trusted**, chosen from configuration; never extract the URL from the opaque token or a client header.
2. **The RS introspection caller must be authenticated/authorized by the AS**; the RS's `client-id` and the token's original `client_id` have different meanings.
3. **The token must be active**; do not turn HTTP 200 into success when `active:false`.
4. **Issuer/audience must match** the Orders RS per the contract or a proven equivalent guarantee.
5. **Lifetime and sender constraint** must be enforced if required; missing `cnf`/proof must not downgrade DPoP/mTLS to plain Bearer.
6. **The mapper is an allowlist**, not blindly trusting all roles/permissions from an unknown source.
7. **Authorities do not replace business ACLs**; `ROLE_ORDER_MANAGER` does not mean access to every tenant.

### 5.2. Do Not Use Substrings or Similar Role Names to Grant Permissions

Incorrect comparisons:

~~~text
if role.contains("ADMIN"): grant ROLE_ADMIN
if scope.contains("orders.read"): grant SCOPE_orders.read
if aud.startsWith("https://api.example.com/orders"): allow
~~~

They can match `NON_ADMIN`, `orders.readonly`, or `orders.evil`. You need **exact matching** on the validly parsed set of values, and mapping per a versioned policy.

### 5.3. Contract for an Added Permission

Example defining **`PERMISSION_ORDER_EXPORT`**:

~~~text
Issuer = https://auth.example.com
Audience includes https://api.example.com/orders
Token active and unexpired
Scope contains exact orders.export
Role claim contains exact ORDER_MANAGER
Subject type = user principal (if policy requires)
Tenant binding validated by AS/business service

Then:
  Grant PERMISSION_ORDER_EXPORT

Else:
  Do not grant this authority.
~~~

This is an **example application policy**, not a standard OAuth rule. Each organization must approve the role source, scope issuance rules, tenant isolation, and revocation conditions.

## 6. Preserve Existing Scopes and Add Only Needed Authorities

### 6.1. Principle of Not Accidentally Dropping `SCOPE_*`

When a delegate returns:

~~~text
principal.getAuthorities():
    SCOPE_orders.read
    SCOPE_orders.export
~~~

A custom mapper can add:

~~~text
SCOPE_orders.read
SCOPE_orders.export
PERMISSION_ORDER_EXPORT
~~~

If you only want to *add* permissions, you must copy the delegate-verified authorities into a new collection, such as a `LinkedHashSet<GrantedAuthority>` to avoid duplicates.

**Anti-pattern:**

~~~java
return new DefaultOAuth2AuthenticatedPrincipal(
    principal.getName(),
    principal.getAttributes(),
    List.of(new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"))
);
~~~

If the user also needs `SCOPE_orders.read`, this snippet accidentally drops the scope. Losing authorities often leads to confusing 403s; worse, systems may see the new role and wrongly infer that it covers all scopes.

### 6.2. Do Not Attach Roles into the `scope` Attribute

Do not modify:

~~~text
scope="orders.read orders.export"
    -> "orders.read orders.export ROLE_ADMIN"
~~~

because scope represents OAuth permissions granted, whereas `ROLE_ADMIN` is an authority in the Spring Security domain. Add authorities in the **authorities collection**, without fabricating scopes granted by the AS; preserve the original claims for auditing and accurate metadata understanding.

### 6.3. Name Authorities with Clear Namespaces

| Type | Example | Meaning |
| --- | --- | --- |
| OAuth scope | `SCOPE_orders.read` | AS granted the scope to the token |
| Business permission | `PERMISSION_ORDER_EXPORT` | API derives a narrow permission per policy |
| Application role | `ROLE_ORDER_MANAGER` | Verified application permission group |
| Tenant-scoped privilege | `PERMISSION_TENANT_A_EXPORT` (only if the model truly needs it) | Tenant-scoped permission, can cause excessive cardinality |
| Authentication factor (framework/version) | `FACTOR_BEARER` | Indicates method/factor, **not** export permission |

Do not assume `ROLE_ADMIN` is the “highest privilege” across every module; name roles/permissions after the **exact resource and action** to avoid role explosion and cross-service privilege escalation.

## 7. Java Example: Custom `OpaqueTokenIntrospector` Adding Authorities with Controls

This is a Spring Security Servlet example using **decorator/delegate**. It does not re-invoke introspection manually in a controller, does not trust the raw token, and does not replace Spring's authentication step.

### 7.1. Policy of the Example

The Orders Resource Server adds `PERMISSION_ORDER_EXPORT` only when:

- The delegate has verified that the token is active with the AS.
- `iss` is `https://auth.example.com`.
- `aud` contains exact `https://api.example.com/orders`.
- `exp` exists and is greater than the current time.
- `nbf` (if present) is not in the future.
- A non-blank subject exists per the user-token contract.
- Verified authorities contain exact `SCOPE_orders.export`.
- Custom claim `roles` contains exact `ORDER_MANAGER`.

Do not try to encode tenant/ownership into a static authority string. Permissions on a **specific order** are still checked in the service.

### 7.2. Complete Implementation Following the Stated Contract

~~~java
package example.orders.security;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SafeAuthorityIntrospector
        implements OpaqueTokenIntrospector {

    private static final String REQUIRED_SCOPE = "SCOPE_orders.export";
    private static final String REQUIRED_ROLE = "ORDER_MANAGER";
    private static final String ADDED_PERMISSION = "PERMISSION_ORDER_EXPORT";

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public SafeAuthorityIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate là nguồn xác minh token; inactive/error phải ném exception.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Map<String, Object> claims = principal.getAttributes();

        validateIssuer(claims.get("iss"));
        validateAudience(claims.get("aud"));
        validateTime(claims.get("exp"), claims.get("nbf"));

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        // Không suy quyền từ role nếu không có scope gốc đã được AS cấp.
        boolean hasScope = authorities.stream()
            .anyMatch(a -> REQUIRED_SCOPE.equals(a.getAuthority()));

        boolean hasRole = containsTrustedRole(claims.get("roles"));

        Object subject = claims.get("sub");
        boolean hasUserSubject =
            subject instanceof String text && !text.isBlank();

        if (hasScope && hasRole && hasUserSubject) {
            authorities.add(new SimpleGrantedAuthority(ADDED_PERMISSION));
        }

        // Bảo toàn name, claims đã xác minh và mọi authorities của delegate.
        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            claims,
            authorities);
    }

    private void validateIssuer(Object value) {
        String issuer = (value instanceof URI uri)
            ? uri.toString()
            : (value instanceof String text ? text : null);

        if (!expectedIssuer.equals(issuer)) {
            throw invalidTokenPolicy();
        }
    }

    private void validateAudience(Object value) {
        if (value instanceof String single) {
            if (expectedAudience.equals(single)) {
                return;
            }
            throw invalidTokenPolicy();
        }

        if (value instanceof Collection<?> audiences
                && audiences.stream().allMatch(String.class::isInstance)
                && audiences.contains(expectedAudience)) {
            return;
        }
        throw invalidTokenPolicy();
    }

    private void validateTime(Object expValue, Object nbfValue) {
        // Ví dụ kỳ vọng Spring delegate chuẩn hóa NumericDate thành Instant.
        if (!(expValue instanceof Instant exp)
                || !clock.instant().isBefore(exp)) {
            throw invalidTokenPolicy();
        }

        if (nbfValue != null) {
            if (!(nbfValue instanceof Instant nbf)
                    || clock.instant().isBefore(nbf)) {
                throw invalidTokenPolicy();
            }
        }
    }

    private boolean containsTrustedRole(Object value) {
        if (value == null) {
            return false;  // Không có role thì không thêm permission.
        }

        if (!(value instanceof Collection<?> roles)) {
            throw invalidTokenPolicy(); // Sai schema AS–RS.
        }

        // Không silently convert Map/Number thành String role.
        if (!roles.stream().allMatch(String.class::isInstance)) {
            throw invalidTokenPolicy();
        }

        return roles.contains(REQUIRED_ROLE);
    }

    private static BadOpaqueTokenException invalidTokenPolicy() {
        // Không xuất toàn bộ claims hay raw token vào exception message.
        return new BadOpaqueTokenException("Token policy validation failed");
    }
}
~~~

The example uses Java 17+ (`instanceof` pattern matching), and Spring Security with `OpaqueTokenIntrospector` and `DefaultOAuth2AuthenticatedPrincipal`. It illustrates **a very specific contract**: the delegate returns `exp`/`nbf` as `Instant` and custom `roles` as `Collection<String>`. With another AS or framework converter, you must build a parser with type/range checks, without blindly casting or converting `String`/`long` just to make tests pass.

### 7.3. Why Preserve Original Authorities?

The line:

~~~java
Set<GrantedAuthority> authorities =
    new LinkedHashSet<>(principal.getAuthorities());
~~~

preserves `SCOPE_orders.read`, `SCOPE_orders.export`, and other valid authorities. If you only intend to **add**, you should not replace it with a collection containing only the new permission.

`LinkedHashSet` also removes duplicate authorities (under the equality semantics of each `GrantedAuthority`) without inventing “scope inheritance”. Each authority remains an exact value.

### 7.4. Why Not Look Only at `roles`?

If you only wrote:

~~~java
if (roles.contains("ORDER_MANAGER")) {
    authorities.add(new SimpleGrantedAuthority("PERMISSION_ORDER_EXPORT"));
}
~~~

then a token issued for **read-only purposes** that still carries the Order Manager role could unexpectedly gain export permission. The safe example requires **both the specific token scope `orders.export` and the proper role**.

However, the `scope AND role` policy is **an example decision for Orders**, not a mandatory rule for all applications. An organization may define a different mapping, but it must be reviewed and tested.

### 7.5. Why Throw `BadOpaqueTokenException` on Wrong Issuer/Audience/Expiry?

This is a **token-level policy**: the RS cannot consider the principal authenticated for Orders when issuer/audience/time is wrong. Throwing an exception in the introspector prevents returning a principal with misplaced trusted authorities.

Conversely, **missing `roles`** does not necessarily invalidate the entire token: if `orders.read` is still valid and Orders permits reading without the manager role, the code keeps `SCOPE_orders.read` and **does not add** the export permission.

Distinguish:

~~~text
active=true, issuer/aud/exp sai       -> fail token-level authentication
active=true, roles thiếu              -> no extra permission
active=true, scope orders.export thiếu-> no extra permission
active=true, permission thiếu ở route -> authorization denied (403)
~~~

If an API profile mandates `roles` as a **required field even for authentication**, you may choose to fail closed on missing roles. However, that must be explicitly documented in the AS–RS contract, rather than assumed for every token.

### 7.6. Why Not Put the Username into an Authority?

Do not do:

~~~java
authorities.add(new SimpleGrantedAuthority(
    "ROLE_" + principal.getAttribute("username")));
~~~

Usernames can change, contain inappropriate characters, or be reused; meanwhile, a Spring authority represents a **permission**, not an identity. Using a username as a role blurs the boundary between **who** and **what can do**.

## 8. Wiring the Delegate and Custom Introspector in Spring Boot

Spring Boot opaque RS configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

**The Client ID here is the ID the RS uses to authenticate when calling the AS**, not `client_id=shop-web` to which the token was issued. The secret must be provided through a protected secret manager/runtime config, never committed as a production value in Git.

### 8.1. Creating the `OpaqueTokenIntrospector` Bean

~~~java
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenSecurityConfiguration {

    @Bean
    Clock securityClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector introspector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        Clock securityClock) {

        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return new SafeAuthorityIntrospector(
            delegate,
            "https://auth.example.com",
            "https://api.example.com/orders",
            securityClock);
    }
}
~~~

The example is based on the builder API of Spring Security versions supporting `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (such as 6.5+/7.x). Older or other versions may use constructors or `RestClientOpaqueTokenIntrospector` and corresponding HTTP client configuration. **Verify against your project version before copying code**.

When an application declares an `OpaqueTokenIntrospector` bean, Spring Boot typically uses that custom bean instead of auto-generating a default. Ensure no other DSL configuration **overrides** it with a different introspector.

### 8.2. Configuring the Resource Server and API Permissions

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/orders/**")
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            // Chỉ dành cho API thuần Bearer header, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                // Rule cụ thể đứng trước rule rộng.
                .requestMatchers(HttpMethod.POST, "/api/orders/export")
                    .hasAuthority("PERMISSION_ORDER_EXPORT")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

The example is **a chain applying only to `/api/orders/**`**. In production, a fallback chain is needed to protect routes outside that scope; if no chain matches, requests may not be protected by Spring Security. Tenant/record checks remain in the business layer.

### 8.3. How Does Spring Security Use the New Permission?

~~~text
POST /api/orders/export
   -> Bearer filter
   -> delegate introspection active=true
   -> custom SafeAuthorityIntrospector
      - issuer/aud/time PASS
      - SCOPE_orders.export PASS
      - roles contains ORDER_MANAGER PASS
      -> add PERMISSION_ORDER_EXPORT
   -> AuthorizationFilter
      - hasAuthority("PERMISSION_ORDER_EXPORT") PASS
   -> business layer
      - tenant/ownership/export policy PASS or DENY
~~~

**A properly added authority does not permit bypassing the business layer.** For example, user-42 having permission to export Orders of tenant A does not mean they can export tenant B's data.

## 9. Method Security and Added Permissions

Spring Security allows protecting service methods:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

And in the service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderExportService {

    @PreAuthorize("hasAuthority('PERMISSION_ORDER_EXPORT')")
    public ExportResult exportAuthorizedOrders(
            String tenantId, ExportCriteria criteria) {

        // Kiểm tra tenant/record ACL bằng nguồn nghiệp vụ đáng tin.
        return performAuthorizedExport(tenantId, criteria);
    }
}
~~~

This is a **structural example**, not a standalone buildable program: `ExportResult`, `ExportCriteria`, and `performAuthorizedExport` belong to the business logic to be implemented. The `hasAuthority` condition checks only the **general permission**, not whether the subject is allowed to export data for the `tenantId` passed by the caller.

### 9.1. Method Security Must Actually Be Enabled

`@PreAuthorize` is not enforced automatically merely because the security dependency exists; `@EnableMethodSecurity` or the equivalent version-appropriate configuration must be enabled. You must also understand Spring AOP limits: **self-invocation** within the same bean can bypass the proxy/advice depending on the model; test through Spring-managed bean invocation.

### 9.2. When to Use Controller Rules vs. Method Rules?

| Concern | Appropriate Layer |
| --- | --- |
| Export endpoint requires `PERMISSION_ORDER_EXPORT` | `SecurityFilterChain` or Method Security |
| A service method called from multiple entry points | Method Security helps enforce centrally |
| Whether the user has permission to export a specific order ID | Business ACL/ABAC, requiring access to order/tenant state |
| Invalid token / wrong issuer/audience | `OpaqueTokenIntrospector`/token validator |
| `roles` claim needs controlled mapping | Custom introspector or authentication converter |

Using both web rules and method rules can provide defense in depth, but behavior and performance must be tested. Do not put dynamic business-action request data (order ID, tenant passed from the request) into a global authority at introspection time without sufficient context.

### 9.3. `hasRole` with Added Roles

If policy truly decides to add `ROLE_ORDER_MANAGER`:

~~~java
authorities.add(new SimpleGrantedAuthority("ROLE_ORDER_MANAGER"));
~~~

then `@PreAuthorize("hasRole('ORDER_MANAGER')")` is compatible with the default role prefix. However, a role can represent a broad permission group. For sensitive actions such as export/refund, a name like `PERMISSION_ORDER_EXPORT` helps express **the exact action** and avoid overly broad roles.

Do not take `roles = ["SUPER_ADMIN"]` from an unagreed AS extension and map it directly to `ROLE_SUPER_ADMIN`.

## 10. Comparing Three Authority Extension Techniques

| Technique | When Applied | Advantages | Cautions |
| --- | --- | --- | --- |
| **Decorator `OpaqueTokenIntrospector`** | After introspection, before the principal is returned | Easy to read claims and construct a new principal/authorities | Map only from verified data; avoid dropping scopes or hiding errors |
| **`OpaqueTokenAuthenticationConverter`** | Converts an introspected principal into `Authentication` | Customizes Authentication type/authority mapping per supported version | Do not replace token validity checks; preserve proper authenticated state |
| **`AuthorizationManager` / Method Security** | When the request/method is being authorized | Suitable for action/resource decisions, can use business data | Do not use to legitimize unauthenticated tokens |

**Choose based on requirements:**

- Only need to add authorities from trusted claims: a custom introspector decorator is the natural choice.
- Need to change how `BearerTokenAuthentication` is created or the Authentication type: check the converter API for your Spring Security version.
- Permissions vary by **order/tenant/time/action**: use the authorization layer instead of “cramming” everything into authorities at introspection time.

### 10.1. When `OpaqueTokenAuthenticationConverter` Is Needed

Spring Security provides the `OpaqueTokenAuthenticationConverter` interface to turn a successful introspection into an `Authentication`. It receives both the token string and the verified principal. This is not an invitation to trust token text or grant permissions without validation.

Core API:

~~~java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
~~~

If you only want to add a `SimpleGrantedAuthority`, a decorator `OpaqueTokenIntrospector` is usually simpler. When designing a converter, protect the raw token, do not log `introspectedToken`, and verify the behavior/provider/framework of the version in use.

### 10.2. Do Not Abuse `RoleHierarchy` to Escalate Privileges

Spring Security provides `RoleHierarchy` to support certain policy-based role/permission relationships. For example, an application may define an admin role that implies a read permission, but this **does not mean OAuth scopes have a default hierarchy**.

Do not declare on your own:

~~~text
SCOPE_orders.write > ROLE_ADMIN
~~~

if that is not an audited policy. A hierarchy can expand permissions **across many endpoints at once**, so it requires strict review, testing, and change management.

## 11. Where Does Role/Permission Data Come From?

Not all systems have a custom `roles` claim from the AS. Some solutions use:

1. The AS already knows the subject's roles/permissions and returns them in the introspection response.
2. The RS receives the user/service identity via `sub` and queries an authenticated **internal authorization service**.
3. A **policy engine** (ABAC/ReBAC) evaluates permissions at request time against resource/tenant data.
4. The RS maintains a domain-owned, versioned, and revocable permissions database.

### 11.1. AS Source: Simple but Requires a Data Contract

For example:

~~~json
{
  "active": true,
  "scope": "orders.export",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "roles": ["ORDER_MANAGER"]
}
~~~

The RS should trust `roles` only when it clearly knows:

- The claim is determined by **the AS or a trusted authorization system**, not merely copied user-supplied metadata.
- Which **issuer/tenant/resource** the roles belong to.
- Role grant/revocation workflow, update latency, and audit trail.
- Standard schema: String, JSON array of strings, or an object with hierarchy?
- Whether the AS filters metadata by **RS caller** and audience.
- How missing or mismatched types are handled.

**The AS returning metadata over HTTPS does not by itself guarantee a role is business-valid** if the AS originally read the role from an unverified source. This is a **data provenance** issue beyond transport protection.

### 11.2. Internal Authorization Service Source

~~~text
Opaque token T1
  -> AS introspection (active, issuer, aud, scope, subject)
  -> Internal Permission Service query:
       (trusted issuer, subject, tenant, action group)
  -> trusted role/permission result
  -> combine with OAuth scope policy
  -> verified principal authorities
~~~

If you add a service query inside `OpaqueTokenIntrospector`, every HTTP request may require **two network round trips**. You need:

- Caller authentication from the RS to the permission service.
- Bounded timeouts and controlled retries/circuit breaker.
- Do not send the raw access token to unauthorized parties; typically send only the verified identity + minimal context.
- Scope/audience/risk checks at the RS **before** using the permission response.
- Hard TTL, revocation invalidation, and policy management.
- Do not treat a service timeout as “the user has permission”.

### 11.3. Source from a Local DB

A local table:

~~~text
principal_resource_roles(
    issuer_id,
    subject_id,
    tenant_id,
    role_code,
    valid_from,
    valid_until,
    policy_version
)
~~~

can serve as an internal role source. However, if the lookup filters only by `sub`:

~~~sql
SELECT role_code
FROM principal_resource_roles
WHERE subject_id = 'user-42';
~~~

it is easy to accidentally mix up subjects from **another issuer or another tenant**. The policy needs bounded identity keys:

~~~sql
SELECT role_code
FROM principal_resource_roles
WHERE issuer_id = :trusted_issuer
  AND subject_id = :verified_subject
  AND tenant_id = :verified_tenant
  AND valid_from <= :now
  AND valid_until > :now;
~~~

The SQL is illustrative; parameters must be bound safely without string concatenation. In practice, determining the trusted tenant also requires resource authorization.

### 11.4. When Not to Call the Permission Source Inside the Introspector

If permissions depend on the **order ID and current order state**, for example:

~~~text
user-42 có thể export order 123 nếu:
  - order thuộc tenant A
  - order chưa đóng sổ kế toán
  - user là owner của order
  - export quota trong ngày chưa vượt
~~~

then the introspector, knowing only the token, **lacks sufficient context**. Leave it to **business authorization** where `orderId`, `tenantId`, transaction context, and domain data are available. Avoid calling a Permission Service unconditionally on every request and granting overly broad authorities.

## 12. Tenant-Scoped Roles and Authorities: Preventing Cross-Boundary Access

A principal may be an Order Manager in tenant A, but a viewer in tenant B.

~~~text
Principal: (issuer=commerce-as, sub=user-42)

tenant A:
    ORDER_MANAGER

tenant B:
    ORDER_VIEWER
~~~

If the custom introspector adds a global authority:

~~~java
authorities.add(new SimpleGrantedAuthority("ROLE_ORDER_MANAGER"));
~~~

and the API only checks `hasRole("ORDER_MANAGER")` across all tenants, a request targeting tenant B can suffer **privilege escalation**.

### 12.1. Three Design Approaches

| Model | Approach | When Appropriate |
| --- | --- | --- |
| **Action-based authority, tenant-based ACL** | `PERMISSION_ORDER_EXPORT` + service checks tenant membership/owner | Simple, many tenants |
| **Tenant-bound role claims** | AS returns roles with `tenant_id`, RS verifies context | Moderate number of tenants, clear contract |
| **Per-request Policy Engine** | Decision from `(sub,tenant,resource,action,context)` | Sensitive actions, dynamic permissions |

**Do not infer tenant from URL or header independently**:

~~~http
POST /api/tenants/tenant-b/orders/export
X-Tenant-ID: tenant-a
Authorization: Bearer T1
~~~

The client controls both the path and the header, so you must verify the authenticated identity, membership, and resource ownership. `tenant-a` in a header is not proof that user-42 is allowed to access tenant A.

### 12.2. If the AS Returns Tenant-Scoped Roles

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.export",
  "aud": ["https://api.example.com/orders"],
  "tenant_roles": [
    {"tenant": "tenant-a", "role": "ORDER_MANAGER"},
    {"tenant": "tenant-b", "role": "ORDER_VIEWER"}
  ]
}
~~~

This is an **AS extension**, not required by RFC 7662. If you choose to use it:

1. The schema must define string fields, uniqueness, entry limits, and versioning.
2. The AS must be authoritative to provide tenant roles from a verified source.
3. The RS must not parse nested objects via blind casts or ignore errors.
4. Request authorization determines the valid tenant from the object/path, then matches the entry.
5. Never turn any `ORDER_MANAGER` into a global role regardless of tenant.

### 12.3. Identity Key Is Not Just `sub`

Two independent ASes can both issue:

~~~text
Issuer A: sub=user-42
Issuer B: sub=user-42
~~~

Do not assume they are the same person. When resolving roles/ACLs, use **trusted issuer + tenant/realm + subject** per the identity domain; if pairwise subject IDs are used, manage mapping and retention.

## 13. User Tokens and Machine-to-Machine Tokens Need Different Policies

With Authorization Code + PKCE, a token may represent a user. With the Client Credentials grant, a token may represent a **service/client**:

~~~json
{
  "active": true,
  "client_id": "warehouse-worker",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

There is no `username`, and depending on the AS/profile, `sub` may be absent or represent the client. Do not automatically assign `ROLE_ORDER_MANAGER` because `client_id` contains the word `warehouse`; that is an easily abused heuristic.

### 13.1. Client Allowlist

If a backend service is allowed a specific action:

~~~text
Issuer = trusted
Audience = Orders
Client_id = warehouse-worker
Scope = orders.inventory.sync
Token type/grant profile = approved service token

Then:
  authority = PERMISSION_INVENTORY_SYNC
~~~

This is an example policy. You need a **client allowlist**, not a prefix check like `startsWith("warehouse")`. If grant type metadata is absent from the response, do not guess from the client ID name; the AS–RS pair needs a subject/client type contract.

### 13.2. Do Not Arbitrarily Turn a Service Token into a User Principal

A service token should not be turned into:

~~~text
sub = "admin"
roles = ["ROLE_SUPER_ADMIN"]
~~~

just to share endpoints with user tokens. An explicit model:

~~~text
Human:
  principal_kind = USER
  identity = (iss, tenant, sub)

Service:
  principal_kind = SERVICE
  identity = (iss, client_id)
~~~

can help policies avoid confusing humans with workloads. `principal_kind` is an illustrative internal schema, not a required RFC 7662 field.

### 13.3. Do Not Confuse Token `client_id` with the RS Introspection Client ID

~~~text
Token được cấp cho OAuth client: shop-web
RS gọi AS introspection với identity: orders-rs-introspection
~~~

These are two different entities. Adding permissions based on the original client must use the verified `client_id` of the token, not `spring.security.oauth2.resourceserver.opaquetoken.client-id` as a user role.

## 14. Grant/Revocation Lifecycle: When Do Role Updates Take Effect?

A permission can be revoked at the AS, identity provider, HR system, or permission DB. Tokens and caches may retain an **old snapshot**.

### 14.1. Latency Example

~~~text
10:00:00 AS issue T1, roles=[ORDER_MANAGER].
10:00:05 RS introspect T1 -> active=true, roles=ORDER_MANAGER.
10:00:06 RS cache principal + PERMISSION_ORDER_EXPORT.
10:00:10 Admin removes ORDER_MANAGER from user-42.
10:00:12 Cached principal may still include permission.
10:00:20 Cache TTL expires; RS introspects again.
~~~

If the AS returns roles from current state, the new introspection may drop the permission. If the AS stores roles in **immutable grant/token metadata** until `exp`, the permission may persist longer unless the token/grant is revoked.

**Design must determine:** whether revoking a role requires immediately revoking active tokens, whether the AS recomputes roles on introspection, and how long the RS caches positive results.

### 14.2. Revoking a Token Differs from Revoking a Role

| Action | Meaning | Impact on Authorities |
| --- | --- | --- |
| Revoke T1 | Token T1 is no longer accepted by the AS | RS stops trusting T1's authorities per propagation |
| Remove role ORDER_MANAGER | Principal loses role in the policy source | Requires invalidation/re-introspection or revocation depending on the model |
| Remove scope from future grants | New tokens have narrower scopes | Old tokens do not change automatically if AS keeps old state |
| Disable OAuth client `shop-web` | AS may block issuance/refresh | Active tokens require separate revocation/contract |
| Disable RS introspection caller | RS cannot query the AS | Does not mean user tokens are all revoked |

### 14.3. Authority Caching Determines the Validity Window

A cached `OAuth2AuthenticatedPrincipal` with:

~~~text
SCOPE_orders.export
PERMISSION_ORDER_EXPORT
~~~

will continue holding the permissions until eviction/invalidation/hard TTL. Even if the permission DB has been updated, **a cached enriched principal can be stale**.

For sensitive permissions such as refund/export, consider:

- No positive caching or a short TTL.
- Event invalidation when role/tenant membership changes.
- Policy version/generation so stale cache entries do not “resurrect” old permissions.
- Rechecking permissions in the business layer against a near-real-time source.
- Revoking the token/refresh family on risk events.

### 14.4. Cache TTL Must Not Exceed `exp`

For example:

\[
TTL_{\text{effective}}
= \max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

`δ` is a reasonable safety margin.

~~~text
max_positive_ttl = 20 seconds
token has 8 seconds until exp
clock_margin = 2 seconds
effective TTL = 6 seconds
~~~

If the introspection response lacks `exp` while the contract requires expiry, **do not create an unbounded cache entry**.

## 15. Authority Enrichment and Privacy: Store Only Necessary Fields

Claims such as `sub`, `roles`, `tenant_id`, `department`, or `permissions` can reveal user activity or organizational relationships.

Do not print:

~~~java
log.info("introspection principal={}", principal.getAttributes());
log.info("token={} roles={}", token, roles);
~~~

The raw token is a **Bearer credential**, while roles/subject/tenant can be personal or sensitive data.

### 15.1. Safer Structured Audit

~~~json
{
  "event": "oauth.authority_enrichment",
  "resource_server": "orders-api",
  "trusted_issuer": "commerce-as",
  "policy_version": "orders-authority-v3",
  "result": "permission_added",
  "permission_code": "PERMISSION_ORDER_EXPORT",
  "request_id": "req-72"
}
~~~

This is an **illustrative** log; some teams do not need to log per-request enrichment. If auditing requires subject/client ID, use a dedicated pipeline with IAM and approved retention.

### 15.2. Do Not Copy All Roles Downstream

When the RS calls the Order Export Worker, do not send:

~~~text
X-User-Roles: ["ORDER_MANAGER", "FINANCE_AUDITOR", "HR_ADMIN"]
~~~

if the worker only needs the `PERMISSION_ORDER_EXPORT` decision for an authorized job. Downstream services need **service-to-service authentication**; a self-asserted header does not prove authorization.

### 15.3. Pseudonymization Does Not Mean Anonymization

If `sub` is replaced with a pairwise ID, data can still be linked across the AS/other systems. Do not treat an HMAC fingerprint as fully anonymous data to retain indefinitely.

## 16. Fail Closed When Introspection or the Permission Source Fails

### 16.1. Errors to Distinguish

| Error | State | Handling |
| --- | --- | --- |
| AS returns `active:false` | Inactive token | Do not create principal, typically 401 `invalid_token` |
| AS rejects RS caller (upstream 401/403) | RS not authenticated/authorized by AS | Fail closed, report internal configuration error |
| AS timeout/5xx/TLS failure | Cannot obtain fresh token decision | Do not fail open, may return 503 per error contract |
| Token active but missing export role/scope | Insufficient permission | Principal may be valid, export returns 403 |
| Permission Service timeout | Fresh roles unknown | Do not auto-assign roles, follow availability policy |
| `roles` claim has wrong type | Contract violation | Reject token or withhold permission per policy; alert |

### 16.2. Do Not Catch All Errors and Grant Roles

**Wrong:**

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ignored) {
    return principalWithAdminAuthority();
}
~~~

If the AS/Permission Service cannot verify, **do not grant sensitive permissions** to preserve availability.

### 16.3. Do Not Turn Every Error into `BadOpaqueTokenException`

**Also wrong:**

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException ex) {
    throw new BadOpaqueTokenException("Token revoked");
}
~~~

An AS HTTP 401 due to an expired RS secret or an AS timeout **does not prove the token was revoked**. Still fail closed, but preserve error classification for SRE/clients.

In the `SafeAuthorityIntrospector` example, exceptions from the delegate are **propagated**, while `BadOpaqueTokenException` is used only for the wrapper's token-level policy. Error translation to 401/403/503 depends on the Spring Security version and custom handlers and must be tested directly.

### 16.4. Client-Facing Errors

Inactive token / policy failure:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Active token but missing permission:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
~~~

AS unavailable, no valid cache entry left:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 is an illustrative API contract design**, not a default guarantee of every `OpaqueTokenIntrospector` exception. You must handle Spring `AuthenticationEntryPoint`/error mapping according to your contract.

### 16.5. Graceful Degradation Only When Reducing Privileges

A less sensitive read endpoint might have a policy:

~~~text
Permission Service unavailable:
    no additional permissions granted
    permit only OAuth scope-based read access if:
        token was independently verified,
        issuer/audience/time valid,
        endpoint contract explicitly allows it
~~~

This is **degrading by reducing privileges**. For export/refund/admin, deny when required permission conditions cannot be verified; there is no blanket fail-open across all APIs.

## 17. Reactive WebFlux: Same Principles, Different API from Servlet

Spring Security has two API families:

| Servlet/Spring MVC | Reactive/WebFlux |
| --- | --- |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Blocking call via managed HTTP client | Non-blocking publisher/`WebClient` per implementation |

### 17.1. Reactive Custom Decorator

~~~java
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class EnrichingReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public EnrichingReactiveIntrospector(
            ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token)
            .map(principal -> {
                // Chỉ thêm quyền sau khi delegate xác minh token.
                // Hàm enrichTrustedPrincipal thực hiện full policy checks.
                return enrichTrustedPrincipal(principal);
            });
    }

    private OAuth2AuthenticatedPrincipal enrichTrustedPrincipal(
            OAuth2AuthenticatedPrincipal principal) {
        // Cần áp issuer/audience/exp/role/scope policy như bản Servlet.
        // Hàm này chưa triển khai chính sách nên trả lại principal.
        return principal;
    }
}
~~~

This is a **skeleton** illustrating only the reactive API, **not a complete implementation that adds authorities**. To make it production-safe, implement the same trust checks/allowlist described in Section 7, then write WebFlux tests.

### 17.2. Do Not Block the Event Loop to Query a Roles DB

Anti-pattern:

~~~java
return delegate.introspect(token)
    .map(principal -> {
        var roles = blockingJdbcClient.queryRoles(principal.getName());
        return enrich(principal, roles);
    });
~~~

It can block the Reactor event loop, reducing throughput and increasing latency. If DB/network queries are needed, use a reactive client with proper authentication/timeouts, or a controlled scheduler/adapter when legacy blocking code is unavoidable; **never let an authz service timeout lead to granting default permissions**.

### 17.3. Do Not Use Servlet ThreadLocal Security Context in a Reactive Chain

Reactive `SecurityContext` is propagated through the Reactor context. A reactive custom introspector should not assume `SecurityContextHolder.getContext()` from one thread is valid for the entire request. Use only verified principal/token information and contracted trust context; if request-specific proof/tenant is needed, place it in the proper reactive authentication/authorization integration.

## 18. Governing Policy Mapping: Avoiding “Role Creep”

A mapper turning roles into authorities is often modified over time. Each added rule can open permissions to thousands of active tokens/clients.

### 18.1. Policy Table Instead of Uncontrolled `if/else` Chains

| Trusted role | Required scope | Issuer | Audience | Added Authority |
| --- | --- | --- | --- | --- |
| `ORDER_MANAGER` | `orders.export` | Commerce AS | Orders API | `PERMISSION_ORDER_EXPORT` |
| `ORDER_AUDITOR` | `orders.read` | Commerce AS | Orders API | `PERMISSION_ORDER_AUDIT_VIEW` |
| `WAREHOUSE_SERVICE` | `inventory.sync` | Commerce AS | Inventory API | `PERMISSION_INVENTORY_SYNC` |
| `FINANCE_REVIEWER` | `payments.review` | Finance AS | Payments API | `PERMISSION_PAYMENT_REVIEW` |

**This is an illustrative policy**, not an OAuth standard. Each mapping must specify an owner, approval, and negative tests. Do not apply Orders rules to Payments simply because role strings match.

### 18.2. Policy Versioning and Rollback

For example:

~~~text
orders-authority-v2:
  ORDER_MANAGER AND orders.export
  -> PERMISSION_ORDER_EXPORT

orders-authority-v3:
  ORDER_MANAGER AND orders.export AND trusted_client_class=USER
  -> PERMISSION_ORDER_EXPORT
~~~

When bumping a version:

1. Assess impact on existing principals.
2. Test unknown roles, missing/malformed claims, and cross-tenant cases.
3. Update the cache key or invalidate the cache if policy mapping changes.
4. Roll out via canary with minimal metrics.
5. Have a rollback plan, but **do not revert to an unsafe granting policy** just to fix 403 errors.

### 18.3. Do Not Assume an Added Authority Means “Consented Permission”

OAuth consent/scopes and app roles/permissions are different mechanisms. If `orders.export` was not granted by the AS, the application should not attach `PERMISSION_ORDER_EXPORT` merely because the user holds a manager role.

A mapping can satisfy both **OAuth delegated authority** and **local business role** using AND logic, but you must explicitly decide **which clients are allowed to request the scope** and whether the AS enforces the grant.

### 18.4. Policies Must Have Negative Tests When Changed

Every new mapping should include:

- Valid role, missing scope → **do not** grant.
- Valid scope, missing role → **do not** grant.
- Valid role and scope, wrong audience → **reject**.
- Valid role and scope, different issuer → **reject**.
- Valid role and scope, expired token → **reject**.
- Wrong role type or client-asserted claim → **do not** trust.
- Policy version change does not allow cached principals to retain permissions beyond the hard TTL.

## 19. Unit Testing `SafeAuthorityIntrospector` with JUnit 5

Executing STEP 4 requires only **authoring content**; do not run Gradle/Java or Content QA at this step. However, the lesson should clearly define tests so developers can reproduce them in a Spring Boot project.

### 19.1. Creating a Fake Delegate That Already Verified the Token

An `OpaqueTokenIntrospector` can be stubbed with a lambda:

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        trustedClaims,
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders.read"),
            new SimpleGrantedAuthority("SCOPE_orders.export")
        )
    );
~~~

This fake delegate **does not actually call the AS or check `active`**. It is used solely to isolate the **policy + authority mapping** logic in unit tests. Integration tests against a mock AS remain mandatory to prove the full verification path.

### 19.2. Test Code for Allowlist and Scope Preservation

~~~java
package example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.HashMap;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class SafeAuthorityIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private static final String ISSUER = "https://auth.example.com";
    private static final String AUDIENCE = "https://api.example.com/orders";

    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    private Map<String, Object> validClaims() {
        Map<String, Object> claims = new HashMap<>();
        claims.put("iss", ISSUER);
        claims.put("aud", List.of(AUDIENCE));
        claims.put("exp", NOW.plusSeconds(300));
        claims.put("sub", "user-42");
        claims.put("roles", List.of("ORDER_MANAGER"));
        return claims;
    }

    private SafeAuthorityIntrospector wrap(
            Map<String, Object> claims,
            List<String> scopes) {

        OpaqueTokenIntrospector stub = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                claims,
                scopes.stream()
                    .map(s -> new SimpleGrantedAuthority("SCOPE_" + s))
                    .collect(Collectors.toList())
            );

        return new SafeAuthorityIntrospector(
            stub, ISSUER, AUDIENCE, CLOCK);
    }

    @Test
    void addsExportPermissionWhenRoleAndScopeAreTrusted() {
        var introspector = wrap(
            validClaims(), List.of("orders.read", "orders.export"));

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("synthetic-test-token");

        var authorityNames = principal.getAuthorities().stream()
            .map(a -> a.getAuthority()).collect(Collectors.toSet());

        assertTrue(authorityNames.contains("SCOPE_orders.read"));
        assertTrue(authorityNames.contains("SCOPE_orders.export"));
        assertTrue(authorityNames.contains("PERMISSION_ORDER_EXPORT"));
        assertEquals("user-42", principal.getName());
    }

    @Test
    void doesNotAddPermissionWithoutExportScope() {
        var principal = wrap(validClaims(), List.of("orders.read"))
            .introspect("synthetic-test-token");

        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> "PERMISSION_ORDER_EXPORT"
                .equals(a.getAuthority())));
        assertTrue(principal.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read"
                .equals(a.getAuthority())));
    }

    @Test
    void doesNotAddPermissionWithoutManagerRole() {
        var claims = validClaims();
        claims.put("roles", List.of("ORDER_VIEWER"));

        var principal = wrap(claims, List.of("orders.export"))
            .introspect("synthetic-test-token");

        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> "PERMISSION_ORDER_EXPORT"
                .equals(a.getAuthority())));
    }

    @Test
    void rejectsWrongIssuer() {
        var claims = validClaims();
        claims.put("iss", "https://attacker.example.test");

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsWrongAudience() {
        var claims = validClaims();
        claims.put("aud", List.of("https://api.example.com/payments"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsExpiredToken() {
        var claims = validClaims();
        claims.put("exp", NOW.minusSeconds(1));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }

    @Test
    void rejectsMalformedRolesSchema() {
        var claims = validClaims();
        claims.put("roles", "ORDER_MANAGER");

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(claims, List.of("orders.export"))
                .introspect("synthetic-test-token"));
    }
}
~~~

This test program uses JUnit 5, Spring Security types, and the `SafeAuthorityIntrospector` class from Section 7. The reason for using `HashMap` is so the test can mutate claims; production code must not arbitrarily modify principal attributes after verification.

**Note:** Because the unit test stub always returns a principal, it **does not verify RFC 7662 `active:false`/HTTP 401**. Those cases require integration tests with a mock AS.

### 19.3. Testing That Delegate Exceptions Are Not Swallowed

~~~java
OpaqueTokenIntrospector failedDelegate = token -> {
    throw new OAuth2IntrospectionException("AS dependency unavailable");
};

SafeAuthorityIntrospector wrapper = new SafeAuthorityIntrospector(
    failedDelegate, ISSUER, AUDIENCE, CLOCK);

assertThrows(OAuth2IntrospectionException.class,
    () -> wrapper.introspect("synthetic-test-token"));
~~~

You need to import `OAuth2IntrospectionException` from the corresponding introspection package. **Do not print raw tokens or AS credentials into exception messages**; the example string is a synthetic token.

### 19.4. Testing Without the Role Extension

If `roles` is absent while the AS confirms the token is active and required claims pass, the wrapper can still return a principal with the **original `SCOPE_*` authorities**, while **not** granting `PERMISSION_ORDER_EXPORT`. This is the behavior of the example policy, not a default for all endpoints.

## 20. Integration Tests: Verifying the Full RS → AS → Authorization Flow

The unit tests in Section 19 do not yet prove:

- The RS calls the right introspection endpoint with valid credentials.
- An AS `active:false` response causes Spring to reject the token.
- The `scope` JSON String is correctly mapped by the framework to `SCOPE_*`.
- The custom bean is actually selected in the `SecurityFilterChain`.
- API HTTP 401/403 responses are mapped properly.
- Tenant ACLs are enforced once the permission is present.

### 20.1. Integration Test Model

~~~mermaid
flowchart LR
    TEST["JUnit / MockMvc"] -->|"HTTP Bearer T1"| RS["Spring Boot Orders RS"]
    RS -->|"POST introspect + test RS credential"| AS["Mock Authorization Server"]
    AS -->|"active/scopes/roles/aud/exp"| RS
    RS --> POL["SafeAuthorityIntrospector"]
    POL --> AZ["AuthorizationFilter / Method Security / ACL"]
    AZ --> TEST
~~~

### 20.2. Mock AS Test Data

~~~text
T_READ:
  active=true
  aud=Orders
  scope=orders.read
  roles=[ORDER_MANAGER]

T_EXPORT:
  active=true
  aud=Orders
  scope=orders.read orders.export
  roles=[ORDER_MANAGER]

T_ROLE_ONLY:
  active=true
  aud=Orders
  scope=orders.read
  roles=[ORDER_MANAGER]

T_SCOPE_ONLY:
  active=true
  aud=Orders
  scope=orders.export
  roles=[ORDER_VIEWER]

T_PAYMENTS:
  active=true
  aud=Payments
  scope=orders.export
  roles=[ORDER_MANAGER]

T_REVOKED:
  active=false
~~~

Each mock token also needs valid issuer/exp per the test contract; use a fixed `Clock` or timestamps computed relative to test time, rather than an expired Unix epoch from examples.

### 20.3. Test Expectations

| Request | Token | Expected Outcome |
| --- | --- | --- |
| GET `/api/orders/123` | `T_READ` | Passes scope check, then ACL |
| POST `/api/orders/export` | `T_EXPORT` | Has permission, then ACL |
| POST `/api/orders/export` | `T_ROLE_ONLY` | **403**, missing export scope |
| POST `/api/orders/export` | `T_SCOPE_ONLY` | **403**, missing manager role |
| POST `/api/orders/export` | `T_PAYMENTS` | **Reject**, wrong audience |
| POST `/api/orders/export` | `T_REVOKED` | **401**, no principal |
| POST `/api/orders/export` | No token | **401** |
| POST `/api/orders/export` | AS 401 due to RS client secret | Fail closed, classify as integration error |
| POST `/api/orders/export` | AS timeout/503 | Fail closed, separate error contract |

**Do not assert only the HTTP response**: for exports, you must prove that **no file/export job/queue event is created** when the token or permission is denied.

### 20.4. Do Not Use `@WithMockUser` to Prove Opaque Introspection

`@WithMockUser(roles="ORDER_MANAGER")` can be useful for testing a service method, but it **bypasses the Bearer → AS introspection → custom mapper flow**. To prove the `roles + scope → PERMISSION_ORDER_EXPORT` mapping, tests must actually exercise the custom introspector or a mock AS.

### 20.5. Do Not Put Production Credentials into Mock AS Tests

Test servers may log request bodies/headers. Use **synthetic tokens and test-only introspection credentials**, and verify that test logs/HAR/CI artifacts contain no real secrets. When tests assert the Basic header, check only in memory/isolated fixtures and do not print expected/actual raw values.

## 21. Case Study: How Wrongly Adding Authorities Becomes Privilege Escalation

### 21.1. Shared Context

The Orders application has:

- AS `https://auth.example.com` and a web client `shop-web`.
- Orders RS with audience `https://api.example.com/orders`.
- Payments RS with audience `https://api.example.com/payments`.
- Scopes `orders.read` and `orders.export`.
- AS custom roles `ORDER_MANAGER`, `ORDER_VIEWER`.
- Custom introspector adding `PERMISSION_ORDER_EXPORT` when **export scope AND manager role**.
- Tenant A/B with separate order lists and memberships.

The scenarios below illustrate **behaviors to test**, not production data or credentials.

### A. User Has Manager Role and Export Scope for Orders

The AS returns:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.export",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

With an unexpired token, the wrapper adds `PERMISSION_ORDER_EXPORT`. The export route passes the authority check, while the service checks the right tenant/order. **A token having the permission does not automatically allow exporting someone else's data**.

### B. Manager Role but Token Only Has Read Scope

~~~json
{
  "active": true,
  "scope": "orders.read",
  "roles": ["ORDER_MANAGER"]
}
~~~

Assume other issuer/audience/exp claims are valid. If the mapper **looks only at the role**, it can grant export permission even though the AS did not issue the corresponding scope to the token. **The example policy must not add the export permission**.

### C. Export Scope but Role Is Only Viewer

~~~json
{
  "active": true,
  "scope": "orders.export",
  "roles": ["ORDER_VIEWER"]
}
~~~

The scope might have been granted to the app due to a grant mistake or because the client is allowed to call some other route. **Do not add sensitive permissions** because the manager role is absent. This is the **scope AND role** principle, not OR.

### D. Role String Resembling the Right Name

~~~json
{
  "active": true,
  "scope": "orders.export",
  "roles": ["NON_ORDER_MANAGER"]
}
~~~

If code checks `role.contains("ORDER_MANAGER")`, the value `NON_ORDER_MANAGER` can be mistaken for manager. The mapper must use **exact equality** against allowed role codes.

### E. Payments Token Sent to Orders

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/payments"],
  "scope": "orders.export",
  "roles": ["ORDER_MANAGER"]
}
~~~

The AS may return `active:true` according to the issuer's semantics; the Orders RS must **reject before adding authorities** because the audience is wrong. Trying to “fix” this by removing the audience check so role mapping runs creates a **cross-resource confused deputy**.

### F. Tenant A Role Used to Export Tenant B

User-42 is a manager of tenant A but has no export permission in tenant B. If the mapper creates a global `ROLE_ORDER_MANAGER` and the controller checks only `hasRole`, BOLA/IDOR can occur.

**Fix:** general authority is only the first gate; the service checks tenant/resource membership based on the verified identity and data ownership. If tenant-bound roles are needed, claims must have explicit tenant binding and request-level matching.

### G. User Loses Role Mid-Token-Lifetime

T1 is issued when the user is a manager; 5 minutes later an admin revokes the role. The RS still caches T1 as active + `PERMISSION_ORDER_EXPORT` for 30 seconds.

**Risk:** the time of role revocation and the time the RS stops granting can diverge. For high-risk exports, the design may require invalidation/re-checking roles or revoking the token. Do not merely raise the filter's `@Order` to fix this.

### H. Client Credentials Token Elevated to Human Manager

A `warehouse-worker` token has `scope=orders.read`; the AS provides no user `sub` and no manager role. A mapper assigning the manager role because the client ID contains `warehouse` creates a vulnerability. You must have a separate service-token policy, ID allowlist, and clear scope/audience.

### I. AS Returns Wrong Type for `roles`

~~~json
{
  "active": true,
  "roles": {"admin": true}
}
~~~

If the mapper converts the object to a string and searches for `"admin"`, schema-violating data is turned into privileges. In the Section 7 example, `roles` that is not a collection of strings is **rejected per contract**.

### J. AS Introspection Timeout

The RS has no fresh active result, yet code catches the exception and returns a stale principal with `ROLE_ADMIN` to avoid 503. This is **fail open**, breaking the trust boundary.

**Fix:** use only positive cache entries still within their hard TTL and matching context if allowed by policy; otherwise, fail closed. An AS outage is not proof that a token is still active.

### K. Mapper Drops Original Scopes

The delegate has `SCOPE_orders.read` and `SCOPE_orders.export`. The mapper returns a principal containing only `PERMISSION_ORDER_EXPORT`.

**Consequence:** GET orders may return 403 even though the token still has read scope; authorization rules behave erroneously. **Preserve original authorities** when the goal is enrichment.

### L. Internal Role Source Returns Data from Another Issuer

A local Permission Service lookup queries only by `sub=user-42`; AS A and AS B both share that subject. A user from issuer B receives user A's roles.

**Fix:** look up by trusted issuer/tenant/subject, never by raw subject alone; define account mapping when multiple identity providers exist.

### M. New Role Appears in the AS and the Application Auto-Accepts It

The AS adds `ORDER_SYSTEM_ADMIN` for another service. A dynamic mapper:

~~~text
for every role in roles:
    grant "ROLE_" + role
~~~

accidentally turns an AS role into high privilege in the Spring Orders API. **Fix:** allowlist role mappings, policy versioning, approval, and regression tests before introducing new roles.

### N. Exposing Authority Metadata in Audits

An interceptor logs `principal.getAttributes()` and `token` on every request. Even if the application checks permissions properly, it still creates **credential leakage + user role/profile exposure**.

**Fix:** log outcome category, policy version, and request ID; keep per-subject/role audit records only when genuinely required and protected with IAM/retention.

### O. Permission Service Fails, but Read Scope Remains Valid

If a read API does not require an internal role and the token has already been verified by the AS, an explicit policy may **allow scope-based read without extra permissions** when the Permission Service is unavailable. However, export/refund/admin must deny if the permission lookup is mandatory.

This is **policy-driven privilege reduction**, not blanket fail-open for all requests.

### 21.2. Lessons from the Case Study

**Safe authority enrichment is an intersection of multiple trusted constraints**, not an indiscriminate union:

~~~text
VerifiedToken
  AND TrustedIssuer
  AND CorrectAudience
  AND Unexpired
  AND RequiredScope
  AND AllowedRole
  AND TrustedIdentityContext
  -> NarrowPermission

NarrowPermission
  AND Tenant/Resource/BusinessPolicy
  -> AuthorizedAction
~~~

## 22. Authority Enrichment Test Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Sufficient role + scope | Manager + `orders.export` | Has `PERMISSION_ORDER_EXPORT` |
| Read scope preserved | Role + export scope + read scope | Keeps `SCOPE_orders.read` |
| Export scope preserved | Role + export scope | Keeps `SCOPE_orders.export` |
| Missing role | Only `orders.export` | No export permission |
| Viewer role | `ORDER_VIEWER` | No export permission |
| Unknown role | Unallowlisted `ORDER_SYSTEM_ADMIN` | Must not auto-create Spring role |
| Role substring | `NON_ORDER_MANAGER` | Does not match manager |
| Scope substring | `orders.exportable` | Does not match `SCOPE_orders.export` |
| Roles wrong type object | `{"roles":{"admin":true}}` | Reject per strict schema |
| Roles wrong type string | `{"roles":"ORDER_MANAGER"}` | Reject or per contract; example rejects |
| Roles collection with number | `["ORDER_MANAGER",123]` | No silent cast; example rejects |
| Duplicate roles | `["ORDER_MANAGER","ORDER_MANAGER"]` | Permission not duplicated |
| Missing subject | User policy requires `sub` | Do not add user permission |
| Blank subject | `sub=""` | Do not add user permission |
| Client Credentials | Service token without user role | Do not assign human-manager authority |
| Client allowlist | `client_id=warehouse-worker` + valid scope | Only approved service role/permission |
| Unknown client | `client_id=evil-worker` | Do not assign permission by prefix alone |
| Wrong issuer | Untrusted `iss` | Reject before mapping |
| Issuer prefix collision | `https://auth.example.com.evil` | Do not match with `startsWith` |
| Wrong audience | Payments token at Orders | Reject before mapping |
| Audience substring | `orders-evil` | Does not match Orders |
| Audience String type | Single trusted Orders string | Accept if contracted |
| Audience Collection type | List containing Orders | Accept if contracted |
| Audience with non-string | Collection mixing Number | Reject per policy |
| Missing audience | Orders contract requires `aud` | Reject |
| Unexpired `exp` | `exp > now` | Can proceed |
| `exp` equals `now` | `exp == now` | Token expired, reject |
| Past `exp` | `exp < now` | Reject |
| Missing `exp` | Contract requires `exp` | Reject |
| Numeric `exp` when delegate normalizes Instant | Violates principal contract type | Reject, do not cast blindly |
| Future `nbf` | `nbf > now` | Reject |
| AS inactive | `{"active":false}` | Delegate throws, mapper does not run |
| AS HTTP 401 | Wrong RS introspection secret | Do not create principal, report integration error |
| AS HTTP 503 | AS unavailable | Do not fail open |
| AS timeout | No valid cache entry | Do not add permissions |
| Permission Service timeout | Valid token but role lookup fails | Do not add sensitive permissions |
| Cross-tenant | Manager in A, exporting B | Denied by ACL |
| Cross-issuer subject collision | `sub=user-42` at 2 ASes | Role lookup does not merge |
| Revoked token still cached | T1 revoked, cache TTL remaining | Per SLO; never exceed hard TTL |
| Role removed, still cached | Manager role revoked | Invalidation/recheck per policy |
| Policy version changed | v2 → v3 | Cache invalidated/recomputed properly |
| Cache key missing issuer | Two ASes share token string | Do not reuse different context |
| Cache key missing audience | Orders → Payments | Do not reuse authorities |
| DPoP bound missing proof | `cnf.jkt` present but no proof | Reject if binding is required |
| mTLS bound wrong cert | `cnf.x5t#S256` mismatch | Reject |
| `@PreAuthorize` not enabled | Method test bypass | Test catches missing `@EnableMethodSecurity` |
| Method self-invocation | Method security proxy bypass | Test via Spring-managed bean |
| Introspector bean unused | DSL overrides bean | Integration test catches it |
| Duplicate authorities | Delegate already has new permission | Do not create unintended duplicates |
| Raw token in logs | Debug path/exception | Canary test catches leakage |
| Principal attrs in logs | Full `roles/sub/aud` dump | Audit/privacy test fails |
| Negative response side effect | Export 403 | No file created, queue event, or DB mutation |
| WebFlux blocking lookup | DB query blocks event loop | Performance/security test catches it |

### 22.1. Prioritize Testing Privilege Escalation Cases

1. **Insufficient scope despite having the role**.
2. **Insufficient role despite having the scope**.
3. **Wrong issuer or audience**.
4. **Wrongly typed `roles` claim or unknown role**.
5. **Cross-tenant user**.
6. **Machine token treated as a user token**.
7. **Token/role revoked while cache still retains permissions**.
8. **AS or Permission Service failure while the system still grants permissions**.

### 22.2. Tests Should Verify Business Side Effects

For export/refund/admin:

~~~text
Request denied by token/authority/ACL:
  - No export file generated.
  - No queue message published.
  - No order state mutated.
  - No payment/refund initiated.
  - No sensitive response body leaked.
  - No raw access token/secret written to logs.
~~~

An HTTP 403 response after a side effect has already executed **is still an authorization failure**.

## 23. Observability, Latency, and Operational Controls

### 23.1. Measuring the Cost of Custom Enrichment

Opaque introspection incurs a network round trip to the AS (unless cached). If each request also queries a permission database/service, authentication latency can rise significantly.

| Component (hypothetical example) | Latency |
| --- | ---: |
| Bearer token extraction | 0.2 ms |
| AS introspection round-trip | 15 ms |
| Claim normalization + issuer/aud/exp validation | 0.4 ms |
| Local custom scope/role mapping | 0.1 ms |
| Remote Permission Service lookup (if any) | 12 ms |
| Business ACL DB lookup | 4 ms |

Numbers are **illustrative only**, not actual benchmarks. You must measure p50/p95/p99 by AS region, cache hit rate, permission lookup outcome, load, and timeouts.

### 23.2. Suggested Metrics

| Metric | Purpose |
| --- | --- |
| `introspection_result_total{result}` | Active and inactive separated from upstream errors |
| `authority_enrichment_result_total{policy,result}` | Added, not-applicable, denied/schema-error |
| `authority_enrichment_latency_seconds` | Measure mapping/permission lookup |
| `authority_policy_version` | Detect deployments running old policies |
| `authority_source_error_total{source}` | Role provider unavailable/schema error |
| `authorization_denied_total{reason}` | Scope/role/tenant/ACL failures |
| `introspection_upstream_status_total{status}` | AS 401, 429, 5xx |
| `permission_cache_hit_total{result}` | Cache behavior and staleness |
| `revocation_visibility_lag_seconds` | Time for revocation/role removal to become visible at RS |

These are **suggested metric names**, not Spring defaults. Do not place raw tokens, user IDs, emails, full role lists, or high-cardinality tenant IDs in metric labels.

### 23.3. Logging Within Proper Boundaries

Log:

~~~json
{
  "event": "authorization.permission_mapping",
  "resource_server": "orders-api",
  "issuer_id": "commerce-as",
  "policy_version": "orders-authority-v3",
  "decision": "not_added",
  "reason_code": "REQUIRED_SCOPE_MISSING",
  "request_id": "req-88"
}
~~~

Do not log:

~~~text
Authorization: Bearer ot_live_token
Authorization: Basic orders-rs-introspection:secret
introspection response={"sub": "...", "roles": [...], ...}
raw principal.getAttributes()
~~~

When per-subject auditing is required, keep it in an approved pipeline with IAM, retention, purpose-bound queries, and clear separation between **authentication failure**, **token policy rejection**, and **business authorization denial**.

### 23.4. Runbook When Authorities Are Wrong

~~~text
1. Xác định endpoint/action và authority đã cấp nhầm.
2. Ngăn tiếp tục thực thi action nhạy cảm theo incident policy.
3. Kiểm tra AS response schema/issuer/audience/provenance.
4. Kiểm tra policy mapper version và deployment regions.
5. Xác định scopes, roles, tenant identity và business ACL.
6. Revoke/invalidate affected tokens/caches nếu cần.
7. Kiểm tra access logs và side effects, không sao chép raw tokens.
8. Sửa allowlist/policy và thêm negative regression test.
9. Rollout canary, xác minh 401/403 và quyền hợp lệ vẫn hoạt động.
10. Lập audit/incident report với metadata tối thiểu.
~~~

**Do not restore a policy that previously mis-granted ROLE_ADMIN just to reduce 403s** after an incident is discovered. Handle legitimate denied users through a reviewed mapping, without opening uncontrolled permissions.

## 24. Production Checklist: Custom Introspector Adding Authorities

### 24.1. Data Sources and Authentication

1. **AS trust:** Is the introspection endpoint in trusted configuration, using TLS, with hostname verification?
2. **Caller auth:** Are the RS introspection client ID/credential valid, and does the AS authorize by resource/tenant?
3. **Delegate:** Does the custom introspector call the trusted delegate before reading roles/permissions?
4. **Active:** Does it avoid issuing a principal if the response is `active:false` or malformed?
5. **Issuer:** Is `iss` compared exactly against the expected issuer, without substring/prefix matching?
6. **Audience:** Does `aud` contain exact Orders API, without trusting tokens for Payments?
7. **Time:** Are `exp/nbf` parsed properly as NumericDate/Instant and checked against time?
8. **Binding:** If the token is DPoP/mTLS-bound, are the request proof/certificate still fully verified?
9. **Claim provenance:** Do roles/permissions come from an AS/RS-verified source rather than client self-assertion?
10. **Schema:** Are the types of `roles`, `scope`, and `tenant_roles` specified and validated?

### 24.2. Mapping and Business Permissions

11. **Preserve scopes:** Are the delegate's `SCOPE_*` authorities preserved without accidental removal?
12. **Namespace:** Do `SCOPE_`, `ROLE_`, and `PERMISSION_` have distinct semantics?
13. **Allowlist:** Are only approved roles/codes mapped?
14. **No substring:** Are scopes, roles, audiences, and client IDs matched exactly?
15. **Scope AND role:** Does the export permission require all conditions in the policy?
16. **No generic admin:** Are new roles prevented from automatically becoming broad `ROLE_ADMIN`?
17. **User/service distinction:** Are Client Credentials prevented from being mistaken for human managers?
18. **Tenant binding:** Is a tenant-A role prevented from automatically taking effect in tenant-B?
19. **ACL:** Are permissions on a specific order checked in the business layer?
20. **No side effects:** Do denied actions avoid creating files, DB mutations, or queue events?
21. **Method Security:** Is `@EnableMethodSecurity` active and not bypassed by AOP self-invocation?
22. **Policy ownership:** Is there an approver, versioning, and audit for roles→permissions mappings?

### 24.3. Spring Integration

23. **Bean selection:** Is the custom `OpaqueTokenIntrospector` bean actually used by the SecurityFilterChain?
24. **Version support:** Are builder/converter APIs compatible with the deployed Spring Security version?
25. **Principal:** Does `DefaultOAuth2AuthenticatedPrincipal` preserve name, verified attributes, and authorities?
26. **Exception:** Are AS outages distinguished from invalid tokens and missing authorities, without catching all errors into admin?
27. **Reactive:** Does WebFlux use `ReactiveOpaqueTokenIntrospector` without blocking the event loop?
28. **Security chain:** Does the export route require `hasAuthority("PERMISSION_ORDER_EXPORT")` with a fallback deny?
29. **CSRF/session:** Are Bearer API and web session policies evaluated independently?

### 24.4. Revocation, Cache, and Privacy

30. **Role revocation:** Is there a propagation/invalidation plan for revoked roles?
31. **Token revoke:** Are AS-inactive tokens prevented from retaining authorities via a cached principal beyond SLA?
32. **Cache TTL:** Does it never exceed token `exp` and avoid unbounded sliding extension?
33. **Cache context:** Are principals/authorities prevented from being reused across wrong issuer/audience/RS/tenant?
34. **Policy version:** Is the cache invalidated when mapping changes if needed?
35. **Availability:** Does Permission Service/AS unavailability avoid automatically granting elevated permissions?
36. **Secret hygiene:** Are Bearer/Basic credentials or DPoP proofs kept out of logs?
37. **PII:** Are roles, subject, tenant, and introspection responses kept out of broad APM dumps?
38. **Metrics:** Do metrics record result categories and reason/policy version without token/user IDs as labels?

### 24.5. Testing and Release

39. **Positive test:** Do valid scope+role+issuer+aud+expiry yield the added permission?
40. **Negative scope test:** Valid role but missing scope → no authority added?
41. **Negative role test:** Valid scope but missing role → no authority added?
42. **Wrong issuer/audience:** No principal with permissions created if context is wrong?
43. **Malformed metadata:** Are wrongly typed roles handled safely?
44. **Machine token:** No user permissions assigned from heuristics?
45. **Tenant crossover:** Manager of A cannot export B?
46. **Integration mock AS:** Tested HTTP active=false, RS client-auth errors, and timeouts?
47. **Method/route test:** Are controllers/services actually denied before side effects?
48. **Deployment canary:** Are policy version, error rates, 403 regressions, and cache invalidation monitored?
49. **Upgrade tests:** Do Spring Security upgrades avoid unexpected changes in mapping/types/exceptions?
50. **Incident response:** Is there a runbook to revoke/rotate/invalidate when authority escalation is detected?

## 25. Conclusion

**Adding authorities** with a custom `OpaqueTokenIntrospector` is a powerful Spring Security capability, yet it is also a point where **unauthorized privilege escalation** can happen if role/scope/tenant metadata is misinterpreted.

Principles to remember:

1. **Verify first, map permissions after.** The delegate must check the opaque token via a trusted AS; the wrapper must not treat raw tokens or HTTP 200 as authenticated.
2. **Preserve original scopes.** Spring typically maps `scope` to `SCOPE_*`; when the goal is adding permissions, preserve existing authorities.
3. **Allowlist and intersecting conditions.** A sensitive permission should rely on verified issuer, audience, expiry, scope, role, and identity/tenant context, not arbitrary strings.
4. **Global authorities do not replace business ACLs.** `PERMISSION_ORDER_EXPORT` is only a general action permission; permissions on a specific order/tenant must be checked separately.
5. **Role revocation must take practical effect.** Caching, AS token state, permission services, policy versions, and revocation propagation must be managed together.
6. **Fail closed and classify errors.** Inactive tokens, missing roles, and AS outages are distinct states; do not grant default permissions to “save uptime”.
7. **Test end to end.** Unit tests for the mapper, integration tests with a mock AS, and negative tests for scope/role/issuer/audience/tenant/cache are essential evidence before production.

A concise summary diagram:

~~~text
Opaque Bearer token
    -> trusted AS introspection
    -> active=true + issuer/audience/time checks
    -> original OAuth2AuthenticatedPrincipal
    -> preserve verified SCOPE_* authorities
    -> allowlisted scope AND role policy
    -> add narrow PERMISSION_*
    -> route/method authorization
    -> tenant/resource/business ACL
    -> allow/deny + sanitized audit
~~~

**The more sensitive the permission, the clearer its issuance source and revocation conditions must be.** A custom introspector is the right place to standardize verified token-level permissions; dynamic permissions tied to business objects must be decided where full context exists.

## Standards and References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default `SCOPE_*` mapping, custom `OpaqueTokenIntrospector`, and `DefaultOAuth2AuthenticatedPrincipal`.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface and return contract.
- [Spring Security — OpaqueTokenAuthenticationConverter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html): converter for successful introspection.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, method-level authorization, and RoleHierarchy.
- [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and WebFlux.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, role prefix, and `AuthorizationManager`.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment-based secret/runtime properties.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope, audience, metadata, and privacy.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, grant, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token and 401/403 challenge semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation and token/grant relationship.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer, audience, subject, and NumericDate conventions.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proof validation, and replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token leakage, sender constraints, and security policy.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): why general authorities do not replace tenant/object ACLs.
