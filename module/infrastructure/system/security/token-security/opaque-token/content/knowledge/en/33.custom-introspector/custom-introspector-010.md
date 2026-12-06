# Preserving the Custom Contract

> **Chapter:** Custom introspector  
> **Lesson:** Preserving the custom contract  
> **Context:** Spring Boot/Spring Security Resource Server using OAuth 2.0 opaque access tokens and verifying via RFC 7662 Token Introspection.  
> **Objective:** Precisely define the **contract** that a custom `OpaqueTokenIntrospector` must preserve; understand how to extend the default implementation without downgrading authentication, scope, audience, issuer, expiration, revocation, cache, and privacy; build tests proving the contract is not broken when the AS, libraries, or policies change.

## 1. What does “preserving the custom contract” mean?

In software design, a **contract** is the set of observable commitments between a component and its consumers: valid inputs, outputs on success, error types on failure, side effects, safety guarantees, and trust boundaries.

For Spring Security's `OpaqueTokenIntrospector`, the component receives an **opaque access token string** and returns an `OAuth2AuthenticatedPrincipal` **only after the token has been verified by the AS and meets the conditions required by the RS**.

A custom introspector may be written to:

- Additionally check `aud`/issuer/tenant.
- Filter or map metadata/authorities.
- Limit timeouts and retries.
- Wrap a cache with controlled TTL.
- Call multiple ASes according to trust configuration.
- Collect redacted metrics.
- Enforce an AS–RS-specific contract for a workload type.

However, if customization causes an **inactive token to be treated as active, an AS error to become successful authentication, or missing scopes to be granted additional permissions**, the component has **broken the security contract**.

> Principle: **Customization may tighten authentication, add checks, or improve operations; it must never silently widen the set of accepted tokens or authorities.**

## 2. Two coexisting contracts: RFC 7662 and application

There is no single contract. There are at least two layers:

| Contract layer | Who defines it? | What must be preserved |
| --- | --- | --- |
| **Wire/protocol contract** | RFC 7662, RFC 6750, AS API profile | `POST /introspect`, caller authentication, form token, `active` Boolean, HTTP errors, TLS |
| **Resource Server semantic contract** | Orders/Billing/tenant policy | Trusted audience/issuer, subject kind, scope, required metadata, expiration, privacy, cache/revoke SLO |

For example, RFC 7662 allows `aud` and `sub` to be **optional**. However, the Orders API may require:

```text
Expected issuer   = https://auth.example.com
Expected audience = https://api.example.com/orders
Required scope    = orders:read for GET
Required subject  = end-user subject for user-owned endpoints
Tenant boundary   = tenant_id from trusted AS projection
```

Therefore, an **RFC-compliant response does not necessarily satisfy the conditions for Orders**. A custom introspector can be the place to check these preconditions, while checking ownership of each order still belongs to the authorization/domain service.

## 3. Integration point in Spring Security

```mermaid
flowchart TD
    REQ[HTTP Authorization: Bearer T] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> AM[AuthenticationManager]
    AM --> OP[OpaqueTokenAuthenticationProvider]
    OP --> CUSTOM[Custom OpaqueTokenIntrospector]
    CUSTOM --> DELEGATE[SpringOpaqueTokenIntrospector]
    DELEGATE --> AS[Authorization Server RFC 7662]
    AS -->|active=false| DENY[Exception / reject]
    AS -->|active=true + metadata| DELEGATE
    DELEGATE --> CONTRACT[Issuer audience subject time checks]
    CONTRACT -->|Không đạt| DENY
    CONTRACT -->|Đạt| PRINCIPAL[OAuth2AuthenticatedPrincipal]
    PRINCIPAL --> OP
    OP --> CTX[BearerTokenAuthentication + SecurityContext]
    CTX --> AUTHZ[Scope/role/tenant/owner authorization]
```

The important point is that **the filter does not perform introspection itself**. The provider calls the `OpaqueTokenIntrospector` interface. A custom implementation is plugged in **right at this point**, without needing to build an extra Servlet filter or a parallel authentication mechanism.

Spring Security provides `SpringOpaqueTokenIntrospector` by default to call the AS over HTTP. If only additional policy is needed, a **decorator** wrapping that implementation is usually safer and easier to test than writing an HTTP parser/introspection client from scratch.

## 4. API contract of OpaqueTokenIntrospector

The interface in Servlet Resource Server:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

How to read the contract at the application level:

| Case | Acceptable outcome |
| --- | --- |
| Valid T, AS confirms active and satisfies RS policy | Return a trusted `OAuth2AuthenticatedPrincipal` |
| Non-existent, expired, revoked, or inactive T | Throw an appropriate exception, do not return a principal |
| Active T but wrong issuer/audience/required metadata | Reject according to RS policy |
| AS cannot verify due to timeout/TLS/401 caller credential | Do not return a successful principal; classify as infrastructure error |
| Delegate returns null, corrupted data, or unexpected metadata types | Do not fall back to a “default authenticated principal” |
| Custom authority mapping | Do not create permissions beyond verified grants/policy |
| Concurrent calls with multiple Ts | Do not mix principals/tokens/tenants |
| Cached token | Do not exceed expiry/revocation SLA/partition policy |

This contract is an **invariant that must be proven by tests**, not merely a Java method signature.

## 5. Preconditions: what input can a custom introspector trust?

The input `String token` is a credential presented by the client via Bearer transport. **It is not yet trusted** just because it passed through the HTTP filter.

Never do:

```java
String sub = token.split("\\.")[1]; // Không xác minh được opaque token.
return principalFor(sub);           // Vi phạm authentication contract.
```

An opaque token can be a random string; there is no structure for the RS to infer subject, scope, or audience on its own.

Checks that can be performed before the HTTP call:

- Token is not null or empty.
- Appropriate maximum length to mitigate resource abuse; the limit must not reject valid tokens per the AS contract.
- Do not put the token into logs, URLs, exception messages, or metrics labels.
- Do not extract issuer/tenant from the token using a homebrew parser and trust it immediately.
- When using multiple ASes, routing relies only on **trusted** context/registration, not query parameters or attacker-controlled token strings.

**Regex, prefixes, or token shape do not replace proof that the AS verified the token.**

## 6. Postconditions: when returning a principal, what must be true?

An `introspect(T)` method may return an `OAuth2AuthenticatedPrincipal` only if:

1. A trusted AS has confirmed T is active, directly or via a cache that is still valid per policy.
2. The result belongs to the configured **issuer/trust boundary**.
3. The token is intended for the **correct audience/resource server**.
4. The token has not expired per the AS contract and additional checks if mandatory.
5. Required attributes for the current profile have the correct types.
6. Authorities/roles are built from **verified** scopes/entitlements.
7. Metadata is not mixed from another token, AS, tenant, or RS.
8. Returned information is sufficient for Spring Security/authorization to proceed, not a fallback self-created “admin” principal.

**No business access permission is inferred solely from `active:true`.** The resulting principal serves the authorization layer at HTTP, method, and domain levels.

## 7. Three outcome states: success, invalid, unavailable

This is the most important operational contract:

```text
SUCCESS
  AS xác minh active=true
  + metadata đủ, đúng RS
  => principal.

INVALID
  AS trả active=false hoặc RS policy từ chối
  => invalid-token/authorization-specific failure.

UNAVAILABLE
  TLS error, timeout, AS caller credential wrong, HTTP 5xx, malformed response
  => không thể xác minh; không trả principal.
```

A custom introspector must **distinguish INVALID and UNAVAILABLE for metrics, retries, and operations**, while neither **may produce a successful Authentication**.

