# Active State

A successfully issued **opaque access token** does not mean it will always be accepted until the client deletes the token itself. Throughout its lifecycle, the Authorization Server (AS) may determine that the token is still *active*, has expired, has not yet reached its valid time, has been revoked, or is no longer valid because the grant or policy has changed.

Important point: **`active` is a conclusion about the current state of the token in a verification context, not necessarily a fixed boolean column in a database.** The AS can compute `active` from multiple authoritative facts. The Resource Server (RS) usually learns this conclusion via **OAuth 2.0 Token Introspection (RFC 7662)**, and only then checks audience, scope, and resource access permissions.

This lesson in the **Token state** chapter explains the `active` state from the perspective of **lifecycle and state source at the AS**: which events transition token states, how to determine state consistently, how to communicate the result to the RS, why caching/revocation can introduce latency, and how to design a system that does not accidentally allow invalidated tokens.

## 1. What does it mean for a token to be active?

According to RFC 7662, the introspection response has an `active` field of type **JSON boolean**. It indicates whether the Authorization Server determines that the presented token is currently active.

For example:

```json
{
  "active": true
}
```

or:

```json
{
  "active": false
}
```

The detailed definition of the *active* state **is decided by the Authorization Server**. A common interpretation is a token issued by the AS, not revoked, and within its validity time window. Depending on the architecture, the AS may also evaluate the state of the grant, client, session, account, or related policies.

Therefore:

- **`active: true`**: The AS confirms the token is active according to its current rules and the caller context; the RS **may proceed** to verify usage conditions.
- **`active: false`**: The RS **must not use the token**. The AS might not disclose the specific reason.
- **No valid response received**: there is no evidence that the token is active. This is a verification error or dependency failure, **it must not default to `true`**.

**Do not equate active with authorized.** An active token that has the audience of the Billing API must not be used at the Orders API; a token with scope `orders.read` does not mean it is allowed to read all orders.

### 1.1. Active is a conclusion, not an authorization operation

| Question | Typical decision maker | Example |
| --- | --- | --- |
| Is the token still active? | AS or authoritative token state store | Not revoked, not expired, grant still suitable |
| Which API is the token for? | AS when issuing the token; RS when receiving the token | `aud = https://api.orders.example` |
| What operation scope does the token have? | AS when granting scope; RS when checking scope | `orders.read` |
| Which records may the subject/client access? | RS and business policy system | Only orders in tenant A for which the subject has permission |
| When is the active state updated? | AS upon events and policies | Revoke, expiration, grant lock |
| When does the RS learn the new result? | Introspection, cache expiration, or invalidation | The next request after the cache refreshes |

If an RS only checks `active` and then returns data, it has bypassed access boundaries that are independent of the token state.

## 2. Conditions that form the active state

Suppose the AS manages opaque access tokens using an internal record. One way to visualize the state conclusion:

```text
isActive(token, atTime, introspectionCaller) =
    token_is_known_to_authorization_server
    AND token_has_been_issued
    AND not_token_revoked
    AND current_time_is_within_validity_window
    AND governing_grant_is_acceptable
    AND all_other_as_active_policies_are_satisfied
    AND token_information_may_be_disclosed_to_this_caller
```

This is a **reference model**, **not a mandatory formula of RFC 7662**. An AS may organize this differently, and an `active: false` result may reflect that the caller is not permitted to introspect the token, rather than necessarily meaning the token has been revoked.

### 2.1. Data groups that can affect the conclusion

| Group | Illustrative data | Meaning |
| --- | --- | --- |
| Token identity | Token lookup digest, issuer/AS namespace, token ID | AS locates the exact issued token |
| Lifecycle | `issued_at`, `not_before`, `expires_at`, `revoked_at` | Determines whether the token is in the validity window and whether it is revoked |
| Authorization source | `grant_id`, `session_id`, token family | Can be used to apply bulk revocation policies |
| Subject and client | `subject_id`, `client_id` | Authorization policy facts, not substitute evidence for the token |
| Scope | `audience`, `scope` | Used by the RS to check target usage and operation types |
| Policy | `grant_status`, `client_status`, policy version | AS may invalidate tokens according to policy |
| Caller context | Authenticated Resource Server/caller | Limits disclosure of state/metadata |

