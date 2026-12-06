# Decorating the Introspector

**Decorating the introspector** is a technique of wrapping an `OpaqueTokenIntrospector` object with another object of the **same interface** to add checks or metadata processing while still **delegating original token verification** to a trusted introspector. This is the **Decorator Pattern**, especially useful when building a **Spring Security OAuth 2.0 Resource Server** using **opaque access tokens**: after the Authorization Server (AS) returns an **introspection (RFC 7662)** result, the Resource Server (RS) often needs to check **audience, client policy, expiration, attributes, and authority mapping** before considering the request authenticated.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, an opaque access token does not self-contain a payload that the RS can decode like a JWT. The AS holds issuance state, scope, audience, lifetime, and revocation; the introspector checks the token via a trusted connection to the AS. **The decorator only adds the RS decision layer** — it does not replace the AS `active` check, does not fabricate a valid token, and must not lose the meaning of verification errors.

The key point is to **distinguish checking trusted post-introspection metadata from creating authentication from client-asserted data**. If a wrapper trusts `X-Audience`, `X-User-ID`, or `X-Role` sent by the caller, the system can let a token with the wrong target pass even if introspection is called properly.

> **Invariant:** `delegate.introspect(token)` must **verify the token** first; the decorator only accepts a principal from a trusted delegate, further **narrows** policy or maps authorities according to controlled rules, and then returns an `OAuth2AuthenticatedPrincipal`. An AS connection error **does not** turn into a valid token; an `active:false` token **must not** be "rescued" by creating a new principal.

## 1. Why is a decorator needed when OpaqueTokenIntrospector already exists?

Spring Security already supports an opaque Bearer Resource Server with `oauth2ResourceServer().opaqueToken()`. However, **AS introspection** and **RS authorization** have different responsibilities:

| Layer | Question | Suitable component |
| --- | --- | --- |
| **AS** | Does the token exist, is it active, unrevoked, and valid for the introspection caller? | AS token store and RFC 7662 endpoint |
| **Delegate introspector** | Is the introspection result fetched and interpreted from a trusted AS? | `SpringOpaqueTokenIntrospector` or standard implementation |
| **RS policy decorator** | Is this token meant for the **current RS**, not expired per contract, and does it have required attributes? | `OpaqueTokenIntrospector` decorator |
| **Spring Security authorization** | Which authority does the endpoint require? | `authorizeHttpRequests`, `@PreAuthorize` |
| **Domain authorization** | Is the principal allowed to read this specific order/tenant? | Service/database policy |
| **Sender constraint** | Does the current request have a PoP proof matching the key/certificate bound to the token? | DPoP/mTLS request-level validator |

A decorator is useful when there are **one or more RSs sharing the same introspection method but having different policies**. For example, `orders-api` only accepts `aud=orders-api` and a set of approved clients, while `billing-api` only accepts `aud=billing-api`. Both can use the same AS but **must not use each other's tokens**.

The decorator also allows keeping a library-tested introspection implementation instead of calling HTTP manually, parsing the response manually, and constructing `Authentication` in an error-prone way.

## 2. Interface contract: input, output, and error states

Key API shape (illustrative):

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is a **summary of the core signature** for learning; the interface in the library may have additional declarations/inheritance depending on the version.

**Input:** a raw access token string received by the Resource Server. The token is a **sensitive credential** even though it is opaque and has high entropy. Do not log it, do not put it into URL/metric labels, and do not send it to any AS specified by the caller.

**Success output:** an `OAuth2AuthenticatedPrincipal` containing attributes and `GrantedAuthority` mapped by the delegate from the **verified introspection response**, for example:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Note according to **RFC 7662**: `active` is the required field of the response; `sub`, `client_id`, `aud`, `scope`, and `exp` are **optional per the standard**. However, if the RS requires any field to make a decision, the **AS–RS contract must provide it** or the RS needs an alternative trusted source.

**Error output:** when the token is inactive/invalid or introspection cannot be performed, the introspector **throws an exception**, rather than returning a principal representing "anonymous" that the security filter interprets as authenticated.

**Distinguish two types of errors in the design:**

1. **Token rejected by policy**: inactive, wrong audience, missing required claim, or metadata fails conditions.
2. **Unable to verify**: AS timeout, TLS error, wrong introspection caller credential, malformed response, or infrastructure unavailable.

Both **must not grant access**, but the system needs to classify them properly to return 401/503 and enable appropriate operational observability.

## 3. Decorator Pattern architecture and authentication flow

```mermaid
flowchart LR
    C["Client gửi Bearer T1"] --> BF["BearerTokenAuthenticationFilter"]
    BF --> DP["Decorator: RS policy"]
    DP --> DL["Delegate: SpringOpaqueTokenIntrospector"]
    DL --> AS["Authorization Server /introspect"]
    AS --> DL
    DL --> DP
    DP --> Q{"aud/exp/attributes hợp lệ?"}
    Q -- "Không" --> X["Throw: token rejected"]
    Q -- "Có" --> PP["OAuth2AuthenticatedPrincipal"]
    PP --> A["BearerTokenAuthentication"]
    A --> SC["SecurityContext"]
    SC --> AU["Scope + object authorization"]
```

At runtime:

