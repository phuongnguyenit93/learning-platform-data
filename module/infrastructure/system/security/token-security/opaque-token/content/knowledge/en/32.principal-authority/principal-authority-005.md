# The SCOPE_ Prefix

A Resource Server written in **Spring Boot** receives an **opaque access token** and calls the **Authorization Server (AS)** to introspect the token. AS returns scopes:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

However, when configuring Spring Security, the developer writes:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

Why not check `orders.read` directly? **Where is `SCOPE_` added?** Is it a field in the OAuth access token? Is it like `ROLE_ADMIN`? What happens when `scope` has the wrong data type, is missing, or when a user has a valid scope yet is accessing another tenant's data?

This is the focus of the lesson **"The SCOPE_ Prefix"** in the **Principals and Authorities** chapter, within module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The lesson focuses on how Spring Security turns a **verified scope from OAuth 2.0 Token Introspection (RFC 7662)** into a **`GrantedAuthority`**, and then uses that authority in authorization rules. From there, it expands to audience checks, expiration, revocation, caching, principals, method security, role mapping, multi-tenancy, and authorization bugs in real systems.

**Example scope:** Spring Boot **3.x**, Spring Security **6.x**, Java **17+**, Servlet/Spring MVC unless stated otherwise. Extension point details may vary across versions; verify against the APIs in use before production deployment. Sample JSON, tokens, accounts, and domains are **synthetic academic examples**, not real credentials.

> **Short conclusion:** `SCOPE_` is a **Spring Security `GrantedAuthority` naming convention**, not a mandatory part of the OAuth scope string. When introspection returns `scope: "orders.read"`, default configuration typically maps it to authority `SCOPE_orders.read`. **`SCOPE_orders.read` is only meaningful after the token has been verified valid**, and still does not replace audience checks, object/tenant permissions, or sender constraints.

## 1. Placing scope, principal, and authority in their right places

In OAuth 2.0:

- **Scope** expresses the **delegated permission scope** granted to an access token, e.g., `orders.read`.
- **Principal** is the authenticated identity representation used by the application, e.g., subject `user-42` or a client identity in a machine-to-machine flow.
- **Authority** is a permission value used by **Spring Security** in access decisions.
- **Authentication** is the object representing the authentication result and authority set in Spring Security.
- **Resource Server** receives the token, verifies it, and decides whether an API access request is allowed to proceed.
- **Authorization Server** issues/maintains token state; with opaque tokens, AS usually provides metadata via **introspection**.

### 1.1. A practical example

Suppose the Orders API has these operations:

| Operation | Required OAuth scope | Spring Security authority typically checked |
| --- | --- | --- |
| View an order | `orders.read` | `SCOPE_orders.read` |
| Create an order | `orders.write` | `SCOPE_orders.write` |
| Delete an order | `orders.delete` | `SCOPE_orders.delete` |
| Read profile | `profile.read` | `SCOPE_profile.read` |
| Public health check | No token required | No authority required |

**Do not assume every principal with `orders.read` can read all orders in the system**. Token scope identifies the API operation category; permission on a specific order still requires checking **owner, tenant, organization membership, ACL, or business policy**.

### 1.2. Why does Spring add a prefix?

In `Authentication.getAuthorities()`, Spring may hold multiple kinds of permission information:

```text
SCOPE_orders.read
SCOPE_orders.write
ROLE_SUPPORT
PERM_ORDER_APPROVE
TENANT_ADMIN
```

The prefix helps:

1. **Keep namespaces clear:** `SCOPE_orders.read` is an OAuth scope, distinct from `ROLE_SUPPORT`.
2. **Avoid name collisions:** if a role and a scope are both named `admin`, they are not automatically treated as identical.
3. **Write explicit policies:** does the endpoint require an OAuth scope or a business role?
4. **Simplify auditing:** see whether an authority came from a scope or an approved domain permission mapping.

The prefix **is not a cryptographic security boundary**: a custom introspector can construct arbitrary authorities. Security comes from **verified metadata sources and controlled mapping rules**, not merely from a string starting with `SCOPE_`.

## 2. Flow from opaque access token to `SCOPE_` authority

The first step is authenticating the token, not prepending a prefix.

```mermaid
sequenceDiagram
    autonumber
    participant CL as OAuth Client / BFF
    participant BF as BearerTokenAuthenticationFilter
    participant INT as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AUTH as Spring Authorization
    participant D as Orders Domain Policy

    CL->>BF: GET /api/orders/ord-123<br/>Authorization: Bearer T
    BF->>INT: introspect(T)
    INT->>AS: POST /introspect (RFC 7662)<br/>token=T, RS caller authentication
    AS-->>INT: active=true, scope=orders.read,<br/>aud=Orders, sub=user-42
    INT->>INT: Validate token and normalize metadata
    INT->>BF: OAuth2AuthenticatedPrincipal<br/>with SCOPE_orders.read
    BF->>AUTH: Authentication + GrantedAuthority
    AUTH->>AUTH: hasAuthority("SCOPE_orders.read")
    AUTH->>D: Check requested order/tenant/owner
    D-->>CL: Allowed response or denial
```

### 2.1. Steps to distinguish

1. Client presents an **opaque Bearer access token** in the request.
2. `BearerTokenResolver` extracts the token string; `BearerTokenAuthenticationFilter` initiates authentication.
3. `OpaqueTokenIntrospector` contacts AS over a trusted endpoint, usually per **RFC 7662**.
4. AS decides whether the token is **`active`** and returns appropriate metadata to RS.
5. Spring Security creates the authenticated principal and maps scopes to `GrantedAuthority` with prefix `SCOPE_` under standard default configuration.
6. `SecurityFilterChain`/method security checks the required authority.
7. The application checks object/tenant policy before returning data or executing the transaction.

**Important:** Step 5 **is only valid if steps 2–4 were performed properly**. Never take an unverified `scope` claim or self-declared header and turn it into `SCOPE_admin`.

## 3. OAuth scope and Spring Security authority are two separate layers

**RFC 6749** defines scope as a list of **space-delimited strings**. **RFC 7662** may return scope in the introspection response.

For example:

```json
{
  "active": true,
  "scope": "orders.read orders.write profile.read"
}
```

This is **one string containing three scope tokens**. When mapped in the standard way:

| OAuth scope token | Authority in Spring Security |
| --- | --- |
| `orders.read` | `SCOPE_orders.read` |
| `orders.write` | `SCOPE_orders.write` |
| `profile.read` | `SCOPE_profile.read` |

### 3.1. What must NOT be altered automatically

Spring Security **should not**:

- Turn `orders.readall` into `SCOPE_orders.read`.
- Turn `orders.read` into `ROLE_ORDERS_READ` unless policy specifies it.
- Infer that `orders.write` includes `orders.read`.
- Infer that `admin` means all permissions.
- Add `SCOPE_*` when AS did not provide that scope.
- Add the `SCOPE_` prefix into the **scope value requested from AS**.

### 3.2. Prefix is a convention, not part of the token

If AS returns:

```json
{
  "scope": "orders.read"
}
```

then the OAuth scope is **`orders.read`**, not `SCOPE_orders.read`.

In a token request, the client also normally sends:

```http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHORIZED_CLIENT_CREDENTIALS>

grant_type=client_credentials&scope=orders.read
```

Do not send `scope=SCOPE_orders.read` just because Spring checks authority `SCOPE_orders.read`, unless **AS genuinely defines** an OAuth scope by that name (a different contract).

### 3.3. Case sensitivity and exact matching

Per OAuth, scope strings are **case-sensitive**. For example:

```text
orders.read
Orders.Read
orders.READ
orders.readall
orders.read:all
```

are distinct scope strings, unless AS and the application have a separate normalization contract.

In Spring Security:

```java
.hasAuthority("SCOPE_orders.read")
```

checks that **exact** authority. Do not use `contains("orders.read")` to check permission sets because it would falsely match `orders.readall`.

