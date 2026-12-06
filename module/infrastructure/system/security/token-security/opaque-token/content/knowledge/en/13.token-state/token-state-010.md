# Handling Unknown States

## Lesson objectives

After this lesson, you will be able to:

- Distinguish **active token**, **inactive token**, and **unknown/unverifiable state** when a Resource Server verifies an opaque access token.
- Explain why **introspection returning `active: false`** is completely different from situations where the **Authorization Server (AS) is unresponsive**, the endpoint returns an error, or returned data has an invalid schema.
- Classify sources causing unknown states: timeouts, TLS/DNS, HTTP 401/403/429/5xx, corrupted responses, expired caches, unsynced AS data, and configuration incidents.
- Design a **state machine** and **fail-closed** decision flow that returns appropriate error codes to Clients: 401, 403, or dependency errors like 503.
- Analyze the role of **introspection caches**, TTLs, token expiration, revocation, scope/audience permissions, availability trade-offs, and risks of using stale information.
- Build strategies for resilience, monitoring, failure testing, and runbooks to handle unknown states without accidentally granting access.

## 1. What is an "unknown state"?

An **opaque access token** is a value a **Client** sends to a **Resource Server (RS)** where the RS **cannot directly infer validity and permissions from the token string**. The RS typically must rely on the **Authorization Server (AS)** via **OAuth 2.0 Token Introspection** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

In the normal flow, the AS returns a valid introspection response containing the Boolean **`active`** field:

~~~json
{"active": true}
~~~

or:

~~~json
{"active": false}
~~~

But what if the RS calls the AS and **does not receive a sufficiently reliable result**? For example, AS times out, TLS connection fails, endpoint returns HTTP 503, or returned JSON contains `"active": "true"` as a string. At that point, the RS **does not know whether the token is active or inactive**, rather than knowing for sure it is inactive.

We call this an **unknown** state from the **RS's perspective at verification time**.

> **Core rule:** Failing to verify a token **is not equivalent** to the token being revoked; yet it is also **not** a reason to let the request pass through.

### Distinguishing three states

| State from RS perspective | Evidence | May RS grant access immediately? | Basic action |
|---|---|---|---|
| **ACTIVE** | Trusted response `active === true`, or verified result with unexpired cache per policy. | **Not yet.** Still check audience, scope, expiration, business permissions. | Continue evaluating policies. |
| **INACTIVE** | Successful and trusted introspection response `active === false`. | No. | Reject token, usually **401 invalid_token**. |
| **UNKNOWN / UNVERIFIABLE** | No trusted response or only out-of-bounds stale info remains. | **No.** | **Fail closed**; return appropriate dependency error (e.g., **503**), monitor, and remediate. |

**Not all missing information is an "unknown token state".** For instance, the AS returns `active: true` yet lacks `scope` metadata that the endpoint requires: token state may **already be known as active**, yet **insufficient data exists to determine permissions**. The RS still must not grant access, while classifying the error type properly for investigation.

## 2. Where does unknown state sit in the OAuth 2.0 flow?

Suppose there are three components:

- **Client:** `shopping-web`, holding an access token issued by the AS.
- **AS:** `auth.example.test`, managing issuance, state, expiration, and revocation.
- **RS:** `orders-api`, receiving Bearer tokens, verifying, and protecting orders.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    alt AS phản hồi hợp lệ active: true
        AS-->>RS: 200, {"active":true,...}
        RS->>RS: Kiểm tra aud, scope, thời hạn, quyền
        RS-->>C: 200 hoặc lỗi phân quyền phù hợp
    else AS phản hồi hợp lệ active: false
        AS-->>RS: 200, {"active":false}
        RS-->>C: 401 invalid_token
    else Introspection timeout, lỗi hoặc response sai
        AS--xRS: Không có kết quả tin cậy
        RS->>RS: Không đổi thành active/inactive
        RS-->>C: 503 hoặc lỗi phụ thuộc phù hợp
    end
~~~

This flow **does not require the AS to have a stored state named "UNKNOWN"**. The AS might still know whether the token is active or inactive; **the RS merely cannot obtain reliable evidence** when the request happens.

If the Client deletes a local token, that does not mean the AS revoked it. If the RS receives a token with wrong audience or lacking scope while `active: true`, that is an **access policy error**, not an introspection connection error.

## 3. Is "nonexistent token" an "unknown state"?

**Usually no**, if the AS returned a standard-compliant introspection result.

Under RFC 7662, for tokens that are expired, revoked, nonexistent, or whose info may not be disclosed to the caller, the AS can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

The RS has an authoritative conclusion that **the token is inactive in the query context**. The RS does not necessarily know **the cause**, yet **the returned state is unambiguous**.

These are two different layers of "not knowing":