Do not catch all exceptions and return a minimal principal with `SCOPE_read`; that is still **fail open**.

The HTTP status returned to external clients depends on Spring Security exception mapping/custom handlers; do not assume every outage always returns `401 invalid_token`.

## 8. RFC 7662: `active` is mandatory, HTTP 200 does not mean active

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "sub": "orders-user-42",
  "iss": "https://auth.example.com"
}
```

Or:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Per RFC 7662, `active` is a **mandatory** Boolean field. When the RS caller is authorized to query the endpoint but the token is inactive/unknown/revoked or the RS is not allowed to know about the specific token, the AS must return `active:false`; it is **not** a protocol error.

With a custom HTTP parser, these responses must be rejected:

```json
{}
```

```json
{"active":"true"}
```

```json
{"active":null}
```

Do not use truthy conversion from string to Boolean. If using `SpringOpaqueTokenIntrospector` as a delegate, let the standard implementation handle the wire response; the custom wrapper only checks missing metadata/policy.

## 9. Caller authentication failure differs from inactive token

An introspection request:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-T>
```

Two responses:

| AS response | Meaning | What custom must do |
| --- | --- | --- |
| `200 {"active":false}` | Valid RS caller, token unusable/not visible | Reject token |
| `401 Unauthorized` | RS's credential when calling AS is invalid (e.g. Basic) | Report integration error; do not infer user token is revoked |
| `403`, `429`, `5xx`, timeout | Caller permission error, rate limit, or system error | Fail closed, operate/retry per policy |

Do not use:

```java
catch (Exception ex) {
    return anonymousButAuthenticatedPrincipal();
}
```

A wrong AS caller secret **must never be turned into `active:true`** under any circumstances. When high availability support is needed, design dedicated caches and state-change events; do not add a “temporarily accept token” authentication path.

## 10. Spring Security defaults and where customization is needed

According to Spring Security Resource Server documentation, opaque token support:

- Calls the introspection endpoint with the configured credentials.
- Checks whether the token is active according to the AS.
- Converts `scope` into `SCOPE_`-prefixed authorities.
- Creates `BearerTokenAuthentication` and principal `OAuth2AuthenticatedPrincipal`.
- Allows `@AuthenticationPrincipal` and method security to access metadata after authentication.

Customization is typically needed when:

| Need | Appropriate place |
| --- | --- |
| Custom audience/issuer profile | `OpaqueTokenIntrospector` wrapper or AS resource-specific response contract |
| Controlled change of authority mapping | Custom introspector / `OpaqueTokenAuthenticationConverter` depending on version |
| Timeout, TLS, retry policy | Introspector/delegate HTTP client |
| Cache TTL/revocation | Cache decorator separated from core validator |
| Multiple ASes/tenants | Trusted routing/`AuthenticationManagerResolver` + per-delegate instances |
| Order owner/ACL | Service/authorization manager, **not** introspector |
| DPoP proof/mTLS peer validation | Sender-constraint layer, **not just** metadata introspector |

**Customizing does not mean replacing every layer.** Keeping responsibilities clear makes it easier to prove the contract when upgrading Spring Security.

## 11. Decorator principle: keep the standard implementation as the core

Good shape:

```text
CustomContractIntrospector
    └── validate preconditions
    └── delegate.introspect(token)
             └── HTTPS POST /introspect
             └── active check
             └── parse trusted metadata
    └── validate issuer/audience/required fields
    └── normalize allowed metadata if necessary
    └── return principal with justified authorities
```

Benefits:

- Avoids rewriting HTTP Basic credentials, form encoding, TLS, JSON parser, and RFC 7662 error semantics.
- Policy can be unit-tested with a fake delegate.
- The delegate can be HTTP contract-tested separately with WireMock/MockWebServer.
- Easy to ensure a request normally introspects only once.
- Spring Security version improvements are inherited from the standard implementation.

**Do not call the delegate twice** to “re-check” unless explicitly required; it can increase AS load, create a race between two results, and make request latency unpredictable.

## 12. Designing the contract as a testable document

An internal contract (e.g. `OrdersOpaqueV1`) should list:

| Field/behavior | Required? | Source of truth | Invariant |
| --- | --- | --- | --- |
| Token status | Yes | AS introspection | Only active proceeds |
| Issuer | Yes per Orders contract | Verified AS endpoint/`iss` | Only issuer in allowlist |
| Audience | Yes | `aud`/resource-specific AS policy | Must contain exact Orders audience |
| Scope | Per endpoint | `scope`/authorities from AS | Do not self-grant scopes |
| `sub` | User-only operations | AS | Valid string, namespaced/tenanted |
| `client_id` | Service-only operations if policy requires | AS | Do not use as user ID |
| `tenant_id` | Tenant-scoped operations | AS/trusted mapping | Do not take from untrusted header |
| `exp`/`nbf` | Per profile | AS state and optional metadata | Do not accept out-of-window token |
| `cnf` | Bound-token profile | AS + proof/cert from request | Proof matches sender |
| Cache TTL | If cached | RS config | Must not exceed expiry/revocation SLO |
| Exception | Any failure | Spring/app | Never return a principal when unverified |

The name `OrdersOpaqueV1` is merely an **application contract version**, not a standard defined by RFC 7662.

Each field should have a **positive test, negative test, missing-field test, and wrong-type test**. That is what turns a contract from prose into a regression guardrail.

## 13. Java example: wrapper checking issuer, audience, and subject

Below is an illustrative implementation that **intentionally does not self-grant authorities**:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersContractIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final boolean requireUserSubject;

    public OrdersContractIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            boolean requireUserSubject) {

        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.requireUserSubject = requireUserSubject;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        if (principal == null || principal.getAttributes() == null) {
            throw new BadOpaqueTokenException(
                "Introspection contract not satisfied"
            );
        }

        Map<String, Object> attributes = principal.getAttributes();
        Object issuer = attributes.get("iss");
        Object audience = attributes.get("aud");

        if (!(issuer instanceof String actualIssuer)
                || !expectedIssuer.equals(actualIssuer)) {
            throw new BadOpaqueTokenException("Unacceptable issuer");
        }

        boolean audienceMatches =
            (audience instanceof String actualAudience
                && expectedAudience.equals(actualAudience))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!audienceMatches) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }

        if (requireUserSubject) {
            Object subject = attributes.get("sub");
            if (!(subject instanceof String value) || value.isBlank()) {
                throw new BadOpaqueTokenException("Subject required");
            }
        }

        // Không tạo principal giả, không tự thêm authorities.
        return principal;
    }
}
```

**Note:** Two `import` lines for the introspection package in the example were wrapped for readability and must be **written back on single lines** in real Java source. The following sections describe configuration and limitations of the code snippet.

## 14. Intentional limitations of the example wrapper

The wrapper in section 13 enforces a rule to **reject if `iss` or `aud` is missing**. This fits an Orders AS contract that requires providing both fields.

However, under RFC 7662, `iss` and `aud` can be **optional**; an AS can guarantee caller-specific authorization without returning all metadata. In that case you need to:

- Write **another contract** binding the issuer via trusted introspection endpoint registration.
- Determine which AS the RS queries and whether the AS returns `active:true` only for the right resource.
- Test that contract against a properly configured real AS/test stub.
- Do not simply disable all issuer/audience validation because “the AS does not return the field”.

The code also **does not yet** check `exp`/`nbf`, tenant, cache, or DPoP/mTLS. These are policy-dependent layers, **not proof that the wrapper is complete for every token type**.

If an endpoint serves both user tokens and machine tokens, a RS-wide `requireUserSubject` boolean may be insufficient. A **policy split by route/principal kind** is needed without letting an attacker choose the principal kind.

## 15. Imports and compilation requirements for the Java example

The complete imports in source should be:

```java
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
```

The example in section 13 uses these imports **on full single lines** and must be placed in a Java file with an appropriate package/class. The code snippets reflect Spring Security API structure but were not compiled during authoring of this lesson; when applying them, use your project's exact JDK and Spring Security BOM.

**Do not include the raw token** in exception messages. For example, `"Unacceptable audience"` is sufficient to classify internal errors; specific issuer/audience details can be logged safely per policy, without returning raw metadata externally.

## 16. Configuring the custom bean without creating a circular dependency

An anti-pattern:

```java
@Bean
OpaqueTokenIntrospector introspector(OpaqueTokenIntrospector delegate) {
    return new OrdersContractIntrospector(
        delegate, issuer, audience, true
    );
}
```

If there is only **one `OpaqueTokenIntrospector` bean**, this declaration can create a **circular dependency** or receive a bean other than the expected delegate.

A clearer approach is to **create the delegate inside the bean factory**, then wrap it:

```java
@Configuration(proxyBeanMethods = false)
class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
        @Value("${app.security.expected-issuer}")
            String issuer,
        @Value("${app.security.expected-audience}")
            String audience) {

        OpaqueTokenIntrospector httpDelegate =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new OrdersContractIntrospector(
            httpDelegate, issuer, audience, true
        );
    }
}
```

**Imports and BOM compatible with the actual Spring version are required.** Spring Boot/Spring Security will use the custom bean per Resource Server configuration; do not declare an additional duplicate custom filter. When the custom bean is created, verify that Boot properties **are actually passed into the delegate**, not ignored by a hardcoded bean.

## 17. Spring Boot/YAML configuration: standard properties and custom properties

Example:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders
```

