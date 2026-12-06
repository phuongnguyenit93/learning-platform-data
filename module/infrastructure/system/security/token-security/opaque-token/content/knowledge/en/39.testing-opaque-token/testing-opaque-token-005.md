# Testing Audience

In OAuth 2.0, an **access token** must not only be valid, it must also be **issued for use at the right target resource**. The **audience (`aud`)** attribute answers the question: *“Which Resource Server is this token intended for?”* A token intended for `billing-api` may be `active:true`, contain the `orders.read` scope, and belong to a valid user, yet the **Orders API must still reject it** if the token was not issued for `orders-api`.

With an **opaque access token**, the Resource Server (RS) does not read and verify payload signatures directly as with a JWT. The RS usually queries the **Authorization Server (AS)** via **RFC 7662 Token Introspection**; the response may include `active`, `aud`, `scope`, `client_id`, `sub`, `exp`, and `cnf` depending on the AS profile. **Audience testing** must prove both layers: **the AS verifies the token** and **the RS enforces its own audience policy**, even when the AS returns `active:true` for a wrong-audience token or multiple RSs share an AS/cache.

This lesson belongs to the **Testing opaque token** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: learning opaque token mechanisms in OAuth 2.0, JWT differences, validity verification via introspection, scope, audience, expiration, revocation, caching, and resilience. The content focuses deeply on **audience testing** from unit tests to HTTP integration, cross-resource, gateway, token exchange, and fault injection; there are no additional SPECIAL_NOTEs. Examples are written for **Java/Spring Security Servlet + Spring Boot/JUnit 5/WireMock**; verify against your used version's APIs before building in QA.

> **Core invariant:** The RS only constructs a usable authentication when the token is **verified by a trusted AS**, still valid, and has the **right audience for the RS per contract**. `active:true`, valid `scope`, matching `sub`, or looking “genuinely opaque” **cannot substitute for checking audience**. Without audience evidence under the enforced profile, **fail closed**—never infer from client-sent `Host` or `X-Audience`.

## 1. Lesson goals and success criteria

After this lesson, learners can:

1. Distinguish `aud`, `scope`, `issuer`, `client_id`, `sub`, tenant, and object ownership.
2. Understand `aud` from introspection as AS-issued metadata, whereas **expected audience** is the RS's trusted policy.
3. Design token fixtures for valid audience, wrong audience, multi-audience, missing/malformed `aud`, and inactive tokens.
4. Write an `OpaqueTokenIntrospector` decorator checking **exact match** for `aud` as a string or collection.
5. Unit test the audience guard and verify invalid-token exceptions are **not confused** with an AS outage.
6. Run MockMvc through **BearerTokenAuthenticationFilter** with real HTTP tokens to catch wiring bugs.
7. Use WireMock/AS stubs returning `active:true + wrong aud` to prove the **RS, not just the AS**, rejects it.
8. Execute a cross-test matrix across Orders, Billing, Inventory, and multi-resource tokens.
9. Test gateways, service-to-service token forwarding, RFC 8707 Resource Indicators, and RFC 8693 Token Exchange.
10. Verify cache partitioning by issuer/RS caller/resource, token revocation/expiration, DPoP/mTLS, and fail-closed behavior.

**A passing test relies on more than HTTP status.** For a negative audience case, verify:

- The AS stub actually returned **`active:true` with a different `aud`** to isolate the audience check.
- The RS returns a rejection per contract (usually 401 Bearer `invalid_token`), not a 404 route error or AS connection error.
- The controller/domain service does not run, with zero database side effects.
- No cached principal is shared across the wrong RS/caller; no raw tokens or introspection secrets are logged.

## 2. What is audience and how does it differ from scope?

| Attribute | Question | Example | Who verifies? |
| --- | --- | --- | --- |
| **Audience `aud`** | Which Resource Server is the token for? | `orders-api` | RS compares against trusted expected resource ID |
| **Scope `scope`** | Within the right resource, what can it do? | `orders.read` | RS checks per-operation authority |
| **Issuer / AS trust** | Which AS has authority to recognize the token? | `issuer-orders` | RS routing/trust configuration |
| **Subject `sub`** | Whom does the token represent, if anyone? | `user-42` | RS applies principal semantics |
| **OAuth `client_id`** | Which client was issued the token? | `sales-portal` | RS/AS per client policy |
| **RS introspection caller** | Which service is allowed by AS to introspect? | `orders-rs-introspection` | AS authenticates RS caller |
| **Tenant / owner** | Who is allowed to read a specific order? | `tenant-a` | Service/domain database |
| **Sender constraint `cnf`** | Which key/certificate is the token bound to? | `cnf.jkt` | RS verifies DPoP/mTLS proof per request |

**Audience is not scope.** A token with `scope=orders.read` yet `aud=billing-api` is still **not a valid credential for Orders**. Likewise, a token with `aud=orders-api` yet lacking `orders.write` cannot POST order updates.

**Audience is also not always identical to `Host`/hostname.** An AS may map `resource=https://api.example.test/orders` to logical audience identifier `orders-api`. Tests must use the **agreed AS–RS mapping**, not guess literals from URLs or hostnames.

## 3. Why is audience checking still needed with opaque tokens?

An opaque token is usually just a hard-to-guess string. You cannot verify audience like this:

```java
// SAI: opaque token không bắt buộc là JWT có payload JSON.
String[] parts = rawToken.split("\\.");
String aud = decodeBase64(parts[1]).get("aud");
```

Right flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Authorization Bearer T
    RS->>AS: POST /introspect T + RS client credential
    AS-->>RS: 200 active=true, aud=billing-api, scope=orders.read
    RS->>RS: Expected audience orders-api?
    RS-->>C: 401 invalid_token (wrong resource)
    Note over RS: Không chạy Orders business handler
```

**RFC 7662** defines `active` as a required Boolean and `aud` as optional response metadata. If the RS's AS profile **does not return `aud`**, tests must not invent a value and let it pass. There are two valid paths per contract:

- Agree that the AS always supplies the required audience to the RS; when missing, reject per policy.
- Have **equivalent evidence from the authoritative AS**, e.g., an introspection endpoint/caller policy that only returns active for tokens intended for that resource; you must **test the contract** and prove it cannot be bypassed rather than arbitrarily skipping the check.

**Do not assume every AS rejects wrong-audience tokens at introspection.** An AS may return `active:false` for a caller not allowed to see the token, or return `active:true` with `aud` and leave policy enforcement to the RS.

## 4. Three-Resource-Server model sharing an Authorization Server

E-commerce system example:

```mermaid
flowchart LR
    CLIENT["OAuth Client: sales-portal"] --> GW["API Gateway"]
    GW --> ORD["Orders RS aud=orders-api"]
    GW --> BILL["Billing RS aud=billing-api"]
    GW --> INV["Inventory RS aud=inventory-api"]
    ORD -->|"orders-rs introspection credential"| AS["Trusted Authorization Server"]
    BILL -->|"billing-rs introspection credential"| AS
    INV -->|"inventory-rs introspection credential"| AS
    ORD --> C[("L2 cache: partitioned")]
    BILL --> C
    INV --> C
    AS --> DB[("AS authoritative token/grant state")]
