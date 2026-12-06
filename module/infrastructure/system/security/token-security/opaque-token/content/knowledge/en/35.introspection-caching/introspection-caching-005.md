# Invalidation on Revocation

Suppose an **Authorization Server (AS)** revoked an **opaque access token** at 10:00:00. Immediately before that, a **Resource Server (RS)** called introspection per **RFC 7662** and cached the result:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

At 10:00:02, that same token is sent again to the Orders API. If the RS only reads the `active:true` record in the cache without knowing the AS has revoked it, the request **can still pass the token authentication step**. This is the **invalidation on revocation** problem: how to make every token-using path stop trusting an **outdated introspection result**, without turning the event network, cache, or AS into a new bottleneck?

The lesson **“Invalidation on Revocation”** belongs to the **Introspection caching** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its scope is **OAuth 2.0 opaque access token** systems, where the RS verifies tokens via **Token Introspection (RFC 7662)**, checks scope/audience/expiration, and needs to react when a token is revoked per **RFC 7009**. The lesson focuses on **cache correctness**: TTL, push invalidation, deny overlay, event ordering, race conditions, multi-replica/multi-region setups, system failures, observability of revoke-to-deny time, and practical testing. Spring Boot/Spring Security examples target **Boot 3.x / Security 6.x**; check the API for your specific version before applying.

> **Safety principle:** **An `active:true` introspection result is only valid at its point in time and within its freshness bound.** An authenticated, newer revoke signal must **win** over every older allow result. Do not use “the AS is failing” as a reason to accept an expired-TTL entry or ignore a deny marker.

## 1. Three things often conflated

There are three distinct events:

1. **The AS receives a request to revoke** an access token.
2. **The AS has recorded the token state as no longer active** in its authoritative data store.
3. **Every relevant Resource Server and cache has stopped accepting the token**.

They do not happen simultaneously just because an HTTP request returns `200`.

### 1.1. What roles do RFC 7009 and RFC 7662 play?

| Standard/mechanism | What it provides | What it **does not guarantee on its own** |
| --- | --- | --- |
| **RFC 7009 — Token Revocation** | Endpoint for clients to request the AS to revoke a token | Does not automatically clear caches on every RS; does not define event bus invalidation |
| **RFC 7662 — Token Introspection** | RS asks the AS about token status and metadata | Does not define a mechanism to push new state to RS caches |
| **`exp` / token lifetime** | Time when the token expires if provided by the profile | Does not detect early revocation if relying solely on `exp` |
| **Cache TTL** | Limits the age of a cached entry | Does not guarantee immediate awareness of revocation |
| **Push invalidation** | Propagates a state change to caches | Does not automatically guarantee delivery, authentication, ordering, or atomic updates |
| **Deny overlay** | Blocks a token marked as revoked at the RS/cache | Does not replace verifying event source identity or retaining the marker long enough |
| **Domain authorization** | Decides whether a user/client has permission on an object/tenant | Does not automatically know which access tokens the AS has revoked |

**RFC 7009 note:** A successful revocation response, including when the token does not exist per the information-disclosure avoidance mechanism, **is not a confirmation that “all caches have been purged”**. The timing and scope of revoking related tokens also depend on the AS implementation and policy.

### 1.2. “Clearing the cache” is not necessarily complete invalidation

Suppose the system only performs:

```text
cache.evict(token)
```

This makes the current entry disappear. However, if an `active:true` introspection response was sent **before revocation** and arrives late **after eviction**, the handler can write `active:true` back. The token is “resurrected” in the cache.

Therefore, a safe strategy usually requires a **deny marker or fencing state**, not just deleting the key.

## 2. Timeline: a revoked token can still be used

Imagine the RS caches `active:true` for 30 seconds:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser / Attacker
    participant R as Orders Resource Server
    participant C as Introspection Cache
    participant A as Authorization Server

    B->>R: GET /orders, Bearer T
    R->>A: POST /introspect token=T
    A-->>R: active=true, aud=Orders, scope=orders.read
    R->>C: Cache positive T for 30s
    Note over A: Revoke T committed at AS
    B->>R: Replay Bearer T
    R->>C: Lookup T
    C-->>R: Cached active=true
    R-->>B: Request may pass token gate
    Note over R,C: TTL chưa hết / chưa nhận invalidation
```

**Without push invalidation**, the window during which a stale token is accepted after revocation can reach nearly the remaining TTL, not counting clock skew, independent cache layers, in-flight processing time, and inconsistent state sources. If the TTL is improperly refreshed continuously, the stale window can be **larger than the intended TTL**.

### 2.1. Defining “revoke-to-deny”

Some timestamps:

```text
t_request        AS nhận lệnh revoke
t_commit         AS authoritative state ghi token inactive
t_event          Sự kiện revoke được publish
t_delivered_r1   Replica RS-1 áp invalidation
t_delivered_r2   Replica RS-2 áp invalidation
t_next_attempt   Token T được trình lại tại RS-2
t_deny           RS-2 bắt đầu từ chối T theo state mới
```

A useful metric is:

\[
L_{\text{revoke-to-deny}} =
t_{\text{deny (all relevant paths)}} - t_{\text{commit}}.
\]

In a distributed system, `t_deny` is not a timestamp easily observed from a single machine: you need to test every replica/region/gateway, determine the deny milestone after event propagation, and avoid concluding based on a single sample request.

**The SLO definition must state clearly**: whether measurement starts when the client sends the revoke, when the AS commits, or when the AS returns the response; which routes/regions are measured; and whether consistency is evaluated at p99 or a technical upper bound.

### 2.2. Revocation is a security change, not just a cache miss

The goal is not a “high cache hit ratio” but:

- Do not let a revoked token pass the auth gate beyond the accepted delay.
- Do not break audience/scope policies and object authorization.
- Do not let AS/event bus failures lead to a default `ALLOW`.
- Do not let a stale response or delayed event reverse the state.
- Do not cause mass rejection of unrelated tokens when avoidable.
- Have a way to independently verify the state change in each region.

## 3. Revocation scope: what actually becomes invalid?

Not every logout or revoke command has the same blast radius.

| Action | Direct target | Consequences to check |
| --- | --- | --- |
| Revoke **one access token T** | Token T | Cache entries for T must be denied/evicted |
| Revoke **refresh token RT** | The grant/family's ability to mint new ATs per AS policy | Existing ATs may remain active if the AS does not revoke them |
| Revoke **grant/family** | Multiple related tokens if supported by the AS | Requires a list of token IDs/family version or policy revalidation |
| Logout **BFF session** | Cookie/session at the BFF | Does not by default invalidate all opaque ATs at the AS |
| Logout **all devices** | Multiple sessions/tokens | Requires AS capability to revoke by user/client/session |
| Admin disables **client** | Client credentials/registration | May affect the client's tokens depending on the AS |
| User removed from **tenant** | Domain entitlements | Token scope may remain active; domain authorization must still deny |
| Token expires `exp` | Time-based validity | Positive cache must not be used past exp |

### 3.1. Revoking a refresh token ≠ revoking an access token

Do not implicitly assume:

```text
revoke(refresh_token)
    -> every current access_token immediately inactive  // KHÔNG BẢO ĐẢM
