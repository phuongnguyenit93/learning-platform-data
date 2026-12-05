# Accessing Principal in Controllers

**Principal in a controller** is the object representing the **authenticated caller** that Spring MVC can supply directly to an HTTP handler method. With Spring Security **OAuth 2.0 Resource Server** using **opaque access tokens**, the default principal is typically **`OAuth2AuthenticatedPrincipal`**; it is created from the **RFC 7662 introspection** result provided by the Authorization Server (AS). Controllers can read `sub`, `client_id`, metadata, and required authorities, but **should not verify tokens themselves, infer permissions from an identifier string, or return all attributes to the client**.

This lesson belongs to the **"Principals and Authorities"** chapter, topic **"Accessing Principal in Controllers"**, in module **`SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`**. The module's scope covers understanding opaque access tokens in OAuth 2.0, comparing them with JWTs, verifying via introspection, and handling scopes, audiences, expiration, revocation, caching, and dependency failures to build secure systems. This lesson focuses on **the boundary between the authentication layer and Spring MVC controllers**: retrieving the right principal, distinguishing principal/authority/`Authentication`, verifying resource authorization, avoiding information exposure, and testing all entry points.

> **Important principle:** **The principal indicates who or which workload the system recognizes; authorities indicate which permissions were attached to that authentication; they do not automatically allow the caller to view every record.** With opaque tokens, only trust the principal after the token has been verified by AS/trust contract, and only use attributes matching the issuer, audience, and business purpose. Do not equate `Authentication#getName()` with email or data ownership.

**Framework scope:** Main examples use **modern Spring Boot + Spring Security Servlet / Spring MVC**. Default opaque token behavior has been verified against Spring Security 7.x documentation; if the application customizes `OpaqueTokenAuthenticationConverter`, `OpaqueTokenIntrospector`, or supports multiple login mechanisms, principal/`Authentication` types may change. These differences must be verified on your project's version.

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately explain the relationships among `Principal`, `Authentication`, `OAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication`, `SecurityContext`, and `GrantedAuthority`.
2. Use `@AuthenticationPrincipal` in Spring MVC to retrieve the opaque token principal without casting to the wrong type.
3. Know when to use parameters `Principal`, `Authentication`, `BearerTokenAuthentication`, or `@CurrentSecurityContext`.
4. Read `sub`, `client_id`, `iss`, `aud`, `tenant_id`, and scopes with **type-checked schemas**.
5. Distinguish human-user tokens from machine-to-machine/client-credentials tokens.
6. Never use `@RequestParam userId` or `X-User-Id` to substitute for verified identity.
7. Use `SCOPE_...` authorities and verify **tenant/object-level authorization** before returning data.
8. Avoid null/anonymous pitfalls, wrong-principal-type SpEL bugs, multi-issuer subject collisions, and security-context leakage.
9. Restrict `/me` endpoint data; never serialize raw tokens or the full principal.
10. Write MockMvc/integration tests proving the controller receives the right principal, invokes the right domain policy, and rejects unauthorized requests.

## 2. Opaque token flow to the controller

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant F as Spring Security Bearer Filter
    participant AS as Authorization Server
    participant A as Authentication Provider
    participant Z as AuthorizationFilter
    participant M as Spring MVC Resolver
    participant H as Controller
    participant D as Domain Authorization Service
    C->>F: GET /api/orders/42 + Authorization: Bearer T
    F->>A: BearerTokenAuthenticationToken(T)
    A->>AS: Authenticated introspection(T)
    AS-->>A: active=true, sub, client_id, scope, aud, exp
    A->>A: Tạo Principal và SCOPE_ authorities
    A-->>F: BearerTokenAuthentication
    F->>Z: Authentication trong SecurityContext
    Z->>Z: Kiểm tra scope/rule
    Z->>M: Request được phép tới MVC
    M->>H: @AuthenticationPrincipal OAuth2AuthenticatedPrincipal
    H->>D: subject + issuer + tenant + resourceId
    D-->>H: Chỉ dữ liệu được phép
    H-->>C: DTO tối thiểu, không credential
```

**Note:** The diagram illustrates the logical flow. If the token is inactive, introspection errors, or a rule denies it, **the controller is not invoked** on a properly protected route. Only when AS confirms the token is valid does Spring Security construct an `Authentication` per policy. **There is no step where "the controller parses the opaque token itself to find `sub`"**.

## 3. Easily confused concepts

| Concept | Meaning | How encountered in controllers |
|---|---|---|
| `java.security.Principal` | Interface with `getName()` | Parameter `Principal principal` |
| `Authentication` | Principal, authorities, credentials, details, and authentication status | Parameter `Authentication authentication` |
| `OAuth2AuthenticatedPrincipal` | OAuth 2.0 principal with `getAttributes()` and `getAuthorities()` | `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` |
| `BearerTokenAuthentication` | Default `Authentication` when an opaque Bearer token is verified | Parameter `BearerTokenAuthentication authentication` |
| `GrantedAuthority` | A specific permission in Spring Security | `authentication.getAuthorities()` |
| `SecurityContext` | Where the framework holds the execution thread's `Authentication` | `@CurrentSecurityContext` or `SecurityContextHolder` |
| `OAuth2AccessToken` | Access token representation, **may contain raw token** | Do not serialize/return in API |
| `OAuth2User` / `OidcUser` | Principal commonly used for `oauth2Login()` / OIDC login | Not the default principal of opaque Resource Server |
| `Jwt` | Verified claims of JWT Resource Server | Not the default `OAuth2AuthenticatedPrincipal` of opaque flow |
| `UserDetails` | Common principal for username/password | Not the default principal of opaque tokens |

**Do not use the word "principal" to refer to all of the objects above.** `Authentication#getPrincipal()` returns an object; `Authentication` itself holds additional metadata and authorities; `Principal` is a simpler abstraction with `getName()`.

## 4. Structure of `Authentication` after introspection

Suppose AS returns an **illustrative** response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "tenant_id": "tenant-a"
}
```

With the standard opaque Resource Server mechanism:

```text
SecurityContext
└── Authentication: BearerTokenAuthentication
    ├── principal: OAuth2AuthenticatedPrincipal
    │   ├── name: typically derived from sub when available
    │   ├── attributes: sub, client_id, scope, aud, exp, ...
    │   └── authorities: SCOPE_orders:read, SCOPE_orders:write, ...
    ├── authorities: scope authorities + framework-specific authorities
    └── token / credentials: sensitive, MUST NOT return/log
```

Spring Security maps scopes from introspection into authorities prefixed with **`SCOPE_`**. In some newer versions, `Authentication` also includes a **factor authority** like `FACTOR_BEARER`; **do not assert an exact count of two authorities** merely because `scope` contains two permissions.

**Fields `iss`, `aud`, `exp`, `tenant_id` are not required by RFC 7662 to appear in every response.** An application requiring them must define a contract with AS/RS; reject missing required metadata before the controller uses it.

## 5. Minimal configuration of Spring Boot opaque Resource Server

Example Maven dependencies (assuming compatible Spring Boot BOM/parent):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Configure AS introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${RS_INTROSPECTION_SECRET}
```

**`client-id` and `client-secret` are the Resource Server's credentials to call AS introspection**, not the browser's access token. Obtain secrets from secure configuration; never commit literal secrets to the repository.

Create a chain protecting routes:

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

**The example illustrates API security only.** Mixed browser/session/BFF, CORS/CSRF, multiple filter chains, health/actuator, and exception handling require explicit policies; do not copy one snippet while skipping route coverage checks.

## 6. Approach 1 — `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`