| Question | Situation | Conclusion |
|---|---|---|
| **Did the AS say the token is accepted?** | AS returns valid `active: false`. | **Known not accepted**; cause may be hidden. |
| **Did the RS get a reliable answer from the AS?** | AS timeout, RS auth error, malformed JSON schema. | **No evidence**; token state **unknown**. |
| **Does an active token have enough permission for the action?** | AS returns `active: true`, scope `orders:read`, API needs `orders:write`. | **Known token active**, yet **insufficient scope**. |

The most common confusion is writing code like:

~~~text
if introspectionRequestFailed:
    tokenIsInvalid = true
~~~

This loses root-cause information, makes Clients needlessly try requesting new tokens, and hides network failures or RS credential misconfigurations. Another more dangerous bug is:

~~~text
if introspectionRequestFailed:
    tokenIsValid = true  // KHÔNG AN TOÀN
~~~

Both are semantically wrong. The right approach is keeping **verification error state independent** and then applying safe policy.

## 4. Causes leaving the Resource Server unable to verify a token

### 4.1. Connection and service errors

| Signal | Why is state unknown? | Action at RS |
|---|---|---|
| **Connection timeout** | RS could not establish transport to AS within limit. | Do not grant access; record `dependency_timeout`. |
| **Response read timeout** | AS may or may not have processed; RS did not receive complete result. | Do not infer `active`; bound retries. |
| **DNS, TLS, certificate error** | Unable to establish trusted channel to AS. | Fail closed; alert config/certificate issue. |
| **HTTP 429** | Introspection endpoint denies/overloaded per rate-limit policy. | Do not infer token inactive; apply backoff. |
| **HTTP 500/502/503/504** | AS system or intermediary layer encountered error. | No result; return appropriate dependency error. |
| **Connection dropped mid-stream** | Response may be incomplete or corrupted. | Discard untrusted response, do not force active. |

**Do not redirect queries to another URL specified by the Client** when the AS fails. The RS must use a reliably configured endpoint; "trying an arbitrary AS" can leak access tokens or open SSRF paths.

### 4.2. RS lacks permission to query AS

RFC 7662 requires the introspection endpoint to be protected. A request can be rejected if **RS credentials** are wrong, expired, or the RS is not allowed to look up tokens.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
~~~

This is an **example of the AS rejecting the introspection caller**, **not a conclusion that the Client's presented access token was revoked**.

An **HTTP 403** from the introspection endpoint can also indicate the RS lacks lookup permission. In both cases:

- Do not use HTTP 401/403 from the **AS** as proof that the token is inactive.
- Do not silently skip introspection.
- Log RS-side config/auth events; verify credentials, permissions, and authorization status at the AS.
- Do not expose introspection credentials in Client errors or logs.

### 4.3. Invalid response

An HTTP 200 response is **insufficient** if the body violates the RFC 7662 contract:

~~~json
{"active": "true"}
~~~

This example is **invalid** because `active` is a **string**, whereas the mandatory field must be a **Boolean**.

Other examples:

~~~text
HTTP 200 + {}
HTTP 200 + {"active": null}
HTTP 200 + {"active": 1}
HTTP 200 + body không phải JSON hợp lệ
HTTP 200 + phản hồi bị cắt ngắn
~~~

If `active` is missing or mistyped, the RS **must not type-coerce** and grant access. Treat this as a **protocol/schema** error and route to the **UNVERIFIABLE** branch.

**Distinction:** A valid `{"active":true}` response may **omit `scope`**, because that field is optional in RFC 7662. If an endpoint requires scope while the AS does not return it and no other trusted binding contract exists, the RS must **deny access**. This is **missing authorization data**, not necessarily an undetermined `active` error.

### 4.4. Distributed or unsynchronized data

An AS can run multiple instances using distributed state stores and replicas. One AS node may have recorded revocation while another node has not yet seen the update.

Cases to distinguish:

- **RS genuinely receives a valid `active: true` response:** per protocol, the RS received confirmation from a trusted AS, though the system **may be observing stale state** due to replication lag.
- **RS receives two conflicting results within a short span:** sign of weak sync or suboptimal routing config, needing monitoring and consistency policy.

Sync lag **does not automatically turn a valid Boolean response into a third state type**. The issue here is **evidence freshness and consistency**, requiring resolution via sync commitments, reading authoritative data, cache invalidation, or shorter TTLs. Never "ignore unfavorable results" to keep `active: true`.

## 5. Designing a state machine for verification outcomes

Mixing `active` with system failures in a single Boolean variable causes severe bugs. Use explicit data types, for example:

~~~text
IntrospectionOutcome =
    ACTIVE(metadata, verifiedAt, source)
  | INACTIVE(verifiedAt, source)
  | UNVERIFIABLE(reason, observedAt)

