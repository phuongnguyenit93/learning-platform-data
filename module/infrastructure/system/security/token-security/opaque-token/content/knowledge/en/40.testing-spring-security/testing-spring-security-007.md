# Testing Custom Introspectors

When a Spring Security Resource Server uses **opaque access tokens**, the `OpaqueTokenIntrospector` interface is the critical boundary between an **untrusted Bearer credential** and an **`OAuth2AuthenticatedPrincipal` eligible to enter Spring Security**. Resource Servers (RS) typically send access tokens to the **Authorization Server (AS)** per **RFC 7662 Token Introspection**. Many projects customize the introspector to additionally check `aud`, map `scope` to authorities, restrict clients/tenants, cache safely, or handle AS errors. Each customization can let an invalid token be accepted if not tested at the right layer.

**Testing custom introspectors** is not merely mocking `introspect()` to return a principal, calling a controller, and seeing HTTP 200. Tests must prove the **production implementation** preserves the contract: AS returns `active:true` → metadata is verified → Resource Server policies are applied → Authentication receives matching authorities; AS returns `active:false`, wrong-audience token, contract-violating payload, or AS unavailable → **no valid principal is created**. When testing HTTP, tests must prove Spring Security **actually wired the custom introspector** rather than running another/default bean.

This lesson belongs to the **Testing Spring Security** chapter, **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding opaque tokens in OAuth 2.0, comparing with JWT, introspection, scope/audience, expiration/revocation, caching, and failure handling. Content focuses on **writing and testing custom `OpaqueTokenIntrospector` in Spring Security Servlet/MVC**, using JUnit 5, Mockito, MockMvc, WireMock, and integration/chaos tests. Hosts, tokens, principals, secrets, and data are all **synthetic fixtures**; no production access tokens are used.

> **Core invariant:** A custom introspector **must never treat a Bearer string as a valid principal on its own**. It may return `OAuth2AuthenticatedPrincipal` only after a trusted verification outcome and passing policy checks. `BadOpaqueTokenException` indicates a token rejected by policy; **network failures, RS credentials, or AS unavailability must never be “turned” into an inactive-token verdict**, much less fail-open.

## 1. Learning outcomes and what constitutes a passing test

After this lesson, learners can:

1. Point out where `OpaqueTokenIntrospector`, `OpaqueTokenAuthenticationProvider`, and `BearerTokenAuthenticationFilter` sit in the Servlet filter chain.
2. Specify a **test contract** for delegation, audience, authority mapping, principal attributes, error classification, and caching.
3. Write a custom introspector using the **decorator pattern**, without inventing bespoke token validation.
4. Use fake delegates/Mockito to verify call counts, exact raw tokens, and outcomes/exceptions.
5. Use JUnit 5 to test exact audience, invalid scopes, client credentials, tenants, expiry, and missing metadata.
6. Use MockMvc with **raw `Authorization: Bearer ...`** passing through the real filter chain instead of faking `Authentication`.
7. Use WireMock as an AS stub to verify POST form introspection, RS caller authentication, response parsing, and mapping.
8. Prove AS `HTTP 200 {"active":false}` differs from AS `HTTP 401` caused by wrong RS secrets; verify fail-closed fallbacks.
9. Test custom cache decorators: absolute TTL, per-RS cache namespaces, revoke SLOs, races, and outages.
10. Write regression tests asserting **security outcomes**: no controller/transaction execution when tokens are rejected.

**Pass criteria** must clearly answer:

| Must prove | Assertion |
| --- | --- |
| Was the delegate actually called? | Verify token was sent once on cache miss; never leaked elsewhere |
| Are inactive tokens blocked? | Throws `BadOpaqueTokenException` at introspector, HTTP 401 `invalid_token` |
| Is wrong audience blocked? | AS **active:true**, wrong `aud`, custom guard throws exception |
| Are valid tokens mapped properly? | Principal name/attributes/authorities match, no privileges added beyond policy |
| Are AS outages classified properly? | No Authentication created, not labeled as user token revoked |
| Does Spring really use the bean? | HTTP Bearer test + AS request/spy proves chain invokes wrapper |
| Is business logic safe? | Protected handlers do not run and DB/queues stay unchanged on rejection |
| Is the cache safe? | No stale positives, no mixing metadata across issuers/RSs/tenants |

## 2. Execution architecture: where does the custom introspector sit?

```mermaid
flowchart TD
    R["HTTP Authorization: Bearer T"] --> RES["BearerTokenResolver"]
    RES --> F["BearerTokenAuthenticationFilter"]
    F --> A["AuthenticationManager"]
    A --> P["OpaqueTokenAuthenticationProvider"]
    P --> C["Custom OpaqueTokenIntrospector"]
    C --> CACHE{"Validated cache hit?"}
    CACHE -- "No" --> DELEGATE["AS-backed OpaqueTokenIntrospector"]
    DELEGATE --> AS["Authorization Server RFC7662"]
    AS --> DELEGATE
    DELEGATE --> POLICY["aud/exp/client policy"]
    CACHE -- "Yes" --> POLICY
    POLICY --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> P
    P --> AUTH["BearerTokenAuthentication"]
    AUTH --> SCTX["SecurityContext"]
    SCTX --> METHOD["Scope + Method + Object Authorization"]
    METHOD --> HANDLER["Controller / business service"]
```

When the delegate or policy **rejects**, flow must **stop before the business handler**. When the AS is unavailable, never “extract a principal from request headers” as a fallback path.

**Layers have distinct responsibilities:**

- **BearerTokenResolver:** extracts credentials from HTTP, rejecting malformed/ambiguous headers.
- **OpaqueTokenIntrospector:** verifies the token and returns a verified principal or failure.
- **OpaqueTokenAuthenticationProvider:** turns the principal into `BearerTokenAuthentication`.
- **SecurityFilterChain / AuthorizationManager:** checks routes, HTTP methods, `SCOPE_...`.
- **Domain/service layer:** checks owner, tenant, object state, and business policies.

**Do not run a controller-layer test and conclude introspection works.** `with(opaqueToken())` creates fake authentication; the custom introspector might never have been called.

## 3. Why is a custom introspector needed?

Spring Security provides a standard introspection implementation, yet applications may need extra constraints:

| Need | Example | Required tests |
| --- | --- | --- |
| **Audience admission** | Orders RS accepts only `aud=orders-api` | `active:true` + wrong aud still 401 |
| **Issuer/trust mapping** | Never send opaque tokens to untrusted AS | No SSRF/cross-AS token disclosure |
| **Scope/authority converter** | `orders.read` → `SCOPE_orders.read` | Never auto-generate `ROLE_ADMIN` |
| **Client identity** | Only client `batch-sync` may call sync endpoint | Wrong client denied, distinct from end-user identity |
| **Principal type** | Client Credentials do not fake a user `sub` | Service tokens cannot bypass user-only operations |
| **Attribute projection** | Hide AS-internal fields from controllers | Keep allowed attributes only, typed schema |
| **Tenant policy** | Token tenant must come from a trusted source | Client `X-Tenant` cannot alter token tenant |
| **Cache** | Reduce AS load while honoring revocation SLO | Positive/negative TTL, isolation, races |
| **Resilience** | AS timeouts and circuit breakers | No fail-open, no retry storms |
| **Audit** | Count invalid vs AS unavailable | Never log tokens/secrets/PII |

**You need not cram everything into one class.** Splitting decorators by responsibility makes testing easier:

```text
AS-backed introspector
    -> safe caching decorator (nếu có)
    -> audience/token metadata admission
    -> authority projection/conversion
    -> verified principal

Request-level DPoP/mTLS proof + object authorization
    -> các lớp riêng ngoài introspection caching
```

**Decorator order matters:** if the cache holds principals **already mapped under a policy**, the cache key must include policy/RS caller context; if the cache holds AS-verified metadata, **the audience guard must still run on every hit**. Test both cases.

## 4. RFC 7662 and the `OpaqueTokenIntrospector` contract

Introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-test-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_001&token_type_hint=access_token
```

Two standard responses to test:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

```json
{"active":false}
```

**RFC 7662:** `active` is a mandatory Boolean field; `aud`, `scope`, `exp`, `sub`, `client_id` are optional per contract. If the RS mandates `aud`, it must **fail-closed when missing**; never invent it from Host/URL. The AS may return `active:false` for inactive/unknown tokens or when the caller is not allowed to see the token; that alone is insufficient grounds to conclude “definitely revoked”.

**Distinguish three error groups:**

| AS/RS condition | Conclusion | Custom introspector behavior |
| --- | --- | --- |
| AS `HTTP 200 active:true`, policy valid | Verified token | Return privilege-bounded principal |
| AS `HTTP 200 active:false` | Token not recognized by AS | Throw `BadOpaqueTokenException` |
| AS active:true yet wrong `aud`/policy | Invalid for this RS | Throw `BadOpaqueTokenException` |
| AS HTTP 401 because **RS introspection credentials** are wrong | **No token verdict** | Propagate service/verification error, never throw “expired token” |
| AS timeout/TLS/5xx | **No token verdict** | Dependency error/fail-closed |
| HTTP 200 yet malformed `active` JSON | Protocol/schema failure | No principal, never treat as active |

In Spring Security Servlet, the provider typically translates `BadOpaqueTokenException` to `InvalidBearerTokenException`, and other `OAuth2IntrospectionException`s to `AuthenticationServiceException`. **Check actual exception types in the version used**, rather than asserting based on messages.

## 5. Test pyramid: which layer tests what?

| Tier | Tool | Proves | Cannot yet prove |
| --- | --- | --- | --- |
| **Pure unit** | JUnit fake delegate | Exact aud, mapping, exceptions | SecurityFilterChain/HTTP |
| **Interaction unit** | Mockito spy/verify | Delegate called, exact token, no extra calls | AS HTTP format |
| **Provider unit** | `OpaqueTokenAuthenticationProvider` | Verified principal mapping / errors | HTTP 401/challenge |
| **MockMvc component** | SpringBootTest + real Bearer header | SecurityFilterChain calls wrapper, route denies | AS transport if delegate is fake |
| **AS-stub integration** | WireMock/MockWebServer | POST introspect, caller auth, active false/true parser | Production AS token DB |
| **AS contract** | Test issuer/grant/revoke | Issuance-to-introspection lifecycle | Multi-region prod infra |
| **E2E** | Gateway + multiple RSs | Audience isolation, hop/challenge, side effects | Unsimulated races |
| **Chaos/concurrency** | Fake clock, latch, Redis test env | Cache/revocation/outage safety | Business permissions if objects untested |

**Golden rule:** For **every custom behavior**, have a **unit test targeting the policy itself** and **at least one integration test proving the behavior is wired into the real request path**.

## 6. Fixtures: tokens hold no trusted data, the AS stub decides metadata

| Synthetic token | AS response | Expected custom outcome |
| --- | --- | --- |
| `T_ORDERS_READ` | active:true, aud=orders-api, scope=orders.read | Success + `SCOPE_orders.read` |
| `T_ORDERS_WRITE` | active:true, aud=orders-api, scope=orders.write | Success, does not auto-add read |
| `T_BILLING_WITH_ORDER_SCOPE` | active:true, aud=billing-api, scope=orders.read | **Wrong audience deny** |
| `T_MULTI_AUD` | active:true, aud=[orders-api,billing-api] | Per recipient-set policy |
| `T_NO_AUD` | active:true, aud missing | Deny if aud mandatory |
| `T_BAD_AUD` | active:true, aud=[orders-api,17] | Deny malformed |
| `T_NO_SCOPE` | active:true, aud=orders-api, scope empty/missing | Principal has zero scopes; route denies |
| `T_REVOKED` | `active:false` | Deny invalid token |
| `T_EXPIRED` | `active:false` or past exp per AS policy | Deny |
| `T_UNKNOWN` | `active:false` | Deny |
| `T_CLIENT_CC` | active:true, aud=orders-api, client_id=batch-worker | Client/service semantics, do not fake user |
| `T_AS_DOWN` | Timeout/HTTP 503 | Verification unavailable, no principal |
| `T_AS_AUTH_FAIL` | AS HTTP 401 with wrong RS caller credentials | Do not classify as invalid user token |

**Every test should check both valid data and “near misses”.** For instance `aud=orders-api-staging` must **not match** `orders-api`; two tokens sharing `sub` yet differing in scope/audience must not share caches wrongly.

## 7. Example custom policy: checking exact audience and delegating once

A minimal implementation, **without self-decoding opaque tokens**:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudiencePolicyIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudiencePolicyIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expectedAudience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        if (p == null || !matches(p.getAttribute("aud"))) {
            throw new BadOpaqueTokenException(
                "Access token is invalid for this resource");
        }
        return p;
    }

    private boolean matches(Object aud) {
        if (aud instanceof String one) {
            return expectedAudience.equals(one);
        }
        if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String s) || s.isBlank()) {
                    return false; // Reject schema không đồng nhất.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // missing/null/number/object/empty => reject.
    }
}
```

**This is a membership policy**, not meaning multi-audience Bearer tokens are always allowed; AS/RS may require a **single recipient** or allowlisted recipients. To test that, add a dedicated predicate per operation/profile.

**Separation of responsibilities:** `AudiencePolicyIntrospector` checks already-verified metadata only and does not turn scopes into roles. The delegate is the AS introspection source (or verified cache). Never use `X-Audience` from a request to set expected audience.

## 8. Pure unit testing without Mockito: fake delegate by attribute

JUnit 5 fakes the verified principal returned by the delegate:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudiencePolicyIntrospectorTest {

    private OpaqueTokenIntrospector asWithAud(Object aud) {
        return token -> {
            Map<String, Object> attributes = new HashMap<>();
            attributes.put("sub", "user-42");
            if (aud != null) attributes.put("aud", aud);
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", attributes, List.of());
        };
    }

    @Test
    void acceptsExactSingleAudience() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("orders-api"), "orders-api");
        assertEquals("user-42", policy.introspect("T_ORDERS_READ").getName());
    }

    @Test
    void rejectsOtherResourceEvenWithVerifiedPrincipal() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_BILLING_WITH_ORDER_SCOPE"));
    }

    @Test
    void substringDoesNotMatch() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("orders-api-v2"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_SUBSTRING"));
    }

    @Test
    void supportsCollectionOfAudienceStrings() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(List.of("orders-api", "billing-api")), "orders-api");
        assertNotNull(policy.introspect("T_MULTI_AUD"));
    }

    @Test
    void rejectsMixedTypeCollection() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(List.of("orders-api", 123)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_MALFORMED_AUD"));
    }

    @Test
    void rejectsMissingAudience() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(null), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_NO_AUD"));
    }
}
```

**Additional cases to add:** `aud=""`, `[]`, `null`, `42`, map, list containing null, wrong URI path/port/case, blank configured expected audience. **Never add `ROLE_USER` automatically just because `sub` has a value**.

## 9. Mockito: verifying exact interaction with the delegate

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceDelegateInteractionTest {

    @Test
    void delegatesExactlyOnceWithTheUnmodifiedOpaqueToken() {
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of("sub", "user-42", "aud", "orders-api"),
            List.of());
        when(delegate.introspect("opq_test_literal_T")).thenReturn(verified);

        var underTest =
            new AudiencePolicyIntrospector(delegate, "orders-api");
        assertSame(verified, underTest.introspect("opq_test_literal_T"));

        verify(delegate, times(1)).introspect("opq_test_literal_T");
        verifyNoMoreInteractions(delegate);
    }

    @Test
    void wrongAudienceStillInvokesDelegateBeforeRejecting() {
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("aud", "billing-api"), List.of());
        when(delegate.introspect("T_OTHER")).thenReturn(verified);

        var underTest =
            new AudiencePolicyIntrospector(delegate, "orders-api");
        assertThrows(
            org.springframework.security.oauth2.server.resource.introspection
                .BadOpaqueTokenException.class,
            () -> underTest.introspect("T_OTHER"));
        verify(delegate).introspect("T_OTHER");
        verifyNoMoreInteractions(delegate);
    }
}
```

**Purpose of verification:** token is not sent to another endpoint, not rewritten/truncated, and AS is not called multiple times unintentionally on a single invocation. When a caching/retry layer exists, **delegate call count varies per policy**, needing separate tests rather than forcing `times(1)` on every request.

**Never snapshot/log real raw tokens**. Synthetic tokens in tests may be asserted literally; production logs must redact.

## 10. Propagation unit test: inactive differs from AS unavailable

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceFailurePropagationTest {
    @Test
    void keepsInactiveVerdictAsInvalidToken() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var underTest = new AudiencePolicyIntrospector(
            inactive, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_INACTIVE"));
    }

    @Test
    void keepsAsDependencyErrorDistinctFromInvalidToken() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        var underTest = new AudiencePolicyIntrospector(
            unavailable, "orders-api");
        var ex = assertThrows(OAuth2IntrospectionException.class,
            () -> underTest.introspect("T_UNVERIFIED"));
        assertFalse(ex instanceof BadOpaqueTokenException);
    }

    @Test
    void nullVerifiedPrincipalDoesNotBecomeSuccess() {
        OpaqueTokenIntrospector broken = token -> null;
        var underTest = new AudiencePolicyIntrospector(
            broken, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_NULL"));
    }
}
```

**Design note:** a delegate returning `null` violates the contract of an AS-backed verifier. The guard above **rejects** null with `BadOpaqueTokenException` to fail closed; an application might prefer classifying it separately as a **protocol/implementation failure** rather than an invalid token. What matters is **returning no authenticated principal** and writing tests requiring the chosen error mapping.

**Never write**:

```java
// SAI: làm mất sự phân biệt giữa token invalid và AS outage.
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "guest", Map.of(), List.of());
}
```

## 11. Testing the provider: from BadOpaqueTokenException to InvalidBearerTokenException

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class CustomIntrospectorProviderTest {
    @Test
    void invalidTokenMapsToInvalidBearer() {
        OpaqueTokenIntrospector invalid = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(invalid);
        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_REVOKED")));
    }

    @Test
    void dependencyFailureMapsToServiceException() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        var provider = new OpaqueTokenAuthenticationProvider(unavailable);
        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_AS_DOWN")));
    }
}
```

