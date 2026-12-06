# Revocation Propagation

## 1. What is revocation propagation and why does it matter?

In OAuth 2.0, **revocation** is the action of making a token no longer permitted for use before the token's normal expiration ends. **Revocation propagation** is the process of delivering that invalidation decision from the **Authorization Server (AS)** to **every component that may currently be accepting the token**, especially **Resource Servers (RS)**, API gateways, introspection caches, different replicas, and deployment regions.

A token marked `revoked` at the AS **does not mean** all RSs will immediately reject the token within the same millisecond. If an RS recently cached an `active: true` introspection result, the RS may continue accepting the token for the period permitted by its cache policy, unless there is a faster cache invalidation mechanism.

Example:

~~~text
10:00:00  Orders API introspect token T1 -> active=true.
          Cache kết quả trong 30 giây, đến 10:00:30.

10:00:05  Chủ tài khoản yêu cầu AS thu hồi T1.
          AS ghi revoked=true và xác nhận yêu cầu.

10:00:06  AS introspection mới trả active=false cho T1.
          Nhưng Orders API vẫn có cache active=true trước đó.

10:00:30  Cache Orders hết TTL; introspection lại -> active=false.
          Orders API từ chối T1.
~~~

In this case, **the AS completes revocation at 10:00:05, yet the RS may stop accepting at 10:00:30**. The observed delay can be around **25 seconds**. This is *revocation propagation delay*, not *access token lifetime*.

**Security goal:** clearly define where the token must stop being accepted, after how long, via which mechanism, and how the system must behave when caches or infrastructure fail to receive revocation info.

This lesson belongs to the **Revocation** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is revocation propagation in OAuth 2.0 **opaque access token** systems, connecting with RFC 7009, token introspection per RFC 7662, scope, audience, expiration, caching, data consistency, and fault tolerance.

### 1.1. Three questions that must be separated

| Question | Scope | Meaning |
| --- | --- | --- |
| **Was the revoke request received?** | Client → AS | Endpoint processed the request, authenticated the caller, and returned a response per contract |
| **Did the AS mark the token inactive?** | AS / Token Store | Authoritative state source no longer considers the token active |
| **Have all token-accepting places stopped accepting?** | RS, gateway, cache, region | The new decision is reflected in the actual request-handling path |

These three conditions do not necessarily happen simultaneously. Do not treat HTTP 200 from the revocation endpoint as proof that **all in-flight requests were stopped**, or that **all positive caches were cleared**.

## 2. Components participating in revocation propagation

A real-world system may include:

- **OAuth client:** application holding access tokens; may request revoking tokens it is authorized to manage.
- **Resource Owner:** user who may request logout, withdraw access, or report a leaked token via a feature supported by the AS.
- **Authorization Server:** decides and writes revocation state, manages grants, clients, token families, and the introspection endpoint.
- **Token Store:** token state source; may be distributed across primary/replica databases or cache systems.
- **Introspection endpoint:** returns `active` and metadata to authenticated and authorized RS callers.
- **Resource Server:** verifies tokens by audience/scope, may cache positive introspection results.
- **API gateway / auth proxy:** sometimes verifies tokens on behalf of RSs or holds its own verification cache.
- **Message broker / event bus:** may broadcast revocation notices to RSs/caches if the system implements push invalidation.
- **Monitoring / audit:** measures time from revoke event until components stop accepting the token; not an authorization source.

~~~mermaid
flowchart LR
    C[OAuth Client / Resource Owner] -->|Revocation request| AS[Authorization Server]
    AS -->|Commit trạng thái| ST[(Token Store)]
    ST -->|State read| I[Introspection endpoint]
    RS1[Orders RS-A] -->|Introspection| I
    RS2[Orders RS-B] -->|Introspection| I
    RS3[Payments RS] -->|Introspection| I
    AS -->|Revocation event nếu hỗ trợ| EB[(Event bus)]
    EB -->|Invalidate| CA[(RS-A cache)]
    EB -->|Invalidate| CB[(RS-B cache)]
    CA --> RS1
    CB --> RS2
~~~

The diagram is an **illustrative architecture**, not requiring every system to have an event bus. In a simple model, **fresh introspection on every request** may suffice to reflect revocation state, provided the AS/Token Store is consistent and sufficiently available.

### 2.1. Revoking one token does not always revoke every token

A user grant can spawn multiple access tokens and refresh tokens. Policy must clearly define:

- Does revoking **one access token** invalidate other tokens of the same grant?
- Does revoking a **refresh token** pull along already issued access tokens?
- Revoking an **entire grant**, **client session**, or **token family** invalidates which credentials?
- When a user "logs out of all devices," is access previously granted to third-party apps revoked by the same action?

According to **RFC 7009**, the AS may revoke related tokens per policy, and the refresh/access token revocation relationship must be clarified. **Do not assume revoking one token always revokes all tokens or all login sessions.**

## 3. RFC 7009: how do clients request token revocation?

**RFC 7009 — OAuth 2.0 Token Revocation** defines a **revocation endpoint** at the AS. The client sends the token to be revoked, typically via POST with a form-encoded body and client authentication if required by the AS.

Example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Here:

- `token` is a required parameter containing the token value to be revoked.
- `token_type_hint` is only an **optional hint** (e.g., `access_token` or `refresh_token`), does not prove the token is valid, and must not substitute for state lookup.
- The AS must **authenticate the client appropriately** and ensure the caller is permitted to revoke the token per policy; never let an arbitrary caller revoke another client's tokens.
- The revocation endpoint requires **HTTPS/TLS**; the token itself is a sensitive credential and must never be recorded in logs, URLs, or returned errors.

### 3.1. HTTP 200 does not confirm that the token ever existed

An important security property of RFC 7009: **the AS returns HTTP 200 when the token was successfully revoked or when the submitted token value is invalid/no longer recognized**, for a valid caller/request. This avoids turning the endpoint into a tool to probe whether a token exists.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
~~~

The response above is illustrative only; RFC 7009 does not require a JSON payload like `{"revoked":true}`. The client must not infer from HTTP 200 that the token was ever valid, all refresh tokens were revoked, or all RSs cleared their caches.

Caller authentication errors or invalid requests are handled **separately**; do not turn every client authentication failure into HTTP 200. When a token type is unsupported, the spec provides the `unsupported_token_type` error code. If the AS is unavailable, the client must distinguish infrastructure errors from successful revocation responses.

### 3.2. Idempotency of the revoke operation

From an API perspective, calling revoke multiple times with an already revoked token should not make the token active again:

~~~text
revoke(T1)  -> T1 inactive
revoke(T1)  -> T1 vẫn inactive
revoke(T1)  -> T1 vẫn inactive
~~~

The system can execute an **idempotent state transition** from active to revoked. Returning HTTP 200 for invalid/already revoked tokens supports this behavior. However, endpoint idempotency **does not solve** an AS replica or RS cache still observing stale state.

### 3.3. Ordering of effectiveness and revoke response

A production design should treat **durable state commit** as a prerequisite before confirming operation success per internal contract. Do not return "revoked" in a UI if the request was only pushed into a queue without a guaranteed commitment.

If the system chooses asynchronous processing, separate **"request accepted"** from **"effective"** in the internal contract. Do not alter RFC 7009 semantics or promise instant revocation when replication and caches still need updating in reality.

## 4. Token Store and authoritative revocation state