AuthorizationDecision =
    ALLOW
  | DENY_INVALID_TOKEN
  | DENY_INSUFFICIENT_SCOPE
  | DENY_BUSINESS_POLICY
  | DENY_UNVERIFIABLE
~~~

**IntrospectionOutcome** describes token evidence state. **AuthorizationDecision** is the conclusion after the RS evaluates audience, scope, expiration, and data policies.

~~~mermaid
flowchart TD
    R["RS nhận request"] --> B{"Có đúng Bearer token?"}
    B -->|"Không"| N["401 + Bearer challenge"]
    B -->|"Có"| C{"Cache introspection tin cậy<br/>còn hạn trong đúng ngữ cảnh?"}
    C -->|"Có"| D["Dùng outcome trong TTL"]
    C -->|"Không"| E["Gọi introspection tại AS"]
    E --> F{"HTTP 200 + schema hợp lệ?"}
    F -->|"Có"| G{"active === true?"}
    G -->|"Không (false)"| I["INACTIVE → 401 invalid_token"]
    G -->|"Có"| H["ACTIVE → kiểm tra điều kiện RS"]
    F -->|"Không: timeout/401 AS/5xx/schema"| U["UNVERIFIABLE → không cấp quyền, ví dụ 503"]
    D --> G
    H --> J{"audience, thời hạn, scope,<br/>quyền nghiệp vụ đạt?"}
    J -->|"Không"| K["401 / 403 / 404 theo nguyên nhân"]
    J -->|"Có"| A["ALLOW"]
~~~

This is a **flow-modeling diagram**, not a mandatory RFC 7662 state machine. Cache behavior must be configured and time-bounded; old `active: true` may only be used while **cache remains valid per policy**.

### A note on requests without tokens

A request completely **lacking an access token** is not "unknown token state", because there is no token to introspect. The RS typically returns **401** with a Bearer challenge per RFC 6750. If a malformed token is sent, the RS handles the input error instead of calling the AS.

## 6. Fail-closed policy when state is unknown

**Fail closed** is the principle: **if mandatory security conditions cannot be verified, do not grant access**.

With opaque access tokens, this typically means:

1. If lacking trusted state evidence **and lacking unexpired cache**, the RS **does not execute the protected operation**.
2. The RS returns an appropriate error response to the Client, typically **503 Service Unavailable** for AS/network outages, or the corresponding system error code.
3. Never assign `active: true`, never skip audience/scope, and never use expired cache info by default.
4. Log technical causes in a way that **does not leak tokens**, so operations teams can remediate.
5. Once the incident is resolved, new requests verify normally; no need to force all Clients to re-login by default.

### Fail closed does not mean every error is HTTP 401

Code **401 invalid_token** is usually appropriate when a token has been verified yet **not accepted**. When AS times out, the RS **does not know whether the token is valid**; returning `invalid_token` can make the Client delete tokens, re-login, or refresh needlessly.

Common selection table:

| Situation | Signal | Typically appropriate RS response |
|---|---|---|
| Missing Bearer token | No credential to check. | **401**, Bearer challenge. |
| Trusted `active: false` | Token inactive in introspection context. | **401 invalid_token**. |
| `active: true` yet missing scope | Valid token but insufficient permission. | **403 insufficient_scope**. |
| `active: true` yet wrong audience | Token not intended for this RS. | Usually **401 invalid_token**. |
| `active: true` yet no permission on data | Fails business policy. | **403** or **404** per policy. |
| AS timeout/5xx, invalid schema, wrong RS credentials | No trusted verification evidence. | **503**, or suitable dependency error (possibly 502/504 depending on layer). |

Example inactive token error:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example **unverifiable** state due to AS failure:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":"temporarily_unavailable"}
~~~

This JSON response is an **illustrative API convention**, not a mandatory RFC 7662 error. Only send `Retry-After` when the system has reasonable grounds for retry advice; do not emit fake numbers as a guarantee of AS recovery.

### Availability and security are a trade-off that must be explicitly documented

When the AS is down, a fail-closed policy can stop introspection-dependent APIs from serving new requests. This is a design consequence; **one cannot guarantee both instant token revocation and unconditional serving from stale data**.

Some systems accept using verification results past TTL during outages to stay available. This is a **risk-approved exception**, not a safe default, because tokens may have been revoked by the AS while the RS was disconnected.

If an exception exists, at minimum define:

- Which endpoints/operations are permitted and which endpoints **must never** use stale cache.
- **Maximum stale duration**, Client/tenant scope, and permission level.
- Conditions forcing exception termination, such as credential exposure detection, mass revocation events, or policy changes.
- Auditing, alerting, auto-disable, and post-incident verification mechanisms.
- Proof that the risk of accepting revoked tokens fits product requirements.