**Exception classes, constructors, and mappings may change across Spring Security releases**. Separate **provider tests** from **HTTP entry point tests** so framework upgrades pinpoint exactly which behavior changed.

## 12. Testing attribute/authority mapping: verified does not mean “grant whatever you want”

A custom introspector can convert `scope`/metadata into authorities. Mistakes in the converter mean **privilege escalation**.

**Suggested rule:** Convert only scopes verified by the AS and allowed by RS policy; never interpret request header `X-Role`, `sub`, or `client_id` as administrative permissions. Spring Security Resource Server usually maps scopes to `SCOPE_...`; if mapping manually, test thoroughly.

Illustrative converter, **preserving remaining verified claims**:

```java
package example.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AllowedScopeProjector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final Set<String> supportedScopes;

    public AllowedScopeProjector(
            OpaqueTokenIntrospector delegate, Set<String> supportedScopes) {
        this.delegate = delegate;
        this.supportedScopes = Set.copyOf(supportedScopes);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        if (p == null) {
            throw new BadOpaqueTokenException("Invalid access token");
        }
        Object claim = p.getAttribute("scope");
        Set<String> scopes = parseScope(claim);
        Collection<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopes) {
            if (supportedScopes.contains(scope)) {
                authorities.add(new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        Map<String, Object> verifiedAttrs = Map.copyOf(p.getAttributes());
        return new DefaultOAuth2AuthenticatedPrincipal(
            p.getName(), verifiedAttrs, authorities);
    }

    private static Set<String> parseScope(Object claim) {
        if (claim == null) return Set.of(); // Scope optional.
        if (claim instanceof String s) {
            if (s.isBlank()) return Set.of();
            Set<String> items = new LinkedHashSet<>();
            for (String part : s.split(" ")) {
                if (!part.isBlank()) items.add(part);
            }
            return items;
        }
        if (claim instanceof Collection<?> list) {
            Set<String> items = new LinkedHashSet<>();
            for (Object value : list) {
                if (!(value instanceof String str) || str.isBlank()
                        || str.indexOf(' ') >= 0) {
                    throw new BadOpaqueTokenException("Malformed scope");
                }
                items.add(str);
            }
            return items;
        }
        throw new BadOpaqueTokenException("Malformed scope");
    }
}
```

**This is an illustrative profile**: RFC 7662 ASs usually return `scope` as a space-delimited string; some Spring delegates normalize it into a collection. Production needs proper grammar/canonicalization validation and stripping of unwanted authorities. `Map.copyOf` rejects null values in attributes; if an AS profile allows nulls, handle the schema beforehand rather than assuming the converter tolerates every payload.

**Do not auto-map `scope=admin` → `ROLE_ADMIN`** without a permitting contract. A `SCOPE_orders.read` does not equate to ownership of every order.

## 13. JUnit for authority projection: scopes must not become out-of-contract roles

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AllowedScopeProjectorTest {
    private OpaqueTokenIntrospector withScope(Object scope) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("sub", "user-42", "scope", scope),
            List.of());
    }

    @Test
    void acceptsOnlyAllowedVerifiedScopes() {
        var projector = new AllowedScopeProjector(
            withScope("orders.read billing.pay orders.read"),
            Set.of("orders.read", "orders.write"));

        var principal = projector.introspect("T1");
        assertEquals(1, principal.getAuthorities().size());
        assertTrue(principal.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("SCOPE_orders.read")));
        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN")));
    }

    @Test
    void handlesCollectionRepresentationAfterFrameworkNormalization() {
        var projector = new AllowedScopeProjector(
            withScope(List.of("orders.write", "orders.read")),
            Set.of("orders.read", "orders.write"));
        assertEquals(2,
            projector.introspect("T2").getAuthorities().size());
    }

    @Test
    void missingScopeDoesNotCreateImplicitAuthority() {
        OpaqueTokenIntrospector noScope = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", Map.of("sub", "user-42"), List.of());
        var projector = new AllowedScopeProjector(
            noScope, Set.of("orders.read"));
        assertTrue(projector.introspect("T3").getAuthorities().isEmpty());
    }
}
```

**`withScope` test only passes non-null values** (since `Map.of` rejects null). If needing to test `scope=null`, construct a mutable map or omit the claim, rather than writing `Map.of("scope", null)` and blaming the failure on the introspector.

**Beware of multi-layer converters:** If the AS delegate already returned `SCOPE_...` authorities and the custom projector **appends** instead of rebuilding against the allowlist, unwanted scopes can slip back in. Tests should check the **exact set** of authorities instead of just “contains `SCOPE_orders.read`”.

## 14. Principal identity and type: user tokens differ from client credentials tokens

Not every token represents a human user. With `client_credentials`, tokens typically represent an OAuth client/service and may lack an end-user `sub` depending on AS profile.

| AS metadata | Principal to preserve | Negative test |
| --- | --- | --- |
| `sub=user-42`, `client_id=sales-portal` | End-user per trusted claim | Never substitute `client_id` for `sub` |
| `client_id=batch-worker`, no `sub` | Service identity per policy | Never auto-grant `user-42` or ROLE_USER |
| `sub=user-42`, `tenant=tenant-a` | Trusted subject and tenant | Never trust `X-Tenant: tenant-b` |
| `act`/actor claims per token exchange profile | Distinguish actor and subject | Never flatten into one user |
| `scope=orders.read` | `SCOPE_orders.read` if policy allows | Never auto-add write/admin |
| Past `exp` when RS mandates expiry | Token-level reject | Never create principal merely because aud matches |

**Tests must not merely assert `principal.getName() != null`**. Assert name origin, identity semantics, and domain authorization by grant type. A service token with valid audience and `orders.sync` scope is not automatically permitted to read a user's personal data.

### Principal identity test example

```java
// Fragment: underTest là projector production nhận delegate đã verified.
var principal = underTest.introspect("T_CLIENT_CC");
assertEquals("batch-worker", principal.getAttribute("client_id"));
assertFalse(principal.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN")));
// Với endpoint user-only, còn phải có authz guard phân biệt service principal.
```

**Information security:** Do not expose all AS metadata to controllers merely because the framework permits `principal.getAttributes()`. If minimal projection is needed, test fields **retained** and **stripped**; ensure issuer/tenant/binding context needed for downstream policies is not lost.

## 15. Spring Boot configuration and test dependencies by version

Spring Boot property config example for Orders RS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Usually required dependencies**:

- `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`.
- `spring-boot-starter-test` (JUnit 5, Mockito, Spring Test per BOM).
- `spring-security-test` for security test helpers.
- WireMock for AS-stub HTTP integration (artifact depends on major version and JUnit 5 compatibility).

Maven **fragment without pinned versions**:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

**Do not copy an arbitrary WireMock version into a project just because of an example**: select a version matching Java, Spring Boot BOM, and actual test framework. Sample code below uses common WireMock `WireMockServer`/DSL APIs; real dependencies must be verified in build/QA after STEP 4.

**`client-id`/`client-secret` are the RS's credentials to query the AS**, distinct from `client_id` inside introspection metadata (the OAuth client issued the token). Caller authentication tests must use **test-only secrets**, never writing production credentials into source.

## 16. Bean wiring: the custom wrapper must actually be used by the Resource Server

Sample bean for Spring Security versions supporting `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (verify against 6.5+/project stack):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OrdersIntrospectionConfiguration {
    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new AudiencePolicyIntrospector(asDelegate, expectedAudience);
    }
}
```

**In practice, scope converter/cache decorators may be added**:

```java
// Pseudocode thành phần: mỗi decorator có test riêng.
OpaqueTokenIntrospector chain =
    new AudiencePolicyIntrospector(asDelegate, expectedAudience);
// chain = new AllowedScopeProjector(chain, supportedScopes);
// chain = new CacheDecorator(chain, boundedTtlAndContext);
return chain;
```

**If the cache wraps outside the audience guard**, entries may contain principals authorized under the active policy; the cache key **must include expected audience/policy version**, and be tested after policy changes. If the cache sits inside the guard, the guard must run **on every cache hit**.

**Spring bean failure modes:**

- A new `@Bean OpaqueTokenIntrospector` can make auto-configuration back off, yet does not guarantee `SecurityFilterChain` uses it if the chain calls `.introspector(other)`.
- If multiple beans/chains exist, matchers/ordering may pick a chain lacking opaque security.
- If a test `@MockBean`/`@MockitoBean` replaces the wrapper bean, integration tests can bypass policy.
- Spring Boot/WebFlux differs from Servlet; never apply Servlet-specific DSL to a reactive app.

**The only trustworthy verification is testing HTTP requests through the actual filter chain**, proving the AS stub receives the token and wrong-audience tokens are blocked.

## 17. SecurityFilterChain with opaque Resource Server and route-scoped authorities

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityChain {
    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ với API Bearer-only, không auth bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Do not confuse two layers:**

1. Custom introspector verifies **token and token-level policies** such as audience, expiry.
2. Authorization rules check **operation scopes**, then domain code checks **object owner/tenant**.

A token with `active:true, aud=orders-api` yet lacking `orders.write` must **not** POST. A token with the right scope yet wrong audience must be rejected **before** authorization. Neither policy replaces the rest.

## 18. `opaqueToken()` test helper can mislead test authors

Spring Security Test example:

```java
// Chỉ test controller authorization sau khi đã có Authentication.
mvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

