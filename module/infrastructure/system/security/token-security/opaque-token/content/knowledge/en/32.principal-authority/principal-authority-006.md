# Authority Mapping

> **Chapter:** Principals and Authorities  
> **Topic:** Authority mapping  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand how Spring Security converts **verified metadata** from **OAuth 2.0 opaque access token introspection** into **GrantedAuthority**; distinguish **OAuth scope**, **Spring authority**, **role**, and **business object permission**. Know when to use default **scope → SCOPE_** mapping, when to write a custom **OpaqueTokenIntrospector**, and how to control audience, expiration, revocation, tenant, caching, sender binding, and fail-closed behavior to avoid privilege escalation vulnerabilities.

## 1. What is authority mapping?

**Authority mapping** is the process of turning permission data from a verified token or policy source into a set of **GrantedAuthority** instances that Spring Security uses for HTTP/method authorization decisions.

For example, the Authorization Server (AS) responds from the introspection endpoint:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

After checking token validity and Resource Server (RS) policy, Spring can represent the scopes as:

~~~text
SCOPE_orders:read
SCOPE_orders:write
~~~

A method checking read permission:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderSummary readOrder(String orderId, ActorContext actor) {
    return orderAuthorizationService.readAuthorized(orderId, actor);
}
~~~

**Mapping is not token validation.** It does not prove the token was issued by AS, is still active, matches the right audience, is unexpired, or is allowed to read a specific order. Those conditions belong to other verification and authorization steps.

### 1.1. Path from opaque token to permission

~~~mermaid
flowchart TD
    A["Client: Authorization Bearer opaque token"] --> B["Spring Bearer authentication filter"]
    B --> C["OpaqueTokenIntrospector"]
    C --> D["AS introspection: active, aud, exp, scope"]
    D --> E{"Verified, đúng policy RS?"}
    E -->|"Không"| F["Reject; no trusted authorities"]
    E -->|"Có"| G["Verified principal attributes"]
    G --> H["Authority mapper"]
    H --> I["GrantedAuthority collection"]
    I --> J["HTTP/method security"]
    J --> K["Domain, tenant and ownership checks"]
~~~

### 1.2. Two distinct questions

- **Authentication:** Is the presented token genuinely valid for this Resource Server?
- **Authorization:** Is the person or Client represented by the token permitted to perform this action on this resource?

Authority mapping is a step between the two questions, but replaces neither.

## 2. Scope, authority, role, and permission

| Concept | Example | Meaning |
|---|---|---|
| **OAuth scope** | orders:read | Access scope granted by AS to the token |
| **Spring authority** | SCOPE_orders:read | Representation of a permission for Spring to check |
| **Application role** | ROLE_ORDER_SUPPORT | Role per application policy |
| **Domain permission** | Read order 123 of tenant-a | Decision on an actual object |
| **Authentication factor authority** | FACTOR_BEARER | May appear in some Spring Security versions |

### 2.1. Scope is not a role

A token with scope **orders:read** does not automatically prove the subject holds role **ROLE_ORDER_SUPPORT**, nor does it carry permission to read every order in the system.

Conversely, an employee having ROLE_ORDER_SUPPORT in an internal system does not mean the current OAuth token was granted scope orders:read for the right API.

### 2.2. Authority is a string from a trusted origin

~~~java
GrantedAuthority authority =
        new SimpleGrantedAuthority("SCOPE_orders:read");
~~~

The object above is merely Java data. It does not become trustworthy when constructed from untrusted HTTP headers such as:

~~~http
X-Role: ROLE_ADMIN
X-Scope: orders:write
~~~

Client-declared fields **must not be elevated into GrantedAuthority**.

### 2.3. Domain permission depends on the object

~~~text
token active
AND token audience includes orders-api
AND SCOPE_orders:read present
AND order belongs to authorized subject/client/tenant
~~~

A valid scope can still result in **403** if the resource does not belong to the caller. Do not use scope instead of ownership/tenant authorization.

### 2.4. Authority differs from claim

A claim is data describing the token/principal, e.g., **client_id, sub, aud, scope**. An authority is a permission representation after the mapping step. Not every claim creates a permission.

## 3. Related Spring Security components

| Component | Responsibility |
|---|---|
| **BearerTokenAuthenticationFilter** | Receives Bearer credential from HTTP |
| **BearerTokenAuthenticationToken** | Unverified credential |
| **OpaqueTokenIntrospector** | Verifies token and returns principal |
| **SpringOpaqueTokenIntrospector** | HTTP introspection implementation |
| **OAuth2AuthenticatedPrincipal** | Name, attributes, and authorities |
| **DefaultOAuth2AuthenticatedPrincipal** | Commonly used principal implementation |
| **GrantedAuthority** | Contract for a permission |
| **SimpleGrantedAuthority** | String-based authority implementation |
| **BearerTokenAuthentication** | Resulting Authentication for opaque flow |
| **SecurityContext** | Holds the current Authentication |
| **AuthorizationManager / @PreAuthorize** | Checks mapped permissions |

### 3.1. Principal interface

~~~java
OAuth2AuthenticatedPrincipal principal = /* trusted introspection result */;

String name = principal.getName();
Map<String, Object> attributes = principal.getAttributes();
Collection<? extends GrantedAuthority> authorities =
        principal.getAuthorities();
~~~

In this example, the variable `principal` **is assumed to have come from a trusted introspector**. Simply calling `getAuthorities()` is not a new token verification operation.

### 3.2. Introspector contract

~~~java
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

This is a shortened signature; package:

~~~text
org.springframework.security.oauth2.server.resource.introspection
~~~

In the opaque flow, the extension point for custom mapping is typically **OpaqueTokenIntrospector** or a decorator of it. Do not confuse it with **JwtGrantedAuthoritiesConverter**, which is used for the JWT pipeline.

### 3.3. Authentication and principal are not the same

Spring typically creates **BearerTokenAuthentication**, where `getPrincipal()` is an OAuth2AuthenticatedPrincipal. Do not cast Authentication to principal, or assume it is OAuth2User/OidcUser in an opaque Resource Server flow.

### 3.4. Version notes

Spring Security 6.x/7.x may differ in constructors, builders, default authorities, and test APIs. Always check Java APIs against your project's BOM. Do not write business policies depending on a fixed number of authorities if a version adds authorities representing authentication factors.

## 4. Spring default scope mapping

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) describes an introspection response commonly having a `scope` field:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write"
}
~~~

In standard Spring Security opaque Resource Server configuration, scopes are typically mapped to authorities prefixed with **SCOPE_**:

~~~text
orders:read   -> SCOPE_orders:read
orders:write  -> SCOPE_orders:write
~~~

### 4.1. Checking with hasAuthority

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

Do not use `hasRole("orders:read")` to check scope, because the `hasRole` convention usually works with the **ROLE_** prefix, not **SCOPE_**.

### 4.2. Case-sensitive

The strings **SCOPE_orders:read** and **SCOPE_Orders:Read** are normally two distinct authorities. Do not lowercase/uppercase scopes unless permitted by the AS contract.

### 4.3. Exact match, not prefix/substring

Wrong:

~~~java
if (authority.getAuthority().startsWith("SCOPE_orders")) {
    // Nguy hiểm: có thể nhầm read với write hoặc admin.
}
~~~

Right is checking **SCOPE_orders:read** or an explicit mapping table, not inferring permission relationships from similar names.

### 4.4. Java type of the scope claim

The JSON response per RFC may be a space-separated string, yet Spring may normalize the claim inside the principal into a **Collection<String>**. Therefore:

~~~java
String scope = principal.getAttribute("scope");
~~~

is not guaranteed to work across every introspector/version. Preferably use already-mapped **getAuthorities()** or validate the type per contract before parsing yourself.