```

The AS may revoke the RT while letting already-issued ATs live until `exp`. To enforce forced logout, you need an explicit **AS policy**: revoke ATs, token family/session invalidation, or deny by subject/client epoch.

### 3.2. Client credentials tokens have no user session

For machine-to-machine flows, a token may be issued for `client_id=invoice-worker` with no user `sub`. Do not apply a “clear user sessions” rule and assume all service access tokens have been revoked. Exact token/credential/grant scope is required.

### 3.3. Domain permissions change outside the token lifecycle

A user has `orders.read` but is removed from tenant A. The token may remain `active:true` until expiration, even though access to tenant A must be denied immediately per domain policy. **Introspection invalidation does not replace policy/object cache invalidation**. The two cache types have different state owners.

## 4. Common invalidation strategies

| Strategy | Strengths | Risks/limitations | Best fit |
| --- | --- | --- | --- |
| **No cache; introspect every request** | Gets the latest AS state on every verification | Latency, availability, and AS load; AS replication can still lag | Sensitive APIs, low QPS, or high freshness requirements |
| **TTL-only positive cache** | Simple, few dependencies | Stale allow up to nearly TTL; no push | Lower risk, where the target revoke-to-deny permits it |
| **Targeted eviction event** | Cache miss after receiving revoke | In-flight active response can write back | Needs to be combined with fencing/deny marker |
| **Deny overlay + eviction** | Blocks revoked tokens, even stale responses | Requires trusted events, marker TTL, and visibility across all replicas | Token-specific revocation with strict requirements |
| **Generation/epoch invalidation** | Can block token/session/client groups | Epoch scope/versioning is complex; easy to false-deny | Logout all, grant/client-level invalidation |
| **L1 TTL + shared L2 + event bus** | Optimizes QPS and multi-instance setups | L1 stale, event lag, split-brain, multi-region | Distributed RS |
| **Online authoritative deny lookup per request** | Can shrink the stale window according to store consistency | New dependency and latency; store outage | Very high-risk paths |

No single approach fits every system. Choose based on **token replay risk, revoke-to-deny SLO, AS latency, load, topology, and the AS's event-publishing capability**.

### 4.1. TTL-only is not push invalidation

If the AS does not support events, a finite TTL is the simplest state boundary. However, do not advertise “instant revocation” if you only have TTL=30s. State clearly that the **revoke visibility window** can be nearly 30 seconds, not counting clock drift/replication.

### 4.2. Event-only is not enough either

If a consumer is disconnected when the AS publishes a revoke, a cache entry can survive until TTL or longer if the TTL is misconfigured. Push invalidation must have:

- Durable delivery or replay/reconciliation.
- TTL cap as a fallback.
- Event source authentication.
- Idempotency/deduplication.
- Deny-wins state transition.
- Metrics for lag and lost-consumer detection.

### 4.3. When “immediate deny” is required

**Zero-latency across all replicas** cannot be guaranteed using only an async event bus. If the requirement is **never allow a high-risk transaction to complete after a revoke commit**, you must design a **strongly consistent authorization fence/online check at commit time** or an equivalent synchronous mechanism. This trades latency and availability for consistency; also consider requests already authorized before revocation.

## 5. Cache architecture: which layer still holds old permissions?

A request can pass through multiple places holding authentication state:

```text
OAuth client / BFF
  -> API Gateway (possibly token cache)
     -> Resource Server pod L1 memory
        -> Redis L2 token metadata cache
           -> Authorization Server introspection
```

True invalidation must cover **every layer capable of allowing a request without asking the AS**. Clearing only Redis L2 is not enough if pod L1 still holds the `SCOPE_orders.read` principal for another 20 seconds.

### 5.1. Ownership table

| State location | Data held | Invalidation owner |
| --- | --- | --- |
| AS token store | Token/grant active status | AS |
| AS introspection response cache | Token metadata that the AS may cache | AS |
| API Gateway authentication cache | Principal/`active`/scope | Gateway platform |
| RS L1 memory cache | Verified introspection result | RS pod |
| Redis L2 shared cache | Verified metadata/deny marker | Shared security cache |
| BFF session cache | Browser session and OAuth token references | BFF/session service |
| Domain ACL cache | Membership/roles/object permissions | Domain authorization service |
| Logs/traces | May accidentally contain tokens | Security/observability owner |

**Not having access to Redis L2** does not mean all caches are safe: you must also audit the gateway, service mesh/auth proxy, BFF, and app-local caches.

### 5.2. Caching token identity is different from caching a principal

A principal can be mapped from:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

If you cache the principal by `sub=user-42`, two access tokens of the same user with different scopes/expirations can have their permissions mixed up. The key must distinguish the **specific token, issuer, and resource/trust context**.

### 5.3. Per-request SecurityContext is also state

Spring Security stores `Authentication` in the context of a single request. Cache invalidation occurring mid-request does not automatically “erase” permissions already loaded into the in-progress SecurityContext. Understand this limitation when setting SLOs and applying a re-check step for sensitive transactions.

## 6. TTL: the minimum bounding layer

A positive cache entry should contain **the verification timestamp**, **the usage deadline**, and **the AS-verified token metadata**. At minimum:

```text
cacheEntry:
  principal or verified metadata (minimal)
  issuer/resource/caller context
  introspectedAt
  freshUntil
  tokenExp (when available)
  local/invalidation generation if used
```

### 6.1. TTL when the AS provides `exp`

Suppose:

- `nowUnixSeconds` is the trusted time when the response is received.
- `exp` is the NumericDate/Unix seconds per the AS contract.
- `configuredPositiveMaxTtlSeconds` is the maximum TTL set by the RS.
- `skewMarginSeconds` is a safety margin appropriate for the environment.

Illustrative formula:

\[
TTL_{\text{positive}}
=
\max(0,\ \min(TTL_{\text{configured}},\ exp-now-skew)).
\]

```text
now             = 1_800_000_000
exp             = 1_800_000_025
configured TTL  = 30s
skew margin     = 2s

positive TTL    = min(30s, 25s - 2s) = 23s
```

Numbers are illustrative only. **If `exp` has already passed, do not cache allow**, even if the configured TTL is still large.

### 6.2. `exp` is optional in RFC 7662

The AS might only return:

```json
{"active": true, "scope": "orders.read"}
```

Do not treat this as an infinite token. Choose:

- **Do not positive-cache** when expiration is missing, if security requirements are high.
- Or cache for a **short finite TTL per the AS–RS contract**, if the AS accepts this profile.

Do not infer `exp=now+1 year` just to achieve a cache hit ratio.

### 6.3. TTL must use an internal monotonic deadline

Wall clocks can jump due to clock sync. The cache should use **monotonic elapsed time** or the cache store's expiration semantics to measure age; while using a trusted wall clock when comparing the Unix timestamp `exp`. You must test clock skew between RS replicas and the AS.

### 6.4. Do not refresh TTL on cache hit

Wrong:

```text
on every cache hit:
    extend TTL by 30 seconds
```

This approach makes a revoked token that is continuously used by an attacker **never expire from the cache**. Positive TTL should be an **absolute freshness window** from the successful introspection, not a sliding TTL that extends itself on reads.

### 6.5. `stale-while-revalidate` and `stale-if-error`

High-performance HTTP cache patterns often allow returning stale data while refreshing. For **authentication state**, they **can cause revoked tokens to be accepted**:

```text
AS timeout -> serve stale active:true anyway  // NGUY HIỂM
```

Safe default: **do not use stale positive state past TTL because the AS is failing**. If there is an organization-approved security exception, it requires a threat model, upper bound, deny overlay, and audit; do not label it “resilience” and ignore revocation correctness.

## 7. Cache key and how to identify a revoked token

Opaque tokens usually do not have claims readable offline. The RS needs a key that distinguishes the **exact token**, without wanting the raw token to appear in logs/cache diagnostics.

### 7.1. Key by token fingerprint

Pseudocode:

```text
fingerprint = HMAC-SHA256(fingerprintKey, rawAccessToken)
cacheKey = (
    configuredIssuerId,
    targetResourceId,
    introspectionCallerOrTrustProfile,
    fingerprint
)
```

**Why is additional context needed?**

- Two issuers can issue identical token strings.
- One RS caller may be shown different metadata by the AS than another caller.
- Audience/resource policies differ per API.
- Token scope and principal may depend on the trust profile/version.

Do not use `sub`, token prefix, a slice of the token, or client ID as a substitute key for the token.

### 7.2. Do not blindly use a public hash instead of HMAC

Raw SHA-256(token) can become a long-lived exposed token correlation identifier in logs/analytics; with low-entropy tokens or structured token formats, the risk of guessing/correlation increases. HMAC with a restricted internal secret reduces the risk of parties without the key computing fingerprints from guessable tokens.

**An HMAC fingerprint is still sensitive information**: anyone who has it can track the same token across systems, and if they have cache manipulation access they can cause incorrect deny/allow logic. Protect access, retention, and rotation.

### 7.3. When the AS emits an invalidation event, how does it know the key?

This is an often-overlooked problem:

- The RS computes `HMAC(RS-secret, rawToken)`.
- The AS does not know `RS-secret`.
- The AS emits “token revoked” but only includes a different token ID.

Thus, the RS **cannot find the right cache key on its own** without a reliable mapping.

Valid options:

1. **Shared event identifier**: The AS provides a stable `token_id`/`jti`, not a bearer credential, in trusted introspection metadata; the RS stores the `issuer+token_id -> cache keys` mapping. The event contains the same token ID and is authenticated. Reuse/collision prevention and mapping protection are required.
2. **Agreed shared keyed digest**: The AS event producer and the RS use a dedicated HMAC key to compute the event token fingerprint. Manage the secret key ID, scope, rotation, and restricted access very carefully.
3. **Token family/session epoch**: The AS emits events by family/grant/subject epoch; the RS has a verified mapping to invalidate the related group.
4. **Coarse flush**: If the token cannot be identified, clear the related cache namespace/resource/issuer, then re-introspect. Trades availability for correctness.
5. **TTL-only**: If the AS does not emit/replay events and token IDs cannot be mapped, publish the finite stale window instead of pretending targeted invalidation exists.

**Do not send raw access tokens in event payloads/logs to solve mapping** unless the protocol is very strictly designed and security-reviewed; prefer a token identifier that cannot be used to call APIs.

### 7.4. When rotating the fingerprint key

If changing the HMAC key:

```text
oldKeyVersion = v3
newKeyVersion = v4
```

An event computed with key v4 may not find entries created with v3. You need:

- Key version in the cache key/event.
- Dual-version support during the transition period **or** flush old-key entries.
- Expiration TTL for the old key version.
- Do not let a revoked token “come back to life” due to a key mismatch.
- Test interaction between L1/L2 caches and multiple regions.

Do not confuse rotating the HMAC **cache fingerprint key** with rotating the **AS signing key** or the **RS introspection client secret**: these are three independent tasks.

## 8. Push invalidation: revocation events must be trustworthy

RFC 7009 **does not standardize a push event bus** for all RSs. An organization may use Kafka, Redis Streams, cloud pub/sub, gRPC streams, or another event security mechanism.

Example **internal event contract**:

```json
{
  "event_id": "evt-4107",
  "event_type": "ACCESS_TOKEN_REVOKED",
  "issuer": "auth-primary",
  "token_ref": "tokref-72931",
  "revoked_at": "2030-01-01T10:00:00Z",
  "state_version": 42,
  "reason_code": "USER_LOGOUT"
}
```

**This is an application-defined schema**, not an RFC 7009 JSON response and not a guaranteed standard security-event payload.

### 8.1. Event source authentication

The RS/consumer must only accept events from an authenticated/authorized producer:

- Broker ACLs and producer identity.
- mTLS/service identity on the transport.
- Signed events if required by the trust boundary and retention.
- Strict schema validation for issuer/event type/token reference.
- Replay/duplicate safeguards.
- Reject spoofed `ACCESS_TOKEN_REVOKED` from an arbitrary HTTP client.

If an attacker can publish “revoke all tokens”, they can cause a **denial of service**. If an attacker can publish “token active again”, it can cause **privilege escalation**. **Consumers must never treat an arbitrary “ACTIVE” event as proof that a token is valid**.

### 8.2. Publish only after authoritative commit

A safe flow:

```mermaid
sequenceDiagram
    autonumber
    participant CLI as Client / Incident Manager
    participant AS as Authorization Server
    participant DB as Token State DB
    participant OUT as Transactional Outbox
    participant BUS as Event Bus
    participant RS as Resource Servers

    CLI->>AS: POST /revoke token=T
    AS->>DB: Mark T revoked
    AS->>OUT: Insert durable revoke event
    Note over DB,OUT: One durable transaction if possible
    DB-->>AS: Commit authoritative state
    AS-->>CLI: Revocation response
    OUT->>BUS: Publish event (may retry)
    BUS-->>RS: ACCESS_TOKEN_REVOKED
    RS->>RS: Verify event and deny/evict
    RS-->>BUS: Ack after durable processing