`with(opaqueToken())` places a **fake authenticated principal**. It **does not** prove:

- Raw Bearer header was parsed properly.
- `OpaqueTokenAuthenticationProvider` was invoked.
- AS introspected the token.
- Custom audience/expiry/client guard ran.
- Spring Security wired the custom bean.
- Cache used the right caller/policy.
- AS errors mapped cleanly to 401/503.

**Therefore:** use `with(opaqueToken())` for post-authentication scope/ownership tests; use **`Authorization: Bearer T_SYNTHETIC`** with the filter chain and stub/fake delegate for **custom introspector tests**.

## 19. MockMvc component test: HTTP Bearer traversing the custom introspector

A directionally complete Spring Boot test (assuming the app has `/api/orders/42` and security chain per section 17):

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(CustomIntrospectorHttpTest.TestIntrospection.class)
class CustomIntrospectorHttpTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger delegateCalls;

    @TestConfiguration
    static class TestIntrospection {
        @Bean AtomicInteger delegateCalls() { return new AtomicInteger(); }

        @Bean @Primary
        OpaqueTokenIntrospector testPolicy(AtomicInteger delegateCalls) {
            OpaqueTokenIntrospector fakeAs = token -> {
                delegateCalls.incrementAndGet();
                if ("T_REVOKED".equals(token)) {
                    throw new BadOpaqueTokenException("Inactive");
                }
                String aud = "T_BILLING".equals(token)
                    ? "billing-api" : "orders-api";
                return new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("sub", "user-42", "aud", aud,
                           "scope", "orders.read"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
            };
            return new AudiencePolicyIntrospector(fakeAs, "orders-api");
        }
    }

    @Test
    void wrongAudienceReturns401AndUsesPolicyBean() throws Exception {
        int before = delegateCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", containsString("invalid_token")));
        org.junit.jupiter.api.Assertions.assertEquals(
            before + 1, delegateCalls.get());
    }

    @Test
    void revokedTokenReturns401() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Important limits and conditions:**

- If the production app already registers an `OpaqueTokenIntrospector` with the same bean name, do not use `@Primary` and blindly trust it replaces the right bean; configure test context override compatible with the Boot version. Reusing the same bean name can cause a bean override error.
- If `SecurityFilterChain` attaches an introspector directly via DSL, `@Primary` also **does not guarantee** the test wrapper is used. Tests must intentionally swap chain configuration then.
- `delegateCalls` makes it easy to observe the filter called the fake, yet **negative tests still require a positive control** with T_ORDERS and matching domain fixture.
- Do not run parallel test methods sharing state/caches without isolation; `AtomicInteger` only makes increments thread-safe, not isolating test methods.
- Fake tests do not prove **AS HTTP protocol**. WireMock in the next section is needed.

## 20. WireMock AS stub: testing real HTTP introspection and policy guards

To prove the application uses the **custom wrapper + AS delegate over the network**, spin up an internal AS stub:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test
    participant RS as Spring Orders Resource Server
    participant W as WireMock AS
    T->>RS: Bearer T_BILLING (HTTP)
    RS->>W: POST /introspect, test RS Basic credential
    W-->>RS: HTTP 200 active=true, aud=billing-api, scope=orders.read
    RS->>RS: Custom policy rejects wrong aud
    RS-->>T: 401 Bearer invalid_token
    T->>W: Verify actual request and caller
```

### SpringBootTest + WireMock

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CustomIntrospectorAsStubTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void reset() { AS.resetAll(); }

    @AfterAll
    static void stop() { AS.stop(); }

    @Test
    void activeButWrongAudienceIsRejectedAtRs() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_BILLING"))
            .willReturn(okJson(
                "{\"active\":true,\"sub\":\"user-42\","
              + "\"aud\":\"billing-api\",\"scope\":\"orders.read\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_BILLING"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenIsRejected() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**For the test to be valuable:**

1. AS actually receives `POST` from the **SpringOpaqueTokenIntrospector delegate** (or matching real HTTP delegate), with no cache hit from another test.
2. When AS returns **`active:true + wrong aud + valid scope for the route`**, denial must come from the wrapper, not missing scope.
3. AS request includes the exact (test-only) introspection caller credential and `Content-Type: application/x-www-form-urlencoded`; `matching("Basic .+")` only proves the scheme, **needing an exact credential contract test separately**.
4. `containing("token=T_BILLING")` is illustrative yet can match substrings; robust tests should parse URL-encoded forms and compare exact token fields/encoding.
5. Test AS 200 `active:false` independently from HTTP 401 caused by RS caller auth failure.
6. This test requires production-style bean wiring (section 16) actually consuming the AS URL from `@DynamicPropertySource`. If the bean hardcodes a URI, request-count verification will catch it.
7. The AS stub uses local test HTTP; production must use TLS validation and trusted endpoints. Never turn local HTTP into production configuration.

## 21. AS client authentication: two types of 401 must not be confused

A custom introspector can return the wrong outcome if it handles AS HTTP 401 improperly:

```mermaid
sequenceDiagram
    autonumber
    participant Client as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    Client->>RS: Bearer T1
    RS->>AS: Introspect T1 with WRONG RS secret
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: No token verdict. Do not label T1 revoked.
    RS-->>Client: No Authentication; 503 if custom mapping
```

**AS `HTTP 200 {"active":false}`** is a **verdict that the token is inactive** on a valid query. **AS HTTP 401** may mean the RS's own credentials calling introspection were rejected per RFC 7662 section 2.3. Both cases grant no access, yet differ in **alerting, negative caching, client retries, and incident response**.

AS stub tests:

| WireMock response | Expected custom/provider outcome |
| --- | --- |
| HTTP 200, `{"active":false}` | Invalid token → 401 Bearer `invalid_token` |
| HTTP 200, `{"active":true,"aud":"billing-api"}` | Custom guard rejects → typically 401 |
| HTTP 401 for RS Basic secret | Verification dependency error; **do not conclude user token invalid** |
| HTTP 403 due to RS caller lacking permission | Dependency/caller policy failure |
| HTTP 429/500/503 | Dependency unavailable, no fail-open |
| Timeout/TLS hostname mismatch | No principal, never disable TLS |
| HTTP 200 JSON `{"active":"true"}` | Reject malformed schema/protocol, never allow by default |

**HTTP 503 is not default in every Spring Security version**. To map dependency failures to 503, configure a custom `AuthenticationEntryPoint`/failure handler on the chain and integration-test actual behavior. **Never return a fake principal** to avoid 503.

## 22. Testing exception → HTTP semantics with entry point and denied handler

| Input | Authentication / authorization | Client-facing expectation |
| --- | --- | --- |
| No Bearer credential | No authenticated principal | 401 + `WWW-Authenticate: Bearer`, usually no `invalid_token` |
| Inactive token | `BadOpaqueTokenException` | 401 `invalid_token` |
| Active yet wrong audience | Custom `BadOpaqueTokenException` | Usually 401 `invalid_token` |
| Active, right aud yet missing `orders.read` | Authenticated, authorization denied | 403 `insufficient_scope`/403 |
| Active, right aud/scope yet wrong tenant/owner | Domain policy denied | 403/404 per business contract |
| Duplicate malformed Bearer headers | Resolver invalid request | 400 `invalid_request` per strict policy |
| AS unavailable, cache miss | `AuthenticationServiceException` or equivalent | Fail closed; 5xx/503 if custom handler |

**Do not write `@ControllerAdvice` and expect it to catch authentication errors in the filter chain**. Spring Security has `BearerTokenAuthenticationEntryPoint` and `BearerTokenAccessDeniedHandler`; custom wiring must inspect actual 401/403 responses and preserve `WWW-Authenticate`. `Error_description`/logs must never contain raw tokens, `sub`, or AS secrets.

## 23. End-to-end security outcome: no controller, no DB side effect

A 401 status **is not enough** if the app/edge already processed the operation before returning an error:

```java
// Fragment test tích hợp với test repository/endpoint của dự án.
@Test
void wrongAudienceMustNotApproveOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_BILLING"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
    // Có thể spy verify orderService.approveOrder(...) never() được gọi.
}
```

**This is a domain-specific fragment**, not a Spring API. Projects must prepare order fixtures, test transactions/DB, event outboxes, and security matchers on the exact paths.

**Negative assertions to include:**

- Controller method does not run (spy/verification or in-memory invocation counter).
- DB rows, versions, or business audit records remain unchanged.
- No event/queue/payment/email published.
- No session SecurityContext created holding an authenticated principal after failure.
- No principal attributes/raw Bearer tokens leaked through responses, logs, or traces.

**Positive control test:** same endpoint with valid T_ORDERS, right scope/owner, proving the route actually works per policy. If every request returns 401 due to app bugs, negative-only tests pass falsely.

## 24. Caching decorator: reducing AS load without breaking correctness

Custom introspectors often need a **positive cache** to cut introspection latency. Yet a cached verified principal **does not become permanently valid**:

```mermaid
flowchart TD
    TOKEN["Bearer T"] --> KEY["HMAC fingerprint + trusted namespace"]
    KEY --> CACHE{"Cache record hợp lệ?"}
    CACHE -- "Hit + còn absolute TTL" --> POLICY["Re-check current RS aud/scope/objects"]
    CACHE -- "Miss/expired" --> AS["AS introspection"]
    AS -- "active:true" --> TTL["Compute bounded absolute expiry"]
    TTL --> CACHEWRITE["Cache verified projection theo policy"]
    CACHEWRITE --> POLICY
    AS -- "active:false" --> DENY["BadOpaqueTokenException"]
    AS -- "timeout/5xx" --> FAIL["Verification unavailable; no principal"]