## 4. What are `Authentication`, `Principal`, and `GrantedAuthority`?

A request authenticated by Spring Security may have:

```text
Authentication
  principal = OAuth2AuthenticatedPrincipal(...)
  authenticated = true
  authorities = [
    SCOPE_orders.read,
    SCOPE_orders.write
  ]
```

### 4.1. `Authentication`

`org.springframework.security.core.Authentication` is the standard contract:

- `getPrincipal()` returns the authenticated principal or caller representation.
- `getName()` returns the identifier name per Authentication's strategy.
- `getAuthorities()` returns the collection of `GrantedAuthority`.
- `isAuthenticated()` indicates whether the system authenticated it.

**`isAuthenticated()==true` does not mean the caller has enough permissions for every endpoint.** An active token without scopes can still produce an authenticated `Authentication` per profile, while a route requiring `SCOPE_orders.read` must reject it.

### 4.2. `OAuth2AuthenticatedPrincipal`

In an opaque-token flow, the principal can be an `OAuth2AuthenticatedPrincipal` containing:

```json
{
  "sub": "user-42",
  "client_id": "dashboard-web",
  "scope": "orders.read orders.write",
  "aud": "https://api.orders.example"
}
```

This is a representation of **introspected metadata**, not a JSON object to return straight to the frontend.

### 4.3. `GrantedAuthority`

`GrantedAuthority` is a simple interface for permissions used by Spring Security. A common implementation:

```java
new SimpleGrantedAuthority("SCOPE_orders.read")
```

The authority value is a **permission string mapped by the application/adapter**. Spring Security compares that authority against policy, without knowing the business meaning of `orders.read` unless explicit rules exist.

### 4.4. Example reading authorities in a Controller

```java
package example.orders;

import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    Map<String, Object> me(Authentication authentication) {
        return Map.of(
            "authenticated", authentication.isAuthenticated(),
            "principalName", authentication.getName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()
        );
    }
}
```

This example is for learning purposes only and assumes the request passed route policy. **Production should not expose full introspection attributes, raw tokens, or PII just for debugging**.

## 5. How does `SCOPE_` differ from `ROLE_`?

This is a very common source of bugs.

| Concept | Example | Meaning provenance |
| --- | --- | --- |
| **OAuth scope** | `orders.read` | Issued by AS and confirmed in token metadata |
| **Spring scope authority** | `SCOPE_orders.read` | Scope → authority mapping of Spring Resource Server |
| **Spring role authority** | `ROLE_ADMIN` | Application/identity policy assigning roles |
| **Business permission** | `PERM_ORDER_APPROVE` | Domain/authorization service granting business permissions |

### 5.1. `hasAuthority(...)` checks the exact authority name

```java
.hasAuthority("SCOPE_orders.read")
```

It checks whether `Authentication.getAuthorities()` contains an element named **`SCOPE_orders.read`**.

### 5.2. `hasRole(...)` typically adds the `ROLE_` prefix

Under standard Spring Security configuration:

```java
.hasRole("ADMIN")
```

is equivalent to requiring an authority **`ROLE_ADMIN`**, not `SCOPE_ADMIN`.

**Wrong for standard scopes:**

```java
// SAI nếu bạn muốn scope "orders.read".
.hasRole("orders.read")
```

This rule searches for an authority like `ROLE_orders.read` under standard role-prefix config, not `SCOPE_orders.read`.

**Right:**

```java
.hasAuthority("SCOPE_orders.read")
```

### 5.3. Do not use `hasRole("SCOPE_orders.read")`

```java
// SAI theo cấu hình role-prefix thông thường:
.hasRole("SCOPE_orders.read")
```

That is a role requirement, not a scope requirement, and the `ROLE_` prefix still gets applied per role semantics.

**Version/config note:** Spring allows customizing the default role prefix in certain places. Examples here rely on the **default `ROLE_`**. Customizing the role prefix does not automatically alter how Spring Resource Server maps OAuth scopes to `SCOPE_`.

### 5.4. Roles do not replace scopes automatically

`ROLE_ADMIN` can be an internal application role. Yet a token for the Billing API must still not call the Orders API solely because of an admin role if the token has a different `aud`. That is **confused deputy / audience isolation**.

A policy can require **both** role and scope:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.delete') " +
    "and hasAuthority('ROLE_ORDER_ADMIN')"
)
```

Apply only when the role is issued from a trusted source and checked in the right context. Do not automatically turn any token with `scope=admin` into `ROLE_ADMIN`.

## 6. Why do opaque tokens still have `SCOPE_` authorities?

An opaque token does not self-contain JSON claims for RS to decode. However, **AS introspection** can return metadata including `scope`.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_TOKEN&token_type_hint=access_token
```

AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Spring Security uses the configured introspector to **verify** and **normalize principal metadata**. Mapping scopes to authorities is a **Spring Security feature after introspection**, requiring no knowledge by RS of the internal format of the token string.

### 6.1. HTTP 200 does not mean the token is active

AS may also return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

This is a successful introspection response **concluding the token is inactive**. Do not create a principal or `SCOPE_*` authority and permit the request just because the HTTP status is 200.

### 6.2. Scopes must not be inferred from the OAuth Client

RS must not take a list of scopes registered for a client from config and apply them to every access token of that client. AS may grant a **narrower set of scopes** than the client is allowed to request, or revoke individual tokens.

**API usage permissions must rely on the specific verified token**, not on "this client usually has orders.write permission."

### 6.3. Distinguish the introspection caller from the token client

In Spring Boot configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

`client-id=orders-resource-server` is the **RS's identifier when calling AS**, whereas the introspection response may return `client_id=dashboard` for the OAuth client that requested the token.

**These two fields do not need to match**. An introspection caller being allowed to query a token does not mean it owns the token's OAuth scopes.

## 7. Spring Boot example: checking `SCOPE_` per route