With opaque reference access tokens, the AS typically stores an **unpredictable handle** and corresponding state metadata.

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    token_id: "tok-9c4f",         # định danh nội bộ, không phải Bearer token
    issuer: "https://auth.example.com",
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-105",
    scopes: ["orders.read", "orders.write"],
    audiences: ["https://api.example.com/orders"],
    issued_at: 1893455100,
    expires_at: 1893456000,
    revoked_at: null,
    state_version: 8
}
~~~

This is **illustrative pseudocode/schema**, not an OAuth-mandated format. `token_id` is an internal ID used for state management or cache invalidation notices; it must never become a guessable Bearer credential.

When revoking:

~~~text
transaction:
    row = find_authorized_token_to_revoke(client, token)
    if row exists and row.revoked_at is null:
        row.revoked_at = authoritative_server_now()
        row.state_version += 1
        persist(row)
        append_revocation_outbox_event(row.token_id, row.state_version)
commit
~~~

If no token within the authorized scope is found, the AS follows policy and returns the appropriate protocol response without **exposing another party's tokens**. The `outbox_event` part is an architectural choice when implementing push, not an RFC 7009 field.

### 4.1. Invariant: revoked state must not resurrect

Key invariants:

1. A revoked token **must not return to active** due to retries, replication lag, or out-of-order events.
2. Fresh introspection based on the authoritative state source must return `active:false` for revoked tokens.
3. Never overwrite `revoked_at` back to null when stale data replicas synchronize.
4. Expired tokens must not gain new validity from cache extensions or local clock adjustments.
5. Revocation may span a grant/family wider than a single token ID; define clearly during design.

With distributed databases, monotonically increasing state versions (*monotonic version*) or immutable state transition encodings can help prevent stale state from overwriting newer state. However, **versions are only useful if every reader/writer genuinely enforces comparison rules and the data source carries corresponding consistency guarantees**.

### 4.2. When cleaning up the Token Store

Do not immediately delete every revoked record if deletion causes:

- Stale AS replicas to still see the token as active and answer wrongly.
- The system to lose **tombstones** needed to stop old records from "coming back to life."
- Event/invalidation pipelines to lose routing metadata by token/grant.
- Security audits to lose data before the retention deadline.

Retention of revoked/tombstone records should at least suffice to prevent tokens within their lifetime window from being re-accepted per **threat model, TTL, replication, and recovery policy**. RFC 7009 imposes no single fixed retention across all architectures.

## 5. RFC 7662: when does the Resource Server see a token is revoked?

**Token Introspection** per RFC 7662 lets the RS verify opaque tokens with the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS may return when the token is active:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

After the token is revoked and that state is visible to introspection:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 from introspection is not proof that the token is still valid.** The RS must accurately read `active` as a Boolean; `"active": "false"` or missing `active` is not a valid response to grant authorization.

Per RFC 7662, `active` is a required field of a successful introspection response; other metadata such as `scope`, `aud`, `iss`, `exp` are optional per standard yet may be mandatory in the **AS–RS contract**. If the RS requires an audience, it needs a reliable `aud` or an introspection policy bound to a verified RS caller identity.

### 5.1. Introspection is a point-in-time state check

An `active:true` response means the AS **considers the token active at evaluation time**, not guaranteeing the state remains true at every subsequent moment.

~~~mermaid
sequenceDiagram
    autonumber
    participant RS as Orders RS
    participant AS as AS Introspection
    participant ST as Token Store
    participant C as Client
    RS->>AS: Introspect T1
    AS->>ST: Read token state
    ST-->>AS: active
    AS-->>RS: active=true
    C->>AS: Revoke T1
    AS->>ST: Commit revoked_at
    ST-->>AS: committed
    AS-->>C: HTTP 200
    Note over RS,AS: RS đã nhận một kết quả active cũ
    RS->>AS: Introspect lại T1 sau TTL/cache invalidation
    AS->>ST: Read state revoked
    ST-->>AS: revoked
    AS-->>RS: active=false
~~~

If the RS **does not cache** and the AS/Token Store guarantees consistent reads, new requests arriving after commit can observe the new state right on the next introspection call. Yet that does not automatically resolve **in-flight requests**, **replica lag**, or **caches** at other hops.

### 5.2. The AS must protect the introspection endpoint

Attempting to introspect a found token must not become an account enumeration channel or credential state observer. The AS needs to:

- Authenticate and **authorize RS callers** permitted to query tokens.
- Restrict metadata by caller and audience when needed.
- Protect TLS and introspection credentials.
- Rate limit, audit, and handle errors without exposing raw tokens.
- Never return sensitive metadata alongside `active:false` just for debugging.

For callers not permitted to view a token, the AS may use non-disclosing responses per policy; the RS must adhere strictly to the contract and never skip audience/scope checks.

## 6. Propagation paths from AS to multiple RSs: three foundational mechanisms

Three mechanisms are commonly combined:

1. **Synchronous verification:** every request calls introspection at the AS/trusted state source.
2. **Polling / cache TTL:** RS temporarily retains `active:true` results within a bounded TTL, then re-verifies.
3. **Push invalidation:** AS or state service emits revocation events so RSs/gateways proactively delete caches or mark tokens invalid.

| Mechanism | Lag to observe revoke | Advantage | Trade-off |
| --- | --- | --- | --- |
| Introspection every request, no positive cache | Depends on state visibility and network | Fast revocation if AS is consistent | Higher latency, AS load, availability dependency |
| Short-TTL positive cache | Can lag up to full TTL plus state lag | Significantly reduces load | Creates window accepting revoked tokens |
| Push event invalidation | Can be fast per delivery/processing | Shrinks stale window while keeping cache | Needs broker, event ordering, retries, auth, lost-event handling |
| Push + TTL fallback | Usually fast via push; TTL acts as backstop | Balances latency/load/revocation | More complex; must measure both push path and TTL |
| Centralized state denylist | Can query revoke quickly | Easily reflects blocking state | If every request still hits network, depends on availability; denylist needs TTL/HA |

**No mechanism automatically creates an "instant revocation" guarantee under all distributed conditions.** Products must explicitly state latency targets and system guarantees.

### 6.1. Per-request verification

In a cacheless model:

~~~text
request -> RS -> AS introspection -> token state
                     |
                     +-- active=false -> RS từ chối
                     +-- active=true  -> RS kiểm tra aud/scope/ACL
~~~

Advantage: newly revoked tokens can be detected as soon as the AS sees the commit. Drawback: RS increases AS call volume; an AS failure leaves all requests without verification proof.

**Never fail open:** if the AS times out/returns HTTP 5xx and the RS has no sufficiently trusted cached result, the RS must not treat the token as valid.

### 6.2. Polling via cache TTL

The RS stores `active:true` for at most `TTL_positive`. Once TTL expires, the next request must introspect.

~~~text
RS cache miss:
  introspect -> active=true -> cache 15 seconds

RS cache hit còn TTL:
  sử dụng metadata đã xác minh, tiếp tục ACL

RS cache expired:
  introspect lại; không dùng kết quả cũ
~~~

This is a practical way to reduce load, yet propagation speed depends on TTL, replica lag, and consistency boundaries. Cache TTL must **never exceed token expiration `exp`** or approved policy.

### 6.3. Push invalidation via events

A message broker can distribute `TOKEN_REVOKED` events to RSs caching tokens.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Security Admin
    participant AS as Authorization Server
    participant DB as Token Store + Outbox
    participant EV as Event Bus
    participant A as Orders RS-A
    participant B as Orders RS-B
    C->>AS: POST /revoke token T1
    AS->>DB: Transaction: revoked + outbox event
    DB-->>AS: Commit OK
    AS-->>C: 200 (theo RFC 7009)
    DB->>EV: Publish committed TOKEN_REVOKED
    EV-->>A: token_id, issuer, version
    EV-->>B: token_id, issuer, version
    A->>A: Remove cached positive decision; mark tombstone if configured
    B->>B: Remove cached positive decision; mark tombstone if configured
    Note over A,B: Request sau đó introspect lại hoặc áp dụng deny state