This is the direct and explicit way for opaque tokens in Spring MVC:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class IdentityController {

    @GetMapping("/api/me/subject")
    public String subject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        Object sub = principal.getAttribute("sub");

        if (!(sub instanceof String subject) || subject.isBlank()) {
            throw new IllegalStateException(
                "Authenticated token is missing required subject");
        }

        return subject;
    }
}
```

**Why does it work?** `AuthenticationPrincipalArgumentResolver` retrieves `Authentication#getPrincipal()` from the active security context and injects it into the parameter. With the default opaque Resource Server, the principal is `OAuth2AuthenticatedPrincipal`. This is the mechanism described in Spring Security's Opaque Token and Spring MVC Integration documentation.

### Pre-production considerations

- This is a **protected route** per `SecurityFilterChain`; if public, `principal` may be `null`.
- Requiring `sub` is **this example's policy**, not every client-credentials token carries a user subject.
- Do not automatically return `sub` to every client; endpoint `/me/subject` illustrates how to read it, not advice to expose identifiers unconditionally.
- Exceptions on missing metadata should be translated into controlled error responses without leaking credentials/PII.
- If a custom authentication converter changes the principal type, this injection may no longer match; test it.

## 7. Approach 2 — Accepting `Authentication` for both principal and authorities

A controller needing permission details or invoking domain policies can accept `Authentication`:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PermissionController {

    @GetMapping("/api/me/scopes")
    public List<String> scopes(Authentication authentication) {
        return authentication.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .filter(name -> name != null && name.startsWith("SCOPE_"))
            .sorted()
            .toList();
    }
}
```

**Characteristics:**

- Has `getName()`, `getPrincipal()`, `getAuthorities()`, and other properties.
- No need to cast to `BearerTokenAuthentication` if only common APIs are used.
- Code can be easier to test across different authentication types.
- **Do not serialize raw `Authentication`** in responses: it may hold credentials, details, attributes, or object graphs with sensitive data.
- Endpoint `/me/scopes` is only meaningful if the API contract intentionally exposes scope names. In production apps, expose only **approved projections**.

**Separate reading authorities from making permission decisions.** A controller displaying a list of permissions does not replace `hasAuthority(...)` on routes or `@PreAuthorize`/business ACLs.

## 8. Approach 3 — Accepting `BearerTokenAuthentication` directly

Spring Security opaque token documentation notes that, with the default converter, `Authentication` is **`BearerTokenAuthentication`**:

```java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BearerMetadataController {

    @GetMapping("/api/me/client")
    public String clientId(BearerTokenAuthentication authentication) {
        Object id = authentication.getTokenAttributes().get("client_id");
        return id instanceof String value ? value : "";
    }
}
```

Advantage: `getTokenAttributes()` provides quick access to introspection metadata.

Disadvantages:

- Code is **tightly coupled to a concrete authentication type**.
- A custom `OpaqueTokenAuthenticationConverter` may produce a different `Authentication` type.
- Never call getters returning raw access tokens/credentials just to construct DTOs.
- `getTokenAttributes()` **does not mean exposing the entire map as JSON is allowed**.
- Depending on grant and AS, `client_id` may exist while `sub` is not an end user.

**Only use the concrete type when the system has a contract and tests proving it is present.** If only the principal is needed, prefer the `OAuth2AuthenticatedPrincipal` interface.

## 9. Approach 4 — Standard Java `Principal`

Spring MVC can inject `java.security.Principal` directly:

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BasicIdentityController {

    @GetMapping("/api/me/name")
    public String name(Principal principal) {
        return principal.getName();
    }
}
```

**Main meaning:** `Principal` provides a **configured representative name**, usually reflecting `Authentication#getName()`. With default opaque tokens, Spring Security notes `getName()` is mapped from `sub` **if present**. It is **not** proof of username, email, or permissions.

### Comparison

| Approach | What it retrieves | Suitable when |
|---|---|---|
| `Principal principal` | `getName()` | Only needing the identity name at interface level |
| `Authentication authentication` | Name, principal, authorities | Needing general permissions/context |
| `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` | Opaque token principal metadata | Needing controlled `sub`/`client_id`/`aud` |
| `BearerTokenAuthentication authentication` | Opaque-specific token attributes | Controller intentionally tied to opaque defaults |
| `SecurityContextHolder` | Manual context | Code outside MVC argument injection, needing thread context protection |

**Risk:** A `Principal` from session login is not necessarily identical to a principal from OAuth Bearer. For APIs requiring **Bearer-only**, properly configure the chain and allowed authentication schemes before trusting identity types.

## 10. Approach 5 — `@CurrentSecurityContext`

`@CurrentSecurityContext` can inject `SecurityContext` or a part of it via an expression into a parameter:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ContextController {

    @GetMapping("/api/me/authentication-name")
    public String authenticationName(
        @CurrentSecurityContext(expression = "authentication")
        Authentication authentication
    ) {
        return authentication.getName();
    }
}
```

**When to use?** Can be helpful if a controller needs `Authentication`/context and wants an explicit annotation, or if the application has a specialized argument resolver.

**Do not use annotations to skip authorization.** On a public route, `auth` may be null or anonymous. If the system expects `@AuthenticationPrincipal` and the resolver isn't working, inspect Spring MVC/Security integration; `@CurrentSecurityContext` is not a "shortcut" to invent identity.

## 11. `@AuthenticationPrincipal(expression = ...)` to extract attributes

Spring Security supports SpEL expressions with the **principal as root object**:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@GetMapping("/api/me/subject-id")
public String subjectId(
    @AuthenticationPrincipal(expression = "attributes['sub']")
    String subject
) {
    return subject;
}
```

With `OAuth2AuthenticatedPrincipal`, `getAttributes()` holds claims from introspection. This is a concise way to read `sub`, but carries risks:

- If the principal is not an `OAuth2AuthenticatedPrincipal` or lacks an `attributes` property, the expression may fail.
- If `sub` does not exist, the result may be null.
- If `sub` is not a String, type conversion/type mismatch errors may occur.
- SpEL does not verify identity itself; it only **reads existing data**.
- Never construct expressions from caller-supplied strings (`?field=...`) to access arbitrary attributes.

**Recommendation:** For sensitive endpoints or multiple identity modes, inject a typed principal and use a **schema-checking mapper** instead of placing complex logic in annotation expressions.

## 12. `errorOnInvalidType`, null, and anonymous principals

`@AuthenticationPrincipal` supports `errorOnInvalidType`:

```java
@GetMapping("/api/me")
public MeResponse me(
    @AuthenticationPrincipal(errorOnInvalidType = true)
    OAuth2AuthenticatedPrincipal principal
) {
    return meService.fromPrincipal(principal);
}
```

Setting `true` surfaces type mismatch errors clearly instead of silently returning `null` in certain resolver configurations. However:

- **It does not replace `authenticated()`** or scope rules.
- It **does not guarantee mandatory `sub`/`aud` are present**.
- It **does not turn an anonymous principal into an OAuth2 principal**.
- Type mismatch errors are configuration/contract errors, **not a reason to permit the request**.
- Design proper exception mapping rather than letting unnecessary 500s escape or logging credential objects.

### `permitAll()` endpoints

```java
@GetMapping("/public/status")
public PublicStatus status(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    boolean hasBearerPrincipal = principal != null;
    return new PublicStatus("ok", hasBearerPrincipal);
}
```

This illustrates optional identity only. **An invalid Bearer token on a public route may still be rejected by filters before the controller runs**. Never use `principal == null` to grant access to private data.

## 13. `sub` does not equal email or username

In OAuth, `sub` is usually a **subject identifier** per AS/profile, not necessarily a human-readable user name. It may be:

```text
sub = "user-123"
sub = "6f1e0d92-...-opaque-reference"
sub = pairwise pseudonymous identifier
```

### Things not to infer