```

**Cache contract to test before code:**

| Condition | Expectation |
| --- | --- |
| First request T1, cache miss | Delegate invoked; verify metadata/aud |
| Second request T1 within TTL, same RS context | Cache hit allowed; still enforce token/domain policies |
| T1 positive cache past `exp` | Must not be used |
| T1 positive cache past revoke budget | Must not be used |
| T1 TTL expired, AS timeout | No stale-extend, no principal |
| T2 same `sub` yet different token string | Different key, do not reuse T1 |
| Same T1 at Billing with different expected aud | Do not reuse Orders policy projection |
| AS `active:false` | Short negative cache allowed, never positive |
| AS outage | Never negative-cache as `active:false` |
| Different key/payload schema version | Discard cache/revalidate, never deserialize blindly |

**Important:** If Redis is only an optimization, Redis outage + healthy AS can call AS directly. If Redis is also an **authoritative revocation ledger**, falling back to skip Redis can **bypass revocations**, so it must fail closed or use an equivalent authoritative verification source.

## 25. Cache keys: HMAC token fingerprint and context partitioning

Namespace model:

```text
CacheKey(
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  policyProjectionVersion,
  HMAC-SHA256(cacheKeySecret, opaqueAccessToken)
)
```

**Never store raw Bearer tokens in Redis keys, logs, or metrics**; raw tokens are credentials. The HMAC key must be an authorized lifecycle-managed secret; unkeyed hashes can raise correlation/guessing risk in certain profiles.

### Testing metadata partitioning

1. Orders and Billing introspect the same raw token with two caller credentials: AS may return **different metadata** per RFC 7662.
2. Two calls must not share cached principals/authorities when `expectedResourceId` differs.
3. If Orders/Billing accidentally share the **same introspection caller** via misconfiguration, the cache must still partition by `expectedResourceId`.
4. A new policy version must never read entries mapped under an older version.
5. Tokens T1 and T2 sharing `sub` yet differing in aud/scope/expiry must not collide on keys.
6. AS issuer A and issuer B sharing the same test token literal must remain namespaced apart.
7. Cached values have schema/provenance/absolute expiry verified before use. The HMAC key does not protect cache values themselves; use Redis ACL/TLS, codec validation, and MAC/AEAD when trust boundaries demand it.

**Never construct cache keys using `token.hashCode()` or `principal.getName()`**. `hashCode` has no security properties, and principals can be null/duplicated/renamed.

## 26. TTL, clocks, and testing expiration limits

When the AS returns `exp`, **RFC 7662 forbids caching the introspection response past token expiration**. Real systems also have **max cache TTL**, **revocation SLO budgets**, and **clock-skew safety**.

Definition:

```text
verifiedAt = instant AS evidence được chấp nhận
tokenExpiresAt = exp nếu bắt buộc trong AS profile
policyDeadline = verifiedAt + maxPositiveTtl
revokeDeadline = verifiedAt + cachePortionOfRevocationSlo
cacheDeadline = MIN(tokenExpiresAt - safetySkew,
                    policyDeadline, revokeDeadline)

cacheRemaining = MAX(0, cacheDeadline - clock.now())
Never reset cacheDeadline when read or retrying a write.
```

**Do not set cachePortionOfRevocationSlo equal to the entire SLO** and then add AS replica/event lag on top. Split the budget across cache, AS, events, clocks, and network.

### Unit test with fixed clock

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PositiveCacheExpiryTest {
    static boolean canUse(Instant deadline, Clock clock) {
        return deadline != null && Instant.now(clock).isBefore(deadline);
    }

    @Test
    void cacheIsInvalidAtAbsoluteDeadline() {
        Instant end = Instant.parse("2026-12-05T10:00:10Z");
        assertTrue(canUse(end,
            Clock.fixed(end.minusMillis(1), ZoneOffset.UTC)));
        assertFalse(canUse(end,
            Clock.fixed(end, ZoneOffset.UTC)));
        assertFalse(canUse(end,
            Clock.fixed(end.plusMillis(1), ZoneOffset.UTC)));
    }

    @Test
    void durationMustNotBeNegativeOrZeroForRedisPositiveSet() {
        Instant end = Instant.parse("2026-12-05T10:00:10Z");
        Clock clock = Clock.fixed(end, ZoneOffset.UTC);
        Duration remaining = Duration.between(
            Instant.now(clock), end);
        assertTrue(remaining.isZero() || remaining.isNegative());
    }
}
```

**This test is a clock-policy example**, performing no Redis `SET` yet. Integration tests must check the real implementation computes **absolute deadline once**, computes TTL close to write time, and never extends across retries; if encoding takes time, adjust remaining time instead of adding fresh TTL.

**`exp` is an optional field in RFC 7662**, yet if the RS cannot satisfy cache expiration/revocation policies when `exp` is missing, disable positive caching or enforce an alternative contract; never assume tokens never expire.

## 27. Revocation with cache: testing state transitions instead of two isolated fake outcomes

```mermaid
sequenceDiagram
    autonumber
    participant C as Test client
    participant RS as Spring RS
    participant CACHE as Cache
    participant AS as Authorization Server test
    C->>RS: Bearer T_REVOKABLE
    RS->>AS: Introspect T_REVOKABLE
    AS-->>RS: active=true, aud=orders-api
    RS->>CACHE: Positive cache bounded TTL
    RS-->>C: Authorized if scope/object correct
    C->>AS: RFC7009 revoke / test AS action
    AS->>AS: Commit inactive state
    C->>RS: Bearer T_REVOKABLE again
    RS->>CACHE: Check expiry/invalidation
    CACHE-->>RS: Miss or valid residual evidence
    RS->>AS: Re-introspect when needed
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Measurements required:**

- Token `T_REVOKABLE` is **active** before revocation and rejected once AS/invalidation converges.
- If cache policy allows a stale window, measure time from **AS revoke commit to last RS denial**, against the approved revoke SLO.
- Do not reset positive TTL on repeated requests.
- Do not cache AS timeouts as negative `active:false`.
- **Do not use another token T2 of the same user** to satisfy the T1 revocation test.
- Do not assume revoking the original token automatically revokes every exchanged token or refresh family unless AS policy specifies it.
- Negative cache, if enabled, has short bounds and proper context partitioning.

**Separate TTL tests and authorization tests:** A token cached active by the RS with valid audience can still be denied by domain authorization when owner/tenant changes. Never cache “allowed to view order-42” as a permanent property of a token.

## 28. Race: AS returns active before revocation yet cache writes after invalidation

An important test for custom caching introspectors:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as AS
    participant E as Revoke event consumer
    participant REDIS as Redis
    participant B as RS pod B
    A->>AS: introspect(T1)
    AS-->>A: active=true (response bị giữ trước cache write)
    AS->>AS: revoke(T1) committed
    AS-->>E: signed/trusted revoke event
    E->>REDIS: generation++ and invalidate/tombstone
    A->>REDIS: Late positive SET(T1)
    Note over REDIS: SET cần CAS + same-generation check
    B->>REDIS: Lookup T1
    REDIS-->>B: No resurrected positive cache
```

**Tests ensuring strong invalidation** should coordinate via latches/barriers:

1. A reads `generation=g0` and calls AS, blocking right after the AS active response.
2. Test emits revoke event; consumer atomically updates `generation=g1` and tombstone.
3. Let A attempt to write cached positive with `g0`.
4. Write must be rejected by CAS/fencing, never resurrecting `active:true`.
5. B must not read the stale positive after the event has been applied.

**Limitation:** distributed locks reduce cache stampedes yet **do not replace generation/CAS**; Redis failover or event propagation lag can cause stale windows beyond intent without absolute TTLs/authoritative ledgers. Tests must reflect actual system conditions, never claiming instant consistency when using async invalidation.

## 29. AS outage, circuit breaker, and retry: custom introspectors must never fail-open

**Failure matrix:**