~~~

Push events should contain only **necessary technical identifiers**, never broadcasting raw Bearer tokens to all subscribers. The outbox flow in the diagram reduces the chance the AS commits a revocation and loses the event if the process crashes. It **does not by itself guarantee exactly-once delivery**; consumers must remain idempotent and protect ordering.

## 7. Revocation propagation latency and SLOs

To design and verify, measure from an **authoritative revocation milestone** (e.g., state-transition transaction committed) to the **last moment an RS in the protected scope can still accept the token per policy**.

One component breakdown:

| Component | Symbol | Source |
| --- | --- | --- |
| Commit/visibility of revoked state to all introspection readers | `D_state` | Database replication, region lag, AS indexes/caches |
| Positive cache at RS/gateway | `T_cache` | Configured TTL and last RS cache time |
| Event publish/delivery/processing if push exists | `D_event` | Broker lag, retries, subscriber delay |
| Clock uncertainty and safety margin | `D_clock` | Drift, measurement delay, timestamp interpretation |
| Requests already accepted and running | `D_inflight` | Execution time, transactions, revalidation policy |

**TTL path without push:** under assumptions that the AS does not return stale active after `D_state` finishes, the RS enforces a hard TTL, and never caches past expiry, a **conservative estimate** for latency accepting new requests is:

\[
D_{\text{visibility}} \lesssim D_{\text{state}} + T_{\text{cache}} + D_{\text{clock}}
\]

The expression above is a **design budget model**, not an inequality guaranteed by an RFC. If the AS continues serving stale responses indefinitely, caches extend on error, or hidden gateway caches exist, this bound **no longer holds**.

With **push + TTL fallback**, assuming events are delivered and processed successfully, the push path can drop latency to around `D_event`; in lost-event cases, the **hard TTL** must bound re-verification. Also test cases where AS data remains inconsistent at the moment the RS re-introspects.

### 7.1. 30-second budget example

Suppose:

~~~text
SLO: 99,9% token bị thu hồi phải ngừng được chấp nhận
     cho request MỚI tại mọi Orders RS trong vòng 30 giây.

D_state upper budget   = 4 seconds
T_cache upper bound    = 20 seconds
D_clock safety budget  = 2 seconds
Other bounded overhead = 2 seconds

Budget tổng            = 28 seconds
~~~

This is an **illustrative model**, not a universal OAuth 2.0 guarantee. A `99.9%` level must be measured with real events and worst-case path analysis; it cannot be asserted merely because configured values add up to less than 30.

### 7.2. What lies outside the "stop accepting new requests" SLO?

A request may be **authenticated by the RS prior to revocation** and continue running:

~~~text
10:00:00  PATCH /orders/123 được xác thực.
10:00:01  AS revoke token.
10:00:03  RS commit thay đổi.
~~~

Revocation does not by default **abort running transactions, roll back side effects, or delete already returned data**. For sensitive actions, you can add **pre-commit revalidation**, cancellation, or grant-state checks inside the transaction; this is **additional business policy**, not automatically imposed by RFC 7009.

When publishing SLOs, clearly separate:

- **Stopping acceptance of new authentication** at each RS.
- **Stopping execution of new requests** after authentication is blocked.
- **Handling in-flight requests** and side effects that already occurred.

### 7.3. Measure rather than guessing from TTL

Monitoring should measure at minimum:

- Time from `revoked_state_committed` until AS introspection returns `active:false` in every region.
- Time for outbox events to be published, delivered, and processed if present.
- Timestamps of each RS cache hit/miss/invalidation and revalidation result.
- Timestamp of the last new request still accepted with a revoked token in controlled tests.

Never use raw tokens as metric labels. When correlating data to measure latency, use **internal opaque token IDs or protected correlation IDs** with appropriate retention.

## 8. Designing positive introspection caches without extending revoked tokens

A positive cache lets the RS avoid calling introspection on every request. Yet every `active:true` entry creates a **time-bounded verification decision**, not a permanent license.

### 8.1. TTL capped by token expiration

Suppose policy for the Orders API:

~~~text
max_positive_ttl = 15 seconds
clock_safety_margin = 2 seconds
~~~

If introspection returns `exp` with **9 seconds** remaining before expiration:

~~~text
ttl = max(0, min(
    max_positive_ttl,
    exp - now_utc_seconds - clock_safety_margin
))

ttl = max(0, min(15, 9 - 2)) = 7 seconds
~~~

**The RS may cache for at most 7 seconds** in the example. Never cache the full 15 seconds and accidentally accept the token past `exp`.

An implementation principle:

\[
TTL_{\text{positive}}=\max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

Where `δ` is a safety margin designed for clock uncertainty and performance. **The formula is only safe when server clocks are well managed**; if the RS runs 40 seconds slow while the margin is only 2 seconds, the cache can still keep tokens past actual expiry.

Per RFC 7662, `exp` is **optional** metadata. If the AS does not return `exp`, the RS must have an **explicit TTL contract** or decide not to cache. Never assume an opaque token has 24 hours remaining.

### 8.2. Cache keys must include verified context

Never cache globally solely by `token` when multiple issuers, audiences, tenants, or introspection callers exist:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_identity,
    expected_resource_audience,
    HMAC_SHA256(local_cache_key, raw_bearer_token)
)

cache_value = (
    validated_active_metadata,
    expiry_deadline,
    policy_version
)
~~~

**An HMAC key** is one option to protect cached token references; not a mandatory RFC algorithm. Never place raw Bearer tokens in logs or metrics as cache keys. Protect HMAC keys, cached metadata, cache management paths, and memory dump contents.

If the AS applies **audience-aware introspection by RS caller**, the exact same token may return `active:true` for Orders yet `active:false` for Payments. **Orders results cannot be transferred to Payments** merely because the token text matches.

### 8.3. Wall-clock and monotonic deadlines

An RS can use:

~~~text
now_wall = synchronized_unix_seconds()
now_mono = monotonic_now()

ttl = calculate_safe_positive_ttl(result.exp, now_wall)
deadline_mono = now_mono + ttl

cache.put(key, result, deadline_mono)

on_cache_hit:
    require monotonic_now() < deadline_mono
    require cached_result_not_tombstoned_or_invalidated
    require token_time_policy_still_satisfied
~~~

Monotonic clocks are suitable for counting TTL **within the same machine/process**. Never copy RS-A's monotonic timestamp to RS-B as a Unix epoch; distributed caches need deadline mechanisms compatible with their own clocks and data.

### 8.4. Caching `active:false`

A negative cache can help cut costs when attackers send huge numbers of nonexistent tokens, yet has two traps:

- Newly issued tokens may not yet be recognized by introspection replicas due to **replication lag**.
- An AS outage/HTTP 5xx **does not** mean the token is `active:false`.

Therefore, if applying **negative caching**, TTLs must be short, have a separate policy, and never lump infrastructure errors into trusted negative results. Also never reuse negative caches from issuer/RS-A for an unrelated issuer/RS-B.

### 8.5. Never allow caches to "extend on hit"

Anti-pattern:

~~~text
on_cache_hit:
    cache.extend_ttl(15 seconds)   # SAI: sliding TTL vô hạn
~~~

If an entry gets its TTL refreshed on every access, a revoked token can remain active indefinitely on a heavily loaded RS.

