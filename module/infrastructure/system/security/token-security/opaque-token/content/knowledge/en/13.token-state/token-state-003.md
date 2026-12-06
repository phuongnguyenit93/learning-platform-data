# Revoked State

## 1. What does revoked mean in an opaque token system?

In OAuth 2.0, an **access token** is a credential that a client presents to a **Resource Server (RS)** to access an API. The **Authorization Server (AS)** issues the token and manages authorization policies. With the common **opaque reference token** model, the access token string is an unpredictable value; the AS maintains a record describing validity, scope, audience, expiration, and links to the grant or client.

A token in the **revoked** state is a token whose validity has been **revoked prior to or independently of its normal expiration time**, according to AS policy. From the moment the revocation takes effect at the state source, the token **must no longer be considered an active token by the AS**.

Example:

~~~text
Token A:
  subject      = user-42
  client       = shop-web
  audience     = https://api.example.com/orders
  scope        = orders.read
  issued_at    = 10:00
  expires_at   = 10:15

10:05: Quản trị viên thu hồi Token A vì phát hiện rò rỉ.
10:06: Token A chưa hết hạn nhưng đã bị revoked.
~~~

If the Orders API calls **introspection** after the AS has recorded the revocation and the state is read consistently, the AS must no longer confirm this token as active. Under RFC 7662, the appropriate response is:

~~~json
{"active": false}
~~~

**Note:** `revoked` is usually an **internal state or timestamp**, not a required field in the OAuth introspection response. The RS relies on the verification result and token acceptance conditions, rather than assuming the AS must return `"revoked": true`.

In the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, understanding the revoked state helps design secure opaque token authentication systems involving scope/audience, token expiration, manual or automatic revocation, introspection, caching, and infrastructure failures.

## 2. Distinguishing revoked, expired, inactive, and invalid

These terms are related but **not completely synonymous**.

| Term | Meaning | Example | Typical introspection result |
| --- | --- | --- | --- |
| **Active** | Token is currently accepted by the AS per policy and verification context | Issued token, not expired, not revoked | `active: true` when caller is permitted to receive the result |
| **Revoked** | AS has applied a decision to revoke the token or related grant | User logs out and policy revokes tokens | `active: false` |
| **Expired** | Token has passed its validity expiration | `now >= expires_at` | `active: false` |
| **Not yet active** | Token has not reached its validity start time if `nbf` constraint exists | Token has future `nbf` | `active: false` per validity policy |
| **Unknown/invalid** | AS does not recognize the token or token data is invalid | Random forged string | `active: false` |
| **Inactive** | General concept: AS **does not confirm active** for the caller | Expired, revoked, nonexistent, or state not disclosed | `active: false` |

**Revoked is one reason a token becomes inactive**, but not every inactive token has been revoked. In particular, the AS may return `active:false` when the caller is not permitted to know the token's state; the RS **cannot infer the revocation reason** from this Boolean alone.

A token may be **both revoked and expired** if the data model stores both a revocation flag and expiration. State diagrams typically simplify into terminal branches; that is a **logical model**, not requiring the AS to store a mutually exclusive enum.

### Logical lifecycle diagram

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp token hợp lệ
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đạt expires_at
    Active --> Disabled: Grant/client không còn được phép
    Revoked --> [*]
    Expired --> [*]
    Disabled --> [*]
~~~

Once a token is revoked, safe practice is **never reactivating the same bearer token**. If the user or client is granted permission again, the AS should issue a **new token** according to the current grant and policy instead of re-enabling the old token string that may have been exposed.

## 3. Revocation is an AS decision, not a client signal

A client cannot mark a token valid itself by sending:

~~~http
Authorization: Bearer <opaque-token>
X-Token-State: active
~~~

The `X-Token-State` header in the example is self-asserted data and **has no verification value**. Similarly, a client sending `status=revoked` to an API does not cause every state copy at the AS to update. **The AS must verify the authority of the revoking requester and record the change via a trusted mechanism.**

Sources of revocation decisions may include:

- User revoking access or logging out, **when the system defines logout as leading to token revocation**.
- Authorized client requesting revocation of an access token or refresh token.
- Administrator disabling a grant, session, or credential per procedure.
- AS detecting refresh token replay, leaked token, compromised client, or anomalous behavior.
- New security policy requiring invalidation of issued tokens.

