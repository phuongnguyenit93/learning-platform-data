# Custom Authority Converter

In Spring Security, **principal** answers the question *"who or which application has been authenticated?"*, whereas **authority** expresses the permissions or permission attributes that the system can use to **make access authorization decisions**. A Resource Server (RS) receiving an **opaque OAuth 2.0 access token** cannot read permissions directly from the token string: it typically asks the **Authorization Server (AS)** via **Token Introspection (RFC 7662)**. After the token is confirmed, Spring Security creates an `OAuth2AuthenticatedPrincipal` and maps the AS-granted information into `GrantedAuthority` instances.

A **custom authority converter** is a layer that converts **verified metadata** into an authority set **matching the application's own policy**. For example, the `orders.read` scope granted by AS can be represented by `SCOPE_orders.read` for OAuth compatibility and, if internal policy dictates, augmented with `PERM_ORDER_READ` for legacy service layers. The converter must **constrain privileges**, never turning header values, query parameters, or unverified data into `ROLE_ADMIN`.

This lesson belongs to the **Principals and Authorities** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, connecting opaque tokens with JWT, scope, audience, expiration, revocation, introspection, caching, and resilience. Main examples use **Spring Security Servlet/MVC**, Java 17+, and modern Spring Security APIs. API names and wiring may vary across versions; the testing section clearly separates **converter unit tests** from **integration tests actually calling AS**.

> **Important rule:** convert authorities **after** the token has been verified. The converter may *interpret* granted permissions according to a **trusted allowlist and policy**, but must never *invent new grants* from client-declared data. An `Authentication` with many authorities is still insufficient to skip checking **audience, tenant, resource ownership, or revocation status**.

## 1. Distinguishing principal, authority, role, scope, and permission

Five concepts are related yet **not synonymous**:

| Concept | Example | Trusted source | Meaning |
| --- | --- | --- | --- |
| **Principal** | `sub=user-123` or service client `sales-worker` | AS introspection and token contract | Authenticated subject |
| **Scope** | `orders.read` | Granted by AS and confirmed via introspection | OAuth capability scope granted |
| **GrantedAuthority** | `SCOPE_orders.read` | Verified Spring Security mapper/converter | Permission string matched by the authorization engine |
| **Role** | `ROLE_ORDER_OPERATOR` | Internal policy or trusted AS role metadata | Permission group per application model |
| **Permission** | `PERM_ORDER_READ` | Verified scope/entitlement mapping | Concrete domain operation permission |

**`GrantedAuthority` is a technical concept**, typically taking the form `SimpleGrantedAuthority("...")`. Spring Security compares authorities by string; **there is no default rule that `ROLE_ADMIN` always outranks `SCOPE_orders.read`**, unless the application defines such an authorization rule.

**`hasAuthority("SCOPE_orders.read")`** checks that exact authority string. **`hasRole("ADMIN")`** by default typically checks `ROLE_ADMIN`. A role is not an OAuth scope, and a scope does not create a role on its own. Turning `orders.read` into `ROLE_ADMIN` merely because the word "admin" appears somewhere is a **privilege escalation** bug.

## 2. Flow from opaque token to authorities and SecurityContext

Suppose the client sends:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Typical flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant F as BearerTokenAuthenticationFilter
    participant D as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant M as Custom authority converter
    participant SC as SecurityContext
    participant S as Controller / Service
    C->>F: Authorization: Bearer opaque T1
    F->>D: introspect(T1)
    D->>AS: POST /introspect + credential của RS
    AS-->>D: active=true, scope, aud, sub, exp
    D-->>M: Principal từ metadata đã xác minh
    M-->>F: Authorities được ánh xạ theo policy
    F->>SC: BearerTokenAuthentication
    SC->>S: Principal + GrantedAuthority
    S->>S: Kiểm scope, permission, ownership/tenant
    S-->>C: Response phù hợp chính sách
```

The diagram expresses the **conceptual model**. If customizing via an `OpaqueTokenIntrospector` decorator, mapping occurs **inside segment D → principal**; if using `OpaqueTokenAuthenticationConverter`, it occurs **after successful introspection, when constructing Authentication**.

**Never treat a token "with a valid-looking opaque shape" as authenticated**. AS must confirm `active:true` or an equivalent trusted status source. If AS cannot verify it, do not grant authorities and let the request proceed.

## 3. Default behavior: Spring Security maps scopes to `SCOPE_`

An introspection response per RFC 7662:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "exp": 1999999999
}
```

Spring Security opaque-token Resource Server maps recognized scopes by default into authorities:

```text
orders.read  -> SCOPE_orders.read
orders.write -> SCOPE_orders.write
```

After authentication, `Authentication.getPrincipal()` is typically `OAuth2AuthenticatedPrincipal`, and `Authentication` is typically `BearerTokenAuthentication`. In newer Spring Security versions, the framework may also add the **`FACTOR_BEARER`** authority for authentication factor modeling. **Do not replace or remove framework-required authorities without understanding the semantics of the running version.**

**Data representation note:** on the **HTTP wire**, RFC 7662 `scope` is usually a **space-separated string**. Passing through the introspection library, the attribute may be **normalized into `Collection<String>`**, such as `List<String>`. Therefore, the converter must handle the **actual data type of the principal** and the AS contract, rather than hard-casting one type and skipping checks.

**RFC 7662 mandates only the `active` field**. Fields `scope`, `sub`, `client_id`, `aud`, `exp` are optional in the standard response. However, if RS requires them for authorization checks, **missing fields must still fail closed under the RS–AS contract**.

## 4. When is a custom authority converter needed?

Do not customize merely to "have more code." Valid reasons:

1. **Domain permissions:** mapping `orders.read` to `PERM_ORDER_READ` for compatibility with a legacy method security layer.
2. **Privilege reduction:** retaining only scopes understood by RS, rather than importing all roles from an arbitrary claim.
3. **Cross-system compatibility:** one AS issues unified scopes while different RSs use differently named authorities.
4. **Controlled roles/entitlements:** RS genuinely needs an AS-issued role, yet accepts only values on an explicit allowlist.
5. **Distinguishing user and client principals:** permissions for Client Credentials tokens differ from delegated-user tokens.
6. **Migration:** gradually transitioning authorization policies from role-based to permission-based without granting broader access.
7. **Security auditing:** controlling the provenance of every authority and measuring rejected mapping cases.

**No converter is needed** if `hasAuthority("SCOPE_orders.read")` already satisfies all requirements. A poorly governed mapping can introduce more risk than using scopes directly.

### What should NOT be placed inside the converter?

The converter is usually **not the place** to check ownership of `order-42`, query tenant business tables, or make multiple remote API calls per request. That is the responsibility of **operation- and object-level authorization** in the service/database. The converter also does not verify the DPoP/mTLS proof of the **current HTTP request** using principal attributes alone.

## 5. Threat model: where can authority sources be spoofed?

| Data source | Trustworthiness | Can it be used to grant authorities? |
| --- | --- | --- |
| `scope` in authenticated AS introspection response | Trusted **within issuer/audience/caller contract scope** | Yes, per allowlist and policy |
| `client_id`, `sub` from verified introspection | Identity/metadata confirmed by AS | Usable as additional conditions, **not permissions themselves** |
| Role claim from AS with managed schema and provenance | Depends on contract and tenant | Possibly, **mapping only permitted values** |
| Client-sent header `X-Role: ADMIN` | Untrusted | **No** |
| Client-sent JSON body `{"permissions":["ALL"]}` | Untrusted | **No** |
| Query `?scope=orders.write` | Does not prove token was granted scope | **No** |
| JWT payload with unverified signature | Untrusted | **No** |
| Cached principal of another token with same `sub` | Wrong context | **No** |
| Data from third-party profile API not bound to principal/issuer | Insufficiently trusted | Do not self-escalate permissions |

A typical bug:

```java
// SAI: client điều khiển header, không phải AS cấp quyền.
String role = request.getHeader("X-Role");
authorities.add(new SimpleGrantedAuthority("ROLE_" + role));
```

Another bug:

```java
// SAI: cắt bớt tên scope rồi suy ra quyền quản trị.
if (scope.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
```

**Authorities must derive from verified data and transparent mappings.** A claim named "roles" does not prove a trusted source; AS must validate the token and return only metadata the caller is permitted to view.

## 6. Two extension points: authority converter vs authentication converter

Spring Security offers **two related yet distinct paths**:

| Extension point | Input | Output | When to use |
| --- | --- | --- | --- |
| **Custom `OpaqueTokenIntrospector` / decorator** | Raw token; calls delegate to verify and receives `OAuth2AuthenticatedPrincipal` | A new `OAuth2AuthenticatedPrincipal` with mapped authorities | Most cases where only authorities need changing |
| **`OpaqueTokenAuthenticationConverter`** | Raw token **and** principal from **successful introspection** | Complete `Authentication` | Need to control how Authentication, principal, or authorities are constructed |
| **Application-written `Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>`** | Verified principal | Collection of authorities | Isolate mapping logic for reuse/testing across the two extension points above |

**`OpaqueTokenAuthenticationConverter` is a real interface** in package `org.springframework.security.oauth2.server.resource.introspection`; core signature:

```java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

Spring Security introduced this extension point in **5.8**, e.g., `OpaqueTokenAuthenticationProvider#setAuthenticationConverter(...)`. How an actual bean/DSL is picked depends on **Spring Security version and filter chain configuration**. In the hands-on code below, the primary choice is an **`OpaqueTokenIntrospector` decorator**, which is simpler when the requirement is purely authority mapping.

**Do not confuse with `JwtAuthenticationConverter`**: that converter is for the JWT pipeline. Attaching a `JwtGrantedAuthoritiesConverter` to an opaque app without a suitable bridge **will not perform authority mapping** for `OAuth2AuthenticatedPrincipal`.

## 7. Defining the mapping contract before writing Java

Suppose RS is named `orders-api` with confirmed policy:

| AS-granted scope | Preserved standard authority | Optional added application permission | Intended operation |
| --- | --- | --- | --- |
| `orders.read` | `SCOPE_orders.read` | `PERM_ORDER_READ` | GET orders, after checking owner |
| `orders.write` | `SCOPE_orders.write` | `PERM_ORDER_WRITE` | Create/update orders per policy |
| `orders.approve` | `SCOPE_orders.approve` | `PERM_ORDER_APPROVE` | Approve within right tenant/workflow |
| `billing.read` | **Not mapped in Orders API** | None | Scope belongs to another API |
| `orders.admin` not yet on allowlist | **Not mapped** | None | Do not auto-grant admin permissions |

**Mapping rule:** only grant `PERM_X` when **AS granted that exact scope** and the scope resides in the **server-side mapping**. For an unknown scope, the converter **ignores** it or rejects the token per pre-designed policy; never build authorities from uncontrolled scope strings.

If keeping `SCOPE_...` to use `hasAuthority`, retain only **scopes recognized by RS**. If an endpoint uses only `authenticated()` without checking scope/permission, dropping unknown scopes does not protect that endpoint. **Default deny and per-route authority checks** remain critical.

**Note on roles:** do not turn `orders.approve` into `ROLE_ADMIN`. If a role is truly needed, have a **separately reviewed and audited rule** tied to AS-confirmed grants/entitlements.

## 8. Java: writing a reusable authority converter

The example below uses Spring Framework's `Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>`. It accepts both **RFC 7662 String `scope`** and **library-normalized collections**, validates the schema, and maps only **allowlisted scopes**.