- `sub` is **not necessarily an email**.
- `sub` is **not necessarily an internal system username**.
- `sub` is **not a tenant ID**.
- `sub` is **not an application role**.
- `sub` may be **absent** in certain grants/profiles, or may not represent a human.
- `sub=user-123` at issuer A is **not automatically the same person** as `sub=user-123` at issuer B.

### Identity key to consider

```text
issuer / trust domain + subject
[+ tenant context, khi domain/AS profile yêu cầu]
```

**If AS does not return `iss`:** RS can know the trusted AS source from **authenticated introspection configuration**, using that trust anchor in identity mapping. Never take the issuer from a client-declared `X-Issuer` header or query string.

## 14. `client_id` and the client credentials grant

For machine-to-machine:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

There may be **no user `sub`**. Thus a controller/endpoint writing:

```java
String subject = principal.getAttribute("sub").toString();
```

may throw `NullPointerException` or mistakenly assume the actor is a user.

### Distinguishing two caller kinds

| Caller | Identity source | Authorization to consider |
|---|---|---|
| End-user/BFF delegated token | User-bound `sub`, plus `client_id` | User, tenant, scope, ACL |
| Client credentials M2M | `client_id`/workload identity per contract | Client, service role, tenant binding, scope, ACL |
| Token exchange/on-behalf-of | Principal may carry actor/delegation metadata | Grant/actor/subject/tenant per profile |
| Session-authenticated browser | Session principal | Dedicated session authentication/CSRF/tenant policy |

**Do not assign user identity `sub=client_id` to "avoid null"** unless defined by the AS contract. When business logic accepts only human-user tokens, reject M2M tokens via validators/policies before the controller acts.

## 15. Principal attributes are authentication data, not automatically disclosed

A principal may carry:

```json
{
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "tenant_id": "tenant-a",
  "exp": 1924992000,
  "ip": "192.0.2.10"
}
```

Not every field should be returned to the client. Data may contain:

- Pseudonymous subjects enabling behavioral linkability.
- `client_id` exposing applications/partners.
- Scopes revealing internal permissions.
- Audiences revealing resource topology.
- Tenant IDs and access metadata.
- IP/device/geolocation if returned by AS.
- Extension claims not meant for API disclosure.

**Do not do:**

```java
@GetMapping("/api/me")
public Map<String, Object> me(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return principal.getAttributes(); // RỦI RO: phơi toàn bộ metadata
}
```

**Build an allowlisted response DTO**. Even if you have permission to read metadata for authorization, the caller does not necessarily have permission to view all metadata.

## 16. Controller response DTO: return only necessary fields

A stable response example:

```java
public record MeResponse(
    String displayId,
    String kind,
    String tenantLabel
) {}

@RestController
public class MeController {

    private final MeProjection projection;

    public MeController(MeProjection projection) {
        this.projection = projection;
    }

    @GetMapping("/api/me")
    public MeResponse me(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        return projection.toPublicResponse(principal);
    }
}
```

`MeProjection` is an application bean to implement:

```java
@Component
public final class MeProjection {

    public MeResponse toPublicResponse(
        OAuth2AuthenticatedPrincipal principal
    ) {
        // Demo response tối giản. Production cần privacy policy rõ.
        Object sub = principal.getAttribute("sub");
        if (!(sub instanceof String subject) || subject.isBlank()) {
            throw new IllegalArgumentException(
                "Required subject metadata missing");
        }

        return new MeResponse(
            subject,
            "user",
            "current"
        );
    }
}
```

**Demo limitations:** Exposing `sub` is only appropriate when permitted by contract; `kind="user"` must be verified from the token profile, not hardcoded if the endpoint allows M2M. `tenantLabel="current"` is a demo label containing no real tenant ID, **not a tenant check**. In production, obtain a validated caller context, identify the actor kind, and return only approved fields.

### Separating security principal from public DTO

```text
OAuth2AuthenticatedPrincipal  (internal, sensitive)
        ↓ validated mapping & privacy policy
CurrentCallerContext         (internal, minimal identity)
        ↓ projection
MeResponse                   (external, allowlisted)
```

Do not return raw `Authentication`, the token attributes map, or `SecurityContext` in JSON responses.

## 17. Reading scopes from `GrantedAuthority` instead of assuming claim types

An introspection response may represent `scope` as a string per the RFC, yet Spring Security may **normalize** metadata inside the principal into a different data type. Therefore reading directly:

```java
String scopes = (String) principal.getAttribute("scope");
```

can fail with `ClassCastException` across versions/implementations.

### Clear way when checking application permissions

```java
import org.springframework.security.core.Authentication;

boolean canReadOrders(Authentication authentication) {
    return authentication.getAuthorities().stream()
        .anyMatch(authority ->
            "SCOPE_orders:read".equals(authority.getAuthority())
        );
}
```

However, **do not make the function above the sole protection layer in the controller**. Use HTTP authorization or method security to block before the handler:

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

### Distinctions

| Data | Example | Meaning |
|---|---|---|
| `scope` in introspection | `orders:read` | Token permission reported by AS |
| `GrantedAuthority` in Spring | `SCOPE_orders:read` | Mapped permission representation for authorization |
| `ROLE_ADMIN` | `ROLE_ADMIN` | Application role if granted from a trusted source |
| Object ACL | User A may read Order 42 | Permission per business data |

**`SCOPE_orders:read` does not prove the user owns every order**; it only passes coarse-grained authorization.

## 18. The controller should not be the first place checking token audience

An access token issued for `billing-api` might carry a scope sharing a name with `orders-api`. Checking only `SCOPE_orders:read` inside the controller does not ensure the token has the right **audience**.

### Checking at the authentication boundary

```text
AS / introspection:
  active=true
  issuer=https://auth.example.com
  audience=[orders-api]
  scope=orders:read
  exp=...

Resource Server:
  verify AS/trust anchor and protocol
  require issuer / intended audience / time validity
  map SCOPE_orders:read
  check HTTP authorization
  expose validated principal to controller
```

**RFC 7662 does not require all `iss`/`aud`/`exp` fields to appear in every response**, so RS must establish a metadata contract with AS. If audience is a mandatory condition and lacks sufficient evidence, **deny**—do not let it through because the scope looks valid.

### An illustrative audience-verifying wrapper

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersBoundIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String resourceAudience;

    public OrdersBoundIntrospector(
        OpaqueTokenIntrospector delegate, String resourceAudience
    ) {
        this.delegate = delegate;
        this.resourceAudience = resourceAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate must validate token through a trusted AS first.
        OAuth2AuthenticatedPrincipal validated = delegate.introspect(token);

        Object aud = validated.getAttribute("aud");
        boolean matches =
            aud instanceof String value
                ? resourceAudience.equals(value)
                : aud instanceof Collection<?> values
                    && values.stream().anyMatch(resourceAudience::equals);

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong resource audience");
        }

        return validated;
    }
}
```

**Snippet scope:** This is an audience-only wrapper; production also needs issuer/trust, `exp`/`nbf` per contract, tenant, client constraints, sender proof, and exception handling. It **must not** create a principal when delegate introspection fails.

### Why not handle everything with `if` statements inside controllers?

- Easy for one controller to forget to check audience.
- HTTP/method authorization may already process requests earlier.
- Domain services are invoked from many paths outside controllers.
- Invalid tokens should never reach controllers.
- Logging/principal projection could start before metadata validation if poorly designed.

**A unified validator prior to constructing authentication helps enforce the trust boundary cleanly.**

## 19. `CurrentCallerContext` pattern for the domain layer

Instead of passing the entire `OAuth2AuthenticatedPrincipal` or `Authentication` down to every service, convert it into an **immutable, minimal context**.

```java
public record CurrentCallerContext(
    String issuer,
    String subject,
    String clientId,
    String tenantId
) {}
```

Illustrative factory for an **endpoint accepting only end-user delegated tokens**:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class CurrentCallerFactory {

    public CurrentCallerContext from(
        OAuth2AuthenticatedPrincipal principal
    ) {
        return new CurrentCallerContext(
            requireString(principal, "iss"),
            requireString(principal, "sub"),
            requireString(principal, "client_id"),
            requireString(principal, "tenant_id")
        );
    }

    private static String requireString(
        OAuth2AuthenticatedPrincipal principal, String field
    ) {
        Object value = principal.getAttribute(field);

        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                "Required authenticated metadata missing: " + field
            );
        }
        return text;
    }
}
```

