# Cache Token Store

## 1. What Problem Does a Cache Token Store Solve?

An OAuth 2.0 system may issue **opaque access tokens** as random secret strings. Unlike a JWT access token whose signature and claims a Resource Server (RS) can verify locally, an opaque string contains no structure that the RS is permitted to decode on its own to tell whether the token is valid, unexpired, or has sufficient scopes. The RS typically calls the **Authorization Server's (AS)** **introspection endpoint** per RFC 7662.

At the AS, an introspection call usually requires looking up token state and metadata: `client_id`, `sub`, `scope`, `aud`, `expires_at`, `revoked_at`, grant state, tenant limits, and related policies. If every RS introspection call reads from the database, the system can generate **a massive query volume** and increase latency.

A **cache token store** is a temporary storage layer for token-store data or lookup results to reduce accesses to the authoritative data source. The cache may live in AS memory, Redis, or a distributed key-value system. It improves throughput while raising security questions:

- Can an **expired** token still be served for use from cache?
- Can a just-**revoked** token still be reported `active=true` by the AS from stale cache?
- Could a refresh token exchange be processed **twice** when multiple nodes operate concurrently?
- When the database, Redis, or network fails, does the system **fail closed**?
- Could metadata in the cache be leaked or misused across the wrong **issuer/tenant**?

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, a cache token store must be viewed as part of the **access token validity and revocation model**, not merely a performance tool.

> **Principle:** A cache token store can **speed up queries** for token state, but must not **unilaterally decide to expand permissions, extend expiration, or reverse revocation**. The source of truth, invalidation rules, and staleness bounds must be defined before enabling the cache.

## 2. First, Distinguish Three Types of Caches

The term “token cache” can refer to very different systems:

| Layer | Where is it placed? | Data stored | Goal |
|---|---|---|---|
| **AS token-store cache** | AS or token storage service | Token metadata and state looked up from the token database/authoritative store | Reduce queries to the token store during issuance, introspection, revocation, or grant management. |
| **RS introspection cache** | API Gateway, RS, or verification library | `active`, `scope`, `aud`, `exp`, etc. results received from the AS | Reduce network calls to the introspection endpoint. |
| **Client-side token cache** | BFF, backend Client, or application | Unexpired access tokens and information needed for renewal | Avoid requesting a new access token for every request. |

**This lesson focuses on the cache token store at the AS.** However, RS caches must be accounted for as well because revocation lag **compounds across multiple layers**.

Do not use a single TTL value to govern all three layers. For instance, an access token is issued for 10 minutes, the AS token-store cache keeps an entry for 15 seconds, and the RS caches introspection for 10 seconds. **10 minutes, 15 seconds, and 10 seconds are three different limits**, each with its own rationale and consequences.

### 2.1. Two Tiers in the Verification Flow

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer opaque token| RS[Resource Server]
    RS -->|Introspection khi cache miss| AS[Authorization Server]
    RS <--> RC[(RS introspection cache)]
    AS <--> AC[(AS token-store cache)]
    AS <--> DB[(Authoritative token store)]
    AS -->|active + metadata| RS
```

In the diagram, the **RS cache** is not identical to the **AS cache**:

- If the RS has a valid `active=true` cache entry, the request may never reach the AS.
- If the RS calls the AS, the AS may look up metadata via the AS cache or the authoritative store.
- If either cache holds stale state without proper bounds/invalidation, revocation will be detected late.
- If the AS cache holds an expired record, the AS must still evaluate **`expires_at` at introspection time**; the mere presence of a record is insufficient to return `active=true`.

### 2.2. Redis Can Be a Cache or a Source of Truth

A Redis instance is only a **cache** if another authoritative data source exists with clear rebuild/synchronization procedures. If the system writes tokens **only to Redis** and losing Redis means losing all token state, Redis is acting as the **authoritative token store**, not just a cache.

This distinction directly affects persistence, replication, backup, recovery, and outage policies. **You cannot apply a “cache miss reads the DB” strategy if there is in fact no DB acting as source of truth.**

## 3. What Metadata Does a Token Store Usually Contain?

Example **reference opaque token** model: the AS generates a random bearer value and links it to server-side state. A logical record might contain:

| Illustrative field | Function | Notes |
|---|---|---|
| `token_digest` | Token lookup key without using the easily exposed raw token as key. | Digest/HMAC must be designed to prevent token exposure and trust-domain confusion. |
| `token_kind` | Distinguishes access token, refresh token, or other types. | Refresh tokens must not be allowed to call an RS. |
| `issuer_id` | Identifies the issuing AS/realm. | Partitioning needed when multiple issuers exist. |
| `tenant_id` | Tenant binding when applicable. | Do not allow tenant A's cached token to be used in tenant B. |
| `client_id` | OAuth Client issued the token. | Not synonymous with `sub`. |
| `subject_id` | Subject/grant in context. | Client Credentials may have no user subject. |
| `audiences` | Resource servers authorized to receive the token. | AS/RS verify exact audience. |
| `granted_scopes` | Scopes actually granted by the AS. | Do not infer from the Client's requested scopes. |
| `issued_at` | Issuance timestamp. | Insufficient alone to decide token validity. |
| `not_before` | Start time if used. | Also check before-validity periods. |
| `expires_at` | Token expiration timestamp. | Must not be extended by cache TTL. |
| `revoked_at` / `status` | Marks token as revoked. | Invalidation must be handled consistently across nodes. |
| `grant_id` / `token_family_id` | Links tokens to a grant/refresh family. | Crucial for logout, rotation, and replay detection. |
| `state_version` | Monotonically increasing state version if used by the design. | Helps prevent writing cache from stale responses. |

This is an **illustrative internal schema**, not a mandatory format of RFC 6749 or RFC 7662. An AS may use a relational DB, key-value store, or another architecture. Still, every design must answer **whether the token is active** according to authoritative state.

### 3.1. Example JSON Record

```json
{
  "token_digest": "hmac-sha256-demo-identifier",
  "token_kind": "access_token",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-17",
  "client_id": "tasks-web",
  "subject_id": "user-42",
  "audiences": ["https://tasks-api.example.com"],
  "granted_scopes": ["tasks:read"],
  "issued_at": 1893455700,
  "not_before": 1893455700,
  "expires_at": 1893456000,
  "revoked_at": null,
  "grant_id": "grant-17",
  "state_version": 6
}
```

Timestamps in the example are **Unix epoch seconds** for consistent interpretation; actual storage formats can be UTC timestamps with appropriate database types. Do not mix seconds and milliseconds when calculating TTL.

### 3.2. Data Sources Must Be Protected

The token store contains security-sensitive data and may contain personal data. Do not display raw tokens, refresh tokens, secrets, private keys, or full metadata in logs, dashboards, and errors returned to Clients.

If using HMAC/digests to construct cache keys, manage the HMAC key as a server-side secret; do not put the key in the frontend. A Client's raw token string **should not** appear as a Redis key name or widely observable metric label.

## 4. Choose the Source of Truth Before Choosing a Cache Strategy

A common architecture:

```text
Authoritative store:
    database hoặc key-value store có durability/consistency được thiết kế