**Never use unbounded stale cache** simply by calling it "graceful degradation".

## 7. Introspection caching complicates "unknown" state

An RS can cache introspection results to reduce load and latency. However, distinguish:

- **Unexpired cache:** prior data remains accepted under a security policy with finite TTL.
- **Expired cache:** data may no longer reflect AS state; **insufficient as current evidence** under normal policy.
- **No cache data:** RS must query AS or deny if unable to query.

### Timeline example

Suppose a token expires at **10:20:00**, and the RS caches `active: true` for **30 seconds**:

| Timestamp | AS state | What RS knows |
|---|---|---|
| **10:00:00** | Token active. | RS queries AS, caches `active: true` until 10:00:30. |
| **10:00:10** | Token revoked. | RS may not know yet; cache is still considered unexpired. |
| **10:00:15** | Token already inactive at AS. | RS may still accept token within TTL/authorization bounds. |
| **10:00:30** | Token still inactive. | RS cache expires, RS must re-introspect. |
| **10:00:31** | AS loses connection to RS. | RS **has no unexpired result**; state at RS is UNVERIFIABLE. |
| **10:00:32** | AS unable to return result. | RS **fails closed**, does not default to using old `active: true` cache. |

**Two distinct kinds of latency:**

1. **Revocation detection lag:** RS may accept tokens within the unexpired cache window even after AS revokes.
2. **Service recovery lag:** when AS fails and cache expires, RS must block requests until verification succeeds again (barring approved risk exceptions).

Thus, caching improves availability **within the approved TTL**, yet does not completely remove AS dependency.

### Bounding TTL

If the introspection response has a trusted `exp` field:

~~~text
secondsUntilExpiry = max(0, exp - currentTimeSeconds)
positiveCacheTTL   = min(configuredMaxTTL, secondsUntilExpiry)
~~~

- **Do not cache `active: true` past token expiration time**.
- If the AS omits `exp`, set a finite TTL per AS/RS contract; do not infer infinite token lifetime.
- If a token-age policy exists, enforce that limit on requests rather than letting cache extend past policy.
- Cache keys must bind to **AS/issuer, RS, tenant, and introspection auth context** if metadata can differ by caller.
- When the RS changes scope/audience policies, do not reuse a cached `allow=true` decision made under the old policy.
- Do not write **raw Bearer tokens** into logs, metrics, or public cache keys.
- In multi-instance systems, measure **the RS with the longest-lived cache** as well as API gateway caches.

### Should `active: false` be cached?

**Possibly**, with a short TTL and explicit policy. Negative caching reduces repeated introspections for inactive tokens. However, storing results too long can cause unnecessary Client denials when state/lookup availability changes or context is mismatched.

**Never cache** timeouts, AS HTTP 401s, 5xx, or malformed schema responses **as if they were `active: false`**, as this conflates service failures with authoritative token conclusions.

## 8. Managing retries, timeouts, and circuit breakers

An introspection failure can trigger a retry storm: thousands of API requests hitting the RS, each calling the AS multiple times, overloading an already struggling AS even further.

Resilience design should include:

### 8.1. Timeouts and deadlines

- Use **finite connection and response wait timeouts**.
- Bound by the **API request deadline**; never hang indefinitely holding threads/workers.
- Choose timeouts suited to network latency and system latency budgets.
- On deadline expiry, **do not wave through**; return dependency error.

### 8.2. Controlled retries

Introspection is a query, yet transmitted via HTTP POST. **Bounded** retries can be designed for appropriate transient errors, while weighing AS overload, timeouts, and idempotency conditions per implementation.

Rules to apply:

1. Retry only **recoverable error classes**, such as brief timeouts or transient 503s, per policy.
2. Use **backoff** and **jitter**; never let all RSes retry in lockstep.
3. Never retry infinitely or multiply request counts excessively.
4. Never automatically retry 401 due to wrong introspection credentials as a self-healing token error.
5. Never send tokens to another unconfigured endpoint just to "try luck".

### 8.3. Circuit breakers and bulkheads

A **circuit breaker** can temporarily halt calling the AS when errors cross a threshold, preventing request storms and protecting RS resources. However, **an open circuit does not mean tokens are valid**: new requests lacking valid cache still take the **UNVERIFIABLE** branch.

**Bulkheads/concurrency limits** prevent a slow AS from exhausting all RS threads or connections, while allowing endpoints independent of introspection to keep operating.

### 8.4. Coalescing queries for the same token

If multiple concurrent requests need to introspect one token at the same RS, **single-flight** can let only one request query the AS while others share the result after verifying trusted context. Bound queue sizes and ensure **tokens/tenants/issuers/audiences are never mixed** in the key.