Not every AS stores the fields listed above or defines every case identically. What needs to be confirmed in the AS–RS contract is **which policies affect `active`** and which conditions the RS still must check itself.

### 2.2. Do not store only `active = true` and forget to update it

A simple design that only stores:

```text
token_id | active
---------+-------
abc123   | true
```

easily causes tokens to still be recognized after `expires_at` if a periodic update process does not run. A better design is to **evaluate validity time at introspection time** and store revocation facts separately.

Example condition:

```text
notRevoked = token.revokedAt == null
inTimeWindow = (token.notBefore == null OR now >= token.notBefore)
               AND now < token.expiresAt

active = token.exists AND notRevoked AND inTimeWindow
         AND evaluateGrantPolicy(token.grantId)
```

This is only a **common subset** of policy. Systems may have different logic for tokens without a specific expiration; if tokens without an expiry are allowed, there must be a clear policy, never defaulting to infinite token lifetime.

## 3. States in the token lifecycle

A state diagram helps understand why an active token can transition to inactive:

```mermaid
stateDiagram-v2
    [*] --> ChuaPhatHanh
    ChuaPhatHanh --> ChoHieuLuc: Phát hành với not_before tương lai
    ChuaPhatHanh --> DangHoatDong: Phát hành và có hiệu lực ngay
    ChoHieuLuc --> DangHoatDong: Đến thời điểm cho phép
    ChoHieuLuc --> BiThuHoi: Bị thu hồi sớm
    DangHoatDong --> HetHan: Đến expires_at
    DangHoatDong --> BiThuHoi: Revoke token/grant
    DangHoatDong --> VoHieuTheoChinhSach: AS policy không còn thỏa
    HetHan --> [*]
    BiThuHoi --> [*]
    VoHieuTheoChinhSach --> [*]
```

The diagram describes **design thinking**, not a mandatory state machine in the RFC. Many of the states above may simply be **derived results** from time, grant, and policy rather than fixedly stored values.

### 3.1. Not yet issued

A random token string sent by a client to the RS does not necessarily exist at the AS. With opaque tokens, **the string format does not prove validity**. The AS can return `active: false` for an unrecognized token.

### 3.2. Not yet valid

A system with a `not_before` constraint may issue a token in advance but only accept it after a certain point. Before that time, the AS may consider the token **inactive**.

This also explains why negative caching `active: false` for too long can cause errors: a token evaluated as false at 10:00 will become eligible at 10:05 while the RS is still using the old false cache.

### 3.3. Active

The token has been issued by the AS, is within its validity window, has not been revoked, and satisfies active rules. At this point, the RS can receive `active: true` and metadata to continue authorization.

**Being active does not mean it will remain active until `exp`.** The subject may withdraw consent, an admin may lock the grant, or the AS may change policy.

### 3.4. Expired

`expires_at` or the `exp` claim (if reflected in the response) is the expiration timestamp. Even without a revoke command, an expired token must not be accepted.

Example:

```text
issued_at  = 10:00:00
expires_at = 10:05:00
now        = 10:05:00

now >= expires_at  =>  token không còn hiệu lực
```

Do not wait for a cron job to delete the token from the database before transitioning it to inactive. **Expiration must be evaluated at decision time.**

### 3.5. Revoked

A token may be revoked early because the user withdraws permissions, the client disconnects, an admin invalidates the session, a device is lost, or a security event occurs. The AS needs to record the revocation state reliably, causing a new evaluation to return inactive.

A revoke command **for an access token** does not implicitly have the same scope as revoking **a refresh token, a grant, or an entire session**; the AS must publish and enforce the policy linking the tokens.

### 3.6. No longer satisfies policy

Some systems treat a token as no longer active if:

- The authorizing grant has been terminated.
- The client has been disabled.
- The subject/account is locked and AS policy requires invalidating existing access tokens.
- The session or token family is marked no longer trusted.
- A new security condition makes the token no longer acceptable.

Not every business change causes `active: false`. For example, revoking permission to read **one order** may lead to the RS denying that order, while the token remains active for other orders. **Token state and object authorization are two different layers.**

## 4. Example model for storing opaque token state at the AS

An opaque access token is typically an unpredictable value issued by the AS. The client only holds the secret string; the AS keeps the state data.