**Logout does not implicitly mean access tokens are revoked in every OAuth 2.0 system.** Logging out, ending an Identity Provider session, canceling a grant, and revoking an access token are related operations with **different effective scopes**; they must be explicitly designed.

### Who is responsible at each step?

| Component | Responsibility |
| --- | --- |
| **Client** | Keep tokens safe; when needed, send revocation requests via a valid endpoint and stop using discarded tokens |
| **Authorization Server** | Authenticate caller, determine revocation scope, update state/token family, return consistent introspection per policy |
| **Token/Grant Store** | Ensure integrity, availability, and consistency of state records, expiration, and grant relationships |
| **Resource Server** | Verify tokens via introspection or valid cache, reject inactive tokens, and check scope/audience/data permissions |
| **Gateway/Cache** | Do not keep token/verification result copies longer than policy; enforce invalidation if present |

## 4. Revocation per RFC 7009: Token Revocation Endpoint

**RFC 7009 — OAuth 2.0 Token Revocation** defines how a client asks the AS to invalidate a token. This endpoint is a **specification-provided capability of the AS**, not allowing clients to write directly to the Token Store.

Example of a confidential client `shop-backend` wanting to revoke a token:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Key points:

1. **HTTPS/TLS** protects the token and credentials in transit; do not put tokens in query strings/URLs.
2. The AS authenticates the client when appropriate and verifies permission to request revocation of the token/grant. Public clients and confidential clients have different identification/authentication mechanisms.
3. `token` is the parameter containing the token to revoke. `token_type_hint` is an **optional hint** about token type, not proof of a valid token.
4. The AS locates the token, applies the revocation policy, and persists the change **before confirming completion per service commitment**.
5. Do not let callers misuse the endpoint to probe other clients' tokens, enumerate subjects, or perform unauthorized revocations.

### Success response and idempotency

According to RFC 7009, if the request is valid and the token is already revoked **or the token is already invalid**, the AS normally returns:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

An HTTP 200 result at the **revocation endpoint** is **not** a notice that the token previously existed or was active. Intentionally not distinguishing already-revoked tokens from nonexistent tokens helps reduce information leakage.

Desired-outcome **idempotency** can be expressed as:

~~~text
revoke(A)  -> 200
revoke(A)  -> 200   # A đã không còn hiệu lực
revoke(X)  -> 200   # X chưa từng tồn tại, nếu request/caller hợp lệ
~~~

This example does not apply to improperly authenticated requests or endpoint rule violations; those cases may still receive appropriate errors. **HTTP 200 does not mean every Resource Server has cleared its cache at the exact same moment.**

### Revocation endpoint and introspection endpoint do not return the same meaning

| Endpoint | Purpose | What can HTTP 200 mean? |
| --- | --- | --- |
| **`POST /revoke`** (RFC 7009) | Request token invalidation | Valid request processed, even if the token was previously invalid |
| **`POST /introspect`** (RFC 7662) | Query token state for an allowed caller | JSON response `active:true` **or** `active:false` |

Do not use HTTP status alone to decide whether a token is still usable. The RS must check the **Boolean `active`** along with token acceptance conditions.

## 5. Does revocation also revoke refresh tokens?

**Access tokens** and **refresh tokens** serve different functions:

- **Access tokens** are presented to the RS to call APIs, usually with short lifetimes.
- **Refresh tokens** are presented to the AS to obtain new access tokens, having their own lifecycle and protection level.

When revoking a token, the **impact scope** must be defined by the AS. For example:

| Event | Applicable revocation level | Should not assume |
| --- | --- | --- |
| Revoke an access token | Only that token, or the grant/related tokens per policy | Do not assume all refresh tokens of the same client are revoked |
| Revoke refresh token | Refresh token and, where supported/applicable, access tokens based on the same grant | Do not assume all other grants of the same user are deleted |
| Revoke grant/consent | All tokens belonging to the identified grant | Do not assume it affects all sessions/apps of the user |
| Detect refresh token reuse | Revoke token family/grant per anti-replay policy | Do not continue issuing new tokens to the replaying party |
| Lock confidential client | Prevent issuing new tokens; may revoke related tokens | Changing secret does not automatically make all old access tokens inactive |