Do not let single-flight turn a transient failure into a long-lived cached inactive conclusion.

## 9. Illustrative pseudocode for explicit state outcomes

One way to build middleware is separating **token verification outcome** from **authorization decision**.

~~~text
enum IntrospectionStatus {
    ACTIVE,
    INACTIVE,
    UNVERIFIABLE
}

resolveTokenState(token, context):
    // Chỉ dùng cache đã được AS xác minh, chưa hết TTL và đúng context.
    cached = introspectionCache.getValid(token, context)
    if cached exists:
        return cached.outcome

    try:
        response = postToConfiguredIntrospectionEndpoint(
            token = token,
            authenticatedRS = serverSideRSIdentity,
            tlsVerification = enabled,
            timeout = finiteTimeout
        )

        if response.httpStatus != 200:
            return UNVERIFIABLE(reason = classifyHttpFailure(response))

        data = parseJsonWithSizeLimit(response.body)

        if data.active is exactly true:
            outcome = ACTIVE(metadata = data)
            introspectionCache.storePositiveWithBoundedTTL(
                token, context, outcome, data.exp
            )
            return outcome

        if data.active is exactly false:
            outcome = INACTIVE
            introspectionCache.storeNegativeWithShortTTL(
                token, context, outcome
            )
            return outcome

        return UNVERIFIABLE(reason = "invalid_active_schema")

    catch timeout, tls_error, network_error, invalid_json:
        return UNVERIFIABLE(reason = "introspection_dependency_failure")


authorizeApiRequest(request):
    token = extractExactlyOneBearerToken(request)
    if token is missing:
        return 401 Unauthorized
    if token syntax is invalid:
        return 400 invalid_request

    outcome = resolveTokenState(token, configuredTrustedContext)

    if outcome.status == UNVERIFIABLE:
        recordOperationalErrorWithoutToken(outcome.reason)
        return 503 Service Unavailable

    if outcome.status == INACTIVE:
        return 401 with Bearer error = "invalid_token"

    // Đến đây chỉ có ACTIVE từ nguồn được xác minh.
    if not tokenTimeConstraintsValid(outcome.metadata):
        return 401 with Bearer error = "invalid_token"
    if not trustedAudienceMatches(outcome.metadata, "orders-api"):
        return 401 with Bearer error = "invalid_token"
    if not hasRequiredScope(outcome.metadata.scope, "orders:read"):
        return 403 with Bearer error = "insufficient_scope"
    if not principalMayReadOrder(outcome.metadata, request.orderId):
        return 403 Forbidden

    return continueProcessing()
~~~

This is **pseudocode**, not a production API. Additional implementation needed: Content-Type/schema validation, policy for missing metadata, `nbf`, issuer, sender constraints if any, response size limits, log protection, cache expiry, multi-AS/RS synchronization, and identity/tenant checks per policy.

**Design note:** Do not treat `data.active` as true merely because it has a "truthy" value. Must check **exact Boolean `true`**; string `"true"` and number `1` are invalid schema data, insufficient to grant access.

## 10. Expiration, scope, and audience still matter once state is known

An introspection response with `active: true` **does not mean access is allowed for every API**.

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Even in the ACTIVE state, the RS must verify:

| Check | Question | Action if failed |
|---|---|---|
| **Audience** | Is the token meant for `orders-api`? | Reject token for current RS. |
| **Scope** | Does endpoint have `orders:read` permission? | Usually 403 insufficient_scope. |
| **Expiration** | Has token expired or is it unusable per `nbf`? | Reject token. |
| **Business permissions** | Is user-42 allowed to read order 123? | 403/404 per data policy. |
| **Binding** | Does token require mTLS/DPoP or other sender constraint? | Verify constraint; never skip when token active. |
| **Tenant/session policy** | Does Client belong to right tenant and remain unlocked per RS policy? | Deny when failed. |

For **scope and audience** as optional RFC 7662 metadata, if an endpoint strictly needs them yet the AS **omits** them, the RS must have a pre-designed trusted binding **or deny access**. Never infer missing fields as unlimited permissions.

Another situation: AS returns `active: true`, yet the response lacks `scope` because the RS is not permitted to see metadata. That is not necessarily an **unknown** token state; **authorization capability lacks sufficient info**. Accurate classification identifies whether AS/RS configuration or API policy needs fixing.

## 11. Unknown state when a token is revoked

Under [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009), an authorized party can ask the AS to revoke a token. Afterward, the AS must reflect the new state via the deployed verification mechanism, such as introspection returning `active: false`.

In practice, however, one might see:

- **AS records revocation** at 10:00:05.
- **RS cached `active: true`** at 10:00:00, valid until 10:00:30.
- **RS → AS network fails** at 10:00:30, right when cache expires.

