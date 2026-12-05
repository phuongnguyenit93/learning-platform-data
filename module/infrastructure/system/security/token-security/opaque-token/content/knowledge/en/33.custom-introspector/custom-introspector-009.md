# Wrapping the Standard Introspector

> **Chapter:** Custom introspector  
> **Topic:** Wrapping the standard introspector  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand why and how to **wrap (decorate) the standard OpaqueTokenIntrospector** instead of rewriting the entire OAuth 2.0 introspection protocol. Practice a wrapper class that calls a trusted delegate to verify the token first, then applies **audience, expiration, token class, client/tenant, and authority mapping** policies; handle errors properly, cache with bounds, log safely, write Java/Spring Boot tests, and ensure **fail closed** behavior. Distinguish the responsibilities of the **Authorization Server, Resource Server, Spring Security principal**, and the resource authorization layer in systems using opaque access tokens.

## 1. What does “wrapping the standard introspector” mean?

**Wrapping the standard introspector** means using an **OpaqueTokenIntrospector** implementation that already knows how to verify a token via the Authorization Server (AS), and then building a **decorator** that also implements this interface to enforce missing application policies.

Conceptual flow:

~~~text
Raw opaque access token
    |
    v
CustomPolicyOpaqueTokenIntrospector     <-- wrapper/decorator
    |
    +--> delegate.introspect(rawToken)  <-- introspector chuẩn
            |
            +--> HTTPS AS introspection
            +--> active/response validation
            +--> principal + verified authorities
    |
    +--> Check required audience and expiration
    +--> Validate custom token metadata/contract
    +--> Optionally map additional authorities safely
    |
    v
OAuth2AuthenticatedPrincipal
    |
    v
BearerTokenAuthentication + SecurityContext
    |
    v
HTTP / method / domain authorization
~~~

**Core principle:** the wrapper **does not replace** calling the AS, and does not conclude on its own that a token is valid simply because the token is long or has a certain structure. It **delegates the foundational verification step** to the delegate and only then performs additional checks required by the Resource Server (RS).

### 1.1. The real-world problem

An orders-api wants to accept an opaque access token when:

- The AS confirms **active=true**.
- The token is an **access token** used for the API.
- The audience contains **orders-api**.
- The token has not passed its **exp** deadline per the contract.
- For GET /orders, the token has scope **orders:read**.
- The subject/client/tenant has permission for the **specific order**.

The standard introspector performs introspection communication and principal mapping; **audience, token class, tenant, and additional domain policies** often require custom check design depending on the AS–RS contract.

### 1.2. “Wrapping” vs. “rewriting”

| Approach | Contents | Trade-off |
|---|---|---|
| Using the standard introspector | HTTP introspection and default principal | Less code; need to check which additional policies the AS guarantees |
| **Wrapping the standard introspector** | Delegate validation + extra policy checks | Reuses the framework; need to check ordering and exceptions |
| Rewriting completely | Build custom HTTP client, parsing, errors, and principal | High maintenance/attack surface; only do when truly mandatory |
| Stub introspector returning an arbitrary principal | No AS verification | **Unsafe in production** |

### 1.3. The Decorator design pattern

The decorator and the delegate share the same type:

~~~java
OpaqueTokenIntrospector
~~~

Therefore, Spring Security only needs to know there is an **OpaqueTokenIntrospector bean**; inside that bean can be a decorator using the standard delegate. This keeps the framework from having to understand the RS's business rules.

## 2. Why do opaque tokens need introspection?

An **opaque access token** may simply be a random string carrying no claims for the RS to read on its own.

~~~text
Authorization: Bearer v8fY3qPwQ_6kx2jS...
~~~

Do not assume that a token must have three JWT segments or a Base64 payload. To verify its state, the RS usually has to query the **AS introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

### 2.1. Request from Client to RS

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

### 2.2. Request from RS to AS

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Two different credentials:**

- The access token presented by the **OAuth Client** at the Resource API.
- The **RS** credential used to authenticate with the AS introspection endpoint.

Both must be protected via TLS, secrets management, and logging controls.

### 2.3. AS response

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-frontend",
  "scope": "orders:read orders:write",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893489300
}
~~~

Note that the **exp** timestamp is illustrative only. In unit tests with a fake Clock, choose a corresponding time; do not assume a fixed timestamp is always in the future.

### 2.4. Response active=false

~~~json
{"active": false}
~~~

A proper delegate must treat this as a token not confirmed active by the AS; the wrapper **must not create a substitute principal**.

### 2.5. How is JWT different?

A JWT Resource Server typically verifies signature/issuer/audience/claims with a **JwtDecoder**. An Opaque Resource Server typically uses an **OpaqueTokenIntrospector**. A JWT can be introspected if the contract chooses that approach, but a **custom opaque decorator does not itself have to parse JWTs**.

## 3. Position of the decorator in the Spring Security authentication pipeline

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as Authentication Provider
    participant W as Custom Policy Introspector
    participant D as Standard Introspector
    participant A as Authorization Server
    participant S as SecurityContext
    participant R as Orders API

    C->>F: Authorization: Bearer opaque-token
    F->>P: BearerTokenAuthenticationToken
    P->>W: introspect(rawToken)
    W->>D: delegate.introspect(rawToken)
    D->>A: HTTPS POST /introspect + RS auth
    A-->>D: active, sub, scope, aud, exp
    D-->>W: OAuth2AuthenticatedPrincipal
    W->>W: Validate aud/exp/policy
    W-->>P: Verified-and-policy-compliant principal
    P-->>F: BearerTokenAuthentication
    F->>S: Set authentication
    F->>R: Continue request
    R->>R: Check scopes, tenant, object ownership
    R-->>C: Response
~~~

The diagram describes responsibilities; provider/filter classes and converters may differ in detail across Spring Security versions.

### 3.1. Four security boundaries

1. **Transport boundary:** The Client sends the Bearer token over HTTPS; the RS reads the header.
2. **Token verification boundary:** The delegate queries the AS, handles active, and returns a trusted principal.
3. **RS policy boundary:** The decorator checks aud, exp, token class, claim schemas, or required mappings.
4. **Authorization boundary:** Controller/method/domain checks scopes and permissions on the resource.

Do not collapse everything into a single “valid token” check chain, because it makes it hard to identify failures and control points.

### 3.2. What can the wrapper do?

- Reject tokens whose audience is not the RS.
- Require a valid exp, checking the clock.
- Require metadata/grant/issuer guaranteed by the AS per the contract.
- Normalize and map already-verified attributes.
- Add authorities according to an **allowlist** and trusted policy.
- Measure latency and record safe outcome metrics.
- Wrap caching with proper policy, preserving verified information.

### 3.3. The wrapper does not solve everything by itself

- Does not issue or revoke tokens on behalf of the AS.
- Does not grant the Client new permissions outside token/authorization policy.
- Does not decide ownership of every object without business data.
- Does not prove an mTLS Client certificate or DPoP proof by itself.
- Does not guarantee immediate revocation when a positive introspection cache is present.

## 4. The OpaqueTokenIntrospector contract

Interface in Spring Security:

~~~java
package org.springframework.security.oauth2.server.resource.introspection;

// Chữ ký rút gọn minh họa:
public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

A trustworthy implementation returns an **OAuth2AuthenticatedPrincipal** only when the token has passed the corresponding validation. Otherwise, it signals failure with an appropriate exception.

### 4.1. OpaqueTokenIntrospector differs from principal

- **OpaqueTokenIntrospector:** verifies the token; has method **introspect(String)**.
- **OAuth2AuthenticatedPrincipal:** mapped result; has **getName()**, **getAttributes()**, **getAuthorities()**.
- **BearerTokenAuthentication:** Spring's Authentication using principal/authorities in SecurityContext.

Do not call getName() or getAttributes() as a way to “re-introspect”.

### 4.2. Why does the wrapper also implement the interface?

~~~java
final class AuditedIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;

    AuditedIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal result = delegate.introspect(token);
        // Additional trusted checks; no raw token logging.
        return result;
    }
}
~~~

Subsequent sections will replace this skeleton class with a more complete implementation.

### 4.3. Do not construct DefaultOAuth2AuthenticatedPrincipal upfront

Anti-pattern:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "anonymous-but-authenticated",
        Map.of("sub", "anyone"),
        List.of(new SimpleGrantedAuthority("ROLE_USER"))
    );
}
~~~

If that bean is registered in production, **any token string** can be treated by Spring as authenticated. This is an **authentication bypass**, not valid custom mapping.

### 4.4. Safe order

~~~text
delegate.introspect(rawToken)
   -> nếu lỗi: propagate, không tạo principal
   -> nếu thành công: kiểm policy RS
   -> nếu policy fail: throw
   -> nếu pass: return principal (hoặc bản sao mapped)
~~~

Do not reverse the order into “set authorities first and wait for the delegate to check later”.

## 5. The standard introspector class and initialization