### 4.5. Unknown scope

If AS returns a new scope not in app policy, do not automatically map it to admin or global permissions. If support is needed, update the **allowlist, tests, and version policy**.

## 5. RFC 7662 and the permission data contract

Example introspection:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

| Field | Contribution to authorization | Notes |
|---|---|---|
| **active** | Prerequisite before trusting token | AS confirms status |
| **scope** | OAuth permission mappable to SCOPE_ | Does not equal domain permission |
| **aud** | Resource Server restriction | RS must verify when required by contract |
| **exp** | Time limit | Important for caching and policy |
| **iss** | AS/issuer context | Trust must come from AS connection/config |
| **sub** | Subject represented by token | Not always an end-user |
| **client_id** | OAuth Client | Not a role on its own |
| **cnf** | Confirmation metadata | Does not prove sender proof was checked |
| **app_roles** | Custom extension | Map only if AS is authoritative for granting roles |

### 5.1. active=true is not enough for every API

A token intended for **payments-api** can be reported by AS as `active=true` in an introspection profile. That does not make it usable at **orders-api**. Audience validation must occur at a clear trust boundary.

### 5.2. Optional metadata

Aside from `active`, many RFC 7662 metadata fields are **optional**, including `aud`, `exp`, `sub`, and `scope`. If RS requires `aud`/`exp` to grant permissions accurately, specify the requirement in the AS–RS contract or apply an equivalent policy.

### 5.3. token_type_hint is not proof of an access token

An introspection request may contain:

~~~text
token_type_hint=access_token
~~~

This is only a hint. AS/RS must ensure refresh tokens, authorization codes, or ID tokens are not accepted as access tokens at RS.

### 5.4. Do not self-escalate permissions from client_id

A Client ID like **orders-web** identifies the OAuth Client; it does not carry `ROLE_ADMIN` or `ROLE_ORDER_SUPPORT`. If Client-based authorization is needed, a separate verified policy is required.

## 6. Clear authority naming conventions

| Namespace | Example | Basis for granting permission |
|---|---|---|
| **SCOPE_** | SCOPE_orders:read | OAuth access token scope |
| **ROLE_** | ROLE_ORDER_SUPPORT | Role granted by app or trusted policy |
| **PERM_** | PERM_ORDER_VIEW | Permission per explicit mapping |
| **FACTOR_** | FACTOR_BEARER | Authentication factor per framework |

### 6.1. Do not confuse ROLE_ with scope

If AS provides a scope named **ROLE_ADMIN**, Spring default mapping may create **SCOPE_ROLE_ADMIN**, not **ROLE_ADMIN**. Do not write code that says "if you see ADMIN, grant the role."

### 6.2. Role mapping needs an authoritative source

Before mapping a custom **app_roles** claim:

- Does AS verify this role or merely forward a Client profile?
- Does the role apply to the right application and tenant?
- Who is authorized to grant/change it?
- Could the Client inject the claim via the token request?
- Must the role permission be revoked promptly when staff change positions?
- Have audience and identity been verified?

### 6.3. A permission must not be overly broad

For example:

~~~text
orders:read -> PERM_ORDER_VIEW
orders:write -> PERM_ORDER_CREATE
orders:cancel -> PERM_ORDER_CANCEL
~~~

This is an **illustrative policy** table, not Spring's default mapping. Never map **orders:write** to **ROLE_GLOBAL_ADMIN**.

### 6.4. Augment or replace?

- **Augment:** Keep original `SCOPE_` authorities, add approved `PERM_`. Useful during migrations.
- **Replace:** Keep only mapped permissions. Requires full migration to avoid breaking rules checking `SCOPE_` and accidentally granting new permissions.

Do not customize just to have more authorities; default `SCOPE_` is sufficient for many APIs.

## 7. Trust boundary before creating authorities

~~~mermaid
flowchart TD
    A["Opaque access token"] --> B["AS introspection over HTTPS"]
    B --> C{"active and trusted AS?"}
    C -->|"Không"| D["No trusted principal"]
    C -->|"Có"| E{"Token class, aud, exp match policy?"}
    E -->|"Không"| D
    E -->|"Có"| F["Verified scopes/claims"]
    F --> G["Explicit authority mapping"]
    G --> H["OAuth2AuthenticatedPrincipal"]
    H --> I["HTTP/method authorization"]
    I --> J["Object and tenant policy"]
~~~

### 7.1. Do not trust Client-supplied data

The following inputs **cannot** become authorities without trusted validation:

~~~text
X-Role: ROLE_ADMIN
X-Scope: orders:write
?role=admin
JSON body: scope = orders:write
X-Tenant-ID: arbitrary-tenant
Unverified JWT payload
Untrusted forwarded-user header
~~~

### 7.2. Do not skip introspection if a token looks valid

An opaque token may just be a random string; a long token or one with dots does not prove it is active. The right order is **read → verify → map → authorize**.

### 7.3. Do not create a principal when AS is unavailable

An AS timeout/5xx is an inability to verify the token, **not** a reason to create a principal with a default `ROLE_USER`. Design **fail closed**, optionally using an unexpired verified cache within risk budgets.

### 7.4. Sender-constrained tokens

If AS returns **cnf.jkt** for DPoP or **cnf.x5t#S256** for mTLS, mapping scopes does not replace verifying the proof/key/certificate on the request. Do not downgrade to Bearer when the proof is missing/invalid.

## 8. Configuring Spring Boot opaque Resource Server

### 8.1. Maven

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
</dependencies>
~~~

Use Spring Boot dependency management/BOM; do not force incompatible versions.

### 8.2. application.yml

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: REPLACE_WITH_RUNTIME_SECRET
~~~

Use a protected secret manager/environment. **Do not commit real Client secrets** or log the entire configuration at startup.

### 8.3. HttpSecurity

~~~java
@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authz -> authz
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

The example needs appropriate imports and separate policies for PUT/PATCH/DELETE. **HTTP route rules do not replace domain ownership checks.** If session cookies exist, evaluate CSRF separately instead of disabling it out of habit.

### 8.4. Principal injection

~~~java
@GetMapping("/whoami")
Map<String, String> whoami(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return Map.of("name", principal.getName());
}
~~~

This example returns a minimal field; do not return all attributes/principal, as sensitive metadata could leak.

## 9. SecurityFilterChain and method security

### 9.1. HTTP-level authorization

~~~java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

Spring compares the exact mapped authority string; it does not check object ownership automatically.

### 9.2. Method-level authorization

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}

@Service
class OrdersService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String id, TrustedActor actor) {
        return orderRepository.getAuthorized(id, actor);
    }
}
~~~

The **TrustedActor** and **getAuthorized** abstractions are implemented by the project. If `@EnableMethodSecurity` is missing in the relevant configuration, annotations may not protect methods as expected: test it.

### 9.3. OR and AND are very different

~~~java
@PreAuthorize("hasAnyAuthority('SCOPE_orders:read', 'ROLE_ORDER_SUPPORT')")
~~~

permits **either** permission. If business policy requires both OAuth scope and internal role, do not use OR; design an AND condition matching requirements and test the single-permission case.

### 9.4. `authenticated()` alone is insufficient

~~~java
.anyRequest().authenticated()
~~~

only requires authentication. It does **not** require `orders:write` on POST or restrict access by tenant.

## 10. Principles of custom authority mapping

Before writing custom code, evaluate whether default `SCOPE_` meets needs. If customization is needed:

1. Accept only **verified principals** from a real introspector.
2. Enforce audience/exp/token class per RS contract.
3. Map using an **exact allowlist**, not arbitrary substrings/regexes.
4. Do not grant `ROLE_ADMIN` from Client-declared fields.
5. Explicitly choose whether to preserve or replace original authorities.
6. Never let missing/malformed claims grant default permissions.
7. Keep principal name/attributes consistent.
8. Do not log raw access tokens, Client secrets, or the full principal.
9. Cache/invalidate according to policy version and revocation budget.
10. Test both proper grants and **not** over-granting permissions.

### 10.1. Substring anti-pattern

~~~java
if (scopeText.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
~~~

Merely having another scope with "admin" in its name can cause privilege escalation. Use an exact policy map.

### 10.2. Indiscriminate casting anti-pattern

~~~java
String scopes = String.valueOf(principal.getAttribute("scope"));
~~~

If the data is a collection/map/number, `toString` does not reflect the AS contract format. For scopes, prefer using **`SCOPE_` authorities normalized by the delegate**, or normalize claims using explicit type-checking code.

## 11. From OAuth scopes to application permissions

Once Spring maps scopes to `SCOPE_` authorities, an application sometimes wants to create additional OAuth-independent permissions like **PERM_ORDER_VIEW**. That is an **application-approved mapping**, not default RFC 7662 behavior.

| Verified authority | Added permission | Understood scope |
|---|---|---|
| SCOPE_orders:read | PERM_ORDER_VIEW | View orders with access permission |
| SCOPE_orders:write | PERM_ORDER_CREATE | Create orders per tenant policy |
| SCOPE_orders:cancel | PERM_ORDER_CANCEL | Cancel orders per business conditions |
| SCOPE_reports:read | PERM_REPORT_VIEW | View permitted reports |
| SCOPE_reports:export | PERM_REPORT_EXPORT | Export permitted reports |

### 11.1. Map only exact strings

Do not use **startsWith("SCOPE_orders")** to create an admin permission or assume `orders:read` includes `orders:write`. Similar names do not create an automatic hierarchy.

### 11.2. Keep `SCOPE_` or replace?

- **Augment:** keep `SCOPE_` authorities created by the delegate, then add approved `PERM_`. Suitable when HTTP/method rules still check OAuth scopes.
- **Replace:** leave only normalized `PERM_` or `ROLE_`. Must audit all policies and have migration tests to avoid breaking legacy endpoints' permissions.

In many systems, **no custom mapping is needed**: using `SCOPE_` directly is simpler and safer.

### 11.3. Unknown scopes must not generate permissions

If AS grants a new scope **orders:delete-all** while the mapper has not been updated, it must not automatically grant `PERM_ORDER_DELETE_ALL` by guessing the name. Adding new scopes requires review and tests.

## 12. Java: an authority-mapping decorator safely implemented

Below is an **OpaqueTokenIntrospector decorator**. It calls an AS-verifying delegate, checks audience/expiration per API contract, preserves original authorities, and only adds permissions from an allowlist table.

### 12.1. Implementation

~~~java
package example.security;

import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthorityMappingIntrospector
        implements OpaqueTokenIntrospector {

    private static final Map<String, String> MAPPING = Map.of(
        "SCOPE_orders:read", "PERM_ORDER_VIEW",
        "SCOPE_orders:write", "PERM_ORDER_CREATE",
        "SCOPE_orders:cancel", "PERM_ORDER_CANCEL",
        "SCOPE_reports:read", "PERM_REPORT_VIEW",
        "SCOPE_reports:export", "PERM_REPORT_EXPORT"
    );

    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public OrdersAuthorityMappingIntrospector(
            OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Xac minh truoc, map sau.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(rawToken);

        Map<String, Object> attributes = verified.getAttributes();

        if (!hasAudience(attributes.get("aud"), "orders-api")) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant expiration = toInstant(attributes.get("exp"));
        if (expiration == null
                || !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token expired");
        }

        List<GrantedAuthority> result =
                new ArrayList<>(verified.getAuthorities());

        Set<String> names = new HashSet<>();
        for (GrantedAuthority authority : result) {
            if (authority.getAuthority() != null) {
                names.add(authority.getAuthority());
            }
        }

        for (GrantedAuthority verifiedAuthority
                : verified.getAuthorities()) {
            String target = MAPPING.get(
                    verifiedAuthority.getAuthority());

            if (target != null && names.add(target)) {
                result.add(new SimpleGrantedAuthority(target));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(),
                attributes,
                List.copyOf(result)
        );
    }

    private static boolean hasAudience(
            Object rawAudience, String required) {
        if (rawAudience instanceof String aud) {
            return required.equals(aud);
        }
        if (rawAudience instanceof Collection<?> audiences) {
            return audiences.stream().anyMatch(required::equals);
        }
        return false;
    }

    private static Instant toInstant(Object rawExp) {
        if (rawExp instanceof Instant instant) {
            return instant;
        }
        if (rawExp instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (rawExp instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null;
    }
}
~~~

### 12.2. Conditions of use

This example **is not an implementation for every AS**. It assumes:

- The delegate is configured with a trusted AS, verifies `active`, and accepts only valid **access tokens**.
- The AS/RS contract requires **aud** and **exp** metadata.
- Spring or the delegate already created proper **SCOPE_ authorities** from verified scopes.
- Application policy approves the MAPPING above.
- Sender-binding such as DPoP/mTLS, if present, is verified at the appropriate boundary.
- Tenant/ownership permissions are still checked at the domain layer.

RFC 7662 does not require every introspection response to contain `aud`/`exp`. For an RS requiring those two fields, missing values must be rejected per **deployment contract**, rather than assuming the RFC mandates them by default.

### 12.3. Why use `verified.getAuthorities()`?

Because Spring can normalize `scope` from a JSON string into a Collection, the mapper uses the authorities already normalized by the delegate. However, **the delegate must also be trusted**; if it arbitrarily grants `ROLE_ADMIN`, the mapper preserves that dangerous role. Code review/test the entire authentication chain.

### 12.4. Clock and exp types

Injecting **Clock** enables testing the `now=exp` boundary; the example only supports `Instant`/`Long`/`Integer`. Production should normalize epoch seconds, prevent overflows/wrong types, and define a clear clock-skew policy. Do not invent fake expirations if AS omits the field.

### 12.5. Do not log raw tokens for debugging

Exceptions contain only the error category. Do not log `rawToken`, the Authorization header, or full attributes when mapping fails.

## 13. Registering a custom introspector in Spring Boot

~~~java
@Configuration
class OpaqueAuthorizationConfig {

    @Bean
    Clock authorizationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            IntrospectionSettings settings,
            Clock authorizationClock) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new OrdersAuthorityMappingIntrospector(
                delegate, authorizationClock);
    }
}
~~~

Imports for these types belong to Spring Context, Java Time, and Spring Security's introspection package. **IntrospectionSettings** is a project-created configuration record, not a built-in Spring class:

~~~java
record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret) {}
~~~

### 13.1. Version-specific builder

The builder **SpringOpaqueTokenIntrospector.withIntrospectionUri(...)** belongs to newer Spring Security releases (such as 6.5+); older lines may use different constructors/classes. Always check actual Javadoc and dependency BOM.

### 13.2. Avoid conflicting multiple beans

If the app has multiple `OpaqueTokenIntrospector` beans/FilterChains, verify the right chain for `/orders/**` actually uses the decorator with `aud`/`exp` checks. If routes pass through a different chain, the new mapping may not apply.

### 13.3. Do not take the introspection endpoint from the request

The AS URI must come from trusted configuration. Letting the Client choose the endpoint via headers/queries can expose RS to SSRF or trusting metadata from a spoofed system.

### 13.4. Protecting RS → AS credentials

The introspection caller's client secret is not the end user's access token; it needs a secret manager, rotation, TLS, and least-privilege authorization at AS. Do not log the entire config object.

## 14. Custom role mapping: only with an authoritative source

An AS may provide a **custom claim** for the application:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "app_roles": ["order_support"]
}
~~~