**Very important limitations:**

- The sample assumes AS returns `iss`/`sub`/`client_id`/`tenant_id` with matching types; this is **not a mandatory standard schema for every opaque token**.
- `tenant_id` **must be verified** against tenant membership/domain policy, not merely checked for non-emptiness.
- `iss` should come from authenticated introspection/trust anchor, not from a request header.
- For client-credentials tokens without `sub`, use a **different factory** or an actor model distinguishing user/workload rather than creating a fake user.
- The illustrative exception should be mapped to a classified error without **logging the entire principal**.
- This mapper helps restrict data, **not replace authorization**.

### Why separate the context?

- Services do not depend directly on `SecurityContextHolder`.
- Easy to unit test with explicit subject/tenant.
- Reduces accidental passing of raw tokens or PII.
- Reduces mistakes when moving code to async/message processing.
- Forces the architecture to define actor kinds and required fields.

## 20. Explicit caller classification: user vs workload

An API can receive both delegated user tokens and client-credentials tokens. An actor-distinguishing model is recommended:

```java
public sealed interface CallerIdentity
    permits UserCaller, ServiceCaller {}

public record UserCaller(
    String issuer, String subject, String tenantId
) implements CallerIdentity {}

public record ServiceCaller(
    String issuer, String clientId, String tenantId
) implements CallerIdentity {}
```

**These are application-defined domain types**, not Spring Security classes. Domain policies need to verify token profile and claim provenance before deciding the caller kind.

### Example

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "orders-api",
  "tenant_id": "tenant-a"
}
```

There is no `sub`. A `POST /api/orders` handler may allow this workload to create orders under an **allowlisted client** and tenant policy; whereas `GET /api/me/user-profile` may **reject** it, because the API is valid only for end-user identities.

### Do not infer actor type solely from an absent field

A user token might lack `sub` due to AS misconfiguration; a workload token might carry `sub` per provider profile. Rely on the **AS token type/grant/client registration contract**, not just `sub != null`. If this information is required and lacks trusted proof, fail closed.

## 21. Do not let clients specify the "effective principal" via requests

An **IDOR / broken object-level authorization** bug:

```java
@GetMapping("/api/users/{userId}/orders")
public List<OrderDto> getOrders(@PathVariable String userId) {
    return repository.findOrdersByUserId(userId); // RỦI RO
}
```

If the route only requires `SCOPE_orders:read`, user A can change `userId=user-B` and read B's orders.

### Right way to use the principal

```java
@GetMapping("/api/me/orders")
public List<OrderDto> myOrders(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = currentCallerFactory.from(principal);
    return ordersService.getAuthorizedOrders(caller);
}
```

`ordersService.getAuthorizedOrders` must query bound to tenant and subject/ACL **on the server**. Do not just rename the endpoint from `/users/{id}` to `/me` and then query all data.

### When an admin queries another person

If an admin endpoint has parameter `targetUserId`, that is the **target resource**, not the caller principal. You need:

- Admin/management authority with the right scope and audience.
- Admin's tenant scope.
- Purpose/approval if data is sensitive.
- Permission on the target user.
- Auditing of the access event.
- Never replace `Authentication#getPrincipal()` with the target user just to make code "simpler."

**Caller principal and the subject of the accessed object are two different roles.**

## 22. Domain authorization in services, not just in controllers

Example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;
    private final OrderPolicy policy;

    public OrderQueryService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(
        CurrentCallerContext caller, String orderId
    ) {
        if (!policy.canRead(caller, orderId)) {
            throw new AccessDeniedException("Order access denied");
        }
        return orders.findVisibleOrder(caller, orderId);
    }
}
```

`OrderRepository`, `OrderPolicy`, and `OrderDto` are **assumed domain interfaces/types**. `findVisibleOrder` must enforce the same tenant/ownership in the database/query to avoid TOCTOU and race conditions; checking first and then running an unconstrained query can still leak data.

### Two layers of protection

1. `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` checks authority **at the service layer** when Spring method interception is enabled.
2. `policy.canRead(caller, orderId)`/repository checks **permission for the specific record**.

**`@EnableMethodSecurity` is needed** along with tests of actual interception; self-invocation in the same bean can bypass proxy-based advice. Do not rely on `@PreAuthorize` to verify `issuer/audience` if RS did not enforce them beforehand.

### Annotation directly with object-level policy

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderAccess.canRead(authentication, #orderId)"
)
public OrderDto read(String orderId) {
    return repository.findAuthorized(orderId);
}
```

`orderAccess` is an application bean designed to check authority, issuer, tenant, and ACL from the trusted principal. Build with compiler parameter metadata or `@P` annotations when using `#orderId`. Never trust a client-passed boolean to replace `orderAccess`.

## 23. Tenant isolation when the principal has `tenant_id`

AS may return `tenant_id=tenant-a`, yet having that claim alone does not guarantee every Order of tenant A is visible to the user.

```text
Caller:
  issuer = auth-main
  sub = user-123
  tenant = tenant-a
  authority = SCOPE_orders:read

Order 42:
  tenant = tenant-a
  owner = user-999
  visibility = private

Decision:
  DENY if caller is not owner and has no explicit delegated permission
```

### Policies to consider

| Check | Why |
|---|---|
| Issuer/trust domain | Avoid mixing identities from different ASs |
| Audience | Token must be intended for Orders API |
| Scope | Has permission for the read operation category |
| Tenant membership | Subject is permitted to operate within the tenant |
| Owner/ACL | Order belongs to caller or appropriate delegated permission |
| Resource state | Whether Order is locked/deleted/hidden |
| Audit/purpose when sensitive | Proves who accessed what and why |

**Do not accept client-declared `X-Tenant`** as permission. If a request allows choosing an active tenant, verify the requested tenant is in **allowed tenants** from a trusted policy source; never let headers override principal/AS metadata.

### Preventing leaks via pagination

```sql
-- Minh họa query ràng buộc dữ liệu theo server-verified context.
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
ORDER BY created_at DESC
LIMIT :validated_limit;
```

Parameters come from **validated caller context**, never directly taking `tenant_id` from a query string. Many apps have ACLs more complex than owner equality; queries must use corresponding predicates. Counts/page tokens must also not leak record counts of other tenants.

## 24. Custom `@CurrentSubject` annotation for cleaner controllers

Spring MVC integrates `@AuthenticationPrincipal` and supports creating **meta-annotations**:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@Documented
@AuthenticationPrincipal(
    expression = "attributes['sub']",
    errorOnInvalidType = true
)
public @interface CurrentSubject {}
```

Usage:

```java
@GetMapping("/api/me/subject")
public String currentSubject(@CurrentSubject String sub) {
    if (sub == null || sub.isBlank()) {
        throw new IllegalStateException("Subject required for this API");
    }
    return sub;
}
```

**Must understand accurately:**

- The annotation only reads the existing `Authentication#getPrincipal()` from the security context.
- It **does not perform authentication** and **does not replace authorization**.
- It assumes the principal has `attributes` like `OAuth2AuthenticatedPrincipal`.
- An M2M-only or mixed-mode API should not use `@CurrentSubject` if `sub` is not guaranteed.
- Do not accept expressions from user input parameters.
- The identifier needs issuer/trust domain (and tenant when present) at the domain layer; a bare String `sub` is easily confused.
- Newer Spring Security versions also support parameterized annotation template expressions; use only when needed and after review because more dynamic expressions are harder to audit.