### 7.1. Dependencies

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
```

`spring-boot-starter-oauth2-resource-server` supports Spring Security Resource Server; with opaque tokens, proper introspection configuration is required.

### 7.2. `application.yml`

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Do not commit real secrets into the repository; use authorized vault/environment injection. `introspection-uri` must be a trusted AS endpoint, never accepting a URL from user requests.

### 7.3. `SecurityFilterChain` with scope authorities

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
@EnableMethodSecurity
public class OrdersApiSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        http
            // Chỉ minh họa API stateless dùng Bearer token.
            // App dựa vào browser cookie cần đánh giá CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()

                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")

                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")

                .requestMatchers(HttpMethod.DELETE, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.delete")

                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

**How to read it:**

- `GET /api/orders/**` only passes the route layer if Authentication has `SCOPE_orders.read`.
- `POST /api/orders/**` requires `SCOPE_orders.write`.
- `DELETE /api/orders/**` requires `SCOPE_orders.delete`.
- Other routes are blocked by default via `denyAll`.
- Authentication must come from the configured **opaque-token introspection**.
- The domain must still check order owner/tenant/ACL.

### 7.4. Do not confuse HTTP methods

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders.write")
```

**`orders.write` does not automatically include `orders.read`**, and `orders.read` does not allow POST. If business logic defines write-scope as permitting reads, express that explicitly with a controlled policy and concrete tests, not substring checks.

### 7.5. `authenticated()` can be too broad

Wrong for sensitive APIs:

```java
// Token active là đủ, không có scope gate.
.requestMatchers("/api/orders/**").authenticated()
```

An active token with only `profile.read` can pass this URL-level gate if the domain layer also forgets to check. Require the exact scope where appropriate.

**Not every endpoint must have a scope**, but when scope is part of the authorization contract, enforce it explicitly.

## 8. Method-level security with `@PreAuthorize`

URL rules are the first step. Service methods can be protected with `@PreAuthorize` when `@EnableMethodSecurity` is enabled.

```java
package example.orders.application;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderAcl.canRead(authentication, #orderId)"
    )
    public OrderView findOne(String orderId) {
        return repository.loadView(orderId);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.write') " +
        "and @orderAcl.canCreate(authentication, #command)"
    )
    public OrderView create(CreateOrderCommand command) {
        return repository.create(command);
    }
}
```

Here `OrderRepository`, `OrderView`, `CreateOrderCommand`, and bean `orderAcl` are **domain components that you implement yourself**; they are not built-in Spring Security classes.

### 8.1. Why is `@orderAcl.canRead` also needed?

`SCOPE_orders.read` only confirms the API operation type granted to the token. To read `ord-123`, the application needs to verify:

- Which subject/client is calling?
- Which tenant does the order belong to?
- Is the user the owner, a member, an authorized support agent, or a delegated service?
- Are the user's permissions still valid after the token was issued?
- Are there state/data classification constraints or approval workflows?

**Scope is a necessary condition per policy, not proof of permission on every object.**

### 8.2. Note on Spring method proxies

Some **self-invocation** cases (a method in the same bean directly calling another annotated method) can bypass proxy-based method security. Test real call paths and ensure sensitive methods are protected at the chosen boundary.

If parameter name `#orderId` is not retained under build settings, use name discovery/parameter binding techniques supported by your Spring version, or design policy APIs that accept data explicitly.

### 8.3. Checking authorities does not replace object query scoping

Even when a method has `@PreAuthorize`, repository queries should **constrain tenant/owner** to avoid loading batches of unauthorized objects when the architecture permits:

```sql
-- Ví dụ ý tưởng, không phải schema thực.
SELECT *
FROM orders
WHERE id = :orderId
  AND tenant_id = :authorizedTenantId;
```

**Do not take a client-declared tenant ID from the path as `authorizedTenantId`** without verifying the principal is permitted to access that tenant.

## 9. `hasAuthority`, `hasAnyAuthority`, and compound expressions

### 9.1. One mandatory scope

```java
.hasAuthority("SCOPE_orders.read")
```

Requires exactly one authority.

### 9.2. One of several scopes

```java
.hasAnyAuthority(
    "SCOPE_orders.read",
    "SCOPE_orders.audit"
)
```

Either one is permitted per business policy.

### 9.3. Requiring both scopes

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') " +
    "and hasAuthority('SCOPE_tenant.access')"
)
```

Only use if the AS contract includes `tenant.access` and both permissions are genuinely required. Arbitrarily adding "security scopes" does not help the system if clients/AS never issue them or policy does not define their meaning.

### 9.4. Scope + role + object permission

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.refund') " +
    "and hasAuthority('ROLE_FINANCE_OPERATOR') " +
    "and @refundPolicy.mayRefund(authentication, #orderId)"
)
```

Valid policy when `ROLE_FINANCE_OPERATOR` is granted from a trusted source and has permission restriction rules.

### 9.5. Do not treat wildcards as a default permission hierarchy

```text
SCOPE_orders.*
SCOPE_orders.read
SCOPE_orders.write
```

In default `SimpleGrantedAuthority` and `hasAuthority`, `SCOPE_orders.*` is **a specific string**, not automatically encompassing other scopes. If wildcards or hierarchies are desired, use a dedicated policy/authorization manager with thorough testing.

## 10. Confusing differences around `scope`

### 10.1. One string containing multiple scopes

Per OAuth 2.0:

```json
{
  "scope": "orders.read orders.write"
}
```

The logical scope set is:

```text
orders.read
orders.write
```

Not a single authority `SCOPE_orders.read orders.write`.

### 10.2. Not a standard JSON array by default in RFC 7662

An AS might return a custom response:

```json
{
  "active": true,
  "scope": ["orders.read", "orders.write"]
}
```

**RFC 7662 defines `scope` as a string**. If a provider returns an array as an extension, know whether your Spring version/custom converter normalizes it. Do not assume every implementation treats string and array identically.

### 10.3. The `scp` field does not automatically replace `scope`

Some AS/JWT profiles use `scp`:

```json
{
  "active": true,
  "scp": ["orders.read", "orders.write"]
}
```

`scp` is not a guaranteed default replacement for **RFC 7662's `scope`**. If AS uses this extension, explicit custom mapping and contract tests are required.

### 10.4. Missing scope field

```json
{
  "active": true,
  "sub": "user-42"
}
```

The token may be considered **active** yet carry no `orders.read` permission. A route requiring `SCOPE_orders.read` must reject it rather than pulling scopes from client registration or route configuration to compensate.

### 10.5. Empty scope

```json
{
  "active": true,
  "scope": ""
}
```

Expected safe-policy outcome: no business `SCOPE_*` permissions. Do not default to `SCOPE_admin` or `ROLE_USER` when the field is empty.

### 10.6. Wrong-type scope field

```json
{
  "active": true,
  "scope": 123
}
```

If the app expects scope per RFC 7662, this response violates the contract. A custom converter should **fail closed or strip permissions** per defined policy; do not call `toString()` and create `SCOPE_123` without understanding its semantics.

### 10.7. Delimiter character

OAuth RFC scopes use a **space-delimited string**. Do not treat commas or semicolons as scope separators unless the AS–RS contract defines them:

```text
orders.read,orders.write
```

does not mean two scopes `orders.read` and `orders.write` by default.

## 11. The question "Who is the Principal?" in an access token

An OAuth access token can represent a **human user** or a **service client**. Spring Security still has `Authentication`, but `getName()` and `sub` must be interpreted according to grant/profile.

### 11.1. User-delegated access token

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

`sub` is typically the user, `client_id` is the application that requested the token. To permit reading orders, user/tenant permissions are still needed.

### 11.2. Client credentials token

```json
{
  "active": true,
  "client_id": "invoice-worker",
  "scope": "orders.read",
  "aud": "https://api.orders.example"
}
```

Machine-to-machine flows may have no end-user. In that case:

- Principal may identify the client/service per AS/Spring profile.
- Do not bind the token to a random user to "pass the owner check."
- Domain policy must have dedicated rules for service accounts: which service can read which order types, in which tenant, and when.
- `SCOPE_orders.read` does not grant a service access to every tenant.

### 11.3. `authentication.getName()` is not a global identity

If there are multiple issuers:

```text
issuer A: sub=user-42
issuer B: sub=user-42
```

Do not assume they are the same person. An identity key can consist of **issuer + subject**, or use a verified identity mapping. The `SCOPE_` prefix carries no issuer information.

## 12. Authorization Server: requested scope vs granted scope

A client may **request**:

```text
scope = orders.read orders.write
```

AS may **grant only**:

```text
scope = orders.read
```

When RS introspects the access token, it should only use the **scopes confirmed by AS for that token**, not the initial requested scopes from the frontend.

### 12.1. Why might AS grant fewer permissions?

- The user only consented to read access.
- Client registration does not allow write access.
- Tenant policy forbids writes.
- Security policy/step-up authentication was not satisfied.
- Resource indicators narrow permissions by audience.
- The grant was downscoped or AS has a least-privilege issuance policy.

### 12.2. Do not rely on UI scopes

A UI might display a "Delete order" button based on an old role, yet RS must still verify **access token scope** and domain permission before executing DELETE. **Hiding a frontend button is not backend authorization.**

### 12.3. Do not self-escalate scopes in the resource server

Wrong:

```java
// PHẢN VÍ DỤ: thêm quyền dựa vào request chưa đáng tin.
if ("true".equals(request.getHeader("X-Admin"))) {
    authorities.add(new SimpleGrantedAuthority("SCOPE_orders.delete"));
}
```

Right direction: scopes derive from **trusted AS metadata** or verified authorization policies, with privilege escalation controls and auditing.

## 13. When audience is wrong, even the right scope must be rejected

This is a very common design bug when multiple APIs share one AS.

AS introspection returns:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Spring may map `orders.read` to `SCOPE_orders.read` from metadata, yet **Orders API must reject it** because the token **is not intended for Orders**.

### 13.1. Policy formula

```text
ALLOW =
    token.active == true
    AND token.aud includes expectedOrdersResource
    AND token has exact "orders.read" scope
    AND token is not expired/revoked
    AND senderConstraintValidIfRequired
    AND principalIsAllowedToRead(orderId, tenantId)
```

**Default `hasAuthority("SCOPE_orders.read")` does not prove the expected audience has been enforced**. An AS–RS contract and suitable validator/authorization manager are required.

### 13.2. Audience exact match

Valid audience:

```text
https://api.orders.example
```

Values that must not be treated as equivalent by default:

```text
https://api.orders.example.attacker.test
https://api.orders.example/other-resource
https://api.order.example
```

Depending on AS's resource identifier definition, matching must rely on **exact identifiers or explicit policy**, not prefix string matching.

### 13.3. Multi-audience tokens

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Orders evaluates only scopes/semantics allowed for Orders, then proceeds with domain authorization; Inventory does likewise. A multi-audience token increases the blast radius if leaked, so appropriate resource isolation is needed.

## 14. How do expiration, revocation, and caching relate to `SCOPE_`?

`SCOPE_orders.read` may be created from the introspection response **while the token is active**. However, the token can expire or be revoked afterward.

### 14.1. Permission state over time

```text
T0: AS introspection -> active=true, scope=orders.read
    Spring Authentication authorities=[SCOPE_orders.read]

T1: AS revokes T

T2: RS receives a new request with T
    -> Nếu introspect mới: active=false, DENY
    -> Nếu cache active cũ: nguy cơ stale ALLOW
```

Therefore **authority is not a permanent permission**. It is only valid within the Authentication/context scope and the point in time when token state was verified.

### 14.2. RFC 7009 revocation

**RFC 7009** defines the token revocation endpoint. A client/incident controller receiving HTTP 200 from the revoke endpoint **does not automatically prove every RS already sees the token as inactive**, due to caching or propagation delay.

### 14.3. Cached metadata also retains scopes

If RS caches a principal/metadata:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

then the cache can retain the `SCOPE_orders.read` mapping too. You need:

- Finite positive TTL.
- No cache use after `exp` if present.
- Cache namespacing by issuer/resource/introspection caller context.
- Invalidation/deny overlay per revoke-to-deny SLO.
- Do not let an old cached allow overwrite a newer authoritative deny.
- Do not store raw tokens in metric labels or logs.
- Do not apply token A's scope metadata to token B or another issuer.

### 14.4. Computing TTL from expiration

```text
remaining = max(
    0,
    expUnixSeconds - trustedNowUnixSeconds - skewMargin
)

positiveCacheTtl = min(configuredMaxPositiveTtl, remaining)
```

`exp` is **Unix seconds** per profile; do not confuse with milliseconds. `exp` may be optional per RFC 7662; if missing, a finite TTL per contract or no caching on sensitive paths is required.

### 14.5. Stale authority after revocation

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client / Attacker
    participant RS as Orders Resource Server
    participant CA as Introspection Cache
    participant AS as Authorization Server

    CL->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true, scope=orders.read
    RS->>CA: Cache principal with SCOPE_orders.read
    Note over AS: AS revokes T
    CL->>RS: Replay T
    RS->>CA: Read cached principal
    CA-->>RS: Cached authority may be stale
    AS-->>CA: Trusted revoke event (if supported)
    CA->>CA: Evict / authoritative deny
    CL->>RS: Replay T
    RS-->>CL: 401 invalid_token
```

**The right authority name cannot compensate for stale token state.** Revocation tests must verify RS actually rejects the old token within the target time window.

## 15. Spring does not guarantee every introspection metadata grants permissions

### 15.1. `active:false`

```json
{
  "active": false
}
```

Do not create `SCOPE_*` from an inactive token even if the response includes invalid extra metadata.

### 15.2. `active:true` but missing scope

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example"
}
```

The token may be authenticated under the AS profile yet **lack the required scope**. An endpoint with `hasAuthority("SCOPE_orders.read")` must reject it.

### 15.3. `active:"true"` wrong type

```json
{
  "active": "true",
  "scope": "orders.read"
}
```

RFC 7662 uses a JSON boolean. A custom introspector must not coerce the string `"true"` into valid proof in violation of the contract.

### 15.4. AS caller HTTP 401

If the introspection endpoint returns **HTTP 401** due to wrong RS→AS credentials, do not infer the user token has no scope or was revoked. This is a **caller authentication/dependency failure**, and RS must grant no permissions without valid token proof.

### 15.5. AS outage

If AS times out/5xx and no valid cache exists, **fail closed**; you may return **503** via an appropriate handler to distinguish a dependency error from an invalid token, but never grant default scopes.

## 16. Customizing authority mapping: when is it needed?

Some AS/providers have different metadata or policies:

- Scopes reside in `scp` instead of `scope` as an extension.
- Want to **allowlist** scopes that Orders RS is permitted to recognize.
- Separate business permissions exist that should not be called OAuth scopes.
- Namespace conversion is needed, e.g., accepting only `orders.read` and `orders.write`.
- Want to add authorities based on **verified data from an authoritative source**.
- Need to distinguish user tokens from machine-to-machine tokens.

**Do not customize** if you only want `orders.read` to become `SCOPE_orders.read`: that is already the standard mapping of Spring Security opaque Resource Server.

### 16.1. Extension point `OpaqueTokenIntrospector`

In Servlet Spring Security, the interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

You can create a **decorator**:

1. Call the delegate `OpaqueTokenIntrospector` properly configured for AS.
2. Only use principal/attributes **after the delegate has verified the token**.
3. Normalize/restrict authorities according to RS policy.
4. Return a new principal or reject when metadata lacks required conditions.
5. Do not skip token active checks or AS errors.
6. Do not log raw tokens.

### 16.2. Example: allowlisting `SCOPE_` authorities

An Orders RS only understands three scopes:

```text
orders.read
orders.write
orders.delete
```

Illustrative implementation:

```java
package example.orders.security;

import java.util.List;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

/**
 * Giới hạn authorities theo allowlist của Orders API.
 *
 * Delegate phải là introspector đã xác minh AS token status.
 */