1. The Spring Security filter extracts **a Bearer access token** from an allowed source, usually `Authorization` over HTTPS.
2. The `AuthenticationManager`/provider invokes the **decorated introspector**.
3. The decorator calls `delegate.introspect(T1)`.
4. The delegate performs introspection against the AS, checks basic conditions, and creates the principal/authorities.
5. The decorator checks **RS-specific policy** on the principal **already authenticated by the delegate**.
6. If satisfied, the decorator returns the principal (or a copy augmented with valid metadata/authorities).
7. The framework creates `BearerTokenAuthentication`, places it into `SecurityContext`, and runs authorization.

**Never** let the decorator return a principal **before** calling the delegate just because the token "looks like a token", has a valid prefix, was seen in logs, or can be Base64-decoded. That bypasses the AS.

## 4. Invariants to protect when wrapping an introspector

A proper wrapper must preserve these invariants:

| Invariant | Expression in code | Wrong counter-example |
| --- | --- | --- |
| **AS is the source of state** | Delegate is called and exceptions are not swallowed | `catch (...) { return trustedPrincipal; }` |
| **Trusted expected audience** | `orders-api` is taken from server config | Taken from caller's `X-Audience` |
| **Do not widen scope** | Preserve/narrow verified authorities | Adding `ROLE_ADMIN` from query/header |
| **Metadata has valid schema** | Check data type, null, value set | `String.valueOf(aud).contains("orders")` |
| **Missing data = insufficient evidence** | Token is rejected if required `aud` is missing | If `aud` is null then allow |
| **Do not arbitrarily turn AS errors into invalid/active** | Distinguish token errors from network failures | Every exception returns `active:true` |
| **Do not leak token/PII** | Log outcome, correlation ID | Log raw `token` and `principal.getAttributes()` |
| **Do not replace request-level validation** | DPoP/mTLS proof checked per request | Introspection having `cnf` treated as valid proof |

**A decorator is a good place to check token-level conditions**, and should not become "the place that does all authorization". Permissions on a specific record need to be checked in the service/database, because the introspector usually **does not know** the order ID, tenant from the path, or business state.

## 5. First decorator: type-safe audience checking

Requirement: `orders-api` only accepts tokens whose audience matches `orders-api` exactly. From the AS, `aud` may appear as a **string** or a **list** depending on the profile/contract.

Implementation sample (Spring Security 6.x/7.x with corresponding interface types):

```java
package example.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceGuardingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceGuardingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate bắt buộc kiểm token trước; exceptions phải được giữ nguyên.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawAudience = principal.getAttribute("aud");
        if (!matchesAudience(rawAudience, expectedAudience)) {
            throw new BadOpaqueTokenException("Token audience is not accepted");
        }
        return principal;
    }

    private static boolean matchesAudience(Object raw, String expected) {
        if (raw instanceof String audience) {
            return expected.equals(audience);
        }
        if (raw instanceof Collection<?> audiences) {
            // Strict contract: tất cả audience members phải là string.
            if (audiences.isEmpty()) {
                return false;
            }
            for (Object item : audiences) {
                if (!(item instanceof String value) || value.isBlank()) {
                    return false;
                }
            }
            return audiences.contains(expected);
        }
        return false; // thiếu, null hoặc sai type => không chấp nhận.
    }
}
```

**Why not use `aud.contains(...)` on a String?** Because `"orders-api".contains("orders")` is true, whereas an OAuth audience is an **identifier**, not a substring. Do not use `equalsIgnoreCase` if policy defines audience as case-sensitive. Do not use `Host`/`X-Forwarded-Host` as the expected audience without proper trusted proxy configuration.

**If the AS does not return `aud`**, this is a **validation contract** error for an RS that requires an audience. Reject the request, work with the AS to provide the audience or choose a mechanism where the AS returns `active:false` for an introspection caller not in the audience; **do not fix it by removing the audience check**.

## 6. Wiring in Spring Boot: delegate and decorator bean

Example property configuration for a Spring Boot Resource Server:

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

**Do not store real client secrets in YAML or the repository.** `orders-api-introspection` is the credential **the RS uses to query the AS**, different from the `client_id` inside the token of the OAuth client calling the API.

A configuration bean following **Spring Security 6.5+**, using the `SpringOpaqueTokenIntrospector` builder:

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${app.security.expected-audience}")
        String expectedAudience
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return new AudienceGuardingIntrospector(delegate, expectedAudience);
    }
}
```

**Read version requirements carefully:** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` is a builder available in Spring Security **6.5+**; for other versions, use the constructor/factory/HTTP client per the documentation of **that specific version**. If the AS uses `private_key_jwt` or mTLS instead of Basic client authentication, the delegate configuration must be compatible with the AS; **do not force `clientSecret` if the AS contract does not use it**.

### Bean or direct DSL configuration?

There are two main wiring approaches:

1. Declare **a bean** of `OpaqueTokenIntrospector` for Resource Server auto-configuration to use when appropriate.
2. Attach the introspector directly via `oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> opaque.introspector(...)))` when configuring the chain.

**Avoid inconsistent dual configurations**: having a decorator bean while the filter chain uses the raw delegate, or having two chains with different introspectors unintentionally. There must be an integration test proving **real requests pass through the decorator**.

## 7. Adding expiration/issued-at checks without recreating the AS role