### When is a custom annotation useful?

When many controllers share the **same trust/identity contract**, need to read one stable field, and have route/security tests ensuring that field is present. With multiple issuers, multiple grants, and varying compliance rules, a **typed `CurrentCallerContext`** is usually clearer.

## 25. Null principals and anonymous requests

Some public routes have `permitAll()` and no Bearer token. Inside them:

```java
@GetMapping("/public/catalog")
public CatalogResponse catalog(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    if (principal == null) {
        return publicCatalog();
    }
    return catalogForAuthenticatedCaller(principal);
}
```

This is an example of **optional personalization**. Because `BearerTokenAuthenticationFilter` may validate a token **if the request sends a Bearer value**, an invalid token on a public route can still be rejected before the controller is called. `permitAll()` does not mean "every Authorization header is ignored."

### Anonymous tokens

`AnonymousAuthenticationFilter` may set an `AnonymousAuthenticationToken`. Inside a controller:

- `Authentication != null` is **insufficient** to confirm a user logged in.
- `authentication.isAuthenticated()` alone can also mislead without considering anonymous semantics.
- `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` may return null when the principal type does not match.
- Use HTTP/method policies `authenticated()` and authorization trust resolvers rather than manually casting anonymous to an OAuth2 principal.

**Never create a default principal `sub="anonymous"` with business authorities.** If an endpoint needs a valid user/workload, the route must require auth and reject missing metadata.

## 26. Distinguishing 401 and 403 before the controller runs

| Situation | Authentication achieved? | Common result |
|---|---|---|
| No Bearer on Bearer-only protected route | No | 401 with `WWW-Authenticate: Bearer` |
| Bearer token does not exist / AS confirms inactive | No | 401 `invalid_token` |
| Bearer expired/revoked | No | 401 per validation |
| Token active yet `orders:read` missing | Yes | 403/`insufficient_scope` when appropriate |
| Token active with scope yet `aud` wrong | Resource token validation fails | Usually 401, does not enter controller |
| Token active and right scope yet Order in another tenant | Yes, but domain authz denies | 403/404 per policy |
| AS introspection timeout, cache miss | Unknown | Fail closed; possibly 503 per handler |
| Public `permitAll()` without token | Auth may not be needed | Controller runs if no other filter blocks |

**HTTP codes depend on filter chains/error handlers; this is a principle-based classification.** Do not map everything to 401 and force clients to refresh tokens, and do not turn AS timeouts into "token expired."

### For the controller

If the route is properly protected, business code **does not need to handle raw invalid tokens**, since Spring Security blocked them earlier. The controller still needs to handle **missing optional metadata** and **domain permissions**.

## 27. Metadata `exp`, revocation, and principal lifespan

An `OAuth2AuthenticatedPrincipal` is a **snapshot of metadata at the time the token was authenticated**. Retaining a principal instance forever does not keep it valid.

```text
10:00:00  Token T introspected active=true, scope=orders:read
10:00:05  Resource Server tạo BearerTokenAuthentication A
10:00:10  AS revoke T
10:00:15  Một RS cache vẫn có thể còn metadata positive
10:00:30  Cache TTL hết, RS hỏi lại AS và nhận active=false
```

### Consequences when controllers use the principal

- Within an HTTP request that passed authentication, the principal reflects the validation policy at that moment.
- When a token expires/revokes **afterward**, new requests must be verified per cache TTL/invalidation.
- **Do not store `OAuth2AuthenticatedPrincipal` in a singleton** to reuse for another person's request.
- Do not put `Authentication` into a thread/global cache as "current user."
- Do not let domain ACLs rely on a principal snapshot extending beyond policy limits.
- Do not treat `getAuthorities()` as immutable forever; role/tenant access can change.
- Set an SLO for how fast RS starts rejecting revoked tokens if positive caching is used.

**Revocation does not make an already-instantiated Java principal object vanish instantly.** Token validation lifecycle and caching must be designed.

## 28. Introspection caching and caller identity freshness

Some systems cache introspection results to reduce network latency.

### What must be bounded

```text
cache_ttl <= configured maximum
cache_ttl <= trusted token expiration - safety margin
cache_ttl <= additional policy freshness bound (if applicable)
```

For each request:

- Verify a token is present and matches context.
- Use a **verified** cache entry still within TTL if policy allows.
- Never use a `null`/empty cache key that returns the previous request's principal.
- Never use AS A's issuer metadata for AS B's token.
- Never use another audience's cached metadata for Orders API.
- If mTLS/DPoP-bound token, still verify the **current sender proof**, even on a cache hit.
- During AS outage with no valid cache, **fail closed**; do not construct a default principal.
- **Introspection metadata** can be cached; however, domain ACL/tenant membership needs its own freshness policy.

### Safe storage

Do not use raw bearer tokens as Redis keys visible in logs/metrics; if correlation is needed, consider an HMAC fingerprint with a dedicated key and restricted access. Fingerprints are also behavior-tracking metadata requiring bounded scope and retention.

## 29. Do not write raw principals, Authentication, or tokens to logs

Wrong example:

```java
log.info("controller principal={}", principal);
log.debug("auth={}", authentication);
log.info("client token={}", request.getHeader("Authorization"));
```

Even if `toString()` does not print the token in one version, **do not rely on that behavior** for data protection. Future versions/custom types may print attributes or credentials.

### Alternative logging

```json
{
  "event": "orders.read.authorized",
  "route": "/api/orders/{id}",
  "issuer_ref": "auth-main",
  "subject_ref": "pseudo-sub-7f",
  "tenant_ref": "tenant-a",
  "result": "allow",
  "request_id": "req-730a"
}
```

This is only an illustrative schema. `subject_ref`/`tenant_ref` also require access controls, retention, and pseudonymization where appropriate. **Do not log raw tokens/refresh tokens/client secrets, unnecessary PII, or raw introspection responses**.

### Error classification

- `auth.missing`: request has no Bearer.
- `auth.invalid`: AS/validator concludes inactive.
- `auth.wrong_audience`: resource policy rejects.
- `authz.insufficient_scope`: authentication exists yet lacks authority.
- `authz.object_denied`: domain ACL denies.
- `auth.introspection_unknown`: AS/network/schema failure.

Do not log `expired`/`revoked` without detailed evidence; RFC 7662 `active:false` does not distinguish all causes on its own.

## 30. Calling downstream APIs: principal is not an access token

A controller may need to call the Billing API. `principal.getAttributes()` contains metadata, yet **is not a credential for calling another API**.

```text
Incoming token T:
  aud = orders-api
  scope = orders:read

Orders controller wants Billing API:
  Billing API requires billing audience and billing scopes
```

**Do not grab the token from `BearerTokenAuthentication` and forward it blindly to Billing**, especially when the token only has the Orders audience. You need:

- A token issued for the exact Billing audience or **token exchange**/on-behalf-of if supported by AS and architecture.
- The Orders service's own client credentials if calling under service identity.
- Scope, tenant/actor delegation, and user consent/authorization per contract.
- Do not put tokens into logs, URLs, or exceptions.

### BFF

If the browser holds only a session cookie, BFF holds OAuth access tokens server-side. Downstream RS can receive a Bearer token from BFF, build an opaque principal, and check scopes. Do not force the browser to expose raw access tokens just to conveniently read `Principal` in a controller.

**`Principal` is data about the caller, not a license to reuse a credential outside its audience.**

## 31. SecurityContext lifecycle and async tasks

Spring Security Servlet typically uses **`SecurityContextHolder` per thread/request**. When code spawns new threads or runs async tasks, context does not automatically carry over to other threads under every configuration.

### Anti-pattern