The right way is **hard expiry from the time the AS verified the result** or a fresh re-verification mechanism via the AS; a cache hit does not itself create new evidence of token validity.

## 9. Push invalidation: events, identifiers, authentication, and reliability

Push invalidation can shrink how long the RS retains an `active:true` decision after revocation, yet is only safe when protecting the **entire event pipeline**.

### 9.1. Payloads contain no raw tokens

An illustrative message:

~~~json
{
  "event_id": "evt-8341",
  "event_type": "TOKEN_REVOKED",
  "issuer_id": "commerce-as",
  "token_id": "tok-9c4f",
  "grant_id": "grant-105",
  "state_version": 9,
  "occurred_at": "2026-12-05T03:00:05Z"
}
~~~

This is an **illustrative application schema**, not an event format specified by RFC 7009 or RFC 7662.

- `event_id` supports dedup/retries.
- `issuer_id` prevents confusing tenants/issuers.
- `token_id` is an **internal identifier, not a Bearer credential**.
- `grant_id` can be used to revoke a whole token group per policy; not every system needs this field.
- `state_version` helps handle ordering.
- `occurred_at` is useful for observing latency, yet **must not rely solely on timestamps to resolve conflicts** when node clocks drift.

**Important integration question:** How does the RS know which `token_id` maps to which cache entry? If the RS only holds an HMAC under a local secret key, an AS event cannot compute that HMAC itself. You need a reliable mapping from introspection metadata, a token ID registry in the RS, or a cache-eviction strategy by grant/issuer/namespace. **Never publish raw Bearer tokens onto an event bus merely to make cache deletion easier.**

### 9.2. Protecting event publishers and subscribers

Subscribers must verify events come from a trusted source. Measures:

1. Brokers use **mTLS/TLS**, service authentication, and publish/subscribe ACLs.
2. Only authorized services/ASs may publish revocation events to the relevant topic.
3. Event schemas and issuer/tenant are validated; block forged data causing mass cache eviction or metadata leaks.
4. If events cross broker or trust boundaries, consider appropriate **signatures/integrity guarantees**.
5. Audit topic access, protect dead-letter queues, and avoid exposing subject/client IDs.

**A forged revocation event** can cause denial of service by purging caches or marking valid tokens revoked; source authentication is necessary, even though cache deletion typically leads to re-introspection rather than directly granting permissions.

### 9.3. At-least-once and idempotency

A message bus can deliver the same event multiple times. Handlers should be idempotent:

~~~text
on_event(TOKEN_REVOKED event):
    verify_event_source_and_schema(event)
    require event.issuer_id in allowed_issuers
    require event.state_version is valid

    current_version = stored_version(event.token_id)
    if event.state_version <= current_version:
        acknowledge_as_duplicate_or_old()
        return

    store_version_and_revoked_tombstone(
        event.token_id, event.state_version
    )
    evict_matching_positive_cache_entries(event.token_id)
    acknowledge_event()
~~~

This is pseudocode; saving versions/tombstones and evicting caches must be coordinated to avoid races. Never clear revoked state upon receiving an older event like `TOKEN_ISSUED`.

### 9.4. Outbox pattern to prevent lost events

Wrong:

~~~text
commit revoke to DB
publish event directly
# process crash ngay giữa hai bước => không có event
~~~

A usable model is **transactional outbox**:

~~~text
DB transaction:
    mark token revoked
    insert durable outbox event
commit

outbox dispatcher:
    publish event to broker
    mark event delivered (retry khi thất bại)
~~~

An outbox reduces the risk of losing events between commit and publish, yet **does not by itself guarantee subscribers receive exactly once**. Subscribers still need idempotency, replay/anti-entropy, and backlog monitoring.

## 10. Race condition: stale introspection response resurrects cache

A hard-to-spot bug:

~~~text
t0  RS-A gửi introspection cho T1.
t1  AS đọc T1 = active=true, response bị chậm trên mạng.
t2  T1 bị revoke, AS phát TOKEN_REVOKED.
t3  RS-A nhận event, xóa cache của T1.
t4  Response introspection tạo tại t1 mới tới RS-A: active=true.
t5  RS-A ghi active=true vào cache một lần nữa.  # RACE!
~~~

Then **even successfully processing the push event fails to guarantee a clean cache**, because the old result arrived late. You must prevent *stale reinsert*.

### 10.1. Using versions, generations, or tombstones

One approach:

~~~text
on_introspection_start(token_key):
    observed_generation = local_revocation_generation(token_key)

on_introspection_success(active=true):
    current_generation = local_revocation_generation(token_key)
    if current_generation != observed_generation:
        do_not_cache_stale_positive_response()
        revalidate_against_authoritative_state_if_required()
    else:
        cache_positive_response_with_hard_ttl()

on_revocation_event(token_id, version):
    increase_local_revocation_generation_for_matching_token(token_id)
    persist_tombstone_if_design_requires()
    invalidate_matching_cache()
~~~

The solution must guarantee **mapping between cache key and `token_id` is reliable**, updates and cache puts do not suffer a second race, and event state is not lost on restart. A cache library with compare-and-set or atomic primitives can help.

**Never compare `occurred_at` timestamps alone** if AS/RS clocks are not tightly synchronized. Monotonically increasing `state_version` within a token/grant and token epochs generally carry more reliable ordering semantics.

### 10.2. What if there is no version/tombstone?

If an implementation cannot prevent every race via event invalidation, a **short hard TTL** remains essential as a fallback safeguard. High-risk systems should choose synchronous state checks at critical decision points, rather than advertising push "instant revocation" without testing races.

### 10.3. Invalidation fan-out across multiple layers

A token may be cached at:

- API gateway.
- RS instances A/B/C.
- Shared Redis/distributed cache.
- Local Caffeine/Guava cache in each JVM.
- Auth sidecar/proxy.

Evicting an entry in **Redis** does not delete local entries already copied into each JVM. Events must reach the exact caches **actually participating in authentication decisions**, or the design must use a single layer with clear semantics.

## 11. Multi-region and consistency of revoked state

Systems with multiple regions:

~~~text
Region A:
  AS primary / revoke writer
  Token Store primary

Region B:
  AS introspection replica
  Token Store replica

Region C:
  Resource Server và cache local
~~~

### 11.1. Replication lag creates "active after revoke"

Scenario:

~~~text
10:00:00.000  Region A commit revoked=true.
10:00:00.300  Region B chưa nhận thay đổi (replication lag).
10:00:00.350  RS-C introspect qua AS-B -> active=true (stale).
10:00:00.500  Region B nhận trạng thái revoked.
10:00:00.600  RS-C vẫn có thể cache kết quả active cũ.
~~~

Reducing RS TTL to 30 seconds alone does not completely remove the risk if **the introspection endpoint still returns stale state**. You must evaluate **introspection source consistency** alongside TTL.

### 11.2. Architectural options

| Option | Benefit | Trade-off |
| --- | --- | --- |
| Read state from leader/authoritative partition | Shrinks stale window | Cross-region latency, HA/partition trade-off |
| Synchronous/quorum replication for sensitive state | Increases consistency | Can reduce availability or raise latency |
| Distributed revocation deny state across regions | Blocks tokens earlier when events arrive | Event ordering/availability and retention |
| Local replica + short hard TTL | Scales easily, low cost | Accepts bounded lag if controllable |
| Pin AS region by tenant/token family | Reduces cross-region ambiguity | Needs reliable routing, contract-compliant failover |

**No single option is optimal for every system.** For a Payments API with financial mutations, consistency goals may be stricter than a low-sensitivity read API; trade-offs must be documented.