`exp` and `iat` can appear in introspection, but according to RFC 7662 **not every response is required to have them**. If the AS–RS contract requires expiration, the decorator can check `exp` to fail-closed if missing.

**Pay special attention to data types:** after parsing from JSON, metadata may be mapped by the library to `Instant` or `Number` depending on implementation/version. A check that only casts to `Long` may falsely reject valid tokens. Do not "fix" this by converting every object to a string and parsing it arbitrarily.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpiryGuardingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public ExpiryGuardingIntrospector(OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("No principal");
        }

        Instant expiration = expirationOf(principal.getAttribute("exp"));
        if (expiration == null || !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token expired or lacks expiry");
        }
        return principal;
    }

    private static Instant expirationOf(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (value instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null; // schema rõ ràng, không suy diễn từ string.
    }
}
```

**This is an illustrative RS policy**, not an RFC 7662 requirement that `exp` must always be present. To accept other `Number` types, a proper schema and value-range/overflow bounds must be defined. If the AS specifies not sending `exp`, the RS can choose another **authoritative** validation contract instead of inventing an expiration date.

**Do not take `exp` from a client-decoded JWT** and mix it into introspection metadata. An opaque token has no trusted self-readable claims; values come from the AS or an equivalent trusted source.

## 8. `iss`, multi-issuer, and the delegate's trust boundary

An RS may accept tokens from **multiple ASs**. A decorator helps enforce issuer policy, but there is a pitfall:

- `iss` is an **optional** metadata field in standard introspection, not a required RFC 7662 field.
- Some ASs may **not return `iss`**, or return it according to a custom profile.
- A matching issuer name **is not enough** if the introspection endpoint is unauthenticated, uses improper TLS, or the AS is caller-controlled.

**Single-issuer design:** the RS configures the exact endpoint and credentials of one trusted AS. If the AS does not publish `iss`, **trust comes from the delegate/transport and issuer binding configuration**, not from forcing a client-sent value.

**Multi-issuer design:** the introspection endpoint/credential must be selected from **server configuration and trusted issuer-selection rules**. An opaque token has no self-decodable issuer claim, so you cannot read the token and "auto-detect the issuer". You may need token namespacing, routing by client/grant, a token registry, or token exchange with AS policy; never spray every AS arbitrarily until one returns `active:true`.

| Design | Risk | Control |
| --- | --- | --- |
| AS endpoint decided by `X-Issuer` header | SSRF, trust confusion, token exfiltration | Use server-configured allowlist and authenticated mapping |
| Sending a token to multiple ASs sequentially | Credential exposed to non-owning AS | A token must only be sent to a determined issuer |
| `iss` from response has unverified origin | Can be self-asserted | TLS/client auth + trusted delegate |
| RS skips audience because issuer matches | Token of another service is misused | Check both audience and scope |
| Caching only by raw token without issuer context | Cross-issuer collision/metadata confusion | Cache key includes issuer + caller context |

**A decorator cannot fix a delegate that is calling the wrong AS**. The trust boundary must be locked down at the configuration layer.

## 9. Customizing authority mapping: do not turn metadata into privileges

Spring Security opaque Resource Server typically maps `scope` to `GrantedAuthority` with the `SCOPE_` prefix.

Example:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": "orders-api"
}
```

```text
scope=orders.read  -> SCOPE_orders.read
scope=orders.write -> SCOPE_orders.write
```

A decorator can add authorities **derived from verified AS attributes and trusted RS policy**. For example, the RS has a `client_id` whitelist of service clients allowed to use a dedicated route group; however, it must never add `ROLE_ADMIN` just because the client sends `X-Role: admin`.

### Principles when creating a new principal

```java
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

// Chỉ là fragment: trustedClientId và allowlist do AS/RS xác minh.
Set<GrantedAuthority> result =
    new LinkedHashSet<>(verifiedPrincipal.getAuthorities());

if (approvedClientAllowlist.contains(trustedClientId)
        && hasExactAuthority(verifiedPrincipal, "SCOPE_orders.read")) {
    result.add(new SimpleGrantedAuthority("APPROVED_ORDERS_READER"));
}

Map<String, Object> copiedAttributes =
    Map.copyOf(verifiedPrincipal.getAttributes());

OAuth2AuthenticatedPrincipal mapped = new DefaultOAuth2AuthenticatedPrincipal(
    verifiedPrincipal.getName(), copiedAttributes, result
);
```

**Non-standalone fragment**: variables and helper functions need to be defined. In production, use appropriate **immutability**, copy attributes/authorities in a controlled manner, and do not drop `sub`, `aud`, `exp`, or `cnf` needed by other policies. `Map.copyOf` does not accept null keys/values; if the AS profile has nulls, they must be **handled/removed per schema**, not passed blindly.

If authority modification is not needed, **returning the principal as-is** from the delegate is the simplest and lowest-risk option. When adding new authorities, there must be **tests proving the policy** and a privilege escalation review.

## 10. Policy-based scope/client checks and when not to do them in a decorator

Scope is an important authorization condition. There are three common approaches:

| Approach | Where checked | Suitable when |
| --- | --- | --- |
| **`hasAuthority("SCOPE_orders.read")`** | `SecurityFilterChain` | Permissions by HTTP method/path |
| **`@PreAuthorize`** | Spring-managed service method | Permissions depending on operation and service boundary |
| **Decorator introspector** | Token-level admission policy | The RS must never accept a token missing basic attributes or from a client outside the allowlist |

For example, an API has read and write routes. **Do not** require `SCOPE_orders.write` in the decorator for **every request**, otherwise an `orders.read` token cannot read data despite having the right permission. Let **route/method authorization** check scope per operation.

A decorator is suitable for blocking **tokens not belonging to the RS**, tokens missing required fields, tokens from clients banned across the **entire RS**, or tokens under a centralized deny policy.

**Client Credentials differs from end-user delegation**:

- `client_id` is the OAuth client issued the token; per-client policy may be needed.
- `sub` can be a user ID, client ID, or absent depending on grant/profile.
- If an endpoint requires user permission for an order, a token without a user subject **must not** automatically become `user=client_id`.
- `client_id` in metadata from the AS differs from **the RS's credential when calling introspection**.

## 11. Composing multiple decorators: order can affect security

Suppose the following layers are needed:

1. **Transport introspector**: actually queries the AS.
2. **State cache**: stores verified responses within an appropriate TTL and caller context.
3. **Audience check**: checks that the token belongs to the RS.
4. **Expiry check**: enforces the expiration contract.
5. **Authority mapping**: maps granted permissions.
6. **Observability**: measures outcome and latency without exposing credentials.

Composition sample (pseudocode, `Caching...`/`Mapping...`/`Metrics...` classes are application-defined):

```java
OpaqueTokenIntrospector rawAs = createTrustedIntrospector();

OpaqueTokenIntrospector cached =
    new CachingIntrospector(rawAs, cachePolicy);
OpaqueTokenIntrospector audienceChecked =
    new AudienceGuardingIntrospector(cached, "orders-api");
OpaqueTokenIntrospector expiryChecked =
    new ExpiryGuardingIntrospector(audienceChecked, clock);
OpaqueTokenIntrospector mapped =
    new ControlledAuthorityMappingIntrospector(expiryChecked, policy);
OpaqueTokenIntrospector observed =
    new MetricsIntrospector(mapped, safeMetricsRecorder);
```

**Classes and helpers outside `AudienceGuardingIntrospector`/`ExpiryGuardingIntrospector` are only structural examples**, not built-in Spring Security classes.

**Why should cache placement be considered carefully?**

- If the cache is **inside** the audience/expiry decorators, those policies **are re-checked on every request** even when raw introspection metadata comes from the cache.
- If the cache is **outside** all policies, you might reuse an allowed principal result before **policy version/audience/expiry changes** take effect.
- Both approaches require cache TTL, revocation SLO, and immutable values; placing it inside separates **AS state caching** from **RS-specific admission policy**.

There is no universal order valid for every application. What is mandatory is that **policy layers are not bypassed by caching or exception fallbacks**, and each metadata source is used within an approved trust boundary.

## 12. Revocation, expiration, and cache: a decorator does not auto-update state

Opaque tokens are often preferred when the RS wants to verify token state online. However, a decorator by itself **does not make tokens revoked instantaneously**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / attacker
    participant RS as Decorated introspector
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request #1 với T1
    RS->>Cache: Cache miss
    RS->>AS: POST introspect T1
    AS-->>RS: active=true, exp, aud, scope
    RS->>Cache: Lưu metadata có TTL
    RS-->>C: Tiếp tục authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Request #2 với T1
    RS->>Cache: Cache hit trước revoke
    Cache-->>RS: active=true (có thể stale trong TTL)
    RS->>RS: Decorator kiểm lại aud/exp/policy
    Note over RS: Có thể còn cho phép đến khi TTL hết
    C->>RS: Request #3 sau TTL/invalidation
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Cache time-to-live (TTL) must not exceed the token's `exp`** if `exp` is present and required by contract. The TTL must also align with the **revocation SLO** and threat model. During an AS outage, **do not extend `active:true` indefinitely** to preserve availability.

### Cache key and privacy

Do not use raw tokens in log/metric labels. A cache key can use:

```text
cacheKey = (
    issuerId,
    authenticatedIntrospectionCallerId,
    policyProjectionVersion,
    HMAC(cacheKeySecret, rawAccessToken)
)
```

This is an **implementation idea**, not a required API or structure in any RFC. If the AS returns different metadata per RS caller, the cache **must be partitioned** by caller/policy. Caching only by token and sharing metadata-rich principals across RSs can **leak `sub`, `client_id`, scope, audience**, or bypass policies improperly.

**A cached principal cannot replace a DPoP/mTLS proof on a new request**. PoP always requires checking key possession at token usage time.

## 13. Exception handling: token errors differ from AS unavailable errors

In an introspector, mishandling exceptions is a security flaw or causes hard-to-diagnose outages:

| State | Meaning | Behavior in decorator |
| --- | --- | --- |
| Delegate accepts token, decorator detects wrong audience | Token is not intended for RS | Throw policy rejection, usually resulting in 401 |
| Delegate rejects `active:false` | Invalid token | Propagate rejection, **do not** create a principal |
| AS unresponsive / TLS failure | No evidence token is active | Propagate verification failure, **do not** fail-open |
| AS rejects introspection caller credential | RS misconfigured/misauthorized | Do not retry indefinitely, alert operations |
| AS response malformed or missing required field | Insufficiently verified | Fail closed, classify invalid response |
| Principal missing required policy metadata | RS condition unproven | Throw rejection per contract |

