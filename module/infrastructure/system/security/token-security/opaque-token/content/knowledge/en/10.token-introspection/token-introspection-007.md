# Resource-Scoped Introspection

## 1. Why must introspection consider the resource?

In OAuth 2.0, a **Client** can call multiple APIs: orders, billing, profile, admin APIs. Each API is a **Resource Server (RS)**, with its own data and access policies. An opaque access token issued by the **Authorization Server (AS)** for the orders API is **not automatically valid at the billing API**, even for the same user and the same AS.

**Resource-scoped introspection** is a way to design how an RS queries access token status so that the **intended token recipient** and **the querying RS's identity** are properly accounted for in the decision. The goal is not just answering "is the token still alive?", but also:

- Which **resource/API** was the token issued for?
- Is the RS requesting introspection **permitted to know the status and metadata of this token**?
- Does the token have the appropriate **scope** for the current API's operation?
- Is the token still unexpired, unrevoked, and satisfying other valid constraints?
- How should the RS handle cases where the AS returns incomplete information or cannot be reached?

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this is critical because an **opaque access token** is typically just an unpredictable reference string; the RS cannot read `aud`, `scope`, `exp`, or revocation status from the string itself. The RS can use **OAuth 2.0 Token Introspection (RFC 7662)** to receive AS-verified information. Scoping tokens to resources can use mechanisms such as **Resource Indicators (RFC 8707)** at token issuance.

**Core point:** `active: true` from introspection **is not enough** for an RS to grant access. The RS still must verify that the token is intended for the **right resource**, has **sufficient scope**, is unexpired, and is permitted to access the **right data**.

## 2. Distinguishing resource, Resource Server, audience, and scope

| Concept | Meaning | Example |
| --- | --- | --- |
| **Resource** | Protected resource/service the Client wants to access | `https://orders-api.example.test` |
| **Resource Server (RS)** | OAuth role responsible for protecting resources and handling API requests | Service `orders-api` |
| **Audience (`aud`)** | Recipient identifier the token is aimed at per issuance/verification contract | `https://orders-api.example.test` |
| **Scope** | Range of operations granted to the token | `orders.read`, `orders.write` |
| **Issuer (`iss`)** | Trusted token-issuing party | `https://auth.example.test` |
| **Introspection caller** | Party calling the introspection endpoint, authenticated/authorized by the AS | `orders-api` with its own credential |

**Resource and audience are related, though not necessarily equal strings in every deployment.** RFC 8707 lets the Client indicate a resource via the `resource` parameter in authorization/token requests; the AS determines how to map that resource into an audience or equivalent constraint that the RS will verify. The AS–RS contract must specify the **canonical identifier** to match, rather than guessing by URL prefix.

Scope answers **"what types of operations are allowed?"**; audience answers **"which API is the token for?"**. A token with `orders.read` does not qualify at `billing-api` merely because that API also has a `GET` endpoint. Even within `orders-api`, a token with scope `orders.read` does not automatically permit reading another user's order.

### Two Resource Servers example

Suppose there are two APIs:

| RS | Resource identifier per contract | Scope for read operation |
| --- | --- | --- |
| Orders | `https://orders-api.example.test` | `orders.read` |
| Billing | `https://billing-api.example.test` | `billing.read` |

The Client obtains a token `otk_orders_A` bound by the AS to `orders-api`. If the Client sends that token to `billing-api`, **billing-api must reject** when lacking a matching audience, even if the AS confirms the token has not expired and has not been revoked.

## 3. At which stage is the resource determined?

There are two moments easily confused:

1. **At token issuance:** Client and AS determine the resource the access token will be used for, granted scopes, lifetime, and other constraints.
2. **At introspection:** the RS handling a request submits the token to the AS to verify status and granted metadata.