| Dependency condition | Test input | Outcome |
| --- | --- | --- |
| AS healthy, active true | T_ORDERS | Verified + policy |
| AS healthy, active false | T_REVOKED | BadOpaqueTokenException → 401 |
| AS returns HTTP 401 due to wrong RS caller secret | T_UNVERIFIED | No token verdict, dependency error |
| AS HTTP 429/500/503 | T_UNVERIFIED | No principal; bounded retry/backoff |
| AS connect timeout | T_UNVERIFIED | No principal |
| AS read timeout | T_UNVERIFIED | No principal |
| AS TLS hostname mismatch | T_UNVERIFIED | Never disable TLS hostname verification |
| Circuit breaker OPEN | Cache miss | No new AS calls, no principal |
| Circuit breaker OPEN | Unexpired positive cache matching policy | May use verified evidence, still check aud/scope/object |
| Redis cache down, AS healthy | Cache miss | Direct AS if cache is optimization only |
| Redis cache down, AS down | Cache miss | Fail-closed |
| Cache TTL expired, AS down | T_ORDERS | No infinite stale-while-revalidate |
| Retry request to untrusted AS B | Token issuer A | **Never** send raw token to AS B |

**Do not catch all exceptions and throw `BadOpaqueTokenException`**. AS outages need different alerts/metrics from invalid tokens. **Nor return an anonymous authenticated principal** to rescue availability; that is a fail-open path.

### Fallback failure unit test

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectorFailClosedTest {
    @Test
    void delegateTimeoutNeverProducesDefaultPrincipal() {
        OpaqueTokenIntrospector timedOut = token -> {
            throw new OAuth2IntrospectionException("timeout");
        };
        var underTest = new AudiencePolicyIntrospector(
            timedOut, "orders-api");
        assertThrows(OAuth2IntrospectionException.class,
            () -> underTest.introspect("T_UNKNOWN_STATE"));
    }
}
```

**Integration tests** must also check HTTP status/challenge mapping per Spring version. Dependency failures may need a custom `AuthenticationEntryPoint` to return 503; never guess framework defaults and never turn AS HTTP 401 into user logout.

## 30. Schema validation: JSON `active`, `aud`, `scope`, and attribute types

Custom introspectors must not **compensate for AS data errors with high-privilege defaults**.

| AS stub payload | What to prove |
| --- | --- |
| `{"active":false,"scope":"orders.admin"}` | Create no principal, regardless of scope |
| `{"active":true,"aud":"orders-api"}` | Audience OK, grants no authorities automatically |
| `{"active":true,"aud":"billing-api","scope":"orders.read"}` | Reject wrong audience |
| `{"active":true,"aud":null}` | Reject if aud mandatory |
| `{"active":true,"aud":[]}` | Reject |
| `{"active":true,"aud":["orders-api",null]}` | Reject malformed |
| `{"active":"true","aud":"orders-api"}` | Reject protocol violation if decoder is not strict |
| `{"active":1,"aud":"orders-api"}` | Reject non-Boolean active |
| `{"active":true,"scope":123}` | Reject malformed scope if converter requires scope contract |
| `{"active":true,"exp":0}` | Token expired per time policy |
| `{"active":true,"aud":"orders-api-v2"}` | No substring match |
| `{"active":true,"scope":"ROLE_ADMIN"}` | Does not auto-create Spring `ROLE_ADMIN` |
| AS returns HTML HTTP 200 | Protocol failure, no principal |
| AS returns empty HTTP 200 | Protocol failure, no principal |

**Some HTTP/JSON codecs may coerce types** (`"true"` → Boolean, number → String) depending on config. Test with a **real AS stub** to learn **actual parser behavior**. If strict validation is required, tighten decoder/schema checks; do not merely test a fake principal that already has the right types.

**SSRF defense:** AS introspection endpoints must come from **trusted config**. Custom introspectors must never take an `iss` URL or endpoint from request headers and open HTTP connections to it. With opaque tokens, never self-decode payloads to pick an issuer like JWT.

## 31. Multi-RS tests: the same token may return different metadata per caller

Per RFC 7662, an AS **may vary its introspection response by protected resource caller**. For example:

```text
Token T1; audience chỉ orders-api.
Orders introspection client -> AS active=true, aud=orders-api.
Billing introspection client -> AS active=false.