```java
CompletableFuture.runAsync(() -> {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    // Có thể null, context lạ hoặc không khớp request.
});
```

### Two reasonable approaches

**Approach A — Pass a minimal context DTO (usually easier to audit):**

```java
@GetMapping("/api/orders/summary")
public CompletableFuture<SummaryDto> summary(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = currentCallerFactory.from(principal);
    return orderSummaryService.computeAsync(caller);
}
```

`OrderSummaryService` is a domain service that must verify identity transport and check appropriate permissions; **do not pass raw tokens** or full `Authentication` unnecessarily.

**Approach B — Use Spring Security concurrency helpers** like `DelegatingSecurityContextExecutor`/`DelegatingSecurityContextRunnable` when the work truly needs the security context. Exact lifecycle/cleanup and tests are required. Do not use global `MODE_INHERITABLETHREADLOCAL` as a "quick fix" for thread pools, due to context leakage risks.

### Background jobs without an HTTP request

Message handlers, scheduled jobs, or workers should not pretend to be the previous user. Use **workload identity** or an explicit authorized context granted with authority, along with audit provenance of the user action if needed. A serialized copy of a principal does not replace identity validation in another service.

## 32. Servlet Spring MVC and Reactive WebFlux differ

With **Spring WebFlux**, `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` can also be injected into controllers, but security context is managed via **Reactor Context**, not Servlet ThreadLocal `SecurityContextHolder` under legacy assumptions.

| Topic | Servlet MVC | Reactive WebFlux |
|---|---|---|
| HTTP Security | `HttpSecurity` / `SecurityFilterChain` | `ServerHttpSecurity` / `SecurityWebFilterChain` |
| Opaque introspection | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Principal resolver | `@AuthenticationPrincipal` in MVC | `@AuthenticationPrincipal` in reactive controller |
| SecurityContext | Servlet request/thread context | Reactor context |
| HTTP testing | `MockMvc` | `WebTestClient` |
| Blocking code | Usually fits servlet thread pool | Avoid blocking event loop |

Illustrative WebFlux example:

```java
@GetMapping("/api/me/subject")
public Mono<String> subject(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    Object value = principal.getAttribute("sub");
    if (!(value instanceof String sub) || sub.isBlank()) {
        return Mono.error(
            new IllegalStateException("Subject claim missing")
        );
    }
    return Mono.just(sub);
}
```

**Do not treat this as complete code for a production reactive app**: the route must be protected by `SecurityWebFilterChain`, a reactive introspector, audience/tenant policy, and response projection. Do not transfer `Authentication` across self-managed threads via a global ThreadLocal.

## 33. JWT/OIDC logins do not automatically use the same principal type

The same Spring MVC controller with different authentication modes produces **different principal types**:

| Mode | Common principal | How to read metadata |
|---|---|---|
| Opaque Resource Server | `OAuth2AuthenticatedPrincipal` | `getAttribute("sub")` or `getAttributes()` |
| JWT Resource Server | `Jwt` | `getClaim("sub")`/`getSubject()` |
| `oauth2Login()` | `OAuth2User` | `getAttribute(...)` |
| `oidcLogin()` | `OidcUser` | `getIdToken()` / claims |
| Username/password | `UserDetails` or custom principal | `getUsername()` / domain fields |
| Anonymous request | Anonymous marker, null typed principal | Do not assume an identity |

**Common mistake:**

```java
// SAI VỚI OPAQUE RESOURCE SERVER MẶC ĐỊNH:
@GetMapping("/api/me")
public String sub(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject(); // jwt có thể null!
}
```

**Right for opaque default:**

```java
@GetMapping("/api/me")
public String sub(
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return (String) principal.getAttribute("sub");
}
```

The second snippet is concise per Spring documentation; production needs type/null checks and policies on identity disclosure as noted.

### Do not try to parse opaque tokens as JWTs

Opaque strings have no self-contained claims contract. If one looks like three dot-separated parts like a JWT, **do not decode an unverified payload and treat it as a principal**. Only use AS introspection or validation explicitly defined by token profile/trust.

## 34. Testing controllers with MockMvc `opaqueToken()`

Spring Security Test provides the **`opaqueToken()` request post-processor** to create a mock `BearerTokenAuthentication`, with `OAuth2AuthenticatedPrincipal` and authorities. It is suitable for testing Spring MVC argument injection and authorization without a real AS.

Controller example:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SubjectController {

    @GetMapping("/api/me/subject")
    public String currentSubject(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
    ) {
        Object sub = principal.getAttribute("sub");
        return sub instanceof String value ? value : "";
    }
}
```

Test with Spring MVC:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

class SubjectControllerTest {

    @Autowired MockMvc mockMvc;

    @Test
    void injectsPrincipalWithSubject() throws Exception {
        mockMvc.perform(get("/api/me/subject")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "user-123"))))
            .andExpect(status().isOk())
            .andExpect(content().string("user-123"));
    }
}
```

**Test skeleton requires a test context**, e.g., `@SpringBootTest` + `@AutoConfigureMockMvc` or `@WebMvcTest` with appropriate security configuration. If the test controller is not registered or has different method/domain policies, adjust fixtures for the expected 200.

### What does this test prove?

- `@AuthenticationPrincipal` actually resolves `OAuth2AuthenticatedPrincipal`.
- The controller reads `sub` properly from the principal placed in the simulated `SecurityContext`.
- Response projection matches the fixture.

### What does it NOT prove?

- The credential was introspected by AS or the token is `active:true`.
- URI/credentials/TLS to the introspection endpoint are right.
- Issuer/audience/expiration wrappers actually ran.
- Real AS-issued revocation, caching, sender-binding, and roles.

**`opaqueToken()` creates a mock principal; it does not call AS.** Separate integration tests with a raw Bearer header are mandatory.

## 35. Testing authorities, custom principals, and missing scopes

To test a route requiring `SCOPE_orders:read`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void validReadScopeCanPassHttpRule() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isOk());
}

@Test
void unrelatedScopeIsForbidden() throws Exception {
    mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing:read"))))
        .andExpect(status().isForbidden());
}
```

**Condition:** The test has route `/api/orders/42` with Order 42 existing, and domain ACL permitting the positive case's caller. Without the fixture, `404` may be a valid result and the test must be designed differently.

### Testing custom principals

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal custom =
    new DefaultOAuth2AuthenticatedPrincipal(
        "display-name-not-equal-sub",
        Map.of(
            "sub", "user-123",
            "client_id", "orders-bff",
            "tenant_id", "tenant-a"
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mockMvc.perform(get("/api/me/subject")
    .with(opaqueToken().principal(custom)))
    .andExpect(status().isOk())
    .andExpect(content().string("user-123"));
```

**Meaning:** `principal.getName()` can differ from `principal.getAttribute("sub")` if customized by the application. Do not use a display name in place of a namespaced issuer/tenant identity key.

Also test missing/null/wrong-type `sub`, M2M `client_id`, a different principal type from `oauth2Login()`, and `@AuthenticationPrincipal(errorOnInvalidType=true)` to ensure schema/type errors never turn into access grants.

## 36. Integration test: raw Bearer → introspection → controller

To test the real authentication pipeline, send the header:

```http
GET /api/me/subject HTTP/1.1
Host: localhost
Authorization: Bearer opaque-test-123
```

**Two distinct test levels:**

| Level | Approach | What it verifies |
|---|---|---|
| **Filter wiring** | Test-specific mock `OpaqueTokenIntrospector` + raw Bearer header | Filter calls the right bean, creates Authentication, and MVC injects properly |
| **AS contract** | Mock HTTP AS + production introspector/wrappers | HTTP credentials/response parsing, `active`, issuer/aud, error paths, timeouts |
| **Domain integration** | DB/test data tenant A/B, principal from filter | Scope + ownership/ACL do not leak data |
| **Production smoke** | Synthetic token through real ingress/gateway/RS/AS test tenant | End-to-end routing/TLS/headers/audience/authorization |