```

**Transactional outbox** helps avoid the dual-write gap: the DB commits revocation successfully but publishing to the broker fails. It does not by itself make event delivery exactly-once; consumers still need **idempotency**, cursor/replay, and duplicate handling.

### 8.3. At-least-once delivery and idempotency

An event can arrive multiple times:

```text
evt-4107 arrives at RS-1
evt-4107 arrives again after broker retry
```

Reprocessing must not create incorrect state. “Mark denied + evict positive” should be **idempotent** for the same token/version. Do not design an uncontrolled counter increment per event if duplicates would over-increment the generation and block unrelated tokens.

### 8.4. Event ordering

Event version 42 can arrive before 41. The consumer must know:

- `state_version` is issued by the **authoritative source**, with a clear comparison scope.
- Version 42 is newer than 41 within the same token/family/issuer.
- Do not rely solely on wall-clock event timestamps across unsynchronized nodes.
- Do not apply ACTIVE state from an old event onto an already-DENIED token.
- If there is no version, a **terminal revoke** can be designed as a monotonic DENY for a non-reusable token ID.

### 8.5. Protecting the event body

Even when the token reference is not a Bearer credential, the event can still reflect user activity (logout, incident, revocation reason). Restrict payload contents, audit topic read permissions, retention, and PII. Do not broadcast raw `Authorization` headers.

## 9. Why `DEL activeKey` is not enough: the hardest race

The basic scenario:

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant C as Cache
    participant AS as Authorization Server
    participant E as Revocation Event Consumer

    R->>AS: Introspect T (attempt started)
    AS->>AS: Read active=true
    Note over AS: Token T revoked and committed
    E->>C: DEL activeKey(T)
    AS-->>R: Old active=true response arrives late
    R->>C: SET activeKey(T)=active:true
    Note over C: Token has been re-cached as ALLOW
```

**Root cause:** Invalidation only performs `DEL`, leaving no proof that the revocation won over in-flight writers.

### 9.1. Deny overlay

Replace plain `DEL` with:

```text
on trusted revoke(T):
    deny[T] = authoritative REVOKED marker
    delete positiveCache[T]
```

On read:

```text
if deny[T] exists:
    DENY
else if fresh positiveCache[T] exists:
    use verified metadata
else:
    introspect via AS
```

On positive write:

```text
if deny[T] exists:
    reject positive write
else:
    write positive with bounded TTL
```

**Problem:** `if deny exists` followed by `SET positive` as two separate operations still has a race. An atomic operation, transaction/CAS, or an equivalent fencing mechanism is needed.

### 9.2. Fencing and generation

Another approach uses generation/version:

```text
read startingGeneration(T)
start introspection request

receive response active=true

before storing/returning:
    atomically ensure currentGeneration(T) == startingGeneration(T)
    AND no authoritative deny
    AND response is still within freshness/exp policy
```

If the generation increased due to a revocation mid-call, the old active response **must not be written to cache**. A clear consistency scope for the generation is required (per token/family/issuer) and all relevant writers must follow the same rule.

### 9.3. The deny marker must live long enough

If the deny marker's TTL expires **before the token is guaranteed to no longer be acceptable**, a new cache miss could accidentally accept stale state from an out-of-sync AS replica.

The marker lifetime policy should be based on:

- Trusted token `exp` or maximum possible token lifetime.
- Maximum in-flight introspection duration.
- Max cache TTL.
- AS replication/event propagation SLO.
- Possibility of token string/token ID reuse.
- Incident retention and memory budget.

**Do not assume “a 30-second deny marker is enough”** just because positive cache TTL=30 seconds. For tokens without a trusted `exp`, you may need to retain the marker for the AS max token lifetime, manage a token family epoch, or always revalidate against the authoritative source after the marker passes its safe duration.

## 10. Atomic updates: Redis Lua example

Suppose Redis L2 is used. Keys:

```text
active:{contextFingerprint}:<tokenFingerprint>
deny:{contextFingerprint}:<tokenFingerprint>
```

In Redis Cluster, keys used in **a single Lua script** must be in the same hash slot, e.g., via properly designed hash-tag grouping. Do not put keys on different shards and assume two operations are atomic.

### 10.1. Script to write positive if not denied

```lua
-- KEYS[1] = positive key
-- KEYS[2] = deny key
-- ARGV[1] = minimal verified metadata JSON (no raw token)
-- ARGV[2] = TTL in seconds, strictly positive

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return 0
end

if redis.call("EXISTS", KEYS[2]) == 1 then
    return 0
end

redis.call("SET", KEYS[1], ARGV[1], "EX", ttl)
return 1
```

This script runs atomically on the Redis primary: **an existing deny marker cannot be overwritten by a positive write** on the same primary.

### 10.2. Script to handle revocation

```lua
-- KEYS[1] = positive key
-- KEYS[2] = deny key
-- ARGV[1] = trusted state version/reference
-- ARGV[2] = deny marker TTL (seconds)

local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid deny ttl")
end

redis.call("SET", KEYS[2], ARGV[1], "EX", ttl)
redis.call("DEL", KEYS[1])
return 1
```

**Limitations of the example:**

- These are **two simple primitives**, not a complete revocation platform.
- The consumer must **authenticate the event and check the version** before running the script. If an old event with a short TTL overwrites a newer marker, the marker can expire too early. Production should use atomic version comparison and **never shorten marker lifetime** when receiving duplicate/out-of-order events.
- Atomic Lua on a single Redis primary does not guarantee **instant synchronization with Redis replicas**, local L1 caches, or independent regions.
- A failover, replication lag, or non-durable data can affect consistency; configuration/reconciliation aligned with the security SLO is required.
- `SET active` does not verify `active` itself: metadata must be checked by a **trusted introspector** before calling the script.
- Do not use `EX` when the calculated TTL is negative/zero to store an allow.
- Event-only token refs must be mapped to the right fingerprint/key first.
- Do not store raw tokens or unnecessary full PII in Redis values.

### 10.3. Atomic deny-and-evict with L1 cache