### 11.3. Network partitions and fail closed

When Region B loses connectivity to the authoritative revocation source:

- If AS-B cannot guarantee fresh state, **it should not keep returning `active:true` indefinitely from a stale replica**.
- AS can return infrastructure/verification-unavailable errors for tokens it cannot verify per policy.
- RS uses its own cache **only if within hard TTL and matching issuer/audience/caller context**.
- Once cache expires, RS **fails closed** instead of "temporarily ignoring revocation."

If the business intentionally accepts a **staleness budget** during network partitions, it must have measurable bounds, be risk-assessed, and never violate security SLOs. Never turn this choice into default behavior across all services.

### 11.4. Be careful during backup restores

Restoring the Token Store from a **pre-revoke snapshot** can make revoked tokens appear active again. Manage:

- Revocation logs/tombstones saved and replayed after restore.
- State versions or epochs that never regress.
- Rejecting tokens whose state cannot be asserted per policy.
- DR runbooks specifically testing tokens revoked prior to snapshots.

**Disaster recovery must never resurrect invalidated access tokens**, especially when tokens hold write or payment permissions.

## 12. How do refresh token, grant, and token family revocations propagate?

Access tokens are not the only credential in OAuth 2.0. One grant may comprise:

~~~text
grant-105
  ├── refresh-token R1
  ├── access-token A1 (Orders, read)
  ├── access-token A2 (Orders, write)
  └── access-token A3 (Reports, read)
~~~

When revoking `R1`, the AS can **simultaneously render related access tokens inactive** depending on policy. RFC 7009 permits and discusses invalidating tokens based on the same grant; **cascade scope must be clearly published** in AS and system contracts.

### 12.1. Revoking access tokens vs refresh tokens

| Action | Minimum expected effect in example policy | What must be confirmed |
| --- | --- | --- |
| Revoke `A1` | `A1` no longer accepted | Does it affect `A2`, `A3`, or `R1`? |
| Revoke `R1` | `R1` can no longer be used to obtain new tokens | Are issued access tokens cascade-revoked? |
| Revoke entire grant `grant-105` | No credentials based on that grant usable | Must invalidate live tokens and corresponding replicas/caches |
| Disable client `shop-web` | AS stops issuing/decides acceptance per policy | Do old access tokens turn inactive immediately or live out TTL? |
| Log out of BFF session | Browser loses BFF session | Are AS tokens and grants revoked? |

A UI promise "Log out of all devices" must specify **which sessions** and **which tokens** actually lose validity. Logging out of one website does not automatically ensure access tokens issued to independent clients are invalidated.

### 12.2. Refresh token rotation and replay detection

With refresh token rotation, the AS can detect unauthorized reuse of an old token and decide to revoke the **token family or grant**. Propagation then must cover **all access tokens** considered affected by policy, not just one refresh token.

Example:

~~~text
refresh token family F1
    R1 -> rotated to R2 -> rotated to R3

reuse of R1 detected
    => AS marks F1 compromised under policy
    => invalidates affected refresh/access tokens
    => events emitted for affected grant/family
~~~

This is an **example policy**; how the AS handles reuse and invalidation scope must match the grant, defend against false positives, and be tested. Do not treat refresh rotation as automatically invalidating already issued access tokens if the AS has not implemented that policy.

### 12.3. Choosing per-token vs per-grant invalidation

**Per-token events:** granular, minimal collateral impact, yet can generate thousands of events when revoking an entire grant.

**Per-grant events:** more compact when revoking a family of tokens, yet the RS needs to know which grant a token belongs to and protect the privacy of that metadata.

**Per-client/tenant events:** suitable for major incidents, though cache fan-out and availability impact are larger; event emission permissions must be tightly controlled.

## 13. Opaque tokens vs JWTs in revocation propagation

**Opaque access tokens** are typically checked by RSs via the AS: centrally stored revoked state can appear on the next introspection call. With **signed JWT access tokens verified offline by the RS**, the RS can keep accepting unexpired JWTs even if the AS revoked the grant, **unless an additional state update path exists**.

| Aspect | Opaque token + introspection | Offline-verified JWS JWT |
| --- | --- | --- |
| Detect revoked token | AS returns `active:false` when new state becomes visible | Cannot tell revoke solely from signature/`exp` |
| Network dependency per request | Yes on cache miss or cacheless | Usually no AS call needed if verification keys exist |
| Lag window | Replica lag + cache TTL + event delay | Can last until `exp` without another state mechanism |
| Ways to reduce lag | Short cache TTL, event invalidation, state consistency | JWT denylist/status check, introspection, short TTL, or sender-constraints per threat model |
| Investigation capability | Token/grant state lives in AS | Must protect events, denylist, and JWT identifiers by design |
| Private metadata | RS receives permitted claims via AS | JWS payload is usually readable; signature does not encrypt |

**Not all JWTs are always "unrevocable":** if denylists, introspection, or other state mechanisms are implemented, JWTs can also be invalidated early. In return, the system gives up part of pure offline verification.

**Not all opaque tokens are always "instantly revocable":** long caches and stale AS replicas can prevent propagation from meeting targets.

### 13.1. Short TTL reduces risk, does not replace revocation

A 5-minute access token limits the abuse window if leaked, yet does not guarantee stopping within 5 seconds after revocation. If near-real-time reaction is needed, you need verified state or an appropriate invalidation channel.

### 13.2. Sender-constrained tokens

mTLS certificate-bound access tokens per RFC 8705 or DPoP per RFC 9449 can reduce an attacker's ability to reuse credentials using only copied token text. Yet they **do not replace revocation**, expiry, scope, audience, or business permissions.

If a key/certificate is also compromised, revocation still needs to propagate across the system; never rely on sender-constraining to eliminate revocation SLOs.

## 14. HTTP errors, safety on AS disconnect, and RS behavior

Distinguish three interaction points:

1. **Client → AS revocation:** RFC 7009; client requests revocation.
2. **RS → AS introspection:** RFC 7662; RS asks if token is still active.
3. **Client → RS resource endpoint:** RFC 6750 Bearer; RS responds whether access is allowed or denied.

| Scenario | Conclusion | Typical HTTP behavior |
| --- | --- | --- |
| Client revokes already revoked/invalid token, valid request and caller | Do not disclose whether token exists | Revocation HTTP 200 |
| Client unauthenticated at revocation endpoint | No authority to revoke | Client authentication error per OAuth |
| Introspection returns HTTP 200 + `active:false` | Inactive token | RS rejects token, usually HTTP 401 |
| Introspection returns HTTP 200 + `active:true` but wrong `aud` | Token not meant for RS | RS rejects token, usually HTTP 401 |
| Active token, right audience, missing required scope | Lacks endpoint permission | RS HTTP 403 `insufficient_scope` |
| Active token/scope right, no ACL on record | Lacks business permission | RS HTTP 403 or 404 per policy |
| AS timeout/HTTP 5xx, valid-context RS cache unexpired | Verification result still within bounds | Can use cache and continue checking scope/ACL |
| AS timeout/HTTP 5xx, cache empty or TTL expired | No proof token remains active | RS fails closed, possibly HTTP 503 |
| Event broker disconnected, cache TTL remains bounded | Lost push channel, fallback remains | Monitor backlog, revalidate when TTL expires |
| AS replica unsure state data is fresh | No reliable state yet | Verification/infra error; never auto-authorize |

Example revoked token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example valid token lacking scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

### 14.1. Never cache 5xx as `active:false`

Anti-pattern:

~~~text
try:
    return introspection(token)