public final class ScopeAllowlistIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_AUTHORITIES = Set.of(
        "SCOPE_orders.read",
        "SCOPE_orders.write",
        "SCOPE_orders.delete"
    );

    private final OpaqueTokenIntrospector delegate;

    public ScopeAllowlistIntrospector(
            OpaqueTokenIntrospector delegate
    ) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(token);

        List<GrantedAuthority> restrictedAuthorities =
                verified.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .filter(ALLOWED_AUTHORITIES::contains)
                    .distinct()
                    .map(name ->
                        (GrantedAuthority) new SimpleGrantedAuthority(name)
                    )
                    .toList();

        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(),
            verified.getAttributes(),
            restrictedAuthorities
        );
    }
}
```

**Analysis:**

- The delegate **remains responsible** for authenticating the token via AS and checking `active`.
- The decorator **only narrows** the set of `SCOPE_`-prefixed, allowlisted authorities.
- If AS returns `SCOPE_billing.admin`, the code does not turn it into an Orders permission.
- If AS does not return a needed scope, it does not add the permission itself.
- Attributes from the delegate are preserved; audience/object checks **must additionally be implemented** in the appropriate policy.
- The code intentionally **drops all non-scope authorities**, appropriate if Orders RS uses no other roles/permissions. If the application needs roles, explicit source and policy must be defined rather than dropping/keeping arbitrarily.
- Depending on Spring version, specific factory/principal implementations may differ; check Java imports and tests when applying.

### 16.3. Do not write a "privilege-escalating" decorator

Wrong:

```java
// PHẢN VÍ DỤ: chưa kiểm tra provenance/policy.
List<GrantedAuthority> authorities = new ArrayList<>();
authorities.add(new SimpleGrantedAuthority("SCOPE_orders.read"));
authorities.add(new SimpleGrantedAuthority("SCOPE_orders.delete"));
return new DefaultOAuth2AuthenticatedPrincipal(
    "any-user",
    Map.of(),
    authorities
);
```

This snippet simulates a principal with all permissions, unbacked by AS. Putting it in the authentication path lets any token become a privileged credential.

### 16.4. Do not rely on URI/token prefixes to grant permissions

An opaque token `opq_ADMIN_...` does not prove admin scope. Never use prefixes, lengths, unverified issuer URLs, or substrings of the raw token as a source for granting `SCOPE_*`.

## 17. Customizing `scp` mapping without breaking the trust boundary

Suppose an AS by contract returns an extension:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scp": ["orders.read", "orders.write"]
}
```