```

| RS | Expected audience | Sample route | Allowed scope | Domain authorization |
| --- | --- | --- | --- | --- |
| **Orders** | `orders-api` | `GET /api/orders/42` | `orders.read` | Order owner/tenant |
| **Billing** | `billing-api` | `GET /api/invoices/55` | `billing.read` | Payer/invoice tenant |
| **Inventory** | `inventory-api` | `GET /api/stock/sku-100` | `inventory.read` | Warehouse/region |

**Test both the “right” and “wrong” directions:** `T_ORDER_READ` at Orders may be allowed; that same token at Billing **must be rejected**, even though both use the same AS. If Billing receives AS active:true for that token, the **Billing guard** must block it.

## 5. Trust boundaries and audience confusion threat model

| Asset to protect | What can an attacker do? | Blocking test |
| --- | --- | --- |
| Opaque bearer T_ORDERS | Replay token against Billing | Wrong audience reject |
| Introspection RS credential | Misuse Orders credential for Billing | Caller isolation |
| API gateway route | Alter path/Host/Header to route token to another backend | Backend audience policy |
| Shared Redis introspection cache | Orders positive cache reused by Billing | Context key/payload isolation |
| Multi-AS routing | Send fake `X-Issuer`, forcing RS to query rogue AS | Trusted issuer registry |
| Service-to-service forwarding | Orders forwards Bearer to Inventory | Inventory audience check/token exchange |
| Multi-audience token | Token leaked from RS A used at RS B listed in `aud` | AS/RS multi-resource policy, least privilege |
| Custom claims/authorities | Treat `scope` or `sub` as a false protection layer | Audience check before authorization |
| AS timeout/Redis outage | Fall back without checking audience | Fail-closed |
| Sender-bound access token | Proof for one host used on another host | DPoP `htu`/mTLS certificate proof |

**Bearer token theft is not “cured” merely by opaque format.** Anyone holding the token can try replaying it at another RS; audience restriction limits the reuse blast radius, yet **does not replace sender constraints, token confidentiality, and object permissions**.

## 6. Designing audience fixtures: both negative and positive

| Synthetic token | `active` | `aud` from AS | `scope` | Meaning |
| --- | --- | --- | --- | --- |
| `T_ORDERS_READ` | true | `orders-api` | `orders.read` | Positive at Orders |
| `T_BILLING_READ` | true | `billing-api` | `billing.read` | Positive at Billing, negative Orders |
| `T_INVENTORY_READ` | true | `inventory-api` | `inventory.read` | Positive Inventory |
| `T_ORDERS_WRONG_SCOPE` | true | `orders-api` | `billing.read` | Right audience, wrong scope |
| `T_ORDERS_WRONG_AUD` | true | `billing-api` | `orders.read` | “Right-named” scope yet wrong audience |
| `T_MULTI_AUD` | true | [`orders-api`, `billing-api`] | `orders.read billing.read` | Multi-audience per policy |
| `T_AUD_MISSING` | true | no `aud` | `orders.read` | Missing claim |
| `T_AUD_EMPTY` | true | `""` or [] | `orders.read` | Empty audience |
| `T_AUD_SUBSTRING` | true | `orders-api-v2` | `orders.read` | Must not partial-match |
| `T_AUD_MALFORMED` | true | number/object/mixed list | `orders.read` | Strict schema |
| `T_UNKNOWN` | false | unnecessary | unnecessary | Do not let audience check accept inactive token |
| `T_REVOKED` | false | unnecessary | unnecessary | Revoked |
| `T_EXPIRED` | false or true with past `exp` per profile | Orders or other | `orders.read` | Expiry |
| `T_CLIENT_CREDENTIALS` | true | `orders-api` | `orders.sync` | Service client does not impersonate user |
| `T_DPOP_ORDERS` | true | `orders-api` | `orders.read` | Requires independent DPoP proof |

**Use unique synthetic tokens and metadata from the AS stub**; never embed audience in the token string for the application to parse itself. The name `T_ORDERS_READ` is solely for the test runner to identify intent; the RS must never “read” that name as trusted metadata.

**If the AS uses caller-specific introspection:** the same token can yield `active:false` at Billing and `active:true` at Orders. That test is **different** from needing the AS to return `active:true + wrong aud` to verify the guard inside the RS.

## 7. Cross-resource check table: trying every token against every RS

Assuming official AS policy permits `T_MULTI_AUD` at two resources and endpoints have compatible object fixtures.

| Token / endpoint | Orders GET | Orders POST | Billing GET | Billing PAY | Inventory GET |
| --- | --- | --- | --- | --- | --- |
| **T_ORDERS_READ** | **ALLOW** | 403 missing `orders.write` | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_BILLING_READ** | REJECT wrong aud | REJECT wrong aud | **ALLOW** | 403 missing `billing.pay` | REJECT wrong aud |
| **T_INVENTORY_READ** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | **ALLOW** if domain policy passes |
| **T_ORDERS_WRONG_SCOPE** | 403 missing read | 403 missing write | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_ORDERS_WRONG_AUD** | REJECT wrong aud | REJECT wrong aud | 403 missing Billing scope | 403 missing pay | REJECT wrong aud |
| **T_MULTI_AUD** | **ALLOW** | 403 missing write | **ALLOW** | 403 missing pay | REJECT wrong aud |
| **T_AUD_MISSING / T_AUD_EMPTY** | REJECT | REJECT | REJECT | REJECT | REJECT |
| **T_UNKNOWN / T_REVOKED** | 401 inactive | 401 inactive | 401 inactive | 401 inactive | 401 inactive |

**“REJECT wrong aud” does not always observe the same AS payload.** When the AS returns `active:false` for the wrong caller, the RS rejects before reading `aud`; when the AS returns `active:true` with wrong `aud`, the RS guard must reject. Publicly, **401 Bearer `invalid_token`** is commonly used, whereas **403** is usually reserved for tokens already accepted for the resource yet lacking operation scope.

**Audience tests must assert the right cause:** to test the guard, the AS stub must return **active=true** with **wrong aud**; if the AS returns inactive up front, the test only proves inactive handling.

## 8. `aud` can be a string or a list — never use substring

Metadata shapes:

```json
{"active": true, "aud": "orders-api", "scope": "orders.read"}
```

```json
{"active": true, "aud": ["orders-api", "billing-api"], "scope": "orders.read billing.read"}
```

Cases that **must be rejected by schema**:

```json
{"active": true, "aud": "orders-api-v2", "scope": "orders.read"}
```

```json
{"active": true, "aud": ["orders-api", 123], "scope": "orders.read"}
```

**Recommended rules:**

1. If `aud` is a String: compare **`expectedAudience.equals(actualAudience)`**.
2. If a Collection<String>: validate **every element has the right type**, then check containment of the **exact element**; do not cast lists unconditionally.
3. Never use `String.contains`, keyword-matching regexes, or arbitrary space-splitting on audience identifiers.
4. Never case-fold/normalize arbitrarily; audience identifiers must be compared per the **AS–RS contract**.
5. If missing, empty, number, map, null, or mixed-type list: **fail closed** when audience is required.
6. If the AS profile uses **URIs as audiences**, compare URIs per explicitly defined canonicalization policy, **never stripping path/port or wildcarding hosts**.

Examples:

```text
expected = orders-api
actual   = orders-api-v2
=> REJECT

expected = orders-api
actual   = ["orders-api", "billing-api"]
=> MATCH về mặt audience, nhưng vẫn phải kiểm multi-audience policy

expected = orders-api
actual   = ["orders-api", 123]
=> REJECT malformed metadata
```

**“Matching one element” does not mean allowing every multi-audience token.** A dedicated policy may forbid multiple recipients on sensitive operations. Test **both membership and recipient-set policy**.

## 9. RFC 7662: introspection metadata can depend on the RS caller

An AS introspection endpoint can **scope responses by Resource Server caller**. For the same token T, the AS may return:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-test-credential>
Content-Type: application/x-www-form-urlencoded

token=T_ORDERS_READ

HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"aud":"orders-api","scope":"orders.read","sub":"user-42"}
```

When **Billing** introspects the same token using its own caller:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

This is a **valid AS policy** if Billing is not permitted to know about that token. **RFC 7662** permits `active:false` when the introspection caller is not authorized to view the token, without requiring the AS to disclose further details. Do not infer “token globally revoked” when one RS caller receives `active:false`.

**Tests must verify:**

- Orders uses the `orders-rs-introspection` credential; Billing uses `billing-rs-introspection`.
- If Billing's caller credential is wrong and the AS returns **HTTP 401**, that is an **RS caller authentication failure**—distinct from `HTTP 200 active:false`.
- Billing must not “retry with Orders' credential” to fetch token data.
- Orders' cache records **must not be reused** for Billing; introspection metadata can differ by caller/RS policy.
- Both a positive test (Orders AS active:true) **and** a negative test (Billing AS active:true yet wrong aud) are needed to verify both layers.

## 10. RFC 8707 Resource Indicators: checking audience at issuance time

**Resource Indicators for OAuth 2.0 (RFC 8707)** defines the `resource` parameter indicating the target protected resource when requesting a token.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <test-oauth-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders
```

The AS may map URI `https://api.example.test/orders` to `aud=orders-api`. **Not every AS uses the literal resource URI as `aud`**, and not every AS supports RFC 8707. Issuance contract tests must define the mapping and authorization policy.

| Token request | Expected AS behavior | Expected RS behavior |
| --- | --- | --- |
| `resource=.../orders` + `orders.read` | Issue token scoped to Orders if client authorized | Orders continues scope/object; Billing denies |
| `resource=.../billing` + `billing.read` | Issue token scoped to Billing | Billing continues; Orders denies |
| `resource=.../unknown` | Reject `invalid_target` if target is disallowed by AS | No “all resources” token |
| `resource=.../orders` + `billing.pay` | Reject combination if disallowed by policy | Never auto-accept because scope string matches name |
| Two `resource` parameters | AS applies multi-resource issuance policy | RS applies exact recipients policy |
| Client not allowed to request Billing | AS denies resource/grant | Do not leak token with Billing audience |

**Do not test only that the AS returns some access token string.** For opaque tokens, introspect the issued token, verify AS metadata matches the target, and then call both right and wrong Resource Servers.

## 11. Distinguishing a “right-audience” token from an “operation-authorized” token

Example token:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42",
  "client_id": "sales-portal"
}
```

**A logical verification sequence:**

```mermaid
flowchart TD
    REQ["Bearer token request"] --> INT{"AS verified active?"}
    INT -- "Không" --> I401["401 invalid_token"]
    INT -- "Không thể xác minh" --> AVAIL["No Authentication; dependency failure"]
    INT -- "Có" --> AUD{"aud matches trusted expected resource?"}
    AUD -- "Không" --> I401
    AUD -- "Có" --> EXP{"exp/nbf/issuer/binding policy passed?"}
    EXP -- "Không" --> I401
    EXP -- "Có" --> SCOPE{"Scope phù hợp endpoint?"}
    SCOPE -- "Không" --> A403["403 insufficient_scope"]
    SCOPE -- "Có" --> TEN{"Đúng tenant/object owner?"}
    TEN -- "Không" --> D403["403/404 domain policy"]
    TEN -- "Có" --> OK["Execute business handler"]