If each pod has its own L1 memory cache, a Redis script does not automatically clear L1. An RS reading L1 must check:

- Deny overlay on a source with appropriate consistency.
- Or synchronized local deny state and an L1 TTL short enough for the SLO.
- Or omit L1 positive caching on high-risk routes.

**Do not claim Redis atomic = the entire system is linearizable** when L1 or multi-region eventual consistency exists.

## 11. Requests that already passed the auth gate before revocation

An important limitation:

```text
10:00:00.000  RS introspects T -> active=true
10:00:00.010  RS passes authentication
10:00:00.020  AS commits revoke T
10:00:00.100  Domain service commits a money transfer
```

Even if the invalidation event arrives at the RS at 10:00:00.030, the in-flight request **is not automatically canceled**. `Authentication` for the request has already been created.

### 11.1. Risks for sensitive actions

For operations such as money transfers/data deletion/credential changes, you may need to:

1. Recheck authoritative deny/grant epoch **right before commit**.
2. Use a transactional authorization fence or policy version.
3. Lock/serialize with the revocation flow for high-risk objects when the architecture permits.
4. Accept and document the consistency limit if full synchronization cannot be achieved.
5. Do not replace domain-level permission/approval controls with a token cache.

There is no guarantee that “all requests are canceled immediately” just by clearing caches. **Distinguish requests started after revocation from requests already authorized before revocation** when setting security SLOs.

### 11.2. Pre-commit checks also need a policy

A deny-state lookup before transaction commit can itself have TOCTOU if commit and revocation race. Strict ordering requirements need a protocol that **binds the authorization fence and commit within the same consistency boundary**, not just calling an HTTP endpoint before the transaction.

## 12. Multi-replica and multi-region

Reality can look like:

```text
Authorization Server
       |
    Event Bus
   /     |     \
RS-A   RS-B   RS-C
 L1      L1     L1
   \     |     /
       Redis L2
```

Within a single region, event arrival at each pod can vary from a few ms to many seconds. Across multiple regions, replication/network partitions can last longer.

### 12.1. Event fan-out and consumer groups

If a Kafka consumer group delivers each event **to only one consumer instance**, while **each RS pod has its own L1 cache**, an event received at RS-A **does not automatically clear RS-B's L1**.

The design needs:

- Every pod notified (broadcast), **or**
- All pods must consult a shared deny source when using L1, **or**
- L1 TTL small enough per the SLO + an appropriate queue invalidation architecture.

Do not confuse **load-balancing subscription** with **broadcast invalidation**.

### 12.2. Redis shared cache does not solve regional L1

Clearing Redis prevents **the next L2 read** from using the old active entry, but RS-B can continue using L1. If using local L1, you must prove the invalidation/bypass mechanism is strong enough.

### 12.3. Multi-region eventual consistency

If region A writes a deny but region B does not receive it due to a partition, it is impossible to guarantee simultaneously:

- **Availability** for all requests in B.
- **Immediate globally consistent revocation**.
- **Relying solely on eventually replicated data**.

You must choose a policy when event lag exceeds the threshold: **fail closed, bypass local cache and query the authoritative AS**, or use a strongly consistent deny service. For high-risk operations, prioritize correctness and document the trade-off.

### 12.4. Cursor/watermark to know how far events have been applied

The consumer can store:

```text
issuer = auth-primary
partition = 8
lastAppliedEventOffset = 104200
lastAppliedAt = 2030-01-01T10:00:02Z
```

**The offset/watermark must be designed to match partitioning**; a single global timestamp does not prove all token partitions have been processed. If the consumer reconnects, replay from the committed cursor **after durable invalidation**. Monitoring needs to alert on stuck partitions and retention gaps.

## 13. Reconciliation when the event bus is interrupted

Push events can be lost due to:

- Consumer offline longer than broker retention.
- Outbox publisher failing.
- Running migrations, changing topics/schemas.
- Region losing connectivity.
- Consumer acking before applying state.
- Bug mapping token ID → cache key.
- Key rotation causing event fingerprint mismatch.
- L1 cache not flushed when a pod changes versions.

### 13.1. Safe recovery

A procedure:

```text
on consumer reconnect:
    compare local cursor to durable event log
    if gap is replayable:
        replay signed/authenticated events in order
        apply deny+evict idempotently
        advance durable cursor after successful apply
    else:
        mark cache namespace untrusted
        flush/bypass affected positive entries
        revalidate from authoritative AS
        re-establish trusted cursor
```

Do not treat “consumer socket connected” as synonymous with “caught up with AS revocations”.

### 13.2. If it is uncertain which events were missed

You can **invalidate all positive entries** of the affected issuer/resource namespace, or block using old cache entries until revalidation. That is an availability-reducing measure to protect correctness. Do not automatically extend `freshUntil` due to lack of events.

### 13.3. Heartbeat does not replace event completeness

A heartbeat shows the broker/AS may be up, but does not prove the consumer has processed all partition events. Combine **offset lag**, event freshness, application metrics, and reconciliation state.

## 14. Security and integrity of deny markers

A deny marker is a **security decision**. It must be protected against both deletion and forged writes.

### 14.1. Attack: deleting the deny marker

If an unauthorized service can run `DEL deny:T`, a revoked token can be introspected again or re-cached. Apply least-privilege:

- Only trusted revocation consumers/control-plane are allowed to create/maintain deny entries.
- The RS auth path only reads and writes positive entries per the appropriate atomic rule.
- Do not let clients manipulate Redis directly.
- Audit privileged cache administrative actions.
- ACLs, TLS/mTLS, and network segmentation for the cache.

### 14.2. Attack: publishing a forged revoke event

A forged event can invalidate vast numbers of tokens, causing an availability incident. Authenticate the source, validate issuer, scope, and token ID; apply rate limits/detection for revoke spikes.

### 14.3. Attack: replaying an old grant-active signal

Never use an unverified `TOKEN_ACTIVE` event to delete a deny marker. Terminal revocation should normally be **monotonic per token ID**; if the AS supports reactivation, a formal protocol/version and separate threat model are required.

### 14.4. Do not arbitrarily reuse token identifiers

If the AS reuses the same token ID for a new token, a still-living deny marker may mistakenly block the new token; or old state may be interpreted as the new token's state. Systems should issue a **unique token identifier per token instance** and use version/issuer context. If the AS does not guarantee uniqueness, do not assume targeted invalidation by ID is safe.

## 15. Invalidation must win over requests/cache under every ordering

A simple way to describe the states:

```text
UNKNOWN       = chưa có metadata tin cậy
CACHED_ACTIVE = có metadata active còn TTL
DENIED        = có authoritative revoke marker

UNKNOWN --trusted introspection active:true--> CACHED_ACTIVE
UNKNOWN --trusted revoke event-----------> DENIED
CACHED_ACTIVE --trusted revoke event-----> DENIED
CACHED_ACTIVE --TTL expires-------------> UNKNOWN
DENIED --old active response-----------> DENIED
DENIED --duplicate revoke event--------> DENIED
```

**There is no `DENIED -> CACHED_ACTIVE` transition** for the same token instance unless an explicit trusted state protocol proves the token was reissued as a new instance.

### 15.1. State machine

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> CACHED_ACTIVE: valid introspection and fresh TTL
    UNKNOWN --> DENIED: authenticated revoke event
    CACHED_ACTIVE --> UNKNOWN: TTL expires
    CACHED_ACTIVE --> DENIED: authenticated revoke event
    DENIED --> DENIED: delayed active response / duplicate event
```

### 15.2. Race note at cache read time

Even if the cache writer uses atomic conditional set, a request can read `CACHED_ACTIVE` before the event and continue executing. To know whether a request passed the auth gate **after the revoke commit or before**, you must define the linearization point and consistency boundary. This is why “zero stale use” cannot be advertised with async invalidation alone.

### 15.3. Do not shorten deny marker TTL due to duplicate events

Example:

```text
New event v42: deny TTL remaining 24h
Delayed event v41: computed deny TTL 5m
```

If v41 is processed with `SET deny EX 300`, the marker with 24h remaining gets replaced by 5m. The right behavior is to **ignore older versions** or use an atomic max-expiry policy. Do not use a plain Redis SET for every duplicate if the TTL can change.

### 15.4. Marker expiration must be paired with AS finality

After the marker expires, the system may only return to authoritative online introspection when it is certain the token ID cannot be reused and AS token state is consistent; otherwise, it must continue denying or apply a more conservative policy. Do not let the cache automatically “re-enable” a token just because a TTL expired.

---

## 16. Spring Security: placing the cache after the token verification step

With Spring MVC/Servlet, the extension point is `OpaqueTokenIntrospector`; with WebFlux, it is `ReactiveOpaqueTokenIntrospector`. The cache layer must wrap the **trusted introspection delegate**, not sit inside `BearerTokenResolver` and not construct `Authentication` on its own from an unverified token string.

```text
Client -> BearerTokenAuthenticationFilter
  -> Revocation-aware OpaqueTokenIntrospector
     -> authoritative deny check
     -> fresh positive cache lookup (issuer/resource scoped)
     -> RFC 7662 delegate on cache miss
     -> validate audience, expiration, token profile
     -> atomic conditional cache write (deny wins)
  -> Spring Authentication / SCOPE_* authorities
  -> URL/method policy
  -> object/tenant authorization