**A dangerous anti-pattern:**

```java
// TUYỆT ĐỐI KHÔNG DÙNG:
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return principalFromUnverifiedToken(token);  // fail-open
}
```

Another anti-pattern that breaks operations:

```java
// SAI: biến mọi outage thành token invalid mà không phân loại.
try {
    return delegate.introspect(token);
} catch (RuntimeException error) {
    throw new BadOpaqueTokenException("Invalid token");
}
```

In implementation, exception types and HTTP mapping depend on Spring Security version, `AuthenticationEntryPoint`, and `ExceptionTranslationFilter`. A `BadOpaqueTokenException` about a token may result in Bearer `invalid_token`; AS/network errors **should not default to being converted into token revoked**. Build **tested** exception handling, classify dependency unavailable separately (possibly `503`), and never leak credential contents in error responses.

## 14. Timeout, retry, and circuit breaker for introspection

A decorator does not replace configuring a resilient HTTP client when the RS needs to query the AS.

| Mechanism | Risk if wrong | Control direction |
| --- | --- | --- |
| Connect/read timeout | API requests hang when AS is slow | Have latency budget, bounded timeouts |
| Connection pool | Exhausted sockets/threads on spike | Capacity and back-pressure per load |
| Retry/backoff | Retry storm worsens AS outage | Bounded attempts, backoff, no infinite retry on credential errors |
| Circuit breaker | Open circuit treats tokens as active | Circuit open = verification unavailable, **do not grant access** |
| Introspection cache | Using stale metadata too long | TTL, revocation SLO, cache key context |
| Secret rotation | RS uses old client secret | Controlled cutover, do not log secrets |
| AS rate limit | Quota exhausted makes API unavailable | Monitor, capacity plan, do not skip authentication |

**There is no single optimal timeout fixed for every system.** Determine limits from endpoint SLOs and budgets allocated to network, AS, and database. If token verification cannot be performed and no valid cached result remains per policy, the RS **does not grant access**, even if returning 503 causes temporary disruption.

## 15. Sender-constrained tokens: why a decorator does not replace request-level PoP

An opaque access token can be bound to a key/certificate:

- **DPoP (RFC 9449):** AS stores `cnf.jkt` metadata of the public key; the client sends a **DPoP proof JWT** signed with the private key for the **current request**, containing `htm`, `htu`, `iat`, `jti`, `ath`, and `nonce` when required.
- **mTLS certificate-bound (RFC 8705):** AS stores `cnf["x5t#S256"]`; the RS verifies **client certificate/private-key possession** at TLS/trusted gateway and matches the thumbprint against token metadata.

```mermaid
flowchart TD
    T["Opaque access token T1"] --> I["Introspector trả active, aud, scope, cnf"]
    R["HTTP request hiện tại"] --> P["DPoP proof hoặc mTLS certificate"]
    I --> M{"Binding cnf khớp proof/cert?"}
    P --> M
    M -- "Không" --> NO["Từ chối"]
    M -- "Có" --> AU["Kiểm scope, audience, object policy"]
```

**The decorator receives `introspect(String token)`**, not `HttpServletRequest`. Therefore, it **lacks sufficient context to properly verify DPoP `htu/htm/jti` or the TLS client certificate of the current request** within this interface alone. A request-aware authentication/filter/validator **integrated with Spring Security** and the AS–RS contract is required.

**Do not install a ThreadLocal request hack without cleanup** to "cram" DPoP validation into the introspector and consider it standard. To use request-aware authentication, design it properly for the framework, proxy trust boundaries, and negative tests.

An `active:true` token with `cnf.jkt` but **without a DPoP proof** must still be rejected if policy requires sender constraints; do not downgrade to Bearer. Conversely, for plain opaque Bearer tokens, do not require DPoP if the AS has not issued that token type and the contract does not require it.

## 16. Privacy and audit: decorators easily leak metadata if logged incorrectly

Because the decorator sees the raw `token` and principal attributes, it is an easy place to leak secrets if logging is careless.

```java
// SAI - có thể ghi raw bearer secret và PII:
log.debug("Token {} has principal {}", token, principal);

// NÊN - chỉ log outcome/metadata vận hành tối thiểu:
log.info("Opaque validation outcome={} component={}",
         "wrong_audience", "orders-api");
```

In production, use structured logs with **correlation ID, route template, outcome, latency, and AS dependency status**. Do not log:

- Raw `Authorization` header, access/refresh token, client secret;
- Entire `OAuth2AuthenticatedPrincipal`/`Authentication` or `getTokenAttributes()`;
- DPoP proof JWT or private key;
- `sub`, `client_id`, tenant, raw `cnf` thumbprint in public metrics;
- Full HTTP URL if query parameters contain credentials.

**Metrics labels** must have bounded cardinality; do not use token fingerprints, user IDs, or arbitrary client IDs as high-cardinality labels.

**RFC 7662 allows reducing metadata per introspection caller.** The decorator must not "reconstruct" fields the AS intentionally hides by probing another endpoint, and must not pass RS A's metadata to RS B via a shared cache. Privacy and authorization must both be correct.