**Must know**:

- Does `scp` originate from the authenticated AS or was it injected by the client?
- Is it a JSON array of strings per contract?
- Which values is RS allowed to use?
- Are there duplicates or conflicts with the standard `scope` string?
- What rule applies if both `scope` and `scp` appear together?

### 17.1. Extension mapping pseudocode

```text
verified = trustedDelegate.introspect(rawToken)

if verified.active was not confirmed by trusted delegate:
    REJECT

if expectedAudience not in verified.aud:
    REJECT

rawScopes = readExactlyFromTrustedContract(
    verified.attributes,
    acceptedField = "scp",
    type = listOfStrings
)

authorities = []
for scope in rawScopes:
    if scope in RESOURCE_ALLOWLIST:
        authorities.add("SCOPE_" + scope)

return principalWithAuthorities(verified, authorities)
```

This is **pseudocode**; not an official Spring API. Do not assume every `scp` field across all ASs has the same type/meaning.

### 17.2. Do not "merge all claims into authorities"

Wrong:

```text
for every attribute in introspectionResponse:
    authorities.add("SCOPE_" + attributeValue)
```

A field like `sub`, `aud`, `client_id`, or `tenant_id` is not an OAuth scope. Indiscriminate mapping can cause privilege escalation or collisions.

### 17.3. Respect least privilege when changing the mapper

When a system previously only accepted a `scope` string and then adds an `scp` array, add negative tests for:

- Conflicting `scp` and `scope`.
- `scp` containing out-of-resource permissions.
- `scp` being an object/number/null.
- `scp` having duplicates or invalid characters.
- `scp` containing `orders.readall`.
- Provider changing format without bumping the contract version.

## 18. Authority names already prefixed in metadata: avoid doubling

Some legacy systems might return:

```json
{
  "active": true,
  "scope": "SCOPE_orders.read"
}
```

If a converter adds the prefix normally, the authority could become:

```text
SCOPE_SCOPE_orders.read
```

This is a **different scope string** from `orders.read`. Do not blindly strip `SCOPE_` by substring across all providers, as that could erase the meaning of a scope genuinely defined by AS.

Needed:

1. Define a shared scope vocabulary between AS and RS.
2. Specify that token `scope` stores raw OAuth scope names without the Spring prefix, if that is the architectural choice.
3. Convert legacy names using a mapper with an **allowlist and contract tests**.
4. Do not build a fallback accepting all of `orders.read`, `SCOPE_orders.read`, and `ROLE_orders.read` unconditionally.

## 19. `ROLE_ADMIN` and `SCOPE_admin`: must not be treated as equivalent

An attacker or untrusted client may try placing scope `admin` into a token request. Even if AS issues this scope under some profile, the application **should not treat it on its own** as a system-wide admin role.

| Authority | Intended defined meaning |
| --- | --- |
| `SCOPE_admin` | OAuth scope named `admin` permitted by AS; must define resource/scope |
| `ROLE_ADMIN` | Administrative application role per identity/domain policy |
| `PERM_TENANT_MANAGE` | Permission to manage a tenant in the domain |
| `SCOPE_orders.delete` | Scope to call order-deletion API per token |

### 19.1. Define transparent role mapping

If business requires a service account to have an operator role based on an entitlement at AS, the mapping policy needs:

- **Verified source** and right issuer/resource.
- **Concrete conditions**, not based on raw token prefixes.
- **Role allowlist**.
- **Tenant and object limits** when roles are tenant-scoped.
- **Auditing** of role-granting conditions and changes.
- **Tests** ensuring no permission when metadata is insufficient.
- Do not cache roles past policy expiry if roles can be revoked outside the token lifecycle.

**Do not treat roles from frontend `X-Role`, query params, or unverified cookies as trusted authorities**.

### 19.2. Role hierarchy does not automatically derive from OAuth scopes

An application may define a role hierarchy `ROLE_ADMIN > ROLE_USER`. That does not mean `SCOPE_orders.write` automatically includes `SCOPE_orders.read` or `SCOPE_admin` includes every `SCOPE_*`. These are two permission systems with different semantics.

## 20. Spring Security Servlet and Reactive WebFlux

### 20.1. Servlet/Spring MVC

Components:

- `HttpSecurity` / `SecurityFilterChain`.
- `BearerTokenResolver` / `BearerTokenAuthenticationFilter`.
- `OpaqueTokenIntrospector`.
- `OAuth2AuthenticatedPrincipal`, `Authentication`, `GrantedAuthority`.
- `@EnableMethodSecurity` / `@PreAuthorize` when method policies exist.

The configuration example in section 7 applies to the servlet stack.

### 20.2. WebFlux

Spring WebFlux uses:

- `ServerHttpSecurity` / `SecurityWebFilterChain`.
- `ReactiveOpaqueTokenIntrospector`.
- Reactive authentication/authorization pipeline.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class ReactiveApiSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http
    ) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/actuator/health").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            )
            .build();
    }
}
```

`SCOPE_` authority semantics can be the same when the mapper is configured equivalently, though extension points/transport differ. **Do not call a blocking Servlet `OpaqueTokenIntrospector` directly on the WebFlux event loop** when customizing a reactive stack.

### 20.3. CORS and CSRF are not scopes

CORS is a browser enforcement policy, not a replacement for token authentication. CSRF must be analyzed if browser cookies/sessions are used. A stateless Bearer token API has a different threat model from a BFF session cookie. **Do not blindly disable CSRF just because `SCOPE_` is used**.

## 21. Sender-constrained tokens can have the right scope and still be rejected

**`SCOPE_orders.read` is not proof that the token holder has demonstrated key possession.**

### 21.1. DPoP (RFC 9449)

A DPoP-bound token may have:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS must check the **DPoP proof** in the client→RS request: signature, public key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if required by profile.

**A Spring opaque-token introspector producing `SCOPE_orders.read` does not prove DPoP verification was executed.** If the token requires a sender constraint and the proof is missing/wrong, the request must be rejected.

### 21.2. mTLS certificate-bound tokens (RFC 8705)

AS may return:

```json
{
  "active": true,
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT"
  }
}
```

RS/gateway must check the authenticated client certificate on TLS and compare the thumbprint with `cnf`. If TLS terminates at a gateway, the verified client certificate context must traverse a trusted boundary; do not trust `X-Client-Cert` self-declared by an Internet caller.

### 21.3. Do not downgrade to Bearer

DPoP/mTLS-bound tokens can still carry the same scopes as Bearer tokens, yet **must not be accepted as Bearer** when proof/certificate is absent simply because the authority name matches.

## 22. BFF, browser, and how permissions enter the API

In a Backend for Frontend (BFF):

```mermaid
flowchart LR
    BR["Browser<br/>HttpOnly session cookie"] -->|"HTTPS"| BFF["Backend for Frontend"]
    BFF -->|"Authorization: Bearer opaque T"| RS["Spring Orders RS"]
    RS -->|"RFC 7662 introspection"| AS["Authorization Server"]
    RS -->|"domain permission check"| DB["Orders / Tenant Policies"]