```java
package example.security;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

public final class OrdersAuthorityConverter
        implements Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>> {

    private static final Map<String, String> PERMISSION_BY_SCOPE = Map.of(
        "orders.read", "PERM_ORDER_READ",
        "orders.write", "PERM_ORDER_WRITE",
        "orders.approve", "PERM_ORDER_APPROVE"
    );

    @Override
    public Collection<GrantedAuthority> convert(OAuth2AuthenticatedPrincipal principal) {
        Objects.requireNonNull(principal, "verified principal is required");
        Set<String> grantedScopes = parseScopes(principal.getAttribute("scope"));
        Set<GrantedAuthority> result = new LinkedHashSet<>();

        for (String scope : grantedScopes) {
            String permission = PERMISSION_BY_SCOPE.get(scope);
            if (permission == null) {
                continue; // Không mở rộng quyền cho unknown/unrelated scope.
            }
            result.add(new SimpleGrantedAuthority("SCOPE_" + scope));
            result.add(new SimpleGrantedAuthority(permission));
        }
        return List.copyOf(result);
    }

    private static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of(); // Missing scope => zero application permissions.
        }
        Set<String> scopes = new LinkedHashSet<>();
        if (raw instanceof String value) {
            // RFC 7662: scope trong HTTP response là chuỗi phân cách bằng SP.
            if (value.isBlank()) {
                return Set.of();
            }
            for (String item : value.split(" ", -1)) {
                if (!item.isEmpty()) {
                    validateScope(item);
                    scopes.add(item);
                }
            }
        } else if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException("Invalid scope schema");
                }
                validateScope(scope);
                scopes.add(scope);
            }
        } else {
            throw new BadOpaqueTokenException("Unsupported scope schema");
        }
        return scopes;
    }

    private static void validateScope(String scope) {
        if (scope.isBlank() || scope.length() > 128
                || scope.indexOf(' ') >= 0
                || scope.indexOf('\t') >= 0) {
            throw new BadOpaqueTokenException("Invalid scope value");
        }
    }
}
```

### Decisions in the code snippet

1. **Does not inspect raw token**: the converter sees only the principal confirmed by the delegate.
2. **Does not take scopes from client request**: only from `principal.getAttribute("scope")` supplied by AS/introspection implementation.
3. **Explicit allowlist**: neither `billing.read` nor `orders.admin` is mapped, so neither becomes an Orders API authority.
4. **Adds no ungranted roles**: `PERM_ORDER_READ` is an internal name mapped strictly from `orders.read`, not an inferred admin permission.
5. **Opens no permissions when scope is missing**: empty collection; protected routes must actually use `hasAuthority`/`hasScope`, not just `authenticated()`.
6. **Does not strip `FACTOR_BEARER` if the app uses multi-factor policies**: the example returns only scope-related authorities; if using a converter at the `Authentication`-building layer, check whether the framework preserves necessary markers/factors.
7. **Schema limits are deployment policy**: max length 128 is an illustrative RS constraint, not a fixed length mandated by RFC 7662.

**Do not abuse `split("\\s+")` without a contract**: the RFC represents scopes using ASCII spaces. Arbitrarily normalizing invalid data can hide issues between AS and RS. When libraries return `Collection<String>`, validate each element before mapping.

## 9. Java: wrapping OpaqueTokenIntrospector to enforce audience and converter

A **decorator** calls the configured introspector, validates the exact audience, and returns `DefaultOAuth2AuthenticatedPrincipal` with authorities generated by the converter:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Converter<OAuth2AuthenticatedPrincipal,
        Collection<GrantedAuthority>> authorityConverter;
    private final String expectedAudience;

    public OrdersPolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            Converter<OAuth2AuthenticatedPrincipal,
                Collection<GrantedAuthority>> authorityConverter,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.authorityConverter = Objects.requireNonNull(authorityConverter);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Nếu AS trả inactive hoặc lỗi, delegate ném exception.
        // Tuyệt đối không catch rồi tự tạo principal hợp lệ.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !audienceMatches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Token audience not accepted");
        }
        Collection<GrantedAuthority> mapped = authorityConverter.convert(verified);

        // Giữ subject/name và attributes đã được xác minh.
        // Không tự viết claim 'sub', 'scope', 'client_id' từ request.
        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), verified.getAttributes(), mapped);
    }

    private boolean audienceMatches(Object aud) {
        if (aud instanceof String single) {
            return expectedAudience.equals(single);
        }
        if (aud instanceof Collection<?> list && !list.isEmpty()) {
            for (Object item : list) {
                if (!(item instanceof String value) || value.isBlank()) {
                    return false;
                }
            }
            return list.contains(expectedAudience);
        }
        return false;
    }
}
```

**Why check audience before mapping?** If a token has `aud=billing-api` yet also carries a scope named `orders.read`, RS must **not** proceed as if the token were meant for Orders. Audience and scope are **two distinct conditions** and do not substitute for one another.

**Do not use `aud.toString().contains("orders-api")`**. Audience requires exact matching; collections must pass schema validation. If AS omits `aud` while RS requires it, that is a **contract error** and must fail closed, never falling back to a client-declared value.

**Preserve verified metadata** useful for downstream policies such as subject/tenant/`cnf`. However, do not log/serialize the entire principal. If trimming metadata for privacy, establish a **clear RS–AS contract** and ensure no field needed by other security checks is removed.

## 10. Spring Boot configuration: beans and SecurityFilterChain

Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Distinguish identities:** `orders-api-introspection` is **RS's credential for calling AS introspection**. It does not have to equal `client_id=sales-portal` in the metadata of the token issued to the OAuth client. Do not commit real secrets in YAML, logs, or URLs.

An illustrative bean configuration on **Spring Security 6.5+/7.x** (verify builder against your project's version):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String rsClientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String rsClientSecret,
        @Value("${app.security.expected-audience}")
        String expectedAudience) {

        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), expectedAudience);
    }
}
```

**Every step in the bean must be verified:**