**app_roles is not a mandatory RFC 7662 field.** Only map it to `ROLE_ORDER_SUPPORT` when AS is trusted as the source of that role, the claim matches the proper audience/tenant, and the Client cannot modify it.

### 14.1. Explicit role mapping

~~~text
order_support  -> ROLE_ORDER_SUPPORT
order_auditor  -> ROLE_ORDER_AUDITOR
unknown value  -> no role
~~~

Do not use **ROLE_ + arbitraryIncomingRole.toUpperCase()** and grant broad permissions from unvalidated claims.

### 14.2. Type checking and allowlist

~~~java
Object rawRoles = verified.getAttribute("app_roles");

if (rawRoles instanceof Collection<?> values) {
    for (Object role : values) {
        if ("order_auditor".equals(role)) {
            // Khi issuer, audience, tenant và role
            // issuance contract đã được xác minh.
            authorities.add(new SimpleGrantedAuthority(
                "ROLE_ORDER_AUDITOR"
            ));
        }
    }
}
~~~

This is an illustrative snippet only, not yet expressing a complete trusted role policy. Do not deploy to production without verifying AS authority and tenant context.

### 14.3. Do not skip OAuth scopes because of a role

An application may require **SCOPE_reports:export AND ROLE_ORDER_AUDITOR**. A role is not automatically a reason to bypass access token scope restrictions.

### 14.4. Role changes and revocation

If a role is revoked at the policy source, a cached principal may still carry the old role within its TTL. A policy version, invalidation, or revalidation before sensitive operations is needed.

## 15. Multi-issuer and authority namespaces

A Resource Server may trust multiple ASs. The same scope name **orders:read** is not guaranteed to carry the same meaning or be permitted in the same audience if two ASs have different policies.

### 15.1. Identity collisions

~~~text
Issuer A / sub=user-42
Issuer B / sub=user-42
~~~

Do not automatically treat them as the same person. Identity keys may have to include **trusted issuer + subject**, along with tenant context.

### 15.2. Do not pick AS from an unverified token

An opaque token may contain no readable `iss` claim. RS must select the introspection endpoint based on trusted configuration/routing, rather than reading unverified data in the token to pick an arbitrary endpoint.

### 15.3. Separate mappings by issuer

~~~yaml
trusted_issuers:
  internal-as:
    audience: orders-api
    mapping_profile: internal-orders-v2
  partner-as:
    audience: orders-api
    mapping_profile: partner-orders-v1
~~~

Illustrative schema, not default Spring configuration. Issuer, caller trust, and mapping profile must be verified before granting permissions.

### 15.4. Do not share a generic admin role across ASs

A partner token with a custom **admin** claim does not automatically become `ROLE_GLOBAL_ADMIN` in internal `orders-api`. Only map roles per contract with resource and tenant limits.

## 16. Tenant-aware authorities and object-level authorization

A token may carry custom tenant metadata:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "tenant-a"
}
~~~

**tenant_id** must only be trusted if guaranteed by AS/an authoritative source. It is not by itself permission on every order.

### 16.1. Valid tenant is necessary, not sufficient

~~~text
Token tenant: tenant-a
Requested order: tenant-b/order-123
Decision: deny
~~~

Match the object's tenant at the domain/data layer. Do not trust Client query/path tenants as proof the caller is permitted.

### 16.2. Tenant-scoped roles

If a user is `ROLE_TENANT_ADMIN` in `tenant-a`, this role does not automatically apply to `tenant-b`. Policy must bind the role to tenant identity/relationship, or use a tenant-checking permission service.

### 16.3. Verification order

~~~text
AS active and trusted
AND audience includes orders-api
AND SCOPE_orders:read
AND trusted actor belongs to tenant
AND order belongs to tenant
AND actor can read this order
~~~

Do not push all ownership logic into static role strings like `ROLE_TENANT_ADMIN` and forget to check the resource.

## 17. Client-only tokens and service-to-service

Tokens issued via **client_credentials** can represent a workload/Client with no end-user.

~~~json
{
  "active": true,
  "client_id": "batch-order-sync",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

### 17.1. Client ID is not a user ID

Do not assume `principal.getName()` or `client_id` is a user owner. For delegated user APIs, specify the token profile/subject explicitly; for service APIs, use dedicated workload permissions.

### 17.2. Client scopes still have limits

A batch sync client with `orders:read` lacks `orders:write` permission. It may also be limited to viewing data for a specific organization.

### 17.3. Downstream audience

If `orders-api` calls `inventory-api`, do not reuse the token with `aud=orders-api`. Token exchange (RFC 8693) or a separate access token issued by AS for `inventory-api` may be needed.

### 17.4. Do not turn Client scopes into system-wide roles

A machine with scope `orders:read` must not get `ROLE_SUPERADMIN` via `client_id.startsWith("batch")`. Mapping policies must be explicit and audited.

## 18. OR and AND in method authorization

### 18.1. Scope alone

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

can fit APIs requiring only scope and domain ownership.

### 18.2. Scope plus role

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_reports:export') " +
    "and hasAuthority('ROLE_ORDER_AUDITOR')"
)
~~~

Both permissions must be present. If the role belongs to a specific tenant, separate tenant authorization is required.

### 18.3. Scope or role

~~~java
@PreAuthorize(
    "hasAnyAuthority('SCOPE_orders:read', 'ROLE_ORDER_SUPPORT')"
)
~~~

This is **OR**, requiring only one permission. Do not use this expression if policy mandates the Client must hold the OAuth scope even when having an internal role.

### 18.4. A role does not automatically override scope

If AS issued an access token only for read, the user being an admin in the app does not make the token valid for write. A policy letting a role override scope must be explicitly designed, approved, and tested; for OAuth APIs, scope remains a critical boundary.

## 19. Caching authority mapping and revocation lag

Opaque access tokens usually require network calls to AS for introspection. Caching **verified principals** can reduce latency and AS load, but creates a window where metadata/authorities are stale.

### 19.1. Revocation lag

~~~text
09:00  AS trả active=true, scope=orders:read.
09:00  RS cache principal có SCOPE_orders:read.
09:01  AS revoke token hoặc quyền bị rút.
09:02  Cache ở RS có thể vẫn còn active=true.
09:03  TTL hết; lần introspection kế tiếp nhận inactive.
~~~

**A mapped principal does not automatically know the token was revoked**. A revocation-lag budget and business-aligned TTL/invalidation are needed.

### 19.2. TTL based on exp

~~~text
remaining = token_expiration - now

positive_cache_ttl = max(
    0,
    min(
        resource_policy_max_ttl,
        remaining - safety_margin
    )
)
~~~

Do not cache principals/authorities past expiration. If AS does not return `exp` yet the contract allows it, a separate approved short-bounded cache policy is needed instead of fabricating an expiration.

### 19.3. Cache keys with full context

Do not use raw Bearer tokens as Redis keys, metric labels, or log fields. You can construct:

~~~text
HMAC-SHA256(cache_secret, raw_token)
+ trusted_issuer_id
+ expected_resource_audience
+ mapping_policy_version
+ tenant_context_if_applicable
~~~

Combine components with unambiguous encoding. A cache entry for `orders-api` is not automatically valid for `payments-api`, even if the token string is identical.

### 19.4. Cache before or after mapping?

| Design | Benefit | Risk |
|---|---|---|
| Cache verified AS metadata | Can apply new mapping policies | Must protect raw metadata, exp, aud |
| Cache mapped principal | Reduces mapping CPU | Old policies/roles persist until invalidation |
| Cache domain authorization | Very fast on static resources | Ownership/tenant can change independently |
| Cache sender proof | Not equivalent to introspection cache | DPoP `jti` replay store must update per request |