catch Timeout:
    return {"active": false}   # SAI: che mất outage
~~~

A timeout does not prove the token was revoked. Turning every infra error into `active:false` can trigger mass 401s, prompt useless client refreshes, and mask an AS outage. **The RS must still fail closed**, yet **properly classify** verification-unavailable errors.

### 14.2. Never fail open when the event bus stops operating

If push invalidation stops arriving, **fallback TTL must be enforced**. Never write logic like:

~~~text
if event_bus_down:
    cache_ttl = infinity      # SAI
    accept_last_active_token  # SAI
~~~

If the system has ultra-short urgent revocation demands where push is mandatory, policy can switch to synchronous introspection or reject high-risk actions until the state channel recovers. Measure AS capacity under fallback to avoid retry storms.

## 15. Spring Security: introspection, policy, and revocation caching

In Spring Boot/Spring Security (Servlet Resource Server), applications can verify opaque Bearer access tokens using **`OpaqueTokenIntrospector`**. The system does not need to know how the AS stores opaque handles; the RS must check state/metadata from a trusted AS.

### 15.1. Introspection configuration

Example `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

These credentials are the **RS identity used to call introspection**, not browser secrets or Bearer access tokens. They must come from a secret manager/runtime configuration and **never be committed to source**. The example assumes the AS supports Basic; if the AS requires mTLS/private-key JWT or another client auth mechanism, configure the HTTP client and introspector accordingly.

### 15.2. Scope configuration does not replace revocation

Example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

In a standard setup, Spring Security receives the Bearer token, uses the introspector, and maps scopes from the response into authorities like `SCOPE_orders.read`.

**However:**

- Spring Security **does not automatically know your revocation SLO** or your event bus/cache system.
- Checking `SCOPE_orders.read` alone is not enough; verify **issuer/audience/expiration/token conditions** per contract.
- A custom cache wrapping `OpaqueTokenIntrospector` can alter how soon the RS observes revocations.
- When revoking, if multiple cache layers exist, know **which layer** holds the `active:true` decision.

### 15.3. Custom introspector: verify before caching

Pseudocode for a layer wrapping a trusted introspector:

~~~text
function introspect_with_policy_and_cache(raw_token, request_context):
    key = context_bound_hmac_cache_key(
        trusted_issuer, rs_identity, expected_audience, raw_token
    )

    cached = cache.get_if_unexpired(key)
    if cached exists and cached.revocation_state_still_acceptable:
        return cached.authenticated_principal

    generation_at_start = local_revocation_generation(key)
    verified = trusted_delegate_introspector.introspect(raw_token)

    # Delegate phải từ chối active:false / response không hợp lệ.
    require verified satisfies issuer_and_audience_contract
    require verified satisfies expiry_and_sender_binding_contract
    require verified scopes are granted_scopes_from_trusted_as

    ttl = bounded_positive_ttl(verified.exp, synchronized_server_clock)

    if ttl > 0
       and local_revocation_generation(key) == generation_at_start:
        cache.put_if_generation_matches(key, verified, ttl)

    return verified
~~~

This is **pseudocode**, not compilable Java or a specific cache library's API. It describes the guarantees to implement:

1. Cache stores only **verified and validated results**.
2. Cache hits never exceed hard TTL, `exp`, and issuer/audience/RS context.
3. Revoke events can **invalidate caches and prevent stale reinsertion**.
4. AS errors must be classified as **verification unavailable**, never faked as valid or invalid tokens.
5. Token policies must run **before Authentication succeeds**; every route still needs ACL/tenant checks at the service layer.

### 15.4. Event invalidation and entries inside the RS

Pseudocode at the subscriber:

~~~text
on_authenticated_revocation_event(event):
    validate_schema_issuer_and_event_version(event)

    for each matching_local_cache_entry(event.token_id, event.grant_id):
        atomically_mark_revoked_or_increase_generation(entry)
        evict_positive_entry(entry)

    update_cache_invalidation_metrics_without_raw_token()
    acknowledge_event_after_durable_or_safe_processing()
~~~

If events and caches reside in two processes or two data stores, "mark and evict" operations may not be atomic. Handle races and idempotent replay using the **actual capabilities of the real technology**. A broker reporting delivered does not prove every JVM/RS applied invalidation.

### 15.5. Data permissions remain a separate condition

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.findVisibleOrderForVerifiedCaller(
        orderId, authentication);
}
~~~

The service must verify tenant, subject, and permissions on that specific order. A token with `orders.read` **does not** automatically permit reading all orders. Revocation propagation solves **when a token stops being accepted**, not business authorization.

## 16. System observability and measuring revocation effectiveness

Do not operate revocation merely by checking AS logs for "revoke succeeded." Observe the **whole chain**: AS state → outbox/event → AS introspection → RS cache → request acceptance.

### 16.1. Core metrics

| Suggested metric | Definition | Action when degraded |
| --- | --- | --- |
| `revocation_commit_latency_ms` | Time for AS to execute revoke transaction | Check Token Store, contention, database |
| `revocation_state_visibility_lag_ms` | From commit until introspection in each region sees inactive | Check replication/reader caches |
| `revocation_outbox_backlog` | Count of events not yet successfully published | Check dispatcher/broker |
| `revocation_event_delivery_lag_ms` | From event commit to subscriber receipt | Check broker, network, consumer lag |
| `revocation_cache_invalidation_lag_ms` | From event until local cache is evicted | Check internal queues, concurrency |
| `introspection_positive_cache_age_ms` | Age of cached decision currently in use | Compare against hard TTL, clocks, and SLO |
| `introspection_active_false_rate` | Ratio of inactive tokens on valid queries | Detect revokes/expirations/attacks, avoid single-cause assumptions |
| `revoked_token_accepted_after_commit_ms` | Latency of last new request accepted in canary test | Measure end-to-end SLO |
| `verification_unavailable_rate` | Rate of AS outages/timeouts or verification errors | Alert HA, circuit breakers |

Metric names here are **application suggestions**, not mandated by RFCs.

### 16.2. Avoid high cardinality and credential exposure

**Never** create Prometheus labels like `token="<raw-access-token>"` or `username="<email>"`. That both leaks credentials and can create unbounded time series.

Instead use:

- Managed `issuer_id`, `resource_server`, `region`, grant type, reason code.
- Correlation IDs or internal token IDs in role-restricted logs/audits, not general metric labels.
- Tiered log view permissions, clear retention, masking `Authorization`, `refresh_token`, and client secrets.

### 16.3. Event timestamps and clock skew

Measuring latency by subtracting timestamps from two machines can be wrong if clocks drift. You must:

- Synchronize UTC/NTP and monitor AS/RS offsets.
- Use **monotonic duration** within one process whenever possible.
- Distinguish `event_occurred_at`, `published_at`, `consumer_received_at`, and `cache_invalidated_at`.
- Report measurement methodology and uncertainty; never treat raw timestamp subtraction as an absolute guarantee.

A reliable SLO needs an **end-to-end canary**: mint an isolated test token, let RSs verify it, revoke, then probe again in a controlled environment and measure when all relevant RSs reject.

## 17. Runbook for urgent revocation of a leaked token

When an access token is suspected stolen, an appropriate sequence is:

1. **Determine scope:** which tokens, clients/grants/tenants/audiences/scopes could be affected? Do not copy raw tokens into public tickets.
2. **Call revoke per allowed protocol:** use RFC 7009 or an authenticated AS admin path, per the token/grant/family contract.
3. **Verify AS state:** verify the authoritative source committed the revoke; do not infer from UI or HTTP 200 that all RSs know.
4. **Trigger propagation:** ensure events/outbox publish, subscribers receive, and caches/gateways invalidate.
5. **Verify at RS:** probe access **in a controlled environment** to all relevant audiences/regions; token must reject once SLO milestone arrives.
6. **Shrink risk window:** if the incident is severe and propagation abnormal, apply deny state/cut access paths or switch sensitive endpoints to fresh verification per runbook.
7. **Investigate side effects:** audit requests accepted **before and during the propagation window**; do not assume revoke rolled back writes.
8. **Fix leak source:** log redaction, fix redirects, block tokens in URLs, rotate appropriate credentials, and review related sessions/grants.
9. **Recover and postmortem:** confirm caches/replicas do not resurrect tokens, test DR, measure SLO, and update threat model.

### 17.1. Actions prone to side effects

**Never** print raw tokens in logs to "find everywhere it was cached." Use a **keyed fingerprint**, internal token ID, and role-restricted audits.

**Never** flush all production caches without accounting for introspection load spikes; a mass cache flush can cause a stampede to the AS and trigger an outage. If purging is needed, prepare capacity, rate limits, and circuit breakers first.

**Never** disable audience validation or set TTL to infinite when the broker/AS fails just to keep requests succeeding.

### 17.2. When a refresh token leak is detected

With a leaked refresh token, identify the **token family/grant** and refresh rotation/replay detection policy. If only one access token is revoked while the refresh token stays usable, attackers can request **new access tokens**.

Revocation policy must address both **ability to mint new tokens** and **already issued access tokens**. These two issues may require different state transitions and propagation events.

## 18. Case study: Commerce AS and three Resource Servers across two regions

### 18.1. Architectural context

A commerce system has:

- **Authorization Server:** `https://auth.example.com`, providing token endpoint, RFC 7009 revocation, and RFC 7662 introspection.
- **Token Store:** primary in Region A, introspection replica in Region B.
- **Orders API:** audience `https://api.example.com/orders`, scopes `orders.read` and `orders.write`; running multiple RS instances across two regions.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`, requiring stricter revocation controls.
- **Reports API:** audience `https://api.example.com/reports`, scope `reports.read`.
- **`shop-web`:** OAuth client using Authorization Code + PKCE for user `user-42`.
- **Caching:** Orders has a max positive TTL of 15 seconds, Payments usually introspects fresh for high-risk payment actions, Reports has a short TTL matched to data risk.
- **Events:** AS uses a transactional outbox to emit `TOKEN_REVOKED` to instances/caches.

