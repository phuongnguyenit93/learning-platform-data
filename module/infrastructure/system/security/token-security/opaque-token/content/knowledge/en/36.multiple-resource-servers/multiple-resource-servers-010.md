# Testing Multi-Resource Setups

When an **Authorization Server (AS)** issues access tokens for multiple **Resource Servers (RS)** — for example `orders-api`, `billing-api`, and `inventory-api` — successfully testing a single request with `Authorization: Bearer ...` is not enough. A token with `active:true` may **not be intended for the API being called**; two RSs may receive different introspection metadata for the same token; an API gateway may inadvertently forward an access token to an unauthorized backend; or a shared cache may reuse RS A's permissions at RS B.

**Multi-resource testing** is a test suite verifying that **each RS validates the right token, right audience, right scope, right subject, right issuer context, and right resource permissions** — even when multiple RSs share an AS, multiple ASs operate together, multiple pods share a cache, or one service calls another. This lesson belongs to the **Multiple Resource Servers** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, focusing on OAuth 2.0 **opaque access tokens**, RFC 7662 introspection, differences from JWTs, and constraints around scope, audience, expiration, revocation, caching, and availability.

Under **RFC 7662**, the AS **may return different introspection metadata depending on the protected resource asking**. Under **RFC 8707**, clients can specify the target resource when requesting a token; tokens with multiple audiences must be issued under an explicit trust policy. Therefore, **one cannot assume `active:true` or the same `sub` grants access to every RS**.

> **Security invariant:** For a token T, an RS may only allow a request when **a trusted AS verifies T for the right caller/context**, T is valid, **the audience contains that RS**, the operation has a valid scope/authority, and the subject/client has permission on the object/tenant. If evidence is missing, **fail closed**. Do not take expected audience from client headers, do not pick an AS by probing every endpoint with a raw token, do not use another RS's cache, and do not fabricate a principal when introspection is unavailable.

This lesson progresses from **contract**, **test data**, and **unit/component tests** to **integration/end-to-end, security regression, fault injection, and runbook**. Examples use Spring Security Servlet/MVC, Spring Boot, and an AS stub; all endpoint/token names are **synthetic**, without using production tokens.

## 1. What is the goal of multi-resource testing?

A system with multiple Resource Servers must prove **independent properties that hold simultaneously**:

| Property | Test question | Negative example to catch |
| --- | --- | --- |
| **Audience isolation** | Which RS was T issued for? | Billing token accepted by Orders |
| **Scope isolation** | Does T have permission for the operation at the target RS? | `orders.read` used to write an invoice |
| **AS caller isolation** | Do RS A and RS B have appropriate introspection credentials and metadata? | RS B sees sensitive data issued only for RS A |
| **Principal fidelity** | Are `sub`, `client_id`, actor, and tenant preserved with accurate semantics? | Client Credentials treated as an end-user |
| **Revocation consistency** | After revocation, do all RSs stop accepting T within the SLO? | One region still uses a positive cache past TTL |
| **Cache isolation** | Does RS B avoid reading RS A's cached authorities? | Shared Redis keyed solely by raw token |
| **Gateway/chain boundary** | Does the backend RS independently enforce appropriate authn/authz? | Gateway checks audience A, backend B skips checks |
| **Token forwarding** | Is service A allowed to pass T to service B? | A-audience token sent straight to B |
| **Sender constraint** | Is the DPoP/mTLS proof for the request to the target RS valid? | Token copied to another RS and used without proof |
| **Failure containment** | Does an AS/Redis/region outage cause another RS to fail open? | Timeout → returns a default principal |
| **Privacy** | Is caller-scoped metadata leaked across RSs? | Cache shares RS-specific `sub`/`scope` between RSs |

**Checking HTTP 200/401/403 alone is not enough.** You need to verify **which AS endpoint is called, which caller credential is used, which principal/authorities are created, whether the handler runs, which cache is hit, and that no request/token is sent outside the trust boundary**.

## 2. Test architecture: one AS, multiple RSs, gateway, and cache

Suppose a commerce system has three APIs:

- `orders-api`: reads and updates orders; audience is `orders-api`.
- `billing-api`: reads invoices and creates payments; audience is `billing-api`.
- `inventory-api`: checks and adjusts stock; audience is `inventory-api`.

```mermaid
flowchart LR
    CLIENT["Web/Mobile OAuth Client"] --> GW["API Gateway"]
    GW --> ORD["Orders RS"]
    GW --> BILL["Billing RS"]
    GW --> INV["Inventory RS"]
    ORD -->|"introspect RS-Orders credential"| AS["Authorization Server"]
    BILL -->|"introspect RS-Billing credential"| AS
    INV -->|"introspect RS-Inventory credential"| AS
    ORD --> RC[("Scoped introspection cache")]
    BILL --> RC
    INV --> RC
    ORD -. "Service call with token exchange" .-> BILL
    AS --> AUTHDB[("Authoritative grant/token store")]
```

**Trust boundaries to verify:**

1. **Client → Gateway:** identify exactly one credential; TLS, no duplicate `Authorization` or `access_token` in the URL.
2. **Gateway → RS:** do not assume gateway authentication means every backend is inherently trusted.
3. **RS → AS:** each RS has its own caller identity/permission and trusted endpoint configuration.
4. **AS → RS:** only verified metadata, potentially filtered per introspection caller.
5. **RS → shared cache:** keys/payloads must separate issuer, RS caller, audience/policy version, and avoid leaking tokens.
6. **RS A → RS B:** do not forward wrong-audience Bearer tokens; if delegation is needed, use policy-governed token exchange.
7. **RS → business database:** token scope does not replace object/tenant ownership.

**The AS and the gateway must not be treated as the same entity.** The AS is the source of token issuance and state; the gateway may route, normalize requests, or authenticate at the edge, yet a **tested backend authentication contract** is still required.

## 3. Test contract: build a policy table before running tests

An illustrative **resource contract**:

| RS | Trusted audience | Allowed OAuth scopes | AS caller credential | Domain check |
| --- | --- | --- | --- | --- |
| **Orders** | `orders-api` | `orders.read`, `orders.write` | `orders-rs-introspection` | User/client permitted for order/tenant |
| **Billing** | `billing-api` | `billing.read`, `billing.pay` | `billing-rs-introspection` | Payer/invoice/tenant |
| **Inventory** | `inventory-api` | `inventory.read`, `inventory.adjust` | `inventory-rs-introspection` | Warehouse/region/tenant |

**Additional contract items to declare:**

- AS base issuer/identifier, introspection URL, TLS trust, and the **RS introspection caller** credential.
- AS rule for wrong-audience tokens: whether it returns `active:false` to the RS caller or `active:true` + `aud` for the RS to check; tests must cover **both possibilities permitted by the contract**.
- Type of `aud`: string or collection per profile. **No substring matching**.
- Type of `scope`: RFC 7662 HTTP responses usually use a space-delimited string; Spring Security may normalize it into `Collection<String>`.
- `exp`, `nbf`, revocation, cache TTL policies, and the deadline for reflecting revocations across all RSs.
- User tokens vs. Client Credentials / service tokens; `sub`/actor/tenant requirements per operation.
- When multiple audiences exist, whether the AS allows multi-resource tokens and the trust requirements among RSs.
- Layered API error codes: invalid token, insufficient scope, object denied, verification unavailable.

**Expected audience must be server configuration**, never taken from `X-Audience`, `X-Forwarded-Host`, or a client-selected field used as “self-proving token validity”.

## 4. Create intentional token fixtures, not uncontrolled random tokens

A good test fixture set includes both **positive** and **negative** tokens:

| Synthetic token | AS state | `aud` | `scope` | `sub` / principal | Purpose |
| --- | --- | --- | --- | --- | --- |
| `T_ORDER_READ` | active | `orders-api` | `orders.read` | `user-42` | Happy path Orders GET |
| `T_ORDER_WRITE` | active | `orders-api` | `orders.write` | `user-42` | Happy path Orders POST |
| `T_BILL_READ` | active | `billing-api` | `billing.read` | `user-42` | Happy path Billing, rejected at Orders |
| `T_INV_READ` | active | `inventory-api` | `inventory.read` | `svc-inventory` | Test service client identity |
| `T_WRONG_SCOPE` | active | `orders-api` | `billing.read` | `user-42` | Right audience, wrong scope |
| `T_MULTI_AUD` | active | [`orders-api`, `billing-api`] | `orders.read billing.read` | `user-42` | Multi-audience if AS permits |
| `T_UNKNOWN` | inactive | not provided | not provided | not provided | Unknown/invalid |
| `T_REVOKED` | inactive | not provided | not provided | not provided | Revoked (client not told why) |
| `T_EXPIRED` | inactive or active with past `exp` rejected by RS | per AS contract | any | `user-42` | Expiration inconsistency |
| `T_CLIENT_CC` | active | `orders-api` | `orders.sync` | Client/service | Must not impersonate user |
| `T_TENANT_A` | active | `orders-api` | `orders.read` | `user-43` | Forbidden from reading tenant B |
| `T_DPOP` | active; `cnf.jkt` | `orders-api` | `orders.read` | `user-42` | Sender-bound proof |
| `T_MTLS` | active; `cnf["x5t#S256"]` | `billing-api` | `billing.read` | `svc-billing` | Certificate binding |

**Do not use fixture names like `T_ORDER_READ` in production logs**. In tests, the token string should be an **opaque synthetic identifier**, such as `opq_test_order_read_01`. **Do not read the payload of an opaque token** to decide audience; the fixture response from the AS stub is the source of metadata.

**Do not assign the meaning “revoked” solely from `active:false`** in real systems: RFC 7662 uses the same result to mask invalid, unknown, expired tokens, or callers not permitted to introspect a specific token.

## 5. Threat model specific to multi-Resource-Server systems

```mermaid
flowchart TD
    ATT["Attacker có T hoặc kiểm được request"] --> Q{"Thử đường nào?"}
    Q --> A["Gửi token Orders sang Billing"]
    Q --> B["Dùng scope tên giống nhưng audience sai"]
    Q --> C["Ép gateway forward Authorization"]
    Q --> D["Dùng cache principal từ RS khác"]
    Q --> E["Đổi header issuer/audience/tenant"]
    Q --> F["Lợi dụng AS/Redis outage"]
    Q --> G["Replay DPoP proof / dùng cert giả"]
    A --> DENY["Cross-resource deny"]
    B --> DENY
    C --> DENY
    D --> DENY
    E --> DENY
    F --> DENY
    G --> DENY
```

| Attacker capability | Test scenario | Defensive design |
| --- | --- | --- |
| Obtains a Bearer token meant for Orders | Calls Billing with that exact token | Billing checks exact `aud=billing-api` |
| Has high-scope token for wrong RS | `orders.write` calls Billing pay | Never use scope as proof of audience |
| Controls headers | `X-Tenant: admin`, `X-Audience: billing-api` | Never trust client-asserted metadata |
| Can call Gateway | Attempts direct backend route / gateway bypass | Backend validation / trusted identity assertion |
| Uses token during AS timeout | Tries exploiting fail-open / cached principal past TTL | Fail-closed / short TTL |
| Sends different tokens for same user | Reuses cache keyed by `sub` | Key by token fingerprint and caller |
| One RS is compromised | Sends received token to another RS | Audience restriction and sender constraints |
| Forged certificate/header | Self-asserted `X-Client-Cert` | Trust only TLS/gateway-verified certificates |

**Being opaque does not stop a token from being copied**: a **Bearer** opaque token is still a credential anyone holding it can try to use. Audience restriction helps other RSs reject it, but if a token has **multiple audiences**, one legitimate RS can present the token to another RS; RFC 8707 warns to consider higher trust requirements for multi-audience Bearer tokens.

## 6. Test hierarchy: unit, component, integration, contract, E2E, and chaos

| Test level | Suggested tools | What it proves | What it does not prove |
| --- | --- | --- | --- |
| **Unit** | JUnit 5, fake introspector | Exact audience logic, scope, issuer/caller guards | Real AS HTTP, bean wiring |
| **Spring Component** | MockMvc with filter chain and injected fake introspector | Spring filters/authz routes execute | Usually no real AS network |
| **AS-stub integration** | WireMock/MockWebServer, SpringBootTest, real HTTP headers | POST introspection/credentials, AS response mapping, chain | Full production proxy/cache topology |
| **Cross-RS contract** | Running Orders/Billing/Inventory app contexts | Positive at target RS, negative at remaining RSs | Cross-region/production gateway failures |
| **E2E** | Testcontainers / real service endpoints / real gateway | Forwarding, TLS, routing, cache behavior | Long-term revoke lag if test is too short |
| **Chaos/fault injection** | AS timeout/5xx, Redis failover, network partition | Fail-closed, SLO, recovery | Business correctness without domain assertions |
| **Security regression** | Negative test suite re-run in CI | Prevents cross-resource replay after changes | Absolute guarantee against every vulnerability |

**Do not substitute one level for another.** `MockMvc.with(opaqueToken())` helps simulate an authenticated principal for controller tests, but typically **skips `BearerTokenAuthenticationFilter`, `OpaqueTokenIntrospector`, and the AS**; it **cannot prove cross-resource introspection**.

**To truly prove multi-RS behavior**, tests must instantiate **at least two Resource Server security contexts** with different expected audiences and AS caller identities, or call two equivalent deployments in the same test environment.

## 7. Token acceptance matrix per Resource Server: testing positive and negative side by side

Assumptions:

- All tokens in the table below are issued/recognized by a trusted AS.
- Each RS checks exact audience and operation scope per the `resource contract`.
- `T_MULTI_AUD` is **officially issued by the AS for both resources** and allowed by domain policy; if AS policy forbids multi-audience, tests must expect **rejection at issuance**.
- Order/invoice/warehouse fixtures permit the corresponding operation in positive cases.

| Token / API | Orders GET | Orders POST | Billing GET | Billing PAY | Inventory GET |
| --- | --- | --- | --- | --- | --- |
| **T_ORDER_READ** | **ALLOW** | 403 missing scope | **REJECT wrong aud** | REJECT wrong aud | REJECT wrong aud |
| **T_ORDER_WRITE** | 403 if lacking read | **ALLOW** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_BILL_READ** | REJECT wrong aud | REJECT wrong aud | **ALLOW** | 403 missing scope | REJECT wrong aud |
| **T_INV_READ** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | **ALLOW** if domain policy accepts |
| **T_WRONG_SCOPE** | 403 missing `orders.read` | 403 missing `orders.write` | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_MULTI_AUD** | **ALLOW** | 403 missing write | **ALLOW** | 403 missing pay | REJECT wrong aud |
| **T_UNKNOWN / T_REVOKED** | 401 | 401 | 401 | 401 | 401 |
| **T_CLIENT_CC** | 403 if endpoint is user-only | 403 if endpoint is user-only | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |

**Do not interpret every “REJECT wrong aud” cell as a single untested fixed status.** The AS may return `active:false` to an RS lacking permission to introspect T; or the AS returns `active:true` + another `aud` and RS policy must block it. Both must end in **no access granted**, typically 401 `invalid_token` on a Bearer RS.

**Automate the matrix** as tabular data / test vectors, rather than writing one happy-path test by hand and assuming the rest of the cells hold.

## 8. AS introspection and caller isolation: same token, potentially different results

Per RFC 7662, the AS **MAY respond differently to different protected resources**. For example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=T_MULTI_AUD&token_type_hint=access_token
```

The AS might return for **Orders caller**:

```json
{
  "active": true,
  "sub": "orders-pseudonym-42",
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read",
  "exp": 1999999999
}
```

With the same token, **Billing caller** might receive:

```json
{
  "active": true,
  "sub": "billing-pseudonym-42",
  "aud": ["orders-api", "billing-api"],
  "scope": "billing.read",
  "exp": 1999999999
}
```

This is an **illustrative AS profile scenario**, with no default requirement that the AS always swaps `sub` or filters `scope`. Still, RSs and caches must **support the assumption that responses are scoped per caller**.

**Tests must verify:**

1. Orders calls the AS with credential `orders-rs-introspection`; Billing uses `billing-rs-introspection`.
2. If Orders' secret/certificate is used at Billing → test catches the misconfiguration or AS policy denies per contract.
3. Same token T with two callers → metadata/visibility matches the profile, **no cross-sharing of cache payloads**.
4. AS returns `active:false` for a caller not allowed to view the token → RS does not try “probing” with another caller's credential.
5. AS HTTP 401 due to invalid **RS caller credentials** → dependency/config error, do not infer the user token is revoked.
6. Token policy (aud/scope) is applied **after introspection** by the RS itself, even when the AS returns `active:true`.

**Privacy:** `sub` may be pseudonymous per resource; tests must not “link” Orders/Billing identities based on email or user ID that the AS has not authorized disclosing.

## 9. RFC 8707 Resource Indicators: test right from token issuance

**RFC 8707** lets a client send the `resource` parameter to indicate the target API when requesting authorization or an access token. It is an **absolute URI** without a fragment; when the AS implements this profile, clients should pick the right URI instead of requesting an “anywhere” token.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <oauth-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders
```