Distinguish:

- `spring.security.oauth2.resourceserver.opaquetoken.*`: **Spring Boot Resource Server properties**.
- `app.security.expected-*`: **application properties**, which only take effect when your code binds/validates/uses them.
- `OAUTH_INTROSPECTION_CLIENT_SECRET`: secret from environment/secret manager; never commit to Git.

**Do not set a weak default secret** such as `client-secret: password` in production. If the secret is missing, the application should fail startup/validation rather than falling back to test credentials.

A custom introspector should not try to hide missing credentials by falling back to another `introspection-uri` or an unequivalent token decoder.

## 18. Metadata normalization must not turn invalid data into valid data

An AS may return:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "aud": ["https://api.example.com/orders"],
  "sub": "orders-user-42"
}
```

After parsing by Spring, `scope` in principal attributes may be in a normalized form (such as a collection) depending on implementation/version; **do not assume it is always a `String`** when working on the principal.

Normalization principles:

- Only normalize **types permitted by the contract**; do not blindly call `toString()` on arbitrary objects.
- An audience string or string array/list must be compared **exactly**, not by substring.
- Scope must have the exact syntax and delimiter per the AS contract.
- Timestamps must be handled in Unix seconds or `Instant` according to the actual data from the parser.
- Missing required `tenant_id`/issuer/subject must fail closed when the endpoint requires them.
- Unknown extra metadata **does not automatically carry permissions**.
- Customization must not merge scopes from another token, HTTP request, or stale cache.

`"active":"true"` is a **String**, not a Boolean. If writing a custom HTTP parser, do not convert this value to true; rely on the standard implementation whenever possible.

## 19. Authority mapping: preserve exact permissions, do not self-escalate privileges

When the AS returns:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "orders-user-42"
}
```

Spring Security typically produces:

```text
SCOPE_orders:read
SCOPE_orders:write
```

A custom mapper may need to rename scopes for a legacy system, but must follow:

| Situation | Mapping to perform |
| --- | --- |
| `orders:read` granted | May map to `SCOPE_orders:read` |
| `orders:read` missing | Do not add automatically |
| `orders:write` granted | Do not map to `ROLE_ADMIN` by default |
| Unknown scope | Do not create superuser permissions |
| Untrusted header `X-Role` | Do not use to generate `GrantedAuthority` |
| Principal lacks scope | Do not allow through scope-requiring endpoints |
| AS returns extended claims | Map only if source, signature/AS, and policy are trusted |

Some Spring Security versions include additional authorities describing authentication factors (for example `FACTOR_BEARER`). **Tests should assert required minimum authorities and absence of forbidden authorities**, avoiding dependence on an exact list unless verified for the specific version.

Modifying authorities should consider `OpaqueTokenAuthenticationConverter`/provider extension points in current Spring Security; a custom introspector should keep the responsibility of verifying metadata per the contract.

## 20. Example of custom authority mapping with an allowlist

A simple approach is to only **reduce** permissions via an allowlist (never expand):

```java
static OAuth2AuthenticatedPrincipal restrictAuthorities(
        OAuth2AuthenticatedPrincipal original,
        Set<String> allowedAuthorityNames) {

    var authorities = original.getAuthorities().stream()
        .filter(authority -> allowedAuthorityNames.contains(
            authority.getAuthority()
        ))
        .toList();

    return new DefaultOAuth2AuthenticatedPrincipal(
        original.getName(),
        original.getAttributes(),
        authorities
    );
}
```

This is an **illustrative helper** inside an appropriate class; imports for `Set`, `DefaultOAuth2AuthenticatedPrincipal`, and `OAuth2AuthenticatedPrincipal` are required.

Limitations:

- Must not strip special authorities required by the framework if a factor-checking contract exists; check your version/`AuthenticationProvider`.
- Do not use an allowlist containing `ROLE_ADMIN` from a client request.
- When an AS projection omits permissions for privacy, do not “recover” permissions from the token text.
- Reducing scopes has no retroactive effect on the AS grant; it only changes **effective permissions at the RS**.
- Must test that the authority set is restricted accurately by audience/tenant/policy.

In many cases **no custom authority mapping is needed**; simply using `hasAuthority("SCOPE_orders:read")` at the authorization layer is sufficient.

## 21. Issuer: verify via metadata or trusted endpoint

A custom validator can check:

```java
String expectedIssuer = "https://auth.example.com";

Object iss = principal.getAttributes().get("iss");
if (!(iss instanceof String value)
        || !expectedIssuer.equals(value)) {
    throw new BadOpaqueTokenException("Issuer mismatch");
}
```

This is a policy **requiring the AS to return `iss`**. If the AS profile does not return `iss` but the RS has only a single trusted fixed introspection URI, issuer trust can be bound via **configured AS endpoint + client credentials + resource policy**, not via a client-supplied claim.

With multi-AS, test that:

- Issuer A tokens do not go through issuer B's delegate.
- Issuer is not extracted from unverified token strings.
- Clients cannot send an `X-Issuer` header or `issuer` query parameter for the RS to trust.
- Cache keys are partitioned by issuer.
- An outage on one AS does not make the RS route tokens to another AS in a “keep asking until one returns active” manner.

**Avoid “try all issuers until active”** unless it is a carefully designed profile with bounded cost, privacy, and trust; by default it poses token disclosure and confused deputy risks.

## 22. Audience: exact resource, exact comparison

An introspection response with active true has:

```json
{
  "active": true,
  "aud": ["https://api.example.com/billing"],
  "scope": "orders:read",
  "sub": "orders-user-42"
}
```

The Orders API must reject it because `aud` is wrong, even though `scope` looks right and `sub` is real.

Test cases:

```text
aud = "https://api.example.com/orders"            -> pass
aud = ["https://api.example.com/orders"]          -> pass
aud = ["https://api.example.com/billing"]         -> reject
aud = "https://api.example.com/orders-admin"      -> reject
aud = null hoặc thiếu                            -> reject khi required
aud = 42 hoặc object bất ngờ                     -> reject
aud = ["Orders", "Billing"]                        -> tùy chính sách multi-audience
```

**Do not use substrings, loose regexes, or `startsWith("/orders")`** to compare audience. If the AS uses a custom resource indicator format, define clear canonical comparison and test it.

Per RFC 7662, the AS can return different metadata per RS; if the AS guarantees a token is only active for the right resource, AS contract tests must still prove that behavior.

## 23. Subject and client_id: two different profiles

AS returns:

```json
{
  "active": true,
  "sub": "customer-42",
  "client_id": "storefront-web",
  "scope": "orders:read"
}
```

`sub` may represent the user subject; `client_id` represents the OAuth client. However, in the `client_credentials` grant:

```json
{
  "active": true,
  "client_id": "reporting-worker",
  "scope": "orders:reconcile"
}
```

an end-user `sub` may be absent.

A custom contract must distinguish:

- **User-only endpoints:** require a verified user subject and tenant.
- **Service-only endpoints:** verify client/workload identity, entitlement, and audience; do not assign `sub = client_id`.
- **Delegated/token exchange endpoints:** clarify actor/subject/authorized party per the AS profile.
- Do not take `sub` from an untrusted `X-User-Id` request header.
- Do not assume `principal.getName()` is always a global user ID.

It is not mandatory for every token to have `sub` if the AS profile includes valid machine tokens; however, **when an endpoint requires a subject to check ownership, missing `sub` must be rejected**.

## 24. Tenant: do not take data from attacker-chosen places

Suppose the AS returns an extended claim:

```json
{
  "active": true,
  "sub": "tenant-a-user-42",
  "tenant_id": "tenant-A",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read"
}
```

`tenant_id` **is not a mandatory RFC 7662 field**; it is a custom AS–RS contract.

The contract needs to determine:

1. Is the AS the authoritative source asserting the tenant, or merely a tenant hint?
2. Is the tenant ID checked during scope/audience and token issuance?
3. Can one `sub` belong to multiple tenants? By what trusted mechanism does the caller select a tenant?
4. Which tenant does the Resource Server use to partition the cache?
5. Do controllers/services read tenant from the principal or from trusted tenant resolution?
6. Do all DB queries filter by the right tenant?

**Do not accept an `X-Tenant-Id` header sent directly by the client to override the authenticated tenant.** If an internal gateway signs/verifies identity headers, test that trust boundary separately.

A custom introspector can only normalize trusted metadata; **per-order owner/ACL must still be checked by the service/repository**.

## 25. Token lifetime: active does not replace all additional policies

The AS typically computes `active` from state, revocation, and time window. RFC 7662 includes optional `exp`, `iat`, and `nbf` metadata.

Example:

```json
{
  "active": true,
  "exp": 1893492900,
  "nbf": 1893489300,
  "aud": ["https://api.example.com/orders"]
}
```

If the application needs additional `exp`/`nbf` checks, it must define the contract for the data type returned by the Spring parser:

- `Number` epoch seconds from raw JSON.
- `Instant` after converter/framework mapping.
- Do not treat milliseconds as seconds or vice versa.
- Test boundaries with a fake `Clock` in unit tests.
- Define a **bounded** clock skew allowance if the contract permits it.
- Missing lifetime may be accepted or rejected depending on the AS profile; **never cache indefinitely by default**.

Do not “extend a token” by altering `exp` when the AS returns active; a custom introspector only has authority to accept/reject or reduce permissions per policy, not reissue a new access token.

## 26. Example tests for `exp` and `nbf` boundaries

Use `Clock.fixed(...)` instead of `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Matrix:

| Condition | Simulated time | Expectation |
| --- | --- | --- |
| `exp = now + 60s` | now | Usable if other conditions pass |
| `exp = now` | now | Reject |
| `exp = now - 1s` | now | Reject |
| `nbf = now + 10s` | now | Not yet usable |
| `nbf = now` | now | Usable |
| AS `active:false` before `exp` | now | Reject |
| Missing `exp` and AS contract allows it | now | Do not cache indefinitely; separate policy |
| `exp` wrong type or oversized number | now | Reject per strict contract |

**Do not use real system time in boundary unit tests** when `Clock` can be injected. For multi-region, define AS/RS clock sync and leeway; do not let clients supply timestamps.

## 27. Exception contract and error handling

In Spring Security, the types to know:

```java
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
```

`BadOpaqueTokenException` typically represents a token failing validity conditions, while `OAuth2IntrospectionException` is the broader exception class for introspection errors.

Principles for code:

- **Invalid token/policy:** throw an appropriate exception; do not return a principal.
- **AS network outage/caller credential failure:** preserve/remap to a controlled system error; **do not** return a principal.
- **Malformed response:** fail closed, do not guess metadata.
- **Any unexpected exception:** must not leak raw tokens in public errors.
- **Do not catch broadly and throw `BadOpaqueTokenException` for all infrastructure failures**, because auditing/alerting will confuse “token expired” with “AS down”.

HTTP 401/403/5xx returned to the client must be tested against the **actual version and error handler**. Do not promise that Spring always returns a fixed status by default for every type of introspection exception.

## 28. Preventing “silent fallback” errors when the AS is unavailable

An anti-pattern:

```java
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return defaultPrincipalWithReadPermission();
}
```

From a security standpoint, **`SCOPE_orders:read` is still data-read permission**. If a client sends a random token and the AS times out, this approach grants access to an attacker.

Acceptable fallbacks require their own contract:

- Do nothing and fail closed.
- **Previously verified** cache, within TTL, matching issuer/RS/tenant, conforming to the revocation SLO.
- Circuit breaker reporting infrastructure unavailability, returning an error without exposing metadata.
- Read-only degradation conditions **must not use unverified credentials**.

Do not replace introspection with “guessing scope from the token string” or “parsing JWT payload without verifying” just to keep the application running.

## 29. HTTP transport contract: TLS, URI, credentials

A typical RFC 7662 introspection request:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Accept: application/json
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Must protect:

- HTTPS and hostname/trust validation in shared dev/staging/prod.
- The RS's introspection client secret, distinct from the user access token.
- HTTP `POST`, avoiding sending raw tokens in query URLs.
- Do not forward Authorization/body to another host on redirect.
- Bounded request timeouts and connection pool.
- Only call AS endpoints in the allowlist/registration.
- Do not log form bodies, raw Bearer tokens, or Basic secrets.
- When rotating secrets, check overlap/rollout; do not fail open.

If only customizing issuer/audience validation, **reuse the Spring HTTP delegate** instead of writing a custom HTTP client to reduce the chance of violating these rules.

## 30. Timeout, retry, and circuit breaker: availability contract

For an external AS over the network, variables to measure:

```text
connect timeout
response/read timeout
total request budget
max retry attempts
retry backoff/jitter
connection pool capacity
circuit breaker policy
AS rate limit
```

Illustrative policy example:

```yaml
app:
  introspection:
    connect-timeout: 1s
    read-timeout: 2s
    total-budget: 3s
    max-attempts: 2