Cache token store:
    L1 in-process memory (tùy chọn)
    L2 Redis/memory store (tùy chọn)

Service API:
    issueToken(...)
    inspectToken(...)
    revokeToken(...)
    rotateRefreshToken(...)
```

### 4.1. With a Database as the Source of Truth

- **Issuance:** commit the token record in the DB before returning the token to the Client. The cache may be populated after commit.
- **Read/introspection:** cache hit may return metadata if within TTL and policy; cache miss reads the DB.
- **Revocation:** commit revoked state to the DB, then invalidate the cache or use an equivalent guaranteed version/check mechanism.
- **Refresh rotation:** changing refresh token state and creating new tokens must obey **atomicity**; you cannot rely solely on a volatile cache to handle contention.

### 4.2. With Redis as the Source of Truth

If Redis holds the **only record**, the system must design:

- Required persistence (AOF/RDB or suitable option); understand potential loss of recent records during failover.
- Replication and consistency guarantees for revoke/rotation operations.
- Eviction and memory pressure policies: will losing records cause valid tokens to be rejected? **Never restore permissions by defaulting to active on a miss.**
- Recovery, backup/restore, audits, revocation data, and preventing revoked tokens from “resurrecting” after restore.
- Safety conditions during failover or split-brain, especially with refresh token rotation.

**There is no rule that Redis is always unsafe**; it can serve as the primary store if designed as an authoritative state store. However, durability and consistency challenges **cannot then be offloaded to an imaginary database**.

## 5. Common Caching Strategies

| Strategy | How it works | Points to manage |
|---|---|---|
| **Cache-aside / lazy loading** | AS checks cache; on miss, reads authoritative store and writes cache. | Race when revocation interleaves between DB read and cache write; cache keys and TTL must be accurate. |
| **Read-through** | Storage layer automatically reads from source on cache miss. | Abstraction layer must still enforce expiration/revocation checks and access control. |
| **Write-through** | Writes to authoritative store and cache in a controlled flow. | Two stores lack a shared transaction by default; must define ordering and recovery. |
| **Invalidate-on-write** | After state changes, ensures old cache entries can no longer be used. | Needs protection against lost events, stale response races, and replication lag. |
| **Short bounded TTL** | Cache entries automatically expire after a bounded duration. | TTL bounds staleness when invalidation breaks, but does not provide “instant revocation”. |
| **Negative caching** | Temporarily stores decisions that a token is unacceptable. | Do not turn outages into `inactive`; defend against cache flooding and false negatives. |

For revocable token metadata, **cache-aside combined with invalidation and a maximum TTL** is an understandable option, provided races are resolved. No caching strategy is safe just because it “runs on Redis”.

### 5.1. L1 and L2

An **L1 cache** in each AS instance's memory has very low latency, but each node has its own copy. A shared **L2 cache** such as Redis coordinates better but adds a network round-trip. Two tiers may be deployed, yet each tier needs TTLs, versioning/invalidation, and fail-closed rules.

If an AS runs 20 pods and each pod has a 60-second L1 TTL, revoking a token on pod A without invalidating L1 on the other 19 pods can cause introspection on those pods to return stale state for 60 seconds.

Thus, **multiple cache tiers do not automatically create better consistency**. Effective staleness depends on each tier and the event delivery path.

## 6. Constructing Cache Keys Safely

A Bearer access token is a **secret**. Using a raw token as a Redis key can expose it in operational queries, slow logs, snapshots, or monitoring systems.

### 6.1. Keys from Keyed Digests

A conceptual structure:

```text
keyMaterial =
    token_kind + "|" +
    trusted_issuer_partition + "|" +
    tenant_partition + "|" +
    raw_token

tokenDigest = HMAC_SHA256(server_key, keyMaterial)

cacheKey = "token-state:v3:" + tokenDigest
```

The `server_key` value exists only in trusted systems, not tokens sent by Clients. For high-entropy tokens, an unkeyed cryptographic hash might be considered, though **HMAC with a private key** generally limits cache observers from testing guessable tokens or unintentionally correlating data.

**Note:** HMAC does not encrypt metadata inside the cache. Values still need access restrictions, TLS, encryption-at-rest where appropriate, logging policies, and retention limits.

### 6.2. Key Namespaces Must Bind Trust Domains

If the same cache serves multiple issuers/tenants, the key must bind to the source chosen **by trusted configuration**, not merely a `tenant_id` self-declared by the Client in a header.

Example:

```text
token-state:v3:issuer-main:<digest>
token-state:v3:issuer-partner:<digest>
```

A token from issuer A must not become a token of issuer B simply because the digest or scope looks similar. Also verify issuer/audience/tenant metadata **after reading from the cache**.

### 6.3. Key Rotation

When rotating the key-generation HMAC key, token digests change. There must be a versioned namespace strategy or controlled transition: a cache miss falling back to the authoritative store is usually safer than trying to guess mappings. Do not store raw tokens long-term just to “make key rotation convenient”.

## 7. Token Issuance and Cache Population

A safe opaque reference token issuance workflow:

1. AS verifies Client, grant, subject/consent if present, and approved scopes and audiences.
2. AS generates a token with strong cryptographic entropy, unpredictable.
3. Computes `issued_at`, `expires_at`, `not_before` when applicable, and necessary metadata.
4. Writes the record to the **authoritative store** using a mechanism ensuring designed consistency/durability.
5. After commit succeeds, may **populate the cache** with confirmed metadata.
6. Returns `access_token`, `token_type`, `expires_in`, and required fields to the Client via a TLS-protected token endpoint.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authoritative Store
    participant K as Token Store Cache
    C->>AS: OAuth grant hợp lệ
    AS->>AS: Kiểm Client, scope, audience, lifetime
    AS->>DB: Commit token metadata và trạng thái
    DB-->>AS: Commit thành công
    AS->>K: Populate entry với TTL giới hạn nếu được phép
    AS-->>C: Opaque token + expires_in
```

**Why commit first?** If the AS returns an access token and writes to the DB asynchronously and the RS introspects immediately, `active=false` can occur because the record does not exist yet. Worse, the cache might hold a token **that was never actually committed**. Write order and read-after-write consistency must be defined.

### 7.1. If Cache Write Fails After DB Commit

A true cache is an acceleration layer. A cache write failure **does not necessarily** force token issuance to fail, as long as the AS can read the authoritative record back upon introspection per policy.