- `SpringOpaqueTokenIntrospector` genuinely calls the **trusted AS over HTTPS**, authenticating the RS caller and checking `active`.
- Avoid defining two `OpaqueTokenIntrospector` beans that cause the filter chain to use the **raw delegate** instead of the wrapper.
- When a custom bean is declared, Boot auto-configuration may **back off**; integration tests must prove the bean is in use.
- Avoid creating a circular dependency where a decorator bean injects the same `OpaqueTokenIntrospector` interface and resolves back to itself.
- Introspection timeouts/TLS/secret rotation must be configured on the HTTP client or supported components per version.
- If using Client Credentials or multiple ASs, mapping/grant/issuer policies must be explicit; never choose AS from a request header.

### SecurityFilterChain using mapped authorities

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp cho API không xác thực bằng browser cookie.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("PERM_ORDER_READ")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("PERM_ORDER_WRITE")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Note:** `PERM_ORDER_READ` is not a default Spring Security authority; it must **actually be generated by the converter**. A wiring bug preventing the converter from running will cause GET to return 403—**never "fix" this with `permitAll()`**. With BFF/cookie-based authentication, re-evaluate CSRF protection instead of mechanically copying `csrf.disable()`.

## 11. Using OpaqueTokenAuthenticationConverter directly: scope and limits

When **`Authentication`** itself needs customization rather than just `GrantedAuthority`, Spring Security provides the `OpaqueTokenAuthenticationConverter` interface. Unlike `OpaqueTokenIntrospector`, this converter receives the **raw token and the principal from a successful introspection**.

Meaningful full signature:

```java
@FunctionalInterface
public interface OpaqueTokenAuthenticationConverter {
    Authentication convert(
        String introspectedToken,
        OAuth2AuthenticatedPrincipal authenticatedPrincipal
    );
}
```

Illustrative code constructing Authentication after the principal has been verified:

```java
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenAuthenticationConverter;

OpaqueTokenAuthenticationConverter authenticationConverter =
    (rawToken, verifiedPrincipal) -> {
        var accessToken = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER, rawToken, null, null);
        var mapped = new OrdersAuthorityConverter().convert(verifiedPrincipal);
        return new BearerTokenAuthentication(verifiedPrincipal, accessToken, mapped);
    };
```

**This is an API-illustrative fragment, not automatically wired into every Spring Boot application.** For a provider you manage directly, `OpaqueTokenAuthenticationProvider#setAuthenticationConverter(...)` is a configuration point. For a Resource Server built by Spring Boot/Spring Security, check how beans/DSL are declared for **your running version and filter chain**, rather than assuming a local variable like the above is automatically picked up.

**Why does this approach require greater care?**

- The raw Bearer token is passed in to construct `Authentication`; **never log it**.
- The token must be **verified beforehand** by the introspector; do not treat the converter as the place to decide `active`.
- If substituting a custom `Authentication`, preserve **principal, credentials semantics, and marker/factor authorities** used by the Spring Security version, including `FACTOR_BEARER` when applicable.
- A new Authentication type may break assumptions in controllers, audits, method security, or libraries expecting `BearerTokenAuthentication`; test it.
- For ordinary permission mapping, a **decorated introspector** is simpler and less intrusive to the framework.

## 12. Controlled role mapping: why not turn scope into ROLE_ADMIN?

Suppose AS returns metadata protected under an internal contract:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "roles": ["ORDER_REVIEWER"]
}
```

**`roles` is not a mandatory RFC 7662 field**; it is an **AS extension attribute**, trustworthy only within a specific issuer/RS/tenant contract. Do not accept `roles` from an unverified JWT, request body, or unbound user profile endpoint.

An approved role mapping could be:

| Verified AS role | Granted internal authority | Additional conditions |
| --- | --- | --- |
| `ORDER_REVIEWER` | `ROLE_ORDER_REVIEWER` | Token matches `aud=orders-api`, authorized grant/user |
| `ORDER_OPERATOR` | `ROLE_ORDER_OPERATOR` | Token matches RS, valid tenant-scoped role |
| `ORDER_ADMIN` | Grant only if allowed by a **dedicated security policy** | Check grant/entitlement, MFA/PoP if required |
| Any value not on allowlist | **Grant no authority** | Never directly concatenate non-allowlisted strings |

Administrative permissions usually carry greater impact than read/write scopes; if needed, let **AS formally issue the entitlement** and RS map it conditionally. Avoid writing converters that automatically grant `ROLE_ADMIN` when `client_id` belongs to an organization, since one client can represent many users with different permissions.

**Client Credentials tokens** require a dedicated policy: they may be service principals, not delegated end users. Do not automatically turn `client_id` into a user `sub` just to reuse a user-centric role.

## 13. Principal identity must not be arbitrarily altered during conversion

A `DefaultOAuth2AuthenticatedPrincipal` consists of:

- `getName()`: principal name per AS/library mapping (usually from `sub` if present);
- `getAttributes()`: metadata such as subject, client ID, audience, scope, expiration, token binding;
- `getAuthorities()`: mapped permissions.

In the decorator in section 9, we preserve the **original meaning** of `getName()` and `getAttributes()` when creating the new principal. If a custom converter sets a new name using a client-declared email or swaps subject for client ID, downstream audit/authorization layers may evaluate **the wrong subject**.

| Context | What principal may represent | Mistake to avoid |
| --- | --- | --- |
| Authorization Code flow with user | AS-verified end user `sub` | Using unconfirmed email as owner |
| Client Credentials flow | Client/service principal | Assuming an end user always exists |
| Token Exchange / delegation | Subject and possibly actor per profile | Stripping actor and granting direct-user permissions |
| Multi-tenant client | AS-verified user/client with tenant context | Independently picking tenant from `X-Tenant` header |

**A token can be authenticated yet still lack metadata required by an endpoint**. When an endpoint requires user identity or tenant policy, missing `sub`/tenant must reject or query a **trusted authorization source**, never fabricate fake values.

## 14. Audience, scope, tenant, and object ownership: four distinct layers

```mermaid
flowchart TD
    T["Opaque token đã introspect"] --> A{"aud có bao gồm orders-api?"}
    A -- "Không" --> N1["Reject: wrong audience"]
    A -- "Có" --> S{"Có scope orders.read?"}
    S -- "Không" --> N2["403 insufficient_scope"]
    S -- "Có" --> M["Custom converter tạo PERM_ORDER_READ"]
    M --> TEN{"Tenant được phép?"}
    TEN -- "Không" --> N3["Deny: tenant boundary"]
    TEN -- "Có" --> OBJ{"Principal sở hữu/được xem order 42?"}
    OBJ -- "Không" --> N4["403 hoặc 404 theo policy"]
    OBJ -- "Có" --> OK["Cho phép đọc order 42"]