An illustrative record:

```json
{
  "token_lookup_digest": "digest-for-indexing-not-raw-token",
  "issuer": "https://auth.example",
  "token_id": "at-001",
  "client_id": "inventory-ui",
  "subject_id": "user-42",
  "grant_id": "grant-128",
  "audience": ["https://api.inventory.example"],
  "scope": ["inventory.read"],
  "issued_at": 1893455700,
  "not_before": 1893455700,
  "expires_at": 1893456000,
  "revoked_at": null,
  "state_version": 4
}
```

The field names above are a **self-designed schema for illustration**, not the introspection JSON format or a mandatory database template under OAuth.

### 4.1. Why store a lookup digest instead of the raw token?

If the token is a Bearer secret, any party obtaining the token string can use it to access APIs within its validity scope. Storing the raw token in databases, cache keys, or logs increases the impact of a leak incident.

A reference design:

1. The AS uses a **cryptographically secure random number generator (CSPRNG)** to generate an unpredictable token with entropy suited to the threat model.
2. From the raw token, the AS computes an **appropriate digest/HMAC value** to serve as the lookup key.
3. The token state store stores the digest, metadata, expiration, and revocation state; limit or avoid storing the raw Bearer secret.
4. During introspection, the AS recomputes the lookup digest from the presented token and looks up the corresponding record.
5. Protect the database, cache, and HMAC key; do not put raw tokens into audits/logs.

Do not trust that a token is cryptographically strong simply because it starts with `opq_`. Unpredictability comes from **the issuance process**, not the prefix.

### 4.2. Distinguish stored state from externally reflected state

The AS can use multiple pieces of data to compute `active` without **disclosing everything** to the RS.

Internal example:

```text
stored:
  revoked_at = null
  expires_at = 1893456000
  grant_status = "ENABLED"
  client_status = "ENABLED"

evaluated:
  active = true

introspection response to authorized RS:
  {"active":true,"scope":"inventory.read",
   "aud":"https://api.inventory.example","exp":1893456000}
```

If the caller is not permitted to introspect the token, the AS may return an inactive result so as **not to reveal whether the token exists**, even though the internal record is still valid for another Resource Server.

This means `active` is a **conclusion for the caller/context**, not a direct read of the `revoked_at` column.

## 5. How does the AS evaluate the active state?

An internal algorithm can be designed in the following order:

```text
function evaluateTokenState(rawToken, introspectionCaller, now):
    authenticateAndAuthorizeIntrospectionCaller(introspectionCaller)

    if rawToken missing or malformed:
        return inactiveResponse()

    token = stateStore.findByDigest(secureLookupDigest(rawToken))
    if token not found:
        return inactiveResponse()

    if !callerMayIntrospectToken(introspectionCaller, token):
        return inactiveResponse()

    if token.revokedAt != null:
        return inactiveResponse()

    if token.notBefore != null and now < token.notBefore:
        return inactiveResponse()

    if token.expiresAt != null and now >= token.expiresAt:
        return inactiveResponse()

    if !grantAndClientStatePermitToken(token, now):
        return inactiveResponse()

    return {
        active: true,
        client_id: token.clientId,
        sub: token.subjectIfApplicable,
        aud: token.allowedAudiences,
        scope: token.scopes,
        exp: token.expiresAt
    }
```

**This is policy pseudocode**, not a complete RFC implementation:

- Caller authentication and protocol errors must be classified separately; an **unauthenticated caller** does not necessarily receive JSON `{"active": false}` as a normal introspection result.
- Responses for inactive tokens should be minimal to avoid leaking metadata.
- Metadata `aud`, `scope`, `sub`, `exp` are **optional under RFC 7662**, though they may be mandatory in a **specific AS–RS contract**.
- `now` must rely on a synchronized clock; time in JSON is represented as a **Unix timestamp in seconds** when using standard fields like `exp`.
- Checking grant, client, subject, and session depends on the actual AS policy; do not assume every external state is reflected by the AS in `active`.

## 6. Introspection: how the RS knows a token is active

The client sends the token to the Resource Server:

```http
GET /v1/inventory/items/sku-123 HTTP/1.1
Host: api.inventory.example
Authorization: Bearer opq_X7j3c...example...
```

