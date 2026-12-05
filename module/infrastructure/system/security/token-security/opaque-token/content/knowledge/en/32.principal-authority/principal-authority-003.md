# Principal Attributes

**Chapter:** Principals and Authorities  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

When a **Resource Server (RS)** receives an **opaque access token** in OAuth 2.0, the token string typically carries no human-readable information about the user, Client, scope, or audience. RS verifies the token with the **Authorization Server (AS)** via **token introspection (RFC 7662)**; Spring Security receives the verified response and converts the required metadata into **`OAuth2AuthenticatedPrincipal`**. Those name–value pairs inside the principal are called **attributes**.

**Principal attributes** may include `sub`, `client_id`, `scope`, `aud`, `iss`, `exp`, `username`, or contract-based extension metadata such as `tenant_id`. They help the application identify *which subject/Client the credential represents, what permissions were granted, and in what context*. However, an attribute **is not automatically an access permission**: the application must distinguish **principal attributes**, **`GrantedAuthority`**, **authentication state**, **bearer credentials**, and **business authorization**.

This lesson focuses on how Spring Security creates, accesses, verifies, minimizes, and tests principal attributes when using opaque tokens. Related topics such as **scope, audience, expiration, revocation, caching, and introspection error handling** are presented from the perspective of protecting metadata trustworthiness after authentication.

> **Scope:** Examples use **Spring Security Servlet Resource Server, branches 6.x/7.x** with modern Java. The APIs `OAuth2AuthenticatedPrincipal`, `DefaultOAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication`, and `OpaqueTokenIntrospector` may be used across compatible branches; details of claim type conversion, authorities, or authentication factors must be checked against the Javadoc and tests of the deployed version. For WebFlux, the pipeline uses separate reactive components, though trust/metadata principles are similar.

## 1. What is a principal, and where do attributes live?

In Spring Security, **`Authentication`** describes an authentication request or an authenticated result; the **principal** is the authenticated entity, while **authorities** are the permissions/permission conventions provided to the authorization layer.

```text
HTTP request
  Authorization: Bearer opa_EXAMPLE_RANDOM_TOKEN
          |
          v
BearerTokenAuthenticationFilter
          |
          v
OpaqueTokenAuthenticationProvider
          |
          v
OpaqueTokenIntrospector -> Authorization Server
          |
          v
OAuth2AuthenticatedPrincipal
  name:       "ord_sub_7x9q"          (tên principal theo hợp đồng)
  attributes:
    sub:      "ord_sub_7x9q"
    aud:      ["api://orders"]
    scope:    ["orders:read"]          (kiểu Java có thể được chuẩn hóa)
    exp:      ...                     (thời gian/token metadata)
  authorities:
    SCOPE_orders:read
          |
          v
BearerTokenAuthentication -> SecurityContext
          |
          v
Route + object-level authorization
```

**Principal name, attributes, and authorities are not identical.** `principal.getName()` returns an identifier name according to how the principal was built. `principal.getAttributes()` returns metadata; `principal.getAuthorities()` returns the `GrantedAuthority` instances used for permission rules. Some versions also add authentication factors in authorities; **do not assume each attribute corresponds to exactly one authority**.

### Why do opaque tokens need principal attributes?

An opaque value may be a hard-to-guess string:

```text
opa_5p4w...random...1j8f
```

RS cannot deduce `sub` or `orders:read` from this string. Instead, RS introspects the token, validates the response, and then uses the metadata AS permits to disclose. **Attributes are created after authentication, not arbitrarily attached to the request by the Client to grant itself permissions.**

## 2. Flow for creating attributes from introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant API as Orders API
    C->>F: Authorization: Bearer A
    F->>P: BearerTokenAuthenticationToken(A)
    P->>I: introspect(A)
    I->>AS: POST /introspect, token=A, RS credential
    AS-->>I: active=true, sub, aud, scope, exp...
    I-->>P: OAuth2AuthenticatedPrincipal(attributes, authorities)
    P-->>F: BearerTokenAuthentication
    F->>API: SecurityContext có principal đã xác thực
    API->>API: Kiểm audience, scope, tenant và object ownership
```

### Introspection HTTP request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <CREDENTIAL_CUA_RESOURCE_SERVER>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_EXAMPLE_RANDOM_TOKEN&token_type_hint=access_token
```

**Token `A`** comes from Client→RS; the **Basic credential** is **RS's own credential** for calling AS, not the user's raw token. The introspection endpoint must be protected by HTTPS and caller authentication/authorization.