Một AS policy khác có thể trả:
Billing introspection client -> AS active=true, aud=orders-api.
=> Billing custom guard bắt buộc reject.
```

**Both AS profiles must be tested per contract**:

1. Orders T1 active true, right audience → may proceed to scope/object.
2. Billing T1 active false → deny, do not assume token is globally revoked.
3. Billing T1 active true yet aud Orders → **custom Billing guard** denies.
4. Orders/Billing caller credentials and AS URIs are independent or properly authorized.
5. Orders' Redis cached positive must not give Billing a principal.
6. Multi-AS issuer mapping must never probe arbitrary ASs with a token.
7. Multi-audience tokens are accepted only if AS issuance/RS trust policy permits; membership alone is insufficient.

**RFC 8707 Resource Indicators** helps request tokens for a specific target `resource`; RFC 8693 Token Exchange can be used when service A needs to call B with a fresh audience-B token. **Never forward an audience-A token to B** and expect B to accept it just because A authenticated.

## 32. Sender-bound tokens: DPoP/mTLS proof lies outside `introspect()`

Opaque tokens may carry confirmation metadata:

- **DPoP (RFC 9449):** `cnf.jkt`; requests must carry a DPoP proof JWT with signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce when policy requires, and replay protection.
- **mTLS certificate-bound (RFC 8705):** `cnf["x5t#S256"]`; the request's verified TLS client certificate must match the thumbprint.

**Custom introspectors may forward verified `cnf`** yet **have not thereby verified PoP on the current HTTP request**. Bearer-only `opaqueToken()` config does not become a DPoP verifier automatically.

| Token state | Proof/certificate | Assertion |
| --- | --- | --- |
| active=true, right aud, valid DPoP proof | Verified | May proceed to scope/object |
| active=true, right aud, missing DPoP proof | Missing | Reject, never downgrade to plain Bearer |
| active=true, right aud, wrong `ath` | Wrong bound token | Reject |
| active=true, right aud, `htu` for Billing yet Orders request | Wrong target | Reject |
| active=true, right aud, replayed `jti` | Replay | Reject |
| active=true, wrong aud yet valid proof | Wrong audience | Reject |
| active=false yet valid DPoP proof | Inactive token | Reject |
| mTLS-bound token, cert mismatches `cnf` | Wrong proof | Reject |
| Client sends fake `X-Client-Cert` | Untrusted header | Reject |

**Avoid testing PoP solely with fake introspector principals**. Request-level validation through real filters/handlers, synthetic signing keys, and replay state are required. DPoP has its own authentication scheme/error semantics; do not force every PoP failure into generic Bearer `invalid_token` unless RFC/profile specifies it.

## 33. Custom introspector regression test matrix: 70 cases

| ID | Input / change to test | Expectation |
| --- | --- | --- |
| **CI-01** | Delegate AS active=true, Orders aud, read scope | Returns verified principal with `SCOPE_orders.read` |
| **CI-02** | Delegate active=false / `BadOpaqueTokenException` | No principal, invalid token |
| **CI-03** | Delegate `OAuth2IntrospectionException` from outage | Not converted to invalid token, no principal |
| **CI-04** | Delegate returns null | Does not become success |
| **CI-05** | Delegate active=true, Billing aud | Custom guard rejects |
| **CI-06** | Aud `orders-api-staging`, expected `orders-api` | No substring match |
| **CI-07** | Aud casing differs from contract | No arbitrary case-folding |
| **CI-08** | Aud is list containing valid Orders | Valid membership if multi-aud permitted |
| **CI-09** | Aud is list containing Billing only | Reject |
| **CI-10** | Aud list [Orders, number] | Reject malformed schema |
| **CI-11** | Aud list contains null/map | Reject malformed schema |
| **CI-12** | Aud field missing/null | Fail closed per policy |
| **CI-13** | Aud empty String/list | Fail closed |
| **CI-14** | Configured expected aud blank | Constructor/startup fails |
| **CI-15** | Multi-audience token, RS single-recipient policy | Reject despite containing Orders |
| **CI-16** | URI audience differs in port/path | Reject unless matching URI mapping |
| **CI-17** | Delegate invoked once on cache miss | `verify` exact raw synthetic token |
| **CI-18** | Wrong audience, delegate returns real principal | Delegate still invoked then rejected |
| **CI-19** | Delegate throws `BadOpaqueTokenException` | Wrapper propagates error class, no guest |
| **CI-20** | Delegate throws AS timeout exception | Wrapper propagates dependency failure |
| **CI-21** | Valid `orders.read` scope | Creates only `SCOPE_orders.read` |
| **CI-22** | Scope `billing.pay` not allowlisted at Orders | Creates no Billing authority |
| **CI-23** | Duplicated scopes | Authorities not duplicated beyond policy |
| **CI-24** | Missing scope | Grants no default permissions |
| **CI-25** | String/collection scope representations | Consistent mapping per AS contract |
| **CI-26** | Number/object/malformed collection scope | Reject schema per converter policy |
| **CI-27** | Scope “admin” not mapped to ROLE_ADMIN | No privilege escalation |
| **CI-28** | Delegate already returns out-of-allowlist permissions | Projection drops out-of-policy permissions |
| **CI-29** | Client Credentials token missing end-user `sub` | Never fakes user identity |
| **CI-30** | `client_id` distinct from RS introspection caller | Never confuses the two identities |
| **CI-31** | Tenant from header mismatches trusted token/context | Grants no privileges |
| **CI-32** | Principal attributes contain out-of-allowlist PII | Never leaked to controllers/logs per projection policy |
| **CI-33** | Provider receives `BadOpaqueTokenException` | Maps to `InvalidBearerTokenException` |
| **CI-34** | Provider receives non-Bad introspection failure | Maps to `AuthenticationServiceException` per version |
| **CI-35** | MockMvc request without Bearer | 401 Bearer challenge; custom introspector does not handle missing tokens |
| **CI-36** | MockMvc raw Bearer `T_REVOKED` | 401 invalid_token |
| **CI-37** | MockMvc raw Bearer wrong audience | 401/deny before handler |
| **CI-38** | `with(opaqueToken())` gives 200 yet custom bean broken | AS-stub/filter-chain test must catch it |
| **CI-39** | Production chain uses a different introspector bean | HTTP test/AS request spy catches it |
| **CI-40** | Multiple SecurityFilterChains with overlapping matchers | Test route does not bypass guard |
| **CI-41** | Token right aud/scope/owner | Positive control route can return 200 |
| **CI-42** | Token right aud yet missing write scope | 403, not disguised as 401 |
| **CI-43** | Token right aud/scope yet different object tenant | 403/404 domain policy |
| **CI-44** | Wrong aud POST yet DB/events still change | Regression fails |
| **CI-45** | AS POST form token field wrongly encoded | WireMock contract fails |
| **CI-46** | AS request uses wrong RS client credentials | Contract/auth failure alert |
| **CI-47** | AS HTTP 200 `active:false` | 401 invalid token |
| **CI-48** | AS HTTP 401 due to wrong RS caller secret | Dependency failure; not user token invalid |
| **CI-49** | AS HTTP 200 string `active` | No principal created, strict schema check |
| **CI-50** | AS HTTP 200 missing active | No principal created |
| **CI-51** | AS HTTP 200 malformed JSON/HTML | Protocol failure, no principal |
| **CI-52** | AS 429/500/503/TLS/timeout | Fail closed, bounded retries |
| **CI-53** | Redis cache hit verified Orders, valid policy | Usable, still checks operation/object |
| **CI-54** | Redis cached Billing metadata at Orders | Reject/wrong context |
| **CI-55** | Redis key by `sub` only | Test fails because another token can be reused |
| **CI-56** | Cached record differs in issuer/caller/resource | No reuse |
| **CI-57** | Cached record old policy version | Miss/revalidate, never reuse authority projection |
| **CI-58** | Positive cache past `exp` or TTL | Never used |
| **CI-59** | Positive cache hit extends TTL | Test fails, absolute deadline immutable |
| **CI-60** | AS timeout negative-cached as active:false | Test fails |
| **CI-61** | Token revoked then cache TTL expires | RS calls AS, sees inactive, rejects |
| **CI-62** | Late positive SET after revoke event | Generation/tombstone CAS blocks resurrection if fenced |
| **CI-63** | Redis outage, AS healthy and cache is optimization only | Direct introspection per policy |
| **CI-64** | Redis down and AS down | Create no Authentication |
| **CI-65** | Circuit breaker OPEN, cache miss | Create no Authentication |
| **CI-66** | Orders token sent to Billing | Billing rejects wrong audience |
| **CI-67** | Client `X-Issuer` points to attacker AS | Never probes/fetches token via untrusted URL |
| **CI-68** | Sender-bound token right aud yet wrong proof | DPoP/mTLS validator rejects |
| **CI-69** | Valid DPoP proof yet token active=false/wrong aud | Grants no permissions |
| **CI-70** | Error body/log/trace contains raw token, RS secret, or principal PII | Privacy/security regression fails |

**How to use the matrix:** each case specifies **setup**, **action**, **expected exception/HTTP**, **expected AS calls**, **expected cache effect**, and **expected domain side effect**. Never assert just an HTTP status and conclude policy works. For audience tests, intentionally set AS `active:true` with matching scope so the guard itself is the cause of rejection.

## 34. Property-based tests and mutation tests to catch strange paths

Fixed fixture tables cannot guarantee catching every data bug. For testing custom introspectors, property-based testing adds major value:

1. Any `aud` **not containing the exact expected audience** → must never return a principal.
2. Any `aud` list with a non-string/null item → reject per strict schema contract.
3. Any `active:false` from AS → build no Authentication even if response includes `sub`, `scope`, or `aud`.
4. Any AS outage on cache miss → create no principal.
5. Any client-declared resource/issuer → never alters trusted config/AS endpoints.
6. Any scope outside allowlist → never becomes a GrantedAuthority.
7. Any expired cache record or wrong caller/issuer/policy → never used.

Example fuzz data (never send to production AS):

```json
{"active":false,"aud":"orders-api","scope":"orders.admin"}
```

```json
{"active":true,"aud":["orders-api",null],"scope":"orders.read"}
```

```json
{"active":"true","aud":"orders-api","scope":"orders.read"}
```

### Mutation testing

| Simulated mutation | Which test catches it? |
| --- | --- |
| Delete audience guard | CI-05/CI-37/CI-39 |
| Replace `equals` with `contains` | CI-06 |
| Remove list item type check | CI-10/CI-11 |
| Add `ROLE_ADMIN` whenever any scope exists | CI-27/CI-28 |
| Catch all exceptions and return guest principal | CI-19/CI-20/CI-52 |
| Catch AS timeout and throw `BadOpaqueTokenException` | CI-20/CI-34/CI-48 |
| Allow request whenever AS HTTP status 200, skipping active check | CI-47 |
| Drop custom bean on deployment | CI-38/CI-39 |
| Change cache key to `sub` | CI-55 |
| Extend positive TTL on cache hit | CI-59 |
| Redis error → allow | CI-64 |
| DPoP token missing proof still takes Bearer path | CI-68 |

**Mutation tests must not escape system permissions**; run only with fake AS, synthetic tokens, and test data. A good mutation test makes the suite **fail at the exact right spot**, rather than causing random syntax exceptions.

## 35. Concurrent introspection, races, and performance tests

A custom introspector with caching, retries, HTTP connection pools, or bulkheads can fail under concurrent requests.

| Load/condition | Security check | Performance/availability check |
| --- | --- | --- |
| 100 requests same token, 10 pods | No wrong/expired principal used | Bounded AS calls if single-flight enabled |
| 100 requests two tokens same `sub` | No mixing scopes/aud | Do not key cache by subject |
| Multi-RS sharing Redis | No cross-caller/policy cache | Separate AS caller latency metrics |
| AS 429 on one RS | Do not cascade retries to other ASs | Backoff/bulkhead |
| Slow AS p99 | Timeouts do not fail-open | Thread/connection pools do not exhaust |
| Revoke during in-flight requests | Block stale fill per policy | Revocation SLO measured |
| Simultaneous cache flush across pods | Never drop validation | Thundering-herd protection |
| AS TLS certificate rotation | Never disable TLS verification | Health/error visibility |

**Never set arbitrary throughput thresholds**. Tests should record workload, AS response latency, cache TTL, topology, and approved SLOs. Security must remain intact under high load: **0 cross-resource accepted**, **0 fallbacks to default principals**, **0 unauthorized business writes**.

**Test concurrency deterministically:** use `CountDownLatch`/barriers to pin down ordering of AS responses, revoke events, cache SETs, and reads; avoid `Thread.sleep(2000)` and “hoping” races occur.

## 36. Auditing, metrics, and protecting secrets in custom introspector tests

Custom introspectors often attach telemetry; test **telemetry contents** because they easily capture raw access tokens:

```json
{
  "event": "oauth.introspection.admission",
  "resource_server": "orders-api",
  "as_cluster": "auth-cluster-a",
  "category": "wrong_audience",
  "outcome": "deny",
  "correlation_id": "req-test-417"
}
```

**Do not log**:

- Raw `Authorization: Bearer ...` or Basic introspection credentials.
- Introspection request body `token=...` and full response metadata.
- `sub`, email, tenant IDs, and `client_id` in metric labels without permission/justification.
- HMAC token fingerprint used as cache key in public logs.
- DPoP proof JWT, mTLS private/certificate material, or refresh tokens.

**Suggested metrics**:

| Metric | Bounded labels | Meaning |
| --- | --- | --- |
| `oauth_introspection_total` | RS, AS cluster, outcome enum | AS active/inactive/dependency failure |
| `oauth_introspection_latency_seconds` | RS, AS cluster | Latency/overload |
| `oauth_admission_denied_total` | reason enum: wrong_audience/malformed_claim | Policy denial |
| `oauth_cache_hits_total` | RS, positive/negative | Load/cache analysis |
| `oauth_verification_unavailable_total` | AS cluster, error class enum | AS outage separate from invalid token |
| `oauth_revocation_lag_seconds` | Region, service | Revoke convergence speed |
| `oauth_authorization_denied_total` | route template, reason enum | Post-authn scope/object denial |
| `oauth_sensitive_logging_violation_total` | component enum | Redaction regression |

**Do not put tokens, user IDs, or raw URL queries in metric labels**: it causes both high cardinality and credential/PII exposure. Log-capture/response-body tests must scan for redaction without putting production secrets into tests.

## 37. CI/CD: testing in the right order and defining security gates

A suggested test pipeline:

```text
PR fast:
  1. Pure unit: audience/schema/authority projection
  2. Interaction: Mockito correct delegate and error propagation
  3. Provider: invalid vs AS-unavailable exception mapping