In modern Spring Security, the implementation supporting HTTP introspection is:

~~~java
org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector
~~~

A builder example in supported versions:

~~~java
OpaqueTokenIntrospector delegate =
    SpringOpaqueTokenIntrospector
        .withIntrospectionUri("https://auth.example.vn/oauth2/introspect")
        .clientId("orders-rs")
        .clientSecret(loadFromTrustedSecretSource())
        .build();
~~~

**loadFromTrustedSecretSource()** is a method the application must implement; it is not a Spring API. Do not put a real Client secret in source code or examples.

### 5.1. Version note

The **withIntrospectionUri(...).clientId(...).clientSecret(...).build()** builder exists in some newer Spring Security lines, including the 6.5+ branch. Older lines may use constructors, RestOperations, or another implementation. Read the **Javadoc matching the exact dependency version**, rather than blindly copying from guides for 6.x/7.x.

### 5.2. Benefits of using the standard implementation

The implementation already provides the HTTP introspection protocol, response/claims handling, and principal/authorities mapping per Spring. Using the standard class reduces the risk of miswriting Basic authentication, form encoding, token JSON parsing, and response errors.

However, you still must check **timeouts, TLS trust, credential rotation, AS permissions, and RS policy** according to the real environment.

### 5.3. Calling the AS must be secured

- HTTPS and certificate/hostname verification.
- RS caller credential with least privilege.
- Introspection URI fixed via trusted config.
- Do not log the Authorization header or raw form token.
- The AS has the authority to reject a caller asking for metadata of a token not belonging to an authorized resource.
- Request timeouts and concurrency limits.

### 5.4. Changing the HTTP client

Some versions support configuring RestOperations/RestClient and custom timeouts via builders. Do not assert that a given method signature exists across all Spring Security 6.x/7.x versions. If you want to customize HTTP, check the API of the version in use and test response/error conversion.

## 6. A minimal and properly scoped decorator

Example of a wrapper that only applies policy after calling the delegate:

~~~java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SubjectRequiredIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public SubjectRequiredIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        Object sub = verified.getAttribute("sub");
        if (!(sub instanceof String value) || value.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required user subject is missing"
            );
        }

        return verified;
    }
}
~~~

You must import **BadOpaqueTokenException** from the introspection package. This snippet illustrates an RS that only accepts user tokens with a **required sub**. If the API is for machine-to-machine client_credentials, **do not apply a user-only policy** to every token.

### 6.1. Why not replace the delegate directly?

If you only need to require that sub exists, writing a full custom HTTP introspector can be too costly and error-prone. A decorator isolates a small policy and is easy to unit-test.

### 6.2. Why not use client_id instead of sub?

client_id identifies the OAuth Client, not always the end user. A user-only mechanism requires a specific AS contract regarding subject/grant and delegated identity.

### 6.3. Why not log the token when sub is missing?

Because a token rejected at orders-api can still be a valid credential for another API; logging it creates a replay risk.

## 7. Where should additional policies be placed?

| Policy | Suitable for decorator? | Notes |
|---|---|---|
| Check exact audience | Yes, when the AS/RS contract requires it | Should check before returning principal |
| Check exp per required metadata | Yes | Use an injected Clock |
| Require issuer/client profile metadata | Yes | Only when the source is a trusted AS |
| Map custom authorities | Yes | Clear source + allowlist |
| Measure outcome/timing safely | Yes | Do not log the token |
| Cache verified introspection | Possible | TTL, revocation, and placement matter |
| Prevent sender DPoP proof replay | Not decorator alone | Needs per-request proof validation |
| Read HTTP Authorization header | No | Filter/BearerTokenResolver |
| Authorize GET/POST by scope | Usually HTTP/method security | Do not cram every route into the introspector |
| Check ownership of order 123 | Usually domain layer | Data-dependent |
| Issue access token | No | AS |
| Revoke token | No | AS/RFC 7009 |

### 7.1. Do not push business object authorization into the introspection cache

A token with SCOPE_orders:read is not guaranteed to be allowed to view order 123. If the principal is cached by token, it is not tied to the current order. Do not create ROLE_ORDER_OWNER_ALL from subject just because the token is still active.

### 7.2. Prevent fragmented policy configuration

If audience is checked at the AS, decorator, and Gateway, a **unified contract** is needed; do not let each place use a different resource name causing false rejects or bypasses.

### 7.3. Choose one place for mandatory policy checks

For an access token entering orders-api, the **audience check** should usually sit at the trust boundary before creating an authenticated principal; HTTP method authorization continues checking scopes; domain checks order ownership.

## 8. Audience: active=true does not prove the token belongs to the Resource Server

Suppose the AS returns:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "sub": "user-42",
  "scope": "payments:read",
  "exp": 1893489300
}
~~~

If orders-api relies only on **active=true**, a token can be used with the wrong audience. The decorator needs to require that **audience contains orders-api**, or the AS must guarantee it only returns active=true to callers belonging to the right resource per the contract.

### 8.1. String and collection

The AS may transmit aud as a JSON string or array depending on the profile/mapper. After mapping to Java, the value may be:

~~~java
"orders-api"
List.of("orders-api", "other-api")
~~~

Do not blindly cast to String.

### 8.2. Missing aud

RFC 7662 does not require the AS to always return aud. If orders-api requires this metadata, agree on a contract with the AS and **reject when missing** instead of assigning a default audience.

### 8.3. Do not use a raw X-Audience header

A header sent by the Client itself does not change the audience of a token already issued by the AS. Do not write a policy like:

~~~java
if ("orders-api".equals(request.getHeader("X-Token-Audience"))) {
    // accept
}
~~~

### 8.4. Multi-audience tokens

A token whose aud includes both orders-api and payments-api can cause a wider replay surface. When possible, the Client requests a resource-restricted token per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707); the RS still enforces audience per policy.

## 9. Expiration: can be Instant or Unix epoch seconds

An introspection response has:

~~~json
{
  "active": true,
  "exp": 1893489300
}
~~~

The AS may have already checked expiration when returning active, but the RS needs to know expiration to **apply policy** or calculate **cache TTL**.

### 9.1. Java claim type is not fixed

**exp** may be an **Instant** after claim conversion in Spring or a **Number** if another mapper is used. Do not write:

~~~java
Long expiry = verified.getAttribute("exp");
~~~

and treat it as a contract across every version/implementation.

### 9.2. Boundary conditions

~~~text
now < exp   -> chưa hết hạn
now = exp   -> hết hạn
now > exp   -> hết hạn
~~~

Under a policy with leeway, the tolerance must be explicitly defined; do not allow infinite clock skew or extend tokens missing exp.

### 9.3. Exp is optional per RFC, required per policy

If the AS does not return exp, but the AS–RS contract guarantees that active checks exp, the application may adopt a different strategy. However, if the decorator **requires exp**, a missing field must be rejected—do not fabricate a 24-hour expiration.

### 9.4. Do not confuse Unix seconds with milliseconds

Some adapters return epoch milliseconds; RFC 7662 uses Number of seconds from epoch for exp. If data is of the wrong type, normalize according to the contract rather than guessing by digit length.

## 10. Token type, issuer, and scope: do not grant permissions from ambiguous metadata

### 10.1. Token class

A Resource Server should only accept an **access token** of the right profile. **token_type_hint=access_token** in an RFC 7662 request is a hint for the AS, not proof that the credential is an access token.

Refresh tokens, authorization codes, or ID tokens must not be used in place of an access token at a protected API.

### 10.2. Issuer trust

The issuer can be determined from trusted configuration/AS connection; do not use an unverified iss field sent by the Client itself to arbitrarily choose an introspection endpoint.

### 10.3. Scope

SpringOpaqueTokenIntrospector typically maps:

~~~text
scope: orders:read orders:write
  -> SCOPE_orders:read
  -> SCOPE_orders:write
~~~

These are **GrantedAuthority** instances for Spring authorization checks. A decorator can retain the original authorities and add explicit permissions from verified metadata; do not automatically grant ROLE_ADMIN just because a scope name contains “admin”.

### 10.4. Domain policy is still required

A token with SCOPE_orders:read may be allowed to read an order belonging to tenant-a, but not tenant-b. Scope does not include ownership information for every object.

## 11. Designing a testable decorator

Desirable properties:

- **Single delegate call:** introspect exactly once per uncached decision; do not call the AS twice needlessly.
- **No raw token mutation:** pass the extracted token unmodified; do not trim/lowercase/split to guess.
- **Fail closed:** delegate error → no new principal.
- **Deterministic policy:** inject Clock, fixed audience; do not pull from an untrusted request.
- **Explicit schema:** check types of aud, exp, and required claims.
- **Principal consistency:** preserve name, attributes, and authorities in a controlled manner.
- **Avoid privilege escalation:** new permissions follow an allowlist, not assigned from arbitrary input.
- **Safe observability:** record outcome/error category and latency; do not log tokens.
- **Version-aware APIs:** constructors/builders may differ across Spring Security 5/6/7.
- **Separation of concerns:** audience/token validity at the trust boundary, domain ownership in the service.