At 10:00:10, the RS may still accept the token per permitted cache policy, even though AS already revoked it. At 10:00:31, the RS cannot re-query: **current state is unverifiable**, not "definitely active".

### Intuitive formula for revocation lag

In a design using finite-TTL caches, latency for the RS to observe revocation can be affected by:

~~~text
revocationVisibilityDelay ≈
    AS_statePropagationDelay
  + remainingAuthorizedCacheLifetime
  + revalidationOrDeliveryDelay
  + anyOtherPolicyOrGatewayDelay
~~~

This is an **analytical framework along potentially serial paths**, not a standard equation or time guarantee. Some delays occur in parallel, some serially; if AS/RS fails or stale cache is used, delay can exceed expected bounds. To establish a revocation SLO, measure the worst case in the actual architecture.

**A newly revoked token cannot be considered "blocked by RS on all nodes" simply because the revocation API returned HTTP 200.** Caches, replicas, gateway layers, and re-check timing of every RS must be verified.

### Architectural choices by sensitivity level

| Requirement | Consideration | Trade-off |
|---|---|---|
| Rapid revocation for money transfers | Introspect close to operation time, ultra-short TTL, extra state checks, or session binding. | Higher network cost and AS dependency. |
| Low-sensitivity read APIs needing performance | Short bounded cache TTL and capped by `exp`. | Accepted window of delayed revocation detection. |
| Need continued operation during AS network outage | Design another trusted verification source, short-lived tokens, or risk-assessed cache exceptions. | Hard to guarantee both fast revocation and high availability simultaneously. |
| Multiple geographic regions | Appropriate AS consistency, invalidation, measure slowest RS TTL. | Distributed complexity and high operational cost. |

## 12. Comparison with locally verified JWTs

**Opaque** and **JWT** differ in how the RS obtains verification evidence, without eliminating permission-check requirements.

| Criterion | Opaque token + introspection | Signed JWT + local verification |
|---|---|---|
| Common validity evidence | AS returns `active` and metadata over protected channel. | RS verifies signature, issuer, audience, `exp`, `nbf`, and matching claims. |
| When AS loses connection | Without unexpired cache, RS cannot introspect; state becomes **UNVERIFIABLE**. | RS can verify using existing trusted keys and valid claims, **if policy does not require online state check**. |
| Detecting early revocation | When introspection observes change or cache is invalidated. | Not self-detected from signature alone; needs denylist, session state, introspection, or events. |
| Risk of stale state | Introspection cache, unsynced AS replicas. | Supplemental state/JWKS/denylist data may be stale; unexpired token remains accepted per policy. |
| Authorization | Still requires scope, audience, and business permissions. | Still requires scope, audience, and business permissions. |

**JWTs can also be introspected** if supported by the AS. If the RS enforces online revocation checks for JWTs, losing connectivity to the state system can create **unverifiable** situations similar to opaque tokens.

Conversely, an opaque token can be verified via a **trusted internal state store** instead of HTTP introspection. What matters is not the technology name, but **whether the RS holds trusted evidence at decision time**.

## 13. How should the Client react when the RS does not know state?

The Client only sees the RS's HTTP response; it **should not assume the token expired or was revoked** when the RS returns a dependency error.

| RS response | Proper interpretation | Client behavior |
|---|---|---|
| **401 invalid_token** | Token not accepted by RS. | Stop using that token; attempt requesting new token if permitted, limit retries. |
| **403 insufficient_scope** | Token may be valid yet lacks endpoint permission. | Request more permissions via allowed flow; refreshing same scope creates no new permissions. |
| **403/404 business error** | Lacks permission on specific object. | Respect denial; do not swap IDs to probe data. |
| **503** due to verification unavailable | RS/AS system has temporary issue; **token not concluded invalid**. | Retry with backoff when safe; avoid mass refresh/login storms. |

**Watch non-idempotent requests:** when a Client encounters network/timeout errors, it sometimes cannot know whether the operation executed. Never replay payment creation, order placement, or state-mutating operations without idempotency keys or designed deduplication mechanisms.

If the API returns 503 **before business processing because introspection failed**, the request was not allowed to proceed; however, Clients should not assume every 503 from other layers guarantees zero side effects.

### Avoiding new-token request storms

During an AS outage, thousands of Clients receiving 503s might mistake them for access token errors and simultaneously hammer the token endpoint. That congests the AS further. Distinguish **401 invalid token** from **503 verifier unavailable**, limit retries, use backoff, and provide appropriate error messages.

## 14. Operational observability and runbooks

Unknown states must be observed as a **security/availability incident of the verification service**, not merely generic HTTP errors.

### 14.1. Metrics to collect