```

**An authority converter solves only one step**, not all steps:

1. **Audience:** `aud=orders-api` proves the token was issued for the target RS; it is not a scope.
2. **Scope:** `orders.read` proves an operation capability was granted by AS; it does not prove permission on all objects.
3. **Tenant authorization:** the subject/client's business tenant must be checked against the actual tenant.
4. **Object-level authorization:** `order-42` may belong to another user even when the token has read scope.

If RS only uses `hasAuthority("PERM_ORDER_READ")` without checking tenant/object, a holder of a valid token can read data **outside business permission boundaries**. Place ownership checks in the service/database, combining method security or query filters with suitable anti-TOCTOU strategies.

## 15. Method security and resource-level permission checks

Configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

In a Spring-managed service:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    @PreAuthorize("hasAuthority('PERM_ORDER_READ') and "
                + "@orderPolicy.canRead(authentication, #orderId)")
    OrderDto getOrder(UUID orderId) {
        return repository.getAuthorizedOrder(orderId);
    }
}
```

`OrderDto`, `repository`, and `orderPolicy` are **domain placeholders** to implement. `orderPolicy.canRead` must use verified subject, tenant, and client/actor; never take roles/user IDs directly from client-sent headers/queries.

**Things to verify:**

- `@EnableMethodSecurity` is enabled; do not assume it turns on automatically just from having the Spring Security starter.
- The bean is Spring-managed; **self-invocation** can bypass proxy-based method security.
- SpEL `#orderId` works properly only when Spring recognizes parameter names; appropriate compile metadata/annotations are required.
- Object read permission must be verified within the right transaction/policy, preventing TOCTOU if data changes between check and query.
- Code invoked from jobs/messaging outside HTTP must carry an appropriate security principal/delegation, without inventing a user.

**Never add authorities based on an object query result at login time and reuse them forever**: object permissions change faster than access tokens and must be checked at time of use.

## 16. Common mistakes when mapping authorities

| Anti-pattern | Consequence | Right approach |
| --- | --- | --- |
| `scope.contains("read")` | Matches lookalike scopes erroneously | Exact mapping |
| Converting `scope` to `ROLE_` by string concatenation | Role escalation | Separate role/entitlement allowlist |
| Running converter on `X-Scope` header | Client self-grants permissions | Use only verified introspection metadata |
| Keeping all unknown scopes as domain permissions | Future scopes accidentally open APIs | Deny unknown or map via allowlist |
| Skipping audience check when scopes overlap | Token from another RS works at Orders | Check `aud` independently |
| Using `hasRole("PERM_ORDER_READ")` | Wrong `ROLE_` prefix, causes 403/bugs | `hasAuthority("PERM_ORDER_READ")` |
| Confusing `client_id` with end-user `sub` | Wrong user/tenant access | Separate client identity and user identity |
| Caching authorities by user ID | Mixes tokens with different scopes/audiences | Cache by token + issuer + caller context |
| Catching AS timeout and creating `ROLE_USER` | Fail-open | Grant no permissions when verification is unavailable |
| Logging all authorities alongside raw token | Credential/PII leakage | Log outcome/route/correlation ID |
| Testing with `with(opaqueToken())` and concluding mapping runs | Converter might never be invoked | AS stub + real bearer integration tests |
| Converter removes `FACTOR_BEARER` in versions needing the marker | Alters factor-based auth semantics | Check version/factor contract |
| Mapping admin role from lookalike client name | Privilege escalation | AS-granted entitlement + server-side policy |
| Rejecting entire request on seeing unrelated scope | App breaks on valid tokens if scopes expand | Explicit policy: ignore unknown or intentionally deny |

Specifically, **`anyRequest().authenticated()` configuration** can allow access even if the converter returns an **empty authority collection**. Sensitive endpoints must declare appropriate `hasAuthority`/`hasScope` or domain policies. "Mapping no permissions" is only safe if authorization actually **enforces permissions**.

## 17. How do revocation and introspection caching affect the converter?

Suppose AS reports T1 has `orders.read` at 10:00. Later the scope is revoked or the token is revoked at 10:05. If RS caches the principal/introspection result too long, the converter may keep producing `PERM_ORDER_READ` from **stale** metadata.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Spring Resource Server
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: GET Orders với T1
    RS->>AS: introspect T1
    AS-->>RS: active=true, scope=orders.read
    RS->>RS: Converter -> PERM_ORDER_READ
    RS-->>C: Cho phép sau object policy
    AS->>AS: Revoke T1 (commit)
    C->>RS: GET Orders lần nữa
    RS->>Cache: Đọc state còn TTL
    alt Cache positive còn hạn
        Cache-->>RS: Có thể còn scope cũ
    else Hết hạn hoặc invalidated
        RS->>AS: introspect lại
        AS-->>RS: active=false
        RS-->>C: 401 invalid_token
    end