## 17. Unit testing: audience decorator without a real AS

One benefit of the Decorator Pattern is being able to **unit test policy without network calls**. We build a fake delegate returning a principal considered already verified in the test.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardingIntrospectorTest {

    private OpaqueTokenIntrospector delegateWithAudience(Object audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("aud", audience, "sub", "user-123"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
        );
    }

    @Test
    void acceptsCorrectAudience() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience("orders-api"), "orders-api");
        assertNotNull(introspector.introspect("opq_test_T1"));
    }

    @Test
    void acceptsAudienceListContainingExpectedValue() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience(List.of("orders-api", "billing-api")),
                "orders-api");
        assertNotNull(introspector.introspect("opq_test_T1"));
    }

    @Test
    void rejectsWrongAudienceEvenWithValidScope() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }

    @Test
    void rejectsMissingAudience() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("sub", "user-123"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(delegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }
}
```

`AudienceGuardingIntrospector` is the class from section 5 and can be placed in the same test package to use. Unit tests should also add:

- empty/null `aud`, number/object, list containing an element of the wrong type;
- `aud=orders-api-extra` must not match as a substring;
- delegate throws a token error: the exception **is not swallowed**;
- delegate throws a dependency error: the wrapper **does not create a principal**;
- blank expected audience is rejected on initialization;
- principal metadata/authorities are not unintentionally altered by the wrapper.

**Decorator unit tests do not prove the AS verified the token.** The delegate in unit tests is a mock/fake; they must be separated from integration tests.

## 18. Testing Boot wiring and SecurityContext: MockMvc has limits

Spring Security Test provides `opaqueToken()` for MockMvc:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Trích đoạn test, giả định có MockMvc và order fixture.
mvc.perform(get("/api/orders/42").with(opaqueToken()))
   .andExpect(status().isOk());
```

**Warning:** `with(opaqueToken())` **creates a fake `Authentication` in the test**, typically **without calling `OpaqueTokenIntrospector`**, so it **does not test the decorator, audience guard, introspection URI, or revocation**. It is only valuable for controller/authorization logic with a mock principal.

To test that the real decorator is wired, send an HTTP request containing:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.test.example
Authorization: Bearer opq_test_T1
```

The test application must run a **real `SecurityFilterChain`**, connected to an **AS introspection stub** returning predictable metadata. If the stub response has `aud=billing-api`, the decorator must reject it and the protected handler must not be invoked.

**Do not assume "Bean exists" means "chain uses bean"**, especially when the application has multiple filter chains or different explicit introspector configurations.

## 19. Integration testing with an AS stub and fault injection

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot + decorator
    participant AS as Mock introspection endpoint
    T->>RS: Bearer opq_test_orders
    RS->>AS: POST /introspect + RS credential
    AS-->>RS: active=true, aud=orders-api
    RS-->>T: 200 nếu scope/object đúng
    T->>RS: Bearer opq_test_billing
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api
    RS-->>T: 401 (policy audience)
    T->>RS: Bearer opq_test_revoked
    RS->>AS: POST /introspect
    AS-->>RS: active=false
    RS-->>T: 401
    T->>RS: Bearer opq_test_unknown khi AS timeout
    RS->>AS: POST /introspect
    AS--xRS: Timeout
    RS-->>T: Không cấp quyền, lỗi dependency theo mapping
```

A proper integration test suite needs to:

1. Verify the **exact URI** and `POST` method of introspection from the active property/bean.
2. Check that the RS uses the registered **introspection caller** credential, not the `client_id` of the OAuth client issued the token.
3. Stub returns `active:true` with `aud`, `scope`, `exp` per contract; result is conditionally granted access.
4. Stub returns `active:false` → request 401, never accepting a principal.
5. Token with valid scope but wrong `aud` → wrapper rejects, even if AS says active.
6. Token with wrong scope but valid audience → authorization layer returns 403, not interpreted as an AS error.
7. Stub returns malformed JSON, missing required metadata, timeout/5xx/TLS failure → does not fail-open.
8. Test real cache/revocation if the application adds caching.
9. If DPoP/mTLS, test the proof at the **request authentication layer**, not only `cnf` in the response.

**Do not use production tokens or real client secrets in the AS stub.** Only use test credentials in permitted scopes and environments.

## 20. HTTP statuses and common errors when decorating an introspector

| Situation | Logical state | Typical response |
| --- | --- | --- |
| No access token on protected endpoint | Unauthenticated | `401` Bearer challenge |
| AS confirms token `active:false` | Token not recognized | `401 invalid_token` |
| AS active but `aud` differs from RS | Token not intended for resource | Usually `401 invalid_token` |
| AS active and aud matches but missing route scope | Valid auth, insufficient permission | `403 insufficient_scope` |
| AS active/aud/scope valid but wrong tenant | Insufficient domain permission | `403` or `404` per policy |
| AS unavailable, no unexpired cache | Unable to verify | Deny access; possibly `503` per error mapping |
| Decorator config has blank expected audience | Configuration error | Fail startup/health/config check |
| DPoP-bound token missing proof | Sender not proven | Reject per DPoP policy, do not downgrade |
| mTLS-bound token without verified cert | Certificate not proven | Reject |