### 11.1. Progression from simple to complex

1. If the AS already enforces all RS policies and standard scope mapping is sufficient, use the standard introspector.
2. If a small check is needed, add a decorator for just that check.
3. If custom mapping is needed, add an explicit mapping layer after verification.
4. If caching is needed, design the cache around exp/revocation budget and policy version.
5. If DPoP/mTLS is needed, add sender-proof validation at the appropriate boundary; do not assume the wrapper solves it.

### 11.2. Multiple decorators can be wrapped

~~~text
SafeMetricsIntrospector(
  CacheIntrospector(
    AudienceAndExpiryIntrospector(
      StandardOpaqueTokenIntrospector
    )
  )
)
~~~

This is a **structural** description, not a built-in Spring API. Wrapper ordering matters: if the cache sits outside the policy check and holds principals that passed an old policy, policy changes may not take effect until the cache is invalidated. Later sections analyze this.

## 12. Complete Java code: wrapping standard then checking audience and exp

This example builds **AudienceExpiryOpaqueTokenIntrospector**, implementing the same interface as the delegate, configured with **requiredAudience** and **Clock**. If the delegate has verified the token but the response does not satisfy orders-api policy, the wrapper rejects it before the Resource Server creates a trusted Authentication.

### 12.1. Java class

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceExpiryOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;
    private final Clock clock;

    public AudienceExpiryOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String requiredAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.requiredAudience = Objects.requireNonNull(
                requiredAudience, "requiredAudience");
        this.clock = Objects.requireNonNull(clock, "clock");

        if (requiredAudience.isBlank()) {
            throw new IllegalArgumentException(
                    "requiredAudience must not be blank");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Step 1: authoritative token verification.
        // Neu token inactive hoac AS unavailable, delegate throw.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(token);

        // Step 2: read only verified metadata.
        Map<String, Object> attributes = verified.getAttributes();

        if (!hasAudience(attributes.get("aud"), requiredAudience)) {
            throw new BadOpaqueTokenException(
                    "Access token not intended for this resource");
        }

        Instant expiresAt = toInstant(attributes.get("exp"));
        if (expiresAt == null || !Instant.now(clock).isBefore(expiresAt)) {
            throw new BadOpaqueTokenException(
                    "Access token missing exp or no longer valid");
        }

        // Step 3: preserve original trusted principal and authorities.
        return verified;
    }

    private static boolean hasAudience(Object raw, String required) {
        if (raw instanceof String audience) {
            return required.equals(audience);
        }

        if (raw instanceof Collection<?> audiences) {
            return audiences.stream().anyMatch(required::equals);
        }

        return false;
    }

    private static Instant toInstant(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException invalidValue) {
            // Fail closed on malformed/extreme timestamp.
            return null;
        }
        return null;
    }
}
~~~

### 12.2. Intentional ordering

1. **delegate.introspect(token)**: AS/standard implementation confirms the token.
2. Read attributes from the **verified principal**, not information sent by the Client.
3. Check audience.
4. Check exp against Clock.
5. Return the **exact verified principal**; do not create new authorities or identity.

If the delegate throws, the method stops immediately. There is no code path that “rescues” an inactive token with a fallback principal.

### 12.3. Scope of the example

This is a policy **specific to an RS with a mandatory aud/exp contract**. RFC 7662 does not require the AS to always return these two fields. With an AS that does not provide the corresponding metadata, you must agree on a contract or change the validation policy; **you must not assign a fake aud or exp to pass the check**.

### 12.4. Why parse only Instant/Long/Integer?

That is a **strict schema** choice for a controlled environment. Some AS/mappers may use other numeric types; production code should place type normalization in an explicit layer and add tests. Avoid blindly calling **toString()**, **Double.longValue()**, or guessing milliseconds, as that can accept invalid data.

### 12.5. Do not use sub as audience

Audience is the Resource API scope; sub is the subject. Checking that sub exists **cannot replace** checking aud. A token for user-42 intended for payments-api must not be used at orders-api simply because it has the same subject.

### 12.6. Token class policy remains a separate responsibility

This example assumes the delegate/AS guarantees the credential is an appropriate **access token**. A refresh token must not be turned into an access token by **token_type_hint=access_token**. If the AS provides a custom **token_use** field, only check it when there is a clear contract on its source, type, and meaning.

### 12.7. Clock skew

The example rejects at **now >= exp**. If leeway is needed due to clock drift, choose a small value approved per the token profile and apply it consistently between the AS and RS. Do not add hours/days on your own to mask a misconfigured system clock.

## 13. Extending the wrapper: controlled authority mapping

Many Resource APIs want to convert scopes into domain permissions. The standard Spring introspector typically creates:

~~~text
scope: orders:read orders:write

GrantedAuthority:
  SCOPE_orders:read
  SCOPE_orders:write
~~~

An additional mapping layer can be wrapped around it, but **only based on already-verified authorities** and an allowlist table.

### 13.1. Explicit mapping pattern

~~~text
SCOPE_orders:read   -> PERM_ORDER_VIEW
SCOPE_orders:write  -> PERM_ORDER_CREATE
SCOPE_orders:cancel -> PERM_ORDER_CANCEL
unknown scope       -> no custom permission
~~~

This mapping is **decided by the app**, not default Spring Security behavior.

### 13.2. Code for a separate mapper class

~~~java
package example.orders.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPermissionMappingIntrospector
        implements OpaqueTokenIntrospector {

    private static final Map<String, String> ALLOWLIST = Map.of(
        "SCOPE_orders:read", "PERM_ORDER_VIEW",
        "SCOPE_orders:write", "PERM_ORDER_CREATE",
        "SCOPE_orders:cancel", "PERM_ORDER_CANCEL"
    );

    private final OpaqueTokenIntrospector delegate;

    public OrdersPermissionMappingIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Collection<? extends GrantedAuthority> original =
                verified.getAuthorities();

        List<GrantedAuthority> result = new ArrayList<>(original);
        Set<String> existing = new HashSet<>();

        for (GrantedAuthority authority : original) {
            if (authority.getAuthority() != null) {
                existing.add(authority.getAuthority());
            }
        }

        for (GrantedAuthority authority : original) {
            String appPermission = ALLOWLIST.get(
                    authority.getAuthority());

            if (appPermission != null && existing.add(appPermission)) {
                result.add(new SimpleGrantedAuthority(appPermission));
            }
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
                verified.getName(),
                verified.getAttributes(),
                List.copyOf(result));
    }
}
~~~

### 13.3. Apply mapping after validation

Use the structure:

~~~text
OrdersPermissionMappingIntrospector(
    AudienceExpiryOpaqueTokenIntrospector(
        SpringOpaqueTokenIntrospector
    )
)
~~~

On an introspect call, the outermost wrapper calls the policy wrapper; the policy wrapper verifies via the delegate and checks aud/exp; **only after that** does the mapper layer see an accepted principal.

### 13.4. Keep original scopes or replace them?

The example **retains SCOPE_ authorities** and adds approved PERM_ ones. Thus HTTP rules checking SCOPE_orders:read continue to work.

If replacing all authorities, you need a migration plan and tests for every endpoint/method checking SCOPE_. Do not silently change the contract between services.

### 13.5. Security boundary

The mapper is **trusting the GrantedAuthority instances provided by the delegate**. If the delegate is swapped with a fake implementation containing a Client-controlled ROLE_ADMIN, the wrapper cannot fix that on its own. Verifying delegate provenance and Spring bean wiring is mandatory.

### 13.6. Do not map roles from name/header

Wrong:

~~~java
if (verified.getName().startsWith("admin")) {
    result.add(new SimpleGrantedAuthority("ROLE_ADMIN"));
}
~~~

Subject name is not a role source. Similarly, an HTTP **X-Role: ROLE_ADMIN** header sent by the Client has no authorization value.

## 14. Spring Boot wiring: registering the wrapped introspector bean

Spring recognizes the wrapper as a valid **OpaqueTokenIntrospector bean**.

### 14.1. Configuration with two wrappers

~~~java
package example.orders.security;

import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfiguration {

    @Bean
    Clock tokenValidationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings,
            Clock tokenValidationClock) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        OpaqueTokenIntrospector policy =
            new AudienceExpiryOpaqueTokenIntrospector(
                standard, "orders-api", tokenValidationClock);

        return new OrdersPermissionMappingIntrospector(policy);
    }
}
~~~

**IntrospectionSettings** is an application-defined type, for example:

~~~java
package example.orders.security;

// Application-defined record; not a Spring Security built-in type.
public record IntrospectionSettings(
    String uri,
    String clientId,
    String clientSecret
) {}
~~~

Production needs Spring configuration-properties binding, a secret manager, and validation for these fields.