RFC 8707 defines the `resource` parameter to indicate a resource **in authorization requests or token requests where supported**. Illustrative token request example:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-api.example.test
```

If the AS accepts the grant and resource per policy, the resulting access token can be bound to `orders-api`. The Client sending the `resource` parameter **does not force the AS to issue tokens for arbitrary URLs**. The AS must validate that the resource is valid, check Client permissions, and enforce grant limits.

**Do not confuse RFC 8707's `resource` parameter with standard introspection parameters.** Per RFC 7662, the introspection body has `token` (required) and `token_type_hint` (optional). The `resource` parameter **is not a standard introspection parameter defined by RFC 7662**. If an AS provides an extension for the RS to also send a resource identifier, that is a **private contract**, needing documentation, authentication, and testing; do not rely on extensions absent from configuration.

An AS may support single- or multi-audience tokens depending on policy. Designing valid multi-audience tokens requires every involved RS to verify its own audience part, required scope, and data-level authorization. Do not use overly broad tokens merely to reduce the number of token fetches.

## 4. Data flow: same token, two different Resource Servers

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api (RS)
    participant B as billing-api (RS)
    participant A as Authorization Server
    Note over C: Có opaque token dành cho orders-api
    C->>O: GET /orders/42 + Bearer token
    O->>A: POST /introspect (token), xác thực là orders-api
    A-->>O: active và metadata theo chính sách
    O->>O: Kiểm tra aud=orders-api, scope=orders.read, quyền bản ghi
    O-->>C: 200 nếu được phép
    C->>B: GET /invoices/7 + cùng token
    B->>A: POST /introspect (token), xác thực là billing-api
    alt AS không công bố token là active cho billing-api
        A-->>B: active: false
    else AS trả trạng thái active kèm audience đã cấp
        A-->>B: active: true, aud=orders-api
    end
    B->>B: Không có bằng chứng token dành cho billing-api
    B-->>C: Từ chối access token
```

The diagram shows **two possible response behaviors depending on AS policy**, not a rule that every AS must return `active: false` for a wrong-audience RS. One AS may return `active: true` and the `aud` field; then **the RS must block the audience mismatch itself**. Another AS may refuse to disclose the token as active to an unauthorized caller.

The security outcome must be the same: **billing-api must not serve resources using a token meant only for orders-api**. With opaque tokens, right vs. wrong cannot be distinguished by string prefix; it must rely on the AS/trusted verification mechanism and RS policy.

## 5. How the RS calls introspection safely