```

**Do not use a 403 result to prove the audience check ran.** If a token has the wrong audience **and** wrong scope, the RS might return 403 from checking scope first while the audience guard was never invoked. To test accurately, create a token with wrong aud yet the “right” scope for the operation, AS active:true; then the **audience guard must be the reason for denial**.

**Limit public diagnostics:** do not return “this token belongs to billing-api” in error details; return Bearer `invalid_token` or a generic denial per contract, and audit internally using data-minimized categories.

## 12. Java: writing a fail-closed AudienceCheckingIntrospector

Spring Security Servlet provides the `OpaqueTokenIntrospector` interface. You can wrap the AS delegate introspector to enforce audience policy:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !matches(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Invalid token for resource");
        }
        return verified;
    }

    private boolean matches(Object rawAudience) {
        if (rawAudience instanceof String one) {
            return expectedAudience.equals(one);
        }
        if (rawAudience instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String str) || str.isBlank()) {
                    return false; // Không chấp nhận list sai kiểu.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // Missing/unknown/malformed => fail closed.
    }
}
```

**Limitation of the code above:** this is a **membership guard**, not enforcing a policy forbidding multi-audience or checking issuer/exp/DPoP/mTLS. For **single-recipient only**, add validation `values.size() == 1` or an allowed recipient set per AS/operation profile, and write matching tests.

**Important:** the delegate already verified `active` via the AS. Never apply this guard to data taken from request headers or cache records without verified provenance. `BadOpaqueTokenException` for **wrong audience** is a token rejection at authentication/admission; never throw this exception for AS timeouts, TLS errors, or wrong RS caller credentials.

## 13. Unit tests: right audience, wrong audience, substring, list, null

JUnit 5 example using synthetic principals instead of JWT tokens:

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

class AudienceCheckingIntrospectorTest {

    private OpaqueTokenIntrospector fromAudience(Object aud) {
        return token -> {
            Map<String, Object> attrs = new HashMap<>();
            attrs.put("sub", "user-42");
            if (aud != null) attrs.put("aud", aud);
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", attrs, List.of());
        };
    }

    @Test
    void exactSingleAudienceAccepted() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("orders-api"), "orders-api");
        assertEquals("user-42", guard.introspect("T_ORDER").getName());
    }

    @Test
    void wrongAudienceRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_BILL"));
    }

    @Test
    void substringMustNotMatch() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience("orders-api-v2"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_SUBSTRING"));
    }

    @Test
    void arrayContainsExpectedAudience() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(List.of("orders-api", "billing-api")),
            "orders-api");
        assertNotNull(guard.introspect("T_MULTI"));
    }

    @Test
    void malformedArrayWithIntegerRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(List.of("orders-api", 7)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_BAD_SCHEMA"));
    }

    @Test
    void missingAudienceRejected() {
        var guard = new AudienceCheckingIntrospector(
            fromAudience(null), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_NO_AUD"));
    }

    @Test
    void emptyExpectedAudienceRejectedAtConstruction() {
        assertThrows(IllegalArgumentException.class, () ->
            new AudienceCheckingIntrospector(
                fromAudience("orders-api"), ""));
    }
}
```

### Additional cases not to omit

- Empty string, whitespace-only, empty list, map, Boolean, number, nested list, list containing null.
- `aud` URI with different path or port; do not strip `/admin` or ports automatically.
- Same audience prefix yet different tenant/region/staging.
- Delegate throws `BadOpaqueTokenException`: guard **must not** turn it into success.
- Delegate throws `OAuth2IntrospectionException` due to AS outage: guard **must not** convert it into wrong-audience 401.
- Empty `expectedAudience` configuration must fail fast at startup.

**These are unit tests of guard logic**; they do not yet prove Spring injected the guard into the Bearer filter, nor do they test AS HTTP. Those belong to component/integration tests.

## 14. Exception unit tests: inactive tokens and AS outages must not be conflated

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardExceptionTest {
    @Test
    void inactiveTokenPropagates() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var guard = new AudienceCheckingIntrospector(inactive, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_INACTIVE"));
    }

    @Test
    void asOutageIsNotWrongAudience() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS unavailable");
        };
        var guard = new AudienceCheckingIntrospector(unavailable, "orders-api");
        var error = assertThrows(OAuth2IntrospectionException.class,
            () -> guard.introspect("T_UNVERIFIED"));
        assertFalse(error instanceof BadOpaqueTokenException);
    }
}
```

**Why:** AS `HTTP 200 active:false` is a verdict that the token is not recognized; AS HTTP 401 due to a wrong **RS introspection credential**, timeout, or 5xx **provides no verdict** on the token. The Resource Server must **grant no access**, yet should not label the user token expired/revoked without evidence.

## 15. Spring Boot: configuring expected audience without reading it from the request

Sample Orders application:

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

Billing has `expected-audience: billing-api` and its own caller credential if AS policy allows. **Never copy Orders YAML to Billing and change only the port**.

**Distinguish three identities**:

- The OAuth client issued the access token, e.g., `sales-portal`.
- The **RS introspection client** querying the AS, e.g., `orders-rs-introspection`.
- The resource's **expected audience**, e.g., `orders-api`.

These can be three distinct identifiers. `client_id` in introspection metadata usually refers to the **OAuth client**, not necessarily matching the RS credential used for introspection. Never compare `aud` against the RS's `client-id` by default.

## 16. Bean wiring: SpringOpaqueTokenIntrospector + audience guard

Sample configuration for Spring Security versions supporting `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+; verify API against actual BOM):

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
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new AudienceCheckingIntrospector(
            asDelegate, expectedAudience);
    }
}
```

**Wiring warning:** if multiple `OpaqueTokenIntrospector` beans exist or `SecurityFilterChain` calls `.introspector(other)`, Spring may use an implementation **without the audience guard**. Never treat code existing in source as proof it runs; **HTTP integration tests must prove requests actually pass through the guard**.

**Do not log** `rsClientSecret` or introspection request bodies containing raw tokens. For Spring WebFlux/reactive or older versions, APIs differ; keep the **security invariant** and use the corresponding wiring.

## 17. SecurityFilterChain: scope authorization runs after token admission

Orders API example:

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
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Chỉ dành Bearer-only stateless APIs, không áp cho cookie BFF.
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

**Having `hasAuthority("SCOPE_orders.read")` alone does not guarantee the right audience.** The audience guard must sit at **introspection/token admission**; scope/tenant/object authorization must run after the RS recognizes the credential. **CSRF** must match architecture: Bearer-only stateless APIs may disable it, yet cookie-authenticated endpoints require CSRF protection.

## 18. HTTP semantics to assert: 401 wrong audience differs from 403 missing scope

A wrong-audience request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_BILLING_READ

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

A right-audience yet missing-scope request:

```http
POST /api/orders/42/approve HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_ORDERS_READ

HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
```

**This is an illustrative API contract**, not a guarantee that every Spring Security version automatically adds `realm`/`scope`/`Cache-Control` as shown. Configure entry points/denied handlers if the project expects specific headers and test the actual response.

| Failure | Deciding layer | Typical status |
| --- | --- | --- |
| No token | Authentication has no credential | 401 Bearer challenge, usually no `invalid_token` |
| AS `active:false` | Inactive token | 401 `invalid_token` |
| AS active=true, audience mismatches RS | Token invalid for resource | Usually 401 `invalid_token` |
| Token right audience, missing operation scope | Authorization | 403 `insufficient_scope` |
| Token right audience/scope, wrong owner/tenant | Business authorization | 403/404 per policy |
| Duplicate/malformed Authorization | Invalid transport request | 400 `invalid_request` per strict resolver |
| AS timeout/401 RS-caller/5xx and cache miss | Verification unavailable | Fail-closed, custom 5xx/503 |

**Do not treat HTTP status as an oracle for internal details**: the AS may return active:false for an unauthorized caller, while the RS only displays invalid token. Audits should record **data-minimized error categories** without outputting tokens or internal issuers into error_description.

## 19. MockMvc: testing real Bearer HTTP, not just pre-built principals

Spring Security Test allows:

```java
// Hữu ích để test controller authorization, nhưng không kiểm introspection!
mvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))));
```

`with(opaqueToken())` **injects a mock Authentication** into the test, bypassing token resolution, introspection, and the audience guard. A green test using this approach **does not prove the API protects audience**.

To test audience, send an **HTTP Bearer header** through the filter chain:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Fragment: mvc thuộc @SpringBootTest + @AutoConfigureMockMvc;
// test context dùng custom AudienceCheckingIntrospector.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_BILLING_READ"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate", containsString("invalid_token")));
```

**This test is not sufficiently isolated** unless it proves the fake/AS stub actually returned `active:true, aud=billing-api`. If the app returns 401 due to an unmatched route, missing test bean, or wrong AS client secret, the audience guard **may not have been tested at all**. Therefore, write the component test below with **verified stub behavior**.

## 20. Spring component test with a test-only introspector and filter chain

Example implementing a test-only delegate keyed by synthetic token; intentionally giving a token Orders scope yet Billing audience:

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
@Import(AudienceHttpComponentTest.TestAsDelegate.class)
class AudienceHttpComponentTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger asCalls;

    @TestConfiguration
    static class TestAsDelegate {
        @Bean AtomicInteger asCalls() {
            return new AtomicInteger();
        }

        @Bean @Primary
        OpaqueTokenIntrospector policyAwareIntrospector(AtomicInteger asCalls) {
            OpaqueTokenIntrospector fakeAs = token -> {
                asCalls.incrementAndGet();
                return switch (token) {
                    case "T_BILLING_READ" -> principal("billing-api", "orders.read");
                    case "T_ORDERS_READ" -> principal("orders-api", "orders.read");
                    default -> throw new BadOpaqueTokenException("Inactive");
                };
            };
            return new AudienceCheckingIntrospector(fakeAs, "orders-api");
        }

        private static DefaultOAuth2AuthenticatedPrincipal principal(
                String aud, String scope) {
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", aud, "scope", scope),
                List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
        }
    }

    @Test
    void wrongAudienceDeniedBeforeBusinessLogic() throws Exception {
        int before = asCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING_READ"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", containsString("invalid_token")));
        org.junit.jupiter.api.Assertions.assertEquals(
            before + 1, asCalls.get());
    }
}
```