```

The browser holds only a session cookie; BFF holds OAuth tokens server-side. Yet when BFF calls RS with an access token, RS still receives:

```http
Authorization: Bearer opq_T
```

and checks `SCOPE_*` via introspection.

### 22.1. BFF session role does not automatically become OAuth scope

A user having role `ROLE_CUSTOMER` at BFF does not mean the access token used by BFF was granted `orders.read` by AS. A token with the right scope/audience must be issued, or a separate explicit trusted service authorization must be designed.

### 22.2. Cookies do not replace the Authorization header at RS

The browser having a valid cookie with BFF does not allow an HTTP client to call RS directly with that cookie, unless RS has its own protected session authentication system. `SCOPE_` belongs to Authentication from an RS-verified OAuth token, not a self-declared UI cookie.

### 22.3. XSS and token leakage

If an SPA holds Bearer tokens directly, XSS can read/use the token depending on storage/runtime. A stolen opaque string is still a credential. Reducing scopes alone does not replace revocation/incident response, though **least-privilege scopes limit the impact**.

## 23. When AS fails: do not grant fallback `SCOPE_`

An opaque-token RS requires network introspection unless a valid cache policy applies.

| Introspection result | Should `SCOPE_*` be created? | Explanation |
| --- | --- | --- |
| `active:true` and valid scope | Yes, per mapper/allowlist | Still requires aud/time/permission checks |
| `active:false` | **No** | Token is inactive |
| HTTP 200 missing `active` | **No** | Insufficient verification evidence |
| String-typed `active:"true"` | **No** | Contract violation |
| AS HTTP 401 wrong caller secret | **No** | RS→AS credential failure |
| AS HTTP 403 unauthorized caller | **No** | Not permitted to introspect token |
| AS 5xx/timeout | **Not from fresh data** | Only policy-valid cache or fail closed |
| Cached metadata past TTL | **No** | No longer trustworthy evidence |
| Token received authoritative deny | **No** | Newer deny takes precedence |
| Valid scope but wrong audience | **Not for Orders** | Do not grant permissions on this RS |

Do not write:

```java
// PHẢN VÍ DỤ NGUY HIỂM:
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return principalWith(
        "SCOPE_orders.read",
        "SCOPE_orders.write",
        "ROLE_ADMIN"
    );
}
```

**Fail closed**: without valid token evidence, do not ALLOW. HTTP 401, 403, or 503 depends on the error and API contract; specifically, an AS outage can be mapped to 503 for dependency errors if handlers are designed accordingly.

## 24. Preventing scope confusion and privilege escalation bugs

### 24.1. Lookalike scope names

```text
orders.read
orders.readall
orders.read.public
orders.read:all
```

Only `SCOPE_orders.read` satisfies `hasAuthority("SCOPE_orders.read")` under standard exact matching.

### 24.2. Scopes prefixed with "admin"

```text
admin
orders.admin
orders.read
```

Do not infer that scope `admin` allows every API or tenant. Each scope must have **clear semantics and an expected audience**.

### 24.3. Multiple ASs naming scopes the same

AS-A and AS-B both have `orders.read`, yet their scope approval processes differ. If an RS trusts both, define separate issuer trust, expected audiences, and scope mappings; do not use identical scope names as proof the two sources are equally trusted.

### 24.4. Scopes narrowed after issuance

If AS performs downscoping, a new token might lack `orders.write` even if the client once received that permission. RS must use **the current token's metadata**.

### 24.5. Scopes granted more broadly than needed

To reduce blast radius if a token leaks, AS should issue only the scopes needed by the client/resource. RS should also configure protected routes specifically enough, avoiding `authenticated()` for sensitive APIs.

### 24.6. Subject/tenant spoofing

`X-Tenant-Id` or `X-User-Id` from a request must not become a verified principal attribute without a trust boundary. If tenant comes from the URL, verify the user/service has permission in that tenant.

## 25. Testing `SCOPE_` with Spring Security

Separate **two test layers**:

1. **Authorization rule tests**: when Authentication has `SCOPE_orders.read`, GET proceeds to further checks; missing scope is blocked.
2. **Introspection-to-authority contract tests**: when AS returns `scope="orders.read"`, does the real system produce `SCOPE_orders.read`?

A MockMvc test that pre-populates authorities can verify the URL rule, yet **does not prove the real mapper runs**.

### 25.1. Unit testing authority rules

```text
Given Authentication authorities = [SCOPE_orders.read]
When  GET /api/orders/ord-123
Then  pass URL-level scope gate

Given Authentication authorities = [SCOPE_orders.readall]
When  GET /api/orders/ord-123
Then  deny

Given Authentication authorities = [ROLE_ADMIN]
When  GET /api/orders/ord-123
Then  deny unless application policy explicitly permits role

Given Authentication authorities = []
When  GET /api/orders/ord-123
Then  deny
```

### 25.2. `spring-security-test` and `MockMvc`

With Spring Security test support, an authenticated opaque principal can be mocked to test URL policy:

```java
// Đoạn minh họa test; imports tùy test setup.
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Khi test:
mockMvc.perform(
        get("/api/orders/ord-123")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")
            ))
    )
    .andExpect(status().isOk());
```

**Condition:** The test fixture must have an order and domain policy allowing the corresponding mock user. Code is **illustrative inside a test method**, not a complete test class.

**Important:** the `opaqueToken()` test request post-processor **injects mock authentication**, so it can bypass calling the real HTTP `OpaqueTokenIntrospector`. **Do not use this test to claim AS `scope` → `SCOPE_` mapping was tested**.

### 25.3. Introspection contract test

Mock AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.write",
  "exp": 1893456000
}
```

Test client presents:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_TEST_TOKEN
```

Check end-to-end:

- RS calls AS using proper `POST`, form body, and caller authentication.
- AS response `active` is verified as a proper boolean.
- `scope` becomes `SCOPE_orders.read`/`SCOPE_orders.write`.
- GET passes the scope gate.
- Domain policy blocks inappropriate objects/tenants.
- Active token with wrong audience is still rejected.
- AS returning inactive or timing out creates no privileged principal.

### 25.4. Unit testing custom allowlist mapper

With `ScopeAllowlistIntrospector`:

```text
Given trusted delegate returns authorities:
  SCOPE_orders.read
  SCOPE_orders.write
  SCOPE_billing.admin

When wrapper introspect(token)

Then resulting authorities:
  SCOPE_orders.read
  SCOPE_orders.write

And:
  SCOPE_billing.admin is absent
  token principal name and trusted attributes are preserved