The AS may **map the resource URI** to audience identifier `orders-api`; not every AS uses the URI itself as the literal `aud`. The test contract must specify this mapping.

| Token request | AS behavior to verify | Subsequent RS |
| --- | --- | --- |
| `resource=.../orders`, `scope=orders.read` | AS accepts client/grant and issues Orders audience | Orders accepts per policy; Billing rejects |
| `resource=.../billing`, `scope=billing.read` | Issues Billing audience | Billing accepts; Orders rejects |
| `resource=.../unknown` | AS returns `invalid_target` if resource is invalid per policy | Does not issue a broad access token |
| `resource=.../orders` + `scope=billing.pay` | AS rejects invalid combination | Does not grant out-of-target scope |
| Two `resource` parameters | AS handles per multi-resource policy | Do not accept multi-aud token if AS disallows |
| Client not granted Orders resource | AS denies | No “try RS to see if AS says active” |

**RFC 8707 does not force the AS to accept every `resource` sent by a client.** Resource mapping, scopes, and audiences are **AS policy**. A test that only checks the response token string is **insufficient**; you must introspect at the appropriate RS and verify the actual audiences/scopes.

## 10. Multi-audience tokens: test policy and confused deputy warnings

A token:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read billing.read",
  "client_id": "sales-portal"
}
```

may be **accepted by both RSs as far as audience goes** if validly issued by the AS, yet **that does not allow every operation**.

**Cases to test:**

- Orders GET requires `orders.read`; Billing GET requires `billing.read`.
- Orders POST without `orders.write` → 403 even though `aud` contains Orders.
- Billing PAY without `billing.pay` → 403.
- RS A forwards that token to RS B **only when the architecture and trust level allow it**; a compromised RS can abuse privileges at the other RS.
- Scope names not partitioned by RS can cause collisions (for instance, both using `read`): require issuer/resource-qualified policy rather than ambiguous string matching.
- If production policy requires **single audience** for sensitive operations, test **rejection** of multi-audience tokens right at AS issuance or at RS policy.

**Do not confuse “multi-audience can be valid per spec” with “multi-audience should always be used”.** RFC 8707 highlights the risk of a Bearer token having multiple recipients; a token leaked at one RS can be presented to another RS listed in `aud`. By least privilege, prefer narrow-audience tokens when possible.

## 11. Token forwarding between two RSs: mandatory negative tests

Unsafe flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Orders RS
    participant B as Billing RS
    C->>A: Bearer T_ORDER_READ (aud=orders-api)
    A->>A: Introspect T; authorize orders.read
    A->>B: Forward same Bearer T_ORDER_READ
    B->>B: Introspect; aud không chứa billing-api
    B-->>A: Reject invalid_token
    A-->>C: Không công nhận Billing operation
```

**Tests must not expect B to “know A already authenticated it”** and let a wrong-audience token pass. A is a valid RS for T, **not automatically an OAuth client authorized to use T at every backend**.

### When is forwarding allowed?

Only when the token's **audience includes B** and a trusted delegation/forwarding policy permits it, or the system uses **AS-issued token exchange / service-to-service authorization**. For microservices sharing a trust boundary, **mTLS workload identity** or signed internal assertions may be used by design, **without silently skipping identity/actor/authorization verification**.

**Negative tests:**

1. A receives `T_ORDERS`, calls B with the same T → B rejects.
2. A changes `X-Audience=billing-api` to coerce B → B still rejects.
3. A injects `X-Authenticated-User=user-42` → B does not trust it from an untrusted hop.
4. Token belongs to service identity A without Billing scopes → B rejects.
5. A forwards token to a wrong host or across a cross-host redirect → test verifies **raw token is not leaked**.

**Security audits** must distinguish client-to-A requests from A-to-B requests, logging route/correlation ID and verified actor context, never logging bearer values.

## 12. RFC 8693 Token Exchange: test delegation instead of arbitrary forwarding

**OAuth 2.0 Token Exchange (RFC 8693)** lets a client/service present a `subject_token` to obtain a new token suited for a target **resource/audience**, subject to AS policy.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Orders API
    participant AS as Authorization Server
    participant B as Billing API
    C->>A: Bearer T_ORDER (aud=orders-api)
    A->>AS: token exchange subject_token=T_ORDER, resource=Billing
    AS->>AS: Authenticate A, authorize exchange/delegation
    AS-->>A: T_BILLING_DELEGATED (aud=billing-api, limited scope)
    A->>B: Bearer T_BILLING_DELEGATED
    B->>AS: introspect T_BILLING_DELEGATED
    AS-->>B: active=true, aud=billing-api, scopes
    B->>B: Kiểm subject/actor/tenant và billing operation
```

Illustrative request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDER_READ&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

**Invariants to test:**

- A is **authenticated** and **authorized** by the AS to perform token exchange; not anyone holding `T_ORDER` can exchange it.
- `subject_token` is verified by the AS and fits the grant. If `actor_token` is present, verify actor/delegation per profile.
- The new token has `aud=billing-api` and AS-approved scopes, **never broader than policy allows**.
- B **does not accept** the original `T_ORDER`, but can accept the exchanged token while active.
- Subject/actor/tenant are not lost when the business logic needs to distinguish “who requested” from “which service is acting”.
- **Revoking the original token does not automatically mean the exchanged token is revoked**: RFC 8693 does not link the two tokens' lifecycles by default; test propagation against the **actual AS profile**.
- Token exchange **does not** allow self-granting `ROLE_ADMIN` or bypassing user consent/authorization.

This is a **separate contract that an AS might not support**. Do not assume every OAuth deployment supports RFC 8693 by default or fall back to forwarding when exchange is denied.

## 13. Spring Security: each RS must have independent security configuration

Example **Orders** configuration:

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

Example **Billing** configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: billing-rs-introspection
          client-secret: ${BILLING_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: billing-api
```

**Do not copy Orders' configuration verbatim to Billing and only change the service port.** Multi-resource tests must compare **audience config, introspection caller ID, scopes, endpoint policies, token exchange permissions, and cache namespaces**.

**`client-id` in this configuration is the RS identity used to query the AS**, not necessarily identical to the OAuth client's `client_id` in token metadata. For example, `sales-portal` might be issued a token for Orders, while `orders-rs-introspection` uses Basic/mTLS so the AS allows it to introspect.

By default, Spring Security Resource Server maps `scope` into authorities like `SCOPE_orders.read`. **It does not guarantee automatic exact `aud` validation for every application's policy**; explicit rules and integration tests proving those rules execute are required.

## 14. Java: `AudienceGuardIntrospector` for independent per-RS testing