| Metric group | Example | Purpose |
|---|---|---|
| **Introspection outcomes** | ACTIVE, INACTIVE, UNVERIFIABLE. | Separate real token rejections from unverifiable errors. |
| **Infrastructure error codes** | timeout, DNS/TLS failure, 401 RS auth, 429, 5xx, invalid JSON. | Identify incident source. |
| **Latency** | p50/p95/p99 introspection duration. | Detect slow AS before requests time out. |
| **Cache** | Hits, misses, positive/negative TTL, stale denials. | Evaluate performance and revocation windows. |
| **Permissions** | insufficient_scope, wrong_audience, business_denied. | Avoid confusing policy failures with token errors. |
| **Revocation** | Lag from AS recording → all RSes stopping acceptance. | Measure security/SLO requirements. |
| **Multi-region** | Outcome divergence across AS/RS instances, replication lag. | Detect inconsistent observed state. |

**Do not write plaintext Bearer tokens, refresh tokens, client secrets, or introspection credentials** into logs/traces/metrics. Log request IDs, logical issuers, permitted Client IDs, routes, error categories, latency, and a correlation ID that does not expose credentials.

### 14.2. Runbook by cause category

1. **Scope the impact:** only one RS, one tenant, one region, or system-wide? Separate rising 401s due to inactive tokens from rising 503s due to AS errors.
2. **Check RS–AS connectivity:** is the endpoint configured properly; are DNS/TLS/certificates/CAs still valid?
3. **Check introspection auth:** have RS credentials expired, rotated, or did AS change permissions? Do not leak secrets via logs.
4. **Check AS health:** latency, 429/5xx, DB connections, worker counts, rate limits, and replica lag.
5. **Check caches:** TTL, hit/miss, expired cache, single-flight storms, invalidation policies, and results across instances.
6. **Apply safe load shedding:** rate limits, connection pooling, circuit breakers; never toggle token validation bypass under operational pressure.
7. **Recover and verify:** test valid active tokens, revoked/expired tokens, wrong scope, and AS timeouts; confirm the system does not grant access in the UNVERIFIABLE branch.
8. **Post-incident review:** measure total impact duration, requests denied as unverifiable, stale-cache risk if any, and preventive actions.

If an emergency stale-cache exception must be enabled, record the approver, scope, expiration time, monitoring, and auto-disable procedure. Never leave the exception active permanently after the incident.

## 15. Practical scenario: orders-api during an AS outage

### Context

The system includes:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Endpoint:** `GET /orders/123`, requiring `orders:read`.
- **Audience:** `orders-api`.
- **Business authorization:** user-42 may only read their own orders.
- **Introspection cache:** max TTL **20 seconds**, never exceeding `exp`.

### Three consecutive requests

**Request A — AS responds active:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"orders:read","aud":["orders-api"],"sub":"user-42","exp":1893456000}
~~~

The RS has evidence the token is active. If audience, scope, expiration, and order permission all pass, the request is served.

**Request B — AS responds inactive:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

This is an **authoritative conclusion**, not an AS error: the RS rejects the token, usually with **401 invalid_token**.

**Request C — AS fails:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"service_unavailable"}
~~~

This is an **example response from the introspection endpoint/infrastructure**. It **carries no `active` conclusion**. If the RS has no verified unexpired cache, it must **not grant access** and may return 503 to the Client.

### Timing problem

At 09:00:00, the RS introspects the token and receives active. Cache expires at 09:00:20. At 09:00:05, the AS records the token revoked. By 09:00:22, the AS encounters an error so the RS cannot re-verify.

- **09:00:10:** RS may still accept within the approved cache TTL, even though the real token was revoked.
- **09:00:22:** RS **must not wave through using expired cache**, barring a separately approved stale policy.
- **09:00:30:** Once the AS recovers and returns `active: false`, the RS rejects the token via the INACTIVE branch; the earlier UNVERIFIABLE branch did not mean the token had been confirmed inactive.
- **After AS stabilizes:** Clients with other valid tokens can retry; no need for mass logouts simply because the RS previously returned 503.

### Test matrix