Example Bearer challenge for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

If scope is missing:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Do not return `error_description` containing `client_id`, `sub`, raw token, or introspection secret**. Detailed errors belong in access-controlled security audits. Spring Security does not by default map all timeouts to `503`; version-appropriate tests/filters/exception handlers are needed to preserve error semantics.

## 21. Specific anti-patterns to avoid

| Anti-pattern | Consequence | Correct direction |
| --- | --- | --- |
| Wrapper does not call delegate | Bypasses active/revoked token check | Call AS introspector before evaluating policy |
| `catch (Exception)` then creating principal | Fail-open on AS errors | Propagate/fail closed, classify dependency |
| AS returns `active:false` but wrapper "takes from old cache" | Revoked token still accepted | Clear TTL/invalidation and contract |
| Checking `aud` with `contains("orders")` | Lets similar but different audience pass | Exact match, type checking |
| Expected audience taken from request header | Client decides whom the token is for | RS server-side config |
| Adding `ROLE_ADMIN` from unchecked `client_id` text | Privilege escalation | Policy from AS metadata + RS allowlist |
| Outermost cache returns principal ignoring policy changes | Stale authorization | Cache state with TTL; recheck policy |
| Cache key only by `sub` or `client_id` | Mixes permissions across different tokens | Issuer + token fingerprint + caller scope |
| Merging network outage and invalid token into the same negative cache | False rejections/hard to investigate | Separate cacheable state vs transport errors |
| Logging raw token/attributes for debugging | Leaks bearer credential and PII | Structured outcome/latency, redaction |
| Decorator treats `cnf` as verified DPoP | No request proof | Request-level PoP validation |
| MockMvc `with(opaqueToken())` treated as decorator integration test | Decorator never ran | Real HTTP Bearer + AS stub |
| Multi-issuer tries every AS with raw token | Token exfiltration/trust confusion | Trusted issuer selection |
| Wrapper changes principal name while forgetting attributes | Inconsistent authorization across endpoints | Ensure consistent principal contract/subject |
| Decorator requires write scope for every endpoint | Valid read token rejected | Scope per route/service |
| Decorator bean created but filter chain uses raw delegate | Audience policy bypassed | Explicit wiring and integration tests |

**When debugging 401/403 errors**, separate three layers: whether delegate/AS accepts the token, whether the RS policy decorator accepts the metadata, and then whether the authorization layer accepts the action/object. Do not disable the audience check or switch routes to `permitAll()` to work around misconfiguration.

## 22. End-to-end scenario: one token, multiple policies

The AS issues two opaque access tokens:

```text
T_ORDERS
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.read
  active    = true

T_BILLING
  client_id = sales-portal
  sub       = user-123
  aud       = billing-api
  scope     = billing.read
  active    = true
```

`orders-api` uses the pipeline:

```text
SpringOpaqueTokenIntrospector
  -> Cache active state theo TTL
  -> AudienceGuardingIntrospector(expected="orders-api")
  -> ExpiryGuardingIntrospector
  -> Spring Security route authority + order ownership
```

| Step | Request | System decision |
| --- | --- | --- |
| **1** | T_ORDERS calls GET `/orders/42` belonging to user-123 | Delegate active; aud matches; read scope and ownership pass → allow |
| **2** | T_BILLING calls GET `/orders/42` | AS may still return active, but **wrong aud** → decorator rejects |
| **3** | T_ORDERS calls POST `/orders` | Decorator passes token-level check, **route missing `orders.write`** → 403 |
| **4** | T_ORDERS calls GET order belonging to another tenant | Aud/scope valid, **object policy** rejects |
| **5** | AS revokes T_ORDERS | After cache TTL/invalidation, delegate receives `active:false` → rejects |
| **6** | AS times out for uncached valid token | Unable to verify → **deny access**, classify dependency |
| **7** | RS adds DPoP sender constraint | Introspection metadata alone is insufficient; requires fresh proof per request |

**Takeaway:** the decorator blocks tokens unsuitable for the **entire Resource Server**, while route/method and service layers handle **operation and data permissions**. Layering makes code easier to test and avoids turning an authenticated principal into "access to everything".

## 23. Testing matrix for Decorating the Introspector