### 14.2. SecurityFilterChain

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

Spring Boot can use a custom-defined OpaqueTokenIntrospector bean when the Resource Server is configured appropriately. **Verify the actual bean path**; if the DSL configuration picks another introspector or multiple filter chains have overlapping matchers, the policy decorator may not be applied to the route you intend.

### 14.3. Do not create three beans of the same type

The example creates **standard**, **policy**, and **mapped** as local variables; it exports only the **single final OpaqueTokenIntrospector bean**. This reduces the risk of Spring picking the wrong bean due to multiple candidates.

### 14.4. Explicit introspector selection is possible

In Spring versions with the appropriate DSL, you can pass the bean in the opaque token configuration if you want to specify the implementation explicitly. Check the API version and avoid creating circular bean dependencies.

### 14.5. Do not put secrets in docs/source

~~~yaml
# Giá trị minh họa, không phải credential thật.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.vn/oauth2/introspect
          client-id: orders-rs
          client-secret: REPLACE_WITH_SECRET_REFERENCE
~~~

If using a custom bean, choose one clear config source instead of having two mechanisms configuring different endpoints/credentials simultaneously. Credentials should be loaded securely and rotated per policy.

### 14.6. CSRF/CORS and scope

The configuration above illustrates opaque token and HTTP scope guards; production needs to evaluate **CSRF for cookies/sessions**, CORS for browser preflight, remaining route methods, and domain ownership. Do not disable all protection layers just to make an example run.

## 15. Verifying bean wiring and the actual validation path

A custom introspector with correct code that is **not invoked** still does not protect the system.

### 15.1. Common configuration mistakes