### Introspection HTTP response

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 2000000600
}
```

`OpaqueTokenIntrospector` checks the response and **only returns `OAuth2AuthenticatedPrincipal` when the token is valid per adapter/policy**. If AS returns `{"active":false}` or cannot verify, **do not construct an authenticated principal from the error response**.

### Do not treat HTTP 200 as `active:true`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RFC 7662 allows the introspection endpoint to return HTTP 200 even when the token is inactive. `active` is a **mandatory Boolean** in a valid response; other metadata is generally optional per the RFC. An application **should not** take `sub` or scope from an inactive token and treat it as an authenticated identity.

## 3. Standard attributes per RFC 7662

The field names below may appear in **introspection JSON**. Their presence and final Java types depend on the contract between AS and RS.

| Attribute | Meaning | Things to remember when using |
|---|---|---|
| **`active`** | Token status in the introspection response. | **Mandatory** Boolean in the response; introspector must reject inactive tokens. Do not assume every principal still retains this field as-is. |
| **`scope`** | List of scopes granted to the token, represented as a **space-separated string** per RFC. | Spring may normalize the Java type; prefer `SCOPE_...` authorities for checking scopes. |
| **`client_id`** | OAuth Client that requested/was issued the token. | **Not** username and does not prove user identity. |
| **`username`** | Human-readable user name when provided by AS. | Optional; may expose personal info, unnecessary for many RSs. |
| **`sub`** | Subject identifier. | May be user ID, pseudonym, or another subject; not necessarily email/login. |
| **`aud`** | Audience (RS/resource the token is intended for). | Must check **exact target API**; type may be string/collection. |
| **`iss`** | Issuer/issuing source. | Do not accept issuer from an untrusted source instead of AS config; check trust contract. |
| **`exp`** | Token expiration, Unix epoch seconds in JSON. | Do not cache active past expiry; Java adapter may convert to another time type. |
| **`iat`** | Time the token was issued. | Does not replace `exp` or proof of active status. |
| **`nbf`** | Time when validity begins. | Must align with active decision/AS contract. |
| **`token_type`** | Token type if provided by AS. | Do not infer usability for every API solely from token type. |
| **`jti`** | Token identifier if disclosed by AS. | Not username; can correlate requests, logs must be protected. |

Per RFC 7662, **`active` is the mandatory field of an introspection response**, while many other fields in the table are optional. **By default a principal may lack `sub` or `username`**; for Client Credentials Grant, the subject may be the Client rather than a human.

### Extended metadata

AS may agree upon additional non-standard claims:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "organization_id": "org-17",
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

`tenant_id` and `organization_id` are **extensions per application contract**; their names, types, and semantics must be agreed upon by AS and RS. `cnf` can support sender-constrained tokens per profile, **but the presence of `cnf` does not mean Spring has automatically verified the DPoP/mTLS proof for the current request**.

**Do not treat every JSON field returned by AS as a business permission.** Metadata is verified input; the authorization layer must still apply concrete policies.

## 4. How do principal attributes differ from JWT claims?

In terms of usage, Spring Security can provide the application with a map of claims/attributes in both authentication approaches. The **source proving trustworthiness** differs:

| Aspect | Opaque token introspection | JWT access token |
|---|---|---|
| Does RS read claims from the raw token? | Usually **no**; the string is not self-describing. | Can read JWT payload, but must **verify signature and claims** before trusting. |
| Source of attributes | AS introspection response processed by introspector. | Token claims after `JwtDecoder` verifies signature, issuer, audience, and time per config. |
| Common principal | `OAuth2AuthenticatedPrincipal` in `BearerTokenAuthentication`. | `Jwt`/principal depending on converter, usually in `JwtAuthenticationToken`. |
| Early revocation status | AS can reflect it via introspection; caching causes delay. | Requires additional revocation mechanisms or short TTL to revoke before `exp`. |
| Scope mapping | Usually to `SCOPE_*` authorities. | Depends on JWT converter/claim source and configuration. |
| Privacy | AS can filter metadata per introspecting party. | Claims in unencrypted JWTs can be read by any party holding the token. |

**Opaque does not mean claims remain secret forever.** Metadata can leak through introspection, SecurityContext debugging, logs, and API responses. **JWT Base64URL is not encryption**; JWT signatures do not hide information in the payload.

## 5. `OAuth2AuthenticatedPrincipal`: the API actually used

An authenticated principal in Spring Security OAuth2 has these key methods:

```java
import java.util.Map;
import java.util.Collection;
import org.springframework.security.core.GrantedAuthority;

// Mô tả chữ ký cốt lõi, không phải bản chép đầy đủ của Javadoc.
interface OAuth2AuthenticatedPrincipalLike {
    String getName();
    Map<String, Object> getAttributes();
    <A> A getAttribute(String name);
    Collection<? extends GrantedAuthority> getAuthorities();
}
```

In real code, use **`org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal`**, do not create the dummy interface above.

### Four easily confused concepts

1. **`getName()`**: principal identifier name per implementation/contract.
2. **`getAttributes()`**: Map containing metadata placed into the principal.
3. **`getAttribute("sub")`**: retrieves an attribute, may return `null` or a different type than expected.
4. **`getAuthorities()`**: collection of `GrantedAuthority` for Spring Security permission checks.

**Do not use `getAttributes().toString()` in logs**: it can contain username, email, organization, role, token IDs, or other sensitive information.

### Reading attributes directly

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class PrincipalAttributes {

    public static String requiredSubject(
            OAuth2AuthenticatedPrincipal principal) {
        Object raw = principal.getAttribute("sub");
        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException("Required subject is missing");
        }
        return subject;
    }
}
```

**Why not cast directly `(String) principal.getAttribute("sub")`?** Because the AS/adapter contract might return a missing field or wrong type; the application needs to **fail closed or raise a controlled contract error**, rather than assigning a default user.

## 6. `DefaultOAuth2AuthenticatedPrincipal` creates a principal from metadata

`DefaultOAuth2AuthenticatedPrincipal` is a useful implementation for **unit tests or introspector decorators**. It accepts an optional/explicit principal name along with `attributes` and `authorities`.

### Example creating a mock principal for unit tests

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Map<String, Object> attrs = Map.of(
        "sub", "ord_sub_7x9q",
        "aud", List.of("api://orders"),
        "scope", "orders:read",
        "tenant_id", "tenant-a");

OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_7x9q",
                attrs,
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

String name = principal.getName();                      // "ord_sub_7x9q"
Object subject = principal.getAttribute("sub");          // "ord_sub_7x9q"
Object audience = principal.getAttribute("aud");         // List<String>
boolean canRead = principal.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("SCOPE_orders:read"));
```

**This is a fixture**; `DefaultOAuth2AuthenticatedPrincipal` by itself **does not call AS and does not prove a token is valid**. In unit tests, we construct assumed trusted data to verify policy. In production, the principal must come from a verified introspector/authentication source.

### Use constructors with explicit names to avoid ambiguity

When creating a custom principal, you can pass `name` explicitly. Relying on a constructor that infers the name from attributes makes behavior depend on data/implementation; do not assume `username`, `sub`, and `getName()` always match. **Define the principal name contract for each token/grant type**.

## 7. What does `BearerTokenAuthentication` hold?

When an opaque Bearer token authenticates successfully in Spring Security Servlet, the default pipeline usually creates **`BearerTokenAuthentication`**.

```text
BearerTokenAuthentication
  principal:    OAuth2AuthenticatedPrincipal
  credentials:  thông tin bearer access token trong authentication object
  authorities:  các GrantedAuthority dùng kiểm quyền
  tokenAttributes: những attributes token được introspector giữ lại
  authenticated: true