```

Similarly, verify that when the delegate throws invalid-token/timeout, the wrapper **does not swallow the exception to create a principal**.

## 26. Comprehensive test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| 01 | AS returns `scope="orders.read"` | Spring creates `SCOPE_orders.read` per default mapper |
| 02 | AS returns `scope="orders.read orders.write"` | Two distinct authorities |
| 03 | AS returns `scope=""` | No business scopes self-granted |
| 04 | AS response lacks `scope` | Routes requiring scope are rejected |
| 05 | AS returns `scope=null` | No default scopes granted |
| 06 | AS returns `scope=123` | No permissions granted outside contract |
| 07 | AS returns `scope=["orders.read"]` as extension | Only handled if explicitly supported by mapper |
| 08 | AS returns `scp` instead of `scope` | Do not assume default mapping |
| 09 | AS returns conflicting `scope` and `scp` | Contract-defined rule or reject |
| 10 | AS returns `scope="orders.readall"` | Does not match `SCOPE_orders.read` |
| 11 | AS returns `scope="Orders.Read"` | Does not match case-sensitive lowercase |
| 12 | AS returns `scope="orders.read,orders.write"` | Not split by comma automatically |
| 13 | AS returns duplicate scopes | No privilege escalation; consistent output per mapper |
| 14 | AS returns `scope="SCOPE_orders.read"` | Not automatically interpreted as `orders.read` |
| 15 | Client requests `scope=SCOPE_orders.read` | Does not replace original scope contract |
| 16 | `hasAuthority("SCOPE_orders.read")` with exact authority | Passes scope gate |
| 17 | `hasAuthority("orders.read")` with default mapper | Does not match |
| 18 | `hasRole("orders.read")` with default role prefix | Does not match `SCOPE_orders.read` |
| 19 | `hasRole("ADMIN")` with `ROLE_ADMIN` | Role semantics operate separately |
| 20 | `hasRole("ADMIN")` with only `SCOPE_admin` | Not auto-equivalent |
| 21 | `hasAnyAuthority(read,audit)` with audit | Passes per OR policy |
| 22 | `hasAuthority(read) AND hasAuthority(tenant.access)` with only read | Denies |
| 23 | Token `orders.write` while GET requires `orders.read` | Does not assume write includes read |
| 24 | Token `orders.read` while POST requires `orders.write` | 403 |
| 25 | Token `orders.read` while DELETE requires `orders.delete` | 403 |
| 26 | Active token with only `profile.read` | Orders gate denies |
| 27 | Active token, right scope, `aud=Billing` | Orders denies |
| 28 | Multi-audience token with Orders and appropriate scopes | Proceeds to domain checks |
| 29 | Prefix-similar audience | Exact-match policy denies |
| 30 | `active:false` yet has `scope=orders.read` | Does not create authenticated principal |
| 31 | AS HTTP 200 with `active:"true"` | Rejects |
| 32 | AS HTTP 200 missing `active` | Rejects |
| 33 | AS HTTP 401 wrong caller credential | Grants no authorities |
| 34 | AS HTTP 403 caller unauthorized to introspect | Grants no authorities |
| 35 | AS HTTP 5xx/timeout, cache expired | Fails closed |
| 36 | Token past `exp`, cache still active | Does not use stale authority |
| 37 | Token revoked, AS returns inactive on fresh call | 401/deny |
| 38 | Token revoked while stale active cached | Measure revoke-to-deny and invalidate |
| 39 | Deny event arrives before old active response | Deny wins over stale allow |
| 40 | Cache authority from issuer A applied to issuer B | Blocks cross-issuer contamination |
| 41 | Cache authority of token A used for token B | Blocks cross-token contamination |
| 42 | User has right scope but is not owner | 403/404 per domain policy |
| 43 | User has right scope but different tenant | Denies |
| 44 | `client_credentials` service token lacking user `sub` | Domain service-account policy applies properly |
| 45 | Token subject `user-42` from two issuers | Not assumed to be the same identity |
| 46 | Token scope admin without role | Does not auto-elevate to `ROLE_ADMIN` |
| 47 | Client-declared header `X-Role=ADMIN` | Grants no authority |
| 48 | Fake header `X-Tenant-Id` | Does not become verified tenant |
| 49 | Custom introspector adds `SCOPE_orders.delete` absent in AS | Test catches privilege escalation |
| 50 | Custom introspector allowlists only Orders scopes | Grants no Billing scopes |
| 51 | Custom introspector replaces delegate with always-active stub | Security review/negative test blocks it |
| 52 | Custom mapper uses `attribute.toString()` on JSON number/object | Contract test blocks it |
| 53 | Method security not enabled | Integration test detects it |
| 54 | Self-invocation bypasses `@PreAuthorize` | Regression test detects it |
| 55 | Undeclared route, `anyRequest().denyAll()` | Denies |
| 56 | `authenticated()` instead of scope check on Orders | Test catches under-privileged token entering |
| 57 | MockMvc `opaqueToken()` test passes | Not treated as proof of AS mapping |
| 58 | Mock AS returns valid scope but wrong audience | Real contract test denies |
| 59 | Mock AS returns valid scope but wrong tenant | Domain contract test denies |
| 60 | DPoP-bound token right scope but missing proof | Denies |
| 61 | DPoP proof wrong `ath` or `cnf.jkt` | Denies |
| 62 | mTLS-bound token right scope but wrong cert | Denies |
| 63 | Gateway forwards client-declared `X-Verified-Role` | Creates no authorities |
| 64 | JWT-looking token presented in opaque introspection mode | AS contract decides, do not self-verify JWT |
| 65 | Opaque token presented in JWT mode | Cannot be decoded into a valid JWT |
| 66 | Multi-audience scope used on an unauthorized API | Rejected by aud/resource contract |
| 67 | Access token leaked but not yet revoked | Least-privilege scope limits blast radius, does not replace revocation |
| 68 | Introspection credential leaked | Rotate RS caller secret; do not treat user tokens as self-revoked |
| 69 | `SCOPE_orders.read` appears in error response with raw token | Redaction test blocks secret leakage |
| 70 | AS changes scope serialization after version upgrade | Contract tests detect it |
| 71 | WebFlux custom mapper uses blocking introspection on event loop | Architecture/performance test detects it |
| 72 | OAuth scope has no prefix while Spring rule uses `SCOPE_` | Positive path succeeds |
| 73 | App has custom role prefix other than `ROLE_` | Role tests follow config; scope namespace stays independent |
| 74 | Wildcard scope `orders.*` | Does not auto-expand in default `hasAuthority` |
| 75 | Parent role hierarchy defined | Does not alter OAuth scope semantics |
| 76 | Principal cache survives after AS grant revocation | Invalidation/expiry policy works properly |
| 77 | Service account has right `orders.read` but cannot access tenant | Denies |
| 78 | Token has only `orders.read`, GET URL targets object in another tenant | Denies before returning data |
| 79 | Authority check metrics record raw bearer header | Logging security test blocks it |
| 80 | Scope mapper returns authorities with duplicate/unknown entries | Strict allowlist and schema rules |

Combine **unit tests, MockMvc/WebTestClient, AS HTTP contract tests, and database/domain policy integration tests** across multi-region/cache environments. Only use synthetic tokens and AS test fixtures in authorized environments; never send production tokens to public tools.

## 27. Diagnosing real-world failures by symptom

### 27.1. Token is active yet API returns 403

Check:

1. Did AS actually return `scope=orders.read`?
2. Does Spring have authority `SCOPE_orders.read`?
3. Is the rule using `hasAuthority("SCOPE_orders.read")` or mistakenly `hasRole("orders.read")`?
4. Does the client only have `orders.write` while the endpoint needs `orders.read`?
5. Is `@PreAuthorize`/domain policy blocking owner/tenant?
6. Did a custom mapper strip the scope due to the allowlist?
7. Is there an `aud`/issuer mismatch, sender proof issue, or route-specific policy?

**Do not fix by changing the entire API to `permitAll`**.

### 27.2. Introspection returns scopes yet authorities are empty

Possible causes:

- `scope` has the wrong type or resides in `scp` per provider extension.
- Delegate/client parsing failed to normalize the field.
- Custom introspector returned a new principal while forgetting to preserve authorities.
- Allowlist intentionally filtered out scopes not belonging to the resource.
- Token was inactive or introspection failed so authentication was not created.
- Test injected a mock principal without simulating real mapping.

Inspect the AS–RS contract and test against a mock AS HTTP server in a test environment; **do not log raw tokens to debug**.

### 27.3. An admin role fails the `SCOPE_orders.delete` rule

This may be **correct** behavior. `ROLE_ADMIN` and `SCOPE_orders.delete` are in separate namespaces. If business logic wants admins to be able to delete, design an explicit policy—for example requiring role+scope or a security-reviewed OR rule—rather than expanding the role into every scope system-wide.

### 27.4. Adding `SCOPE_` in `application.yml` still fails

The team may have confused the **scope requested from AS** with the **authority Spring checks**. If the client requests `SCOPE_orders.read` while AS only permits `orders.read`, the token endpoint may reject it or grant something else. Use raw scope names in the OAuth contract.

### 27.5. After revocation, requests are still permitted

Check:

- Did AS commit the token as inactive?
- Does RS have an unexpired positive `active:true` cache?
- Did a gateway/RS fail to receive invalidation?
- Did a stale introspection response overwrite a newer deny?
- Is there a backend path bypassing authentication?
- Is another access token in the same session still active?

The right authority name does not prevent replay when cache/token state is wrong.

### 27.6. AS loses connectivity and APIs return 401/503

This is an **opaque-token introspection dependency issue**, not scope naming. Distinguish RS caller HTTP 401/403 from token `active:false`; check timeouts/TLS/connection pools/secret rotation. Never fabricate `SCOPE_` authorities to maintain availability.

## 28. End-to-end hands-on exercise

Context:

```text
Authorization Server:
  https://auth.example