```

### 16.1. Cache interface with deny-wins semantics

Illustrative Java contract; **not a built-in Spring Security API**:

```java
package example.orders.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface RevocationAwareTokenCache {

    /**
     * Return metadata ONLY when positive entry is fresh,
     * matches trusted token context, and no authoritative
     * deny marker applies.
     */
    Optional<OAuth2AuthenticatedPrincipal> findFreshAllowed(
        TokenCacheKey key
    );

    /**
     * Atomic conditional store: a deny marker that has won
     * must prevent writing active metadata.
     */
    boolean storePositiveIfNotDenied(
        TokenCacheKey key,
        OAuth2AuthenticatedPrincipal verified,
        Duration ttl
    );

    /**
     * Consult deny state under the consistency policy
     * required by this resource.
     */
    boolean isDenied(TokenCacheKey key);

    /**
     * Apply terminal deny + evict positive atomically.
     * Never overwrite a newer marker with an older version.
     */
    void denyAndEvict(
        TokenCacheKey key,
        long authoritativeVersion,
        Duration markerTtl
    );
}
```

The cache key is not based solely on `sub`:

```java
package example.orders.security;

public record TokenCacheKey(
    String configuredIssuer,
    String resourceId,
    String introspectionCallerId,
    String hmacTokenFingerprint
) {}
```

**The implementation of `RevocationAwareTokenCache` must be tested for atomicity**. Two separate Redis calls `EXISTS deny` then `SET active` still have a race; the interface must not be treated as proof that the system is already safe.

### 16.2. Decorator around trusted `OpaqueTokenIntrospector`

```java
package example.orders.security;

import java.time.Duration;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RevocationAwareIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final RevocationAwareTokenCache cache;
    private final TokenCacheKeyFactory keyFactory;
    private final VerifiedMetadataPolicy metadataPolicy;
    private final PositiveTtlPolicy ttlPolicy;

    public RevocationAwareIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            RevocationAwareTokenCache cache,
            TokenCacheKeyFactory keyFactory,
            VerifiedMetadataPolicy metadataPolicy,
            PositiveTtlPolicy ttlPolicy
    ) {
        this.trustedDelegate = trustedDelegate;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.metadataPolicy = metadataPolicy;
        this.ttlPolicy = ttlPolicy;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        TokenCacheKey key = keyFactory.fromTrustedContext(token);

        Optional<OAuth2AuthenticatedPrincipal> cached =
                cache.findFreshAllowed(key);
        if (cached.isPresent()) {
            return cached.get();
        }

        if (cache.isDenied(key)) {
            throw invalidToken();
        }

        // Real RFC 7662 call; validates active status.
        OAuth2AuthenticatedPrincipal verified =
                trustedDelegate.introspect(token);

        // Apply resource-specific checks before caching.
        metadataPolicy.validate(verified);
        Duration ttl = ttlPolicy.positiveTtlFor(verified);

        if (ttl.isPositive()) {
            if (!cache.storePositiveIfNotDenied(
                    key, verified, ttl)) {
                throw invalidToken();
            }
        }

        // Additional protection against revoke while AS replied.
        if (cache.isDenied(key)) {
            throw invalidToken();
        }

        return verified;
    }

    private static BadOpaqueTokenException invalidToken() {
        return new BadOpaqueTokenException(
            "Access token is not valid for this resource"
        );
    }
}
```

The components `TokenCacheKeyFactory`, `VerifiedMetadataPolicy`, and `PositiveTtlPolicy` are **application abstractions that you must implement yourself**, not Spring classes. This is an **architectural example** and is not yet a complete implementation. Specifically:

- `keyFactory` must obtain issuer/resource/caller from **trusted configuration**, not from client HTTP headers.
- `trustedDelegate` must verify the AS response and `active`; it must not be an always-active mock in production.
- `metadataPolicy` must check exact `aud`, token profile/issuer, `exp` per the contract, and required fields.
- `ttlPolicy` must not return a positive TTL exceeding `exp`; missing `exp` must have a finite policy.
- `findFreshAllowed` must check deny at an appropriate consistency boundary, not just trust a stale L1 cache.
- `storePositiveIfNotDenied` must have an **atomic deny check**.
- The final `isDenied` reduces the race, **it does not eliminate TOCTOU** between verification and business commit.
- When `ttl=0`, do not cache, but still check deny.
- Do not log raw `token` or store a mutable principal shared across requests.
- Cache/AS failures must not turn into a privileged principal.
- DPoP/mTLS sender proof and tenant/object authorization must still be checked at their respective layers.

### 16.3. Avoiding circular bean dependency

Wrong:

```java
// PHẢN VÍ DỤ:
@Bean
OpaqueTokenIntrospector introspector(
        OpaqueTokenIntrospector introspector) {
    return new RevocationAwareIntrospector(
        introspector, cache, keys, metadataPolicy, ttlPolicy
    );
}
```

Create a **trusted delegate bean/factory** with a distinct qualifier, then create a separate wrapper and configure `HttpSecurity` to use the wrapper. Verify constructors/builders against your actual Spring Security version. Do not simply add a cache annotation onto auto-configuration and assume event invalidation is also wired.

## 17. Spring Boot configuration and URL scope gates

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    introspection-cache:
      positive-max-ttl: 10s
      missing-exp-max-ttl: 2s
      require-revocation-events: true
      max-consumer-lag: 3s
      deny-marker-policy: until-token-cannot-be-valid
```

**`app.security.introspection-cache.*` are illustrative application-defined properties**; Spring Boot does not automatically turn them into a safe cache. You must have validated `@ConfigurationProperties`, a cache store, an event consumer, metrics, and tests. The numbers 10s/2s/3s are not general recommendations.

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector revocationAwareIntrospector
    ) throws Exception {
        return http
            // Chỉ minh họa API Bearer stateless.
            // Nếu dùng browser cookies, phải xét CSRF riêng.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque ->
                    opaque.introspector(revocationAwareIntrospector)
                )
            )
            .build();
    }
}
```

**Do not treat `SCOPE_orders.read` as permission to read all orders**. The Orders service must still check that the principal belongs to the owner/tenant/ACL, and `metadataPolicy` must still reject a token with `aud=Billing` even if the scope matches.

### 17.1. Anti-pattern: `@Cacheable` on introspect

```java
// PHẢN VÍ DỤ: chưa có deny marker, TTL/exp và race policy.
@Cacheable("introspection")
public OAuth2AuthenticatedPrincipal introspect(String token) {
    return delegate.introspect(token);
}
```

It lacks reliable invalidation, TTL can be misconfigured, the key contains the raw bearer token, it does not isolate issuers, and a late active response can write after `@CacheEvict`. To use Spring Cache, it must be wrapped in a **revocation-aware policy/atomic store**, not used as a standalone annotation.

## 18. Consumer receiving revoke events: processing in the right order

Internal event contract agreed upon by the AS and RS. Pseudocode:

```text
function onRevocationEvent(envelope):
    verifyTrustedProducerAndBrokerIdentity(envelope)
    validateSchemaIssuerTypeAndTokenReference(envelope)

    if durableAlreadyApplied(envelope.eventId):
        safelyAck()
        return

    keys = tokenReferenceRegistry.resolveAllCacheKeys(
        envelope.issuer, envelope.tokenRef
    )

    for key in keys:
        atomicDenyAndEvict(
            key,
            envelope.authoritativeVersion,
            safeMarkerExpiry(envelope)
        )

    updateDurablePartitionCursorAfterApply()
    acknowledgeEvent()