### 19.5. Invalidation by policy version

When mapping changes from v1 to v2, a cached principal with v1 `PERM_` can cause wrong permission grants. One solution is namespacing the cache by **mapping_policy_version** and invalidating old entries.

### 19.6. Sender-bound access tokens

An introspection cache hit does not allow skipping DPoP proof/mTLS binding on subsequent requests. If the token is valid only when the Client possesses the key/certificate, permissions cannot be applied when proof fails.

## 20. Distinguishing invalid tokens from AS unavailability

| Situation | Issue category | Authority mapping |
|---|---|---|
| AS returns active=false | Invalid/inactive credential | Do not map |
| Access token expired | Invalid credential | Reject |
| Wrong audience | Token not intended for RS | Reject |
| Refresh/ID token presented as AT | Token-class confusion | Reject |
| Wrong RS introspection caller credential | AS caller authentication/config | Do not create principal |
| AS timeout or HTTP 500 | AS unavailable | Do not create permissions from unverified data |
| AS returns malformed response | Data contract failure | Grant no permissions |
| Missing exp when RS requires | Policy check failure | Reject |
| Unknown scope | No mapping | Do not create new `PERM_` |
| Insufficient scope | Authorization failure | Deny action |
| Right scope but order wrong tenant | Domain authorization failure | Deny object |

### 20.1. Do not catch-all and grant ROLE_USER

Anti-pattern:

~~~java
try {
    return delegate.introspect(rawToken);
}
catch (Exception exception) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback",
        Map.of("sub", "fallback"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

Both AS outages and fake tokens get authenticated with a fallback principal. This is an **authentication bypass**; never use in production.

### 20.2. Infrastructure errors do not prove an expired token

An AS timeout does not equal `active=false`. Classify errors so operations detect AS outages, without **failing open**. HTTP 503 can be the policy for validation unavailable; do not claim Spring returns 503 automatically for every exception.

### 20.3. Appropriate authorization responses

- **401 invalid_token:** credential was not verified valid.
- **403 insufficient_scope:** valid token lacking mandatory scope.
- **403 domain forbidden:** valid principal but resource/tenant is not permitted.
- **5xx per policy:** AS/introspection infrastructure unavailable.

Exact error mapping depends on Spring Security version, `AuthenticationEntryPoint`, and `AccessDeniedHandler`. Do not put raw tokens, sensitive claims, or Client secrets into error responses.

## 21. Scope mapping must preserve least privilege

### 21.1. Do not assume write implies all other permissions

Some products define **orders:write** as including create/update without read or cancel; others differ. Do not infer read/cancel/admin permissions from the name `write` unless defined in the contract.

### 21.2. Dangerous permissions must be explicit

Permissions such as:

~~~text
PERM_ORDER_DELETE_ALL
PERM_REPORT_EXPORT_ALL_TENANTS
ROLE_GLOBAL_ADMIN
PERM_USER_IMPERSONATE
~~~

need dedicated grant sources, change management, logging/auditing, and tests. Do not add them via a rule like "having `orders:*` scope grants everything."

### 21.3. Scopes for Token A do not carry over to Token B

Two access tokens of the same subject can be granted different scopes. Do not cache authorities by **sub** alone and apply them to all of the user's tokens.

~~~text
Token A: sub=user-42, scope=orders:read
Token B: sub=user-42, scope=profile:read
~~~

If cached by `user-42`, Token B could accidentally inherit `orders:read` from Token A — a severe vulnerability.

### 21.4. Roles change over time

A user who was once an auditor but just had permissions revoked needs revalidation/invalidation. If role policy comes from outside AS, determine when policy is checked rather than relying solely on a cached principal from an old login.

### 21.5. A token for Client A cannot automatically be used for Client B

AS can bind grants and scopes to a Client. If a Client is not allowed `orders:write`, the mapper must not grant it by trusting an HTTP request `client_id` field.

## 22. DPoP, mTLS, and authority mapping

### 22.1. Authority does not replace proof-of-possession

A DPoP-bound token may have:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Even if the principal has **SCOPE_orders:read**, RS must verify the DPoP proof, public key thumbprint, **htm, htu, ath, iat, jti, nonce** per profile before considering the request valid.

### 22.2. Bearer scheme does not replace DPoP scheme

~~~http
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Do not switch to Bearer and drop proof just to reuse mapping code. **Default Bearer opaque introspection does not guarantee full RFC 9449 DPoP support.**

### 22.3. mTLS-bound access tokens

If AS returns **cnf.x5t#S256**, RS must verify the Client certificate over a trusted channel and match the thumbprint. Merely reading confirmation metadata in the principal does not prove the Client holds the private key.

### 22.4. Multi-hop APIs

If a Gateway verifies sender proof on behalf of RS, the backend needs a solid trust boundary: authenticated internal channel, no bypass, integrity-protected context, and full scope/audience/tenant. Do not simply trust a Client-sent `X-Role`.

## 23. WebFlux and reactive authority mapping

With Spring MVC/Servlet, **OpaqueTokenIntrospector** is a synchronous interface. With WebFlux, use **ReactiveOpaqueTokenIntrospector**:

~~~java
public interface ReactiveOpaqueTokenIntrospector {
    Mono<OAuth2AuthenticatedPrincipal> introspect(String token);
}
~~~

The signature is a concise description of the API.

### 23.1. Authority mapping retains the same meaning

`OAuth2AuthenticatedPrincipal` holds name, attributes, and authorities. Being reactive or Servlet **does not change the meaning of scopes/roles**.

### 23.2. Reactive decorator

A conceptual skeleton:

~~~java
public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
    return delegate.introspect(token)
        .map(verified -> mapVerifiedPrincipal(verified));
}
~~~

The **mapVerifiedPrincipal** function must apply audience/exp/trusted mapping policies and raise an appropriate error if checks fail. This is pseudocode for a reactive class, not a complete implementation.

### 23.3. Do not block the event loop

Do not arbitrarily call **block()** from a reactive pipeline to use a Servlet introspector or external policy DB client. Choose reactive-capable HTTP clients/permission services or configure an appropriate scheduler per framework guidance.

### 23.4. SecurityContext differs

Servlet typically uses `SecurityContextHolder`; Reactive uses Reactor Context/`ReactiveSecurityContextHolder`. Do not cache principals in static/global variables or assume ThreadLocal propagates across reactive tasks.

### 23.5. Testing WebFlux

`WebTestClient` has OAuth2 opaque token test support in compatible Spring Security versions. Separate **mock principal authorization tests** from **reactive introspection integration tests**, just like Servlet.

## 24. Unit tests: default scope and custom permission

Mappers can be unit-tested using a fake delegate only inside **test code**. Fake delegates must never enter production because they create principals without calling AS.

### 24.1. Fixed Clock

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T00:00:00Z"),
    ZoneOffset.UTC
);
~~~

Use a fake `Clock` so deterministic `exp` tests do not depend on the current date.

### 24.2. Verified-like principal in tests

~~~java
OpaqueTokenIntrospector stub = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    );

OrdersAuthorityMappingIntrospector subject =
    new OrdersAuthorityMappingIntrospector(stub, fixed);

OAuth2AuthenticatedPrincipal result =
    subject.introspect("TEST_ONLY_OPAQUE_TOKEN");

assertTrue(result.getAuthorities().stream()
    .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));