| Situation | State at RS | Expected result |
|---|---|---|
| HTTP 200, `active: true`, valid scope/audience, sufficient data permissions | ACTIVE | Allow request. |
| HTTP 200, `active: false` | INACTIVE | 401 invalid_token. |
| HTTP 200, `active: "false"` (string) | UNVERIFIABLE | Do not grant access; schema error. |
| HTTP 200, missing `active` | UNVERIFIABLE | Do not grant access; protocol error. |
| HTTP 401 from AS due to wrong RS credentials | UNVERIFIABLE | Do not grant access; config alert. |
| HTTP 403 from AS because RS lacks permission to introspect | UNVERIFIABLE | Do not grant access; RS–AS authorization error. |
| HTTP 429 from AS | UNVERIFIABLE if no valid cache | Do not grant access; backoff, bounded retries. |
| AS timeout/TLS error, no unexpired cache | UNVERIFIABLE | May return 503. |
| AS fails yet `active:true` cache unexpired, matching context | ACTIVE per approved cache | Continue checking scope/audience/permissions, within TTL. |
| Cache expired, AS still failing | UNVERIFIABLE | Fail closed, do not use expired cache. |
| AS just revoked, cache unexpired | Old ACTIVE at RS, slow-detection risk | Accepted at most within approved TTL; measure revocation SLO. |
| AS returns `active:true` yet scope missing | ACTIVE but insufficient permission/metadata | Reject at endpoint requiring scope. |
| AS returns `active:true` yet wrong audience | ACTIVE but wrong RS | Reject request. |
| AS returns `active:true`, right scope, yet user does not own order | ACTIVE but insufficient data permission | 403/404 per policy. |
| RS trusts Client self-asserted `X-Token-Active:true` header | Untrusted | Do not use for verification. |
| Gateway/RS receives two conflicting Authorization headers | Untrusted input | Reject ambiguous request; do not try each credential. |
| Multiple AS replicas return differing state results | Sign of inconsistency | Monitor, investigate consistency; never default to active. |

## 16. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Unknown state" means the AS returned `active:false`. | **False.** `active:false` is an authoritative introspection result; the reason may remain undisclosed. |
| "AS returning HTTP 401 means the Client's token was revoked." | The **RS's introspection credentials** might be wrong; that is a verification failure. |
| "If AS times out, the token is definitely still active because the Client has `expires_in`." | The lifetime known by the Client does not prove the token was not revoked. |
| "Fail closed means always returning 401." | Not granting access is the principle; **503** may fit dependency failures better. |
| "The longer the active cache, the safer the API." | Long TTLs delay detecting revocations and removed scopes. |
| "HTTP 200 from AS means active." | Must read `active` as exact Boolean; HTTP 200 can accompany inactive. |
| "Having cached data even past expiry counts as valid verification." | Only with an **approved stale-cache exception**; insufficient reliability by default. |
| "An active token has permission for every API." | Audience, scope, expiration, binding, and object permissions are required. |
| "Switching to JWT solves all revocation errors." | Locally verified JWTs reduce AS dependency yet do not auto-detect early revocation. |
| "When the circuit breaker opens, wave requests through." | Circuit breakers protect services; they **do not grant access** when lacking evidence. |
| "Schema errors can coerce `active` for convenience." | Invalid schemas must be rejected; never let truthy strings become access rights. |
| "Just log tokens to make debugging easy." | Bearer tokens are credentials; logging plaintext can expose access rights. |

## 17. Self-check questions

1. Distinguish **ACTIVE**, **INACTIVE**, and **UNVERIFIABLE** from the Resource Server's perspective when verifying opaque access tokens.
2. If the AS returns **HTTP 200 + `{"active":false}`**, why is this **not** an unknown state?
3. If introspection returns **HTTP 401 due to wrong RS credentials**, why can we not conclude the Client's token was revoked?
4. During an AS timeout, why must the RS not default to `active:true` even if the Client indicates the token has not passed `expires_in`?
5. When the AS is unavailable, how does an **unexpired TTL cache** differ from an **expired TTL cache**?
6. Why can **fail closed** use code 503 instead of 401 when unable to verify?
7. A token is verified active by the RS yet carries another API's audience. How does this error differ from UNVERIFIABLE?
8. A token is cached active by the RS for 60 seconds, and the AS revokes it 1 second later. Analyze revocation detection latency and the risk if the AS keeps failing after cache expires.
9. How do circuit breakers and retry jitter help the AS? Do they make tokens valid on their own?
10. If two AS replicas return `active:true` and `active:false` for the same token after revocation, what causes should engineering investigate?
11. Why should a Client receiving 503 not immediately fire waves of refresh-token/login requests?
12. Write a test suite covering at least these branches: active, inactive, timeout, 401-AS, malformed JSON, stale cache, missing scope, wrong audience.
13. A money-transfer API requires token revocation within at most 5 seconds. Which factors must be measured beyond cache TTL?
14. Why must operators never enable "skip token verification on AS error" as a quick production workaround?

**Takeaway:** **Unknown state** occurs when the Resource Server **lacks trusted evidence** of an opaque access token's validity, such as due to introspection timeouts, AS errors, or invalid response schemas. It **differs** from a valid **`active:false`** answer and from an active token lacking scope. The safe default is **denying access when unable to verify**, protecting cache lifetimes, returning semantically clear dependency errors, and designing resilience/monitoring to restore verification capability without opening paths for revoked tokens.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