```

**Do not ack before durable update**, because a consumer crash after ack can lose the invalidation.

### 18.1. Event arrives before token-reference mapping

A token never previously cached at the RS may not have a `tokenRef -> cacheKey` mapping. However, an **in-flight** introspection request will create the mapping after the event is applied. If the consumer drops the event because no key exists, the old response can re-cache `active:true`.

Solutions:

1. Tombstone/deny by trusted `tokenRef`, even when no positive cache entry exists yet.
2. When the introspection response arrives and registers the mapping, check the tombstone atomically.
3. Or a shared AS–RS fingerprint event key.
4. Or family/grant epoch with fencing.
5. If correlation is not possible, use coarse flush/cache bypass aligned with the SLO.

**Deleting only existing cache keys is not enough** in this case.

### 18.2. Event payload and broad revocation

An event may specify revoking **one token**, **a family**, or **a client**. The consumer must have dedicated rules to identify affected cache entries; do not apply an `RT_REVOKED` event to all ATs if AS policy does not state those ATs are inactive.

### 18.3. Immutable deny within the same token instance

For a unique opaque token ID, the **REVOKED** state should normally be terminal. Do not use an unverified “ACTIVE” event to clear a deny. If the AS has a reactivation concept, a purposefully designed protocol/version is needed; do not use event arrival order as a security rule.

## 19. WebFlux: reactive cache invalidation

In Spring WebFlux, the extension point is `ReactiveOpaqueTokenIntrospector` and cache I/O should use a non-blocking client.

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import reactor.core.publisher.Mono;

public interface ReactiveRevocationCache {

    Mono<OAuth2AuthenticatedPrincipal> freshAllowedOrEmpty(
        TokenCacheKey key
    );

    Mono<Boolean> isDenied(TokenCacheKey key);

    Mono<Boolean> storePositiveIfNotDenied(
        TokenCacheKey key,
        OAuth2AuthenticatedPrincipal principal
    );

    // Event consumer lives on a separate trusted control-plane path.
}
```

Pseudocode:

```text
return cache.freshAllowedOrEmpty(key)
  .switchIfEmpty(
      cache.isDenied(key)
        .flatMap(denied -> denied
            ? Mono.error(INVALID_TOKEN)
            : trustedReactiveIntrospector.introspect(token)
                 .flatMap(verified -> verifyClaims(verified)
                     .then(cache.atomicStoreIfNotDenied(key, verified))
                     .flatMap(stored -> stored
                         ? Mono.just(verified)
                         : Mono.error(INVALID_TOKEN))))
  )
  .flatMap(principal -> denyGateCheck(key).thenReturn(principal))
```

This is only **pseudocode**: TTL, consistency, cancellation, and error handling are needed per the actual implementation. A reactive API **does not automatically make cache read/write operations atomic**.

### 19.1. Do not block the event loop

```java
// PHẢN VÍ DỤ trên WebFlux event loop:
boolean denied = reactiveRedis.isDenied(key).block();
```

Use a reactive Redis/caching API, or offload blocking work to a bounded scheduler per the architecture. Blocking increases latency and risks losing the ability to process invalidation.

### 19.2. Do not cache error `Mono` infinitely

A cached publisher can store terminal success/error/empty depending on the operator. Do not turn an AS HTTP 503 into “permanently invalid token”, or keep `active:true` longer than `exp` using `Mono.cache()` without a TTL.

### 19.3. Cancellation and the event consumer

An HTTP client disconnecting must not drop a revoke event that has already entered the broker. The consumer has its own lifecycle and its own cursor/durable retry. Do not fire-and-forget `subscribe()` for Bearer verification and let the request through before having a reliable result.

## 20. Positive cache, negative cache, and AS errors

| Result type | Meaning | How to handle |
| --- | --- | --- |
| `active:true`, valid aud/profile/exp | Verified positive | Finite TTL + deny checks |
| `active:false` confirmed by AS | Token is no longer active | Can short negative-cache per contract |
| AS HTTP 401 caller credentials | RS failed to authenticate to AS | Do not mark all tokens revoked |
| AS HTTP 403 caller policy | RS lacks permission to introspect | Do not allow token |
| AS HTTP 503/timeout | No conclusion about token | Do not cache as `active:false` or ALLOW |
| AS JSON `active:"true"` | Invalid schema | Reject |
| Token wrong audience | Token is not intended for this RS | Deny at RS |
| Token expired | Must not be used | No positive-cache |
| Trusted revoke marker | Terminal deny | Deny even if positive entry is still valid |

### 20.1. AS outage and still-fresh positive cache

If the cache was previously verified by the AS, is still within TTL, matches issuer/resource, the deny state is trustworthy, and security policy approves using cached data during an AS outage, the RS may use the **unexpired** entry within those bounds. However, if the event channel has been out of sync past the SLO, freshness may no longer be reliable. Decisions must be documented in the degraded-mode policy.

If the cache has expired its TTL or has an authoritative deny, **fail closed**; do not extend TTL with stale-if-error.

### 20.2. Do not negative-cache credential errors

A mis-rotated RS→AS secret causes AS 401 across many tokens. This is an **integration failure**, not revocation of all tokens. Emit a separate metric and fix the config/secret rollout; do not turn this error into revoked tokens in the cache.

### 20.3. Negative cache also needs resource limits

An attacker sending floods of random tokens can fill up the negative cache. Use bounded size, short TTL, HMAC fingerprint, rate limiting, and distinguish AS issuers. Do not log raw tokens.

## 21. BFF logout and token families

BFF model:

```text
Browser --HttpOnly session cookie--> BFF
BFF --Authorization: Bearer opaque AT--> Resource Server
BFF --revoke RT/AT according to policy--> Authorization Server
```

Deleting the BFF cookie/session **does not mean** the access token has been revoked by the AS. If an attacker has a copy of the AT, they can still present it directly to the RS while the AT remains active or cached allow is still fresh.

### 21.1. Refresh race

```text
T0: BFF đang dùng RT để xin AT2
T1: User logout và revoke RT/AT1
T2: AT2 response đã được phát hành đến BFF
```

If only AT1 is invalidated, AT2 may still be active according to the AS. You need to design **grant/family revocation, session generation, or token inventory** per AS capability; do not assume revoking RT makes all related ATs inactive.

### 21.2. Single-device logout or all devices?

A bare `LOGOUT` event lacks sufficient detail. Explicit scope is needed: one session, one refresh family, all user sessions, client registration, or a single token ID. Wrong scope causes false denies or insufficient revocation.

### 21.3. User loses tenant permissions

The `orders.read` token may still be active even if the user is removed from the tenant. The domain policy/ACL cache must be updated independently; introspection invalidation does not replace object-level permission checks.

## 22. Sender-constrained tokens still need fresh proof

An opaque access token can be bound to a DPoP key or mTLS certificate.

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

With **DPoP (RFC 9449)**, the RS must verify the proof on **every inbound request**: JWK signature, thumbprint matching `cnf.jkt`, `htm`/`htu`, `ath`, `iat`/`jti`, and nonce if required. Caching `active:true` **does not replace** verifying a fresh proof.

With **mTLS certificate-bound tokens (RFC 8705)**, compare the thumbprint of the client certificate authenticated on the client→RS connection against `cnf.x5t#S256`. The certificate the RS uses to call AS introspection **is not the holder certificate**.

When a token/key is compromised, it may be necessary to revoke multiple token instances/families. Invalidation must have the right scope, and **never fall back from a sender-constrained token to a proofless bearer**.

## 23. SLOs, metrics, and visibility

| Metric | Purpose |
| --- | --- |
| `introspection_cache_hit_ratio` | Measures cache efficiency; not synonymous with security correctness |
| `introspection_positive_ttl_seconds` | Detects TTL exceeding contract |
| `revocation_events_received_total` | Events arriving at consumer |
| `revocation_events_applied_total` | Events applied to durable state |
| `revocation_event_lag_seconds` | Lag from producer to applied |
| `revocation_consumer_offset_lag` | Per-partition backlog/replay gap |
| `revocation_duplicate_events_total` | Monitors at-least-once duplicates |
| `revocation_old_version_ignored_total` | Out-of-order versions |
| `stale_positive_cache_write_blocked_total` | Late active responses denied |
| `deny_marker_count` | Token instances currently denied |
| `cache_namespace_flush_total` | Coarse flush/reconciliation incidents |
| `revoke_to_deny_latency_seconds` | Primary security SLO |
| `auth_fail_closed_untrusted_cache_total` | Denies caused by degraded mode |
| `introspection_dependency_failures_total` | AS 401/403/5xx/timeout, separated by type |

### 23.1. Measuring revoke-to-deny correctly

Test orchestrator:

```text
1. Obtain synthetic AT from a controlled AS.
2. Verify AT works on all relevant RS routes/regions.
3. Commit revoke, record authoritative timestamp.
4. Probe AT repeatedly on every RS region.
5. Record first deny AND assert token never becomes ALLOW again.
6. Compute max/p95/p99 latency by route/region.
```

**First deny is not enough.** If a subsequent request returns ALLOW due to a late active response, the system has not achieved correctness. Clock skew between AS/RS must be accounted for in the measurement.

### 23.2. Alerts without secrets

Metric labels/logs must not contain raw Bearer tokens, Basic introspection secrets, or PII subject/email. Use AS/resource aliases, region, error class, partition, and trace ID per policy. Only use HMAC fingerprints within protected boundaries, avoiding high-cardinality public labels.