- Another OpaqueTokenIntrospector is registered later by auto-config.
- Wrong **@Primary**, qualifier, or bean name selected.
- A SecurityFilterChain matching /orders/** does not use opaque introspection.
- Public API path bypasses the gateway/resource-server filter.
- An environment uses JWT configuration or a mock profile instead of the opaque pipeline.
- AOP/method security is not enabled even though the endpoint assumes it protects permissions.

### 15.2. Verification technique without exposing credentials

You can record a **policy_wrapper_invoked** event metric or use a test double to verify invocation. **There is no need to log the raw token** to prove the wrapper was called.

### 15.3. Test configuration drift

Test that a request with AS active=true but **aud=payments-api** must be rejected by orders-api. If it gets through, either the wrapper is not being used or the policy is not being enforced.

### 15.4. Do not use a production fallback

A test profile declaring a bean:

~~~java
@Bean
OpaqueTokenIntrospector testOnlyIntrospector() {
    return token -> fakeAuthenticatedPrincipal();
}
~~~

must only be used in an isolated test context. Do not deploy that same bean in production when the AS is unavailable.

## 16. Failure taxonomy: delegate exceptions vs. policy exceptions

A decorator needs to preserve **error semantics** so an invalid token is not confused with an AS outage.

| Scenario | Where detected | What the wrapper should do |
|---|---|---|
| Token does not exist | AS/delegate | Propagate invalid token |
| AS active=false | AS/delegate | Do not return principal |
| Token expired per AS | AS/delegate | Do not return principal |
| Wrong aud for orders-api | Policy wrapper | Reject token per RS policy |
| Missing exp when RS requires it | Policy wrapper | Reject |
| Route-required scope missing | HTTP/method authorization | 403 or policy equivalent |
| Order does not belong to user | Domain authorization | Deny object |
| AS timeout/5xx | Delegate/HTTP layer | Propagate unavailable; fail closed |
| RS caller credential rejected by AS | Delegate/AS | Handle integration identity failure |
| TLS certificate/hostname error | HTTP transport | Do not use response |
| Malformed metadata | Delegate/mapper/policy | Do not create trusted principal |
| Invalid DPoP/mTLS proof | Sender-proof validator | Reject; do not downgrade |
| Positive cache entry past TTL | Cache layer | Do not return stale principal |

### 16.1. Do not catch-all into BadOpaqueTokenException

Wrong:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    throw new BadOpaqueTokenException("Token invalid");
}
~~~

This can turn an **AS outage** into “user token invalid”, causing wrong alerts, retries, and UX. Preserve the delegate's taxonomy; if you want to map custom errors per API contract, use a tested exception strategy without swallowing the cause.

### 16.2. Never fail open

Especially dangerous:

~~~java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "fallback",
        Map.of("sub", "fallback"),
        List.of(new SimpleGrantedAuthority("ROLE_USER")));
}
~~~

If the AS fails or a token is forged, an attacker still receives an authenticated principal. Do not use in production.

### 16.3. 401, 403, and 503 are three distinct situations

- **401 invalid_token:** credential determined invalid by AS/policy.
- **403 insufficient_scope:** valid token, but lacks permission for the operation.
- **5xx/503 by design:** unable to verify token due to unavailable infrastructure.

**Do not assert that Spring automatically returns 503** for every introspection exception. Configure AuthenticationEntryPoint/exception mapping according to the Spring version and test it. Never let a request pass through without verification.

### 16.4. Do not echo the raw token in errors

Do not include the raw access token, Authorization header, RS Client secret, or full introspection response in exception messages, HTTP error_description, metrics labels, or log events.

## 17. Unit tests for the policy wrapper

Use a **stub delegate only in tests**. The goal is to verify that the delegate is called properly, results with valid aud/exp are accepted, invalid data is rejected, and there is no fallback principal.

### 17.1. Fake Clock and test helpers

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class AudienceExpiryOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);

    private static OAuth2AuthenticatedPrincipal principal(
            Object aud, Object exp) {

        Map<String, Object> attributes = new java.util.HashMap<>();
        attributes.put("sub", "user-42");
        if (aud != null) {
            attributes.put("aud", aud);
        }
        if (exp != null) {
            attributes.put("exp", exp);
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            attributes,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    private static AudienceExpiryOpaqueTokenIntrospector wrap(
            OpaqueTokenIntrospector delegate) {
        return new AudienceExpiryOpaqueTokenIntrospector(
            delegate, "orders-api", CLOCK);
    }

    @Test
    void acceptsValidAudienceAndExpiry() {
        OpaqueTokenIntrospector delegate = token ->
            principal(List.of("orders-api"),
                Instant.parse("2030-01-01T00:05:00Z"));

        OAuth2AuthenticatedPrincipal result =
            wrap(delegate).introspect("TEST_ONLY_TOKEN");

        assertEquals("user-42", result.getName());
        assertTrue(result.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority())));
    }

    @Test
    void rejectsOtherAudience() {
        OpaqueTokenIntrospector delegate = token ->
            principal(List.of("payments-api"),
                Instant.parse("2030-01-01T00:05:00Z"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_ONLY_TOKEN"));
    }

    @Test
    void rejectsAtExpirationBoundary() {
        OpaqueTokenIntrospector delegate = token ->
            principal("orders-api",
                Instant.parse("2030-01-01T00:00:00Z"));

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_ONLY_TOKEN"));
    }

    @Test
    void propagatesDelegateFailure() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("inactive");
        };

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_INVALID_TOKEN"));
    }
}
~~~

### 17.2. Why unit tests are not enough

A stub delegate can return a valid principal for **any token string**; in this test that is intentional to isolate policy. Unit tests **do not prove** AS connectivity, caller authentication, TLS, or active=false behavior.

### 17.3. Test that the delegate is called only once

~~~java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

OpaqueTokenIntrospector delegate = token -> {
    calls.incrementAndGet();
    return principal("orders-api",
        Instant.parse("2030-01-01T00:05:00Z"));
};

wrap(delegate).introspect("TEST_TOKEN");

assertEquals(1, calls.get());
~~~

The example fits inside the test class in section 17.1. If the decorator calls the delegate multiple times, latency and AS load can multiply; dedicated tests are needed with multiple decorators.

### 17.4. Test original principal preserved

Because the wrapper in section 12 only validates, the result should be the exact **verified principal** returned by the delegate. Test with **assertSame(original, result)** to catch accidental changes to name, claims, or authorities.

### 17.5. Test missing/wrong claim types

~~~text
aud=null -> reject
aud=123 -> reject
aud=["payments-api"] -> reject
aud=["orders-api"] -> allow if exp valid
exp=null -> reject
exp="2030-01-01" -> reject under strict schema
exp=now -> reject
exp before now -> reject
exp Long unix-seconds in future -> allow
exp extreme/out-of-range -> reject
~~~

## 18. Unit tests for the authority mapper

The **OrdersPermissionMappingIntrospector** class in section 13 only adds permissions from exact SCOPE_ authorities.

### 18.1. Read does not become write

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

OAuth2AuthenticatedPrincipal mapped =
    new OrdersPermissionMappingIntrospector(delegate)
        .introspect("TEST_TOKEN");

assertTrue(mapped.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_VIEW".equals(a.getAuthority())));

assertFalse(mapped.getAuthorities().stream()
    .anyMatch(a -> "PERM_ORDER_CREATE".equals(a.getAuthority())));
~~~

This snippet is a sample inside a JUnit test and needs appropriate imports. The test does not directly cover aud/exp because the mapper is **wrapped outside** the policy wrapper in production composition.

### 18.2. Unknown scope does not create a custom permission

~~~java
OpaqueTokenIntrospector delegate = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42"),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_orders:super-admin")));

OAuth2AuthenticatedPrincipal mapped =
    new OrdersPermissionMappingIntrospector(delegate)
        .introspect("TEST_TOKEN");

assertFalse(mapped.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().startsWith("PERM_")));
~~~

**Note:** the example mapper still keeps the original SCOPE_orders:super-admin. Do not use wildcard or prefix matchers to grant unintended permissions; if the application needs to reject unknown scopes completely, add a separate validation step.

### 18.3. Test duplicate prevention

The delegate might already return **PERM_ORDER_VIEW** from another trusted mapping layer; the wrapper should not create a duplicate authority. The **existing.add(...)** check in the section 13 example handles duplication by authority string.

### 18.4. Test privilege escalation

Add unit tests:

- Do not map SCOPE_orders:read to PERM_ORDER_CANCEL.
- Do not grant ROLE_ADMIN from subject name.
- Do not use HTTP X-Role/X-Scope to create authorities.
- Do not add permissions for scopes not in the allowlist.
- Do not alter original sub/client_id/issuer metadata when copying the principal.

## 19. MockMvc: two different testing goals

### 19.1. Test controller/authorization with opaqueToken()

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

The **Spring Security Test opaqueToken() helper** injects a synthetic principal/authentication into the test context. It **does not verify HTTP AS introspection** and **does not prove the decorator is actually used by Spring**.

### 19.2. Test missing permissions

~~~java
mvc.perform(get("/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile:read"))))
    .andExpect(status().isForbidden());
~~~

If it returns 200 when the route should require orders:read, check the SecurityFilterChain matcher and method security. If domain fixtures disallow the operation, 403 may occur because of an ownership rule rather than just scope; tests must isolate the cause.

### 19.3. Test the real filter path

Send a raw Authorization header:

~~~java
mvc.perform(get("/test/me")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer TEST_ONLY_OPAQUE_TOKEN"))
    .andExpect(status().isOk());
~~~

In the test context, wire the real Spring Security filters and **mock the OpaqueTokenIntrospector bean** to return a verified-like principal for the synthetic token. Verify that the wrapper bean is called and the token is passed unmodified.

This is a **filter integration test**, not yet testing AS HTTP; the AS integration layer is needed separately.

### 19.4. When real production code needs testing

You can use a TestConfiguration that instantiates **AudienceExpiryOpaqueTokenIntrospector(delegateTest, audience, fixedClock)** instead of mocking the wrapper directly. This tests the wrapper/bean composition inside the filter chain, not just controller code.

### 19.5. Do not put test beans into production

A fake introspector returning ROLE_ADMIN unconditionally must only exist in the test profile. Do not rely on “developers will remember to turn off the mock” as the sole security barrier; have config/tests ensuring the production application never instantiates this bean.

## 20. Integration tests with the HTTP introspection endpoint

After unit tests and MockMvc, test **SpringOpaqueTokenIntrospector** calling a real AS or a controlled mock HTTP server.

### 20.1. Test active=true response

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

In long-lived tests, do not use a fixed exp if it could end up in the past relative to the run date; use a test Clock or compute a relative exp.

### 20.2. Test active=false response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Expectation: the delegate rejects, the wrapper creates no principal, and the Resource API does not process the request as authenticated.

### 20.3. Mandatory test cases

1. AS returns active=true + valid aud/exp.
2. AS returns active=false.
3. AS returns 401/403 with wrong **RS introspection caller credential**.
4. AS returns 500/timeout.
5. AS TLS trust/hostname error.
6. AS response missing active or malformed JSON.
7. AS response without aud/exp when RS requires them.
8. AS response aud=payments-api.
9. AS response exp already in the past.
10. Token revoked before exp.
11. Token belongs to a class other than access token per contract.
12. Scope mappings grant only corresponding authorities.
13. Positive cache has proper TTL (if enabled).
14. Sender constraint proof is not bypassed (if token profile applies).
15. Logs/traces contain no raw access token or RS Client secret.

### 20.4. AS stub must have negative fixtures

If the stub always returns active=true, integration tests will not catch inactive/revoked paths. Each status/error branch needs its own fixture and must assert **no authenticated principal**.

### 20.5. Classify integration errors

A 401 from the **AS introspection endpoint** for a bad RS caller is an RS/AS integration credential error, distinct from a 401 **returned by the RS to the Client** because the end-user access token is invalid. Instrument separate metrics to avoid false token-expiration alerts.

## 21. Caching wrapper: cache placement is critical

In opaque token validation, introspection is typically a network call. Wrapping a cache can improve performance, but **revocation lag, expiration, and policy changes** must be controlled.

### 21.1. Three ways to arrange the wrappers

**A. Cache the result already checked by RS policy:**

~~~text
Cache(
  AudienceExpiryPolicy(
    StandardIntrospector
  )
)
~~~

The cache holds the principal that already passed policy. Fast on cache hit, but policy changes can allow cached principals from an old policy to keep being used until invalidation. **Cache key or namespace must bind policy version**, with short TTL and eviction on rule changes.

**B. Cache the standard AS result, recheck RS policy on every request:**

~~~text
AudienceExpiryPolicy(
  Cache(
    StandardIntrospector
  )
)
~~~

The policy layer re-runs on a cache hit and can apply new audience/exp rules. However, **AS active state can still be stale**, and the cache needs appropriate tenant/issuer/caller scoping.

**C. Cache after authority mapping:**

~~~text
Cache(
  PermissionMapping(
    AudienceExpiryPolicy(
      StandardIntrospector
    )
  )
)
~~~

The cache holds PERM_ authorities from an old policy. Requires invalidation on mapping version/role changes.

There is no single approach for every system; the goal is **not extending token life** or applying outdated policies beyond the acceptable budget.

### 21.2. TTL must not exceed exp

An illustrative formula:

~~~text
remaining = token_exp - now
ttl = max(0, min(max_positive_ttl, remaining - safety_margin))
~~~

If the AS does not return exp, do not let the cache live indefinitely. TTL/refresh policy must be agreed upon by the AS and RS.

### 21.3. Cache keys must protect credentials

Do not use:

~~~text
redis-key = "Bearer:" + rawAccessToken
~~~

You can use:

~~~text
HMAC-SHA256(cache_secret, raw_access_token)
 + trusted_issuer_id
 + resource_audience
 + introspection_caller_context
 + policy_version
~~~

Join with unambiguous encoding. Do not put the raw token, token prefix, or HMAC key into logs.

### 21.4. Cached info must bind to the right trust context

If a token was introspected at orders-api, do not reuse that verified metadata at payments-api. The AS may authorize introspection per caller/resource; the cache key must reflect this.

### 21.5. An active=true cache is a point-in-time snapshot

~~~text
t0  AS active=true, RS cache result.
t1  AS revoke token.
t2  Cache hit có thể vẫn cho phép trong TTL.
t3  TTL hết -> AS active=false -> reject.
~~~

The time from revocation to rejection is **revocation lag**, which must be measured and accepted per the risk budget. Sensitive APIs may need very short TTLs or an invalidation/recheck mechanism.

### 21.6. Do not use stale cache to fail open

If the AS loses connectivity:

- There is a **verified cache entry still within TTL per policy**: use it if allowed by design.
- Entry past TTL: do not extend it on your own.
- No entry: reject/unable to verify; do not create a new principal.
- AS timeout is not equivalent to an inactive token; error classification must remain separate.

### 21.7. Do not cache by sub

Two tokens for the same user can have different scopes, audiences, and expirations. Caching by subject will cause permissions from Token A to bleed into Token B. Cache by **token fingerprint and context**, never using subject as a proxy for the token.

## 22. Sender-constrained access tokens: DPoP and mTLS are not just claims

A wrapper reading **cnf** metadata from the AS can tell which key/certificate the token was bound to. However, **reading metadata in the principal does not prove the current Client possesses the private key**.

### 22.1. DPoP-bound opaque token

A Client may present:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <DPOP_BOUND_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The introspection response may contain:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), the resource endpoint needs a **DPoP validation component** to check:

1. DPoP proof signature and algorithm.
2. Public key/JWK thumbprint matches verified **cnf.jkt**.
3. **htm** matches HTTP method.
4. **htu** matches appropriate URI after trusted proxy handling.
5. **ath** binds the proof to the exact raw access token.
6. **iat**, **jti**, nonce, and replay policy.
7. Audience, expiration, scopes, and domain authorization.

**Do not assert that `.oauth2ResourceServer(...opaqueToken(...))` supports full DPoP by default**; a Bearer opaque Resource Server path requires appropriate components to handle the scheme/proof.

### 22.2. mTLS-bound access token

The AS may return:

~~~json
{
  "active": true,
  "cnf": {
    "x5t#S256": "<CERTIFICATE_THUMBPRINT>"
  }
}
~~~

The RS must verify the Client certificate presented on a trusted TLS connection and compare the thumbprint. Merely reading the cnf.x5t#S256 field from the principal is not enough.

### 22.3. Do not downgrade

If a token was issued by the AS with a sender constraint but the request is missing or has an invalid proof, it must not be treated as a normal Bearer access token to continue authentication. A decorator checking aud/exp cannot replace that requirement.

### 22.4. Caching and per-request proof

The introspection cache can remember token metadata, but **DPoP proof and replay jti** still need to be verified/recorded per request. The two caches have separate purposes and freshness requirements.

### 22.5. Gateway offloading

If a Gateway checks DPoP/mTLS on behalf of the backend, ensure the Gateway–RS channel is authenticated, the backend has no public bypass, untrusted identity headers are stripped/overwritten, and actor/scope/aud context is transmitted with appropriate integrity.

## 23. Observability wrapper: measuring errors without logging tokens

A decorator is a convenient place to measure latency and classify errors, yet it is also the place **most likely to leak credentials** because the introspect(String token) parameter is a raw secret.

### 23.1. Wrong logging

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    log.info("About to introspect token={}", token);
    return delegate.introspect(token);
}
~~~

Do not log the token value, prefix/suffix, Authorization header, or request body containing the token into debug/trace logs.

### 23.2. Safe structured event

~~~json
{
  "event": "opaque_introspection_validation",
  "service": "orders-api",
  "request_id": "req-22a1",
  "trusted_as_id": "primary-as",
  "policy_version": "orders-token-v3",
  "result": "wrong_audience",
  "duration_ms": 23,
  "cache_hit": false
}
~~~

The example uses only permitted metadata. Do not add user ID/client_id without a legitimate privacy/audit reason.

### 23.3. What to measure?

| Metric | Meaning |
|---|---|
| introspection_requests_total | Number of times the delegate calls the AS |
| introspection_latency | Verification path latency |
| introspection_outcome | active/invalid/upstream error by enum |
| audience_validation_failure | Number of tokens with wrong aud |
| expiration_policy_failure | exp missing/expired/invalid schema |
| authority_mapping_unknown_scope | Scope without a custom permission |
| cache_positive_hit_ratio | Positive cache effectiveness |
| cache_stale_rejection_total | Cache entry rejected due to exp/policy |
| as_timeout_total | AS availability |
| authz_denied_scope_total | HTTP/method permission failures |

Keep metric label cardinality low. Do not use raw token, HMAC secret, full JWT proof, sub, or URL containing a token as a label.

### 23.4. When correlation across multiple errors is needed

Prefer a token-independent request ID/trace ID. If grouping events by a token during an incident is truly necessary, consider an internally generated HMAC fingerprint with access control, TTL, and deletion rules; do not use a raw token or unsalted hash as a public ID.

### 23.5. Can a metrics decorator be added?

Yes, but exceptions must be classified safely. Pseudocode example:

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    long start = clock.monotonicNanos(); // PSEUDOCODE: abstraction app
    try {
        OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);
        metrics.increment("verified");
        return principal;
    } catch (BadOpaqueTokenException invalid) {
        metrics.increment("invalid_token");
        throw invalid;
    } catch (RuntimeException unavailableOrOther) {
        metrics.increment("upstream_or_internal_error");
        throw unavailableOrOther;
    } finally {
        metrics.recordLatency(clock.monotonicNanos() - start);
    }
}
~~~

**This is pseudocode**, not a real Java Clock API; Java **Clock** does not have monotonicNanos(). In production you can use **System.nanoTime()** for duration measurement and a standard metrics abstraction. Do not log exception messages if the message might contain raw headers/body; sanitize the source.

### 23.6. Control peripheral logging sources

- Spring HTTP client wire logs.
- Reverse proxy/WAF request capture.
- Distributed tracing URL/headers/baggage.
- APM automatic request body capture.
- Exception reporters with request snapshots.
- CI test logs, screenshots, HAR support bundles.
- Redis/cache observability and database slow query logs.

**Not logging in the decorator does not mean all underlying systems are not logging the token.**

## 24. Case study 1: orders-api needs to check audience

### 24.1. Context

~~~text
AS: auth.example.vn
RS: orders-api
Token: opaque Bearer
Standard introspector: SpringOpaqueTokenIntrospector
Extra rule: aud includes orders-api
Required metadata: exp
Scope: orders:read / orders:write
Domain: tenant + ownership
~~~

### 24.2. Access token for the right resource

Client sends Bearer AT; AS returns:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

In a context where **Clock.now < exp**, the delegate creates the principal; the aud/exp decorator passes; mapping can add PERM_ORDER_VIEW. GET /orders/123 must still check that the order belongs to the subject/tenant.

### 24.3. Token for the wrong resource

The AS may still return active=true for a token with:

~~~json
{
  "active": true,
  "scope": "payments:read",
  "aud": ["payments-api"],
  "exp": 1893489300
}
~~~

The decorator **rejects** it and does not map orders-api permissions even though the token is active. This rejection should have an integration test; if the request still reaches the controller, check bean wiring.

### 24.4. Missing exp

Because the orders-api contract requires exp, the wrapper rejects it. Do not assign exp +24h on your own to “stay compatible” with the AS response; fix the AS contract or policy formally.

### 24.5. Sufficient scope but wrong order

An orders:read token for user-42 cannot read an order belonging to tenant-b if the user does not have permission. The decorator does not replace domain authorization.

### 24.6. Lesson

**Wrapping the standard introspector** helps add a critical policy without rewriting HTTP introspection. However, resource-level authorization still resides at the service/data boundary.

## 25. Case study 2: AS outage and dangerous fallback

### 25.1. Scenario

Orders-api is running normally; the AS introspection endpoint suddenly times out.

~~~text
Client -> Bearer token -> Policy wrapper
   -> Standard introspector -> AS timeout
~~~

### 25.2. Wrong fix

A developer writes:

~~~java
catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "offline-user",
        Map.of("sub", "offline-user"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
}
~~~

When the AS loses connectivity, **an attacker's random token** can become an authenticated principal. This is a **fail-open authentication bypass**.

### 25.3. Safe behavior

- Propagate the unavailable exception; do not return a fake principal.
- If a verified cache entry within TTL exists and is permitted by policy, it may be used.
- If the cache is past TTL or no entry exists, fail closed.
- Classify **AS timeout** metrics/alerts separately from **invalid token**.
- Do not echo the raw token in error responses.
- Restore AS HA or reduce load via bounded cache/single-flight, without skipping authentication.

### 25.4. Do not default every error to 401

An unresponsive AS does not prove the access token is inactive. HTTP error mapping may be 5xx/503 per product design; Spring Security default exceptions may handle things differently depending on version. Regardless of the status code returned, the request **must not be served as authenticated** without verified state.

### 25.5. Required test

An AS timeout integration test must confirm **the controller/domain operation is not called** and **no new trusted Authentication exists**. A fake clock/cache can be used to test the still-valid verified cache branch.

## 26. Case study 3: changing mapping policy while cache still exists

### 26.1. Problem

Version v1:

~~~text
SCOPE_orders:write -> PERM_ORDER_CREATE
SCOPE_orders:write -> PERM_ORDER_CANCEL
~~~

After a security review, v2 removes the cancel permission:

~~~text
SCOPE_orders:write -> PERM_ORDER_CREATE
SCOPE_orders:cancel -> PERM_ORDER_CANCEL
~~~

If the RS caches the principal already mapped from v1:

~~~text
Token T1 -> Cached authorities include PERM_ORDER_CANCEL
~~~

then the user can continue enjoying cancel permission until the cache is invalidated, even though the new code already applies v2 mapping.

### 26.2. Prevention

- Namespace the cache by **mapping policy version**.
- Invalidate cached principals when policy changes.
- Do not store authorities permanently by subject.
- Bound TTL by exp and revocation budget.
- Have a deployment test to ensure v1 cache does not carry over to v2.
- If needed, cache verified AS metadata and **re-map on every request** with v2.

### 26.3. Sensitive permissions

For bulk data exports, impersonation, or record deletion, a fresh permission service/revalidation may be required right before the side effect, rather than relying solely on the token cache. The decision depends on the threat model and latency budget.

### 26.4. Lesson

A decorator can be correct at the time of writing yet become **wrong due to cache and policy lifecycle**. You must test the **freshness of decisions**, not just scope mapping logic.

## 27. Case study 4: client_credentials treated as end-user

### 27.1. Introspection response

~~~json
{
  "active": true,
  "client_id": "warehouse-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

A client_credentials token may not carry an end-user **sub**; or sub represents a workload per the AS profile.

### 27.2. Design flaw

A user-only decorator requires sub yet is applied globally to all workload tokens; it causes false rejects. Conversely, an API requiring user delegation accepts a Client-only token as a user because getName() always exists.

### 27.3. Appropriate design

- Determine the subject/grant types guaranteed by the AS.
- Use separate security policies/endpoints/profiles for user tokens and workload tokens if needed.
- Do not infer an end-user from client_id.
- If an API requires a delegated user, require trusted user-subject metadata.
- Do not grant ROLE_ADMIN to a workload just because client_id contains the string “internal”.

### 27.4. Lesson

A decorator checking “required subject” must be a **per-API policy**, not a universal OAuth 2.0 rule.

## 28. Anti-patterns when wrapping the standard introspector

| Anti-pattern | Risk | Correct approach |
|---|---|---|
| Not calling delegate | Accepts forged tokens | Delegate authoritative verification |
| Catch-all then return principal | Fail-open authentication | Propagate failures |
| Catch timeout then treat as active=false | Wrong error classification | Preserve unavailable error |
| Calling delegate twice per request | Increases latency/AS load | One authoritative call |
| Trusting token length/prefix | Forged tokens accepted | AS status |
| Reading unverified JWT payload | Claim spoofing | Verify before use |
| Reading X-Audience from Client | Cross-resource reuse | Trusted aud claim/AS policy |
| Skipping token class check | Refresh token confusion | AS–RS access token contract |
| Reading role from HTTP X-Role | Privilege escalation | Trusted role policy |
| Mapping SCOPE_orders:read to admin | Overprivilege | Exact allowlist |
| Mapping scope by substring | Wrong permissions from similar names | Exact match |
| Missing exp then +24h | Unfounded token extension | Strict contract/fail closed |
| Wrong aud still returns principal | Cross-resource replay | Audience check |
| Caching by sub | Another token's permissions reused | Token fingerprint/context key |
| Cache without policy version | Old permissions after deploy | Invalidate/version |
| Cache exceeding token exp | Expired tokens still usable | TTL bounded by exp |
| Extending stale cache on AS outage | Fail open via cache | Bounded TTL, no blind extension |
| Logging raw token for debugging | Credential leakage | Safe event schema |
| Logging all principal attributes | Exposure of PII/claims | Allowlist diagnostics |
| Multiple beans picking wrong one | Policy wrapper does not run | Test actual Spring bean wiring |
| Multiple unreviewed FilterChains | Protected route bypass | Explicit matchers/tests |
| DPoP token accepted as Bearer | Bypasses sender binding | Proof validation/no downgrade |
| Testing only opaqueToken() mock | Wrapper/AS untested | Unit + HTTP integration |
| Using blocking introspector in WebFlux | Blocks reactive event loop | Reactive counterpart |
| Using one wrapper for every grant | Wrong user/workload policy | Token profile separation |

### 28.1. “Custom” does not mean arbitrarily granting permissions

A custom introspector can add verified metadata/policy, but must not invent an authorization system without a trusted source.

### 28.2. Distinguish authentication vs. authorization bugs

If a custom introspector accepts any token, that is an **authentication bypass**. If a token is valid but orders:read is mapped to ROLE_ADMIN, that is **authorization privilege escalation**. Both must be blocked; test at the right layer.

## 29. Decorator and Resource Server test matrix

| Scenario | Expectation |
|---|---|
| Delegate returns valid principal | Wrapper continues policy checks |
| Delegate throws invalid_token | Wrapper does not return principal |
| Delegate AS timeout | Fail closed, preserve error classification |
| AS active=false | No trusted principal |
| Token does not exist | Reject |
| Token expired at AS | Reject |
| Wrong access-token class | Rejected by AS/RS contract |
| token_type_hint=access_token but actually refresh token | Not fooled |
| Valid aud as String | Pass if exp valid |
| Valid aud in Collection | Pass if exp valid |
| Aud as Number | Reject |
| Missing aud | Reject when required |
| Aud payments-api on orders-api | Reject |
| exp Instant in future | Pass if other checks pass |
| exp Long seconds in future | Pass per mapper schema |
| exp Integer seconds in future | Pass if value valid |
| exp as String | Reject under strict policy |
| Missing exp | Reject when required |
| exp=now | Reject |
| exp before now | Reject |
| exp too large causing DateTimeException | Reject |
| Wrapper calls delegate multiple times | Caught by test |
| Wrapper accidentally changes principal name | Caught by test |
| Standard scope orders:read | Has SCOPE_orders:read |
| Approved mapper for read scope | Has PERM_ORDER_VIEW |
| Mapper on read scope | Does not have PERM_ORDER_CANCEL |
| Unknown scope | Creates no new PERM_ |
| Different scope casing | Not mis-mapped |
| Existing PERM_ | Not duplicated |
| HTTP GET /orders | Requires orders:read |
| HTTP POST /orders | Requires orders:write |
| Valid scope token for different tenant order | Domain deny |
| Client-only token on user-only endpoint | Reject per profile |
| AS introspection caller 401/403 | Not treated as expired end-user token |
| AS malformed JSON | Do not create principal |
| TLS hostname/certificate error | Do not trust AS response |
| Raw token in logs | Security test fails |
| Client secret in logs | Security test fails |
| Cache exceeds exp | Reject |
| AS revokes token mid-TTL | Stale window within budget |
| v1 cache authority under v2 policy | Invalidate/version |
| Cache by sub across two tokens | Not reused |
| Multi-AS same sub | Do not unify identity |
| Multi-AS same scope name | Check issuer policy |
| DPoP missing proof | Reject, no Bearer fallback |
| DPoP jti replay | Reject per proof policy |
| mTLS-bound token wrong cert | Reject |
| MockMvc opaqueToken() | Tests only simulated principal/authz |
| MockMvc raw Authorization header | Filter/bean integration |
| HTTP AS stub active=false | Integration reject |
| HTTP AS stub timeout | No authenticated fallthrough |
| Production SecurityFilterChain uses wrapper | Runtime/integration verify |
| WebFlux uses blocking delegate | Config/test catches |
| Gateway strips Authorization | Missing token, no principal granted |

### 29.1. Three testing layers needed

~~~text
UNIT:
  Decorator policy, claim schema,
  exception propagation, exact scope mapping,
  Clock boundaries, one-call delegate.

SPRING INTEGRATION:
  Bean wiring, real SecurityFilterChain,
  raw Authorization header, authorities,
  route/method/domain authorization.

AS / INFRA INTEGRATION:
  HTTP introspection active=false,
  caller auth, TLS, timeout, revocation,
  caching, Gateway, sender proof.
~~~

### 29.2. Tests should not use production tokens

Use synthetic **TEST_ONLY** tokens or low-privilege staging AS tokens; do not store live secrets in fixtures, CI logs, screenshots, or support tickets.

## 30. Debugging procedure when the wrapper “doesn't run”

If a token with the wrong aud still enters the API or error handling does not behave as expected:

1. Determine whether the request reached the right Resource Server.
2. Determine whether the Bearer Authorization header remained intact after the Gateway.
3. Verify the right **SecurityFilterChain** matched the route.
4. Verify which OpaqueTokenIntrospector bean is actually being used.
5. Verify wrapper outer/inner order in bean composition.
6. Verify whether AS HTTP introspection was called.
7. Verify the expected audience in configuration.
8. Verify the actual schema of **aud** and **exp** after Spring claim conversion.
9. Verify whether a cache returned a stale principal.
10. Verify whether errors were mis-mapped by an ExceptionHandler/EntryPoint.
11. Verify HTTP/method/domain rules if the token is valid but the request lacks permission.
12. Check the logging sanitizer so credentials are not leaked while debugging.

### 30.1. Observe via test instrumentation

No need to print the token. Use a Mock to verify the introspector was called, a metrics counter, or test responses with a wrong aud to prove policy enforcement.

### 30.2. Bean confusion with multiple introspectors

For example, in a test configuration with:

~~~text
opaqueTokenIntrospector = SpringOpaqueTokenIntrospector
policyWrappedIntrospector = AudienceExpiryOpaqueTokenIntrospector
~~~

If Spring selects the standard bean instead of the wrapper, the audience policy is bypassed. It is better to export **one final bean**, or select explicitly/via qualifier and test the context.

### 30.3. Public route mix-up

A SecurityFilterChain whose matcher only protects /api/**, while /orders/** is permitAll in another chain, will prevent the introspector from being called. Verify exact requestMatcher priority/ordering.

### 30.4. Relationship with @PreAuthorize

Even when the wrapper runs, @PreAuthorize only takes effect if method security is enabled/configured properly. Do not treat a missing 403 as an introspector bug if the cause lies in authorization setup.

## 31. Secure design and implementation checklist

### 31.1. Delegate/AS verification

- [ ] Trusted standard introspector used as delegate.
- [ ] Delegate performs authoritative validation/AS introspection.
- [ ] AS URI comes from trusted configuration, not from the request.
- [ ] Introspection uses HTTPS and endpoint authentication.
- [ ] RS caller credential stored securely, least-privileged, and rotated.
- [ ] Token class must be access token per AS–RS contract.
- [ ] Do not create principal when AS active=false.
- [ ] Do not catch exceptions to grant a fallback principal.
- [ ] AS timeout classified differently from invalid token.
- [ ] Timeouts, concurrency limits, and AS dependency monitoring in place.

### 31.2. Custom policy decorator

- [ ] Delegate called before reading verified claims.
- [ ] Single-call test exists for delegate.
- [ ] Required audience configured statically and verified.
- [ ] Check aud String/Collection per schema.
- [ ] Missing aud rejected if policy requires it.
- [ ] Expiration uses a testable Clock.
- [ ] Missing/invalid exp is not “granted extra time”.
- [ ] Token subject/grant profile clear for user/client_credentials.
- [ ] Scope/role mapping uses exact allowlist.
- [ ] Do not use HTTP X-Role/X-Scope to grant authorities.
- [ ] Principal name/attributes/authorities kept consistent.
- [ ] Domain ownership/tenant checks still enforced.
- [ ] DPoP/mTLS sender proof not bypassed.

### 31.3. Bean wiring and filter chain

- [ ] Export only the final OpaqueTokenIntrospector bean when appropriate.
- [ ] Resource Server actually selects the custom wrapper.
- [ ] SecurityFilterChain protects the right routes/methods.
- [ ] No test-only bypass configuration in production.
- [ ] Test JWT vs. opaque mode per AS contract.
- [ ] CORS/CSRF configured according to actual browser/token transport.
- [ ] Servlet/WebFlux uses the right introspector type.
- [ ] Test both raw Authorization path and principal test helper.

### 31.4. Cache and operations

- [ ] Positive cache TTL does not exceed token exp.
- [ ] Cache is not blindly extended during an AS outage.
- [ ] Cache key avoids raw token and includes issuer/audience/policy context.
- [ ] Clear revocation-lag budget exists.
- [ ] Invalidation exists when mapping/roles change.
- [ ] Do not cache authorities by sub alone.
- [ ] Sender proof/replay validation applied per request.
- [ ] Do not log token/Client secret/full principal.
- [ ] Tests exist for AS invalid/timeout/TLS/revocation.
- [ ] Alerts exist by failure category.
- [ ] Rollout/rollback plan exists for policy versions.
- [ ] Cross-check Javadoc against actual BOM/dependency versions.

## 32. Practical exercises

### Exercise 1 — Add Client ID check

Suppose orders-api only accepts opaque tokens from two authorized OAuth Clients. Write a policy decorator to:

1. Call delegate.
2. Read **client_id** from verified attributes.
3. Check an exact allowlist per the AS–RS contract.
4. Check aud/exp.
5. Do not automatically create ROLE_ADMIN from client_id.
6. Test valid, wrong, missing, wrong-type Client ID, and AS timeout.

**Hint:** Client ID is a selector in policy; the allowed Client list and scopes must still be verified. Do not treat Client ID as user identity or a source of new scopes.

### Exercise 2 — Compare cache placement

Draw two decorator chains:

~~~text
Cache(Policy(Standard))
Policy(Cache(Standard))
~~~

Answer: when the audience policy changes mid-cache lifetime, which approach automatically rechecks policy on a cache hit? Which approach needs to invalidate all cached final principals? Do both still have revocation lag?

**Expected conclusion:** The second approach re-runs policy if the cache sits inside the policy decorator. Both can still use stale AS active state up to the cache TTL and must manage context/invalidations.

### Exercise 3 — Find the security bug

~~~java
@Override
public OAuth2AuthenticatedPrincipal introspect(String token) {
    try {
        return delegate.introspect(token);
    } catch (Exception error) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "fallback-user",
            Map.of("sub", "fallback-user"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }
}
~~~

Question: how can an attacker exploit this during an AS outage? Can it be fixed simply by throwing InvalidToken for every exception?

**Expected conclusion:** The code **fails open** and accepts unverified tokens. It must propagate failures without creating a principal; at the same time, distinguish invalid token from infrastructure unavailable for proper handling.

### Exercise 4 — Policy v2 and cache

Mapping v1 grants PERM_ORDER_CANCEL from orders:write; policy v2 grants it only from orders:cancel. Write a test ensuring v1 cache does not leave a write-scope token with cancel permission after v2 rollout.

**Hint:** Attach the version to the cache namespace, invalidate old entries, and test behavior with a fixed Clock.

### Exercise 5 — Machine vs. user subjects

For a Client-only token without an end-user sub, should **SubjectRequiredIntrospector** be applied to the batch sync route? What if another API requires a delegated user?

**Expected conclusion:** Separate token profiles by API; machine-to-machine has Client/workload policy, while user-only has trusted subject/grant requirements. Do not use one rule for every token.

## 33. Self-check questions

1. How does “wrapping the standard introspector” differ from rewriting HTTP introspection?
2. Which interface do both wrapper and delegate implement?
3. What is the return type of introspect(String token)?
4. Why must the delegate be called before reading verified attributes?
5. Does active=true guarantee the token is intended for every Resource Server?
6. How does a token's aud differ from sub and client_id?
7. Does RFC 7662 require the AS to always return aud/exp?
8. How should missing aud/exp be handled if RS policy requires them?
9. Why can exp in Spring be either Instant or epoch seconds?
10. Why inject Clock into the decorator?
11. Should checking now=exp pass or reject according to the lesson's pattern?
12. Does token_type_hint prove the credential is an access token?
13. What does SpringOpaqueTokenIntrospector provide?
14. Which responsibilities should the wrapper class not take on?
15. To add PERM_ORDER_VIEW from orders:read, how should it be mapped?
16. What is the risk of mapping scopes with startsWith/contains?
17. Why can keeping original authorities be dangerous when the delegate is untrusted?
18. Should ROLE_ADMIN be granted based on the principal name?
19. When creating Spring beans, why avoid multiple candidate introspectors?
20. If the wrapper bean does not run, which boundaries need checking?
21. How do AS timeout and active=false differ?
22. Why is catching all exceptions and returning DefaultOAuth2AuthenticatedPrincipal a bypass?
23. How does an AS introspection caller credential differ from an access token?
24. Does MockMvc opaqueToken() call the real AS or decorator?
25. How do you test a raw Authorization header going through the filter?
26. What do tests for AS active=false, TLS errors, and caller 401/403 help uncover?
27. How does Cache(Policy(Standard)) differ from Policy(Cache(Standard))?
28. Why must positive cache TTL not exceed exp?
29. When the AS revokes a token, does a cached principal update automatically?
30. What is the risk of keying a cache by sub instead of token?
31. Why does mapping policy version need to be in the cache/invalidation?
32. Which properties does a DPoP proof verify beyond active?
33. Is an mTLS-bound token verified solely by cnf.x5t#S256?
34. Why do user-only and client_credentials routes need different policies?
35. When debugging introspection, how do you measure errors without logging raw tokens?
36. Which tests belong to unit, Spring integration, and AS integration?

**Key takeaway:** When additional policy is needed for **opaque access tokens**, the safe approach in Spring Security is to **wrap the standard OpaqueTokenIntrospector with a decorator**. Let the delegate perform real AS/introspection verification, **propagate errors**, and then check audience, expiration, and required metadata before returning **OAuth2AuthenticatedPrincipal**. Map authorities only from verified scopes/claims and a trusted allowlist; do not fabricate principals when the AS fails or a token is invalid. Bean/filter chain configuration must use the right wrapper; caching must respect exp, revocation, and issuer/audience/policy version; and sender-constrained tokens must have per-request DPoP/mTLS proof validation. **A logically sound wrapper that is not invoked by Spring, or is served from a stale cache past policy, still fails to protect the API.**

## Official documentation and standards

- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection/authorities/principal flow.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): introspect(String token) contract.
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation and builder.
- [Spring Security — OAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): principal attributes/authorities.
- [Spring Security — DefaultOAuth2AuthenticatedPrincipal API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/DefaultOAuth2AuthenticatedPrincipal.html): constructor and methods.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize and authorization.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc opaqueToken().
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active/response metadata and caller authorization.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token and Client/AS/RS roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token presentation and challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream token exchange.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): key binding and replay proof.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security best current practice.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization and access control.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): handling sensitive data in logs.

**Version note:** Illustrative code follows modern Spring Security lines; builders, constructors, test annotations, and reactive APIs may change across 5.x, 6.x, and 7.x. Always check the exact Javadoc of the dependency BOM before implementing; snippets marked pseudocode are not real Java APIs. Deep content QA/module-wide standardization belongs to STEP 6 and is outside the scope of this STEP 4 article.