```

**Differences between three caches:**

- **Introspection cache:** stores AS results by token, TTL, and issuer/caller context.
- **Authority mapping cache:** if added manually, may store mapping results from **verified** metadata and policy version.
- **SecurityContext:** authentication context of the **in-flight request**, not a cache valid for unbounded reuse.

A proper cache key must consider **issuer/AS, protected token fingerprint, RS caller/policy projection, and mapping version**. **Do not cache solely by `sub`**, because one user can have multiple tokens differing in audience, scope, expiration, and binding.

TTL must not exceed token `exp` if present and must comply with the **revocation SLO**. Do not extend positive caches during AS outages. When converter policies change, authority caches must also be **invalidated/versioned** to avoid using stale permissions.

## 18. AS outage and fail-closed: the converter must not rescue tokens

| Introspection outcome | What is known for sure | Decision |
| --- | --- | --- |
| `active:true`, valid metadata, right `aud` | AS confirms token in caller context | Map then check endpoint/object |
| `active:false` | Token is not recognized | Do not call converter to grant permissions; usually 401 |
| Timeout/HTTP 5xx/TLS failure | Token could not be verified | **Grant no permissions**; dependency error may be 503 |
| AS returns response missing scope | Insufficient scope permission evidence | Converter grants zero permissions or denies per policy |
| AS returns malformed scope schema | Metadata violates contract | Fail-closed; do not ignore and grant full roles |
| Active token but different `aud` | Token not intended for RS | Reject before authority mapping |
| Cached `active:true` past TTL | Stale evidence no longer valid per cache policy | Do not use to grant permissions |

**Do not write**:

```java
// SAI: khi AS lỗi, tự cho người gọi quyền đọc.
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return principalWithAuthority("PERM_ORDER_READ");
}
```

**Do not turn every network failure into `BadOpaqueTokenException`** just to return HTTP 401; doing so masks AS outages and triggers inaccurate negative caching. Invalid tokens/metadata and dependency failures should be distinguished operationally, though neither **grants permissions**.

## 19. DPoP and mTLS: authority does not replace proof of token possession

A sender-constrained opaque token can carry metadata:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

Per **RFC 9449**, DPoP requires a **DPoP proof JWT signed with the private key** for the current request: verify `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required, matching thumbprint against `cnf.jkt`. Per **RFC 8705**, mTLS certificate-bound tokens require a **verified client certificate** matching `cnf["x5t#S256"]`.

**An authority converter sees only `OAuth2AuthenticatedPrincipal`**, lacking enough information to verify request-level DPoP proofs or TLS client certificates on its own. A token with `PERM_ORDER_READ` lacking a valid proof **must still be rejected** if AS issued a sender-constrained token. Do not downgrade to Bearer to "avoid bothering the converter."

If a proxy terminates TLS, the backend must not trust a client-sent `X-Client-Cert`; verified metadata via a trusted gateway/mTLS is required. Mapping authorities does not eliminate the `cnf` check requirement.

## 20. Privacy when the converter sees client information

Introspection can reveal `client_id`, `sub`, `aud`, `scope`, and other metadata to RS. Even though raw opaque tokens are not self-describing, the converter can still accidentally leak that data through improper logging.

```java
// SAI: có thể log raw bearer credential + toàn bộ user/client metadata.
log.debug("Token {} principal {}", token, principal);

// NÊN: chỉ ghi outcome và loại permission/policy có cardinality thấp.
log.info("Authority mapping outcome={} component={}",
         "scope_not_mapped", "orders-api");
```

**Do not log:**

- Raw Bearer access tokens, refresh tokens, introspection form bodies, client secrets.
- Full `OAuth2AuthenticatedPrincipal`, `Authentication.getCredentials()`, `getAttributes()`.
- User IDs, emails, client/tenant associations, or `cnf` thumbprints in public metric labels.
- Full URL queries containing unnecessary tokens or authorization codes.

**Observability should include:** successful mapping count, unknown-scope count, audience mismatches, introspection dependency failures, route-level denials, and revocation latency. Record a **correlation ID** instead of raw tokens to trace events.

If AS restricts metadata per introspection caller, the converter must not query elsewhere to "fetch extra" information AS intentionally withheld. Metadata caches must also **partition by caller/policy** to prevent cross-RS information leaks.

## 21. Unit testing the converter: verifying allowlist, scope schema, and invariants

JUnit 5 example using `DefaultOAuth2AuthenticatedPrincipal` as a **simulated verified principal**. This test verifies **converter logic**, not that AS issued the token.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class OrdersAuthorityConverterTest {
    private final OrdersAuthorityConverter converter = new OrdersAuthorityConverter();

    private OAuth2AuthenticatedPrincipal principal(Object scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("sub", "user-123", "scope", scope),
            List.of());
    }

    @Test
    void mapsOnlyAllowedScope() {
        var granted = converter.convert(principal(List.of(
            "orders.read", "billing.read")));
        Set<String> values = granted.stream()
            .map(a -> a.getAuthority())
            .collect(Collectors.toSet());
        assertEquals(Set.of("SCOPE_orders.read", "PERM_ORDER_READ"), values);
    }

    @Test
    void supportsRfcScopeString() {
        var granted = converter.convert(principal("orders.read orders.write"));
        assertEquals(4, granted.size());
    }

    @Test
    void unknownScopeDoesNotCreateAdmin() {
        var granted = converter.convert(principal(List.of("orders.admin")));
        assertTrue(granted.isEmpty());
    }

    @Test
    void malformedScopeTypeFails() {
        assertThrows(BadOpaqueTokenException.class,
            () -> converter.convert(principal(List.of(42))));
    }

    @Test
    void missingScopeCreatesNoPermissions() {
        var p = new DefaultOAuth2AuthenticatedPrincipal(
            "user-123", Map.of("sub", "user-123"), List.of());
        assertTrue(converter.convert(p).isEmpty());
    }
}
```

**Additional tests needed:** case-mismatched scopes, duplicate scopes, empty strings, collections containing null, scopes containing tabs, unknown scopes in AS metadata, allowlist changes, ensuring `ROLE_ADMIN` is never generated, and verifying **no mutation of the original principal**.

**Do not mistake this test for a security integration test**: a principal created from `Map.of` is fake data; it does not pass through `BearerTokenAuthenticationFilter` or AS introspection.

## 22. Unit testing the decorator: on AS error, grant no authorities

Unit tests for `OrdersPolicyIntrospector` should use a mock delegate with fixed behavior:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersPolicyIntrospectorTest {

    @Test
    void rejectsWrongAudienceEvenWhenScopeMatches() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("aud", "billing-api", "scope", List.of("orders.read")),
                List.of());

        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }

    @Test
    void propagatesInvalidTokenFromDelegate() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Inactive token");
        };
        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T2"));
    }

    @Test
    void acceptsVerifiedPrincipalAndMapsPermissions() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("aud", List.of("orders-api"), "scope", List.of("orders.read")),
                List.of());
        var introspector = new OrdersPolicyIntrospector(
            delegate, new OrdersAuthorityConverter(), "orders-api");
        var result = introspector.introspect("opq_test_T3");
        assertTrue(result.getAuthorities().stream()
            .anyMatch(a -> "PERM_ORDER_READ".equals(a.getAuthority())));
    }
}
```