RFC 7009 requires the Authorization Server to support revoking **refresh tokens** and **recommends supporting revoking access tokens**; when revoking a refresh token, an AS that supports access token revocation **should invalidate access tokens based on the same authorization grant** per specification conditions. In a specific product, the impact of revoking an access token on refresh tokens and other tokens must be **published by policy**.

### Refresh token rotation and token family

In many systems, the AS uses **refresh token rotation**: on each valid refresh, an old refresh token is replaced by a new token. If the old token is **reused** outside the valid window, the AS can detect replay and revoke the **token family** or grant to stop further issuance chains.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant AS as Authorization Server
    participant A as Kẻ giữ refresh token cũ
    C->>AS: Refresh token R1
    AS-->>C: Access token A2 + refresh token R2
    A->>AS: Dùng lại R1
    AS->>AS: Phát hiện reuse theo chính sách rotation
    AS->>AS: Đánh dấu token family/grant bị thu hồi
    AS-->>A: Từ chối refresh
    Note over C,AS: R2/A2 được xử lý theo chính sách thu hồi và khả năng phát hiện
~~~

This is an **illustrative scenario**, not every refresh token reuse is definitely an attack; distributed systems must be designed to avoid concurrent refreshes causing false alarms, while not creating an overly wide replay window.

## 6. How does the AS store the revoked state?

OAuth 2.0 does not require the AS to use a specific data schema. For opaque reference tokens, a Token Store can store:

~~~text
token_index = HMAC_SHA256(as_lookup_key, opaque_token)

TokenRecord {
    token_index
    client_id           = "shop-web"
    subject_id          = "user-42"
    grant_id            = "grant-42"
    granted_scopes      = ["orders.read"]
    audiences           = ["https://api.example.com/orders"]
    issued_at           = 10:00
    expires_at          = 10:15
    revoked_at          = null
    revocation_reason   = null
    version             = 7
}
~~~

When revoking at 10:05, the AS can perform an **atomic state update**:

~~~text
UPDATE TokenRecord
SET revoked_at = now,
    revocation_reason = "credential_exposure",
    version = version + 1
WHERE token_index = HMAC_SHA256(key, supplied_token)
  AND revoked_at IS NULL;
~~~

This is **SQL-like pseudocode**; syntax, schema, and token storage mechanisms vary by system. Using HMAC for the token index is a protection choice, not an RFC requirement. Keys must be protected, Token Store access restricted, and raw bearer tokens avoided in logs.

**Important invariants:**

1. Once a token is marked revoked, the introspection path **must not return `active:true` from the updated record**.
2. Repeated revocation must not reactivate the token.
3. Expired tokens or disabled grants/clients must also not be considered active.
4. Metadata `scope`, `aud`, or `sub` must not be returned to callers without permission to know them.
5. Revocation decisions must be durable per system commitment, even when AS instances restart.

### Delete record or mark state?

The AS can **delete the token** or **retain the record with `revoked_at`** for a period of time:

| Approach | Advantage | Risk/trade-off |
| --- | --- | --- |
| **Hard delete** | Introspection does not find the token, reduces long-term stored data | Harder to investigate state/grant relationships; must ensure token is not restored from replicas/backups |
| **Tombstone / revoked_at** | Easy to audit, prevents resurrection during replication, preserves state evidence | Increases data volume and requires retention/protection policies |
| **Grant-level revocation** | Invalidates a group of related tokens | Every verification path must check grant state; caches add lag |

There is no single best schema for all systems. What matters is that **every token verification path respects the revocation decision**, even while the token record physically remains.

## 7. How must introspection reflect the revoked state?

The Resource Server sends the opaque access token to the AS via the **trusted introspection endpoint**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

The AS authenticates and authorizes the querying RS, looks up token/grant state, and returns the result.

### Before revocation

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

### After revocation is applied at the source

~~~json
{"active": false}
~~~

**RFC 7662 only requires the `active` field in a successful introspection response**; `scope`, `aud`, `iss`, and `exp` are optional per standard. When the RS needs that metadata to enforce permissions, the AS and RS must **agree on an explicit contract**.

When `active:false`, the RS rejects the token, typically responding 401 per RFC 6750 if it is a request requiring a Bearer access token. The RS **must not accept `revoked_at` from the client** or try to decode the opaque string to judge whether the token was revoked.