Conversely, if the system has only Redis as its source of truth, a Redis write failure is a **token storage failure**, and the token cannot safely be returned as persisted.

## 8. Reading Metadata from Cache During Introspection

The RS calls the AS to verify an opaque access token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_9v8_example&token_type_hint=access_token
```

The AS verifies that the **introspection caller is authenticated and authorized** before providing metadata. Then the AS may fetch the record from the cache token store.

### 8.1. Cache Hit

- Verify the entry comes from the right namespace/token kind/issuer.
- Verify the entry is within **cache TTL** and has a valid schema/version.
- Verify the token is **unexpired**, not before `not_before`, and not marked revoked.
- Verify grant/client/tenant state per policy; if that data updates dynamically outside the cached record, an appropriate read/invalidation mechanism is required.
- Return only metadata **permitted for disclosure** to the calling RS.

### 8.2. Cache Miss

- Query the authoritative token store; never treat a cache miss as meaning the token is valid.
- No record or inactive record → AS returns `active=false` per contract.
- Valid record → metadata may be cached under a bounded TTL.
- If the authoritative store errors and no trusted entry exists, the AS **must not default to `active=true`**.

### 8.3. Response to the Resource Server

When valid, the AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

When no longer acceptable:

```json
{
  "active": false
}
```

Under **RFC 7662**, `active` is the required field; `scope`, `aud`, `iss`, `exp`, and other metadata are optional. The AS may filter metadata by introspection client permissions.

**Important:** The AS should not cache a single `active=true` JSON introspection response and serve it **verbatim to every RS** if metadata/visibility depends on **which RS is calling**. Cache the **internal token record**; then apply query permission checks and response filtering per introspection caller.

## 9. Compute `active` from Real State, Not from a Cache Hit

A dangerous implementation bug:

```text
if cache.contains(token):
    return {"active": true}
```

Wrong because the cache may still contain expired, revoked, or grant-invalidated records. **Having an entry** does not mean **the token is active**.

### 9.1. State Evaluation Pseudocode

```text
function evaluateActive(record, now, policy):
    if record is null:
        return false
    if record.tokenKind != "access_token":
        return false
    if record.revokedAt is not null:
        return false
    if record.notBefore is not null and now < record.notBefore:
        return false
    if now >= record.expiresAt:
        return false
    if not grantClientTenantStateIsAcceptable(record, policy):
        return false
    return true
```

This is pseudocode. Conditions such as Client/grant state can be kept in cache with appropriate versioning/invalidation or may require reading another source. Never assign `active=true` merely because `status="ISSUED"` if `exp` has already passed.

### 9.2. Cache Entry TTL Is Not Token TTL

Suppose a token is issued at 10:00 with `expires_at=10:05`, and the AS caches metadata at 10:01 with a 30-second TTL. The cache expires at 10:01:30, **not** the token at that time.

If a cache entry is created at 10:04:58, the token has only 2 seconds left; you must not keep an `active=true` conclusion for another 30 seconds and use it until 10:05:28.

Principle:

```text
remaining = token_expires_at - now

positive_cache_ttl = max(
  0,
  min(policy_cache_max_ttl, remaining - safety_margin)
)
```

Even if the cache engine allows keeping records longer for cleanup/auditing, **authorization logic must still check `expires_at` on every use**. Redis TTL is a memory management mechanism; token expiration is a security rule.

### 9.3. `EXPIRE` and Time Precision

Redis has TTL/expiration mechanisms, yet physical deletion can happen via lazy/active expiration. Do not use “the record still appears in a snapshot/DB” to infer that the token is active.

When timestamps are in epoch **seconds**, convert explicitly to the unit required by the Redis/TTL storage API; avoid bugs like setting `PX 300` (300 **milliseconds**) when policy intends 300 **seconds**.

## 10. Cache-Aside and Race Conditions During Revocation

Cache-aside looks simple:

```text
record = cache.get(key)
if record == MISS:
    record = database.get(key)
    cache.set(key, record, ttl)
return record
```

However, under concurrent revocation, the cache can **re-write stale state** after an invalidation event arrives.

### 10.1. A Typical Race

```text
T0  AS Node A cache miss; bắt đầu đọc DB, thấy token active v=4.
T1  AS Node B revoke token; DB commit revoked v=5.
T2  Node B xóa cache entry / phát invalidation.
T3  Node A hoàn tất đọc v=4 và ghi lại active vào cache.
T4  Introspection mới lấy v=4 từ cache, trả active=true.
```

**Merely deleting the cache on revocation does not solve the race above.** If the positive cache TTL is 60 seconds, a newly revoked token could be reported active by the AS for a significant duration.

### 10.2. Mitigation Mechanisms

Depending on the SLO level, combinations can include:

- **Monotonic version:** every state change increments `state_version`; cache rejects overwrites with lower versions.
- **Tombstone/revocation marker:** keep a revoked marker long enough to block stale active entries; markers must have reliable ordering.
- **Atomic compare-and-set (CAS):** write cache with version/epoch checks instead of a blind `SET`.
- **Durable invalidation event:** deliver via replayable outbox/stream with idempotent consumers; do not rely solely on best-effort pub/sub when fast blocking is required.
- **Short bounded TTL:** narrows the error window when events are delayed/lost.
- **Authoritative check for sensitive actions:** if near-instant revocation is required, the read path forces checking a stronger state source or a sufficiently reliable online mechanism.

**Note:** Simply adding a `state_version` field to the value does not automatically guarantee safety. There must be an **authoritative version/epoch source that stale entries cannot roll back**, and compare/update operations must preserve ordering in multi-node/multi-region models.

## 11. What Write Ordering Changes Does Token Revocation Require?

Revoking a token under RFC 7009 renders the token no longer accepted by the AS before its natural expiration (when supported by the AS and the token falls within an eligible revocation scope).

A conceptual flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Security Service
    participant AS as Authorization Server
    participant DB as Authoritative Store
    participant K as Token Store Cache
    participant RS as Resource Server
    C->>AS: Revoke access token/grant
    AS->>DB: Ghi trạng thái revoked và version mới
    DB-->>AS: Commit thành công
    AS->>K: Invalidate / ghi tombstone với version mới
    AS-->>C: Phản hồi revocation theo giao thức
    RS->>AS: Introspection sau revocation
    AS->>K: Đọc entry (có kiểm version/marker)
    AS-->>RS: active=false
```

In distributed systems, **never claim** a revoke response guarantees all RSs stop accepting the token immediately. You must account for:

1. Has authoritative state committed?
2. Is the cache at the AS stale?
3. Does the introspection cache at the RS still hold `active=true`?
4. Are there multiple regions/replicas that have not yet seen the revocation?
5. Are requests already authorized before revocation still in flight?