```

`BearerTokenAuthentication#getTokenAttributes()` provides access to token metadata. However, **the raw bearer token may still reside inside authentication/credentials**, so do not log or serialize the entire `Authentication`.

### Reading authentication set by Spring

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication != null
        && authentication.isAuthenticated()
        && authentication.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p) {
    Object sub = p.getAttribute("sub");
    // Tiếp tục xác minh subject/tenant và quyền ở domain layer.
}
```

The snippet above is an **API learning fragment**, not a complete authorization implementation. In web applications, prefer injecting `Authentication` or `@AuthenticationPrincipal` at endpoints, limiting static context calls in business code. **`isAuthenticated()` does not mean every operation is permitted**.

### Do not confuse token attributes and HTTP request attributes

`principal.getAttributes()` is **identity/token** metadata inside the principal; `HttpServletRequest.getAttribute(...)` is data attached to the HTTP request and **may be populated by middleware**. Request attributes themselves **are not** claims verified by AS.

## 8. Distinguishing `principal.getName()`, `sub`, `username`, and `client_id`

Suppose introspection returns:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "username": "linh.nguyen",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| Value | What does it mean? | Should it be an authorization key? |
|---|---|---|
| `sub=ord_sub_7x9q` | Token subject per AS; e.g., pseudonym for orders-api. | **Possibly**, if stably bound by AS to tenant/audience and required by contract. |
| `username=linh.nguyen` | Login/display name, can change or be reused. | **Avoid** using as primary ownership key. |
| `client_id=orders-web` | OAuth Client ID. | Do not infer user identity from this field. |
| `principal.getName()` | Principal name chosen by implementation/converter. | Only use as identity key when explicitly stated by contract. |

### Grants without a human resource owner

With **Client Credentials Grant**, the token represents a **Client application/service**, and does not necessarily have a user `sub`. When business code requires `sub`, distinguish:

```text
user-delegated token:
    actor = end user
    client = orders-web

client-credentials token:
    actor = service/client
    user = không bắt buộc tồn tại
```

**Do not fabricate a username from `client_id`** and then audit-log that an employee performed the action. Machine-to-machine policies must authorize according to the corresponding service principal.

## 9. Are attributes authorities?

**No.** `getAttributes()` returns data; `getAuthorities()` returns permissions mapped through a trusted mechanism.

```text
Principal attributes:
  scope: "orders:read orders:write"
  sub: "ord_sub_7x9q"
  tenant_id: "tenant-a"

GrantedAuthority strings:
  SCOPE_orders:read
  SCOPE_orders:write