```

**`app.introspection.*` are custom-defined properties**; Spring Security does not automatically apply these values if code does not bind/configure the client.

Contract:

- Retries must have finite count, duration, and load budget.
- Do not retry indefinitely during an AS outage.
- Do not “retry AS B” with a token from AS A via untrusted routing.
- Circuit breaker open → do not authenticate new tokens when no valid cache entry exists.
- Do not let a failing AS exhaust the entire RS's thread pool.
- Metrics distinguish `active=false` from outage and caller auth failure.

**Availability must never be traded for authentication bypass.**

## 31. Cache decorator: performance with security obligations

RFC 7662 permits the RS to cache introspection responses, while warning of stale data risks in authorization decisions.

A minimal cache contract:

| Invariant | Reason |
| --- | --- |
| Cache only successfully verified results | Do not turn errors into principals |
| TTL ≤ remaining access token lifetime | Do not accept tokens past `exp` |
| TTL ≤ revocation visibility SLA | Do not prolong `active:true` state |
| Key does not contain raw token | Reduce token disclosure in cache/logs |
| Partition by issuer, RS, tenant, policy version | Do not mix metadata/trust boundaries |
| Do not reuse cached principal with elevated scopes | Prevent privilege escalation |
| Invalidate on revocation/policy change if system supports it | Reduce stale window |
| Cache outage does not fall back to accept-any | Do not turn availability into security bypass |

Conceptual cache key example:

```text
issuer_id | resource_server_id | tenant_id | policy_version
    | HMAC-SHA256(K_cache, raw_token)
```

The HMAC key must be managed as a secret with a rotation policy. Do not use the raw token or a short predictable hash as a metric label.

**Never set an “infinite” TTL** because opaque tokens can be revoked even if `exp` is far in the future.

## 32. Cache and revocation: the contract must describe the stale window

```mermaid
sequenceDiagram
    autonumber
    participant Client
    participant RS as Orders Resource Server
    participant Cache
    participant AS as Authorization Server

    Client->>RS: Bearer T
    RS->>Cache: lookup T
    Cache-->>RS: miss
    RS->>AS: introspect T
    AS-->>RS: active=true
    RS->>Cache: save bounded TTL
    AS->>AS: revoke T
    Client->>RS: Bearer T sau revoke
    RS->>Cache: lookup T
    Cache-->>RS: active=true nếu còn TTL
    Note over RS,AS: stale window phải được chấp nhận/giám sát rõ
    RS->>AS: introspect sau TTL hoặc event invalidation
    AS-->>RS: active=false
    RS-->>Client: DENY
```

There are two security choices:

- **No cache:** introspect every request; less cache staleness, but dependent on AS latency/availability.
- **Short TTL cache:** reduces load/latency, but introduces a revoked token visibility delay.

There is no standard TTL number for every application. Measure the revocation SLO against the risk level of Orders/Billing/financial operations. Caching can be disabled on more sensitive endpoints, provided the policy is transparent and creates no route bypasses.

## 33. Multi-tenant and multi-resource contracts

In a multi-RS or multi-tenant system:

```text
Orders RS -> AS introspection caller = orders-rs
Billing RS -> AS introspection caller = billing-rs

Tenant A -> trusted tenant A context
Tenant B -> trusted tenant B context
```

RFC 7662 allows the AS to return **different metadata per protected resource**. If a custom cache uses only token T as the key, Billing could receive Orders' projection and leak `sub`/scope or make wrong decisions.

Invariants:

1. The caller's AS credential matches the right RS.
2. The token is accepted by the AS for the right caller/resource.
3. `aud` matches the resource, and tenant context is correct.
4. Cache keys/responses are partitioned by caller, issuer, and tenant.
5. Per-RS pseudonymous `sub` values are not mixed or unintentionally globalized.
6. Do not use a shared static field to store “current tenant”.
7. Do not select a delegate based on an untrusted tenant header.
8. When policy version/caller permissions change, old cache entries must not be reused arbitrarily.

**Resource-specific privacy projection is part of the contract**, not a missing-data bug to work around by querying all ASes.

## 34. Privacy of the custom introspector

Introspection responses can contain:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "username": "example.user@invalid.test"
}
```

Just because a custom implementation easily accesses `principal.getAttributes()`, do not:

- Log all attributes or raw HTTP responses.
- Return all attributes via `/api/me`.
- Attach `sub`/username/email as metric labels.
- Let Orders read billing-only data just to map roles.
- Store introspection responses forever in persistent cache or debug artifacts.
- Attach a fixed token fingerprint across all RSes to correlate users outside policy.

Better: metrics by `result_category`, approved `issuer_id`, `resource_server_id`, latency bucket, and non-secret correlation ID.

If auditing the subject is necessary, use a pseudonym/trust mapping with controlled retention and access; never log credentials.

## 35. DPoP/mTLS: the contract does not stop at `cnf`

A sender-constrained opaque token can introspect to:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

Or an mTLS confirmation thumbprint `cnf.x5t#S256`.

**Having `cnf` metadata does not prove this request possesses the private key.**

For DPoP, you must verify the proof JWT, signature, `htm`, `htu`, `ath`, freshness, replay `jti`, nonce (when used), and key binding per RFC 9449. For mTLS-bound tokens, you must verify the certificate chain/peer certificate and thumbprint per RFC 8705.

A custom introspector can **preserve/validate the format of `cnf`**, but proof/certificate binding usually requires the appropriate request security layer. If only the default `BearerTokenAuthenticationFilter` is present, **do not conclude that full sender constraint is enforced**.

Tests must prove that a bound token used with the wrong proof/cert is rejected.

## 36. Configuring provider and DSL, avoiding duplicate introspection

With a custom bean:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults())
        );
    return http.build();
}
```

If a single matching `OpaqueTokenIntrospector` bean is defined, Spring Boot/Security can use that bean as the Resource Server introspector. It can also be passed directly via DSL:

```java
.oauth2ResourceServer(oauth2 -> oauth2
    .opaqueToken(opaque -> opaque
        .introspector(ordersIntrospector)
    )
)
```

**Do not both register a custom filter handling Bearer tokens yourself and enable the Resource Server DSL** without an explicit design; it can cause duplicate authentication and differing bypasses across chains.

`securityMatcher("/api/**")` only protects that chain's scope. Other routes must have their own chain/authorization policies.

## 37. Testing the contract from unit to integration

A test suite should have four levels:

| Level | Method | What it proves |
| --- | --- | --- |
| **Unit wrapper** | Fake/mock delegate returning `OAuth2AuthenticatedPrincipal` | Issuer/audience/required metadata/policy checks |
| **Filter integration** | MockMvc sending raw `Authorization: Bearer T` and mock/decorator bean | Structural wiring: security chain → provider → real introspector |
| **HTTP contract** | WireMock/MockWebServer AS, real `SpringOpaqueTokenIntrospector` | POST form, AS credentials, `active:true/false`, parser/errors |
| **Staging E2E** | Legitimate AS, test-only grants/tokens | TLS, registration, revocation, scope/aud, multi-tenant, and cache SLO |

**Spring Security Test's `opaqueToken()` creates a fake Authentication**, which is very useful for controller/method permission tests, but **does not call AS introspection**. Do not claim “custom introspector contract tested” if you only used `.with(opaqueToken())`.

At each level, include **positive + negative + malformed + outage** cases according to that layer's capabilities.

## 38. Unit tests for the wrapper: correct policy and no privilege escalation

JUnit/Mockito example:

```java
@Test
void wrongAudienceMustBeRejected() {
    OpaqueTokenIntrospector delegate = mock(OpaqueTokenIntrospector.class);

    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "iss", "https://auth.example.com",
            "aud", List.of("https://api.example.com/billing")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

    when(delegate.introspect("test-token")).thenReturn(principal);

    var custom = new OrdersContractIntrospector(
        delegate,
        "https://auth.example.com",
        "https://api.example.com/orders",
        true
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> custom.introspect("test-token"));

    verify(delegate).introspect("test-token");
}
```

JUnit, Mockito, Spring Security, and `java.util` imports are required; this example was not compiled in this lesson.

Additional tests:

- Valid issuer/audience/sub → returns **the exact principal from the delegate**, authorities not inflated.
- Missing `aud`, wrong `aud` type, near-match audience → reject.
- Wrong issuer, missing `iss` per this contract → reject.
- Missing/blank `sub` when `requireUserSubject=true` → reject.
- Machine profile with `requireUserSubject=false` requires separate policy at the authorization layer.
- Delegate throws inactive exception → custom does not swallow it.
- Delegate throws HTTP outage exception → custom does not create a principal.
- Delegate returns null → reject.

## 39. Testing a key principle: exceptions are not “swallowed”

```java
@Test
void delegateFailureNeverBecomesSuccess() {
    OpaqueTokenIntrospector delegate = mock(OpaqueTokenIntrospector.class);
    when(delegate.introspect("T"))
        .thenThrow(new BadOpaqueTokenException("Inactive test token"));

    var custom = new OrdersContractIntrospector(
        delegate,
        "https://auth.example.com",
        "https://api.example.com/orders",
        true
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> custom.introspect("T"));

    verify(delegate).introspect("T");
}
```

For an AS outage, mock an appropriate exception from the delegate and assert **no principal is returned**. If production has circuit breaking/caching, test according to the valid-cache fallback policy instead of always expecting the exact raw exception type.

Do not use a “throws any Exception” test and conclude error classification is accurate. At minimum, check internal logs/metrics distinguishing inactive vs unavailable to avoid operational misdiagnosis.

## 40. HTTP contract tests for `SpringOpaqueTokenIntrospector`

An HTTP mock AS should receive:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-orders
```