### 11.1. Delete the Entry or Write a Tombstone?

| Approach | Benefit | Limitation |
|---|---|---|
| **Delete cache entry** | Simple, re-reads authoritative DB next time. | Races can rewrite stale active entries; DB load spike on cache miss. |
| **Tombstone `revoked=true`** | Negative marker blocks many stale writes; can carry a version. | Must manage retention duration, write ordering, and marker reliability. |
| **Version/epoch validation** | Prevents stale records from overwriting newer ones if CAS is right. | Requires an authoritative version source and atomic update mechanism. |
| **Online authoritative revocation check** | Reduces reliance on stale cached data. | Increases latency, load, and backend dependency; requires appropriate HA. |

### 11.2. How Long Should a Revocation Tombstone Live?

If a token has an explicit `expires_at`, the tombstone usually needs to live **at least long enough to block stale active entries throughout the entire window the token could still be valid**, plus an appropriate margin for replication/recovery per policy. At the same time, do not hold sensitive info indefinitely: design retention based on risk, audit, and legal requirements.

Not every system needs per-access-token tombstones: you can revoke by **grant/client epoch**, token family, or aggregate-level versioning. You must prove all verification paths read and respect that signal.

## 12. Cache TTL, Token Expiration, and Renewal Deadlines

Three key timelines:

| Axis | Meaning | Example |
|---|---|---|
| **Access token lifetime** | How long a token issued by the AS can remain valid at maximum. | 300 seconds. |
| **AS cache TTL** | How long a metadata copy in the token-store cache can be used before re-verifying against the source. | 10 seconds. |
| **RS introspection cache TTL** | How long the RS keeps `active`/metadata results from the AS. | 5 seconds. |

The two cache TTLs can be independent. **Do not mechanically add them together into an exact guarantee** of revocation latency; it depends on when entries were created, races, replication, and invalidation strategies. Still, when both cache layers lack invalidation, they can produce a **delayed revocation window longer than either TTL alone**.

### 12.1. Illustrating Lag Across Two Cache Layers

Suppose:

```text
10:00:00 AS cache đọc trạng thái active=true, TTL 20 giây.
10:00:01 RS introspect AS, cache active=true, TTL 10 giây.
10:00:05 AS authoritative DB ghi revoked.
10:00:11 RS cache hết hạn, gọi AS.
10:00:11 AS cache vẫn active=true (nếu không invalidated).
10:00:11 RS lại cache active=true, TTL 10 giây.
10:00:20 AS cache hết hạn và lần đọc kế tiếp thấy revoked.
10:00:21 RS cache mới hết hạn, gọi AS và thấy active=false.
```

These timestamps illustrate one **two-tier staleness scenario**, not an SLA formula for every system. In an architecture with proper invalidation, the RS may block faster. In an architecture with races or dropped events, the time may be longer than expected.

### 12.2. Revocation SLO Is an Architectural Requirement

If the product requires **RSs to stop accepting an access token within at most 5 seconds** after a confirmed revocation event, you must check **end-to-end**. A 20-second AS cache plus a 10-second RS cache without strong invalidation usually fails that goal.

Measure from the commit event at the authoritative store to actual request outcomes at RSs, across all nodes/regions. Do not measure only Redis cache eviction and declare “instant revocation”.

### 12.3. Do Not Extend Tokens on Backend Errors

When AS/DB/Redis encounters an error, do not increase `expires_at` or revive expired `active=true` entries to rescue availability. **Expiration, revocation, and security policies are boundaries**, not cache parameters to tweak arbitrarily.

## 13. Negative Caching: When a Token Is Not Found or Inactive

A **negative cache** temporarily stores decisions not to accept a token, such as when the DB has no record or the record is expired.

### 13.1. Why Might It Be Needed?

Attackers can send large numbers of random Bearer strings to force RSs to call introspection and the AS to repeatedly hit the database. A short negative cache can reduce repeated lookups for the same invalid token.

However, there are risks:

- **Cache flooding:** every random token creates a new key, consuming memory.
- **Information leak:** logs or keys contain raw tokens.
- **False negative:** races when a token was just issued and is not yet visible on a replica/cache, or a new record appears after negative caching.
- **Misclassifying system errors:** a database timeout is not proof a token does not exist.

### 13.2. Valid and Invalid Negative Caching

| Scenario | Safe to negative-cache? | Notes |
|---|---|---|
| Authoritative store confirms token does not exist | Possibly, with very short TTL and key count cap. | Should not disclose whether a token existed to unauthorized parties. |
| Token has expired | Possibly, with appropriate retention. | Do not turn clock errors into indefinite conclusions. |
| Token was revoked | Can store more durable negative tombstone/version per policy. | Must guard against stale positive writes. |
| Authoritative DB timeout | **Do not treat as token inactive by default.** | This is an unverifiable error. |
| Redis cache miss | **No.** | A cache miss requires reading the authoritative source. |
| Introspection client unauthenticated with AS | **No.** | Never evaluate a token before authenticating the caller. |

### 13.3. Protecting the Memory Budget

Set limits on negative entry counts, value sizes, short TTLs, admission policies, and rate limiting. In many cases, **filtering malformed requests, rate limiting, and circuit breakers** are more effective than creating cache keys for every random token string.

## 14. Refresh Token Storage and Rotation Demand Stronger Consistency

**Refresh tokens** are not used to call RSs. Clients use them at the token endpoint to request new access tokens. Therefore, caching refresh token data has different requirements from access token lookup caching.

### 14.1. Never Process Rotation Based on Stale Cache

With **refresh token rotation**, the AS can invalidate the old refresh token as soon as a new refresh token is issued. If two concurrent requests both see `refresh_token_A` as active from cache, both could be accepted and issue two new token branches contrary to policy.

A workflow requiring atomicity:

```text
Input:
  refresh_token_A, client_id, current_grant_state

Within authoritative transaction or atomic state transition:
  lock/compare token A status and version
  verify A is current and not used/revoked
  mark A as consumed
  generate successor token B and link to family
  commit new state atomically

After commit:
  publish state/invalidation changes
  respond with newly issued token(s)
```

Depending on the AS, Clients may retry due to lost responses, triggering reuse warnings; thus, design **concurrency, idempotency, and replay detection** per the security profile. Never disable rotation or re-accept a consumed token just because a cache operation failed.

### 14.2. When the Cache Fails During Refresh

If refresh token state cannot be verified/committed from a trusted source, the AS must not issue new tokens by relying on a stale `active=true` cache. Errors should follow the token endpoint contract, and Clients should do bounded retries; do not assume every `invalid_grant` error is a Client credential fault.

### 14.3. Access Tokens and Refresh Tokens Do Not Share a Cache Policy