A token with `active:true` **may still not be usable at the current RS** if `aud` is wrong or scope is insufficient. Validity state is **one condition among several** that determine access.

## 8. From AS recording revoked to RS stopping acceptance: revocation lag

**The most practical issue** is not only "Has the AS recorded revoked yet?" but **"How long can every RS still accept the token?"**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant CACHE as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request lúc 10:04:50 với token A
    RS->>AS: Introspect A
    AS-->>RS: active=true, exp=10:15
    RS->>CACHE: Cache active=true TTL 30 giây
    Note over AS: 10:05:00 AS thu hồi A
    C->>RS: Request lúc 10:05:10 với A
    RS->>CACHE: Tra kết quả còn hạn
    CACHE-->>RS: active=true trước thời điểm thu hồi
    RS-->>C: Có thể chấp nhận theo policy cache
    C->>RS: Request sau khi cache hết hạn
    RS->>AS: Introspect A
    AS-->>RS: active=false
    RS-->>C: Từ chối token
~~~

**Even if the AS changes state immediately at 10:05:00, the RS may not know immediately** if it still uses an unexpired `active:true` cache. This is the **revocation window**.

Illustrative example:

~~~text
10:04:50  RS cache active=true với TTL = 30 giây
10:05:00  AS thu hồi token
10:05:10  RS vẫn có thể dùng cache hợp lệ (tùy policy)
10:05:20  Cache hết hạn
10:05:21  RS introspect lại -> active=false
~~~

Actual revocation latency bounds depend on **TTL, replication lag, intermediate caches, in-flight request processing time, and invalidation mechanisms**. A "revoke within 5 seconds" SLA **is not met** if the RS is still allowed to cache results for 30 seconds without a reliable cache-deletion notification mechanism.

### Illustrative cache TTL formula

Suppose AS/RS agree on a maximum positive cache time of 20 seconds and a 2-second clock margin:

~~~text
if exp is present:
    ttl = max(0, min(
        20 seconds,
        exp - now - 2 seconds
    ))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

If the token has 9 seconds remaining until expiration, the TTL under this policy is at most **7 seconds**. These are illustrative parameters, **not a fixed requirement of RFC 7662**.

Cache **must never be used to extend validity past `exp`**, and expired cache must not be automatically kept when introspection fails.

## 9. Strategies to reduce revocation lag

There is no single always-optimal strategy. Choose based on risk, latency, and system capacity requirements.

| Strategy | How it works | Benefit | Trade-off |
| --- | --- | --- | --- |
| **Introspect every request** | RS queries AS on every verification needed | Detects new state quickly per AS consistency | High load, latency, and AS dependency |
| **Short cache TTL** | RS caches `active:true` result for a small period | Reduces requests to AS | Revocation is not instantaneous |
| **Event-driven invalidation** | AS emits revocation event to RS/gateway to purge cache | Shrinks old-token acceptance window | Must handle delayed, lost, duplicate, out-of-order events, and network errors |
| **Very short-lived tokens** | Limit `expires_in`/`exp` | Reduces useful time of leaked credentials | Increases refresh/issuance demand; does not replace urgent revocation |
| **Mark revoked by grant/family** | RS/AS checks grant or family state | Revokes multiple related tokens | Adds query/consistency and cache challenges |
| **Sender-constrained tokens** | Accept token only when caller proves key/certificate possession | Reduces benefit if token is copied | Requires mTLS/DPoP or suitable support at AS, client, and RS |

**Event invalidation must not be the sole source of trust** if a lost event could leave a revoked token active indefinitely at the RS. Combine finite cache TTL + best-effort invalidation, or an event-application acknowledgment mechanism designed for tight SLAs.

**Note on in-flight requests:** If a request was already accepted by the RS **before revocation**, the AS changing state mid-processing does not automatically stop a running transaction. For extremely sensitive operations such as payments, re-checking permissions/state near commit time or enforcing additional transaction policies may be required. Revocation cannot be expected to "undo an already completed API action".

## 10. Revocation in multi-region and multi-instance systems

A real AS may consist of multiple instances and multiple Token Store replicas.