Orders Resource Server:
  https://api.orders.example

OAuth scope vocabulary:
  orders.read
  orders.write
  orders.delete

Endpoints:
  GET    /api/orders/{id}
  POST   /api/orders
  DELETE /api/orders/{id}
```

### Exercise 1 — Configure opaque tokens

- Add the Resource Server starter.
- Declare `introspection-uri` and protected caller credentials.
- Enable `oauth2ResourceServer(...opaqueToken...)`.
- Use a `SecurityFilterChain` that denies undeclared routes by default.

### Exercise 2 — Understand scope mapping

Mock AS returns:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Expect `Authentication.getAuthorities()` to contain `SCOPE_orders.read` per the active mapper.

### Exercise 3 — Attach GET rule

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Token with `orders.read` passes the scope gate; token with `orders.readall` does not.

### Exercise 4 — Attach POST/DELETE rules

```java
.requestMatchers(HttpMethod.POST, "/api/orders/**")
    .hasAuthority("SCOPE_orders.write")

.requestMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders.delete")
```

Test that a token with only `orders.read` cannot POST/DELETE.

### Exercise 5 — Wrong audience

AS returns `aud=Billing` while scope remains `orders.read`. RS must deny via audience policy, even though `SCOPE_orders.read` could be generated by the mapper.

### Exercise 6 — Object-level authorization

Token has the right scope yet `ord-999` belongs to another tenant. Domain policy must deny, rather than stopping at `hasAuthority`.

### Exercise 7 — Compare role and scope

Create a fixture with authority:

```text
ROLE_ADMIN
```

but without `SCOPE_orders.delete`. Verify that a route requiring `hasAuthority("SCOPE_orders.delete")` does not let it through automatically.

### Exercise 8 — Custom mapping/allowlist

Add `ScopeAllowlistIntrospector` to accept only Orders scopes. Test that the delegate returning `SCOPE_billing.admin` does not make RS grant Billing permissions into the Orders domain.

### Exercise 9 — Revoked tokens and caching

AS returns `active:false` for a revoked token. Ensure authentication is rejected; if caching is used, verify TTL/invalidation and revoke-to-deny time.

### Exercise 10 — AS outage

Simulate timeout/HTTP 500. Without a valid cache, RS **does not ALLOW** and does not add fake scopes on dependency failure.

### Exercise 11 — Sender constraint

If the token is DPoP/mTLS-bound, test missing proof/cert cases. Valid `SCOPE_orders.read` **is insufficient** to permit a request lacking binding.

### Exercise 12 — Safe auditing

Monitor 401/403, scope policy failures, audience mismatches, and introspection latency **without logging raw tokens, client secrets, or unnecessary PII metadata**.

## 29. Production checklist when using the `SCOPE_` prefix

1. **Understand `SCOPE_` is a Spring convention**, not an OAuth field to request from AS.
2. **Use raw scope names in OAuth requests**, e.g., `orders.read`.
3. **Use `hasAuthority("SCOPE_orders.read")`** under default mapping.
4. **Do not confuse `hasRole` with `hasAuthority`** or `ROLE_` with `SCOPE_`.
5. **Do not infer admin roles from an admin scope** unless defined by policy.
6. **Use `SecurityFilterChain` to protect routes** with sensible default deny.
7. **Enable `@EnableMethodSecurity`** when using `@PreAuthorize`.
8. **Test method proxy/self-invocation** if method security is a critical boundary.
9. **AS introspection must return boolean `active` true** for valid tokens.
10. **Do not rely on introspection HTTP 200** to assume a token is active.
11. **Verify `scope` matches string/contract type**, do not implicitly accept extensions.
12. **Do not default scopes when the field is missing/empty**, especially write/delete permissions.
13. **Exact scope matching and case sensitivity**, no substrings.
14. **Do not assume `orders.write` always includes `orders.read`**.
15. **Verify RS audience**, not just scope.
16. **Distinguish user and client-credentials principals**; do not assume an end-user exists.
17. **Check owner/tenant/ACL** on the object per request.
18. **Do not build authorities from unauthenticated HTTP headers**.
19. **Do not create high-privilege principals on AS timeouts**; fail closed.
20. **Cache token metadata finitely**, never exceeding `exp` if present.
21. **Ensure revoke propagation/deny overlay** per security SLO.
22. **Do not reuse cached authorities across different issuers/tokens/resources**.
23. **Do not let a stale allow overwrite a newer authoritative deny**.
24. **DPoP/mTLS must verify sender proof when required by profile**, not stop at scope.
25. **Custom mappers must have an allowlist and a token-verifying delegate**.
26. **Do not turn scopes from unverified tokens or token prefixes** into authorities.
27. **Keep authorization rule tests and AS contract tests separate**.
28. **Do not treat `MockMvc opaqueToken()` as a real test of introspection mapping**.
29. **Verify Servlet/WebFlux extension points for your exact version**.
30. **Protect introspection URI/caller credentials via TLS and secret management**.
31. **Do not log raw tokens, Basic caller secrets, and PII** in diagnostics.
32. **Measure 401/403, scope mismatches, audience mismatches, AS latency, and stale cache**.
33. **Separate issuers/tenants when needed**, avoiding subject and authority confusion.
34. **Define and govern the scope vocabulary** across AS, clients, and each RS.
35. **Review Spring Security version/BOM** before customizing introspectors/converters.

**Conclusion:** In Spring Security OAuth 2.0 Resource Server using **opaque access tokens**, **`SCOPE_`** is the convention mapping OAuth **scopes** confirmed by the Authorization Server via **introspection** into **`GrantedAuthority`** for URL/method authorization. **`scope="orders.read"`** typically becomes **`SCOPE_orders.read`**; the application checks **`hasAuthority("SCOPE_orders.read")`**, without confusing it with `hasRole` and `ROLE_`. This convention keeps authorization clear, yet **does not itself ensure the token has the right audience, remains valid after revocation, carries sender proof, or that the principal is permitted to access a specific object/tenant**. A secure design must preserve the verification chain: **token active → valid audience → exact scope → sender binding if present → domain authorization**, while managing caching/revocation and failing closed when trusted verification evidence is lacking.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scope concepts, OAuth clients, AS, RS, and grants.
- **RFC 6750 — The OAuth 2.0 Bearer Token Usage:** how to use Bearer access tokens at the Resource Server, `invalid_token`, and `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata such as `scope`, `aud`, `sub`, `client_id`, `exp`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token state after revocation and impact on RS validation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens and proofs.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** scope/least privilege and token security recommendations.
- **Spring Security Reference — OAuth 2.0 Resource Server: Opaque Tokens:** introspection and scope authority mapping.
- **Spring Security Reference — Authorize HTTP Requests:** `hasAuthority`, request matchers, and authorization decisions.
- **Spring Security Reference — Method Security:** `@EnableMethodSecurity`, `@PreAuthorize`, authorization expressions.
- **Spring Security Reference — Testing OAuth 2.0:** `spring-security-test` and mock opaque token authentication.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** object/tenant access control.
- **OWASP Logging Cheat Sheet:** not writing Bearer tokens/secrets to logs and traces.
- **OWASP Secrets Management Cheat Sheet:** managing introspection caller credentials.