**Pseudocode** example to illustrate wiring:

```java
// Pseudocode: giả định Spring Test context, Mockito,
// @MockitoBean hoặc TestConfiguration tương thích,
// helpers và controller fixtures tồn tại.
@Test
void rawBearerUsesConfiguredIntrospector() throws Exception {
    when(introspector.introspect("opaque-test-123"))
        .thenReturn(testPrincipalWithAttributes(
            "user-123", "orders-bff", "tenant-a", "SCOPE_orders:read"));

    mockMvc.perform(get("/api/me/subject")
            .header("Authorization", "Bearer opaque-test-123"))
        .andExpect(status().isOk())
        .andExpect(content().string("user-123"));

    verify(introspector).introspect("opaque-test-123");
}
```

`testPrincipalWithAttributes` is a **hypothetical helper**, not a Spring API. If the chain specifies `.introspector(explicitBean)`, mocking a different bean of the same type **will not necessarily be used**. Test bean selection matching production configuration.

### Mandatory negative test

```text
Authorization: Bearer invalid-token
AS stub: {"active":false}

Expected:
  401 / no authenticated principal
  Controller/service handler not invoked
  No Order data or side effect
  No raw token in log/error payload
```

**Never use `@WithMockUser` or `opaqueToken()` and consider AS tested.**

## 37. Two business scenarios around principals

### Scenario A — IDOR despite having a valid principal

AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-a",
  "client_id": "orders-bff",
  "tenant_id": "tenant-a",
  "scope": "orders:read",
  "aud": "orders-api"
}
```

Caller sends `GET /api/orders/9901` while Order 9901 belongs to `tenant-b` and `user-b`.

**Bug:**

```java
@GetMapping("/api/orders/{id}")
public OrderDto read(
    @PathVariable String id,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    return orders.findById(id).orElseThrow(); // Không kiểm ACL!
}
```

Having `SCOPE_orders:read` lets the request pass the HTTP scope check, yet it **has no permission on Order 9901**. That is broken object-level authorization.

**Fix:**

```java
@GetMapping("/api/orders/{id}")
public OrderDto read(
    @PathVariable String id,
    @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal
) {
    CurrentCallerContext caller = callerFactory.from(principal);
    return ordersService.findAuthorizedOrder(caller, id);
}
```

`findAuthorizedOrder` must enforce tenant/owner/ACL inside a trusted service/repository query. It may return 403 or 404 per anti-enumeration policy, but **never return tenant B's data**.

### Scenario B — Client credentials lacking user `sub`

AS returns:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "scope": "orders:write",
  "aud": "orders-api",
  "tenant_id": "tenant-a"
}
```

A user handler doing:

```java
String userId = principal.getAttribute("sub").toString();
```

will hit null or misinfer identity. **Do not fix by setting `sub=client_id`** arbitrarily. Instead separate:

- User-profile endpoints require a **delegated user token** with `sub` and matching policy.
- Workload endpoints use **client ID/identity** from the verified grant, along with scope and tenant policy.
- If a worker acts on behalf of a user, a trusted **delegation contract** is required; never accept a caller-declared `X-On-Behalf-Of`.

## 38. Test matrix of 64 test cases for principals in controllers

Each case should pick the appropriate unit/MockMvc/introspection/domain layer. On denial, verify **no unauthorized data, no side effects, and no token leaks**.

| # | Scenario | Expectation |
|---:|---|---|
| 1 | Valid opaque token with `sub=user-a` | Controller receives exact subject |
| 2 | Token has `client_id=orders-bff` | Reads exact client identity |
| 3 | `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` | Resolves right type in opaque default |
| 4 | `BearerTokenAuthentication` directly | Valid with default converter |
| 5 | `Authentication` directly | Reads name/authorities |
| 6 | `Principal` interface | Reads `getName()` per contract |
| 7 | `@CurrentSecurityContext` | Reads authenticated authentication |
| 8 | SpEL `attributes['sub']` | Reads String properly when schema is valid |
| 9 | Missing `sub` on user-only endpoint | Deny/mapping error per contract |
| 10 | Wrong-type `sub` number/map | No blind cast, grants no permissions |
| 11 | M2M token lacking `sub` | Does not create fake user |
| 12 | M2M token calling user-profile | Rejected per user-only policy |
| 13 | Custom principal name differing from `sub` | Do not conflate as one |
| 14 | Same `sub` across different issuers | Do not mix user identities |
| 15 | `sub` is an email-like string | Do not auto-disclose as email |
| 16 | Principal has PII/sensitive attributes | Projection exposes no excess data |
| 17 | `/me` returns raw token | Test fails |
| 18 | `/me` returns entire `Authentication` object | Privacy test fails |
| 19 | `/me` uses allowlisted DTO | Matches contract |
| 20 | Log `principal.toString()` containing PII | Redaction test fails |
| 21 | Log Authorization header | Security test fails |
| 22 | `scope` normalized to List, code casts String | Test catches type bug |
| 23 | `scope=orders:read` | Has `SCOPE_orders:read` |
| 24 | Only `orders:write` calling GET read | No access permitted |
| 25 | `SCOPE_admin` auto-mapped to `ROLE_ADMIN` | Test fails |
| 26 | Authentication includes `FACTOR_BEARER` | Do not confuse factor with scope |
| 27 | `hasRole("orders:read")` instead of `hasAuthority` | Test catches wrong prefix |
| 28 | Token `aud=billing-api` at Orders API | Does not enter controller |
| 29 | Token from unknown issuer | Does not create valid principal |
| 30 | Token missing mandatory `aud` | Deny |
| 31 | Token past `exp` | Deny |
| 32 | Revoked token and AS returns inactive | Deny per cache SLO |
| 33 | Active token, invalid tenant | Domain policy denies |
| 34 | Valid token scope, Order in another tenant | Domain policy denies |
| 35 | Order in same tenant yet different owner | ACL denies without delegation |
| 36 | Caller modifies `userId` in path | Does not turn target into caller |
| 37 | Caller self-declares `X-User-Id` | Does not alter principal |
| 38 | Caller self-declares `X-Tenant` | Does not open tenant |
| 39 | Caller self-declares `X-Role=ADMIN` | Grants no authority |
| 40 | Admin views another target user | Separates caller/target and audits |
| 41 | Protected request without Bearer | 401, handler does not run |
| 42 | Malformed Bearer request | Does not create principal |
| 43 | Inactive Bearer request | Does not invoke domain handler |
| 44 | Valid token missing required scope | Usually 403 |
| 45 | Public route without token | Null/anonymous handled properly |
| 46 | Public route with invalid Bearer | Test filter before `permitAll` |
| 47 | `errorOnInvalidType=true`, wrong principal type | Fails predictably, does not allow |
| 48 | Session `UserDetails` instead of opaque principal | No wrong cast |
| 49 | JWT principal is `Jwt` | Not treated as default OAuth2AuthenticatedPrincipal |
| 50 | OIDC principal is `OidcUser` | Uses right mode |
| 51 | `@EnableMethodSecurity` missing | Test catches non-running annotations |
| 52 | Self-invocation skips method interceptor | Test catches bypass |
| 53 | Method scope passes, domain ACL skipped | Test catches IDOR |
| 54 | Query filters by user-input tenant | Cross-tenant test fails |
| 55 | Pagination/count on another tenant | Leaks no data |
| 56 | Valid request A → missing token request B | B does not retain A's context |
| 57 | Async worker reads invalid ThreadLocal | Test detects missing/leaked context |
| 58 | Async service uses only minimal caller DTO | Forwards no excess tokens |
| 59 | Background job without HTTP principal | Dedicated workload identity |
| 60 | Positive cache past `exp` | Not permitted |
| 61 | AS timeout, cache miss | Fail closed |
| 62 | AS timeout yet fake principal created | Security test fails |
| 63 | mTLS/DPoP token missing sender proof | Deny |
| 64 | Production uses fake allow-all introspector | Startup/security tests block it |