A decorator that checks **exact audience** while preserving the principal/authorities verified by the AS delegate:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceGuardIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceGuardIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expected audience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !accepts(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Token is not for this resource");
        }
        return verified;
    }

    private boolean accepts(Object aud) {
        if (aud instanceof String single) {
            return expectedAudience.equals(single);
        }
        if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String text) || text.isBlank()) {
                    return false; // Collection sai schema bị từ chối.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // Thiếu aud hoặc sai kiểu => fail closed.
    }
}
```

**Why type-checking matters:** `"orders-api-extra"` must not substring-match `"orders-api"`. A list `aud` must contain the **exact** identifier; do not coerce numbers/objects/nulls to strings by default.

**This is the RS's token-level admission policy**, not scope or object permission checking. If the AS does not provide `aud` in the current profile, you must **establish another authoritative AS–RS contract** or deny, never taking `aud` from the caller's request.

## 15. Spring Boot wiring: standard delegate and RS-specific guard

A bean wiring using a Spring Security version supporting `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+ and compatible releases):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class ResourceIntrospectionConfiguration {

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
        return new AudienceGuardIntrospector(asDelegate, expectedAudience);
    }
}
```

**Version-dependent correctness:** Spring Security may use different HTTP clients/constructors across releases; Spring Boot may back off auto-configuration when a custom bean is defined. **Tests must verify the `SecurityFilterChain` is actually using the guarded bean**, not the raw delegate or another introspector attached via the DSL.

**If there are multiple `SecurityFilterChain` beans in the same service**, configure the guard and route matcher properly on each chain. Test allowed routes, routes that should deny, and direct backend URLs.

## 16. Java: per-RS scope and domain authorization

Example where `orders-api` permits read/write by HTTP method:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            // Chỉ với API stateless không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Billing** will have its own rules such as `SCOPE_billing.read` and `SCOPE_billing.pay`. Do not use a generic `hasAuthority("SCOPE_read")` across APIs if AS scopes are not unambiguously scoped. Where real policy involves user-specific or tenant-specific data, `hasAuthority` is only a **necessary condition**; domain ownership checks must be added at the service/database layer.

**CSRF:** `csrf.disable()` is only an option for Bearer-only stateless APIs. For BFFs or browser-cookie-authenticated endpoints, CSRF protection is required. Do not copy it and disable a protection layer in another architecture.

## 17. Unit testing the audience guard: cross-resource denial must be explicit

Unit test verifying the guard without HTTP:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardIntrospectorTest {
    private OpaqueTokenIntrospector delegateWith(Object aud) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("sub", "user-42", "aud", aud), List.of());
    }

    @Test
    void ordersTokenAcceptedAtOrders() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api"), "orders-api");
        assertNotNull(guard.introspect("T_ORDER_READ"));
    }

    @Test
    void ordersTokenRejectedAtBilling() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api"), "billing-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_ORDER_READ"));
    }

    @Test
    void validMultiAudienceMayMatchConfiguredRs() {
        var guard = new AudienceGuardIntrospector(
            delegateWith(List.of("orders-api", "billing-api")),
            "billing-api");
        assertNotNull(guard.introspect("T_MULTI_AUD"));
    }

    @Test
    void substringAudienceIsRejected() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api-staging"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_WRONG_AUD"));
    }

    @Test
    void unknownAudienceTypeIsRejected() {
        var guard = new AudienceGuardIntrospector(
            delegateWith(List.of("orders-api", 123)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_MALFORMED_AUD"));
    }
}
```

**Additional unit cases:** missing `aud`, null, empty collection, object/map/number, blank configured expected audience, delegate returning null, delegate throwing `BadOpaqueTokenException` or `OAuth2IntrospectionException`; test that the guard **does not swallow errors and never fabricates a principal**.

**Unit tests prove only the guard logic**, not that the AS verified the token or that Spring wired the guard into the `SecurityFilterChain`. Those two require the integration tests in the next sections.

## 18. MockMvc: distinguishing a mock `Authentication` from running the real filter chain