~~~mermaid
flowchart LR
    REV[Revocation request] --> A1[AS region A]
    A1 --> PRIMARY[(Token Store primary)]
    PRIMARY -->|Replication| REPLICA[(Region B replica)]
    RS[Resource Server region B] --> A2[AS region B]
    A2 --> REPLICA
    A2 -->|Introspection result| RS
~~~

Suppose region A writes `revoked_at=10:05:00` to primary. Region B has not received the update due to **replication lag**. If introspection at B reads the stale replica, it may return `active:true` even though AS region A has confirmed revocation.

Design solutions may include:

- **Read state with appropriate consistency:** read from a source guaranteeing read-after-write or quorum/linearizable systems for sensitive decisions, if feasible.
- **Emit revocation and cache-invalidation events:** propagate state info to other regions, monitor lag, and handle lost/delayed events.
- **Fail-closed policy on insufficient freshness:** if an instance knows replica data lags beyond the allowed threshold, do not confirm the token active from stale data.
- **Monotonic versions/tombstones:** use timestamps, versions, or states to prevent stale replicas from "resurrecting" a token after revocation.
- **Latency limits/measurement:** define a revocation SLO *from when the request is confirmed* until RSes stop accepting per policy; run region-failure tests.

**Adding AS instances does not automatically solve state issues.** Write, read, cache, and replication paths must share the same consistency and expiration contract.

## 11. Avoiding race conditions between revoke, refresh, and introspection

Three operations may occur nearly simultaneously:

1. Client sends a refresh token requesting a new access token.
2. AS receives a request to revoke the grant.
3. RS queries introspection for an already-issued access token.

A weak implementation might do:

~~~text
T1: Refresh kiểm tra grant active = true
T2: Revoke đánh dấu grant revoked = true
T3: Refresh phát hành access token mới vì dùng kết quả kiểm tra cũ
T4: Introspection thấy token mới và không kiểm tra trạng thái grant
=> Token mới bị chấp nhận dù grant đã thu hồi
~~~

**Security requirement:** **checking grant → issuing token → writing state** operations need appropriate concurrency constraints (transactions, version checks, or equivalent mechanisms). Introspection must also check grant state or an agreed mechanism so tokens belonging to a revoked grant are not accepted.

Illustrative model with versioning:

~~~text
function refresh(grant_id, refresh_token):
    transaction:
        grant = read_grant_for_update(grant_id)
        require grant.status == ACTIVE
        require refresh_token_is_valid_and_bound_to_client(refresh_token)
        rotate_refresh_token_if_policy_requires()
        create_new_opaque_access_token(bound_to=grant_id)
    commit

function revoke_grant(grant_id):
    transaction:
        grant = read_grant_for_update(grant_id)
        if grant.status != REVOKED:
            grant.status = REVOKED
            grant.version += 1
            invalidate_tokens_and_refresh_family_by_policy(grant_id)
    commit
~~~

This is **pseudocode**; not every data store supports `SELECT FOR UPDATE` or multi-entity transactions. Choose guarantees suited to the technology: transactional writes, conditional updates/CAS, version checks, or serialization at the decision source.

However, proper concurrency on a single node **does not replace** solving replica lag, caching, and introspection paths across other regions.

## 12. Revoked does not replace scope, audience, and issuer checks

An **unrevoked** token is also not implicitly accepted at every Resource Server:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

The Payments API **must reject** this token because the audience is wrong, even though the AS returned `active:true`. The Orders API may check `orders.read` to allow calling a read endpoint, yet still must verify whether the subject is allowed to read **that specific order**.

| Check at the RS | If it fails |
| --- | --- |
| Token is active per AS or valid cache | Do not create successful authentication |
| Trusted issuer/introspection source | Reject token or handle verification-source error |
| Audience matches current RS | Reject token |
| Expiration and sender constraint if any | Reject token |
| Scope sufficient for endpoint | Deny operation, usually HTTP 403 |
| Business permission on data object | Deny per API policy |

In RFC 7662, `aud` and `iss` are **standard-optional fields**; if needed for RS policy, AS–RS must explicitly specify them as **mandatory by integration contract**, or have equivalent validated audience/issuer binding guarantees.

Changing scope or audience while a token is alive may require **issuing a new token** and revoking the old token per policy. Do not silently expand the scope of an already-issued access token just because the AS can edit a state record.