| Test | Expected result |
| --- | --- |
| Delegate returns principal with `aud=orders-api` | Decorator passes |
| Delegate returns `aud=billing-api` | Reject |
| `aud=orders-api-extra` | Reject, no substring match |
| `aud` array contains `orders-api` | Pass if schema valid |
| `aud` array contains number/null alongside valid value | Reject per strict schema |
| `aud` missing/null | Reject when required by contract |
| Blank expected audience | Fail constructor/startup |
| Delegate returns null | Do not create Authentication, reject |
| Delegate throws invalid token | Exception is not swallowed |
| Delegate throws AS timeout/TLS error | Do not create principal |
| Expired token with `exp` in the past | Expiry decorator rejects |
| Unsupported `exp` type per contract | Reject, do not parse arbitrarily |
| Skewed clock in test | Injectable `Clock` and clear policy |
| Principal has `orders.read` scope | Preserve exact authority `SCOPE_orders.read` |
| Principal missing write scope calls POST | Route/method 403 |
| Scope with different case | No unintended match |
| Self-asserted `X-Role: admin` | No new privilege granted |
| User A valid-scope token reads order B | Domain authorization rejects |
| Client Credentials token calls user-scoped route | Do not fake `sub` |
| Opaque T1 sent to another issuer | Trusted issuer config does not blindly send raw token |
| RS-B receives RS-A's private cached metadata | Cache caller partitioning prevents leak |
| Revoked token, cache TTL expired | Delegate/introspection rejects |
| Cache invalidated immediately | No stale positive entry used |
| AS 200 with `active:false` | Do not treat HTTP 200 as active token |
| AS 401 for wrong RS credential | Do not fail-open |
| AS timeout, no unexpired cache | Deny access; dependency error |
| Decorator bean not used by filter chain | Integration test detects |
| MockMvc `with(opaqueToken())` passes but AS test not called | Do not claim decorator ran |
| DPoP-bound token missing proof | Request-level validation rejects |
| mTLS token with forged cert via forwarded header | Do not trust client-supplied headers |
| Audit event contains raw token/attributes | Redaction test fails and is fixed |
| Concurrent requests | Decorator holds no per-token state in mutable instance |
| Policy/allowlist changes between cache entries | Policy version/invalidation is checked |

**Test with synthetic tokens and an approved AS stub**, do not use real bearer credentials in logs/snapshots. Cache/concurrency tests should run across multiple nodes if the real architecture is clustered.

## 24. Implementation checklist and self-check questions

### Implementation checklist

- The decorator's delegate is a **trusted `OpaqueTokenIntrospector`** calling the AS over HTTPS and authenticating the RS caller.
- The decorator **always calls the delegate first**; never creates a principal from raw tokens or request headers.
- AS/RS has a clear contract for `active`, `aud`, `scope`, `exp`, `sub`, `client_id`, and `cnf` when needed.
- Expected audience and issuer mapping come from **server configuration**, not from the caller.
- Audience uses **exact match**, validates data types, and rejects when required fields are missing.
- Expiration checks use data types/clock per contract; do not infer infinite TTL if AS omits `exp`.
- Authority mapping derives from verified metadata; never grant privileges from client-asserted headers/roles.
- Scope is enforced at **route/method**, object/tenant policy at service/database.
- The `OpaqueTokenIntrospector` bean is wired to the right filter chain; no chain uses the raw delegate unintentionally.
- Metadata caching, if present, is partitioned by issuer/token/caller with TTL and revocation SLO; never pre-cache PoP request decisions.
- Token errors differ from **AS dependency failures**; both fail closed, but HTTP/metrics mappings must distinguish them.
- The introspection HTTP client has TLS verification, timeouts, retry limits, connection management, and RS credential rotation.
- DPoP/mTLS tokens require **request-level proof/certificate** matching `cnf`; a decorator alone does not solve PoP.
- Logs/traces/metrics contain no bearer tokens, client secrets, sensitive principal attributes, DPoP JWTs, or raw thumbprints.
- Unit tests cover the decorator and integration tests run the real filter chain through an AS stub.
- Monitor 401/403/dependency errors, audience mismatches, cache hit/TTL, and revocation latency.

### Self-check questions

1. Why is the Decorator Pattern suitable for adding audience policy without rewriting introspection HTTP calls?
2. What does `OpaqueTokenIntrospector.introspect()` take and what type does it return?
3. What happens if a decorator catches an AS exception and returns an `authenticated` principal itself?
4. Why is `aud.contains("orders")` not a safe way to check audience?
5. When `aud` is missing but the RS needs audience to block misdirected tokens, what should be done?
6. How does a token's `client_id` differ from the RS's `client-id` credential in introspection configuration?
7. Why can checking `orders.write` in an RS-wide decorator wrongly block a GET that only needs `orders.read`?
8. If a token has `active:true` but `aud=billing-api`, what should `orders-api` do?
9. When the AS returns `active:false` in HTTP 200, may the decorator treat the token as active?
10. If the AS times out, why can throwing `BadOpaqueTokenException` for every error distort monitoring?
11. How does placing a cache **inside** audience/expiry decorators differ from caching **outside** the whole chain?
12. Why does a cache key need issuer/caller context, not just user ID?
13. When a token has `cnf.jkt`, does the decorator have enough data to verify DPoP proof `htu/htm/jti`?
14. Does `with(opaqueToken())` in MockMvc run `AudienceGuardingIntrospector`?
15. Which integration test proves Spring Security is using the decorator bean instead of the raw delegate?
16. When the AS revokes T1, what factors determine the delay until the RS rejects T1?

**Remember:** **Decorating the introspector** is a way to **inherit a trusted opaque token verification flow** and then add **Resource Server policy** before Spring Security creates `Authentication`. A good decorator **calls the delegate first, checks metadata per contract (especially audience), preserves error semantics, does not grant authorities from client-asserted data, does not leak credentials, and is not bypassed by caching**. It still must be combined with **scope/method/object authorization, revocation TTL, and DPoP/mTLS proof if the AS issues sender-constrained tokens**. **Wrapper unit tests alone are not enough**; only integration tests running through the filter chain and an AS stub prove wiring and authentication actually work.

**Standards and Spring Security reference documentation:**

- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *The OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