### Sample Given–When–Then

```text
Given:
  Token T đã được AS xác minh active=true
  issuer=auth-main, sub=user-a, tenant=tenant-a
  aud=orders-api, scope=orders:read
  Order 42 thuộc tenant-b, owner=user-b

When:
  GET /api/orders/42 với Authorization: Bearer T

Then:
  Authentication và HTTP scope check có thể thành công
  Domain authorization từ chối Order 42
  Không trả record/counter/pagination của tenant-b
  Không có side effect trái quyền
  Không đưa token hoặc principal map vào audit/log
```

## 39. Implementation checklist for principals in Spring MVC controllers

### Framework and types

- [ ] Determine Servlet MVC vs WebFlux, Boot/Security versions.
- [ ] Resource Server uses `opaqueToken` and trusted AS introspection.
- [ ] Understand `OAuth2AuthenticatedPrincipal` is the default opaque principal.
- [ ] Distinguish `Principal`, `Authentication`, `BearerTokenAuthentication`, and `GrantedAuthority`.
- [ ] Have tests for `@AuthenticationPrincipal` and `@CurrentSecurityContext` if used.
- [ ] Define policies for null/anonymous/type mismatch.
- [ ] Custom authentication converters are tested with real argument resolvers.
- [ ] Do not treat `Authentication != null` as proof of login.

### Identity, tokens, and authorities

- [ ] Verify issuer/trust domain, audience, expiration, and sender binding per contract.
- [ ] Do not assume `sub` is always email, user name, or end-user.
- [ ] M2M `client_id` has a separate authorization contract.
- [ ] Identity key includes issuer+subject, tenant per domain.
- [ ] Mandatory metadata passes schema/type validation from a trusted AS source.
- [ ] Never take identity from `X-User-Id`, `X-Tenant`, or path parameters.
- [ ] `SCOPE_...` is only coarse-grained authority.
- [ ] Domain ACL/ownership checks apply per Order/tenant.
- [ ] Cache does not use stale principals past `exp`/revocation SLO.
- [ ] Never create authenticated principals on AS timeouts with cache miss.

### Privacy and responses

- [ ] `/me` returns only necessary allowlisted DTO fields.
- [ ] Never serialize `Authentication` or raw `getAttributes()` maps.
- [ ] Never return raw access/refresh tokens, client secrets, or sender proofs.
- [ ] Never log full principals, `SecurityContext`, or Authorization headers.
- [ ] Pseudonymous identity refs are also classified and retention-limited.
- [ ] Separate caller identity from target user/resource.

### Tests and operations

- [ ] MockMvc `opaqueToken()` tests principal injection/authorities.
- [ ] Raw Bearer + mock AS tests real introspection/bean selection.
- [ ] Test 401 missing/invalid and 403 missing scope/ACL.
- [ ] Test user/M2M, issuer collisions, wrong aud, expiry/revocation.
- [ ] Test valid request A → no-token request B does not leak SecurityContext.
- [ ] Test async/background identity isolation.
- [ ] Test DTOs/logs contain no unauthorized credentials/PII.
- [ ] Have integration regression tests after framework upgrades.

## 40. 20 self-check questions

**1. Is the principal in a controller the raw access token?**

No. The principal represents the caller authenticated by Spring Security; the raw token is a sensitive credential and should not be serialized.

**2. What is the default principal of an opaque Resource Server?**

`OAuth2AuthenticatedPrincipal`, usually inside `BearerTokenAuthentication` if using the default authentication converter.

**3. How do you inject the principal in Spring MVC?**

Use `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` after configuring Spring MVC/Security integration.

**4. What type should be injected to inspect authorities?**

`Authentication`, or read the authenticated principal's authorities; enforce using `hasAuthority(...)`/method/domain policies.

**5. Is `Principal#getName()` always an email?**

No. With opaque defaults, Spring typically maps from `sub` if present; custom principal names may differ.

**6. Does a client credentials token need a user `sub`?**

Not by default. Workload identity typically relies on `client_id`/AS contract.

**7. Does `@AuthenticationPrincipal(expression="attributes['sub']")` authenticate the token?**

No. It only extracts an attribute from an existing principal.

**8. Does `errorOnInvalidType=true` guarantee the `sub` claim is present?**

No. It only helps handle type mismatches, not validate schema or audience.

**9. Why not return `principal.getAttributes()`?**

It can expose unauthorized metadata/PII/scope/tenant; build an allowlisted DTO.

**10. Why does an identity key need issuer along with subject?**

`sub` can collide across ASs that do not share a trust domain.

**11. Is `SCOPE_orders:read` enough to view another tenant's order?**

No. Resource audience, tenant membership, and object-level ACLs are required.

**12. Can the `X-User-Id: admin` header replace the principal?**

No. That is caller-controlled input unless backed by a strict trust contract and verification.

**13. Why is injecting `Jwt` in a default opaque controller usually wrong?**

The principal is `OAuth2AuthenticatedPrincipal` from introspection; `Jwt` belongs to the JWT Resource Server path.

**14. Does a protected route without Bearer invoke the controller?**

Usually no when the Bearer-only chain is properly configured: it returns 401.

**15. On AS timeout with no valid cache, is there a principal to use?**

No. Fail closed; never create a fake authentication.

**16. Does an already-created principal vanish when AS revokes the token?**

No. Validation/cache freshness for subsequent requests must enforce revocation.

**17. Can a principal be forwarded to the Billing API as a credential?**

No. Billing requires a token with the right audience/scope and delegation contract.

**18. Why not read `SecurityContextHolder` arbitrarily in async threads?**

Context is usually thread-bound and can be missing/leaked; pass minimal context DTOs or use Spring concurrency helpers.

**19. Does MockMvc `opaqueToken()` perform real introspection?**

No. It simulates authentication; the AS contract must be tested with raw Bearer/AS stubs.

**20. After customizing `OpaqueTokenAuthenticationConverter`, what must be re-tested?**

Principal/`Authentication` types, MVC binding, scope authorities, issuer/audience policies, and response/log data protection.

## Remember

**In a Spring Security opaque Resource Server, controllers receive a principal built from trusted introspection results.** Use `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` to read metadata, `Authentication` to read authorities, `BearerTokenAuthentication` if opaque-specific token attributes are needed, and `Principal` if only the representative name is needed. `sub`, `client_id`, and `getName()` **are not a single concept**, especially with client-credentials grants or multiple issuers.

**A valid principal is not sufficient permission on resources.** Validate issuer/audience/expiry/binding before the controller, enforce `SCOPE_...` at HTTP/method layers, and check tenant/owner/ACL inside domain services. Never take user identity from path/headers, never serialize principals/Authentication, and never store stale request context. When AS cannot verify or tokens are revoked, ensure cache freshness and fail closed. Test both `@AuthenticationPrincipal` with MockMvc and the **raw Bearer → introspection → controller** pipeline.

### References

- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default principal, `BearerTokenAuthentication`, authorities, and controller access.
- [Spring Security — Spring MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): `@AuthenticationPrincipal` and meta-annotations.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `attributes()`, `authorities()`, `principal()`.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize` and object-level policies.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): security context in async processing.
- [Spring Security — Authorization HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html).
- [Spring Security — Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700).

**Implementation note:** Examples require a compatible Spring Security version, test context/imports, and domain collaborators clearly described in each section; code with placeholder helpers/repositories must be completed before running. This is a STEP 4 knowledge article, **not the result of deep STEP 6 Content QA**.