Spring Security Test provides `opaqueToken()` to create a mock `Authentication`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Trích đoạn test: mvc đã được @Autowired, route/domain fixture tồn tại.
mvc.perform(get("/api/orders/42").with(
        opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

**This is not an introspection integration test.** `with(opaqueToken())` normally bypasses Bearer header extraction, AS HTTP calls, and custom `OpaqueTokenIntrospector` beans. It can turn tests green even when the production configuration **is not checking audience at all**.

### Three test goals to separate

| Goal | Suitable test approach | Common pitfall |
| --- | --- | --- |
| Controller requires `SCOPE_orders.read` authority | `with(opaqueToken())` and domain fixture | Thinking the AS was called |
| RS audience guard must run | Request with **raw Bearer header** through chain + fake/real introspector | Using `with(opaqueToken())` and skipping the guard |
| AS caller isolation / HTTP request | Running **real AS stub** + HTTP client introspection | Mocking only `OAuth2AuthenticatedPrincipal` |

Example going through the filter:

```java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Không dùng .with(opaqueToken()); Bearer token đi từ HTTP header.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_BILL_READ"))
    .andExpect(status().isUnauthorized());
```

This test proves wiring only **when** the test instance actually uses the registered `SecurityFilterChain` and custom introspector, and the AS stub returns `active:true, aud=billing-api`. Add **AS request verification** and assertions that the controller was not invoked.

## 19. AS stub integration: testing metadata and real HTTP introspection

A practical pattern with **WireMock** and `@SpringBootTest`. Assumes the test targets **Orders** with `AudienceGuardIntrospector` from sections 14–15, and `/api/orders/42` has a matching domain fixture.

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
class OrdersIntrospectionIntegrationTest {

    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static {
        AS.start();
    }

    @Autowired
    MockMvc mvc;

    @DynamicPropertySource
    static void introspectionProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-introspection");
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        properties.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void clearAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Test
    void tokenActiveForBillingIsRejectedByOrders() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILL_READ"))
            .willReturn(okJson(
                "{\"active\":true,\"sub\":\"user-42\","
              + "\"aud\":\"billing-api\",\"scope\":\"billing.read\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILL_READ"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILL_READ"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenIsNotAuthenticated() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Limitations and conditions:** this test example uses a WireMock dependency compatible with your running Spring Boot/JUnit version. Check test startup order, WireMock lifecycle, servlet context, and timeouts; never use raw production secrets. `matching("Basic .+")` only verifies the scheme; an additional test should safely verify **Orders' exact test credential**, without logging it. If the app uses caching, disable cache or use distinct tokens/namespaces so AS call counts are accurate.

**Do not conclude “Orders rejects `T_BILL_READ`” if the AS returned `active:false` from the start**: the test above intentionally makes the AS return **`active:true` with the wrong audience**, thereby proving the **RS audience guard** is the layer rejecting it.

## 20. Cross-RS contract runner: one test suite, three applications

To truly test **multi-resource** behavior, run **two or three Spring Boot applications** (or containers) pointing to the AS stub with different audience/caller configs. A test manifest should specify:

```yaml
testResources:
  orders:
    baseUrl: http://orders-test:8080
    audience: orders-api
    introspectionCaller: orders-rs-introspection
    readPath: /api/orders/42
  billing:
    baseUrl: http://billing-test:8080
    audience: billing-api
    introspectionCaller: billing-rs-introspection
    readPath: /api/invoices/55
  inventory:
    baseUrl: http://inventory-test:8080
    audience: inventory-api
    introspectionCaller: inventory-rs-introspection
    readPath: /api/stock/sku-100
matrix:
  - token: T_ORDER_READ
    target: orders
    expectedHttp: 200
  - token: T_ORDER_READ
    target: billing
    expectedHttp: 401
  - token: T_BILL_READ
    target: billing
    expectedHttp: 200
  - token: T_BILL_READ
    target: orders
    expectedHttp: 401
```

This is an **application-specific test specification**, not YAML understood automatically by Spring Boot or WireMock. A test harness reads the manifest, prepares domain fixtures, executes requests, and verifies responses + AS caller identity.

### Java parameterized contract test (fragment)

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

class MultiResourceContractTest {
    private final RestTemplate http = new RestTemplate();

    static Stream<Arguments> vectors() {
        return Stream.of(
            Arguments.of("orders", "/api/orders/42", "T_ORDER_READ", 200),
            Arguments.of("billing", "/api/invoices/55", "T_ORDER_READ", 401),
            Arguments.of("billing", "/api/invoices/55", "T_BILL_READ", 200),
            Arguments.of("orders", "/api/orders/42", "T_BILL_READ", 401)
        );
    }

    @ParameterizedTest
    @MethodSource("vectors")
    void targetSpecificTokenContract(
            String resource, String path, String token, int expectedStatus) {

        String baseUrl = switch (resource) {
            case "orders" -> System.getProperty("test.orders.base-url");
            case "billing" -> System.getProperty("test.billing.base-url");
            default -> throw new IllegalArgumentException("unknown resource");
        };
        if (baseUrl == null) throw new IllegalStateException("Missing test URL");

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);
        var request = new HttpEntity<Void>(headers);

        // RestTemplate mặc định ném exception cho 4xx/5xx.
        // Trong test harness, cấu hình ResponseErrorHandler để đọc status,
        // hoặc bắt HttpStatusCodeException và lấy status.
        int status;
        try {
            status = http.exchange(baseUrl + path, HttpMethod.GET,
                    request, String.class).getStatusCode().value();
        } catch (org.springframework.web.client.HttpStatusCodeException ex) {
            status = ex.getStatusCode().value();
        }
        assertEquals(expectedStatus, status);
    }
}
```

**This test fragment requires two RSs already running and fixtures allowing `user-42` to read the corresponding order/invoice.** Never point `-Dtest.orders.base-url` at production. Every positive case must have an explicit **object authorization fixture**, avoiding cases where an RS returns 403 because the object does not exist and falsely fails a “right-audience token” test.

**Do not assert status alone:** after each case, the AS stub should verify the right caller ID; service handlers and audits should see the right principal; and tokens must never be sent to endpoints outside the trusted AS.

## 21. Measuring HTTP failure types: 400, 401, 403, 503

| Multi-RS scenario | Decision layer | Target response |
| --- | --- | --- |
| Two `Authorization` headers, or header + query token | Invalid/ambiguous request credential | Usually **400 `invalid_request`** per resolver policy |
| Missing Bearer on protected route | Unauthenticated | **401** |
| AS returns `active:false` | Token not recognized by AS | **401 `invalid_token`** |
| Orders token presented to Billing, AS returns `active:true` wrong aud | Billing audience guard | Usually **401 `invalid_token`** |
| Billing token right aud but missing `billing.pay` | Billing authorization | **403 `insufficient_scope`** or 403 |
| User has scope but invoice belongs to another tenant | Domain policy | **403/404** depending on anti-enumeration |
| Wrong RS introspection secret → AS HTTP 401 | RS-to-AS dependency/config error | **Do not call it invalid user token**; custom 5xx/503 |
| AS timeout, no cached result within TTL | Verification unavailable | Can be **503** when handler configured |
| Shared Redis down and no AS | Verification unavailable | Grant no access; can be 503 |
| Sender-bound token missing proof | Request-level authentication failure | Reject per DPoP/mTLS policy |

Two illustrative HTTP responses:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="billing-api", error="insufficient_scope", scope="billing.pay"
Cache-Control: no-store
```

**Do not assume Spring Security returns every challenge/503 exactly as tabled.** `BearerTokenAuthenticationEntryPoint`, `AccessDeniedHandler`, and custom `AuthenticationServiceException` mapping depend on version and filter chain. Test **real HTTP** and response headers to verify the contract. Never expose `sub`, `client_id`, raw tokens, or AS exception messages via `error_description`.

## 22. Tenant and object-level authorization: same scope does not mean same data

A token `T_ORDER_READ` may belong to `user-42` and `tenant-a`. It must not read `/api/orders/777` belonging to `tenant-b` just because `aud` and `scope` match.

```mermaid
flowchart TD
    T["Bearer T_ORDER_READ"] --> A{"active + aud=orders-api?"}
    A -- "Không" --> N1["401"]
    A -- "Có" --> S{"Có SCOPE_orders.read?"}
    S -- "Không" --> N2["403"]
    S -- "Có" --> TEN{"Tenant từ trusted data có match object?"}
    TEN -- "Không" --> N3["403/404"]
    TEN -- "Có" --> OWN{"User/client được xem order này?"}
    OWN -- "Không" --> N3
    OWN -- "Có" --> OK["Allow"]
```

**Tenant/object tests need at least:**

- Same token T, object of same subject/tenant → may return 200.
- Same T, object in same RS but different tenant → deny.
- T has read scope but object belongs to another user → deny if unshared.
- Client-sent `X-Tenant-ID: tenant-b` → does not replace trusted tenant identity.
- `sub` from Orders introspection differs from `sub` from Billing under a pseudonymization profile → **do not auto-join** across RSs without a trusted mapping.
- Client Credentials token has no end-user → `client_id` must not be treated as an owner user.
- Actor/delegated tokens must verify **acting service** and **end user** when the operation requires both.
- Test changing object permissions **after the token was introspected and cached**: domain policy must reflect the change per contract.

A `@PreAuthorize("hasAuthority('SCOPE_orders.read')")` **does not check ownership automatically**. Policies are needed at the service/repository layer, ensuring they cannot be bypassed by self-invocation or proxy configuration.

## 23. Gateway and service mesh: does the backend still authenticate?

A common design uses an **API gateway** that validates Bearer tokens before forwarding requests to microservices. There are two main models:

| Model | Evidence used by backend | Conditions to verify |
| --- | --- | --- |
| **Each RS introspects tokens itself** | Raw Bearer token the backend is permitted to receive | Each RS independently verifies AS, audience, scope, object |
| **Gateway authenticates and forwards trusted assertion** | Signed assertion/service identity or one protected by a trusted mTLS channel | Gateway truly validates token for the right RS and audience; backend verifies signature/issuer/aud/exp and ignores client headers |

**Do not treat this as equivalent**:

```http
GET /api/invoices/55 HTTP/1.1
Host: billing.internal
X-Authenticated-User: user-42
X-Audience: billing-api
```

These two headers can be forged by callers if the backend is exposed or the gateway fails to scrub them. They are **not OAuth proof**. If propagated identity is used, tests must prove headers/assertions are **stripped at external ingress, generated anew by the trusted gateway, and verified at the backend**.

### Mandatory gateway E2E tests

1. Orders token calls `/billing` via gateway → reject.
2. Orders token calls Billing internal endpoint directly (if open in test env) → still rejected per backend policy.
3. Client sends fake `X-Authenticated-User`/`X-Audience` → no access granted.
4. Gateway misroutes or changes path prefix → expected audience does not change based on client input.
5. Two `Authorization` lines, or comma-joined values → never pick first/last token.
6. Redirect from Billing to an external host → raw bearer token **is not forwarded** externally.
7. Gateway and backend observe the same **trusted correlation ID**, without logging raw tokens.
8. Valid token but backend object authorization denies → gateway does not turn the response into success.

**Single-pass gateway token checks are insufficient if the backend lacks a protective trust contract.** On the other hand, repeating HTTP introspection at every hop is not strictly necessary if the backend receives a signed assertion with the proper audience/expiry exclusively from a trusted gateway; however, that model is a **distinct authentication design requiring its own tests**, not an excuse to drop validation.

## 24. Shared introspection cache: test against cross-RS metadata leaks

Under RFC 7662, the AS can return **caller-specific metadata**. If a Redis cluster is shared by Orders and Billing, a key of only `HMAC(token)` is insufficient when the two RSs receive different projections.

**Sample cache key**:

```text
K = (
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  rsPolicyVersion,
  HMAC(cacheKeySecret, opaqueToken)
)
```

`expectedResourceId` is the server-configured identifier of the **specific RS / resource cluster**. It is crucial if Orders and Billing operationally share the **same introspection credential**: sharing a caller identity **must not** let two RSs share an authority projection. An HMAC fingerprint alone does not protect the cache payload; Redis ACL/TLS, strict codec/schema, and integrity (MAC/AEAD) when required by the trust boundary are needed.

**Test contract:**

| Case | AS response | Cache assertion |
| --- | --- | --- |
| Orders introspects `T_MULTI_AUD` | `scope=orders.read`, Orders pseudonym subject | Stored only in Orders caller namespace |
| Billing introspects same T | `scope=billing.read`, Billing pseudonym | **Must not hit Orders entry** |
| Same token, two AS issuers | Metadata may differ | Namespaced by trusted issuer |
| Same caller credential, different Orders/Billing expected resource | RSs may apply different policies | Namespace must separate `expectedResourceId` |
| Same RS after policy change | Scope/role mapping changes | New `policyVersion` does not read stale projection |
| Tokens T1/T2 with same `sub` | Different audiences/scopes | Never cache by user ID |
| Positive cached before revocation | `active:true` still within TTL | Stops after TTL/invalidation within revoke SLO |
| Redis outage + AS healthy | No L2 | May introspect directly if cache is purely optimization |
| Redis outage + AS outage | No verification source | Fail closed, never return default principal |

**A cached result does not make scope or object authorization immutable.** Even on a cache hit, the RS must evaluate current token-level policies and domain authorization. If Redis serves as a **mandatory revocation ledger**, a Redis outage must not be bypassed by “calling AS and allowing” unless AS verification authoritatively enforces that revocation policy too.

**TTL:** RFC 7662 forbids caching beyond `exp` when that field is present in the response. Designs also require revocation SLOs and AS invalidation events; never extend TTL on cache hits and never use unbounded stale-while-revalidate for `active:true`.

## 25. Revocation across multiple RSs: testing eventual consistency and races

When the AS revokes T, each RS/region may continue receiving a **cached positive introspection result** for a finite window. Tests must measure **from AS revoke commit until every affected RS rejects the token**.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test coordinator
    participant AS as Authorization Server
    participant OA as Orders RS A
    participant OB as Orders RS B
    participant BI as Billing RS
    participant C as Shared/Regional Cache
    T->>OA: T_ORDER_READ (warm positive)
    OA->>AS: introspect
    AS-->>OA: active=true
    OA->>C: cache positive + absolute TTL
    T->>AS: Revoke token T_ORDER_READ
    AS->>AS: Commit revoke
    AS-->>C: Authenticated invalidation event
    T->>OB: Gọi Orders bằng T_ORDER_READ
    OB->>C: Re-check cache/invalidation
    OB->>AS: Introspect lại khi cần
    AS-->>OB: active=false
    OB-->>T: 401
    T->>BI: Gọi Billing với token đó
    BI-->>T: Reject wrong resource / inactive
```

**Important race conditions:**

1. **Stale fill:** an AS `active:true` response received prior to revocation gets written to Redis **after** the invalidation event → resurrects the cache entry.
2. **Event lag:** RS A received the revocation, RS B has not.
3. **L1/L2 mismatch:** Redis deletes the entry while JVM local cache retains positive state.
4. **Replica lag:** AS region B still returns active after a primary commit.
5. **Cache failover:** an older Redis replica restores a deleted record.
6. **Token exchange:** derived tokens have their own lifecycle; revoking the original does not automatically revoke derived tokens under RFC 8693.

**Practical test:** warm cache for a synthetic token, flip the AS stub state `active:true → false`, emit the event, and concurrently call multiple RSs/pods inside and outside the TTL; measure the last accepted request. If the design claims to block stale fills after an event, test **generation/tombstone/CAS**. If revocation needs are tighter than TTL can satisfy, design **authoritative revalidation** rather than just “lowering TTL”.

## 26. Multi-AS: do not guess the issuer from an opaque token or probe all ASs

An enterprise may operate multiple issuers:

```text
Issuer-A: https://auth-a.example.test
Issuer-B: https://auth-b.example.test
Orders RS tin Issuer-A cho khách hàng nội bộ.
Billing RS chỉ nhận Issuer-B cho đối tác.
```

**Opaque tokens have no self-readable, verifiable issuer claim like JWTs**. A request containing `T` does not allow an RS to infer which AS issued it from an unauthenticated prefix, Base64 decoding, or a client's `X-Issuer` header.

| Negative test | Expected |
| --- | --- |
| Token A sent to RS trusting only issuer B | RS does not arbitrarily send T to AS-A if AS-A is unconfigured; rejects |
| Client sends `X-Issuer: https://evil.example` | No SSRF / no introspecting raw token against client URL |
| AS-A times out | Does not send T to AS-B “to try its luck” |
| Two ASs issue identical token strings in fixtures | Cache isolates issuer context |
| A's AS caller credential used with B | Rejects caller authentication / config alert |
| Mixed issuer grants in same session | Explicit policy; never mix subjects/roles |
| One AS returns `active:false` | Do not infer token is revoked at another issuer |

If legitimate multi-AS routing exists, it must rely on **trusted server-side mapping**, such as authenticated route results, an AS-designed token registry/namespace, or a token exchange system. **Never scan every AS with raw tokens**, as that causes credential exfiltration and trust confusion.

## 27. Sender-constrained tokens: DPoP/mTLS tests at each RS

An opaque token may be bound by the AS to a key or certificate:

- **DPoP (RFC 9449)**: token carries `cnf.jkt` metadata. The client sends `Authorization: DPoP T` with a signed **DPoP proof JWT** containing `htm`, `htu`, `iat`, `jti`, `ath`, and a nonce if required by the profile.
- **mTLS certificate-bound (RFC 8705)**: `cnf["x5t#S256"]`; the RS compares the fingerprint against the certificate **verified by the TLS stack / trusted proxy**.

| Request | Orders RS | Billing RS | Conclusion |
| --- | --- | --- | --- |
| `T_DPOP` valid Orders aud + valid host/method/key proof | May proceed to scope/object checks | Wrong audience | PoP does not replace audience |
| `T_DPOP` valid key but proof `htu` points to Billing, calling Orders | Reject proof | N/A | Proof must bind to current RS URL |
| `T_DPOP` with `ath` not matching token | Reject | Reject | Cannot swap T and reuse proof |
| Reuse proof `jti` at same RS | Reject replay per policy | N/A | Atomic replay tracking |
| Token active in cache but proof missing | Reject | Reject | Cached token state does not prove key possession |
| `T_MTLS` valid Billing aud, wrong certificate thumbprint | N/A | Reject | Certificate binding must be verified |
| Client sends forged `X-Client-Cert` | Reject | Reject | Never trust headers from the Internet |
| Multi-audience token + Orders proof sent to Billing | Billing re-checks `htu`/`htm` and binding | Reject proof if mismatched | Proof does not “carry over” to another request |

**Do not test DPoP with `MockMvc.with(opaqueToken())` alone**: that proves nothing about request-level proofs. You need a test harness that mints **fresh proofs with a test private key**, verifies signed JWT claims, replay stores, and HTTP method/URI after reverse proxy normalization. Never share production private keys.

**Unlike plain opaque Bearer**, DPoP `Authorization` uses the `DPoP` scheme; `DefaultBearerTokenResolver` is not a full DPoP validator. Test integration of the authentication filter matching your framework/version instead of assuming DPoP works simply because `cnf` appears in introspection.

## 28. Outage/timeout: each Resource Server must fail closed independently

| State | Orders | Billing | What to prove |
| --- | --- | --- | --- |
| AS healthy, Redis healthy | Introspect/cache per policy | Same, with separate caller | No metadata mixing |
| AS timeout, Orders cache miss | Deny; dependency unavailable | Billing can keep working if its dependency is healthy | No fail-open |
| AS timeout, cache hit within TTL | Usable within revoke SLO | Per Billing's own policy | Do not extend TTL |
| AS timeout, cache past TTL | Must not use stale `active:true` | Same | Fail closed |
| AS HTTP 401 for Orders RS credential | Orders dependency error | Billing with its own credential can stay healthy | Do not force user re-login due to AS caller auth |
| Redis down, AS healthy | Direct introspect if Redis is optimization only | Same | Never return old principal |
| Redis down, AS down | 503 or dependency error | Same | Never `permitAll()` |
| AS 429 / circuit OPEN | No infinite retries | Separate backoff/bulkhead | Avoid retry storms |
| AS returns `active:false` | Token rejected | Token rejected | Do not count as AS network failure |

**Not every exception returns 503 by default.** In Spring Security, `BadOpaqueTokenException` typically becomes an invalid Bearer token, whereas other `OAuth2IntrospectionException` errors can result in `AuthenticationServiceException`; **custom authentication failure mapping** and tests are needed to surface `verification_unavailable` accurately. Even when 401 vs. 503 differs, neither **ever creates an authenticated principal** without valid proof.

**Circuit breakers** should be scoped per AS dependency/cluster, not per raw token or user. An RS must never “fall back to another issuer” when a breaker is OPEN.

## 29. Concurrency and capacity tests: multiple RSs spiking the AS together

If Orders has 20 replicas and Billing has 20 replicas experiencing simultaneous cache misses, the AS can receive thousands of introspection requests. Multi-resource tests must verify **security holds under load**.

### Test scenarios

- **Cache stampede:** 100 requests for the same token across 10 RS pods; count AS calls. If using distributed single-flight, assert calls are bounded and stale results are not used.
- **Mixed audiences:** send `T_ORDER_READ` concurrently to Orders and Billing; Billing still rejects, without an Orders-warmed cache causing a wrong principal hit.
- **Credential rotation:** rotate Orders' RS introspection secret while Billing keeps running; no shared secret/connection pool state corruption.
- **High AS p99 latency:** test connect/read timeouts, pool sizes, bulkheads, and breakers; requests do not hang indefinitely.
- **Thundering herd after cache flush:** RSs do not auto-retry storm the AS into a secondary outage.
- **In-flight revoke:** AS returns active before revocation while cache invalidation runs ahead of the late write; test fencing/TTL if implemented.
- **Multi-region partition:** one region loses access to AS/Redis while the other preserves policy; no untrusted token-state gossip.

Example reporting format:

```text
Test: Cross-RS concurrent introspection
Resources: orders=10 pods, billing=10 pods
Workload: 1000 requests over 20 seconds, mixed tokens
Security assertions:
  - 0 cross-audience authorizations
  - 0 false principal on AS/Redis errors
  - 0 token values in logs/metrics
  - every accepted request has a valid aud+scope+object decision
Availability assertions:
  - AS outgoing calls bounded by cache/single-flight policy
  - rate/latency/error thresholds reported separately
```

**Do not set an absolute latency SLO without real workload/AS numbers**; the test report must explicitly state assumptions, hardware/test environment, and the trade-off between online validation and caching.

## 30. Privacy, auditing, and per-Resource-Server observability

**An introspection response may contain more sensitive data than each individual RS needs.** RFC 7662 allows the AS to limit metadata per resource and includes a dedicated Privacy Considerations section. In tests:

- Orders must not see `billingAccountId` or unneeded Billing scopes.
- Billing must not see Orders' user pseudonym if the AS enforces separated identities.
- Cache keys/values must be partitioned by issuer/RS caller and policy version; never reuse metadata across tenants with different trust.
- If mapping the same person across resources is necessary, use **trusted identity linking** and approved access rights, rather than joining on client-supplied emails.
- Logs must not contain raw `Authorization`, access/refresh tokens, AS credentials, DPoP proof JWTs, or full principal attributes.

Example data-minimized audit event:

```json
{
  "event": "oauth.resource_access_decision",
  "resource_server": "billing-api",
  "route": "/api/invoices/{id}",
  "decision": "deny",
  "category": "wrong_audience",
  "issuer_id": "as-a",
  "correlation_id": "req-test-618"
}
```

**Recommended metrics:** `introspection_call_total` by AS/RS caller/outcome, `wrong_audience_total`, `insufficient_scope_total`, `cache_hit_total` by RS/issuer/policy, `verification_unavailable_total`, revocation propagation lag, and DPoP replay/binding failures. Labels should use low-cardinality values; never use token hashes, user IDs, client-supplied raw issuer URLs, or full URL queries.

**An API returning many 401s does not prove the AS is failing**: tokens could be invalid or wrong-audience. Track AS transport failures separately from OAuth policy denials.

## 31. Comprehensive negative test matrix for multi-Resource-Server systems

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| **MR-01** | `T_ORDER_READ` at Orders GET | Allowed when owner/tenant matches |
| **MR-02** | `T_ORDER_READ` at Billing GET | Reject wrong audience |
| **MR-03** | `T_BILL_READ` at Orders GET | Reject wrong audience |
| **MR-04** | `T_INV_READ` at Billing GET | Reject wrong audience |
| **MR-05** | `T_ORDER_READ` at Orders POST | 403 missing `orders.write` |
| **MR-06** | `T_ORDER_WRITE` at Orders GET, no read scope | 403 unless policy implies read |
| **MR-07** | `T_WRONG_SCOPE` with valid Orders aud | 403 scope, do not “fix” audience |
| **MR-08** | Active token missing `aud` required by contract | Fail closed |
| **MR-09** | `aud` has substring `orders-api-extra` | No match |
| **MR-10** | `aud` array with valid value and wrongly typed item | Reject malformed schema |
| **MR-11** | AS profile forbids multi-audience | Issuance denied / RS rejects |
| **MR-12** | AS grants multi-audience but lacks Billing scope | Billing 403 |
| **MR-13** | AS returns `active:false` for unknown token | 401, no Authentication created |
| **MR-14** | AS returns `active:false` for caller forbidden from viewing T | 401, do not leak token existence |
| **MR-15** | AS HTTP 200 `active:false` | Never treated as active token |
| **MR-16** | AS HTTP 401 due to wrong RS credential | Dependency failure, do not conclude token revoked |
| **MR-17** | RS B accidentally uses RS A credential | Contract test fails / AS policy denies |
| **MR-18** | Same token, different AS responses between RS A/B | No metadata mixing |
| **MR-19** | Same token, different AS pseudo-`sub` per caller | Do not join identities arbitrarily |
| **MR-20** | Unknown resource indicator | AS `invalid_target` if profile supports |
| **MR-21** | Orders resource + invalid Billing scope | AS denies issuance |
| **MR-22** | Orders forwards `T_ORDER_READ` to Billing | Billing rejects |
| **MR-23** | Permitted token exchange with requested Billing audience | Issued token has right aud/scope |
| **MR-24** | Out-of-policy token exchange | AS denies, no new token issued |
| **MR-25** | Exchanged token abused at Orders | Orders checks audience and rejects |
| **MR-26** | Original token revoked; derived token stays active per AS profile | Lifecycle tested per contract, no guessing |
| **MR-27** | Token has read scope but object belongs to another tenant | 403/404 |
| **MR-28** | Client Credentials token hits user-required route | Reject, do not assign user subject |
| **MR-29** | Self-asserted `X-Tenant`, `X-Audience`, or `X-Role` | No privilege escalation |
| **MR-30** | Client adds `X-Authenticated-User` through gateway | Header scrubbed, unused |
| **MR-31** | Direct backend call bypassing gateway | Backend still enforces trust contract |
| **MR-32** | Duplicate `Authorization` fields | Reject, no first/last wins |
| **MR-33** | Gateway redirects token to unexpected host | Credential not sent outside trust boundary |
| **MR-34** | Shared Redis cache keyed only by raw token/user | Test detects cross-RS reuse |
| **MR-35** | Cache key includes issuer + caller + policy version | Does not hit another RS's metadata |
| **MR-36** | Revoked token while RS positive cache still within TTL | Only within approved revocation SLO |
| **MR-37** | Positive TTL expired, AS timeout | Fail closed, no stale-extend |
| **MR-38** | Redis outage, AS healthy | May direct-introspect per policy |
| **MR-39** | Redis outage and AS outage | No Authentication granted |
| **MR-40** | AS region B lag after revocation | Propagation SLO test catches it |
| **MR-41** | Cache stale write after invalidation | Fencing/CAS test blocks it |
| **MR-42** | Issuer A token sent to AS-B via fake `X-Issuer` | No endpoint probing / SSRF / token leak |
| **MR-43** | AS-A down, RS falls back to AS-B | Test fails, never send raw token to wrong issuer |
| **MR-44** | DPoP-bound token missing proof | Reject |
| **MR-45** | DPoP proof valid key but wrong `htu`/`ath` | Reject |
| **MR-46** | DPoP proof `jti` replay at RS | Reject replay |
| **MR-47** | mTLS-bound token using different certificate | Reject |
| **MR-48** | Self-asserted certificate header from Internet | Reject, untrusted header |
| **MR-49** | Authenticated request with insufficient scope | 403 / contract-specific `insufficient_scope` |
| **MR-50** | AS timeout and no cache | No fail-open; dependency unavailable |
| **MR-51** | AS timeout mapped to `invalid_token` for all users | Test catches mapping bug |
| **MR-52** | `with(opaqueToken())` test green while guard wiring broken | AS-stub integration catches it |
| **MR-53** | Raw token/AS credentials in audit/metric labels | Privacy test fails |
| **MR-54** | Two tokens same subject, different audience/scope | Do not share cached Authentication |
| **MR-55** | Different RSs with same-named scope `read` | Policy distinguishes resource context properly |
| **MR-56** | One AS client secret rotated, other RSs keep working | Failure domain / isolation test |

**For every case, keep three additional assertions:** (1) right AS endpoint/caller, (2) right principal/authorities and controller invocation, (3) no sensitive credentials appear in logs/traces. Relying on HTTP status alone can miss a misconfiguration that produces a 401 by coincidence.

## 32. CI/CD pipeline: testing in the right order without thinning security gates

A pipeline can be structured as:

```text
1. Unit tests:
   audience exact match, scope mapping, issuer/caller partition

2. Per-RS component tests:
   Orders/Billing/Inventory filter chain, domain owner policy

3. AS-stub integration:
   active true/false, per-caller metadata, TLS/credentials, timeouts

4. Multi-RS contract runner:
   every token × every intended/unintended resource × operation

5. Gateway/E2E:
   direct-backend denial, header spoofing, token forwarding

6. Cache/revocation fault suite:
   Redis namespace, TTL, AS revoke, event lag, in-flight race

7. Sender proof suite:
   DPoP/mTLS request-level negative cases if supported

8. Release gating:
   no cross-audience authorization; no fail-open; no credential logging
```

**Mandatory priority suggestions for pull requests affecting security configuration:**

- Run **MR-02/MR-03** when modifying `OpaqueTokenIntrospector`, audience beans, or routing.
- Run **MR-17/MR-18** when modifying AS caller credentials, introspection projections, or caching.
- Run **MR-22/MR-23** when modifying service-to-service clients or token exchange logic.
- Run **MR-36–MR-41** when modifying TTLs, revocation events, or distributed caching.
- Run **MR-44–MR-48** when enabling sender constraints or gateway TLS handling.
- Run log redaction tests when adding debug logging, middleware, or APM.

**Do not lock test quality to a single test token that returns `active:true` for every RS**: that is the exact design flaw to prevent. Test data must include positive cases at the right target **and negative cases at the remaining targets**.

## 33. Runbook when a token is discovered working at the wrong Resource Server

### Step 1 — Identify how the token was accepted

Record **resource server, trusted audience, route group, AS issuer ID, introspection caller type, authn/authz outcome, and correlation ID**. Do not log raw tokens or client secrets; do not rely on token prefixes to guess the issuer.

### Step 2 — Locate the bypassed boundary

Check whether the AS returned `active:true` to the wrong caller, whether the audience guard actually ran, whether the gateway forwarded the token to the wrong backend, whether the cache key omitted caller context, and whether a custom converter added authorities on its own.

### Step 3 — Scope the blast radius

Identify which audiences/scopes the token had, which requests hit the wrong RS, which tenant/object data was accessed, and which AS caller credentials might be exposed. Revoke/rotate based on evidence and actual privilege scope, but **do not wait for the full investigation to conclude before blocking an obvious unsafe pathway**.

### Step 4 — Block the unsafe path

Restore **deny wrong audience**, fix filter chain beans or gateway routes, invalidate cross-context caches, and revert to AS verification if needed. Never patch with `permitAll()`, widen scopes, or temporarily issue multi-audience tokens to all services.

### Step 5 — Reconcile revocation and caching

If a token was exposed, handle AS token/grant/family revocation per policy and verify all RSs/regions stop accepting it within the SLO. Check stale caches, event lag, Redis restores, and AS replicas.

### Step 6 — Re-run the full matrix

At minimum run MR-01 through MR-05, MR-17/18, MR-22/23, MR-34–41, related DPoP/mTLS tests, and domain authorization tests. Add a regression case reproducing the exact bug to prevent recurrence.

**Never use production credentials to prove a vulnerability in an unauthorized environment**. If reproducibility is needed, use synthetic tokens and an AS stub with the same topology and policy.

## 34. Pre-production checklist for multi-resource testing

- [ ] Each Resource Server has an explicit **audience identifier** and trusted AS config.
- [ ] Resource indicator `resource` and scope issuance are tested if the AS supports RFC 8707.
- [ ] Wrong-audience tokens are never accepted merely due to `active:true` or matching scope names.
- [ ] AS introspection credentials are separated per RS or governed by verified caller policy.
- [ ] Introspection responses may differ by caller; tests and cache partitioning reflect that.
- [ ] Missing/malformed `aud`, `scope`, `exp` are handled per contract, failing closed.
- [ ] Every token fixture is tested at **both the right and wrong Resource Servers**, not just happy paths.
- [ ] Scope/method and object/tenant authorization are tested independently.
- [ ] User tokens, service tokens, and exchanged tokens have distinct principal/actor semantics.
- [ ] Wrong-target Bearer tokens are not forwarded; RFC 8693 token exchange is tested if used.
- [ ] Multi-audience tokens are allowed only when AS/RS policies and trust levels align.
- [ ] Gateway distrusts client-sent `X-User`/`X-Role`/`X-Tenant`; backend has an authentication contract.
- [ ] No direct-backend bypass or cross-host redirect leaks raw tokens.
- [ ] Shared cache keys separate trusted issuer / RS introspection caller / policy / token fingerprint.
- [ ] Even if two RSs share an introspection caller, caching still separates **expected resource ID** and never reuses authority projections across RSs.
- [ ] Cached result TTL never exceeds `exp` or the revocation SLO, and is never extended on AS outage.
- [ ] AS/Redis failures never create an `Authentication` or broaden scopes/roles.
- [ ] Revocation across pods/regions, races/failovers, and propagation lag are tested.
- [ ] Sender-constrained tokens still require valid per-request DPoP/mTLS proofs.
- [ ] Tests use real Bearer headers + AS stub; do not rely exclusively on `with(opaqueToken())`.
- [ ] An E2E contract runner exists with at least two RS security contexts having different audiences.
- [ ] Fault injection and workload/capacity tests exist and do not leak credentials.
- [ ] Logs/metrics/traces contain only outcomes/correlation IDs, not raw tokens, secrets, or unauthorized PII.
- [ ] A security regression gate forbids cross-audience acceptance and fail-open behavior.

## 35. Self-check questions

1. Why is an `active:true` token returned by the AS **not enough** for the Billing API to allow a request?
2. How do `audience` and `scope` differ when there are multiple Resource Servers?
3. Why must `T_ORDER_READ` be tested at **both Orders and Billing**, rather than only at Orders?
4. How does RFC 7662 allow the AS to return different introspection metadata per RS caller?
5. How does an RS's introspection `client-id` credential differ from the `client_id` inside the token?
6. If `aud` is missing but the resource contract requires it, may the RS infer it from `Host`?
7. How does RFC 8707 `resource` help the AS enforce audience restriction?
8. What risk does a multi-audience bearer token pose if one RS is compromised?
9. When Orders needs to call Billing, why should it not forward an `aud=orders-api` token directly?
10. How does RFC 8693 token exchange differ from forwarding? Does revoking the original automatically revoke the exchanged token?
11. Which parts of the authentication pipeline does `with(opaqueToken())` in MockMvc **not** prove?
12. What security flaw does a WireMock test returning `active:true, aud=billing-api` to Orders catch?
13. If the AS returns `active:false` instead of `active:true` for a wrong-resource token, has the audience guard been proven?
14. Why can an introspection cache keyed by `sub` give another RS the wrong permissions?
15. If RS-A and RS-B receive different pseudo-`sub` values for the same token, what is wrong with sharing principals between them?
16. When the AS times out, should tokens be treated as revoked and return `invalid_token` to every client?
17. Can a DPoP proof valid at Orders be reused verbatim at Billing? Why or why not?
18. Can backend validation be skipped once the gateway authenticates? What conditions are needed for a trusted assertion to be safe?
19. What must be measured to prove a revoked token is no longer accepted in **every region** within the SLO?
20. Name at least five negative tests a multi-resource system must run before release.

**Remember:** **Multi-resource testing is not testing one valid token, it is testing the exact boundaries between RSs**. Each service must verify tokens using a trusted AS/caller, check **exact audience**, scope permissions, subject/actor, tenant, and object, and reject tokens **meant for another service**. You must test **AS caller-specific introspection, issuer routing, shared caching, token exchange, gateway forwarding, revocation, AS outages, and DPoP/mTLS**. A system is only secure when **cross-resource denial** and **fail-closed** cases are proven via unit + real filter-chain + AS stub + multi-RS E2E tests, not solely with mocked MockMvc principals.

**Standards and Spring Security references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, Section 2.2 and Privacy Considerations: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- WireMock — *Java API / Stubbing*: https://wiremock.org/docs/stubbing/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