| Criterion | Access token lookup | Refresh token rotation |
|---|---|---|
| Query type | Mostly read for introspection/verification. | Read **and mutate state** with single-use requirements. |
| Can TTL be kept short? | Yes, per revocation policy. | Auxiliary metadata can be cached, but cannot replace atomic authoritative checks. |
| Consistency level | Must meet staleness bounds and revocation SLO. | Must prevent double-use/replay, usually with atomic state transitions. |
| Cache miss | Read authoritative store. | Read/lock/commit authoritative state. |
| Stale cache | Can falsely report active after revocation. | Can generate **two successor tokens** or miss replay detection. |

## 15. Implementation with Redis: Principles and Examples

Redis is a popular choice for token-store caches due to fast access and TTL support. However, Redis **does not automatically provide the consistency of the source database**, even though it offers atomic single-key commands.

### 15.1. Example Cache Entry Metadata

```text
Key:
  token-state:v3:issuer-main:<hmac-digest>

Value:
  {
    "kind": "access_token",
    "expires_at": 1893456000,
    "revoked_at": null,
    "state_version": 6,
    "scope": ["tasks:read"],
    "aud": ["https://tasks-api.example.com"]
  }

Cache TTL:
  min(configured_max_ttl, token_remaining_lifetime)
```

**Do not put raw bearer tokens into keys or values** unless a special security model requires it and has been reviewed. Sensitive metadata stored in values must have restricted access and appropriate retention.

### 15.2. Illustrative TTL Commands

```text
# Pseudocode Redis CLI, không chạy trực tiếp với token thật.
SET token-state:v3:issuer-main:<digest> <serialized-metadata> EX 10
TTL token-state:v3:issuer-main:<digest>
DEL token-state:v3:issuer-main:<digest>
```

- `EX 10` is a **10-second** TTL.
- `PX 10` is a **10-millisecond** TTL, not 10 seconds.
- `DEL` deletes an entry, yet **does not automatically block** an in-flight cache miss reading an old active record and rewriting the entry.
- `TTL`/`PTTL` checks the entry's deadline; it does **not** replace the token's `expires_at`/`revoked_at`.

Redis commands are **syntax and TTL-thinking illustrations**, not an end-to-end revocation solution. Production needs TTL computation, validation, versioning, and error handling.

### 15.3. Redis Eviction Policy

When Redis runs out of memory, the eviction policy may remove cache entries **before TTL**. If the authoritative DB is healthy, this is typically a cache miss and the AS reads the DB and can repopulate the entry.

If Redis is the **sole token store**, eviction can lose token state unrecoverably. The system must decide memory/durability policies as an **authoritative security store**, never treating eviction as harmless.

### 15.4. Redis Replication Does Not Mean Strong Consistency

A successful write on primary does not guarantee all replicas immediately hold the revoked state; reading from a lagging replica can see stale active entries. When strict revocation SLOs are needed, analyze replication/failover and read-routing. Do not treat `WAIT` or replication acknowledgments as absolute consensus/durability guarantees beyond operational specs.

## 16. Distributed Deployments, Multi-Region, and Preventing Stale Data Resurrection

For ASs deployed across multiple zones/regions, the token store may have replicas and caches in each region. Network lag, failover, and conflict resolution directly impact token evaluation.

### 16.1. Three Common Sources of Staleness

1. **Stale cache:** old entry still within TTL that has not received invalidation.
2. **Stale replica:** cache miss where the DB read replica has not yet seen the revocation write.
3. **Stale response:** a read started before revocation finishes after the event and overwrites fresh cache.

When measuring “AS introspection after revocation”, test **all read paths** a load balancer may choose, not only the endpoint pointing at the node that just wrote the revocation.

### 16.2. Synchronization Strategies

- Intentionally partition tokens by issuer/tenant/region; sensitive tokens may need routing to the authoritative source.
- Use a **monotonic version or revocation epoch** at the authority; consumers must not apply older versions.
- Invalidation events should have **durable delivery, retries, and idempotency** when strict SLOs are required.
- The outbox pattern can keep events in the same transaction as state changes, then publish/replay to cache consumers.
- Short TTLs help bound stale data when events are lost, but **cannot compensate** for an inconsistent source of truth.
- When required consistency cannot be achieved, **fail closed** instead of accepting untrustworthy stale active state.

### 16.3. Recovery and Rollback

Restoring backups can revert previously revoked token records to active if only an old snapshot is restored. Processes are needed to preserve/reapply revocation logs, token family states, epochs, or reject tokens whose state cannot be proved.

**Never assume “restore succeeded” means old tokens can be safely accepted.** Recovery must test expired/revoked cases to avoid resurrecting tokens.

## 17. When the Token Store Cache or Database Fails

It is critical to distinguish **cache unavailable** from **authoritative state source unavailable**.

| Incident | Cache/store topology | Appropriate behavior |
|---|---|---|
| Redis cache timeout, DB healthy | DB is the source of truth. | Bypass cache, read DB under timeouts/circuit breakers; write cache later if safe. |
| Cache miss, DB healthy | Authoritative DB. | Read DB, verify state, may populate cache with bounded TTL. |
| Cache miss, DB error | No authoritative evidence. | Do not return `active=true`; fail closed per policy. |
| Positive cache hit, DB error | Cache currently holds metadata. | Use only if **policy permits** and entry remains trusted/within TTL/SLO; do not extend stale-on-error. For hard-revocation SLAs, may need to reject. |
| Redis itself is the authoritative store and unavailable | No fallback source store. | Do not evaluate tokens by guesswork; fail closed, trigger DR/HA. |
| L2 cache holds stale `active=true` after revoke | Invalidation/consistency failure. | Prevent stale data from overwriting newer versions; apply TTL, markers, authoritative checks. |
| RS introspection cache miss and AS error | RS has no proof of validity. | RS fails closed; appropriate `5xx` API error, never assume token valid. |

**Fail closed** means not permitting protected requests when valid proof is absent. Not **every error must return `401 invalid_token`**: an AS timeout/5xx means “unverifiable”, distinct from a token being `active=false`.

### 17.1. AS Introspection Failure: Do Not Return `active=false` If the Token Could Not Be Checked

RFC 7662 describes `active=false` as the AS's conclusion that the token is inactive. If the authoritative store is completely unresponsive, the AS lacks sufficient evidence to evaluate. The design should respond with an **appropriate service error** and clear telemetry, never caching `active=false` as if it verified the token does not exist.

### 17.2. How Should the RS Respond?

When the RS calls introspection:

- Successful HTTP with `{"active":false}` → token rejected, typically `401 invalid_token` at the API.
- Successful HTTP with `{"active":true}` and trusted metadata → proceed to check audience, scope, lifetime, and data permissions.
- HTTP timeout/401 from bad RS credentials/5xx/malformed JSON → **no verification result yet**; without a valid RS cache, fail closed and return a service error such as `503` when appropriate.