PR integration:
  4. MockMvc raw Bearer + SecurityFilterChain
  5. WireMock AS active true/wrong aud and active false
  6. WireMock AS caller HTTP 401, 429/5xx, malformed response
  7. HTTP challenge/authorization + no domain side effects

Pre-release/nightly:
  8. Multi-RS and multi-AS trusted caller contracts
  9. Redis cache context, absolute TTL, revoke transition and stale-fill race
 10. Gateway/header spoofing and service-to-service token forwarding
 11. DPoP/mTLS sender proof tests if relevant
 12. Outage/chaos/load and private telemetry/log redaction
```

**Minimum mandatory when modifying custom introspectors:** CI-02, CI-05, CI-17, CI-19, CI-20, CI-21, CI-27, CI-34, CI-37, CI-39, CI-47, CI-48, CI-52, CI-55, CI-60, CI-64, CI-70, plus a positive control with valid audience/scope/owner.

**Isolate test fixtures:** Use synthetic tokens/internal AS stubs, test secrets via CI secret config, never production users. Isolate Redis namespaces; reset WireMock stubs/journal and bean state; keep AS caller credentials distinct per RS. Tests must not depend on execution order or a global mutable cache.

## 38. Runbook: custom introspector tests green yet production fails

### Step 1 — Identify which test layer is “green”

Check whether the suite only uses `with(opaqueToken())` (controller-level) or runs **raw HTTP Bearer** through the filter. If the custom introspector was not called, that is not yet a token-verification test.

### Step 2 — Check beans and SecurityFilterChain

Verify which `OpaqueTokenIntrospector` the app actually binds, whether `SecurityFilterChain` matchers/orders overlap, whether any DSL `.introspector(...)` bypasses the custom bean, or whether a test `@Primary` masks broken configuration.

### Step 3 — Separate AS responses from RS policy

Use an AS stub returning **`active:true`, sufficient scope, yet wrong `aud`** to test the guard. Use `active:false` separately to test inactive. Use AS HTTP 401 separately to test RS caller credentials. **Never lump everything into “401 means right”.**

### Step 4 — Check exceptions/authority mapping

Does custom code catch `Exception` and return a guest principal or turn timeouts into `BadOpaqueTokenException`? Does the scope converter map `admin` to `ROLE_ADMIN`? Are principal `sub`/`client_id`/tenant misassigned?

### Step 5 — Check cache, gateway, and issuer

Does the cache key include issuer/RS caller/expected resource/policy? Do positive entries expire past `exp`/TTL? Are there late-writes-after-revoke? Does the gateway turn user-supplied `X-Audience`/`X-Authenticated-User` into trust? Can the AS URL be changed via request headers?

### Step 6 — Contain, regress, and communicate

Restore fail-closed policy, fix wiring/secrets/caching, and bound blast radius by issuer/RS/tenant. If credentials leaked, revoke/rotate per authority. Write a **negative regression** reproducing the exact bug with synthetic tokens and asserting zero side effects. Never put raw access tokens/secrets into incident tickets.

## 39. Pre-production custom introspector review checklist

- [ ] `OpaqueTokenIntrospector` returns principals only upon verified AS results/valid contexts.
- [ ] Custom code does not self-decode opaque tokens as JWTs or trust token prefixes.
- [ ] Positive control exists: valid aud/scope/owner actually works.
- [ ] AS active:true + wrong aud exists; guard rejects independently of AS inactive test.
- [ ] `aud` string/list exact match, no substring/implicit case-folding.
- [ ] Missing/null/malformed `aud` fails closed when profile requires.
- [ ] Multi-audience tokens tested per AS/RS recipient-set policy, not just list membership.
- [ ] `scope` becomes GrantedAuthority per allowlist, never auto-adding roles/admin.
- [ ] Client Credentials, end-user token, tenant, and actor semantics tested separately.
- [ ] Fake/Mockito unit tests prove delegate receives exact token and right call count.
- [ ] `BadOpaqueTokenException` propagates properly; outages never become success or invalid user tokens.
- [ ] Provider mapping `InvalidBearerTokenException`/`AuthenticationServiceException` tested per Spring version.
- [ ] HTTP tests use real Bearer headers rather than relying solely on `with(opaqueToken())`.
- [ ] Custom bean is used by the actual `SecurityFilterChain`, including across multiple beans/chains.
- [ ] WireMock AS stub actually receives HTTP POST and exact RS caller test credentials.
- [ ] AS active:false, active:true wrong aud, AS HTTP 401 caller auth, timeout, and malformed JSON all have tests.
- [ ] Wrong tokens neither invoke controllers nor produce DB/event/payment side effects.
- [ ] Missing scope is authorization 403; object denial follows business policy, unmixed with token 401.
- [ ] Cache key separates trusted issuer, RS caller, expected resource, policy version, HMAC token fingerprint.
- [ ] Positive cache never exceeds `exp`/revocation TTL; negative cache never stores outages as inactive.
- [ ] Redis failover/revoke races/outages tested when using distributed cache.
- [ ] No SSRF/probing multiple ASs with raw tokens; introspection URL from trusted server config.
- [ ] DPoP/mTLS tokens checked for per-request sender proof, not just cached `cnf`.
- [ ] Logs/bodies/metrics redact tokens, secrets, PII, and caller-private metadata.
- [ ] Unit/component/AS-stub/E2E/chaos tests have clear owners, CI gates, and runbooks.

## 40. Self-check questions

1. Where does `OpaqueTokenIntrospector` sit in the Bearer authentication pipeline?
2. Why does a passing `with(opaqueToken())` test not prove a custom introspector works?
3. In a wrong-audience test, should the AS stub return `active:false` or `active:true + wrong aud` to isolate the guard?
4. How does `BadOpaqueTokenException` differ from non-Bad `OAuth2IntrospectionException`?
5. Does AS HTTP 401 from wrong RS secret mean the user token is inactive?
6. When is a custom introspector allowed to return `OAuth2AuthenticatedPrincipal`?
7. Does `aud=["orders-api","billing-api"]` matching Orders always mean it is permitted?
8. Why doesn't `scope=orders.read` replace audience validation?
9. What does Mockito `verify(delegate).introspect(token)` prove and not prove?
10. How do provider unit tests differ from HTTP entry point tests?
11. If an app has two `SecurityFilterChain`s, what wiring mistake can bypass the guard?
12. What must be verified besides HTTP 401 to prove zero business side effects?
13. How can a scope converter lead to privilege escalation?
14. Why isn't end-user `sub` automatically equal to OAuth `client_id` or RS introspection client ID?
15. What cross-resource bugs can a cache key based on `sub` or token HMAC alone cause?
16. Why keep an absolute deadline on cache entries instead of extending TTL on every hit?
17. How are latches/barriers used to reproduce stale cache fills after a revocation event?
18. On AS timeout with expired positive cache, may RS create a default principal?
19. Where is DPoP proof validated and why is `cnf.jkt` from introspection insufficient?
20. Why must introspection URLs never be taken from request `X-Issuer`?
21. What three pieces of evidence prove a WireMock AS-stub test actually ran the custom wrapper?
22. Which mutation tests catch a developer removing a guard or changing `equals` to `contains`?
23. Why can logging raw tokens/RS Basic headers in unit tests become a dangerous production habit?
24. When upgrading Spring Security, which APIs/mappings need test reruns?
25. Outline a minimal test chain from unit, provider, HTTP filter to AS HTTP stub for a custom introspector.

**Takeaway:** **Testing custom introspectors must verify the real implementation at the right trust boundary**, not just fake `Authentication` in controllers. With OAuth 2.0 opaque access tokens, the **AS-backed delegate verifies the token**, custom policies check **audience, authority projection, and context**, and only then does Spring Security allow authentication/authorization. **AS `active:false`, wrong audience, malformed metadata, expired/revoked tokens, or unavailable verification must never create valid principals**; yet AS errors must never be disguised as invalid user tokens. A reliable suite requires **unit + Mockito interaction + provider + real Bearer MockMvc + WireMock AS-stub + cache/revocation/outage/PoP tests** and assertions of **zero business side effects** on rejected paths.

**Standards and references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, sections 2–3 on headers/challenges: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, sections 2.2, 2.3, 4, and 5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*, section 15.5.2 and WWW-Authenticate: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security API — *OpaqueTokenAuthenticationProvider*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html
- Spring Security API — *BearerTokenAuthenticationEntryPoint*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- WireMock — *Stubbing*: https://wiremock.org/docs/stubbing/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