Authorization rules:
  GET /orders/**  -> hasAuthority("SCOPE_orders:read")
  POST /orders/** -> hasAuthority("SCOPE_orders:write")
```

Default Spring Security opaque token mapping usually creates `SCOPE_<scope>` authorities from introspection scope; configurations/versions may add other authorities/factors. **A `scope` field is not an array of admin roles** and does not automatically mean `ROLE_ADMIN`.

### Scope syntax in JSON and Java

Per **RFC 7662**, the `scope` field in the HTTP introspection response is **a space-separated string of values**:

```json
{
  "active": true,
  "scope": "orders:read orders:write"
}
```

When using `OAuth2AuthenticatedPrincipal`, the Java type of `scope` may have been **normalized** by the adapter into a collection, depending on implementation/version. **Do not write `((String) getAttribute("scope")).split(" ")` without checking the contract**. To check scopes in Spring Security, typically use the **`GrantedAuthority`** instances created by the introspector.

### Roles have separate provenance

If AS provides a `roles` extension, mapping it to `ROLE_*` requires a **separate policy**:

- Only read roles from authenticated introspection that RS is authorized to receive.
- Only accept an **allowlist** of defined roles; do not concatenate arbitrary Client-supplied values onto `ROLE_`.
- Check tenant/audience and distinguish roles of application A from application B.
- Do not take `X-Roles`, `roles` query parameters, or Client-declared request bodies to self-grant authorities.

**Do not force every claim into an authority**: `email`, `sub`, or `username` are identity metadata, not permissions equivalent to `orders:delete`.

## 10. Configuring Spring Security Resource Server for opaque tokens

For a Spring Boot Servlet API:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Example environment variables:

```text
OAUTH_INTROSPECTION_URI=https://auth.example.test/oauth2/introspect
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-rs
OAUTH_INTROSPECTION_CLIENT_SECRET=<managed-secret>
```

This is **RS's credential** to introspect at AS, not the bearer token that Clients send to the API. Do not commit real secrets to Git/logs; always protect the RS→AS connection with HTTPS and verify certificates.

### `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Applicability conditions:** the example is for a stateless API using Bearer headers; other endpoints need separate route rules. If the system uses browser cookies/sessions for authentication, **CSRF policy must be evaluated separately**; do not unconditionally disable CSRF. `SCOPE_orders:read` is still insufficient to prove permission for order 42.

### A custom introspector can add metadata policy

```java
OpaqueTokenIntrospector base =
        SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();
```

This is an **illustrative Spring Security 6.5+ fragment** with `uri/clientId/clientSecret` supplied by the application from configuration. If using an older version, consult the corresponding API; do not blindly mix multiple beans/filter chains without checking the actual context.

## 11. Reading attributes in a Controller with `@AuthenticationPrincipal`

A Controller can receive the principal placed in context by Spring Security:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/me/subject")
    public String subject(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object raw = principal.getAttribute("sub");
        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException("No trusted subject available");
        }
        return subject;
    }
}
```

This is an example of **learning how to retrieve an attribute**; production must consider the **endpoint's purpose and authorization** before returning `sub` externally. If `sub` is a user-global ID, including it in every API response can create cross-system linkability.

### Do not use `@RequestParam` as a trusted identity

```java
// SAI nếu dùng làm căn cứ cấp quyền:
@GetMapping("/orders")
String orders(@RequestParam String username) {
    return orderService.findAllForUsername(username).toString();
}
```

`username` comes from a caller-declared query parameter, **not a principal verified by AS**. If you want to find the caller's own orders, extract the subject from `@AuthenticationPrincipal` and look up the authorized mapping at the business layer.

### Do not return all attributes for convenience

```java
// KHÔNG KHUYẾN NGHỊ:
@GetMapping("/debug-principal")
Map<String, Object> all(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal p) {
    return p.getAttributes();
}
```

The snippet above can leak email/username, tenant, client ID, or internal metadata. Do not leave such debug endpoints in production. Build a response DTO **allowlisted by purpose and permission**.

## 12. Typed access: validate data types before use

`Map<String,Object>` does not guarantee compile-time types. One AS may return `aud` as a string while another returns a list; a Java introspector may also convert time values into `Instant`.

### `sub` and `tenant_id`

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public record ActorContext(String subject, String tenantId) {
    public static ActorContext from(OAuth2AuthenticatedPrincipal p) {
        Object subValue = p.getAttribute("sub");
        Object tenantValue = p.getAttribute("tenant_id");

        if (!(subValue instanceof String sub) || sub.isBlank()) {
            throw new IllegalStateException("Missing subject");
        }
        if (!(tenantValue instanceof String tenant) || tenant.isBlank()) {
            throw new IllegalStateException("Missing trusted tenant");
        }
        return new ActorContext(sub, tenant);
    }
}
```

**Limitation:** `tenant_id` is a contract-based extension, not present in every AS. If RS requires a tenant and AS does not provide it, there must be a **trusted identity/authorization service** to obtain the tenant or deny; do not take the tenant ID from a Client-set `X-Tenant-Id` header as proof.

### `aud` as String or Collection

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class AudienceAttributes {

    public static boolean contains(
            OAuth2AuthenticatedPrincipal principal, String audience) {
        Object value = principal.getAttribute("aud");
        return audience.equals(value)
                || (value instanceof Collection<?> values
                    && values.contains(audience));
    }
}
```

**Match `"api://orders"` exactly**; do not use substring matching like `contains("orders")`. If the attribute has a type/value outside the contract, **reject or raise a contract error**, do not parse by guessing.

### `exp` in HTTP differs from Java type

```text
Raw RFC 7662 response:
    exp = 2000000600   (Unix epoch seconds)

Java OAuth2AuthenticatedPrincipal:
    exp có thể là Instant, Number hoặc kiểu đã chuẩn hóa
    tùy introspector/version và contract
```

Do not write code casting `(Long) principal.getAttribute("exp")` without checking types. The contract must clarify: does AS guarantee `active` includes expiration, or must RS check additionally? If RS caches results, ensure **the cache expires no later than the token**.

## 13. Checking resource ownership using principal attributes

Example `GET /orders/42`: the token has `scope=orders:read` but the user does not own order 42. **Route-level authority is not enough**.

```text
Token A:
  active = true
  aud = api://orders
  scope = orders:read
  sub = ord_sub_7x9q
  tenant_id = tenant-a

Order 42:
  owner_subject = ord_sub_OTHER
  tenant_id = tenant-a

Result:
  DENY (sai owner), dù token active và scope đúng.
```

### Java policy for owner/tenant

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

record OrderRecord(
        String orderId,
        String tenantId,
        String ownerSubject) {
}

final class OrderAccessPolicy {
    boolean canRead(
            OAuth2AuthenticatedPrincipal principal,
            OrderRecord order) {
        Object sub = principal.getAttribute("sub");
        Object tenant = principal.getAttribute("tenant_id");

        return sub instanceof String subject
                && tenant instanceof String tenantId
                && !subject.isBlank()
                && !tenantId.isBlank()
                && tenantId.equals(order.tenantId())
                && subject.equals(order.ownerSubject());
    }
}
```

**This is only an object-level check.** The endpoint must have authentication, the right `aud`, and `SCOPE_orders:read` before using this policy; `OrderAccessPolicy` itself does not introspect tokens. For service accounts, another policy may rely on `client_id` and service permissions; do not assign a fake user by default.

### Why must tenant also be checked?

Two tenants may share the same `sub` format, or a subject alias may only be meaningful within one tenant. **Matching only `sub` while skipping tenant/issuer** easily leads to cross-tenant access if mappings are not properly namespaced.

## 14. Check audience before using attributes as identity

An introspection response may return `active:true` for a token issued to `payments-api`:

```json
{
  "active": true,
  "sub": "pay_sub_4n2m",
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

**Orders API must not accept this token**, even though `sub` is a valid string. Do not use a `sub` from a wrong-audience token to decide ownership.

### Introspector decorator

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);
        Object aud = p.getAttribute("aud");

        boolean valid = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> audiences
                    && audiences.contains(expectedAudience));

        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Token is not intended for this Resource Server");
        }
        return p;
    }
}
```

**Apply only when RS's audience is reliably configured**; do not take `expectedAudience` directly from a caller-declared header. The sample implementation supports String or Collection `aud`; production must validate schema/issuer/tenant, cache, and configure properly per application.

**This decorator must run before the principal is used for authorization**. Do not let an endpoint check `sub` and only later discover the token had the wrong audience.

## 15. Which attribute sources are trustworthy?

An attribute can share the same name yet come from **multiple sources**, with very different trust levels:

| Source of `sub`/`roles`/`tenant_id` | Trustworthy for authorization? | Conditions |
|---|---|---|
| **Authenticated AS introspection** | **Possibly**, within contract scope. | AS is trusted, RS is authorized to introspect; check active/aud/tenant/expiry. |
| JWT claims after decoder verification | **Possibly**, if token type/claims match policy. | Signature, issuer key, audience, exp/nbf, and trust boundary are valid. |
| `X-Verified-Subject` from gateway | **Only if** channel and gateway are authenticated. | Strip/overwrite ingress headers, mTLS/service identity, prevent backend bypass. |
| `X-User-Id` directly from Internet | **No**. | Caller can set it arbitrarily. |
| Query `?sub=...` or body `{"roles":["ADMIN"]}` | **No**. | Client-declared data. |
| Session data from a separate system | **Possibly**, if authenticated with session integrity. | Do not confuse cookie/session principal with OAuth token principal. |
| Cached introspection response | **Possibly within policy lifetime**. | Namespaced key, TTL/`exp`/no-store/revocation freshness. |

**Rule:** only place metadata **verified from a trusted source** into the principal used for authorization. Never take a Client's `sub` header and copy it straight into `SecurityContext`.

### When the Gateway introspects on behalf of the backend

If the Gateway verifies tokens and forwards an identity context to the backend:

```text
Client -> Gateway -> Backend

BAD:
  Client: X-Verified-Subject: admin
  Gateway: forwards header unchanged
  Backend: trusts "admin"

BETTER:
  Gateway: strips external identity headers
  Gateway: authenticates token via AS
  Gateway: creates trusted internal identity assertion/context
  Gateway -> Backend: authenticated secure channel
  Backend: verifies caller/context and checks local permissions
```

**Do not treat "on the internal network" as automatically equivalent to "authenticated"**. The backend must guard against direct call paths and metadata spoofing.

## 16. Principal attributes and privacy

Opaque tokens can reduce exposure of claims inside the credential string, but the introspection response and principal **can still contain PII**.

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

In this example, **username/email can still leak** when logging `principal.getAttributes()` or returning debug JSON. A minimal response can be designed:

```json
{
  "active": true,
  "sub": "ord_sub_7x9q",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

### Disclosure minimization level

- **Do not return `username`/email** to RSs that do not need direct identifying information.
- **Audience-scoped pseudonymous `sub`** can reduce cross-service user linkability.
- Do not attach the global internal user ID as `sub` for all parties without purpose.
- Do not return full principal attributes from Controllers/logs/API gateways.
- If user profiles are needed, use a **separately authorized API/profile service** instead of turning introspection into a PII-leaking service.

**Pseudonym does not equal anonymous:** parties with the mapping or combined data such as IP, behavior, and phone numbers can still identify the user. The goal here is **data minimization**, not claiming absolute anonymity.

## 17. Filtering and normalizing attributes with a decorator

An AS may return more metadata than RS needs. Spring Security lets you wrap `OpaqueTokenIntrospector` to enforce the contract and return a minimal principal to the rest of the application.

### Data-minimization decorator pattern

```java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class MinimizedPrincipalIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED = Set.of(
            "sub", "aud", "scope", "exp", "client_id", "tenant_id");

    private final OpaqueTokenIntrospector delegate;
    private final String audience;

    public MinimizedPrincipalIntrospector(
            OpaqueTokenIntrospector delegate, String audience) {
        this.delegate = delegate;
        this.audience = audience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate phải xác minh token tại AS đáng tin.
        OAuth2AuthenticatedPrincipal source = delegate.introspect(token);

        Object rawAudience = source.getAttribute("aud");
        boolean allowed = audience.equals(rawAudience)
                || (rawAudience instanceof Collection<?> values
                    && values.contains(audience));
        if (!allowed) {
            throw new BadOpaqueTokenException("Wrong token audience");
        }

        Object rawSub = source.getAttribute("sub");
        if (!(rawSub instanceof String subject) || subject.isBlank()) {
            throw new BadOpaqueTokenException("Missing required subject");
        }

        Map<String, Object> minimal = new LinkedHashMap<>();
        for (String key : ALLOWED) {
            if (source.getAttributes().containsKey(key)) {
                minimal.put(key, source.getAttributes().get(key));
            }
        }

        // Authorities vẫn được lấy từ introspector tin cậy.
        return new DefaultOAuth2AuthenticatedPrincipal(
                subject, minimal, source.getAuthorities());
    }
}
```

**Constraints of the example:** intended for **user-bound tokens** with a trusted `sub` and a fixed audience. With `client_credentials`, the application may need a different service principal. The code above **does not itself check revocation, token binding, exp/nbf, client authentication, or tenant isolation** beyond what the delegate/AS and other configuration already perform.

### Why not strip `aud` or `scope` arbitrarily?

Some middleware/authorization components need metadata to enforce policy. If you strip all fields and the API stops checking audience/tenant, "reducing PII" can **weaken security**. Only remove purposeless fields, keeping the exact data needed for remaining checks to run.

### Why not replace the name with username?

`new DefaultOAuth2AuthenticatedPrincipal(username, ...)` can cause business code, audits, and logs to use username as the identity key. When a pseudonymous `sub` is available, prefer the principal name matching the **subject alias** contract; do not expose username or turn it into a stable key unnecessarily.

## 18. Adding authorities from attributes: requires strict policy

An API may need to map an AS-verified extension role to a Spring authority. **Seeing a `roles` attribute does not mean blindly adding every `ROLE_*`**.

### Allowlist mapping example

```java
import java.util.Collection;
import java.util.HashSet;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class TrustedRoleMapping {

    private static final Set<String> ALLOWED = Set.of(
            "orders_viewer", "orders_editor");

    public static Set<GrantedAuthority> map(
            OAuth2AuthenticatedPrincipal principal) {

        Set<GrantedAuthority> authorities =
                new HashSet<>(principal.getAuthorities());
        Object raw = principal.getAttribute("roles");

        if (raw instanceof Collection<?> roles) {
            for (Object value : roles) {
                if (value instanceof String role && ALLOWED.contains(role)) {
                    switch (role) {
                        case "orders_viewer" ->
                                authorities.add(new SimpleGrantedAuthority(
                                        "ROLE_ORDERS_VIEWER"));
                        case "orders_editor" ->
                                authorities.add(new SimpleGrantedAuthority(
                                        "ROLE_ORDERS_EDITOR"));
                        default -> { }
                    }
                }
            }
        }
        return authorities;
    }
}
```

**Only call this mapping on an `OAuth2AuthenticatedPrincipal` that came from a trusted introspector**, and only when AS has a `roles` contract matching the target subject, audience, and tenant. If a public API also accepts `roles` from JSON requests, **never mix them** with AS roles. The example only creates `GrantedAuthority` instances, **it does not install a converter/filter** into the Spring context automatically; check the actual pipeline when integrating.

### Tenant-scoped roles

If `orders_editor` applies only within `tenant-a`, a global authority `ROLE_ORDERS_EDITOR` can cause cross-tenant bugs. Bind the tenant in domain authorization, or use tenant-scoped authorities per policy. **An authority without tenant context is usually not enough to allow modifying all data**.

## 19. How do expiration, revocation, and caching affect attributes?

An `OAuth2AuthenticatedPrincipal` may hold metadata **accurate at introspection time**, but token state can change over time.

```text
T0: AS phát token A, exp=T0+600
T1: RS introspect A -> active=true, sub=ord_sub_7x9q, scope=orders:read
T2: RS cache principal/metadata trong TTL được phép
T3: AS revoke A
T4: Một RS node có thể còn cache active cho đến TTL/invalidation
T5: RS kiểm lại AS -> active=false; authentication thất bại
```

**Cached principal attributes are not themselves proof the token is still active**. If RS stores metadata longer than `exp` or the revocation SLA, expired/revoked tokens may continue to be accepted.

### A conceptual TTL policy

```text
remaining_token_lifetime = max(0, exp - now)
allowed_positive_cache_ttl = min(
    local_configured_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if introspection_HTTP_response_says_no_store:
    do_not_cache()
```

`AS_permitted_ttl` and `revocation_freshness_budget` are **policy/contract limits**, not mandatory JSON fields in RFC 7662. When `exp` is missing or status guarantees are absent, a finite, cautious policy is required—potentially **no caching**.

### Cache keys and audience

Do not cache a principal by raw token and then **reuse `orders-api` permissions at `payments-api`**. The cache must bind **issuer/AS, tenant, resource audience, token identity or safe lookup tag, and introspection caller permissions** per architecture. Do not use the raw bearer token as a log/metrics label.

### When AS loses connectivity

If the cache is still valid **per approved policy**, RS can use it. If TTL has expired or `Cache-Control: no-store` is present, **do not use `lastKnownPrincipal` to let requests through**. **Fail closed** when the token cannot be verified.

## 20. Introspection errors and invalid attributes

| Situation | What RS knows | Safe outcome |
|---|---|---|
| `active:false` | Token is inactive/unknown/RS is not permitted to know. | Do not create an authenticated principal. |
| `active:true` but missing `sub`, RS requires user subject. | Insufficient identity metadata per contract. | Do not grant access to user-bound operations; contract error or deny. |
| `active:true` but wrong `aud`. | Token intended for a different RS. | Reject via introspector decorator/authorization. |
| `scope` lacks required permission for route. | Token authenticated but insufficient scope. | Usually 403, no side effects. |
| `tenant_id` wrong/absent. | Does not prove membership in expected tenant. | Deny object/domain authorization. |
| `exp` past expiration. | Token is no longer valid per policy. | Reject, even if AS record still exists. |
| AS timeout/HTTP 5xx. | No trustworthy active decision. | Fail closed if no valid cache exists. |
| HTTP 200 but JSON `active` is a string. | Response violates RFC schema. | Do not coerce to Boolean and create a principal. |
| `cnf` has DPoP/mTLS binding, request lacks proof. | Binding metadata present but possession unproved. | If route requires sender-binding, reject; do not downgrade. |

**Exact HTTP 401/403/503 status codes depend on Spring Security's entry point/exception handling/version**, and cannot be inferred from `principal.getAttributes()` alone. Separate **invalid token** from **AS outage** in telemetry so infrastructure failures are not masked.

### Authentication does not mean authorization

Even when `Authentication#isAuthenticated()` is `true`, the application can still return 403 for missing scope or object ownership. Do not turn an unauthorized request into an "anonymous user" and continue the API with default data.

## 21. Unit testing attributes and authorities

Unit tests can build a **fake `OAuth2AuthenticatedPrincipal`** to test attribute-handling code. They **do not call AS and do not verify a real token**.

### Testing typed subject and audience

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

class PrincipalAttributesTest {

    @Test
    void readsSubjectAndAudience() {
        OAuth2AuthenticatedPrincipal p =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "ord_sub_7x9q",
                    Map.of(
                        "sub", "ord_sub_7x9q",
                        "aud", List.of("api://orders"),
                        "tenant_id", "tenant-a"),
                    List.of());

        assertEquals("ord_sub_7x9q", p.getName());
        assertEquals("ord_sub_7x9q", PrincipalAttributes.requiredSubject(p));
        assertTrue(AudienceAttributes.contains(p, "api://orders"));
        assertFalse(AudienceAttributes.contains(p, "api://payments"));
    }

    @Test
    void missingSubjectIsNotAccepted() {
        OAuth2AuthenticatedPrincipal p =
                new DefaultOAuth2AuthenticatedPrincipal(
                    "unknown",
                    Map.of("aud", List.of("api://orders")),
                    List.of());

        assertThrows(IllegalStateException.class,
                () -> PrincipalAttributes.requiredSubject(p));
    }
}
```

**The test uses the helpers defined in sections 5 and 12**, and verifies the application's contract; do not equate `getName()` having a value with having a trusted `sub`. Missing user-bound subjects must be handled explicitly, without falling back to a Client-declared `username`.

### Testing object ownership

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

class OrderAccessPolicyTest {
    @Test
    void rejectsAnOrderOwnedByAnotherSubject() {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_7x9q",
                Map.of("sub", "ord_sub_7x9q", "tenant_id", "tenant-a"),
                List.of());

        var policy = new OrderAccessPolicy();

        assertTrue(policy.canRead(
                principal, new OrderRecord("order-42", "tenant-a", "ord_sub_7x9q")));
        assertFalse(policy.canRead(
                principal, new OrderRecord("order-99", "tenant-a", "ord_sub_other")));
        assertFalse(policy.canRead(
                principal, new OrderRecord("order-42", "tenant-b", "ord_sub_7x9q")));
    }
}
```

**The unit tests above do not check scope/AS state**; those belong in authentication/filter integration tests. If multi-tenancy is required, test both issuer/tenant namespaces and permissions when resource ownership changes between two requests.

## 22. Integration testing Spring Security principal with MockMvc

In Spring Security Test, `SecurityMockMvcRequestPostProcessors.opaqueToken()` can **create a mock opaque-token Authentication** for unit/MockMvc authorization tests. It **does not call the real introspection endpoint**; therefore, use it to test Controller/authorization, not to conclude AS HTTP introspection configuration is right.

### MockMvc example with opaqueToken test postprocessor

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersAuthorizationIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void principalAttributesAreAvailableForProtectedRoute() throws Exception {
        mvc.perform(get("/orders/42").with(opaqueToken()
                .attributes(attrs -> {
                    attrs.put("sub", "ord_sub_7x9q");
                    attrs.put("tenant_id", "tenant-a");
                    attrs.put("aud", java.util.List.of("api://orders"));
                })
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**Conditions of the example:** the test application must have endpoint `GET /orders/42` and a test fixture for order 42 belonging to `ord_sub_7x9q` in `tenant-a`; routes/policies must be consistent. `import static` must use valid Java syntax like the import line right at the start of the example.

Add the `spring-security-test` dependency and a compatible Spring Boot test starter. **The MockMvc postprocessor bypasses real introspection**; separate tests with a fake HTTP AS are required for `active:true/false`, malformed JSON, timeouts, RS→AS auth, and revoked tokens.

### Do not check only HTTP 200

If `POST /orders` lacks scope, test not only `403` but also verify **no new order or event was published**. For wrong tenant/subject tokens, verify the response does not leak someone else's data. Use fake test tokens; **do not use production bearer tokens in tests/logs**.

## 23. Principal attributes test matrix

| ID | Scenario | Expectation |
|---|---|---|
| **P01** | AS returns `active:true` and valid `sub`. | Introspector creates principal with subject per contract. |
| **P02** | AS returns `active:false`. | Does not create an authenticated principal. |
| **P03** | AS HTTP 200 but `active` is string `"true"`. | Does not coerce type and grant permissions. |
| **P04** | `username` present but `sub` missing, API requires user subject. | Does not treat username as equivalent to principal key. |
| **P05** | Client Credentials Grant, no user subject. | API distinguishes service principal from user-bound policy. |
| **P06** | `scope="orders:read orders:write"`. | Authorities `SCOPE_orders:read`/`SCOPE_orders:write` per mapping. |
| **P07** | `scope` lacks `orders:write`, calling POST. | Authorization denies, creates no side effects. |
| **P08** | `aud=api://payments` at orders-api. | Rejects despite `active:true`. |
| **P09** | `aud` returned as String and List per AS contract. | Validator handles both forms properly, no substring matching. |
| **P10** | `tenant_id` missing or wrong. | Cannot access another tenant's orders. |
| **P11** | Right tenant/scope but wrong owner subject. | Object authorization denies. |
| **P12** | `exp` at expiration boundary. | Does not allow expired tokens or stale cache use. |
| **P13** | Token revoked between requests. | Meets revocation SLA per cache/invalidation. |
| **P14** | AS timeout/HTTP 5xx, no valid cache. | Fail closed, does not return a fake principal. |
| **P15** | AS `Cache-Control: no-store`. | Cache does not store response against policy. |
| **P16** | Introspection metadata has unnecessary email/username. | Data minimization, do not log or return full attributes. |
| **P17** | AS returns `roles=["admin"]` for wrong audience/tenant. | Do not auto-grant `ROLE_ADMIN`; check allowlist/trust. |
| **P18** | Client sends header `X-Verified-Subject=admin`. | Backend does not trust without gateway trust boundary. |
| **P19** | Same raw token across two different audiences. | Do not use cached principal of RS A to grant permissions at B. |
| **P20** | DPoP/mTLS-bound token missing proof. | Sender-bound RS rejects despite active introspection. |
| **P21** | MockMvc `opaqueToken()` test passes. | Do not claim real HTTP introspection has been tested. |
| **P22** | Attribute of wrong type, e.g., numeric `sub`. | Type validation rejects, no fallback. |
| **P23** | `getName()` differs from `sub`. | Business code relies on specific subject contract, not confusing name. |
| **P24** | Logs print entire `Authentication`/`principal.attributes`. | Detects metadata leak and fixes redaction. |

### How to organize tests

1. **Unit tests:** `DefaultOAuth2AuthenticatedPrincipal` and helpers reading subject/audience/tenant; no network needed.
2. **Authorization tests:** Spring Security Test `opaqueToken()`, testing scopes and resource ownership.
3. **Integration tests:** HTTP mock AS returning introspection `active:true/false`, AS auth errors, exp/nbf, and malformed schemas.
4. **Fault injection:** timeout, stale cache, revocation, and cross-audience; verify side effects are blocked.
5. **Privacy tests:** verify logs/metrics/responses contain no raw tokens, usernames, or unauthorized profile metadata.

**Do not use self-constructed test principals to prove RS properly authenticated real tokens.** The trust order is HTTP→Filter→Introspector→Principal→Authorization.

## 24. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `principal.getAttributes()` is data embedded inside the opaque token string. | Confuses authentication provenance and privacy. | Attributes come from introspection/trusted source after verification. |
| Using default `principal.getName()` as a real username. | Wrong identity mapping, audits, and ACLs. | Define contract for `sub`, username, and principal name. |
| Using `client_id` as user ID across all grants. | Misattributes Client actions to a human user. | Separate service principals and user-delegated tokens. |
| Turning any `roles` field into `ROLE_ADMIN`. | Privilege escalation. | Allowlist roles and check AS/audience/tenant. |
| Using `scope.contains("read")` to check permissions. | Substring match picks up wrong scope. | Use exact `SCOPE_orders:read` authority. |
| Having `scope` allows reading every order. | BOLA/IDOR. | Object ownership/tenant authorization. |
| Checking only `active:true` and skipping audience. | Token from another API gets misused. | Exact audience validation. |
| Copying `X-User-Id` into principal without gateway trust. | Identity spoofing. | Strip headers, enforce internal authentication/integrity. |
| Casting every Java `exp` to `Long`. | Runtime error or misread expiration. | Check type contract; understand epoch seconds vs `Instant`. |
| Missing `sub` falls back to "anonymous" yet allows request. | Fail open in user-bound authorization. | Deny when mandatory subject is absent. |
| Logging `principal.getAttributes()` for debugging. | Leaks username/email/audience/scope. | Redaction and data minimization. |
| Using raw bearer token as correlation ID. | Credential leak and linkability. | Random request ID, separate audit reference. |
| Caching `active:true` principal past `exp`. | Expired/revoked token retains permissions. | TTL, invalidation, `no-store` per policy. |
| AS timeout falls back to TTL-expired cached principal. | Authentication based on stale evidence. | Fail closed. |
| Seeing `cnf` and assuming DPoP/mTLS was checked. | Sender binding bypass. | Per-request proof/certificate verification. |
| Using `opaqueToken()` test postprocessor and claiming AS integration works. | Misses HTTP/credential/protocol errors. | Separate HTTP mock AS integration tests. |

## 25. Checklist and review questions

Before deploying an API using opaque token principals:

1. **Identify trusted AS/issuer** and introspection endpoint over HTTPS with RS's own credentials.
2. **Only create principals after valid introspection**, never using Client-declared claims/headers.
3. **Have a clear contract for `sub`, `client_id`, `username`, and `getName()`**, distinguishing user tokens from client credentials.
4. **Know RFC 7662 fields are optional**; if the API requires `sub`/`aud`/tenant, missing fields must be handled safely.
5. **Validate attribute types**: string/collection/epoch, do not cast by guesswork.
6. **Use authorities for scopes**, do not auto-grant `ROLE_*` from arbitrary JSON fields.
7. **Check audience/issuer/tenant** before using metadata as an authorization basis.
8. **Check object ownership** with verified subject/tenant; do not use query username as user principal.
9. **Preserve privacy**: minimize `username`/email, use pseudonyms where appropriate, do not log full `Authentication`.
10. **If customizing introspector or principal converter**, preserve trust boundaries and metadata required for authorization.
11. **Cache per contract**, TTL not exceeding `exp`/revocation budget; AS errors must not become authenticated success.
12. **If tokens are sender-constrained**, RS must validate DPoP/mTLS proof, not just trust `cnf`.
13. **Test separately** unit principals, MockMvc authorization, HTTP introspection, timeouts/revocation, and side effects.
14. **Verify behavior per Spring Security version**, especially claim type normalization and authorities/factors.

### Self-check questions

**1. Is `getAttributes()` the same as `getAuthorities()`?**  
No. Attributes are name–value metadata; authorities are mapped/trusted permissions for Spring Security to enforce authorization.

**2. Is `sub` always a username or email?**  
No. `sub` is the subject identifier per AS, which may be an RS/audience-scoped pseudonym. `username` is optional and should not be a stable identity key when it can change.

**3. Why shouldn't `principal.getName()` always be used as owner ID?**  
Because principal name depends on implementation/converter and may not match `sub`. Object permissions must rely on the contract-confirmed subject/tenant.

**4. What type does `scope` have in introspection JSON?**  
RFC 7662 defines a space-separated string of scopes. Java adapters may normalize the type; to check permissions, Spring Security should use `SCOPE_*` authorities.

**5. If AS returns `active:true` and `aud=api://payments`, what should orders-api do?**  
Reject the token due to wrong audience. Do not read `sub` and process orders simply because the token is active.

**6. Why not log `getAttributes()`?**  
The map may contain username, email, tenant, scope, and token identifiers; logging creates extra copies of sensitive data. Use request IDs and fields redacted by purpose.

**7. Does a principal keep permissions forever when AS revokes the token?**  
No. If a cache retains active metadata, state can become stale; RS must respect TTL, `exp`, invalidation, and revocation SLAs.

**8. When mocking `opaqueToken()` in MockMvc, is real AS introspection called?**  
No. The test postprocessor constructs a fake authentication for authorization tests; separate integration tests are needed for HTTP AS and parsers.

**Core takeaway:** **Principal attributes are metadata placed into Spring Security after token authentication, not Client-declared permissions.** For opaque tokens, the metadata source is usually **AS introspection**. `OAuth2AuthenticatedPrincipal` provides `getName()`, `getAttributes()`, `getAttribute(...)`, and `getAuthorities()`, yet **metadata ≠ authority ≠ business permission**. A secure API must **verify subject, audience, scope, tenant, object ownership, expiration, revocation, privacy, and sender binding** under a trusted contract.

### References

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security API — OAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html)
- [Spring Security API — DefaultOAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html)
- [Spring Security API — BearerTokenAuthentication](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security Test — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