assertTrue(result.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_VIEW".equals(a.getAuthority())));

assertFalse(result.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_CREATE".equals(a.getAuthority())));
~~~

This is a snippet inside a **JUnit test** with appropriate imports; not production code. It checks that the mapper **does not turn read into write**.

### 24.3. Reject wrong audience

~~~java
OpaqueTokenIntrospector wrongAudience = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("payments-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        wrongAudience, fixed).introspect("TEST_TOKEN"));
~~~

### 24.4. Reject expired

~~~java
OpaqueTokenIntrospector expired = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2029-12-31T23:59:59Z")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        expired, fixed).introspect("TEST_TOKEN"));
~~~

### 24.5. Delegate failure must not be swallowed

~~~java
OpaqueTokenIntrospector invalid = token -> {
    throw new BadOpaqueTokenException("inactive");
};

assertThrows(BadOpaqueTokenException.class,
    () -> new OrdersAuthorityMappingIntrospector(
        invalid, fixed).introspect("TEST_INVALID_TOKEN"));
~~~

### 24.6. Unknown scope creates no new `PERM_`

~~~java
OpaqueTokenIntrospector unknown = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:05:00Z")
        ),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_orders:delete-all"))
    );

OAuth2AuthenticatedPrincipal result =
    new OrdersAuthorityMappingIntrospector(
        unknown, fixed).introspect("TEST_TOKEN");

assertFalse(result.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().startsWith("PERM_")));
~~~

Because the custom mapper **preserves original `SCOPE_`**, unknown `SCOPE_` may remain present. However, no endpoint should grant permissions based on careless wildcards or prefixes; if policy requires blocking unknown scopes completely, add validation and corresponding tests.

### 24.7. Additional tests needed

- Null/empty/wrong-type `aud`, `exp`.
- Boundary `now=exp`.
- Existing `PERM_` authority and duplicate prevention.
- Missing or unknown role claims.
- Scope casing mismatches.
- Read token does not grant write.
- Multi-tenant roles do not cross tenants.
- AS outage returns no fallback principal.

## 25. MockMvc: testing authorization differs from testing introspection

Spring Security Test provides **SecurityMockMvcRequestPostProcessors.opaqueToken()** to test controllers with a mocked principal.

### 25.1. Test with scope

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )))
    .andExpect(status().isOk());
~~~

The test assumes domain fixtures are valid and the request is allowed. **opaqueToken() does not call AS** to verify a real token.

### 25.2. Test missing scope

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read")
        )))
    .andExpect(status().isForbidden());
~~~

If it returns 200, the route may not be protected by an authority rule or lacks method security. Check the actual configuration.

### 25.3. Test mapping-generated `PERM_`

~~~java
OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read"),
            new SimpleGrantedAuthority("PERM_ORDER_VIEW")
        )
    );

mvc.perform(get("/orders/123")
    .with(opaqueToken().principal(principal)));
~~~

Used to test method authorization once authorities exist. **Does not prove the custom mapper ran** — test the mapper separately.

### 25.4. Test header-to-AS path

To verify the real filter reads Authorization and calls the introspector, send:

~~~java
mvc.perform(get("/test/me")
    .header(HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_OPAQUE_TOKEN"));
~~~

Configure a real test SecurityFilterChain and a mock/test-only introspector at the boundary to verify the exact token. Then run separate AS integration tests checking actual HTTP introspection.

### 25.5. Do not treat mock opaqueToken as production policy

If unit tests just inject a `ROLE_ADMIN` principal and the endpoint returns 200, that does not prove AS can verify the role. Verify **authority provenance** and the AS/RS contract thoroughly.

## 26. Integration tests for mapping and AS

A mock Introspector returning a fake principal only tests in-app policy; you must test against a real AS HTTP response or a faithful AS stub to verify the boundaries.

### 26.1. Positive AS case

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Fixed `exp` is illustrative only. In real tests, generate `exp` from a test `Clock` so tests do not fail as dates change.

### 26.2. Negative cases

- `active=false`.
- Expired token.
- Wrong audience.
- Missing `aud` or `exp` when required.
- Malformed `scope`/`exp`.
- AS returns 401/403 for introspection caller.
- AS returns 500, 429, or times out.
- Invalid AS TLS certificate.
- Token belonging to refresh/ID class.
- Read scope used for write.
- Same subject, two access tokens with different scopes.
- Stale cache after revocation.
- Wrong or missing sender constraint proof.

### 26.3. Verify verified claims cannot be altered by Client

Try adding HTTP headers:

~~~http
X-Role: ROLE_ADMIN
X-Scope: orders:write
X-Tenant-ID: tenant-b
~~~

and confirm they **do not change** principal authorities unless a trusted delegation architecture exists.

### 26.4. Safe observability

Measure latency, cache hits, AS unavailable rate, audience mismatches, denied actions, and role-map policy versions. Do not log raw tokens, Client secrets, introspection request bodies, or full attributes maps.

## 27. Case study 1: order-web reading an order

### 27.1. Context

~~~text
Authorization Server: auth.example.vn
Resource Server: orders-api
Token format: opaque
Audience required: orders-api
Scope: orders:read
Tenant: tenant-a
Policy mapping:
  SCOPE_orders:read -> PERM_ORDER_VIEW
~~~

### 27.2. Token introspection

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "tenant_id": "tenant-a"
}
~~~

### 27.3. Mapping result

~~~text
principal.name = user-42

authorities:
  SCOPE_orders:read
  PERM_ORDER_VIEW
~~~

### 27.4. Domain check

Request **GET /orders/123** is allowed only if order 123 belongs to `tenant-a` and `user-42` or a valid delegation has access permission.

### 27.5. Attack using another tenant's token

If the token has the right scope and audience yet the target order belongs to `tenant-b`, scope method authorization may pass; **domain authorization must deny**.

### 27.6. Attack altering scope via query

A request with **?scope=orders:write** does not cause the principal to gain `PERM_ORDER_CREATE`. The mapper trusts only AS-verified scopes.

## 28. Case study 2: sensitive reports and auditor role

### 28.1. Policy

To export internal reports, the system requires:

~~~text
SCOPE_reports:export
AND ROLE_ORDER_AUDITOR from trusted policy
AND report belongs to actor's tenant
AND export permitted by data classification
~~~

### 28.2. Token with scope only

~~~json
{
  "active": true,
  "scope": "reports:export",
  "aud": ["orders-api"],
  "sub": "user-99"
}
~~~

Without a trusted `ROLE_ORDER_AUDITOR`, **deny**; do not auto-grant the role when the scope contains the word "export."

### 28.3. Role only in another tenant

If `user-99` is an auditor in `tenant-a` while the report belongs to `tenant-b`, do not grant cross-tenant access via a global `ROLE_ORDER_AUDITOR`. Tenant policy must be checked.

### 28.4. When a role is revoked

Revalidation/permission service check before data export may be required, rather than relying entirely on cached authority of an unexpired access token.

### 28.5. Audit events

Log safe events with actor reference and outcome; do not log raw access tokens or the entire introspection response. Minimize PII metadata per policy.

## 29. Case study 3: mixing up permissions mapped across Clients

### 29.1. Two tokens of the same subject

~~~text
Token A:
  sub=user-42
  aud=orders-api
  scope=orders:read

Token B:
  sub=user-42
  aud=orders-api
  scope=profile:read
~~~

If a permissions cache uses **sub=user-42** as its key and stores Token A's authority mapping result, Token B might be returned **PERM_ORDER_VIEW** despite lacking the `orders:read` scope.

### 29.2. Root cause

The system confused **user identity** with **per-token authorization decision**. Same subject does not mean each access token has the same scopes, expiration, audience, sender-binding, or Client.

### 29.3. Fix

- Cache verified token state by a protected token fingerprint.
- Namespace by issuer, audience, tenant, and policy version.
- TTL not exceeding `exp`, bounding revocation lag.
- Do not merge authorities across multiple tokens merely for sharing `sub`.
- Add tests confirming Token B does not receive `PERM_ORDER_VIEW`.
- If a token-independent role is needed, explicitly verify how it combines with token scope.

### 29.4. A severe variant

Token Client A has scope `reports:export`; Token Client B of the same user only has `profile:read`. If authorities are cached per user without scoping by token, export permission can apply to a token lacking that scope.

**Lesson:** Authority mapping must bind to the **AS-verified token in the right Resource Server context**, never inferred from a matching subject.

## 30. Logging and auditing authority mapping

### 30.1. Do not log raw tokens or the full principal

Wrong:

~~~java
logger.info("Token={} principal={}", rawToken, principal);
~~~

Opaque access tokens are Bearer credentials; logging them can enable replay. Principal attributes can also contain `sub`, tenant, Client ID, `exp`, and internal info.

### 30.2. Safe structured event

~~~json
{
  "event": "oauth_authorization_decision",
  "request_id": "req-52af",
  "service": "orders-api",
  "route_template": "/orders/{id}",
  "auth_outcome": "allowed",
  "policy_version": "orders-v2",
  "required_permission": "PERM_ORDER_VIEW",
  "audience_valid": true,
  "mapping_rule": "orders-read-to-view",
  "duration_ms": 16
}
~~~

The example includes only approved fields. **Do not attach unnecessary tokens/fingerprints** to every log event.

### 30.3. Appropriate metrics

| Metric | Meaning |
|---|---|
| oauth_authorization_decision_total | Allowed/denied per policy |
| authority_mapping_unknown_scope_total | Scopes without custom mapping |
| authority_mapping_invalid_claim_total | Claims with wrong type/schema |
| token_audience_mismatch_total | Tokens intended for other resources |
| introspection_latency_ms | AS/RS latency |
| introspection_cache_hit_total | Verified cache usage |
| authorization_policy_version | Tracks mapping changes |
| access_denied_scope_total | Missing scope |
| access_denied_object_total | Insufficient object permission |

Metric labels should use service/reason/route enums, not raw tokens or high-cardinality user IDs.

### 30.4. Auditing sensitive permissions

For exports, impersonation, or admin actions, audit logs need who did what, on which object, outcome, timestamp, and policy decision ID. Do not log raw credentials or keys for auditing; if token correlation is needed, use a controlled pseudonymous identifier.

### 30.5. Detecting mapping drift

When AS changes scope names, `ROLE_` policies, or tenant metadata, alert when mapping outcomes shift abnormally: rising deny rates, increasing unknown scopes, or unexpected role mapping expansion.

## 31. Common mistakes and consequences

| Mistake | Consequence | Fix |
|---|---|---|
| Treating role and scope as the same | Business permissions and OAuth permissions mixed | Separate namespaces |
| Using `hasRole` for `SCOPE_` | Policy mismatch | Exact `hasAuthority` |
| Using `startsWith("SCOPE_orders")` | Read can escalate to write/admin | Exact match/allowlist |
| Mapping `ROLE_ADMIN` from Client header | Privilege escalation | Trusted AS/policy |
| Mapping roles from unauthoritative claims | Users can self-escalate permissions | Claim provenance contract |
| Defaulting to `ROLE_USER` when scope is missing | Grants unfounded permissions | Deny by default |
| Skipping audience validation | Cross-resource token replay | Enforce RS `aud` |
| Not checking token class | Refresh/ID token confusion | AS/RS token profile |
| Treating `active=true` as enough for all APIs | Wrong resource permissions | `Aud`/`exp`/scope/ownership |
| Treating `getName` as user ID for all grants | Confuses workload with end-user | Validate actor type |
| Checking only scope, skipping ownership | BOLA/IDOR | Domain authorization |
| Using `tenant-a` role for `tenant-b` | Cross-tenant access | Tenant-scoped policy |
| Unknown scope auto-generates permission | Unreviewed new permissions | Explicit mapping table |
| Replacing authorities without migration | Old endpoints lose/change permissions | Regression tests |
| Preserving authorities from untrusted delegate | Inherits fake `ROLE_ADMIN` | Verify delegate |
| Catching AS timeout and granting fallback role | Authentication bypass | Fail closed |
| Caching by `sub` instead of token | Low-scope token inherits high-scope token | Token/context cache key |
| Caching unbounded by `exp` | Expired token stays usable | TTL and invalidation |
| Cache lacking mapping version | Old permissions persist after policy change | Versioned cache |
| DPoP token skipping key proof | Sender binding bypass | RFC 9449 validation |
| JWT converter used in opaque path | Mapping does not run as expected | Opaque introspector decorator |
| Testing only with MockMvc `opaqueToken()` | Skips AS verification | Unit + AS integration tests |
| Logging raw tokens/attributes | Token leakage and PII exposure | Safe structured events |
| Multi-AS with identical scope names without checking contract | Scope semantics conflict | Per-issuer mapping |

### 31.1. Do not treat scope names as a programming language

Names like **orders:read**, **orders:write**, **orders:admin**, **orders:** are merely strings per the AS/API contract. Avoid parsers inferring permission hierarchies from colons or suffixes.

### 31.2. Distinguish policy bugs from authentication bugs

If a token is properly introspected yet an endpoint allows deleting an order solely because of `SCOPE_orders:read`, that is an **authorization/mapping bug**. If a custom introspector accepts any arbitrary token string, that is an **authentication bypass**. Both are severe but must be fixed in the right place.

## 32. Authority mapping test matrix

| Case | Expected result |
|---|---|
| Active token, right `aud`, unexpired, read scope | Has `SCOPE_orders:read` |
| Mapper allowlist has rule read → view | Adds `PERM_ORDER_VIEW` |
| Token with only read scope | Does not have `PERM_ORDER_CREATE` |
| Token with only write scope | Does not automatically have `ROLE_ADMIN` |
| Scope with different casing | Does not grant equivalent permission |
| Unknown scope | No new `PERM_` from allowlist |
| No scope | No default scope or role granted |
| Wrong-type scope claim | Not parsed recklessly into permissions |
| Delegate returns `active=false` via exception | Does not create principal |
| Delegate reports invalid token | Does not swallow exception |
| AS timeout | Does not create fallback principal |
| Wrong AS caller credential | Does not trust metadata |
| Wrong audience | Reject |
| Missing `aud` when RS requires | Reject |
| Valid String `aud` | Accept if allowed by policy |
| Collection `aud` containing right API | Accept if other checks pass |
| Number `aud` | Reject |
| `Exp` in future | Can pass |
| `Exp` equals `now` | Reject |
| `Exp` before `now` | Reject |
| Missing `exp` when RS requires | Reject |
| Unusual `exp` type | Reject per policy |
| Revoked token | Not accepted on new introspection |
| Positive cache before TTL | Behavior within revocation budget |
| Cache after `exp` | Do not use |
| Token B same `sub` but lower scope than Token A | Does not inherit authorities |
| Cache key missing issuer/aud | Test catches context leak |
| Mapping policy version changes | Cache is invalidated/namespaced |
| Trusted app role claim with right audience | Can map per allowlist |
| Unknown app role claim | Does not create role |
| Role from `X-Role` header | Ignored |
| `tenant-a` role calling `tenant-b` order | Deny |
| Right scope but object belongs to another user | Deny |
| Client-only token calling user-only route | Deny if delegated user required |
| HTTP read route | Requires `SCOPE_orders:read` |
| HTTP write route | Requires `SCOPE_orders:write` |
| `@PreAuthorize` not enabled | Integration test detects missing guard |
| `hasRole` vs `hasAuthority` | Proper naming convention |
| Method OR policy | Test each permission independently |
| Method AND policy | Missing one permission denies |
| DPoP token missing proof | Reject, do not downgrade |
| DPoP JWK does not match `cnf.jkt` | Reject |
| mTLS token does not match cert | Reject |
| MockMvc `opaqueToken()` provides `SCOPE_` | Controller authz test passes per policy |
| MockMvc lacks required `SCOPE_` | Deny |
| AS HTTP stub `active=false` | Does not create trusted principal |
| AS HTTP timeout | Fail closed |
| Token written in error log | Security test must fail |
| Principal attributes contain PII | Not returned in full to API |
| Multi-AS scope collision | Per-issuer policy enforces properly |
| Policy role revoked | Do not use cache past freshness budget |

### 32.1. Three testing levels

~~~text
Unit:
  scope -> permission mapping
  unknown scope / no role escalation
  wrong audience / expired / malformed claims

Spring integration:
  SecurityFilterChain
  @PreAuthorize
  Controller @AuthenticationPrincipal
  MockMvc opaqueToken() for authz

AS integration:
  Actual/token stub HTTP introspection
  caller credentials, TLS, active=false
  aud/exp/scope, revocation, outage, cache
~~~

**MockMvc `opaqueToken()` can inject a principal into SecurityContext**, not prove AS verified the token. Separate authority mapping tests from HTTP introspection tests.

### 32.2. Test without production tokens

Use fake tokens and a controlled staging AS. Do not copy live access tokens, refresh tokens, or Client secrets into test fixtures/CI logs.

## 33. Production checklist

### 33.1. Authentication before mapping

- [ ] `OpaqueTokenIntrospector` has a real verifying delegate to AS.
- [ ] AS endpoint is trusted and TLS-verified.
- [ ] Introspection caller has restricted credentials and permissions.
- [ ] Token is active, right class/issuer/aud/exp per AS–RS contract.
- [ ] Do not create principal when token is invalid or AS is unavailable.
- [ ] Do not grant permissions from Client-declared headers/bodies/queries.

### 33.2. Authority policy

- [ ] Use default `SCOPE_` mapping when it meets needs.
- [ ] Distinguish OAuth scopes, `ROLE_`, and `PERM_`.
- [ ] Use exact matching, no substring/prefix to escalate permissions.
- [ ] Unknown scopes create no custom permissions.
- [ ] Role claims have a provenance/authority contract.
- [ ] Do not grant `ROLE_ADMIN` from untrusted profile fields.
- [ ] Augment/replace mapping has explicit decision and migration tests.
- [ ] Write scope does not infer delete-all/admin.
- [ ] Audience/issuer context is preserved in multi-AS.
- [ ] Client-only and delegated user tokens are distinguished.

### 33.3. Authorization and lifecycle

- [ ] HTTP/method rules use `hasAuthority`/`hasRole` properly.
- [ ] `@EnableMethodSecurity` enabled where needed.
- [ ] Domain service checks tenant and object ownership.
- [ ] Privileged operations have dedicated policies and auditing.
- [ ] Cache key includes token, issuer, audience, policy version.
- [ ] Do not cache verified data past `exp`/revocation budget.
- [ ] Policy/role changes have an invalidation/refresh strategy.
- [ ] DPoP/mTLS proof is verified outside authority mapping.
- [ ] AS outage does not cause API to fail open.
- [ ] Logs contain no raw tokens/Client secrets/principal attributes.

### 33.4. Tests and operations

- [ ] Unit tests verify read-only scope lacks write permission.
- [ ] Tests cover wrong audience/expired/invalid claims.
- [ ] Tests verify unknown scopes and role claims are blocked.
- [ ] Tests verify different tokens for the same subject do not share permissions.
- [ ] Tests verify right-tenant role with wrong object is denied.
- [ ] Tests cover Spring method security and FilterChain.
- [ ] AS integration tests cover `active=false` and outages.
- [ ] Monitoring exists for mapping failures/unknown scopes/policy versions.
- [ ] Java APIs verified against actual Spring Security BOM/version.

## 34. Self-check questions

1. How does authority mapping sit between authentication and authorization?
2. How do OAuth scope, `GrantedAuthority`, role, and domain permission differ?
3. Why does `SCOPE_orders:read` not automatically allow reading every order?
4. What prefix does Spring Security opaque token usually prepend to scopes?
5. How does `hasAuthority` differ from `hasRole` when checking OAuth scopes?
6. Why must `startsWith("SCOPE_orders")` not be used to grant permissions?
7. How do `getAttributes()` and `getAuthorities()` differ in function?
8. If AS returns `scope` as a String while Spring normalizes it into a Collection, where can self-written parsing fail?
9. What does `OpaqueTokenIntrospector` do before custom mapping?
10. Why shouldn't a `DefaultOAuth2AuthenticatedPrincipal` be created for every token?
11. Does RFC 7662 require every response to have `aud`/`exp`?
12. When required metadata is missing, how should RS policy react?
13. How do token class and `token_type_hint` differ?
14. When is `PERM_` needed instead of using `SCOPE_` directly?
15. Should unknown scopes receive custom permissions?
16. How do augmenting and replacing authorities differ?
17. Why must role mapping have a trusted role-issuing source?
18. How can a Client-controlled role claim cause privilege escalation?
19. Is a principal name always an end-user ID?
20. Why must multi-issuer consider issuer and `sub` simultaneously?
21. Are identically named scopes across two ASs automatically synonymous?
22. Why is tenant authorization not merely `ROLE_TENANT_ADMIN`?
23. How do AND and OR in `@PreAuthorize` grant different permissions?
24. Why does an internal role not automatically bypass OAuth scope limits?
25. Can two access tokens for the same user have different authorities?
26. Why is caching solely by `sub` unsafe?
27. How must cache TTL be bounded by `exp` and revocation?
28. Why should mapping policy version participate in the cache key?
29. Can DPoP/mTLS proof validation be replaced by authority mapping?
30. How do AS timeout and token `active=false` differ?
31. Does MockMvc `opaqueToken()` test real HTTP introspection?
32. How do you test wrong-audience, expired, and unknown-scope?
33. Which events need auditing when granting export/admin permissions?
34. How does a bug mapping read scope to admin differ from accepting any arbitrary token?
35. Which three test layers help ensure both mapping and token verification?

**Remember:** **Authority mapping does not create permissions out of thin air.** In a Spring Security Resource Server using **opaque access tokens**, permissions must come from **metadata verified by the Authorization Server via introspection** and an approved mapping policy. By default, OAuth scopes usually become **SCOPE_** GrantedAuthorities; additional **ROLE_** and **PERM_** must have an authoritative source, exact allowlist, and anti-escalation tests. Before using authorities, RS must ensure the token is active, right class, issuer, audience, and unexpired; afterward, it must still check scope, tenant, ownership, and sender proof if present. Caching lowers introspection cost at the risk of retaining stale permissions after revocation. **Do not create fake principals when AS fails, do not grant permissions from untrusted requests, and do not treat scope as the entirety of object-level authorization.**

## References

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): default principal and `SCOPE_` authority mapping.
- [Spring Security — OAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): name, attributes, and authorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructor and getters.
- [Spring Security — OpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): verified principal contract.
- [Spring Security — SpringOpaqueTokenIntrospector Java API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation and builder.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and authority checks.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): mock opaque token principal/authorities.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive introspection and WebFlux.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, `aud`, `exp`, `sub`, and caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, grants, and OAuth actors.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transmission and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): Resource audience restrictions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and delegation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof validation and sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken object-level authorization and access control.

**Version note:** Spring Security changes certain APIs and initialization patterns across the 5.x, 6.x, and 7.x lines. Examples use modern Java/Spring Security to illustrate contracts and policies; verify against the **actual Javadoc and BOM**, run tests, and check exact authorities produced by the framework before production deployment. Deep academic Content QA belongs to STEP 6, outside the scope of this authoring step.