These TTLs and policies **are case study assumptions**, not fixed OAuth requirements.

### 18.2. Scenario A — Normal revocation and in-order event arrival

~~~text
10:00:00.000  AS cấp opaque token T1 cho Orders.
               exp=10:15:00; scope=orders.read; aud=Orders.

10:04:00.000  RS-A introspect T1 -> active=true.
               RS-A cache đến 10:04:15.

10:04:03.000  Client yêu cầu revoke T1 qua RFC 7009.
10:04:03.050  AS commit state revoked, ghi outbox event.
10:04:03.060  AS trả HTTP 200.
10:04:03.130  Event tới RS-A và RS-B.
10:04:03.140  Cả hai xóa/đánh dấu invalid cache T1.

10:04:03.200  Request mới dùng T1 đến RS-A.
               RS-A không còn cache positive; introspect.
               AS trả active=false -> RS trả 401.
~~~

In this case, push invalidation stops accepting new requests faster than the 15-second max TTL. However, **never extrapolate one good run into a guarantee every run is good**; you must still test delayed/lost events, subscriber crashes, and replica lag.

### 18.3. Scenario B — Delayed event

~~~text
10:04:03.050  AS commit revoke.
10:04:03.100  Broker chậm, RS-A chưa nhận event.
10:04:15.000  Positive cache RS-A hết hard TTL.
10:04:15.050  RS-A introspect lại, AS trả active=false.
10:04:15.100  RS-A từ chối token.
10:04:20.000  Event cuối cùng đến RS-A; xử lý idempotent.
~~~

Here **hard TTL** serves as fallback. A subscriber receiving a late event must not resurrect the token or overwrite a newer version with an older version.

### 18.4. Scenario C — Region B replica has not yet seen revoke

~~~text
10:04:03.050  Region A commit revoke.
10:04:03.100  RS-B cache miss, introspect qua AS-B.
10:04:03.120  AS-B replica vẫn đọc active=true.
10:04:03.180  RS-B nhận response stale active=true.
10:04:04.000  Region B nhận state revoked.
~~~

If RS-B caches the stale response for 15 seconds, the token can be accepted further during the propagation window. Control options:

- Read revocation state from a source with stronger consistency.
- Use revocation events/tombstones to block old positive results.
- Lower TTL and monitor visibility lag.
- For the Payments API, consider requiring a fresh verification decision from a sufficiently consistent source before sensitive side effects.

**Simply configuring a short cache TTL is insufficient** if the AS keeps returning stale `active:true` due to broken replication or mishandled failover.

### 18.5. Scenario D — Token allowed at Orders yet presented at Payments

Token `T1` has audience Orders. Even before revocation, the Payments API **must reject** because the token is not meant for it. After revocation, `active:false` reinforces rejection, yet **revocation does not replace audience validation**.

If a gateway caches Orders verification and forwards the token to Payments, Payments must never use that result to grant access. Cache keys and trust policies must separate issuer, resource audience, caller, and grant.

### 18.6. Scenario E — User logs out while refresh token remains valid

User clicks "Logout" on `shop-web`. The BFF clears its local session, yet the refresh token at the AS was not revoked per policy.

Then grants/refresh tokens may remain that the app or a credential thief continues using. Distinguish **logout session**, **revoke access token**, **revoke refresh token**, and **revoke entire grant**.

The UI should not promise "all sessions invalidated" if the backend only cleared browser cookies. To meet security requirements, revoke the right token/grant scope and measure propagation across RSs.

### 18.7. Scenario F — AS outage when verifying a new token

Orders RS-C receives Bearer token `T2` never introspected before. The AS times out and RS-C has no valid cache.

RS-C **must not** grant access merely because the token has an `ot_...` prefix or belongs to a previously logged-in client. RS fails closed and can return a 503 error for verification failure. Meanwhile, requests carrying revoked token `T1` whose cache was not yet cleared must also obey hard TTL, never extending "until AS recovers."

## 19. Revocation propagation test matrix