## 24. Runbook: revoked token is still ALLOWED

1. Confirm the **revocation target**: AT T, RT, grant/family, client, device session, or tenant permission.
2. Confirm the AS authoritative state has committed `active:false` for T.
3. Confirm the AS introspection response from a trusted caller (do not use real tokens in public tools).
4. Check TTL, `exp`, and sliding cache behavior of L1/L2.
5. Check that the event outbox created/published the revoke event.
6. Check broker partition/offset and consumer lag across all regions.
7. Check whether the event issuer/`token_ref` mapping resolves to the right key.
8. Check the deny marker version and whether its TTL was shortened.
9. Check whether a late active response was blocked by the atomic gate.
10. Check whether the RS bypassed L2 via stale L1.
11. Check Redis primary/replica/failover and cross-region propagation.
12. Check whether the token is being used on an alternate authentication chain.
13. Distinguish requests authorized **before revocation** whose business commit happened afterward.
14. If containment is needed, coarse flush/bypass the affected cache namespace, perform online AS checks, or disable high-risk actions per the runbook.
15. Verify all affected regions/routes deny consistently, without “re-ALLOWing”.

### 24.1. Broker offline

When consumer lag exceeds the max threshold, mark the cache channel **UNTRUSTED**. Bypass positive cache for online revalidation if the AS is still operating; if the AS cannot verify, fail closed. After the broker recovers, replay the event log or flush the namespace before trusting the cache again.

### 24.2. AS can revoke but no event is emitted

This may be a dual-write/outbox publisher gap. If replay is not possible, do not treat cached active as a trusted source; flush/bypass by affected scope, then fix the outbox/consumer contract.

### 24.3. Deny marker exists but RS still returns 200

The RS may be using stale L1, have a cache key mismatch, hit the wrong security chain, use alternate cookie authentication, or the request may have passed the token gate before the event arrived. Use safe request tracing and controlled token fingerprints, without logging raw tokens/Basic secrets.

### 24.4. Coarse flush causes AS overload

Apply single-flight, rate limiting, concurrency caps, bounded retries, and circuit breakers. Do not “fix” it by extending stale active TTL in violation of the revoke-to-deny SLO.

### 24.5. Deny marker lost after Redis failover

Reconciliation from durable events/AS, marking the cache namespace untrusted, and flushing/revalidating are required. Increasing marker TTL does not solve the root cause of non-durable data.

## 25. Controlled testing

### 25.1. Races using barriers instead of sleep

```text
Thread A: start introspection T
AS mock: prepare active=true and HOLD response

Thread B: commit revoke(T)
Consumer: apply deny marker, wait for durable confirmation

Thread A: release stale active=true response
Expected: atomic conditional positive write returns false

Thread C: new HTTP request with Bearer T
Expected: DENY; repeat to prove no resurrection
```

A unit test calling `cache.evict()` does not prove late-write protection. Also verify that the handler **does not return a principal** when the conditional store fails.

### 25.2. Testing event before mapping

```text
Given:
  T introspection request in-flight, no token-ref mapping yet
When:
  trusted revoke event for T arrives
Then:
  tombstone/fencing survives
  old introspection result cannot create fresh ALLOW
```

### 25.3. Testing version/marker TTL

```text
Given:
  v42 deny applied, remaining TTL 24h
When:
  duplicate v42 or delayed v41 with 5m TTL arrives
Then:
  DENY remains
  newer version and expiry are not shortened
```

### 25.4. Multi-instance testing

Both RS-A and RS-B have L1 active entries. After the revoke event, both must deny within the SLO, even if Redis L2 was flushed beforehand. Test proper consumer group fan-out/shared deny lookup.

### 25.5. Combined outage testing

AS is slow/HTTP 503 simultaneously while the broker loses connectivity. With an expired cache or untrusted revoke channel, the RS must not synthesize an authenticated principal. It may return a dependency error per the API contract, but **must not fail open**.

## 26. Test matrix for Invalidation on Revocation

| ID | Scenario | Expected result |
| --- | --- | --- |
| 01 | Token active, cache miss | Verified entry TTL bounded |
| 02 | Cache hit within TTL and no deny | Allowed to proceed to aud/scope/object policy |
| 03 | Cache entry expired TTL | Re-introspect, do not use stale |
| 04 | TTL greater than `exp` | Cap at `exp` |
| 05 | AS does not return `exp` | Policy bounded TTL or no cache |
| 06 | TTL refreshed on every hit | Regression test blocks sliding-unbounded allow |
| 07 | AS returns `active:false` | Do not positive-cache |
| 08 | AS returns HTTP 200 missing `active` | Reject |
| 09 | AS returns `active:"true"` | Reject |
| 10 | Revoke T after positive cache | Deny overlay + evict |
| 11 | Only `DEL positive`, no marker | Race test detects |
| 12 | Old active response arrives after revoke | Do not revive |
| 13 | Revoke event arrives before token ref mapping | Tombstone/fencing wins |
| 14 | Duplicate event v42 | Idempotent |
| 15 | Event v41 arrives after v42 | Marker v42 not lost |
| 16 | Duplicate v41 shortens marker TTL | Not allowed |
| 17 | Token ID reused across token instances | Identity/version policy blocks |
| 18 | Token-ref fails to map to cache key | Coarse flush/bypass or tombstone |
| 19 | HMAC fingerprint key rotated | Old/new version handled |
| 20 | Event from issuer A used for token B | Cross-issuer guard |
| 21 | Two tokens same `sub` but different scopes | Cache separates token instances |
| 22 | Same token string at issuer A and B | Key includes issuer |
| 23 | Different caller resource | Key includes resource/trust context |
| 24 | Cache raw token in metrics | Redaction test blocks |
| 25 | Event contains raw bearer token | Security review blocks |
| 26 | Forged revoke event from client | Source auth rejects |
| 27 | Redis deny key deleted by unauthorized service | ACL blocks |
| 28 | Producer publishes before DB commit then rolls back | Outbox/commit ordering test |
| 29 | Producer commits DB but event publish fails | Durable retry/replay |
| 30 | Consumer acks before cache update then crashes | Test detects lost event |
| 31 | Consumer crashes after update before ack | Duplicate replay idempotent |
| 32 | Consumer offline beyond retention | Reconciliation/flush |
| 33 | Heartbeat healthy but partition backlog | Per-partition lag alert |
| 34 | Kafka consumer group only notifies RS-A | RS-B notified or shared deny check |
| 35 | RS-A L1 invalidated but RS-B L1 stale | SLO test detects |
| 36 | Redis primary atomic script | Positive write blocks on deny |
| 37 | Redis keys in different hash slots | Atomicity test detects |
| 38 | Redis replica stale read | Policy does not ALLOW contrary to deny |
| 39 | Redis failover loses marker | Reconciliation/namespace untrusted |
| 40 | Region A revokes, region B partitioned | Region B fails closed/online check |
| 41 | Cache marker TTL shorter than token validity | Security test detects |
| 42 | Marker expires, AS stale replica returns active | Do not revive |
| 43 | Token has no known max validity | Do not use arbitrary marker TTL |
| 44 | AS revokes RT, AT still active | Follows AS policy, do not infer AT revoke |
| 45 | Refresh race creates AT2 after logout | Family/session policy handles |
| 46 | BFF only deletes cookie, does not revoke AT | Test detects token still usable |
| 47 | Device A logs out, Device B still allowed | Correct revocation scope |
| 48 | Logout-all but one family not invalidated | Multi-family test detects |
| 49 | Service token has no end-user `sub` | Client/grant policy |
| 50 | User loses tenant permission while AT active | Domain policy denies |
| 51 | Domain ACL cache stale | Separate domain owner invalidation |
| 52 | AS HTTP 401 wrong caller secret | Do not cache tokens as revoked |
| 53 | AS HTTP 403 caller policy | Fail closed, no positive cache |
| 54 | AS HTTP 503 + expired cache | Fail closed |
| 55 | AS HTTP 503 + fresh cache per policy | Only if deny channel trustworthy |
| 56 | Broker offline + AS online | Bypass/re-introspect or fail closed |
| 57 | Broker offline + AS offline | Do not ALLOW untrusted cache |
| 58 | L1 active + L2 denied | L1 does not bypass deny |
| 59 | Wrong audience while active cached | Reject |
| 60 | Scope `orders.readall` vs `orders.read` | Exact-match deny |
| 61 | Token valid aud/scope but wrong tenant | Domain policy denies |
| 62 | DPoP-bound token missing proof | Deny even on cache hit |
| 63 | DPoP proof `jti` replay | Deny |
| 64 | mTLS token wrong certificate | Deny |
| 65 | Token cached with shared mutable authorities | Defensive copy/immutability |
| 66 | SecurityContext passed before revoke | Explain in-flight boundary |
| 67 | High-risk action committed after revoke | Commit-time fence test |
| 68 | Single-flight shared request then revoke | Old result does not revive |
| 69 | Single-flight key does not isolate issuer | Isolation test |
| 70 | Negative cache `active:false` spammed | TTL/size cap |
| 71 | `Mono.cache()` stores AS 503 indefinitely | Regression test |
| 72 | WebFlux cache calls `block()` on event-loop | Performance review blocks |
| 73 | Spring `@Cacheable` missing revoke hook | Security review blocks |
| 74 | Invalid event schema | Reject/quarantine |
| 75 | Old event deletes newer deny | Version guard |
| 76 | Client sends `X-Revoke-Token` itself | Do not trust |
| 77 | Event cursor advances before durable update | Test detects |
| 78 | Event gap after restart | Replay/flush |
| 79 | HMAC key compromised | Rotate/flush incident workflow |
| 80 | Different region clocks skew | SLO/TTL tests handle |
| 81 | Coarse cache flush causes AS QPS surge | Bulkhead/single-flight |
| 82 | User token leaked in gateway logs | Revoke + redaction incident |
| 83 | Introspection Basic secret leaked | Rotate secret separately |
| 84 | Event channel appears healthy but lost one partition | Partition-specific alert |
| 85 | First deny then subsequent ALLOW | Fails correctness |
| 86 | High cache hit ratio but revoke SLO violated | Security metric blocks |
| 87 | Multi-resource token audience | Resource-scoped auth checks |
| 88 | Admin grant revoke does not affect AT as assumed | AS capability contract test |
| 89 | Deny marker erased on ordinary LRU eviction | Policy preserves deny |
| 90 | Replay event v42 on cold new pod | Pod deny consistent |