The RS does not decode the opaque token itself to find `sub` or `scope`. Instead, the RS calls the configured AS introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=opq_X7j3c...example...&token_type_hint=access_token
```

According to RFC 7662, `token` is a required parameter and `token_type_hint` is an optional hint. The endpoint must be protected by **HTTPS/TLS** and Resource Server authentication/authorization. Basic is only an example of a client authentication mechanism; a system may use mTLS or another method.

### 6.1. Introspection response when the token is active

```json
{
  "active": true,
  "client_id": "inventory-ui",
  "sub": "user-42",
  "token_type": "Bearer",
  "aud": "https://api.inventory.example",
  "scope": "inventory.read",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

The RS must understand:

- **`active: true`**: The AS recognizes the token as active within the context permitted to introspect.
- **`aud`**: the token was issued for the Inventory API, not implicitly usable at another API.
- **`scope`**: operation permissions, for example `inventory.read`.
- **`sub` / `client_id`**: subject/client according to the OAuth flow and AS policy.
- **`exp`**: expiration time if provided by the AS; useful to bound cache TTL and check time.

**RFC 7662 requires a successful introspection response to contain `active`.** Other fields do not appear automatically. If the RS needs metadata for authorization that the AS does not return and has no equivalent trusted source, **the RS must not ALLOW**.

### 6.2. Introspection response when the token is inactive

```json
{
  "active": false
}
```

The RS should not guess the token was "revoked" just because it sees false. The token may be **unissued, nonexistent, expired, revoked, not yet valid, or invalid for the caller**.

Particularly important: **HTTP 200 with `active: false` does not mean the original API request succeeded.** It only means an introspection request was successfully processed by the AS.

### 6.3. Distinguishing `active: false` from AS errors

| Response / situation | Interpretation | RS behavior |
| --- | --- | --- |
| HTTP 200, JSON `{"active":true,...}` | Token active according to AS | Continue checking audience/scope/resource permissions |
| HTTP 200, JSON `{"active":false}` | Token not accepted | Deny |
| HTTP 200 but missing `active` | Invalid response per RFC 7662 | Do not grant access, alert integration error |
| `active: "false"` or `active: 1` | Wrong JSON boolean type | Do not grant access |
| HTTP 401/403 from AS | RS may not be authenticated/authorized for introspection | Do not grant access; fix config/permissions |
| HTTP 5xx, timeout, TLS error | No reliable fresh state result | Unexpired cache if policy allows; otherwise fail closed |
| Stale cache expired, AS unresponsive | No evidence active is still valid | Do not grant access |

The RS must check `active` **as an exact JSON boolean**. Do not use type coercion or truthiness:

```javascript
// SAI: chuỗi "false" là truthy trong JavaScript.
if (response.active) allowRequest();

// ĐÚNG ở riêng bước active:
if (response.active !== true) denyRequest();
else continueValidatingAudienceScopeAndObjectPolicy();
```

The last statement still needs **response verification from a trusted source** and the remaining conditions.

## 7. Active state does not replace audience, scope, and data permissions

Suppose the Inventory API requires audience `https://api.inventory.example` and scope `inventory.read`.

| Token has | Result at Inventory API | Why |
| --- | --- | --- |
| `active: false` | Deny | AS does not confirm state |
| `active: true`, audience is Billing | Deny | Wrong target API |
| `active: true`, right audience, only has `inventory.write` | Deny on read if policy requires `inventory.read` | Missing scope |
| `active: true`, right audience/scope, user lacks permission to view SKU | Deny | Insufficient record permission |
| `active: true`, right audience/scope, user allowed to view SKU | May allow after other checks | Relevant conditions satisfied |

Audience and scope are two different axes:

- `audience` answers **which API is the token for?**
- `scope` answers **what operation scope does the token grant?**

Do not check audience by URL prefix; it must match the exact Resource Server ID agreed upon with the AS. Do not check scope by substring such as `"read" in "inventory.read.private"`; parse the scope list and match **exact elements**.

For data permissions, the RS must determine whether the subject/client is allowed to act on **the specific object**. An `inventory.read` token does not mean viewing every product or every tenant. An ACL change can cause a request to be denied **even while the token is still active**.

## 8. Revocation: from an event to `active: false`

A lifecycle example:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant Store as Token/Grant Store
    participant RS as Inventory Resource Server
    U->>AS: Ngắt kết nối inventory-ui
    AS->>Store: Ghi thu hồi grant/token theo chính sách
    Store-->>AS: Commit thành công
    AS-->>U: Xác nhận yêu cầu đã xử lý
    Note over RS: RS có thể còn cache active cũ
    RS->>AS: Introspect token trong request tiếp theo
    AS->>Store: Đánh giá trạng thái mới
    Store-->>AS: Revoked / inactive
    AS-->>RS: {"active":false}
    RS-->>U: Không cho dùng token cũ
```

Depending on how it is organized, a user may act on a permission management page instead of calling the revocation endpoint directly. A client may request token revocation under **RFC 7009**. These are two different event channels, but both must lead to an **authoritative state update** when policy requires.

### 8.1. Revoking an access token differs from revoking a refresh token

| Revoked object | Expected result | Point to clarify |
| --- | --- | --- |
| An access token | That token can no longer be used under the new state | Does it affect refresh tokens or tokens of the same grant? |
| A refresh token | That token cannot be used to obtain a new access token | Are issued access tokens revoked along with it? |
| A grant/session | Related tokens are affected according to policy | Scope of grant, client, device, token family |
| Entire user session | Terminates sessions within the defined scope | Do not assume every service is covered |

Do not assume revoking one access token will revoke all tokens of the same subject. **The cascade scope must be defined and tested by the AS.**

### 8.2. Concurrent revocation and token issuance: avoiding race conditions

A dangerous case:

1. Request A is using a refresh token to request a new access token.
2. Request B requests revoking the entire grant.
3. The AS writes grant revoked, yet Request A still issues a new token from previously read data.

Without concurrency control, the user thinks they disconnected, yet a new token still appears.

A design can use:

- **Transactions** checking grant state at commit time.
- **Grant version/epoch**; tokens issued with an old version will no longer be active once policy increments the version.
- **Atomic rotation** for refresh tokens so multiple new tokens are not issued from the same old refresh token.
- **Idempotent revoke**: resending the command must not reactivate the token.
- Consistency checks when there are multiple AS nodes and a distributed state store.

Not every system must use the same technique, but it must guarantee **revocation and issuance have a clear effective ordering**.

## 9. Caching: active at the AS vs. active seen by the RS

Suppose the RS introspects a token and caches the `active: true` result for 30 seconds. During that time, the AS may revoke the token. When the RS receives a new request, it may still rely on the **stale state snapshot**.

| Time | What the AS knows | What the RS may know |
| --- | --- | --- |
| 10:00:00 | Token active | RS introspects, caches true for 30 seconds |
| 10:00:01 | Token is revoked | RS has not updated yet |
| 10:00:15 | Token inactive | RS may still use cached true |
| 10:00:30 | Token inactive | Cache TTL expires, RS re-introspects and receives false |

This window is not a semantic bug of `active`. It is a **data freshness trade-off** that must be explicitly managed.

### 9.1. TTL must be bounded by expiration and revocation targets

With `exp` metadata, a reference formula:

```text
remaining_seconds = max(0, exp - now - clock_skew_margin)
cache_ttl = min(max_positive_cache_ttl, remaining_seconds)
```

Here:

- `exp` is a Unix timestamp in seconds, if provided by the AS.
- `max_positive_cache_ttl` reflects the revocation lag the API tolerates.
- `clock_skew_margin` is a safety margin for clock differences.

If a token has only 10 seconds of validity left and the cache is configured for 60 seconds, the active cache **must not continue allowing access past the token expiration time**. When `exp` is absent, there must be a finite maximum TTL or no positive caching for sensitive APIs.

If the revocation target must take effect within 5 seconds, **a 30-second cache without invalidation cannot guarantee that target**.

### 9.2. Cache key must be context-aware

Reference model:

```text
cache_key = HMAC(cache_secret, raw_opaque_token)
            + issuer_namespace
            + introspection_caller_or_resource_context
```

Why context is needed:

- Two Authorization Servers may have different token stores/namespaces.
- An AS may restrict introspection metadata by caller.
- A token for the Orders API must not be used by default at the Billing API.
- Even on a cache hit, the RS must still **check audience/scope on every request**.

Avoid putting the raw Bearer token into the cache key because it can be written to logs, metrics, or debug output. Protect **the cache value** as well because metadata may contain sensitive information.

### 9.3. Negative cache and not-yet-valid state

Caching `active: false` for a short TTL can reduce load when the same fake token is sent repeatedly. However:

- A token **before `not_before`** may become active later.
- The AS may change policy causing a state to be evaluated differently.
- Infinite random tokens can bloat the negative cache.
- **HTTP 5xx, timeouts, TLS errors, or wrong credentials are not `active: false` results** and must not be placed into the negative cache as if the AS evaluated the token as inactive.

If implementing a negative cache, clear TTL, capacity limits, and error-distinction rules must be defined.

### 9.4. Active invalidation on revoke

If revocation must be faster than the TTL, the AS can emit events for RS/gateways to delete the cache:

1. Events are emitted after the revocation state has been **committed**.
2. Have mechanisms to protect and authenticate the event source.
3. Prevent out-of-order events from causing old cache entries to reappear.
4. Handle duplicate events idempotently.
5. Have a fallback when a replica/region misses an event: finite TTL and reconciliation.
6. Measure **the time from when the AS commits revoke until every relevant RS denies the token**.

Do not use an unguaranteed event mechanism as a promise of instant revocation without measurement and error handling.

## 10. Fault tolerance: what to do when fresh state is unavailable?

In case the AS experiences a network outage, the token state store is unavailable, or the introspection endpoint returns an error:

| Situation | Safe behavior at the RS |
| --- | --- |
| AS returns `active: false` | Deny |
| AS returns `active: true` with sufficient metadata | Continue checking audience, scope, and resource permissions |
| AS timeout, no unexpired cache | **Do not grant access** |
| AS timeout, valid unexpired cache with matching context | May use per policy with bounded revocation lag |
| AS 5xx or token store unavailable | Do not infer token active; alert on dependency |
| RS fails to authenticate to introspection endpoint | Do not grant access, resolve config/credential error |
| Response missing `active` or wrong type | Do not grant access |
| Cache expired | Do not use stale result to allow |
| Policy/permission store unavailable | Do not skip data permission checks |

**Fail closed** means **not allowing access when mandatory conditions cannot be proven**. That does not force every network error to return HTTP 401: an API may return `503 Service Unavailable` for an AS error, whereas a genuinely invalid token is usually `401 Unauthorized`.

### 10.1. What happens if AS is active but RS lacks metadata?

A minimal introspection response such as:

```json
{"active": true}
```

is structurally valid per RFC 7662, but may be insufficient for the Orders API to check `aud` and `scope`. Without another trusted constraint, **the RS must not ALLOW**. The AS and RS must agree in advance on the metadata each API type requires.

### 10.2. Defending against introspection storms

An attacker can send thousands of random tokens to force the RS to query the AS continuously. Countermeasures:

- Rate limits and token/header size limits before introspection.
- Timeouts, connection pools, concurrency limits, and bounded retries.
- TTL/context-aware caching, single-flight for multiple requests carrying the same token.
- Bound the negative cache and protect the token state store from probing.
- Metrics for p95/p99 latency, cache hit ratio, `active: false`, AS errors, and revoke propagation rate.
- Do not log raw tokens/credentials.

Performance optimizations must preserve the condition **without a verification result, do not grant access**.

## 11. Opaque token and JWT: how does the state source differ?

A **JWS**-formatted JWT access token can self-contain `iss`, `aud`, `scope`, `exp` claims and a digital signature. The RS can verify the signature with a trusted key and check claims **offline**, without necessarily calling the AS on every request.

| Aspect | Opaque access token | Signed JWT access token |
| --- | --- | --- |
| Typical validation source | Introspection/state lookup at AS | Verify signature + claims at RS |
| Revocation state before `exp` | Observable on new introspection | Verifying signature alone does not know revocation |
| RFC 7662 `active` | Usually direct result from AS | Possible if JWT is introspected, not inherent just by being JWT |
| Metadata | Returned by AS or another authoritative source | Claims after signature verification |
| Caching | Cache state response by TTL | Cache public keys/JWKS; may add denylist |
| Audience/scope | RS still checks | RS still checks |
| Object permissions | RS still checks | RS still checks |

JWTs can support early revocation via **denylist, introspection, token/session version, or state events**. Conversely, opaque tokens do not have to call introspection over HTTP if the RS has an equivalent trusted internal state lookup mechanism. **Token format alone does not determine the revocation process**, though it affects where the RS obtains evidence of active state.

## 12. Pseudocode combining AS state and RS decision

The two layers of pseudocode below clarify that **the AS determining active** and **the RS allowing the request** are two distinct steps.

### 12.1. AS: reflecting token state

```text
function introspect(rawToken, authenticatedResourceServer, now):
    requireAuthorizedCaller(authenticatedResourceServer)

    tokenRecord = findTokenBySecureLookup(rawToken)
    if tokenRecord missing:
        return { active: false }

    if !mayDiscloseToCaller(tokenRecord, authenticatedResourceServer):
        return { active: false }

    if isRevoked(tokenRecord):
        return { active: false }
    if isOutsideValidityWindow(tokenRecord, now):
        return { active: false }
    if !currentGrantAndClientPolicyAllows(tokenRecord):
        return { active: false }

    return {
        active: true,
        aud: tokenRecord.audience,
        scope: tokenRecord.scope,
        sub: tokenRecord.subjectIfApplicable,
        client_id: tokenRecord.clientId,
        exp: tokenRecord.expiresAt
    }
```

The pseudocode aims to describe **lifecycle state**. Caller authentication, state store access errors, and HTTP errors must be handled **separately**; do not blindly turn a database outage into `{"active": false}` and ignore alerts.

### 12.2. RS: from `active: true` to ALLOW

```text
function handleGetInventoryItem(request):
    token = parseExactlyOneBearerToken(request)
    if token missing or malformed:
        return 401

    info = introspectFromTrustedAsOrValidCache(
        token, expectedIssuer, inventoryResourceContext
    )

    if info unavailable:
        return 503  // không cấp quyền

    if info.active is not exactly boolean true:
        return 401

    if !audienceConfirmed(info, "https://api.inventory.example"):
        return 401
    if !tokenTimeAndSenderBindingAllowed(info, request):
        return 401
    if !hasExactScope(info.scope, "inventory.read"):
        return 403

    principal = verifiedSubjectOrClient(info)
    item = findItemWithinAuthorizedTenant(request.itemId, principal)
    if item not found:
        return 404

    if !permissionPolicy.canRead(principal, item):
        return 403 or 404 according to API policy

    return 200 with permitted item fields
```

A response with `active: true` and HTTP 200 only permits **starting to check the remaining conditions**. It does not prove the request is allowed to access `item`. The Client Credentials flow might not represent an end user; `sub` must be interpreted according to grant type and policy.

## 13. Common mistakes when managing active state

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing an active flag without checking current expiry | Expired tokens remain active | Recompute time window at introspection |
| Deleting token from client and treating as revoked at AS | Copied tokens still work | Revoke at authoritative source |
| Treating `active: true` as sufficient to ALLOW | Bypasses audience, scope, ACL | RS checks full policy |
| Treating `active: false` as proof token was revoked | Reports wrong cause and may leak info | Do not infer cause from false |
| Treating introspection HTTP 200 as active | Inactive tokens get accepted | Check JSON boolean |
| Treating AS error as `active: true` | Opens access during dependency failure | Fail closed |
| Treating AS error as `active: false` without classification | Hard to handle outages/retries, loses incident signals | Separate token state from system errors |
| Unlimited true cache | Delayed/unbounded revocation effect | TTL, `exp`, invalidation |
| Caching false for too long | Later-valid tokens still denied | Short negative cache, check `not_before` |
| Issuing token concurrently when grant is revoked | New token appears after disconnection | Transactions/versions and commit constraints |
| Using Resource Server A's cache for B | Wrong-audience token used cross-service | Context-keyed cache and check `aud` |
| Checking permissions only at token issuance | Changed data permissions still usable | RS checks current object permissions |
| Logging raw Bearer tokens | Increases credential theft risk | Log request ID/appropriate digest, mask secrets |

## 14. Lifecycle and state test cases

| Scenario | Expected result |
| --- | --- |
| Unissued token | AS returns inactive; RS denies |
| Issued token within validity window | AS may return active per policy |
| Token with future `not_before` | AS/RS does not accept before permitted time |
| Token at exact `expires_at` | Token no longer valid |
| Token revoked early | AS stops recognizing token; RS detects per check mechanism |
| Grant revoked while access token still unexpired | Effect per defined policy; test RS |
| Refresh token reused after rotation | AS applies reuse/family policy, does not issue unauthorized tokens |
| Concurrent refresh and revoke on same grant | No active token issued contrary to policy after revoke point |
| Introspection caller lacks permission to see token | No unauthorized metadata disclosed |
| Active token with wrong audience | RS denies |
| Active token lacking operation scope | RS denies |
| Active token where subject lacks permission on item | RS denies |
| Introspection HTTP 200 + `active: false` | RS denies |
| Introspection missing `active` or wrong type | RS denies |
| AS timeout, token never cached | RS does not grant access |
| AS timeout, valid/context-matching unexpired cache | Per policy, continue checking other conditions |
| AS timeout, expired cache | RS does not use stale cache |
| Token revoked right after active cache | Measure actual revocation lag window |
| Duplicate or lost cache invalidation events | Does not restore revoked token; bounded TTL fallback |
| Two ASes use same internal token identifier | Namespace/lookup does not mix issuers |
| User changes record permission while token stays active | RS applies new object authorization, denies if lacking permission |
| Multiple RS instances across multiple regions | Revocation state synchronized per committed SLA |

Tests need to measure **when the AS commits revocation**, **when the RS receives the new state**, and **when requests are actually denied**. Do not only unit-test the `active` condition while ignoring caches, races, and real call paths.

## 15. Design and operations checklist

1. **Define active by contract:** token state, expiration, which grant/client/session affects it, and AS policy.
2. **Distinguish stored state from derived state:** facts like `revoked_at` and `expires_at` must be evaluated at the right time.
3. **Issue opaque tokens securely:** unpredictable strings from CSPRNG, protect raw tokens and lookup digests.
4. **Authenticate introspection callers:** trusted AS URL, TLS, client authentication/mTLS, and metadata restrictions.
5. **Return `active` as exact JSON boolean:** do not omit the field, do not return strings `"true"`/`"false"`.
6. **Keep inactive responses minimal:** do not disclose existence or out-of-scope invalidity reasons.
7. **Separate AS errors from token state:** timeouts, 5xx, wrong credentials do not grant access.
8. **RS checks audience and scope:** do not use active conclusion in place of all policies.
9. **RS checks resource permissions:** owner, tenant, sharing relationships, and business state.
10. **Record revocation state consistently:** atomic commit, appropriate grant version/transaction under concurrent refresh/issue.
11. **Bound cache:** finite TTL not exceeding `exp`, proper issuer/caller context; invalidation when needed.
12. **Define fault tolerance:** timeouts, bounded retries, circuit breakers, fail closed, and appropriate HTTP errors.
13. **Monitor lifecycle:** active/inactive, introspection errors, cache hit/miss, latency, revocation lag, races, and incidents.
14. **Test end-to-end:** from revoke request and state update until every RS denies the token, including multiple replicas and outages.

**Conclusion:** The **active** state of an opaque access token is **a current evaluation result issued by an authoritative Authorization Server**, usually based on issuance, expiration, revocation, and grant policy. The Resource Server receives this result via introspection or an equivalent trusted mechanism; it may only accept the token for a request when `active === true` **and** audience, scope, time, sender-binding, and data permission conditions are all satisfied. Managing active securely simultaneously requires **state consistency at the AS, bounded caching, and failing closed at the RS**.

### Standard references for further study

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** tokens, authorization grants, and AS/RS roles.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer tokens, `invalid_token`, `insufficient_scope`, and HTTPS requirements.
- **RFC 7662 — OAuth 2.0 Token Introspection:** definition of `active`, metadata, and endpoint protection.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation requests and policies affecting related tokens.
- **RFC 7519 — JSON Web Token (JWT):** time, issuer, audience claims when comparing with opaque.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding access tokens to intended Resource Servers.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** validating JWT access tokens and audience.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current token/refresh token security practices.