## 13. Introspection errors and the fail-closed rule

If the AS or network fails, the RS may not know whether a token has been revoked. **Not knowing** is not synonymous with **still valid**.

| Situation | Meaning | RS handling |
| --- | --- | --- |
| Introspection HTTP 200 and `active:true`, valid metadata | Token accepted by AS per policy | Continue scope/audience/business permissions |
| Introspection HTTP 200 and `active:false` | Token inactive/state not disclosed | Deny, usually HTTP 401 |
| AS returns 401 because RS uses wrong introspection credentials | RS caller authentication error with AS | Do not treat token valid; log config/infra error |
| Introspection HTTP 5xx, TLS error, or timeout | No fresh verification decision | Do not grant access if no valid cache |
| AS temporarily errors, RS has unexpired `active:true` cache | Previously trusted result exists | May use per TTL policy and expiration check |
| AS errors, cache TTL expired or wrong issuer/RS context | No valid result remaining | **Fail closed**, optionally HTTP 503 |
| AS returns mistyped JSON or missing `active` | Invalid response | Do not create authentication |

**Fail closed** does not force every infrastructure failure to be represented as 401 `invalid_token`. **503 Service Unavailable** can be used when unable to verify due to AS failure to distinguish from a genuinely rejected token; error code mapping should follow the API framework/operational contract.

### Retry, circuit breaker, and timeout

- Set bounded timeouts and short retries for transient errors; do not send infinite retries that further overload the AS.
- Use a circuit breaker to protect RS and AS, but **do not turn an open circuit breaker into a decision to allow access**.
- Use connection pooling, HA, health checks, and Token Store monitoring.
- Separate `active:false` metrics from timeouts/5xx so security events are not conflated with infrastructure outages.
- Do not cache introspection auth errors or timeouts as `active:false`; negative caching applies only to trusted negative results per policy.

## 14. Resource Server checking revoked state in an application

In Spring Security, a Resource Server can be configured to receive opaque access tokens and call introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
~~~

This is an illustrative configuration for an AS supporting Basic-style RS authentication. If the AS requires mTLS or another method, an appropriate introspector/HTTP client must be configured. Credentials must be stored in backend/secret managers, not embedded in browsers or repositories.

An endpoint configuration:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Spring Security typically uses `OpaqueTokenIntrospector` to obtain the principal from the AS, build an Authentication, and map scopes to authorities prefixed with `SCOPE_`. **A revoked token must be rejected via `active:false` when introspection is performed.** If the application adds custom introspection caching, it must ensure stale data past TTL is not used.

Note: The scope configuration above **does not guarantee all audience/issuer or order-ownership checks are performed**. Additional validation per the AS–RS contract and business permission checks are needed. Never write logic like "if introspection times out, create an Authentication with all previously seen scopes".

### Example error handling and policy-based caching

~~~text
function verify_opaque_token_for_orders(token):
    cached = fresh_cache_entry(
        issuer=TRUSTED_ISSUER,
        audience=ORDERS_AUDIENCE,
        rs_id="orders-rs",
        token_fingerprint=HMAC_SHA256(local_key, token)
    )

    if cached is valid and within exp and policy_ttl:
        result = cached.metadata
    else:
        result = introspect_via_trusted_as(token)
        if result is timeout_or_5xx_or_untrusted:
            return VERIFICATION_UNAVAILABLE  # fail closed

    if result.active is not true:
        return INVALID_TOKEN
    if issuer_audience_exp_or_sender_binding_invalid(result):
        return INVALID_TOKEN

    return AUTHENTICATED_WITH_GRANTED_SCOPES
~~~

The above is **pseudocode**. Cache keys must distinguish issuer, RS, and audience when introspection results can depend on the caller. TTL and invalidation must suffice to meet the published revocation latency target.

## 15. Differences when revoking a JWT access token

Both opaque reference tokens and JWT access tokens can be revoked, but **how the RS learns about the revocation differs**:

| Aspect | Opaque reference access token | Signed JWT access token |
| --- | --- | --- |
| Metadata inside string | RS usually cannot read it directly | RS reads claims after verifying signature and policy |
| State check at request time | Usually introspection/state lookup at AS or valid cache | Usually offline verification of signature, `iss`, `aud`, `exp` |
| Early revocation | AS updates state; RS sees via introspection/cache path | JWT signature can remain valid after revocation; offline RS needs another mechanism to know |
| Revocation lag | Cache TTL, replication, and AS verification path | Token TTL or additional blocklist/introspection/revocation-state mechanism |
| Operational dependency | AS/Token Store and network | Verification keys and revocation distribution mechanism if needed |

Do not assume a JWT "knows" on its own that it was revoked. If the RS only checks signature and `exp`, marking a JWT revoked in the AS database **does not invalidate the signature**. To revoke before `exp`, the system needs solutions such as a blocklist, token version/grant state, introspection, revocation events, or very short lifetimes per security requirements.

On the other hand, with opaque tokens, simply having central state at the AS **does not guarantee the RS knows instantaneously** if caching/replication has latency.

## 16. Privacy and protecting revocation information

Both the revocation endpoint and introspection handle sensitive information:

- **Do not log raw access tokens or refresh tokens.** With Bearer tokens, a leaked string can be reused while still valid.
- Do not let unauthorized callers view `sub`, `scope`, `aud`, or revocation reasons; mitigate **token enumeration**.
- If revocation events must be correlated with API requests, use securely designed event IDs or fingerprints, such as a purpose-specific HMAC, and limit retention time.
- Protect `revocation_reason` and audit logs as they can reveal security incidents, account status, or internal procedures.
- The AS must authenticate/authorize revocation and introspection callers, apply rate limiting, TLS, access control, and anomaly monitoring.
- Clean up expired token data per data retention policies; tombstones may need to live long enough to prevent "resurrecting" tokens during replication or recovery.

Revoked is a **security** state, and logs about revocation are also **data that must be protected**.

## 17. Case study: an exposed Orders token

Suppose:

- Client `shop-web` holds opaque token `T1`, scope `orders.read`, audience Orders API, expiring in 15 minutes.
- AS issued the token at **10:00:00**.
- Orders API caches introspection with a maximum TTL of **20 seconds**.
- Security team detects credential exposure at **10:04:58**, decides to revoke at **10:05:00**.

### Phase 1 — Token active

At 10:04:50, Orders API introspects `T1`, receives `active:true`, and caches until 10:05:10 assuming exact 20-second TTL.

### Phase 2 — AS revokes

AS confirms the revocation request after writing record `revoked_at=10:05:00`. New introspection through a consistent state source must reflect `active:false`.

### Phase 3 — RS holds unexpired cache

If Orders API receives a request at 10:05:05 and the cache has not expired yet, the RS **may** use the old result per policy. This does not mean AS revocation failed; it demonstrates the system has a **revocation lag window** that must be factored into the SLA.

### Phase 4 — Cache expires

After 10:05:10, the RS must not use the stale cache. It re-introspects and receives `active:false`, denying the token. If the AS fails and there is no unexpired cache, the RS **fails closed**.

### Design lesson

A requirement that "logout/revocation takes effect system-wide within 5 seconds" demands **shorter TTL, reliable invalidation, or stronger consistency solutions**. You cannot prove an SLA from the Token Store flipping a `revoked_at` flag while ignoring how long the RS still accepts it.

If `T1` was exposed, revocation also **does not undo data the attacker already retrieved before 10:05:00**. The system must have investigation, audit, and appropriate incident response measures.

## 18. Revoked state test matrix