Use synthetic tokens, test ASs, and authorized Redis/broker fixtures. Race tests should use **barriers/latches and fake clocks** instead of arbitrary sleeps. Do not send production access tokens to public endpoints for verification.

## 27. End-to-end practice

Context:

```text
Authorization Server:
  https://auth.example/oauth2/introspect

Resource Server:
  https://api.orders.example

Required scope:
  GET /api/orders/{id} -> orders.read

Caches:
  Per-pod L1
  Shared Redis L2

Event pipeline:
  AS outbox -> trusted broker -> RS invalidation consumer
```

### Step 1 — Baseline introspection

Mock AS returns `active:true`, `aud=Orders`, `scope=orders.read`, and `exp` matching the fake clock. Verify the RS correctly checks scope, audience, and owner/tenant.

### Step 2 — Positive cache

Set a bounded TTL and a cache key with issuer/resource/token fingerprint. Ensure the second request can hit the cache and does not exceed `exp`.

### Step 3 — Revoke T

AS commits `active:false` for T. Publish an event with trusted issuer, token ref, event ID, and version.

### Step 4 — Deny overlay

Consumer atomically writes the deny marker, deletes positive, and updates the durable cursor. T on RS-A and RS-B must be denied within the SLO.

### Step 5 — Late response

Hold an `active:true` AS response from before revocation. Release it only after the event is applied; assert positive write fails and new requests are not ALLOWED.

### Step 6 — Duplicate/out-of-order

Replay v42 and event v41. The marker must not be deleted or have its expiry shortened; state remains DENIED.

### Step 7 — Consumer outage

Stop the consumer in one region. When lag exceeds the threshold, stale cache must not be trusted; RS re-introspects or fails closed.

### Step 8 — Token-ref mapping race

Have the event arrive before the mapping is created; afterward, the late response attempts to register the cache entry. Tombstone or generation must prevent state resurrection.

### Step 9 — AS outage

AS returns timeout/503. Without fresh verified metadata and trusted deny state, do not ALLOW. Do not negative-cache an outage as a revocation.

### Step 10 — Multi-device logout

Create T1/T2 for two sessions. Revoke with the right scope; verify family-wide policy only when supported by the AS.

### Step 11 — Wrong tenant

A token with `SCOPE_orders.read` is still active, but the domain ACL does not grant permission for the order. The domain layer must DENY even on a cache hit.

### Step 12 — SLO report

Measure first deny and **no subsequent re-ALLOW**, per region/route; report p95/p99/max, event lag, stale writes blocked, and dependencies.

## 28. Production checklist

1. Distinguish **RFC 7009 revoke** from **RFC 7662 introspection cache**.
2. Identify the exact token instance/RT/family/client/session being revoked.
3. Define a realistic revoke-to-deny SLO.
4. Do not cache `active:true` indefinitely.
5. TTL must not exceed `exp` when present.
6. Do not use sliding TTL on cache hits.
7. When `exp` is missing, use a finite TTL per AS–RS contract or no cache.
8. Do not use stale-if-error as the default for authentication.
9. Cache key distinguishes token, issuer, resource, and caller.
10. Do not key solely by `sub`, token prefix, or client ID.
11. Do not log raw tokens/Basic secrets/event PII.
12. Have a trusted token ID/fingerprint mapping for targeted invalidation.
13. HMAC fingerprint rotation has a dual-key/flush strategy.
14. Event producer must be authenticated and authorized to publish.
15. Events must correspond to committed authoritative AS state.
16. Outbox/durable replay for reliable delivery if required.
17. Consumer is idempotent on duplicate events.
18. Versioning protects against out-of-order events.
19. **Newer deny wins over late active responses**.
20. Do not just delete keys: use deny markers/fencing when needed.
21. Positive cache writes are atomic with the deny check.
22. Deny marker TTL is long enough and cannot be shortened by old events.
23. Do not reuse token IDs without versioning.
24. Handle events arriving before token reference mapping.
25. Invalidate all relevant L1/L2/gateway auth caches.
26. Do not confuse consumer group load balancing with broadcast.
27. Have a multi-region partition/degraded mode policy.
28. Monitor partition offsets, consumer lag, and replay gaps.
29. Do not ack events before durable state application.
30. Have reconciliation or coarse flush when events are lost.
31. Untrusted event channel -> bypass cache/revalidate/fail closed.
32. AS outage + expired cache -> fail closed.
33. Do not treat AS 401 caller secret errors as revoked tokens.
34. Scope/audience/expiration checks remain mandatory.
35. Object/tenant authorization is independent of token scope.
36. DPoP/mTLS proof must be verified for the current request.
37. High-risk transactions consider a commit-time authorization fence.
38. WebFlux does not block the event loop.
39. Do not use plain `@Cacheable` without a revoke race policy.
40. Measure revoke-to-deny across all regions and routes.
41. Test first deny followed by no re-ALLOW.
42. Test duplicate/out-of-order/missing events and marker TTL.
43. Test races via barriers and fake clocks.
44. Test Redis failover, L1 stale, and broker outage.
45. Test token family/refresh race on logout.
46. Test AS HTTP 401/403/5xx and network failures.
47. Guard against cache stampedes after coarse flush.
48. Only stress test authorized systems.
49. Verify Spring Security/Redis/broker APIs against your exact version.
50. Have an incident runbook to preserve denial correctness.

**Conclusion:** **Invalidation on revocation** is a **distributed security decision** problem, not merely deleting a cache key. RFC 7009 provides a way to ask the AS to revoke; RFC 7662 lets the RS ask whether a token is still `active`, but does not automatically synchronize cached `active:true` entries. A solid design requires **expiration-bounded TTLs, trustworthy events, deny overlays or generation fencing, atomic deny-wins, replay/reconciliation, and fail-closed behavior**. In particular, you must block **old introspection responses from re-writing ALLOW after revocation**, measure revoke-to-deny across all replicas/regions, and remember that **requests that already passed the auth gate before revocation may need a transaction-level fence** if policy requires immediate effect at business commit.

### References

- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation endpoint and semantics.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token/grant lifecycle.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token and replay risk.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource isolation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** holder proof and replay prevention.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token security.
- **RFC 8417 — Security Event Token (SET):** general security event format; does not automatically define an access-token revoke event for every AS.
- **Spring Security Reference — Opaque Token Resource Server:** introspector and principal mapping.
- **Spring Security Reference — Reactive Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Framework Reference — Cache Abstraction:** caching semantics and extension points.
- **Redis documentation — Lua scripting, expiration and replication:** atomicity and consistency limitations.
- **Apache Kafka documentation — Consumer groups, offsets and delivery semantics:** event replay/consumer guarantees.
- **OWASP API Security Top 10:** object authorization and resource consumption.
- **OWASP Logging Cheat Sheet:** token/secret/PII redaction.
- **OWASP Secrets Management Cheat Sheet:** AS client secret and cache HMAC key lifecycle.