Test responses:

```json
{"active":true,"scope":"orders:read","aud":["https://api.example.com/orders"],"iss":"https://auth.example.com","sub":"user-42"}
```

```json
{"active":false}
```

And errors:

```text
AS HTTP 401: RS credential invalid
AS HTTP 429: rate limited
AS HTTP 503: unavailable
AS timeout / malformed JSON
```

Assertions:

1. HTTP POST, not GET with token query.
2. Authorization header to AS is the correct caller credential.
3. Token is in the form body; not logged in URL.
4. `200 active:false` does not create a principal.
5. `200 active:true` with wrong audience is rejected by the wrapper.
6. AS 401/503/timeout never causes the API to return protected data.
7. Headers/redirects do not send the token and RS credentials to an unknown host.
8. Principal and authorities after parsing match the contract.

`SpringOpaqueTokenIntrospector` may change builders/constructors between releases; use the project's official BOM to verify tests rather than hardcoding APIs from another release.

## 41. MockMvc: testing the Bearer authentication pipeline without bypassing custom logic

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersIntrospectionContractIT {

    @Autowired MockMvc mvc;

    @Test
    void rejectsWrongAudienceFromRealCustomIntrospector() throws Exception {
        // AS mock phải được cấu hình trả active=true
        // nhưng aud=Billing cho token test-token-billing.
        // ordersIntrospector bean phải thực sự dùng HTTP stub.

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer test-token-billing"))
            .andExpect(status().isUnauthorized());
    }
}
```

This is a **skeleton**, requiring appropriate mock AS setup, REST controller, test-only AS credentials, Spring profiles, and HTTP stubs. When a custom bean is configured via DSL, tests must verify that **the exact custom wrapper** is being invoked.

Important warning:

```java
mvc.perform(get("/api/orders/123").with(opaqueToken()))
```

does not call `OpaqueTokenIntrospector`. A `200` or `403` result in that style of test **does not prove** audience, HTTP caller credentials, or AS error semantics.

## 42. Contract tests for special metadata cases

| AS metadata | Expected custom contract |
| --- | --- |
| `aud` String Orders | Accept if issuer/subject are valid |
| `aud` List containing Orders | Accept if multi-audience policy permits |
| `aud` Billing | Reject |
| `aud` near-match Orders-admin | Reject |
| `aud` null/wrong type | Reject if Orders required |
| `iss` wrong/missing per strict profile | Reject |
| `sub` missing on user-only | Reject |
| `sub` missing on machine profile | Depends on profile, do not self-create user |
| `scope` empty string | Do not grant read/write |
| `scope` unknown/wrong type | Do not self-escalate privileges |
| `exp` in the past | Reject per time policy |
| `nbf` in the future | Reject per time policy |
| `active:false` | Always reject |
| `active:"true"` | Reject malformed |
| `active` missing | Reject malformed |
| `cnf` with DPoP key | Needs proof check outside introspector |
| Different AS per-RS projections | Do not mix cached metadata |
| AS returns extra `username`/email | Do not log/serialize unnecessarily |

Testing only “clean” data is not enough to prove contract safety. In particular, test **missing fields**, **wrong types**, and **right subject but wrong audience**.

## 43. Testing concurrency and idempotence of the custom introspector

An `OpaqueTokenIntrospector` is usually a singleton bean shared by many requests. Never store mutable “current token/current principal” on instance fields:

```java
class UnsafeIntrospector implements OpaqueTokenIntrospector {
    private String currentToken;  // Anti-pattern shared mutable state.
    private OAuth2AuthenticatedPrincipal currentPrincipal;
}
```

Concurrency tests:

- Concurrent calls with T1 and T2 return their respective principals.
- Tenant A/B never swap contexts with each other.
- Issuer A/B route to their respective trust-configured delegates.
- Concurrent cache misses do not cause an unbounded stampede.
- When the AS revokes T while requests are in flight, behavior stays within the consistency/revocation SLO.
- Timeout/cancellation of one request does not set the “last successful principal” for another request.
- Raw tokens are never stored in static fields/shared queues.

`OpaqueTokenIntrospector` **should have no side effects that issue tokens or write business data**. Calling the AS is an observable network side effect; multiple introspections of the same T are usually read operations, though AS policy may audit/rate-limit them, hence a retry budget is needed.

## 44. API versioning: how does the contract evolve?

When the AS changes metadata:

```text
V1: aud = "https://api.example.com/orders"     (String)
V2: aud = ["https://api.example.com/orders"]   (array)
V3: aud omitted; AS enforces RS caller binding
```

If a V1 custom wrapper accepts only String, V2 can cause every token to be rejected. If you “temporarily accept any type”, V3 can introduce token substitution.

Management process:

1. Explicitly version the **AS–RS contract**, not just the JAR version.
2. Identify which fields are normative RFC and which are custom.
3. Write **consumer-driven contract tests** for each AS version.
4. Maintain a compatibility window/canary when changing metadata shape.
5. Do not loosen policy just to get past production errors without trust evidence.
6. Check behavior when fields are missing and when unknown fields are added.
7. If supporting both forms, **each form is normalized and explicitly tested**.
8. After migration, remove the old compatibility path and update tests.

**Backward compatibility does not mean accepting tokens that fail new security boundaries.**

## 45. Contract as a decision flowchart

```mermaid
flowchart TD
    T[Opaque token T] --> SHAPE{Token input acceptable?}
    SHAPE -->|No| INVALID[Reject invalid token]
    SHAPE -->|Yes| ROUTE[Choose trusted AS configuration]
    ROUTE --> CALL[Delegate.introspect T]
    CALL --> RESULT{Delegate result}
    RESULT -->|Active trusted principal| ISSUER{Issuer contract met?}
    RESULT -->|Inactive or rejected| INVALID
    RESULT -->|Unavailable/malformed| FAIL[Fail closed + infrastructure error]
    ISSUER -->|No| INVALID
    ISSUER -->|Yes| AUD{Audience matches RS?}
    AUD -->|No| INVALID
    AUD -->|Yes| REQ{Required metadata valid?}
    REQ -->|No| INVALID
    REQ -->|Yes| PASS[Return principal without privilege inflation]
    PASS --> AUTHZ[Scope + tenant + owner authorization]