**Add tests** for when the delegate returns null, wrong `aud` type, `aud` list containing a number, missing audience, AS timeout exceptions, and policy changes. If the delegate throws a transport error, the wrapper must **not turn it into a principal** or fabricate `active:false` without basis.

## 23. MockMvc and integration tests: verifying real wiring

Spring Security Test has `opaqueToken()` to create a **simulated Authentication**, for example:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mvc.perform(get("/api/orders/42").with(opaqueToken()
        .authorities(new SimpleGrantedAuthority("PERM_ORDER_READ"))))
    .andExpect(status().isOk());
```

**This is only a fragment**: `mvc` and domain test fixtures must be set up in the test class; `SimpleGrantedAuthority` must be imported. Especially important: `with(opaqueToken())` **bypasses or replaces part of the real introspection flow**, so it **does not prove the converter or decorator bean is running**.

To verify wiring accurately, **integration tests with an AS stub** are required:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Security RS thật
    participant AS as Introspection Stub
    T->>RS: Bearer opq_test_read
    RS->>AS: POST /introspect + RS test credential
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: Converter tạo PERM_ORDER_READ
    RS-->>T: 200 nếu order ownership đạt
    T->>RS: Bearer opq_test_unrelated
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=orders-api, scope=billing.read
    RS-->>T: 403 (không có PERM_ORDER_READ)
    T->>RS: Bearer opq_test_wrong_aud
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api, scope=orders.read
    RS-->>T: Reject (wrong audience)
```

**Tests must prove** the request passes through the **real filter chain**, hits the right AS test URI/credentials, the introspector checked `active`, the wrapper checked audience, the converter mapped authorities, and `hasAuthority("PERM_ORDER_READ")` actually enforces access. Do not use production tokens/client secrets in these tests.

## 24. HTTP status: the converter does not decide every status code

| Situation | Conclusion | Common response |
| --- | --- | --- |
| No Bearer token at protected endpoint | Unauthenticated | `401 Unauthorized` |
| Token rejected by AS `active:false` | Invalid token | `401 invalid_token` |
| Active token with wrong audience | Token not intended for RS | Usually `401 invalid_token` |
| Active token, right audience, unmapped scope | Auth may be valid yet insufficient authority | **403 insufficient_scope** or `403` per policy |
| Token has `PERM_ORDER_READ` yet wrong object/tenant | No business permission | `403` or `404` per policy |
| AS timeout, no valid cache | Unable to verify | Grant no permissions; dependency error may be `503` |
| DPoP-bound token missing proof | Missing sender proof | Reject per DPoP policy |
| Custom converter encounters schema error | Insufficient permission proof | Grant no permissions; error classified per implementation |

Example missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Do not assert `hasAuthority("PERM_ORDER_READ")` always emits a Bearer challenge `insufficient_scope` by default**: depending on version, exception handlers, and authorization layers, the result may be a plain 403. If the API wants a specific OAuth error contract, configure and test an appropriate `AccessDeniedHandler`/`AuthenticationEntryPoint`, without exposing PII/secrets.

## 25. Security test matrix for custom authority converters

| Test | Expected result |
| --- | --- |
| `scope=orders.read` from verified AS | Has `SCOPE_orders.read` and `PERM_ORDER_READ` |
| `scope=orders.write` | Has `PERM_ORDER_WRITE`, does not automatically gain read unless granted by policy |
| `scope=orders.approve` | Has `PERM_ORDER_APPROVE`, still requires approval/object policy |
| Scope only has `billing.read` | No Orders permissions |
| Unknown scope `orders.admin` | Does not create `ROLE_ADMIN` or full access |
| Case-different scope `Orders.Read` | Does not match `orders.read` |
| Duplicate scope twice | No duplicate authority output |
| String scope with SP separators | Parsed accurately per contract |
| `List<String>` scope from library | Elements mapped accurately |
| Scope collection with number/null | Schema rejected |
| Scope field missing | Zero permissions, protected route denies |
| AS returns `active:false` | Converter not invoked to grant permissions |
| AS returns HTTP 200 + `active:false` | Does not mistake 200 for valid token |
| AS timeout/TLS error | Does not invent `PERM_ORDER_READ` |
| `aud=billing-api` with scope `orders.read` | Rejected before mapping |
| Missing/wrong-type `aud` | Rejected per RS contract |
| Expected audience read from caller-sent `X-Audience` | Configuration detected and eliminated by test |
| Request has `X-Role: ADMIN` | Produces no `ROLE_ADMIN` |
| Custom `roles` from AS not on allowlist | Does not auto-add role |
| Client Credentials token missing user subject | Does not spoof an end user |
| User has read scope but order is in another tenant | Domain policy denies |
| Converter registered yet filter chain uses raw delegate | Detected by integration test |
| `with(opaqueToken())` test succeeds | Not treated as proof AS/converter ran |
| AS stub returns active with right aud/scope | Integration test verifies authorities over HTTP |
| Revoked T1, stale cache expires TTL | No longer has permissions after revocation SLO |
| Two tokens same sub, different audience/scope | Do not share cached authorities |
| Mapping policy changes | Cache versioning/invalidation applied |
| DPoP token missing proof yet has scope | Rejected, not downgraded to Bearer |
| mTLS-bound token with fake forwarded cert | Unverified certificate rejected |
| Debug serialization of Authentication | Leaks no raw token/PII |
| Converter called concurrently | No mutable shared state mixing permissions |
| `PERM_ORDER_READ` present yet insufficient ownership | Still denies unauthorized object |