The RS calls the AS's introspection endpoint over HTTPS, using the authentication method registered by the AS for the RS (e.g., client authentication, mTLS, or another suitable method). Example:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_orders_A&token_type_hint=access_token
```

Points to remember:

- **`token`** is the access token sent by the Client to the RS that the RS needs to verify.
- **`Authorization: Basic ...`** in the example is the **RS's credential toward the AS**, not the Client access token. Actual authentication methods may differ.
- **`token_type_hint=access_token`** is only a hint for AS lookup; it does not confirm the token is an access token or matches the RS.
- The RS only calls a **trusted configured introspection URL**, never taking a URL from the token or Client request. Verify TLS certificates and avoid forwarding credentials over redirects to unknown hosts.
- Headers and bodies containing credentials/tokens must be stripped or masked from logs, traces, and monitoring systems.

### Why does the RS need its own identity at the AS?

The AS can identify **which RS is introspecting** from trusted credentials, then restrict querying/metadata disclosure according to the resource protected by that RS. If one RS has permission to introspect every token of every API, grant details and user identities can be exposed more broadly than necessary.

A good design treats **permission to call introspection** as a separate right requiring registration/control. Knowing an opaque token should not automatically grant permission to query all metadata of that token.

## 6. Resource-specific introspection responses

Suppose the AS allows `orders-api` to introspect the token and returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

`exp` above is an **illustrative** Unix timestamp, not a value to use in real configs. RFC 7662 requires a successful introspection response to contain `active`; other fields **depend on token type and AS policy**, and may be absent. The RS must define the **contract-required metadata set**, never defaulting a missing field to "unrestricted".

If the AS does not disclose the token as active for the caller:

```json
{
  "active": false
}
```

`active: false` **does not confirm a single cause**. It may indicate the token does not exist, expired, was revoked, or is not considered active in the querying party's context. Do not display sensitive causes to the Client based solely on this value.

### Two common points of confusion

**HTTP 200 from introspection is not synonymous with a valid token.** The AS can return `HTTP 200` with `{"active": false}`: the introspection request was processed successfully, yet the token cannot be used.

**HTTP 401 at the introspection endpoint is not synonymous with an invalid Client access token.** The AS may return an error because **the RS's own credential** is invalid; the RS must treat it as a verification/infrastructure failure, never overwriting it to `active: false` or letting the request pass.

## 7. Two layers of checks: introspection permission and API usage permission

To avoid confusion, split decisions into layers:

| Layer | Verifier | Question | Result on failure |
| --- | --- | --- | --- |
| **Introspection permission** | AS | Is the RS/caller allowed to inspect the token and view metadata? | AS withholds metadata; auth error or `active: false` per contract |
| **Token still active** | AS | Does token exist, unexpired, unrevoked, and meet AS-defined conditions? | `active: false` |
| **Right resource/audience** | RS, based on trusted data | Is this token meant for the current API? | Reject token |
| **Sufficient scope** | RS | Does token have permission for the current route/HTTP method? | Reject operation |
| **Right subject and resource** | RS | Is subject/Client allowed to view the specific record? | Reject operation |

The AS can proactively constrain tokens by resource at **both issuance and introspection**. Still, the RS must verify audience and permissions per contract. A design relying only on `active: true` without checking audience lacks trust boundaries.

For example, the same scope `read` used across two APIs: `orders-api` and `billing-api`. If the RS only checks `read`, a token from another API could be misused. Scope **does not replace audience**, especially when scope names are shared across services.

## 8. Parsing audience without unintentionally opening permissions

An introspection response can represent `aud` as a string or a list, depending on AS and contract. The RS should normalize permitted types and match **exact identifiers**, not substring searches:

```text
resource_server_expected_audience = "https://orders-api.example.test"

function audience_matches(aud):
    if aud is an allowed string:
        return aud == resource_server_expected_audience
    if aud is an allowed list of strings:
        return resource_server_expected_audience in aud
    return false
```

Incorrect checks:

```text
SAI:  aud.includes("orders-api")
SAI:  aud.startsWith("https://orders-api.example.test")
SAI:  active == true -> bỏ qua aud
SAI:  aud thiếu -> cho phép tất cả các API
```

A URL like `https://orders-api.example.test.evil.invalid` contains the string `orders-api` yet is not the intended token recipient. Audience identifiers must be clearly defined and matched per contract; never arbitrarily normalize or strip path/port segments when the system uses them as part of the identifier.

If the contract requires `aud` yet the introspection response lacks `aud`, the RS **must reject** because there is no proof the token was issued for it. If an AS omits `aud`, use another mechanism to prove resource binding only when **explicitly designed and agreed upon**; never infer from the token string or Client name.

## 9. Scope by resource and per-record authorization

Even when audience matches, the RS must check scope and data permissions:

| Request | Required audience | Required scope | Additional RS decision |
| --- | --- | --- | --- |
| `GET /orders/42` | `orders-api` | `orders.read` | Caller is permitted to read order 42 |
| `POST /orders` | `orders-api` | `orders.write` | Caller has permission to create orders in that organization |
| `GET /invoices/7` | `billing-api` | `billing.read` | Caller is permitted to view invoice 7 |
| `POST /refunds` | `billing-api` | `billing.refund` | Refund scope, role, business limits |

In RFC 7662, `scope` is typically a string with scopes separated by spaces. The RS must match **exact individual scopes**, without substring search. For example, `orders.readonly` **does not equal** `orders.read`.

Example:

```text
token_scope = "orders.read orders.list"
allowed = split_on_spaces(token_scope)

assert "orders.read" in allowed
assert "orders.write" not in allowed
```

If a user has `orders.read` yet is not the owner of order number 42, the RS still rejects. **Introspection does not replace business authorization**; it only provides AS-verified token state and attributes.

## 10. Introspection caching must consider Resource Server context

Network introspection calls add latency, so RSs often cache `active: true` responses briefly. However, when the AS allows **responses to vary by caller or resource**, the cache cannot simply use the token as a global key while ignoring context.

Suppose two RSs share a cache tier:

- `orders-api` introspects `otk_orders_A`, receiving `active: true` and metadata.
- `billing-api` receives the same token string, yet **is not allowed to use that token**.
- If the cache tier only keys by `hash(token)` and returns orders metadata verbatim to billing, it can **leak metadata** and cause developers to miss audience checks.

The **cache key** should differentiate at minimum the dimensions affecting verification results: issuer/AS, token, RS identity or introspection permission context, tenant when applicable, and policy version if policy changes alter results. A protected HMAC/fingerprint key can help avoid storing raw tokens in logs or observability UIs; the cache still must protect metadata.

### Positive result TTL example

```text
if response.active is not exactly boolean true:
    do_not_authorize()

remaining_lifetime = response.exp - current_time   # nếu exp có sẵn
ttl = min(
    configured_positive_cache_ttl,
    remaining_lifetime,
    other_security_limits
)

if ttl <= 0:
    reject_or_skip_cache()
else:
    cache_for_correct_issuer_and_resource_context(ttl)
```

If `exp` is absent, the RS must follow its AS contract to pick a conservative bound or skip caching; if `exp` is required by RS policy, a response missing `exp` should be rejected. **Never cache a token beyond its expiration time**.

Caching `active: false` can be designed with a short TTL if needed, yet do not confuse it with network/`5xx` errors. An error response or unknown state **is not** proof that a token is active or inactive. Also never take an introspection result of an **old token** and assign it to a **new token** after a Client refresh.

## 11. Token revocation and per-resource update lag

The AS can revoke a token or grant before expiration. Yet if `orders-api` is caching `active: true`, it may not detect the revocation immediately. `billing-api` may have a different cache state. This discrepancy is especially important when revocation policy applies across **multiple RSs**.

```mermaid
sequenceDiagram
    autonumber
    participant O as orders-api
    participant B as billing-api
    participant A as Authorization Server
    O->>A: Introspect token X
    A-->>O: active true, aud=orders-api
    Note over O: Cache dương TTL 20 giây
    Note over A: Token X bị thu hồi
    O->>O: Cache có thể vẫn còn hạn
    B->>A: Introspect token X
    A-->>B: active false hoặc metadata không cho phép sử dụng
    Note over O: TTL hết, hoặc nhận invalidation
    O->>A: Introspect lại token X
    A-->>O: active false
```

**A 20-second TTL is illustrative only.** With multiple cache layers, replication lag, and event queues, the time until an RS stops accepting a token must be **measured end-to-end**: from when the AS records revocation to the last time an RS still allows a request. Do not merely measure when a database row changes.

If a requirement says "all RSs stop accepting within at most 10 seconds", TTL, state sync, and invalidation event handling must all be designed to fit within the total budget. You cannot set a 10-second TTL and ignore message propagation time and inter-instance skew.

With a multi-audience token, the AS must also decide whether revocation applies to the **entire token/grant** or has another binding policy; a permission change on a resource needs to be reflected through clear token-issuance and verification mechanisms. **Do not assume a single `active` field can express every fine-grained permission state** when architectures grow complex.

## 12. Privacy: each resource should only know what is necessary

Introspection can return metadata such as `sub`, `client_id`, `scope`, `aud`, and lifetime. Even when an opaque token embeds no personal data, **introspection responses can still leak data** if the AS discloses too broadly.