| Test | Input / event | Expected outcome |
| --- | --- | --- |
| Revoke active token | Valid RFC 7009 POST | AS transitions state inactive, responds per spec |
| Revoke already revoked token | Submit same token twice | Does not make token active again; does not disclose existence |
| Revoke nonexistent token | Valid request/caller | HTTP 200 per RFC 7009, no token enumeration |
| Another client tries revoking token | Unauthorized caller | AS protects client binding, no unauthorized revocation |
| Introspection before revoke | Valid token, right audience | May return `active:true` |
| Introspection after state commit | Authoritative state source | Returns `active:false` |
| Introspection HTTP 200 inactive | `{"active":false}` | RS rejects Bearer token |
| Introspection `active` wrong type | `{"active":"false"}` | RS does not coerce to valid result |
| Token expired prior to revoke | `now >= exp` | Token stays inactive, never extended |
| Unexpired positive cache | Just revoked at AS | May be stale per policy, must stay within SLO budget |
| Positive cache TTL expired | Event not arrived yet AS updated | RS re-introspects, never extends cache |
| Cache without `exp` | Contract permits/omits `exp` | TTL per explicit contract or no cache |
| Cache TTL exceeds `exp` | Near-expiration token | TTL clipped by `exp` and margin |
| Cache key wrong issuer | Same token text, different issuer | Never share decision caches |
| Cache key wrong audience | Orders token at Payments | Never reuse Orders cache |
| Cache of another RS caller | AS filters response by caller | Never reuse outside exact context |
| Revoke event arrives properly | Subscriber receives `TOKEN_REVOKED` | Deletes/marks invalidated exact entry |
| Duplicate revoke event | Duplicate event ID/version | Idempotent, causes no state rollback |
| Out-of-order event | Version 10 arrives before version 9 | Keeps latest state, no resurrection |
| Forged event | Unauthorized publisher | Rejected before cache mutation |
| Event missing valid tenant/issuer | Metadata violates contract | Never apply event cross-tenant |
| Event bus outage | Push stops working | Hard TTL/revalidation still ensures fail closed |
| Outbox dispatcher crash | Revoke committed, event unpublished | Event can be retried after restart |
| Subscriber restart | Local state/cache rebuilt | Never resurrects token from stale snapshot |
| Local cache and Redis coexist | Evict Redis only | Test detects JVM still caches stale; must handle both |
| Old introspection response arrives after revoke event | Stale reinsert race | Generation/version fence stops re-caching old active |
| AS replica lag | Region B temporarily returns stale active | Bounded visibility; monitor/revalidate per policy |
| Infinitely stale AS replica | Region never receives revoke state | Never claim SLO; apply fail-closed/trusted state routing |
| Network partition | Region loses fresh state source | Never fail open, never extend stale cache |
| AS crash after DB commit | Durable outbox event | Event can be re-published |
| Token Store restores old snapshot | T1 revoked before snapshot | Tombstone/log prevents resurrection |
| Revoke access token A1 | Grant has A1/A2/R1 | Only tokens within policy scope affected |
| Revoke refresh token R1 | Issued access tokens exist | Cascades per contract, no blind default assumption |
| Refresh reuse detected | Token family suspected compromised | Revokes family/grant per policy and fans out properly |
| Logout BFF session | Clears session yet AS token stays | System does not promise entire grant revoked unless done |
| Offline JWT revoked at AS | JWT before `exp` | Offline RS misses it without state/denylist mechanism |
| DPoP/mTLS-bound token text leaked | Thief lacks proof | Sender constraint verified, revocation still applies |
| AS introspection timeout | No valid cache | Fail closed, possibly HTTP 503 |
| AS errors while RS has unexpired cache | Valid issuer/audience/policy | May use within hard TTL, still checks ACL |
| RS introspection credential error | AS HTTP 401 to RS | System alert, never treats client token as active |
| Revoked token yet cached scope lingers | `active:false` + old metadata | Scope never overrides revoked state |
| Revoked token while request already running | Auth before revoke, commit after | Behavior per in-flight/revalidation policy |
| Mass invalidation | Revoke entire grant/client | Does not stampede AS beyond tested capacity |
| End-to-end canary | Revoke then retry all RSs/regions | Measures new-request acceptance lag, verifies SLO |
| AS–RS clock skew | Fast/slow clocks | Never rely on skewed timestamps to infer exact revoke state |
| Credential logging | Revocation/introspection logs | Never outputs raw access/refresh tokens or client secrets |

**Testing priorities:** *stale positive response re-cached after event*, lagging AS replicas, two-tier caches, lost/duplicate/out-of-order events, cascading refresh token revocation, AS disconnections, and backup restores. These bugs are hard to spot in unit tests that "call revoke then introspect immediately on a single node."

## 20. Production design checklist

1. **Revoke scope:** Are access tokens, refresh tokens, grants, clients, user sessions, and token families distinguished?
2. **RFC 7009:** Does the endpoint authenticate/authorize callers, treat `token_type_hint` properly, and block token enumeration?
3. **Durable state:** Does the AS commit revokes to an authoritative source before confirming effectiveness per contract?
4. **Monotonic state:** Are revoked tokens prevented from resurrecting due to retries, replication, or snapshot restores?
5. **RFC 7662:** Does fresh introspection return `active:false` once revocation is visible, and does RS parse `active` strictly as Boolean?
6. **Audience/scope:** Does RS still verify issuer, audience, scope, and data permissions; does revoke avoid replacing those layers?
7. **RS cache:** Does the cache enforce a hard TTL, no infinite sliding TTL, never exceed `exp`, and never extend on AS errors?
8. **Context separation:** Do cache keys separate issuer, tenant/RS caller, audience, and safe token fingerprint?
9. **Negative cache:** Are AS errors/timeouts distinguished from `active:false` and never miscached?
10. **Propagation strategy:** Is the choice of per-request introspection, TTL, push events, or hybrid justified?
11. **Outbox/event reliability:** If using push, do events support retries, dedup, ordering, and crash resilience?
12. **Event authentication:** Do brokers/topics enforce auth/ACLs and prevent forged revocation events?
13. **Zero credential leaks:** Are event payloads free of raw Bearer tokens; are token ID mappings and logs protected?
14. **Race handling:** Are stale introspection responses arriving after events prevented from writing active back into cache?
15. **All cache layers:** Are gateways, Redis, local JVMs, and sidecars all included in propagation diagrams and tests?
16. **Multi-region:** Is replication lag measured and are readers prevented from returning stale indefinitely?
17. **Network partitions:** When unable to guarantee fresh state, do RS/AS have appropriate fail-closed policies?
18. **DR/restore:** Are tombstones/revocation journals present and tested against token resurrection after restore?
19. **Refresh tokens:** Are cascade, rotation/reuse detection, and token families explicitly scoped for propagation?
20. **SLO:** Is latency measured from revoke commit to the last accepted new request across relevant RSs?
21. **In-flight:** Is there a policy for requests authenticated before revocation, especially sensitive transactions?
22. **Availability:** Do timeouts/retries/circuit breakers avoid becoming authentication bypasses; is AS capacity sized for cache purges?
23. **Clocks:** Are UTC/monotonic clocks measuring TTLs/latency synchronized and monitored for offset?
24. **Observability:** Are backlog/lag/cache-age metrics, canaries, and alerts present without raw tokens in labels?
25. **Incident response:** Is there a runbook for leaked tokens specifying what to revoke, how to verify RSs, and how to investigate side effects?
26. **Testing:** Are integration/chaos tests present for delayed/lost events, AS failover, stale caches, DR, and multi-tenancy?

**Conclusion:** **Revocation propagation** does not end at marking a token `revoked` at the Authorization Server. It achieves its goal only when **every Resource Server within the protection scope stops accepting the token within the committed timeframe**, even amidst caching, replica lag, delayed events, and infrastructure faults. With opaque access tokens, RFC 7009 provides the mechanism to request revocation and RFC 7662 helps RSs verify state; **actual revocation latency** depends on consistency design, cache TTLs, invalidation, fail-closed behavior, and end-to-end measured SLOs. A secure system must simultaneously **never resurrect revoked tokens, never authorize when unable to verify, never leak tokens via logs/events**, while still checking audience, scope, and business permissions at every API.

## Standard references

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, `token_type_hint`, response handling, and related tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, protecting the introspection endpoint, metadata, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, access tokens, refresh tokens, client authentication, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens, HTTP 401/403, and `invalid_token`/`insufficient_scope`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): time claims for comparison with offline JWTs.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting user-present Authorization Code clients.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to target Resource Servers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constraining via mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining via DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices and refresh-token protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration and principal/authorities at the Resource Server.