```

This flow has no edge connecting network errors to `PASS`. **That is the visual representation of a fail-closed contract**.

If caching is present:

```text
cache hit chỉ được dẫn đến PASS
khi entry được xác minh trước đó,
chưa hết hạn, đúng context,
và nằm trong revocation policy.
```

There is no shortcut “AS down, skip issuer/audience”.

## 46. Profile-based deployment: one contract bean, multiple AS endpoints

An application uses:

```text
local   -> test AS
dev     -> dev AS
staging -> staging AS
prod    -> production AS
```

It must preserve the **same security invariants**, even though URIs, credentials, and timeouts differ.

Tests:

- Production RS never sends bearer tokens to test AS.
- Production secrets never appear in `application-local.yml`.
- Env/command-line overrides do not point the production endpoint to dev.
- The custom bean actually reads effective properties rather than hardcoding localhost.
- Mock introspectors exist only in `src/test/java`/isolated test contexts.
- Do not configure `@Profile("!prod")` to accept all tokens.
- An AS outage in staging/prod never enables an accept-all fallback.
- Secret rotation does not alter issuer/audience authorization semantics.

**Profiles are environment configuration, not a condition allowing authentication to be skipped.**

## 47. Observing the contract at runtime without leaking credentials

Useful metrics:

```text
introspection_calls_total{result="active"}
introspection_calls_total{result="inactive"}
introspection_calls_total{result="as_auth_failure"}
introspection_calls_total{result="timeout"}
introspection_calls_total{result="malformed"}
custom_contract_rejections_total{reason="wrong_audience"}
custom_contract_rejections_total{reason="wrong_issuer"}
custom_contract_rejections_total{reason="missing_subject"}
introspection_latency_seconds_bucket{...}
introspection_cache_hits_total
revocation_visibility_lag_seconds
```

The labels in the example are **metrics design patterns**, not automatically built into Spring.

Never use:

```text
introspection_calls_total{token="raw-access-token"}
introspection_calls_total{sub="alice@example.com"}
```

Sensitive data and high cardinality introduce risk and increase cost. If correlation is needed, use a request ID or controlled HMAC fingerprint; never log raw Bearer tokens.

Runtime alerts should separate:

- `active:false` spike: client/token lifecycle.
- `AS caller auth failure` spike: RS credential/rotation.
- `timeout/503` spike: AS/network outage.
- `wrong_audience` spike: token substitution or deployment mismatch.
- `missing metadata` spike: AS contract drift.

## 48. Anti-patterns that break the custom contract

| Anti-pattern | Violation | Fix |
| --- | --- | --- |
| Catching all exceptions and creating a principal | Fail open | Propagate/handle errors, do not authenticate |
| Parsing opaque token yourself as subject | Untrusted token | Delegate AS introspection |
| Treating AS HTTP 200 as active | `active:false` is also 200 | Check Boolean active |
| Converting `"active":"true"` to true | Invalid RFC response type | Reject malformed |
| Always using `client_id` in place of `sub` | Wrong subject semantics | Separate user/service profiles |
| Routing AS from client query/header | SSRF/credential leakage/trust confusion | Trusted AS routing |
| Adding `ROLE_ADMIN` when scope is missing | Privilege escalation | Strict allowlist mapping |
| Ignoring audience because scope matches | Token substitution | Audience/resource validation |
| Substring matching audience | Widens accepted set erroneously | Exact/canonical comparison |
| Putting raw token in URL/cache key | Credential leak | Header/form + HMAC key |
| Caching active forever | Revoked token usable | Bounded TTL/revocation |
| Caching only by raw token in multi-RS | Projection leak | Partition issuer/RS/tenant |
| Calling delegate twice arbitrarily | Load/latency/race | Single authoritative call |
| Custom bean injecting its own type | Circular dependency | Build delegate separately |
| Registering an extra standalone Bearer filter | Double auth/bypass | Resource-server DSL |
| Mocking `opaqueToken()` and concluding HTTP contract passes | Skips introspection | HTTP stub + filter test |
| Using JS truthiness when parsing AS JSON | String accepted as Boolean | Strict schema validation |
| Disabling TLS hostname verification in staging | MITM token/secret | Trusted TLS config |
| Seeing `cnf` and assuming DPoP/mTLS is verified | Proof bypass | Verify sender proof/cert |
| Swallowing AS 401 as invalid user token | Wrong incident diagnosis | Classify caller auth failure |
| Exposing all principal attrs in response | Privacy disclosure | Minimum metadata/DTO |

## 49. Custom contract test matrix

| # | Input/state | Expectation |
| --- | --- | --- |
| 1 | Null/empty token | Reject |
| 2 | Valid token + matching issuer/aud/sub | Valid principal |
| 3 | Unknown token | Reject |
| 4 | Revoked token | Reject |
| 5 | Expired token | Reject |
| 6 | AS returns `200 active:false` | Reject |
| 7 | AS returns `200 active:true` | Proceed only after contract validations |
| 8 | Missing `active` | Reject |
| 9 | `active:"true"` | Reject |
| 10 | AS 401 caller credential | Fail closed, infra category |
| 11 | AS 429/503 | Fail closed, bounded retry |
| 12 | AS timeout/TLS error | Fail closed |
| 13 | Wrong issuer | Reject |
| 14 | Missing issuer with strict profile | Reject |
| 15 | Wrong audience Billing | Reject |
| 16 | Near-match audience Orders-admin | Reject |
| 17 | Valid String audience | Accept if other rules pass |
| 18 | Valid Collection audience | Accept if policy allows |
| 19 | Missing/wrong-type audience | Reject when required |
| 20 | Missing subject on user-only | Reject |
| 21 | Machine token missing user sub | Service-only policy, do not self-create user |
| 22 | Different tenant | Reject per context |
| 23 | Scope without `orders:read` | Do not grant `SCOPE_orders:read` |
| 24 | Unknown scope | Do not grant sensitive permissions |
| 25 | Raw request header `X-Role: admin` | No effect |
| 26 | `exp` = now | Reject per policy |
| 27 | `nbf` in the future | Reject |
| 28 | Cache TTL exceeds `exp` | Bounded |
| 29 | Revocation within TTL | Observe exact stale SLA |
| 30 | Orders/Billing cache context | Do not mix |
| 31 | Tenant A/B cache | Do not mix |
| 32 | AS outage + expired cache | Reject |
| 33 | 100 concurrent calls with T | No principal leak/race |
| 34 | HTTP request to AS | POST form, no token query |
| 35 | AS auth header | Correct RS credential, no leak |
| 36 | Malformed JSON | Do not create principal |
| 37 | AS redirect to unknown host | Do not forward token/credential |
| 38 | Spring Security filter chain | Calls exact custom introspector |
| 39 | `opaqueToken()` test | Do not treat as HTTP introspection test |
| 40 | Spring version upgrade | Contract tests still pass or clear migration |
| 41 | DPoP-bound missing proof | Reject per sender-binding policy |
| 42 | mTLS-bound wrong cert | Reject |
| 43 | Logs/metrics contain raw token | Test fails/redaction |
| 44 | New AS metadata version | Compatibility tests pass |
| 45 | Principal returned from outage fallback | Test must detect security violation |
| 46 | Custom authority mapper | Do not self-inflate authorities |
| 47 | Principal missing attributes due to AS projection | Per contract: explicit reject/approved fallback |
| 48 | Production uses test AS URI | Startup/deployment validation fails |
| 49 | Service-side owner/tenant ACL | Reject even if principal has scope |
| 50 | Refresh/revoke token rotation | Do not reuse old token metadata beyond policy |

A **quality test suite** should split cases into wrapper unit tests, AS stub HTTP contract tests, Spring filter integration tests, and staging E2E tests. Not every case needs to run at every layer, but at least one layer must prove each invariant.

## 50. Checklist before deploying the custom introspector to production

### Contract security

- [ ] Clearly define issuer, audience, scope, subject kind, tenant, and required metadata.
- [ ] `active:false` is always rejected.
- [ ] AS/network/credential failures never create a principal.
- [ ] Never parse opaque tokens to self-authenticate.
- [ ] Never self-inflate authorities beyond AS-granted permissions.
- [ ] Audience/issuer are compared per contract, not by substring.
- [ ] User and service tokens have separate policies.
- [ ] Sender-binding proof/cert is verified if tokens are bound.
- [ ] Owner/tenant business authorization exists outside the introspector.

### Integration and operations

- [ ] Use `SpringOpaqueTokenIntrospector` delegate when sufficient.
- [ ] Custom bean has no circular dependency; no duplicate filter.
- [ ] HTTP POST/credentials/TLS/timeout are configured and tested.
- [ ] AS URI and secrets are per-profile; secrets are never committed.
- [ ] Cache TTL ≤ expiry/revocation SLA; keys partitioned by issuer/RS/tenant.
- [ ] Never log raw tokens, AS secrets, or full metadata.
- [ ] Metrics distinguish invalid token, wrong audience, and AS outage.
- [ ] Bounded retry/circuit breaker exists while always failing closed.
- [ ] Runbooks exist for credential rotation, AS outage, and contract drift.
- [ ] AS per-RS privacy projection responses are respected.

### Testing and migration

- [ ] Unit tests for required/missing/wrong-type metadata.
- [ ] HTTP stub tests for `active:true/false`, AS 401/429/5xx, and timeouts.
- [ ] MockMvc raw Bearer header tests verifying filter/provider/custom wiring.
- [ ] Do not equate `opaqueToken()` with an introspection test.
- [ ] Concurrency, cache isolation, and revocation tests are written.
- [ ] Canary/contract tests when AS changes schema or Spring upgrades versions.
- [ ] Staging E2E verifies token lifecycle/issuer/audience with a real AS.
- [ ] Regression suite detects if validation is removed or an allow fallback is added.
- [ ] Rollback does not reactivate an unsafe custom version.

## 51. Self-check questions

**1. What does the “custom contract” of an introspector consist of?**  
It consists of input preconditions, conditions for returning a principal, error semantics, metadata/authorities, AS trust, timeout/cache, and security/privacy invariants.

**2. Why should a custom introspector wrap `SpringOpaqueTokenIntrospector` instead of writing HTTP yourself?**  
To reuse RFC 7662 handling, caller credentials, active status checking, and parsing, reducing the risk of implementation bugs.

**3. Is `active:true` enough for the Orders API?**  
No. Audience, issuer, scopes, tenant/subject, and owner/ACL per the contract are also needed.

**4. Is `200 {"active":false}` a success or a failure?**  
The HTTP introspection request succeeded, but **the token is inactive**, so no principal may be created.

**5. How does AS HTTP 401 differ from `active:false`?**  
401 may mean the RS caller credential is wrong; `active:false` is the result returned by the AS for a valid introspection query.

**6. If the AS times out, can `SCOPE_orders:read` be granted temporarily?**  
No. That is fail open.

**7. Is missing `aud` always non-compliant with RFC 7662?**  
No. `aud` is optional per RFC; it may be rejected by the **RS contract** if required.

**8. Why not use `startsWith` to compare audience?**  
It can mistakenly accept a near-match resource like Orders-admin.

**9. Does `sub` always represent a user?**  
No. Machine/`client_credentials` tokens may omit it or use a subject per a different profile.

**10. Why not blindly create a wrapper bean taking an `OpaqueTokenIntrospector` of the same type?**  
It easily causes circular dependencies or self-injection of the wrapper. Build the delegate separately, then wrap it.

**11. What must an introspection cache be partitioned by?**  
Issuer, RS/caller, tenant, and policy version alongside a protected token fingerprint.

**12. Is a revoked token blocked immediately if the cache still has TTL remaining?**  
Not necessarily; you must measure the stale window and ensure the revocation SLO.

**13. Can authority mapping self-create `ROLE_ADMIN`?**  
No, unless backed by trusted and approved entitlements/policies; never based on token text or request headers.

**14. Can a custom introspector skip `issuer` if the AS does not return the field?**  
Issuer trust cannot be skipped; a verified endpoint/caller-binding contract may be used instead of the field, with corresponding tests.

**15. Does `opaqueToken()` in MockMvc test AS HTTP?**  
No. It injects an Authentication.

**16. Which test properly verifies the HTTP wire contract?**  
WireMock/MockWebServer AS with a real `SpringOpaqueTokenIntrospector`, asserting POST/form/auth header and response semantics.

**17. Why is `cnf` not enough to assert DPoP/mTLS security?**  
You must verify the current request's proof/cert and its binding to the token.

**18. Why do we need to test wrong-type metadata?**  
To prevent parsers/mappers from treating string Booleans, unexpected objects, or mistyped timestamps as valid.

**19. What needs to be done with a custom introspector when upgrading Spring Security?**  
Verify API/exception/authority/attribute mapping and run consumer-driven contract tests, not just verify compilation succeeds.

**20. What is the single most important property of a safe custom introspector?**  
**Without proof of a valid token for the right resource, it never returns a successful Authentication principal and never self-grants additional permissions.**

## 52. References

- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): configuration, `SpringOpaqueTokenIntrospector`, `OpaqueTokenAuthenticationProvider`, custom introspector, and scope authorities.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface and `introspect(String)` contract.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP delegate/builder configuration.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html): invalid opaque token exception.
- [Spring Security — OAuth2IntrospectionException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OAuth2IntrospectionException.html): base introspection exception.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` and test support limitations.
- [Spring Security — Servlet Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): bearer token extraction and header security.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): `ReactiveOpaqueTokenIntrospector` and WebFlux differences from Servlet.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): config data, env/secrets, and property precedence.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authentication, status, privacy, caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): HTTP Bearer transport and error challenges.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth AS, RS, client, access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation and token state.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource constraints.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, replay, credential protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP key confirmation and replay protection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS sender-constrained access tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation hardening.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege, resource authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redact credentials and limit sensitive data in logs.

> **Remember:** **Preserving the custom contract** means a custom `OpaqueTokenIntrospector` keeps the foundation of **RFC 7662 introspection + Spring Security authentication**, and only adds the rules the RS needs: **issuer/audience/subject kind/tenant/authority/time/privacy**. Success occurs only when the token is verified valid and metadata satisfies the contract; `active:false` tokens, AS timeout/401/5xx, invalid metadata, or insufficient scope **must never create a privilege-escalation/fail-open path**. Prefer wrapping `SpringOpaqueTokenIntrospector`, keep the authority mapper minimal, enforce cache TTL by expiry/revocation and partition by issuer/RS/tenant, and verify thoroughly with unit + HTTP stub + MockMvc + staging E2E tests. **A trustworthy custom implementation is one that can prove through tests that every bypass path, missing metadata, wrong resource, and infrastructure failure never produces a privileged principal.**