| RS need | Minimal data that may be needed | Data that should not be disclosed by default |
| --- | --- | --- |
| Check whether active | `active` and expiration per contract | Internal revocation reason, security logs |
| Prove token is for itself | `aud`, trusted issuer info | Detailed list of other unnecessary APIs |
| Check operation type | Scope relevant to the RS's resource | Entire organization roles/policies |
| Check subject for data access | `sub` or suitable pseudonymous identifier | Email, phone number, full user profile |

The AS needs to **authenticate and authorize the introspecting RS**, disclosing only necessary fields and status. If an RS is not allowed to know which user a token belongs to or whether it belongs to other resources, do not send that metadata merely because it has endpoint access.

A design may use audience/resource-specific `sub` values to avoid cross-API user correlation, yet that is an **identity architecture decision**, not an automatic feature guaranteed by RFC 7662. Each RS must have a valid way to map and enforce business authorization per contract.

Never put tokens, introspection credentials, or full response JSON into logs/tracing. If event correlation is needed, use request IDs or protected internal fingerprints/HMACs with bounded retention.

## 13. When a Resource Server cannot reach the Authorization Server

One advantage of introspection is that the AS can reflect revocation status when queried again; the trade-off is that RS cache misses depend on the AS and network.

| Situation | Safe RS behavior | Notes |
| --- | --- | --- |
| Introspection HTTP `200`, `active: true`, right audience/scope | Continue data permission checks | Can cache validly per TTL |
| HTTP `200`, `active: false` | Reject token | Do not guess specific cause |
| `active: true` yet wrong `aud` | Reject token | Do not accept tokens intended for another RS |
| Metadata missing required audience/claim | Reject token | Do not widen permissions due to missing data |
| AS rejects RS's introspection credential | Report verification failure, do not pass | Distinguish RS–AS error from Client access token error |
| Timeout/`5xx` and no unexpired cache | **Fail closed**, may return `503` per contract | Do not return fake `active: true` |
| Unexpired positive cache exists and policy permits | May use valid cache entry, continue permission checks | Must ensure cache matches resource context |
| Positive cache exceeded TTL, AS still failing | Do not silently extend TTL | May trade off availability to avoid granting unverified access |

The RS should configure finite timeouts, connection pooling, bounded retries with backoff/jitter, concurrency limits, and **single-flight** coalescing when concurrent requests for the same token miss cache. This helps prevent overloading the AS or causing a **retry storm** during an AS disruption.

### HTTP codes returned to Client differ from introspection endpoint HTTP codes

- The RS typically returns **401 Unauthorized** for invalid access tokens, optionally with `WWW-Authenticate: Bearer error="invalid_token"` per RFC 6750.
- For valid tokens lacking scope, the RS typically returns **403 Forbidden**, optionally with `error="insufficient_scope"`.
- When the RS cannot verify a token due to AS disruption and lacks valid cache, **503 Service Unavailable** or an appropriate infrastructure error avoids misinterpreting it as an invalid user session.

If the AS returns `401` at introspection because the RS's credential is wrong, **do not copy that `401` as proof the Client's token is invalid**. Classify and handle infrastructure errors properly.

## 14. Resource-scoped verification pseudocode

The code below illustrates the decision flow, **not a complete library**. Networking, caching, authentication, and error-handling functions are hypothetical interfaces.