**Test by layer:** converter unit tests, wrapper unit tests, MockMvc controller/route tests, AS-stub integration tests, and E2E through gateways if token sender constraints or custom proxies exist. Never use production tokens, real client secrets, or real user data as fixtures.

## 26. End-to-end scenario: same client, different tokens, different permissions

Suppose AS issues:

```text
Token T_READ:
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.read
  active    = true

Token T_WRITE:
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.write
  active    = true

Token T_BILL:
  client_id = sales-portal
  sub       = user-123
  aud       = billing-api
  scope     = billing.read
  active    = true
```

| Request | Mapping | Outcome per policy |
| --- | --- | --- |
| T_READ → GET order 42 of user-123 | `PERM_ORDER_READ` | May allow after checking ownership |
| T_READ → POST create order | No `PERM_ORDER_WRITE` | 403 |
| T_WRITE → POST in right tenant | `PERM_ORDER_WRITE` | May allow; check business invariants |
| T_WRITE → GET if only read required | Does not automatically get `PERM_ORDER_READ` | 403 unless policy grants read separately |
| T_BILL → GET Orders | Wrong audience | Reject token, do not run Orders converter |
| T_READ → GET order 99 of user-999 | Read authority present yet wrong owner | 403/404 |
| T_READ after revoked by AS | Introspection inactive after cache SLO | 401 |
| T_READ during AS outage and no valid cache | No verification evidence | Fail-closed, grant no permissions |

**Lesson:** same `client_id` or `sub` does not mean two tokens have identical permissions. **Each request must use the authorities of the exact verified token**, with the right audience and state, before applying domain authorization. The converter must not cache permissions by user/client identity to reuse across different tokens.

## 27. Implementation checklist and self-check questions

### Pre-production checklist

- Clearly understand **principal, scope, role, authority, permission**; do not treat them as the same field.
- Verify opaque tokens via **RFC 7662 AS introspection** before mapping authorities.
- Distinguish the OAuth client's `client_id` from the **RS introspection caller's** credential.
- Use a **server-side allowlist** and exact scope mapping; do not create `ROLE_ADMIN` from headers/client input.
- Verify expected audience from trusted configuration before letting the converter grant permissions.
- Accept `scope` types per AS/framework contract (String/List), fail-closed on unfamiliar schemas.
- Only grant permissions tied to verified grants; unknown scopes never open permissions.
- Do not strip principal name/attributes or framework factor authorities uncontrollably.
- Choose the right extension point: introspector decorator for ordinary mapping; `OpaqueTokenAuthenticationConverter` when customizing Authentication itself.
- Verify the bean/filter chain actually uses the configured converter or introspector.
- Routes and services check `hasAuthority`/scope, not just `authenticated()` for sensitive data.
- Object/tenant authorization is enforced at service/database; method security is enabled and tested.
- Do not confuse Client Credentials principals with end-user subjects.
- Cache introspection by issuer/token/caller and TTL/revocation SLO; version authority caches by policy.
- AS outage/credential errors must not fail-open; distinguish invalid tokens from dependency unavailability.
- Sender-constrained tokens must check DPoP/mTLS proof per request; permissions never substitute for proof.
- Do not log raw tokens, full principals, client secrets, DPoP JWTs, or unnecessary user–tenant metadata.
- Have mapping unit tests, AS-stub integration, revoke/cache/fault injection, and E2E policy tests.

### Self-check questions

1. How does `OAuth2AuthenticatedPrincipal` differ from `GrantedAuthority`?
2. Which authority does Spring Security typically map `scope=orders.read` to?
3. How do `hasRole("ADMIN")` and `hasAuthority("ROLE_ADMIN")` relate?
4. Why is adding `ROLE_ADMIN` from `X-Role` a security bug?
5. Where is a custom `Converter<OAuth2AuthenticatedPrincipal, Collection<GrantedAuthority>>` used in the opaque-token pipeline?
6. How do an `OpaqueTokenIntrospector` decorator and `OpaqueTokenAuthenticationConverter` differ in inputs/outputs?
7. Why must a converter have an allowlist for unknown scopes?
8. Can an `active:true` token with `orders.read` and `aud=billing-api` be used at Orders?
9. Why is a token with scope `orders.read` insufficient to read every order?
10. When `scope` is converted by the library to `List<String>`, what risk does a converter parsing it as `String` face?
11. If `scope` is absent, why is returning an empty authorities collection **insufficient** to keep an API safe when the route only configures `authenticated()`?
12. Why does `with(opaqueToken())` in MockMvc not prove AS was called or the converter actually ran?
13. Can two tokens with the same `sub` but different scopes/audiences share cached authorities?
14. When a token is revoked, which caches determine the lag before RS stops granting permissions?
15. What happens if a DPoP-bound token has `PERM_ORDER_READ` yet lacks a valid proof?
16. When AS times out, can the converter grant a default user role to preserve availability?

**Remember:** **A custom authority converter is a translator of permissions from an AS-verified token**, not a place to invent grants. In a Spring Security opaque Resource Server, introspected `scope` can be mapped to `SCOPE_...` or internal permissions via an **allowlisted converter**, then applied in a **decorated `OpaqueTokenIntrospector`** or `OpaqueTokenAuthenticationConverter` when Authentication customization is truly needed. To stay secure, verify **audience, scope, user/client principal type, tenant, object-level authorization, caching/revocation, and fault resilience**; never use client headers, raw tokens, or unverified metadata as a source for granting permissions.

**Standards and Spring Security references:**

- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*, section Extracting Authorities Manually: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *OpaqueTokenAuthenticationConverter API*: https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html
- Spring Security — *OpaqueTokenAuthenticationProvider API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html
- Spring Security — *DefaultOAuth2AuthenticatedPrincipal API*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