Never forward internal AS errors/credentials, token store details, or stack traces to the calling API Client.

## 18. Protecting Cache Token Store Data

Security metadata caches should not be treated as “temporary and therefore unimportant”. Key requirements:

### 18.1. Permissions and Access Channels

- Redis/DB must only be reachable from trusted networks; ACLs and service identities restricted by function.
- Use TLS over the network, including between cache nodes if supported and required by infrastructure.
- Protect Redis/DB credentials in a secret manager; enforce rotation and auditing.
- Encryption at rest or storage protections per data classification/architecture.
- If multiple tenants share Redis, design logical/physical partitioning aligned with risk.

### 18.2. Data Minimization

- Cache **only metadata needed** for the read path; do not cache raw refresh tokens or Client secrets in easily readable structures.
- Avoid putting `sub`, `username`, full introspection requests/responses, and raw tokens into logs.
- If request correlation is needed, use IDs or controlled keyed digests, never raw tokens as labels.
- Consider retention periods and personal data deletion rights; TTL does not replace all data governance requirements.

### 18.3. Protecting the Cache from Untrusted Input

- Limit Bearer token length, request sizes, introspection bodies, and processing times.
- Compute cache keys deterministically without letting callers control unapproved namespaces/issuers.
- Apply rate limits and admission policies to stop attackers from flooding negative cache with junk tokens.
- Never deserialize untrusted objects in ways that could execute code or exhaust resources.
- Validate entry schema/version before use; never trust malformed cache values as active tokens.

## 19. Cache Stampedes, Hot Keys, and Performance Optimization

In large systems, many requests may introspect the same token simultaneously, or thousands of tokens may expire from cache at once.

### 19.1. Cache Stampede

Suppose one token is used by 100 concurrent requests; when the cache entry expires, all 100 read the DB at once. Mitigations include:

- **Single-flight/request coalescing:** one authoritative read per key; other requests wait for the result within an allowed deadline.
- **Controlled TTL jitter:** avoids simultaneous expiration of many entries, without ever exceeding token expiration or the revocation SLO.
- **Bounded concurrency:** caps concurrent DB reads and queue lengths.
- **Backpressure:** shed input load, timeouts, and circuit breakers.
- **Batch reads** when appropriate, without mixing tokens across issuers/tenants or skipping permission checks.

If using a **lock** to prevent stampedes, the lock only aids performance; it must never serve as the sole correctness mechanism for refresh token rotation. A lock timeout does not mean a token is valid.

### 19.2. Hot Keys

A service-to-service token may be used heavily. L1 caches reduce Redis calls and RS introspection caches reduce AS calls. Yet if every layer caches `active=true` too long, revocation SLOs can break. Optimize for **latency + consistency + security**, not hit rate alone.

### 19.3. Keep Metadata Values Small

Shrink cache entries by storing only data needed for token evaluation. Do not cache full user profiles, permission matrices, or audit histories in each token entry unless required; such dynamic data has its own lifecycle/invalidation.

## 20. Capacity Planning: Load Measurement and Memory Estimation

The following calculations are **operational estimates**, not OAuth standard numbers.

Suppose:

```text
Introspection traffic tới AS:      10 000 req/s
Token-store cache hit rate:        90%
DB lookup rate ước tính:           ~1 000 req/s
Cache metadata payload trung bình: 500 bytes
Số entry đang giữ:                 1 000 000
Chỉ riêng serialized payload:      ~500 MB
```

**500 MB is only theoretical payload size**, excluding keys, allocator metadata, Redis object overhead, replication, indexes, persistence, fragmentation, or headroom requirements. Measure on real data/Redis versions.

When cache hit rate is high yet revocation latency exceeds targets, **do not raise TTL to chase hit-rate KPIs**. Optimize invalidation/consistency architecture or authoritative query costs instead.

### 20.1. Approximate Formulas

```text
miss_rate = 1 - hit_rate
authoritative_read_rps ~= cacheable_read_rps * miss_rate

approx_payload_bytes = avg_entry_payload_bytes * entry_count
actual_memory = approx_payload_bytes + cache_implementation_overhead
```

These formulas assume relatively independent requests; stampedes and key distributions can push actual DB reads well above estimates. Load tests must model realistic **hot/cold token distributions, refreshes/revocations, and cache flushes**.

## 21. Observing and Alerting on the Cache Token Store

Metrics should be separated between **AS token-store cache** and **RS introspection cache**:

| Group | Suggested metric | Why it matters |
|---|---|---|
| AS Cache | `token_store_cache_hit_rate` / miss rate | Evaluates database load reduction. |
| AS Cache | Lookup p50/p95/p99 | Detects latency, contention, network overhead. |
| Authoritative store | Read/write latency and error rates | Pinpoints bottlenecks in the source of truth. |
| Invalidation | Event success, failure, retry, and lag counts | Evaluates freshness after revocation. |
| Version | Stale write/old version detection counts | Verifies race-prevention mechanisms. |
| Revocation | Time from AS revocation commit → AS returning inactive | Measures lag inside the AS tier. |
| End-to-end | AS revocation commit → RSs stopping acceptance | Measures the actual security SLO. |
| Token time | Cases where cache entries exceed expiration | Catches TTL/clock bugs. |
| Negative caching | Key count, hit rate, evictions, and saturation | Detects cache flooding. |
| RS introspection | Hit/miss, timeouts, `active=false` rate | Distinguishes AS load from invalid tokens. |
| Infrastructure | Memory, evictions, replication lag, failovers | Detects data loss/staleness risks. |
| Security | Cross-tenant/issuer partition errors | Prevents token substitution and metadata leaks. |

Event logs may include **request ID, operation, outcome, issuer partition, cache layer, state version, latency, and reason code**. Never log raw access/refresh tokens, HMAC keys, or DB/Redis credentials. For `sub`, `jti`, and tenant ID, record only when policy allows and never create unbounded-cardinality metric labels.

### 21.1. Alert on Security Goals, Not Just Uptime

An AS that returns `active=true` fast but mistakenly allows a revoked token can be more dangerous than an AS temporarily returning errors because it cannot verify. Alert on:

- Revocation SLO breaches.
- Increases in stale version overwrites or out-of-order invalidations.
- Expired cached data still being served.
- Failover/restore resurrecting revoked tokens/grants.
- RS or issuer/tenant metadata responses violating contracts.
- Unusual failures on authenticated introspection calls.

## 22. Case Study: Tasks API System with a Cache Token Store

### 22.1. Context

Illustrative system:

- AS: `https://auth.example.com`.
- Tasks API: `https://tasks-api.example.com`.
- Billing API: `https://billing-api.example.com`.
- Authoritative token store: database holding access token, grant, and refresh token state.
- AS uses Redis to cache token metadata for **up to 15 seconds**.
- Tasks RS caches introspection for **up to 5 seconds**.
- Access tokens have an illustrative lifetime of **300 seconds**.
- AS issues opaque tokens; each RS introspects with its own credentials.

### 22.2. Normal Flow

1. `tasks-web` receives an access token from the AS with `aud=tasks-api`, `scope=tasks:read`, `exp` in 300 seconds.
2. AS commits the record and may populate a Redis entry with a 15-second TTL.
3. Client calls `GET /tasks`.
4. RS introspects over HTTPS; AS reads cache if the entry is valid and checks token state.
5. AS returns `active=true` with trusted metadata.
6. RS checks issuer/audience/scope/project permissions; introspection result may be cached for 5 seconds.
7. Client receives data **only for permitted tasks**.

### 22.3. Token Is Revoked

Suppose the AS revokes the token at 10:00:07. If the AS only deletes the Redis entry and a stale read writes active back at 10:00:08, subsequent introspections may wrongly report the token active. If the RS still caches `active=true`, requests might not even touch the AS.

**Fix:** commit revoked state, use versioning/tombstones or guaranteed rechecks, reliable invalidation, bounded two-layer TTLs, and end-to-end tests. Seeing the Redis entry deleted alone is not proof the token is no longer accepted across all APIs.

### 22.4. AS Cache Unavailable

If Redis fails while the authoritative DB is healthy, the AS can bypass cache and read the DB. This preserves correctness while increasing DB load; the system needs timeouts, connection pools, and rate limits. If the DB also fails, the AS has no fresh verification source and **must not return `active=true` by guesswork**.

### 22.5. Same Token Calls Billing API

Even though the AS caches accurate metadata and the token is `active=true`, the Billing API must reject it because `aud` is only Tasks API. **The cache token store does not replace audience validation.** Likewise, a `tasks:read` token cannot delete tasks without `tasks:delete`.

### 22.6. Concurrent Refresh Rotation

Two Client pods simultaneously use the same refresh token to request a new access token. Even if both read metadata from Redis cache showing it is still active, the AS must use an **atomic authoritative state transition** so only one operation succeeds per policy; the other request must be handled properly rather than letting both consume the old token along two independent branches.

## 23. Cache Token Store Test Matrix

| Group | Scenario | Expected result |
|---|---|---|
| Issuance | AS commits token then populates cache. | RS introspecting right after issuance gets consistent results per policy. |
| Issuance failure | DB commit fails, cache write succeeds or did not happen. | Token not returned as issued; uncommitted entry never treated as active. |
| Cache hit | Token active, entry valid. | Correct metadata; AS still checks expiry and required state. |
| Cache miss | DB record active. | Reads DB and returns accurate metadata, may populate cache. |
| Unknown token | Authoritative DB has no record. | `active=false`, no positive state returned. |
| Token expired | Cache entry remains but `expires_at` passed. | `active=false`, lifetime not extended. |
| Token revoked | DB revoked, cache invalidated. | Introspection returns `active=false`. |
| Stale write race | Active read started before revoke and wrote after invalidation. | Version/tombstone prevents recreating stale active per policy. |
| Lost invalidation | Event fails to reach one node. | Fallback TTL/recheck bounds staleness within committed SLO. |
| AS L1 stale | Pod A revoked, pod B still holds active in L1. | Never accepted beyond SLO. |
| Multi-region lag | Replica has not received revoked version. | Does not report active contrary to policy; routing/recheck meets consistency requirements. |
| Cache TTL > token remaining | Token has 3 seconds left, cache configured for 30 seconds. | Positive state not used beyond 3 seconds. |
| Wrong Redis unit | `PX` used instead of `EX`. | Test detects abnormal TTL. |
| Negative cache on unknown | Repeated random tokens. | Reduces DB reads with bounded memory; no raw tokens leaked. |
| Negative cache on outage | DB timeout. | **Does not** create `active=false` as a verified decision. |
| Key collision/partition | Token from another tenant/issuer. | Metadata not reused across trust domains. |
| HMAC key rotation | Cache key version changes. | Proper cache miss/reload; no raw token exposure needed. |
| Redis eviction | Entry disappears before TTL. | Re-reads authoritative DB; never grants access from a cache miss. |
| Redis unavailable | DB still healthy. | AS safely bypasses cache, with alerts and load limits. |
| Database unavailable | Cache miss. | Cannot verify; fail closed. |
| DB unavailable/cache hit | Unexpired positive cache exists. | Used only per consistency/revocation SLO policy; no out-of-policy stale-on-error. |
| Backup restore | Snapshot from before revocation. | Revoked tokens do not resurrect thanks to revocation log/epoch/recovery policy. |
| Refresh rotation | Two concurrent requests consume old token. | Never issues two invalid successors; replay checks active. |
| Grant revocation | Revoking a grant affects multiple access tokens. | Introspection of each token reflects grant state per policy/cache. |
| RS cache | RS still holds active when AS already revoked. | End-to-end blocking latency stays within SLO. |
| Audience mismatch | Tasks token sent to Billing. | Billing rejects even if AS hits cache with active=true. |
| Scope insufficient | Read token used on delete API. | RS returns `403 insufficient_scope` when token is valid yet lacks scope. |
| Introspection auth failure | Bad RS credential. | AS rejects caller; RS fails closed, does not assume token revoked. |
| Cache flooding | Large volume of random opaque tokens. | Rate limits/admission/memory budget prevent DoS. |
| Observability | Revocation/cache lag errors occur. | Metrics/correlation IDs exist without logging secrets. |

### 23.1. Test Concurrency Instead of Only the Happy Path

Races worth simulating in a controlled way:

```text
Test A:
  pause DB read sau khi lấy active v=4
  revoke token và commit v=5
  invalidate cache
  resume DB read v=4 -> thử cache write
  assert cache không hồi sinh v=4

Test B:
  2 refresh requests cùng version token
  assert một atomic transition đúng policy
  assert reuse/replay được xử lý và audit

Test C:
  AS cache TTL 15 giây, RS cache TTL 5 giây
  revoke token ở các offset khác nhau
  đo thời điểm mỗi RS từ chối thực tế
```

Tests that only verify “`GET` after cache hit is faster than DB” without testing revocation/expiry/concurrency are insufficient to claim a cache token store is secure.

## 24. Design Review Checklist

When reviewing a token storage architecture, ask:

1. **Where is the source of truth?** Database, authoritative Redis, or token state service? What will a cache miss read?
2. **How are tokens stored/looked up?** High-entropy opaque values, digests/HMACs, issuer/tenant key namespaces, no raw token leaks?
3. **At issuance:** is state committed before the response? Can other replicas/AS nodes introspect immediately?
4. **On cache hit:** does the AS check `expires_at`, `revoked_at`, grants, and policies, or trust entry existence alone?
5. **On revocation:** are there commits, versions/tombstones/invalidation, and protections against stale writes?
6. **Cache TTL:** is it capped by expiration and the revocation SLO? Are seconds/milliseconds used accurately?
7. **L1/L2 caches:** does invalidation reach all pods/regions? If events drop, what is the fallback?
8. **Refresh tokens:** are rotation and replay detection atomic? Is stale cache ever used to decide?
9. **Negative caching:** could outages be mistaken for inactive, or is it vulnerable to cache flooding?
10. **Cache outage:** can it bypass to the source of truth? When the source of truth fails, how does it fail closed?
11. **Backup/restore:** is revoked state preserved, preventing tokens from resurrecting?
12. **RS introspection cache:** do TTLs and audience/scope checks slow revocation beyond commitments?
13. **Observability:** do you measure AS revoke → RS reject, cache lag, stale versions, and schema errors?
14. **Cache security:** have ACLs, TLS, secrets, retention, log redaction, and tenant partitioning been verified?

Checklists are review tools, not a single mandatory storage design. Architectures can vary, yet **security properties must be proven through behavior and testing**.

## 25. Common Confusions

| Confusion | Correct understanding |
|---|---|
| “Having Redis means having a cache token store.” | Redis can be a cache or an authoritative store; its role must be explicitly defined. |
| “A cache hit means the token is active.” | The token must also satisfy expiry, revocation, grant, and policy checks. |
| “Redis TTL equals token lifetime.” | Cache TTL bounds copy freshness; token expiration is the validity boundary. |
| “Just `DEL` on revocation and you're done.” | Stale in-flight reads can write active back; race protections are needed. |
| “AS cache and RS cache are the same cache.” | They sit at different tiers with different TTLs and permissions. |
| “No cache entry means the token doesn't exist.” | With cache-aside, you must read the authoritative store. |
| “DB timeout means the token is inactive.” | That is a verification error, not proof the token is invalid. |
| “Keeping stale active cache when the backend dies harmlessly boosts availability.” | Can exceed TTL/revocation SLOs; never serve stale-on-error outside policy. |
| “A future `exp` guarantees the token is valid.” | The token could be revoked, wrong audience, or missing scope. |
| “Longer negative caching is always better.” | Can cause false negatives, cache flooding, and consistency bugs. |
| “Refresh rotation just needs setting cache `used=true`.” | Requires atomic authoritative state transitions and anti-replay. |
| “Redis replicas always see revocations immediately.” | Replication/failover can lag; consistency must be designed. |
| “Backup restores do not affect tokens.” | Can lose revoked state if recovery mechanisms are missing. |
| “Just raising cache TTL makes the system optimal.” | Hit rate rises, but revocation lag and security risk also increase. |
| “Caching metadata removes the need for RS audience/scope checks.” | RS must still verify audience, scope, and business permissions per request. |

## 26. Self-Check Questions

**1.** An AS has a token database as its source of truth, and Redis only caches metadata for speed. On a Redis cache miss, what should the AS do?  
**Answer:** Read the record from the authoritative database, check state, and optionally populate cache; never infer active/inactive from a miss alone.

**2.** Redis still holds a token entry, yet `expires_at` has passed. May introspection return `active=true` because the cache still has TTL?  
**Answer:** No. Token expiration is a security limit; caches must not extend validity.

**3.** The AS committed revoked in the DB and deleted the Redis key, yet a read started earlier writes active back into Redis after deletion. What bug is this?  
**Answer:** A stale-write race after invalidation. Version/tombstone/CAS or rechecking the authoritative source per SLO is needed, not `DEL` alone.

**4.** RS caches introspection for 10 seconds, AS caches token metadata for 20 seconds. Can it be claimed every revocation takes effect system-wide within at most 10 seconds?  
**Answer:** No. Multiple cache layers and timing can cause multi-step staleness; tests must measure AS commit revoke → RS rejection across all read paths.

**5.** The AS returns `active=false` when no token exists in the authoritative store. Should an AS DB timeout similarly return `active=false`?  
**Answer:** Do not treat an outage as proof a token is inactive. Return an appropriate service error, and fail closed at the RS when lacking valid cache.

**6.** Two refresh requests both use token A and both read `active=true` from cache. Can both issue the next refresh token?  
**Answer:** Not under safe rotation. Atomic state transitions/compare-and-swap from the authoritative source are required to prevent double use and enforce replay detection.

**7.** Redis is the sole place storing tokens. When Redis loses data due to eviction, can Redis be called a cache and the loss ignored?  
**Answer:** No. Redis is acting as the authoritative token store; durability, recovery, and fail-closed behavior must be addressed.

**8.** A token has the right audience and is active, yet its scope is only `tasks:read`; the Client sends `DELETE /tasks/42`. Can the cache permit it?  
**Answer:** No. Caches only accelerate metadata/state. The RS must still verify the operation's scope and object/tenant permissions.

**9.** A Redis key uses the raw Bearer token. Why is this dangerous?  
**Answer:** Tokens can leak into logs, snapshots, metrics, or admin tools. Use safe digest/HMAC keys and protect cache values/credentials.

**10.** After restoring a DB snapshot from before revocation, an old token is marked active. What does the system need?  
**Answer:** Mechanisms to recover revocation logs/tombstones/versions/epochs or fail closed on unprovable state, avoiding resurrecting revoked tokens.

## 27. Standards and Related References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): issuing access/refresh tokens, scopes, Client authentication, and token lifetimes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): using Bearer tokens at RSs, token protection, and `invalid_token`/`insufficient_scope` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint, `active`, and metadata. This standard does not require the AS to use Redis or a specific database.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): early token revocation and consistency design requirements across state layers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): comparing JWT access token metadata/verification with opaque tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target audiences/resources the AS must bind when issuing tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token management, refresh rotation, and OAuth risk-mitigation practices.
- [Redis documentation — Key expiration](https://redis.io/docs/latest/develop/use/keyspace/): managing key expiration, TTLs, and operational impacts. Redis specs only cover storage behavior and **do not replace** OAuth token validation.

**Conclusion:** A cache token store at the Authorization Server reduces opaque token lookup latency, yet must be designed as a **bounded copy of authoritative state** — or operated as a true authoritative store if that is Redis's role. On every introspection, the AS must evaluate **expiration, revocation, grants, and metadata**, never relying on a cache hit to declare a token active. Invalidation must prevent races and replication lag; refresh rotation requires atomic state transitions; cache outages must not compromise the **fail closed** principle. Finally, Resource Servers must still verify **audience, scope, and data permissions**, even when both the AS token-store cache and RS introspection cache are working properly.