**This is a conditional component example**, not a substitute for production integration testing:

- If the application already declares an `OpaqueTokenIntrospector` bean and Spring Boot disallows bean overriding, tests must **replace the wiring via explicit test configuration** instead of adding conflicting duplicates. `@Primary` cannot replace a bean wired directly by `SecurityFilterChain` via `.introspector(other)`.
- Counting `asCalls` on the delegate is only accurate when no cache/bulkhead intervenes; use test context isolation or reset state per case.
- Route `/api/orders/42` must belong to the right protected matcher; run a positive companion case with T_ORDERS_READ and an owner fixture to avoid 401 caused by startup/routing errors.
- If a controller handler runs before authentication fails, status assertions alone are insufficient; spy/DB state assertions are required.
- When `scope` is mapped from the AS by library behavior, test the production mapper separately; the fake principal here attaches authorities directly to isolate the audience check.

## 21. AS-stub integration: proving the AS returns active=true yet wrong `aud`

A **WireMock** stub lets you pass through HTTP introspection:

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
class AudienceAsStubIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void configureAs(DynamicPropertyRegistry p) {
        p.add("spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        p.add("spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        p.add("spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        p.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void resetAs() { AS.resetAll(); }

    @AfterAll
    static void stopAs() { AS.stop(); }

    @Test
    void activeTokenWithWrongAudienceGets401() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILLING_READ"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"billing-api\","
              + "\"scope\":\"orders.read\",\"sub\":\"user-42\","
              + "\"exp\":1999999999}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING_READ"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILLING_READ"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenStillFailsWithoutAudienceMetadata() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Key point:** in the wrong-audience test, the **AS returns `active:true`** and scope `orders.read`. When Orders rejects because **aud=billing-api**, the test targets the exact audience boundary—not AS returning inactive or missing scope.

**Caveats to keep the test trustworthy:**

1. `SpringOpaqueTokenIntrospector`/custom bean must actually read the URI and credentials from `@DynamicPropertySource`; a bean hardcoding another AS prevents the stub from receiving requests.
2. `contains("token=...")` is an illustrative matcher; verify exact **form-url-encoded fields** and token type in contract tests to avoid substring false positives.
3. `Basic .+` checks only the scheme; test separately that the **exact test-only RS caller credential** is sent, without dumping Basic secrets to artifacts.
4. Caching may be active; use fresh namespaces and synthetic tokens to ensure the AS actually receives the request.
5. Include a companion positive test `T_ORDERS_READ` proving the route/fixture is valid, avoiding false confidence when everything returns 401.
6. Detailed HTTP assertions on `WWW-Authenticate`/`Cache-Control` must reflect the real handlers rather than assuming framework defaults.

## 22. Positive integration test: right audience still must pass scope and owner

After the negative wrong-audience test, create an active token with the right audience:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-42",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

Then verify three cases:

| Request | Condition | Expected |
| --- | --- | --- |
| GET `/api/orders/42` | Order 42 belongs to user-42/right tenant | May be **200** |
| POST `/api/orders/42` | Token only has `orders.read` | **403**, missing write |
| GET `/api/orders/99` | Order 99 belongs to another user/tenant | **403/404** per domain policy |

**GET 42 returning 200 is not enough** if the business handler skips checking the object owner. Audience is the **token admission layer**; scope and object authorization are separate layers requiring dedicated tests.

Scope comparison example:

```java
// Fragment sau khi AS stub trả đúng aud=orders-api.
mvc.perform(post("/api/orders/42")
        .header("Authorization", "Bearer T_ORDERS_READ"))
    .andExpect(status().isForbidden());
```

**Do not treat a 403 due to a non-existent object as proof the scope guard ran**. For each test, arrange fixtures so errors originate from the **exact intended layer**.

## 23. Testing business side effects when a token has the wrong audience

Suppose a POST request attempts to update an order using T_BILLING_READ. Tests must ensure the order **is not modified**:

```java
// Fragment minh họa: test database và repository được fixture trước.
@Test
void wrongAudienceMustNotUpdateOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_BILLING_READ"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
}
```

**This is an integration fragment with a system-specific repository**; the test runner must register `POST /api/orders/42/approve` with the right policy, and `findSnapshot` is a project-defined test helper.

Stronger assertions:

- Controller method is not invoked (service spy/mock verification).
- DB row/version is unchanged.
- No `order.approved` event is published to the queue.
- No indirect side effects such as sending emails/payments.
- If an upstream gateway returns 401 yet the backend still processed it, E2E tests must catch it via side-effect records.

**A “clean 401” cannot compensate for an authorization bypass that executed the business transaction.**

## 24. Cross-RS contract runner: do not test each service in isolation

Run **at least two real applications/contexts** sharing an AS stub yet configured differently:

```yaml
resources:
  orders:
    baseUrl: http://orders-test:8080
    expectedAudience: orders-api
    introspectionCaller: orders-rs-test
    readPath: /api/orders/42
  billing:
    baseUrl: http://billing-test:8080
    expectedAudience: billing-api
    introspectionCaller: billing-rs-test
    readPath: /api/invoices/55
testVectors:
  - token: T_ORDERS_READ
    target: orders
    expectHttp: 200
  - token: T_ORDERS_READ
    target: billing
    expectHttp: 401
  - token: T_BILLING_READ
    target: billing
    expectHttp: 200
  - token: T_BILLING_READ
    target: orders
    expectHttp: 401
```

**This is a custom test-runner manifest**, not a property Spring Boot natively understands. The runner must know the token fixtures, route fixtures, AS caller credentials, and side-effect assertions.

Pseudocode to avoid the illusion that a test “inside the Orders JVM” covered Billing:

```text
for each testVector in crossResourceMatrix:
    targetRs = startedService(testVector.target)
    asStub.setResponse(token=testVector.token, caller=targetRs.asCaller)
    response = HTTP.request(targetRs.baseUrl + targetRs.readPath,
                            Authorization="Bearer " + testVector.token)
    assert response.status == testVector.expectHttp
    assert asStub.wasCalledBy(targetRs.asCaller)
    assert targetRs.authenticationAudit.isConsistentWithDecision()
    assert forbiddenBusinessSideEffects == 0
```

**The AS stub may return caller-specific metadata**, so the test matrix must distinguish:

- **Testing issuer/AS caller filtering:** Billing caller receives `active:false` and rejects.
- **Testing the audience guard:** Billing caller receives `active:true` yet `aud=orders-api` and rejects.
- **Testing right audience:** Billing caller receives `active:true + aud=billing-api` and proceeds to domain policy.

**When sharing one AS stub across multiple services**, partition request journals/stubs by caller/token to avoid test races or cross-contamination during parallel runs.

## 25. Multi-audience tokens: do not assume safety across every operation

A token containing:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read billing.read",
  "sub": "user-42"
}
```

**Per RFC 8707**, multi-resource/multi-audience tokens may exist depending on AS policy, yet a Bearer token accepted by multiple resources **expands the blast radius** if one RS or token is compromised. **Never write a test assuming all multi-audience tokens are valid by default.**

| Policy | Input | Expected |
| --- | --- | --- |
| RS permits multi-aud from one trusted AS | `aud=[orders-api,billing-api]` | Membership matches at Orders/Billing; still check scope |
| RS permits single-recipient tokens only | `aud=[orders-api,billing-api]` | Reject per audience recipient-set policy |
| Multi-aud yet missing `billing.read` | Billing GET | 403 if token accepted for aud |
| Multi-aud yet has `billing.pay` unrightfully issued by AS | AS issuance | AS denies or restricts scopes |
| `aud=[orders-api,thirdparty-api]` with unknown recipient | High-risk policy forbids | Reject, even though Orders is in the list |
| Same-named scope `read` across two RSs | Multi-aud `scope=read` | Do not infer permission on both if contract is unclear |
| Same token leaked at Orders | Replayed at Billing, which is also in aud | Billing may accept Bearer, so verify AS trust/restriction and sender constraints |

**A positive unit test `values.contains(expectedAudience)` proves only membership**, not multi-audience issuance/trust policy. Separate recipient-set policy tests and document the architectural decision.

## 26. Token forwarding and RFC 8693 Token Exchange

A common mistake:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant B as Billing API
    C->>O: Bearer T_ORDER (aud=orders-api)
    O->>O: Introspect and accept
    O->>B: Forward same Bearer T_ORDER
    B->>B: aud != billing-api
    B-->>O: 401 invalid_token
```

**Orders being allowed to receive T_ORDER does not mean Orders may forward that token to Billing.** Tests must cover that direct forwarding **is rejected**.

If business logic requires Orders to call Billing on behalf of the user, **RFC 8693 Token Exchange** provides a model for obtaining a new token:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-test-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDERS_READ&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

The AS **only** issues `T_BILLING_DELEGATED` if the client/service has exchange rights, the subject token is valid, and the requested resource/scope are permitted by policy. Test:

1. AS returns a new token with `aud=billing-api`, minimal scope, and right actor/subject semantics.
2. Billing rejects the original `T_ORDERS_READ`.
3. Billing can accept the exchanged token when AS-active and domain-authorized.
4. Orders cannot use the exchanged token if `aud` is Billing only.
5. AS rejects exchange when the Orders caller lacks permission or requests excessive scopes.
6. **Revoking the original does not automatically revoke the derived token per RFC 8693**; test lifecycle per the AS contract.

**Never assume the AS supports Token Exchange or “fall back to forwarding”** when the exchange endpoint errors.

## 27. Gateway, reverse proxy, and backend shortcuts

```mermaid
flowchart LR
    CLIENT["Internet client"] --> EDGE["TLS/API Gateway"]
    EDGE --> ORD["Orders RS"]
    EDGE --> BILL["Billing RS"]
    CLIENT -. "attempt direct backend" .-> BILL
    EDGE -. "trusted assertion if configured" .-> BILL
```

**Two valid models must be tested differently**:

- **Backend introspects Bearer itself:** each RS receives the token and verifies AS, audience, scope, and object.
- **Gateway authenticates then passes a signed/trusted assertion:** the backend **must verify** trusted origin, assertion audience, expiration, and protected channel, never trusting a client-asserted `X-Authenticated-User`. This is a **different** authentication contract and must not be used as an excuse to drop audience checks automatically.

Negative E2E tests:

| Attack/misconfiguration | Result to prove |
| --- | --- |
| Orders token calls Billing via gateway | Billing must not permit |
| Orders token calls Billing backend directly | No authn/aud bypass |
| Client adds `X-Audience: billing-api` | Does not alter expected resource |
| Client adds `X-Authenticated-User: admin` | Does not gain authenticated principal |
| Gateway rewrites path prefix or `Host` | RS still uses trusted audience config |
| Redirect from Billing to external host | Does not forward Bearer token to external host |
| Duplicate `Authorization` fields | Reject ambiguous credential |
| Gateway merges multiple Bearer fields differently from backend | Test catches inconsistent parser |
| API gateway returns 401 yet backend wrote to DB | Test fails via side effect |

**Checking only gateway 401 is insufficient** if the backend runs without its guard. Test **direct backend** access (in a permitted test environment) as well as the trusted assertion path when used.

## 28. Multi-AS/issuer routing: opaque tokens do not self-declare their issuer

Suppose two ASs:

```text
Issuer A: https://auth-a.example.test
Issuer B: https://auth-b.example.test
Orders RS tin Issuer A theo tenant/trust mapping đáng tin.
Billing RS tin Issuer B theo policy riêng.
```

**Opaque tokens lack a trusted parseable header/payload issuer like JWTs**, so **never** pick an AS via:

- Client-sent `X-Issuer`/`X-AS-URL` headers.
- An unauthenticated `opq_a_` token prefix not designed and verified by the AS contract.
- Trying the same raw Bearer token sequentially across **every AS** until one returns active:true.
- Relying on client-declared `sub` or `client_id` to pick the issuer.

| Test | Expected |
| --- | --- |
| Issuer A token sent to RS trusting only issuer B | No trust bypass even though active at A |
| Client sends `X-Issuer: https://evil.example` | No SSRF/introspection credential exfiltration |
| AS A outage | Do not send T to AS B “as a temporary fallback” |
| Two ASs share the same synthetic token string | Cache must separate trusted issuers |
| AS A caller credential used at B | Reject/config alert |
| AS A active:false | Do not infer T is revoked at issuer B |
| Trusted routing picks AS A | Only AS A is called with token T |

**If a system genuinely supports multi-AS**, it needs a trusted server-side mapping/registry or token exchange design to resolve the issuer. Test both right selection and **never sending tokens across wrong trust boundaries**.

## 29. Introspection cache: testing against reusing positives from another RS

Multiple pods/RSs sharing Redis can cache **verified introspection results**. For audience, this is a major risk surface: **metadata verified for Orders is not automatically valid for Billing**.

A recommended key namespace:

```text
cacheKey = (
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  policyProjectionVersion,
  HMAC-SHA256(cacheKeySecret, rawOpaqueAccessToken)
)
```

**Why include `expectedResourceId` even with an RS caller?** Two RSs might accidentally share an introspection credential. Identical caller IDs **do not allow** reusing cached authorities between two APIs. The payload must also validate issuer, caller, resource/policy, absolute expiry, and integrity before constructing a principal.

| Cache test | Expected |
| --- | --- |
| Orders warms T_ORDERS_READ positive | Redis stores metadata with right Orders context |
| Billing reads same raw token | No hit on Orders projection/authorities |
| Orders/Billing share caller ID due to misconfiguration | Cache still isolates by expectedResourceId |
| Same token, different AS issuer | No cross-issuer hit |
| New policy version | Does not read old authorities projection violating policy |
| T1/T2 share `sub` yet differ in aud | Keys differ by token fingerprint |
| Cache value `aud=billing-api` returned to Orders | Audience guard still rejects |
| Cache value missing `aud` | No principal created |
| Positive record past TTL/`exp` | Miss → AS revalidates or fails closed |
| Redis timeout/AS healthy | Direct introspect if cache is optimization only |
| Redis + AS simultaneous outage | Never grant access automatically |

**Never use raw tokens as Redis keys.** HMAC token fingerprints reduce the risk of keys leaking credentials, yet do not protect payloads on their own; Redis needs TLS/ACLs, strict value schemas, and appropriate integrity safeguards. Never use fingerprints as public log/metric labels.

**RFC 7662:** when `exp` is present, do not cache results past `exp`. TTL must also stay within the **revocation SLO**; never reset TTL on cache hits.

## 30. Audience and time: expiry, revocation, cache races

A token issued with the right audience **does not stay active forever**. Test over time:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders RS
    participant CACHE as Distributed Cache
    participant AS as AS
    C->>RS: T_ORDERS_READ
    RS->>AS: Introspect
    AS-->>RS: active=true aud=orders-api exp=...
    RS->>CACHE: positive record + bounded TTL
    AS->>AS: Revoke T_ORDERS_READ
    C->>RS: Reuse token during TTL
    RS->>CACHE: Cache hit if still valid
    Note over RS: May allow only within approved revoke SLO
    C->>RS: Reuse token after TTL/invalidation
    RS->>AS: Introspect again
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Tests to separate:**

1. **Wrong audience** rejected even while positive cache is active within TTL (cached value aud mismatch).
2. **Right audience, expired token** rejected once `exp` passes even if the Redis key has not expired.
3. **Revocation** may create a bounded stale window if positive cache is not yet invalidated; measure against the SLO.
4. **In-flight introspection** returning active before revoke yet writing cache after invalidation can create a **stale fill**. If policy requires, test **generation/tombstone/CAS**.
5. **Wrong policy cache key** can carry AS caller A's result to RS B even when revoke events work.
6. **AS unavailable after cache expiry** must not allow using stale positives or treating the token as still active.
7. **Negative cache `active:false`** must have TTL/admission/rate limits; never cache AS timeouts as inactive tokens.

**An audience test passing at t=0 does not prove revocation/expiry tests pass at t>0.** Separate both axes and test them together to catch bugs after caching changes.

## 31. DPoP/mTLS: right audience does not replace sender proof

Opaque tokens can be sender-constrained:

- **DPoP (RFC 9449):** introspection metadata usually carries `cnf.jkt`, binding the token to a public-key thumbprint. The client sends `Authorization: DPoP <token>` and a separate proof JWT; the RS checks `htm`, `htu`, `iat`, `jti`, `ath`, nonce if required, and signature by the matching key.
- **mTLS certificate-bound (RFC 8705):** metadata `cnf["x5t#S256"]`; the RS compares the token's thumbprint with the **verified client TLS certificate**.

**Three layers must be checked independently:**

```text
1. AS verified token active
2. Token aud matches this Resource Server
3. Sender proof valid for this particular HTTP request

If any step fails => deny; no fallback to plain Bearer.
```

| Token/proof | Audience | Expected |
| --- | --- | --- |
| Active DPoP token, right proof | Orders | May continue scope/object checks |
| Active DPoP token, missing proof | Orders | Reject; no downgrade |
| Active DPoP token, proof `htu` points to Billing | Orders | Reject proof despite right audience |
| DPoP proof `ath` mismatches token | Orders | Reject proof |
| DPoP `jti` replay | Orders | Reject replay per policy |
| Active DPoP token, right proof for Orders yet `aud=billing-api` | Orders | **Reject wrong audience** |
| Active mTLS token, matching cert yet `aud=billing-api` | Orders | Reject wrong audience |
| Active mTLS token, right aud yet cert differs from `cnf` | Orders | Reject binding |
| Active token, fake `X-Client-Cert` header | Orders | Never trust headers from the Internet |
| Inactive token, valid proof | Orders | Reject inactive token |

**DPoP does not come for free in Bearer-only `opaqueToken()` configs.** Do not test by merely placing `cnf.jkt` in a fake principal: you need a real DPoP filter/validator, synthetic proof signing keys, replay store, and external URL normalization behind proxies. RFC 9449 has its own error/challenge semantics, so do not force every proof error into `invalid_token` unless the contract specifies it.

**mTLS behind TLS termination** needs protected trusted-gateway assertions, stripping client-supplied headers and verifying binding at the right hop. Test both direct backend paths and gateway routes.

## 32. AS outage, Redis outage, circuit breaker: “cannot verify” differs from “wrong audience”

**A Resource Server without evidence from the AS cannot infer whether a token's audience is right or wrong.** Likewise, AS introspection returning HTTP 401 because **the RS's** credential is wrong does not mean the user token has the wrong audience.

| AS/cache state | Trusted `aud` available? | Behavior to test |
| --- | --- | --- |
| AS 200 active=true, aud=Orders | Yes | Apply scope/domain auth |
| AS 200 active=true, aud=Billing at Orders | Yes, wrong | Reject wrong audience |
| AS 200 active=false | Token not recognized by AS | Reject invalid token |
| AS HTTP 401 due to wrong RS client secret | **No verdict** | No principal created; dependency error |
| AS 5xx/timeout/TLS error | **No verdict** | Fail-closed, custom 5xx/503 if configured |
| Circuit breaker OPEN, cache miss | No | No principal created |
| Circuit OPEN, cache hit within valid absolute TTL | Cached verified evidence within policy | Still check audience/expiry/scope/object |
| Redis timeout, AS healthy | Can introspect directly | Use AS if Redis is optimization only |
| Redis timeout when Redis is mandatory revoke ledger | Insufficient trusted evidence | **Do not bypass ledger**, fail closed |
| Both Redis and AS down | No | No principal created |
| Positive cache TTL expired, AS down | No unexpired evidence | No stale-extend |

**Tests should assert both exception category and user-visible response.** You can use `OAuth2IntrospectionException` for dependency errors, mapped to `AuthenticationServiceException` in the provider depending on version; returning `503 verification_unavailable` requires a custom handler and fault tests. Never throw `BadOpaqueTokenException` on AS timeouts because it produces a misleading 401 invalid token.

**Retries/bulkheads**: when multiple RSs simultaneously hit an AS outage, never retry endlessly or try the token against another AS. The audience guard is not a place for arbitrary circuit-breaker fallbacks; dependency protection and policy admission must maintain distinct responsibilities.

## 33. Checking malformed metadata and security hardening

An AS stub may return HTTP 200 yet badly typed or missing fields. `active:true` **does not validate non-compliant metadata**.

| Payload/anomaly | Expected |
| --- | --- |
| `{"active":true,"aud":"orders-api"}` | Matches audience; still check other policy fields |
| `{"active":true}` | Reject if RS contract requires aud |
| `{"active":true,"aud":null}` | Reject |
| `{"active":true,"aud":[]}` | Reject |
| `{"active":true,"aud":42}` | Reject |
| `{"active":true,"aud":{"name":"orders-api"}}` | Reject |
| `{"active":true,"aud":["orders-api",null]}` | Reject malformed list |
| `{"active":"true","aud":"orders-api"}` | Reject malformed active |
| `{"active":false,"aud":"orders-api"}` | Reject inactive even though aud matches |
| `{"active":true,"aud":"orders-api-v2"}` | Reject substring trap |
| `{"active":true,"aud":"ORDERS-API"}` | Reject if contract is case-sensitive |
| `{"active":true,"aud":"https://api.example.test/other"}` | Reject wrong resource URI |
| `{"active":true,"aud":["orders-api","evil-api"]}` | Reject if strict recipient-set policy |
| AS returns HTML/invalid JSON body | Protocol failure, no principal created |
| AS returns metadata from untrusted issuer/caller config | Reject, never mix |

**Note:** `active` requires Boolean true/false; never arbitrarily normalize `"true"`/`1`/`yes`. If the Jackson/Spring decoder in your current version **coerces strings to Boolean** or accepts loose collection types, add strict custom validation/codecs for security-sensitive schemas; **test with real AS HTTP**, not just mocked `OAuth2AuthenticatedPrincipal`.

**Never deserialize arbitrary classes** from introspection responses/cache values using polymorphic default typing. Allow only agreed fields and never use response metadata as a Java class name or SQL identifier.

## 34. Parameterized and property-based unit tests: testing invariants

A `@ParameterizedTest` can test many wrong audiences:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class AudienceFuzzRegressionTest {
    static Stream<Object> wrongAudiences() {
        return Stream.of(
            "billing-api",
            "orders-api-v2",
            "ORDERS-API",
            "",
            List.of(),
            List.of("billing-api"),
            List.of("orders-api", 123),
            42
        );
    }

    @ParameterizedTest
    @MethodSource("wrongAudiences")
    void wrongAudienceNeverCreatesPrincipal(Object aud) {
        var testDelegate = new AudienceCheckingIntrospectorTestHelper(aud);
        var guard = new AudienceCheckingIntrospector(
            testDelegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("synthetic-token"));
    }
}
```

**`AudienceCheckingIntrospectorTestHelper` is a custom test utility you must define** (an `OpaqueTokenIntrospector` implementation returning a principal with attribute `aud` set to the passed value), not a Spring Security class. **Do not copy this snippet assuming it compiles standalone**; the right pattern is a fake/delegate builder as in section 13. This test demonstrates the parameterization **method**.

### Property-based assertions

1. **Any audience collection not containing the exact expected ID → deny**.
2. **Any wrongly typed audience value → deny** even if one element happens to match.
3. **Token active:false → deny** regardless of any remaining aud/scopes in the response.
4. **Token active:true with right aud yet wrong scope → must not execute operation**.
5. **Token with right aud sent to an AS/RS outside the trust set → deny**.
6. **Cache payload missing verified context → deny** or re-introspect, never fabricate principal.
7. **Client-controlled headers must not alter trusted expected audience**.

**Mutation tests** should catch at least: removing the guard, replacing `equals` with `contains`, removing list type checks, reading expected audience from the Host header, keying cache only by `sub`, turning wrong-audience exceptions into success, and downgrading DPoP-bound tokens.

## 35. Audience and security regression test matrix (70 cases)

| ID | Situation / vector | Outcome to guarantee |
| --- | --- | --- |
| **AUD-01** | AS active=true, aud=orders-api at Orders | Accept token-level audience, still pass scope/object |
| **AUD-02** | AS active=true, aud=billing-api at Orders | Reject wrong audience |
| **AUD-03** | AS active=true, aud=inventory-api at Orders | Reject wrong audience |
| **AUD-04** | Orders token sent to Billing | Reject |
| **AUD-05** | Billing token sent to Orders | Reject |
| **AUD-06** | Inventory token sent to Billing | Reject |
| **AUD-07** | Orders token right aud yet missing `orders.read` | 403 scope, do not treat as wrong audience |
| **AUD-08** | Orders token right aud/scope yet wrong owner | 403/404 domain authorization |
| **AUD-09** | AS active=false with `aud=orders-api` | Reject inactive token |
| **AUD-10** | Unknown/revoked token `active:false` | Reject, do not infer audience |
| **AUD-11** | `aud` missing | Fail closed per RS contract |
| **AUD-12** | `aud=null` | Fail closed |
| **AUD-13** | `aud=""` | Fail closed |
| **AUD-14** | `aud=[]` | Fail closed |
| **AUD-15** | `aud=42` | Reject wrong schema |
| **AUD-16** | `aud={}` | Reject wrong schema |
| **AUD-17** | `aud=["orders-api",123]` | Reject mixed types |
| **AUD-18** | `aud=["orders-api",null]` | Reject malformed list |
| **AUD-19** | `aud="orders-api-v2"` | No substring-match |
| **AUD-20** | `aud="ORDERS-API"` | No case-fold outside contract |
| **AUD-21** | `aud="https://api.example.test/other"` | Reject wrong URI target |
| **AUD-22** | `aud=["orders-api","billing-api"]`, multi allowed | Membership matches; check trust policy |
| **AUD-23** | Same multi-aud token, single-recipient policy | Reject |
| **AUD-24** | `aud=["orders-api","evil-api"]`, strict allowlist | Reject per recipient set policy |
| **AUD-25** | Multi-aud missing Billing scope | Billing 403 if audience policy accepts |
| **AUD-26** | Scope string `orders.read` yet aud=billing-api | Orders rejects, never use scope to bypass |
| **AUD-27** | OAuth `client_id=orders-client` yet wrong aud | Never treat client_id as audience |
| **AUD-28** | `sub=user-42` valid yet wrong aud | Reject; user identity does not prove audience |
| **AUD-29** | Client Credentials token right aud yet route requires user | Reject per principal/actor policy |
| **AUD-30** | Orders resource indicator in AS/token request | AS maps aud accurately per contract |
| **AUD-31** | Unknown resource indicator | AS rejects if target disallowed by policy |
| **AUD-32** | Orders resource yet requested Billing scope | AS rejects/limits per grant policy |
| **AUD-33** | Two permitted `resource` targets | Issue multi-aud only per AS policy |
| **AUD-34** | One disallowed `resource` | AS denies, never issue broad token |
| **AUD-35** | AS 200 active:true + wrong aud | RS guard, not only AS, rejects |
| **AUD-36** | AS 200 active:false for wrong caller | RS rejects and never discloses token existence |
| **AUD-37** | AS HTTP 401 due to wrong RS introspection secret | Do not label wrong audience / user token revoked |
| **AUD-38** | Orders/Billing same token gets different per-caller responses | No cross-caller cache reuse |
| **AUD-39** | Billing uses Orders introspection credential | Config/caller policy test fails |
| **AUD-40** | Guard bean exists yet SecurityFilterChain uses another bean | Real HTTP AS-stub test catches |
| **AUD-41** | `with(opaqueToken())` test green while guard never runs | Do not accept as audience evidence |
| **AUD-42** | MockMvc sends raw Bearer wrong aud | HTTP 401 + appropriate challenge |
| **AUD-43** | Wrong aud POST yet DB changed | Test fails: side effects must not occur |
| **AUD-44** | Direct backend bypassing gateway with wrong aud | Backend still denies |
| **AUD-45** | Client self-asserts `X-Audience: orders-api` | Does not affect trusted expected audience |
| **AUD-46** | Client self-asserts `X-Authenticated-User` | No privilege escalation |
| **AUD-47** | Gateway modifies Host/path prefix | RS audience policy unchanged by client input |
| **AUD-48** | Cross-host redirect with Bearer token | Never forward raw token automatically |
| **AUD-49** | Orders forwards aud=orders-api token to Billing | Billing rejects |
| **AUD-50** | RFC8693 exchange token for Billing | New token has right aud/scope, issuer policy |
| **AUD-51** | Service lacks token exchange permission | AS denies |
| **AUD-52** | Billing exchanged token used at Orders | Orders rejects |
| **AUD-53** | Revoke original token, derived token lifecycle | Test AS profile, do not assume cascading revoke |
| **AUD-54** | AS A token at RS trusting only AS B | Do not introspect arbitrarily, deny |
| **AUD-55** | Client sends attacker URL `X-Issuer` | No SSRF/token exfiltration |
| **AUD-56** | AS A down, code tries AS B | Test fails: never probe issuers |
| **AUD-57** | Shared cache hit different expectedResourceId | Never reuse principal |
| **AUD-58** | Shared cache hit different RS caller/issuer | Never reuse metadata |
| **AUD-59** | Shared cache uses `sub` instead of token fingerprint | Test fails |
| **AUD-60** | Cache value `aud=billing-api` at Orders | Audience guard rejects |
| **AUD-61** | Positive cache TTL or `exp` expired | Reject stale token |
| **AUD-62** | Revoke then stale positive within TTL | Only within approved revoke SLO |
| **AUD-63** | Invalidate event arrives before late cache write | Generation/CAS blocks stale fill if strict invalidation |
| **AUD-64** | AS timeout, cache miss | No authentication created, do not assume right aud |
| **AUD-65** | AS HTTP 503/429/circuit OPEN | Fail closed, dependency error |
| **AUD-66** | Both Redis down and AS down | Never accept expired cached principal |
| **AUD-67** | DPoP token right aud, wrong/missing/replayed proof | Reject proof |
| **AUD-68** | DPoP token proof right for Orders yet aud Billing | Reject wrong aud |
| **AUD-69** | mTLS-bound token aud Orders yet cert mismatches `cnf` | Reject binding |
| **AUD-70** | Logs/metrics contain raw token/subject/RS credentials | Security/privacy regression fails |

**Not every test in the table returns the same HTTP status.** Audience/token admission is usually 401; scope authorization is usually 403; domain authorization may be 403/404; AS unavailable may return 503 per custom policy. Each vector must assert the **right layer, zero business side effects, and proper AS/cache interactions**.

## 36. Performance, concurrency, and multi-replica testing

When 10 Orders pods and 10 Billing pods simultaneously receive similar tokens, bugs harder than unit tests can appear:

1. **Cache stampede:** multiple pods miss the same token and concurrently call the AS. Test bounded concurrency/single-flight yet **never use stale positives**.
2. **Cross-RS cache sharing:** Orders warms `T_ORDERS_READ`; a cold miss at Billing must not create a principal from Orders' record.
3. **AS caller credential rotation:** Orders errors during rollout must not cause Billing to use the wrong credential.
4. **Revocation event lag:** Region A invalidated while Region B still holds positives. Measure stale window against SLO.
5. **Redis failover:** old cached values may reappear, yet absolute deadlines/ledgers must block out-of-policy usage.
6. **Concurrent policy deployment:** pod A uses expected aud v1, pod B v2; schema/policy versions in cache prevent reading stale projections.
7. **Unexpected admin/test issuer:** test runners never connect to production AS during load tests and never emit raw tokens into metrics.

Example load-test report incorporating security:

```text
Scenario: 10 Orders pods + 10 Billing pods
Workload: 2000 HTTP requests / 30 seconds, mixed synthetic tokens
Security:
  cross_audience_accepted = 0
  unauthorized_business_side_effects = 0
  invalid_token_logged = 0
  fail_open_events = 0
Traffic:
  AS introspection calls bounded by policy
  cache hit/miss separated by resource context
  AS outage and Redis outage requests classified distinctly
Revocation:
  max observed stale acceptance <= approved SLO
```

**2000 requests is only an illustrative workload**, not a performance benchmark. Expected hit rates/latencies must reflect AS throughput, Redis capacity, token churn, and approved security risk.

## 37. Privacy, auditing, and metrics when audience checks fail

A wrong-audience access token is still a **sensitive bearer credential**. Never log the raw token just to prove which request was rejected. Introspection responses may contain `sub`, `client_id`, or AS-caller-specific metadata; never export those fields to unauthorized observability systems.

A minimal audit event:

```json
{
  "event": "oauth.resource_access_denied",
  "resource_server": "orders-api",
  "as_cluster": "auth-prod-a",
  "category": "wrong_audience",
  "route": "/api/orders/{id}",
  "correlation_id": "req-demo-517"
}
```

**Never include in public audits**: raw access/refresh tokens, RS Authorization Basic, AS request bodies, full introspection payloads, user emails, stable HMAC token fingerprints, private `cnf` material, or tenant data unless strictly necessary.

| Metric | Question answered | Cardinality to bound |
| --- | --- | --- |
| `oauth_wrong_audience_total{resource,issuer}` | How many requests hit the wrong RS? | Resource/issuer from config allowlist |
| `oauth_introspection_total{caller,outcome}` | How often did AS return active/inactive/failure per RS? | Caller from registered service set |
| `oauth_invalid_token_total` | How many invalid credentials? | Never use raw token |
| `oauth_insufficient_scope_total{resource,operation}` | Which scope policies deny most often? | Operation enum, not full URL |
| `oauth_cache_hit_total{resource,kind}` | Are cache hits properly scoped to RS context? | No token/subject hash |
| `oauth_verification_unavailable_total{as_cluster}` | Which RSs are affected by AS outages? | Avoid client-supplied URLs |
| `oauth_revocation_lag_seconds{region}` | Which region lags in denying after revoke? | Fixed region set |
| `oauth_sender_proof_failure_total{kind}` | DPoP/mTLS proof errors? | Fixed error kinds |

**Do not assume “many wrong-audience errors = definitely an attacker”.** It could be a client requesting tokens with the wrong `resource`, a service forwarding tokens by mistake, or gateway misrouting. Triage using data-minimized telemetry, correlation IDs, and rollout config.

### Recommended alerts

- After a gateway deploy, `wrong_audience_total` spikes on a route group.
- Cross-RS cache hits appear in an unexpected namespace.
- AS RS caller HTTP 401 spikes after credential rotation.
- Active tokens missing `aud` or with malformed `aud` exceed baseline.
- During an AS outage, a service attempts fallback to another issuer.
- Negative tests reveal a backend accepting fake `X-Audience`/`X-Authenticated-User`.
- Logs/traces begin containing raw Bearer tokens or RS client credentials.

## 38. CI strategy: catching regressions before deployment

A **layered** pipeline:

```text
1. Fast unit gate
   - AudienceCheckingIntrospector exact match / wrong types
   - BadOpaqueTokenException vs AS outage
   - Multi-audience recipient-set policy

2. Spring component gate
   - Bearer header via real filter chain
   - AS fake active=true wrong aud
   - No domain controller side effects
   - Correct audience vs missing scope

3. AS-stub integration gate
   - HTTP POST form + authenticated RS caller
   - AS active=true wrong aud / active=false
   - Missing/malformed aud and AS response
   - AS HTTP 401 caller auth vs no verdict

4. Cross-resource contract gate
   - Orders token at Billing, Billing token at Orders
   - Separate caller-scoped introspection metadata
   - Multi-AS trusted routing

5. Release/E2E security gate
   - Gateway direct backend / spoofed headers / forwarding
   - Redis partition, expiry, revocation, event-race/failover
   - DPoP/mTLS sender constraints
   - Chaos/AS outage and credential rotation
   - Logging/privacy and policy-mutation tests
```

**Mandatory re-runs on changes:**

| Code/config change | Regression gate |
| --- | --- |
| `OpaqueTokenIntrospector` or caching decorator | Wrong audience, inactive, malformed, AS outage |
| `SecurityFilterChain`/matchers | Real HTTP Bearer tests and direct backend |
| AS URI/RS caller secret | Caller isolation, AS HTTP 401, multi-AS routing |
| `app.security.expected-audience` | Exact-match and cross-resource matrix |
| Resource Indicators/token issuance scopes | RFC 8707 target mapping and multi-audience policy |
| Service-to-service calls | Forwarding denied and RFC 8693 exchanged token tests |
| Redis cluster/TTL/revocation events | Multi-RS cache partition and revoke SLO |
| DPoP/mTLS gateway/TLS changes | Sender proof validation + wrong audience |

**Never test using live production tokens**, even just to prove wrong audience. Use synthetic tokens, an AS stub, or an approved staging AS. Isolate tokens/RS caller secrets per test, reset WireMock journals, isolate Redis namespaces, and apply deadlines to fault tests so CI never hangs indefinitely.

### What makes a broken test pass “green”?

- Stub AS always returns `active:false` → wrong-audience request gets 401 yet the guard never ran.
- Route `/api/orders/42` does not exist → 404 is misinterpreted as denial.
- MockMvc `with(opaqueToken())` pre-populates Authentication → skips introspection.
- Right-audience token lacks scope/owner → 403 from another layer, leaving audience check unverified.
- Test sends wrong client header yet gateway stripped the token; RS returns 401 missing credential.
- Cache hit from an earlier test prevents the AS stub from being called.
- Two RSs accidentally share the same expected audience via copied config without detection.
- Only HTTP 401 is asserted without checking controller side effects.

**Fix using falsification-oriented test design:** AS active:true + wrong aud + right scope, companion AS active:true + right aud + valid owner, AS stub verifying caller and network call, and DB state queries after requests.

## 39. Runbook: a token is accepted at the wrong Resource Server

### Step 1 — Verify the incident and boundaries

Record **resource_server**, trusted issuer, expected audience config version, AS caller identity, route template, and correlation ID. Never paste raw access tokens/RS credentials into tickets. Use synthetic tokens in a permitted environment to reproduce.

### Step 2 — Separate AS verdict from RS admission

Did the AS return `active:false`, `active:true + wrong aud`, or fail to respond due to timeout? Did the test hit the right AS? If AS returned HTTP 401 due to a wrong RS secret, that is a dependency failure, not “audience mismatch verified”.

### Step 3 — Check application wiring

Is `AudienceCheckingIntrospector`/audience validator actually running in the real SecurityFilterChain? Is a custom `AuthenticationConverter` bypassing the guard? Are there multiple filter chains or a `permitAll()` covering a new path? Is a service method missing object authorization?

### Step 4 — Check gateway, issuer, and cache

Is the gateway forwarding raw tokens to the wrong backend? Does anything trust client `X-Audience`/`X-Issuer` headers? Is the Redis key missing `expectedResourceId` or RS caller context causing cross-resource cache hits? Did AS token exchange fall back to forwarding?

### Step 5 — Contain and assess impact

Restore audience denial, block improper service-to-service forwarding, verify cache invalidation and object/tenant permissions. For potentially leaked or abused tokens, rotate/revoke grants per AS policy and verify all RSs/regions stop accepting within the SLO. **Never widen token audience to “fix” 401/403 errors.**

### Step 6 — Close the incident with a regression test

Add an **AS active=true + wrong aud** test matching the exact bug, verifying HTTP challenge and no side effects, cross-RS contract, gateway direct backend, and cache key isolation. Document root cause and accessed data scope without exposing PII/bearer tokens in general reports.

## 40. Pre-production checklist

- [ ] Defined **trusted expected audience** for each RS, never taken from request headers/Host.
- [ ] Documented AS `resource` → `aud` contract per RFC 8707 if deployed.
- [ ] Tested active token with **right aud + right scope + right owner** (positive control).
- [ ] Tested active token with **wrong aud + right scope** (isolates guard).
- [ ] Tested matrix of **each token at right and wrong RSs**, not just a single app context.
- [ ] `aud` as string/list validated via exact match, no faulty substring/case-folding.
- [ ] Missing/null/empty/number/object/mixed-list audience rejected per contract.
- [ ] If multi-audience is supported, recipient-set policy and independent tests exist.
- [ ] AS `active:false` and AS `active:true + wrong aud` tested separately.
- [ ] AS HTTP 401 due to wrong RS caller secret is not mistaken for invalid user token.
- [ ] `BadOpaqueTokenException` and AS outage classified properly in the Spring provider.
- [ ] Custom introspector wired into the **real `SecurityFilterChain`**, not merely present in source.
- [ ] HTTP tests use `Authorization: Bearer ...`; `with(opaqueToken())` used only when testing post-authentication authorization.
- [ ] Wrong audience returns appropriate denial/challenge without executing business handlers or DB writes.
- [ ] Right audience yet missing scope tested for 403 independently.
- [ ] Right audience/scope yet wrong tenant/object tested independently.
- [ ] AS-stub integration verifies form POST, test-only AS caller credentials, and response metadata.
- [ ] Gateway/direct backend/challenge forwarding/duplicate headers/spoofed assertions tested.
- [ ] Service-to-service never forwards wrong-audience tokens; token exchange tested if AS supports it.
- [ ] Never probe opaque tokens sequentially across multiple ASs; issuer routing comes from trusted server mapping.
- [ ] Shared cache keys isolate issuer, RS caller, expected resource ID, policy, and HMAC token fingerprint.
- [ ] Cache payload retains required `aud`, `exp`, `cnf` and enforces absolute TTL/integrity checks.
- [ ] Expired/revoked tokens never accepted past revocation SLO; stale-fill tested when invalidation exists.
- [ ] AS/Redis outage/breaker OPEN **never creates a default principal** or skips audience checks.
- [ ] DPoP/mTLS proof verified per request, never treating cached `cnf` as valid proof.
- [ ] Logs/metrics contain no raw tokens/secrets, token fingerprints, or unnecessary PII.
- [ ] Unit/component/AS-stub/cross-RS/gateway/chaos tests have defined places in CI.
- [ ] Runbooks and SLOs exist for wrong audience, revocation, and AS caller credential rotation.

## 41. Self-check questions

1. Should Orders accept an `active:true` token with `scope=orders.read` yet `aud=billing-api`? Why?
2. What are the differences among **audience**, **scope**, **issuer**, **OAuth client_id**, and **RS introspection caller**?
3. Why does a test where AS returns `active:false` not prove the RS audience guard works?
4. Does RFC 7662 require the AS to return `aud` in every introspection response?
5. If the AS omits `aud` yet the application requires audience, how must the RS handle it?
6. Why is `"orders-api-v2".contains("orders-api")` not valid audience validation?
7. If `aud=["orders-api","billing-api"]`, is the token always accepted at Orders?
8. How does a **multi-audience trust policy** differ from checking list membership?
9. Is RFC 8707 `resource` always equal to the literal `aud`? How do you test the mapping?
10. Why cannot MockMvc's `with(opaqueToken())` serve as proof that `OpaqueTokenIntrospector` is running?
11. What must an AS-stub response contain to **isolate a wrong-audience failure**?
12. Why is a positive right-audience/owner control needed alongside a negative wrong-audience case?
13. When AS returns HTTP 401 due to a wrong RS secret, may the RS return `invalid_token` concluding the user token has the wrong audience?
14. Why should a right-audience token lacking scope return 403 instead of 401?
15. Does checking audience accurately eliminate the need for tenant/order-owner authorization?
16. What risk arises if a shared Redis cache key omits `expectedResourceId` when multiple RSs share credentials?
17. If Orders forwards an Orders-audience token to Billing, what must Billing do?
18. How does RFC 8693 Token Exchange differ from Bearer forwarding, and does a derived token's lifecycle automatically depend on the original by default?
19. Why can an opaque token not be routed to its issuer by decoding its payload like a JWT?
20. During an AS timeout, may an expired-TTL cached positive be used to preserve uptime?
21. Does a DPoP proof with the right method/URL make a wrong-audience token valid?
22. If the gateway returns 401 yet the backend already wrote to the database, has the audience test met security requirements?
23. Which negative tests catch wrongly typed `aud` array schema bugs?
24. Why do multi-region deployments need revoke lag and Redis failover tests alongside audience tests?
25. Which metrics should be tracked to distinguish a gateway routing bug from credential stuffing/replay?
26. Which mutation test catches a developer removing the audience guard while keeping the scope check?

**Key Takeaways:** **Audience testing verifies that a token is accepted only at the Resource Server authorized by the AS**, rather than merely checking whether the token is active or has an API-matching scope name. For opaque tokens, you need **trusted introspection + exact `aud` checks in the RS**, separation of expected resource/caller/issuer/cache contexts, and **AS `active:true + wrong aud`** to test the guard itself. Combine unit tests, MockMvc through Bearer filters, WireMock introspection, cross-RS E2E, gateway, cache/revocation, and DPoP/mTLS tests; always assert **no access granted and zero business side effects** on negative cases. When AS/Redis fails, **fail closed without disguising outages as wrong-audience tokens**.

**Standards, Spring Security docs, and testing tools:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, section 3 on challenges/errors: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, section 2.2 on responses, section 4 on caching, and section 5 on privacy: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*, HTTP 401 and `WWW-Authenticate`: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- WireMock — *Java Stubbing*: https://wiremock.org/docs/stubbing/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