| Scenario | Condition | Expected result |
| --- | --- | --- |
| Newly issued valid token | Unexpired, unrevoked, matching context | Introspection can return `active:true` |
| Revoke valid access token | Caller permitted to revoke | AS records state, new introspection returns `active:false` |
| Revoke token a second time | Token already inactive | Valid request still handled idempotently, typically HTTP 200 |
| Revoke random nonexistent token | Valid caller | Does not disclose whether token exists; typically HTTP 200 |
| Revoke when caller unauthenticated | Missing/wrong credentials per contract | AS denies, does not permit arbitrary revocation |
| Revoke another client's token | Caller not permitted per policy | Disallows unauthorized revocation or metadata leakage |
| Token expired before revoke | `now >= exp` | `active:false`, not confused with unexpired token |
| Token revoked before exp | `revoked_at` set, `exp` in future | `active:false` on consistent state path |
| Inactive token sent with right audience/scope | `active:false` | RS denies, usually 401 |
| Active token with wrong audience | `active:true`, wrong `aud` | RS denies for wrong audience |
| Active token lacking required scope | `active:true`, insufficient permissions | RS denies operation, usually 403 |
| Revoke refresh token under policy revoking entire grant | Related access tokens exist | Related access tokens invalidated per policy |
| Refresh and revoke occur concurrently | Race between grant check and state write | Does not issue active tokens from revoked grant |
| Reuse old refresh token after rotation | Replay signal | AS enforces detection and revokes token family/grant |
| AS revokes in region A, region B reads stale replica | Replication lag exists | Measure lag and meet consistency commitment; do not resurrect token |
| RS holds `active:true` cache with remaining TTL | Token newly revoked | Accepted at most within published TTL/SLO window |
| RS cache TTL expires, AS still failing | No fresh valid data | Fail closed, do not extend cache |
| Introspection HTTP 200 with `active:false` | Trusted negative result | Do not create successful Authentication |
| Introspection HTTP 401 due to wrong RS credentials | RS authentication error | Do not allow token, report config/infra error |
| Introspection HTTP 5xx or timeout | Unable to verify | Fail closed or use unexpired cache per policy |
| Orders API cache read by Payments API | Different audience/RS | Must not be reused cross-context |
| Revoke completes while request in flight | Request accepted before revoke | Test re-checking at commit time if business requires |
| Client secret rotated | Old tokens not necessarily revoked | Handle token/grant revocation policy separately |
| Unable to durably write revoked change | Token Store write fails | AS does not falsely report completion; records infra error |

**Highest-priority tests:** revoke before `exp`, verify `active:false`, valid/expired cache, concurrent refresh requests, replication lag, token families, and AS outages. These scenarios distinguish an implementation that **has a revocation endpoint** from a system that **genuinely enforces revocation within the committed time window**.

## 19. Production deployment checklist

1. **Define revoked:** Are revocation state, token/grant scope, and comparison with expiration described?
2. **Revocation endpoint:** Does it support RFC 7009 appropriately, authenticate/authorize callers, and prevent token enumeration?
3. **Idempotent results:** Are already-revoked or nonexistent tokens handled without leaking information?
4. **Token Store:** Are state updates durable, atomic, and free from resurrection after retries/replication?
5. **Refresh token family:** Are access/refresh/grant revocation and rotation/reuse policies distinguished?
6. **Introspection:** Do revoked tokens return `active:false` per RFC 7662; does the RS genuinely read Boolean?
7. **Issuer/audience/scope:** Does the RS check valid source, valid API, valid permissions, and data permissions beyond token state?
8. **Cache:** Are TTLs bounded by `exp`/policy, partitioned by issuer/RS/audience, and never used past expiration when AS errors?
9. **Revocation SLO:** Is the time from confirmed revocation decision until all RSes stop accepting measured?
10. **HA/replication:** Are replication lag, consistency, and cross-region token resurrection scenarios controlled?
11. **Concurrency:** Are races prevented between refresh, revoke, token issuance, and introspection?
12. **Fail closed:** Are introspection timeouts, 5xx, TLS errors, or wrong RS credentials prevented from turning into access grants?
13. **Audit and privacy:** Are events logged sufficiently for investigation without recording raw tokens, secrets, or unnecessary metadata?
14. **Testing:** Are idempotency, revocation right before expiry, cache staleness, in-flight requests, token families, and region outages tested?

**Conclusion:** *Revoked* is the decision to **invalidate a token or grant at the source of truth**, while RFC 7662 provides how the RS observes state via `active:false`. With opaque tokens, centralized state makes early revocation easier to manage than purely offline JWT verification, but **it does not automatically guarantee instant effect**. Caching, replication, concurrency, expiration, and introspection failures determine **when the RS actually stops accepting the token**. Safe design must measure and bound this window while continuing to verify scope, audience, and business permissions.

## Standard reference documents

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens, returning results, and protecting the endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state, metadata, and how Resource Servers verify.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, clients, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and handling `invalid_token`/`insufficient_scope` errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping access tokens to target Resource Servers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining at the application layer.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security, preventing refresh token replay, and mitigating exposed token damage.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): applying introspection and authentication mapping.