```javascript
async function authorizeRequest(request, resourceId, requiredScope) {
  const token = parseBearerAuthorization(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Audience phải lấy từ cấu hình của RS, không lấy từ Client.
  const trustedIssuer = "https://auth.example.test";
  const expectedAudience = "https://orders-api.example.test";
  const rsIdentity = "orders-api";
  const tenantContext = resolveTrustedTenantContext(request);

  // Phân biệt kết quả theo token, issuer, RS và tenant khi cần.
  const key = protectedCacheKey({
    token, trustedIssuer, expectedAudience, rsIdentity, tenantContext
  });

  let metadata = verifiedIntrospectionCache.getIfUnexpired(key);
  if (!metadata) {
    try {
      // POST form-urlencoded tới AS tin cậy, dùng credential RS.
      metadata = await introspectWithConfiguredAS(token, rsIdentity);
      if (typeof metadata?.active !== "boolean") {
        throw new Error("invalid_introspection_response");
      }
    } catch (error) {
      reportFailureWithoutCredentials(error);
      return serviceUnavailable();  // Không cấp quyền
    }
    if (metadata.active === true) {
      verifiedIntrospectionCache.putWithBoundedTTL(key, metadata);
    }
  }

  if (metadata.active !== true) return invalidToken();
  if (!issuerAndTimeValid(metadata, trustedIssuer)) return invalidToken();
  if (!exactAudienceMatch(metadata.aud, expectedAudience)) return invalidToken();
  if (!parseScopeSet(metadata.scope).has(requiredScope)) {
    return insufficientScope(requiredScope);
  }
  if (!(await canAccessBusinessResource(metadata, resourceId))) {
    return forbiddenByBusinessPolicy();
  }
  return executeProtectedOperation(request, resourceId);
}
```

In real production, add verification of sender constraints if any (e.g., mTLS/DPoP per contract), token/response size limits, malformed-type response handling, TLS configuration verification, tenant isolation, expiry, and cache error handling. **Never trust `active` unless the response comes from an authenticated AS.**

The pseudocode also does not replace checking that **the AS permits this specific RS to introspect the token**. That is an AS-side control that must be configured/tested independently.

## 15. Three-resource test scenarios

Suppose a system has `orders-api`, `billing-api`, and `profile-api`. The AS issues `token_O` solely for `orders-api` and `token_B` solely for `billing-api`.

| Scenario | Introspection caller | Token | What to verify |
| --- | --- | --- | --- |
| Valid order | `orders-api` | `token_O` | Metadata for right audience; RS continues checking scope/permissions |
| Orders token misused at billing | `billing-api` | `token_O` | Whether `active:true` or `active:false`, billing **must not allow** |
| Billing token misused at profile | `profile-api` | `token_B` | Disallow; no unnecessary metadata leaks |
| Unauthenticated caller | RS without valid credential | `token_O` | AS denies introspection/no metadata exposure |
| Expired token | `orders-api` | `token_O` | AS reflects inactive state; RS blocks |
| Revoked token | `orders-api` | `token_O` | Measure time until RS stops accepting, including cache |
| Right audience yet missing scope | `orders-api` | `token_O` | Route requiring `orders.write` is rejected |
| Right audience, sufficient scope, wrong owner | `orders-api` | `token_O` | Record check still rejects |
| Introspection missing required `aud` | `orders-api` | `token_O` | RS fails closed per contract |
| Cache shared between two RSs | Both `orders-api` and `billing-api` | `token_O` | Cache does not return wrong permissions or metadata across callers |
| AS timeout/`5xx` | Any RS | Any token | Disallow when no unexpired cache exists |
| Client requests `resource` outside allowlist | Client at token endpoint | Valid grant | AS does not issue token for arbitrary resource |
| Intentionally issued multi-audience token | Two authorized RSs | Multi-audience token | Each RS verifies its own audience, scope, and permissions |
| Policy/tenant change | Multi-tenant RS | Tenant A token | Do not use tenant A's cached metadata for tenant B |

Specifically, tests should use **different introspection credentials for each RS** to prove the AS can restrict token-query permissions and return metadata in the right context. If the same token is used at the wrong RS, **the overall system must block it** even if individual `active` values differ across AS implementations.

## 16. Design scenario: Client calls both orders and billing

A commerce application has two features: viewing orders and viewing invoices. The Client is allowed to request tokens for both APIs, yet **the two data types carry different risks**.

One possible design:

1. Client asks the AS to issue **token O** for resource `orders-api` with scope `orders.read`.
2. Client asks the AS to issue **token B** for resource `billing-api` with scope `billing.read`, under appropriate grants and policies.
3. When calling `orders-api`, Client uses token O; when calling `billing-api`, Client uses token B.
4. Each RS authenticates to the introspection endpoint with its own credential; the AS returns only permitted metadata.
5. Each RS verifies audience and exact scope, and also checks permissions on business data.
6. Token O being revoked or expired is not a reason to automatically accept token B; each token's validity and associated grant must be managed by the AS per policy.

This creates clean boundaries between the two APIs but increases token management overhead on the Client. A multi-audience token can also be issued by the AS if the architecture allows, though blast radius upon token theft is wider and each RS must enforce corresponding permissions accurately. **There is no rule that every system must issue exactly one token per RS**; the choice must depend on threat model, UX, and authorization policy.

When designing, explicitly document in the contract:

- Each RS's resource identifier and how audience is matched.
- Whether the AS distinguishes introspection callers and filters metadata.
- Which fields (`aud`, `scope`, `exp`, `iss`...) the RS needs to make decisions.
- Whether introspection cache is shared across RSs; cache keys and access controls.
- Revocation lag limits, introspection timeouts, and error reporting when the AS is disrupted.

## 17. Misconceptions to avoid

1. **"`active: true` means the token works at every API."** False: audience/resource binding and proper permissions are required.
2. **"Having scope `orders.read` is enough to call `billing-api`."** False: scope and audience are two distinct constraints.
3. **"The `resource` parameter is a mandatory parameter of RFC 7662 introspection."** False: `resource` is an RFC 8707 parameter at token request/issuance; introspection has `token` and optional hint.
4. **"The AS must return `active:false` if the RS has the wrong audience."** Not required in every design: the AS may return `active:true` with `aud` and the RS must reject it itself.
5. **"Once an RS knows an opaque token, it can introspect everything."** False: the AS must control who is allowed to query and what metadata is disclosed.
6. **"A generic scope `read` applies identically across all resources."** Not by default: must check audience and each RS's policy.
7. **"Keying cache by token is enough for all RSs."** False when results depend on caller, issuer, tenant, or policy.
8. **"No `aud` means the token works everywhere."** False if the security contract requires audience.
9. **"Revocation at the AS is seen immediately by all RSs."** Not when caches and sync lag remain.
10. **"AS timeout means just return 200 to the Client."** False: without valid token evidence, safely reject.

## 18. Self-check questions

1. Why must resource-scoped introspection care about both **the querying RS's identity** and **the token's audience**?
2. When the AS returns `active:true` for a token with `aud=orders-api`, may `billing-api` use that token? Why?
3. At which step does RFC 8707's `resource` appear? Is it a required parameter in RFC 7662?
4. Why does sharing a scope name like `read` across multiple APIs make audience checking even more important?
5. If the AS only returns `active:false` to billing-api, can the RS conclude accurately whether the token expired or was revoked?
6. When an RS is unauthenticated at the introspection endpoint, what must the AS protect?
7. Which contexts must an introspection cache shared between RSs differentiate?
8. If `exp` is not returned by the AS, how should the RS decide caching?
9. A token is active and has the right audience, yet lacks scope for `POST /orders`: what should the RS do?
10. A token has sufficient `orders.read` scope, yet the user has no permission for order 42: who is responsible for blocking it?
11. Why must revocation lag be measured **end-to-end at each RS**, rather than only confirming the AS recorded the revoke state?
12. When the AS has a network error and the cache has expired, how should the RS act?

**Takeaway:** **Resource-scoped introspection** means using introspection responses within the exact context of **the querying Resource Server and the resource the token was issued for**. The AS can restrict introspection permissions, disclosed metadata, and resource binding at token issuance; the RS must verify **`active`, issuer, audience, scope, lifetime, and data permissions** itself. Do not confuse **RFC 8707**'s `resource` parameter with standard **RFC 7662** parameters. Caching must distinguish RS/issuer/tenant context and have TTLs aligned with revocation; when unable to verify, the system must **not grant access**.
