# Storage Efficiency

An opaque access token is usually just a string that is **not self-describing to the Resource Server** (RS), for example `opq_7FQm8Z...`. The token string length can be very small, yet the information needed for the system to check and manage the token — subject, client, permission scope, audience, lifetime, revocation status — must still be determined in a trusted place. Therefore, when talking about the **storage efficiency** of opaque tokens, one must consider **token size sent over the network**, **data and state managed by the Authorization Server**, **verification caches on the Resource Server**, and **where the client holds the token**.

This lesson belongs to the **Opaque Token Format** chapter in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. Its content helps distinguish opaque tokens from JWTs, understand common storage models, estimate capacity and query load, protect sensitive data, and design introspection, scope, audience, lifetime, revocation, caching, and fault tolerance.

> **Key idea:** **A small token does not mean the system stores no state.** A *reference handle* opaque token is typically short because metadata resides on the Authorization Server side. However, **opaque does not mandate a per-token database row**: the AS can also issue a self-contained but concealed value that the RS cannot interpret. Separate *opaqueness* from *storage strategy* before selecting an architecture.

## 1. Which layers does "storage efficiency" involve?

In an OAuth 2.0 system, at least four storage layers serve distinct purposes:

| Layer | What is stored | Who uses it? | What matters |
|---|---|---|---|
| **Token value** | Access token string carried by client | OAuth Client and RS on receiving requests | Length, entropy, secrecy, transport over TLS |
| **Token state record** | Client, subject, scope, audience, lifetime, revocation status, issuance context | Authorization Server (AS) or delegated verification service | Capacity, lookup indexes, consistency, TTL, data security |
| **Introspection cache** | `active` decision and metadata verified by AS | RS or trusted verification layer | TTL, revocation detection bounds, cache keys, AS outages |
| **Client-side storage** | Access token; possibly refresh token if issued | Web backend, SPA, native app, or machine-to-machine | XSS/theft risk, sessions, retention lifetime, deletion policy |

**Never conflate** these four layers. For instance, optimizing the token database at the AS makes introspection faster; it **does not** make an access token stored in the wrong place in the browser any safer. Likewise, caching unexpired tokens at the RS does not automatically keep permissions on individual business records up to date.

### Visual example

```mermaid
flowchart LR
    C["OAuth Client<br/>Giữ access token"] -->|"Bearer token"| R["Resource Server<br/>Xử lý request"]
    R -->|"Introspection khi cache miss"| A["Authorization Server"]
    A --> D[("Kho token và metadata")]
    R --> K[("Cache introspection<br/>TTL giới hạn")]
    A -->|"Token response"| C
```

In the diagram, each store has a distinct responsibility. With reference tokens, the AS typically looks up a record by the token's handle/digest. With opaque variants that do not store per-token rows, the AS can verify via a protected internal format; in that case, revocation and state-change requirements must be handled by a dedicated mechanism.

## 2. Opaque is a property of the verification contract, not a database type

An RS sees the string:

```text
opq_2vN8L4gYq31xW9hJ...
```

This string does not tell the RS `sub`, `scope`, `aud`, `exp`, or whether the token has been revoked. However, the AS has several ways to handle the rest:

| Model | What does AS do on issuance? | What does AS do on introspection? | Storage characteristics |
|---|---|---|---|
| **Reference token / token handle** | Generates random secret string, stores metadata + state record | Looks up record by token or secure fingerprint | Typically needs a per-token state lookup store |
| **AS-internal self-contained opaque** | Encrypts and/or protects an internal structure understood only by AS | AS opens and verifies internal structure with trusted keys, checks other state if needed | Can reduce per-token lookup data; early revocation usually needs extra state |
| **Hybrid model** | Issues handle or internal token while storing session/grant/revocation state | Verifies and reconciles against one or more state stores | Balances lookup, revocation, operations, and size |

All options above can be **opaque to the RS** if the RS is not defined to verify and consume token contents on its own. **JWTs can also be introspected**; string format and verification method are not mutually exclusive.

In most following examples, we examine the **reference opaque access token** architecture because it illustrates the role of storage and revocation most clearly. Do not infer that every OAuth 2.0 product is forced to use this model.

### When does the reference model fit?

- Wanting the AS to decide token status when the RS introspects, including invalidation before `exp`.
- Needing to restrict metadata disclosed to each RS, rather than letting clients read information inside tokens.
- Able to operate a stable state store, lookup indexes, and introspection endpoint.
- Accepting or managing verification latency, caching, and storage cost for the issuance volume.

When the RS must verify completely offline for extended periods, locally verified JWT access tokens can be advantageous; in return, **JWT signature verification does not update early revocation status automatically**.

## 3. What should be stored in an opaque access token record?

A reference token record generally must hold enough information for the AS to decide `active` and for the RS to enforce access policies. Example internal model:

```yaml
opaque_access_token_record:
  token_fingerprint: "hmac-sha256-of-token"
  issuer: "https://auth.example.com"
  tenant_id: "tenant-7"
  client_id: "storefront-web"
  subject_id: "user-123"
  scopes: ["orders:read", "orders:write"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  not_before: 1924988400
  status: "active"
  revoked_at: null
  grant_id: "grant-238"
  metadata_version: 1
```

This is an **illustrative schema**, not a mandatory OAuth 2.0 format. The `token_fingerprint` field represents storing a one-way fingerprint to locate the record rather than writing the raw bearer token into the database.

| Data group | Examples | Significance |
|---|---|---|
| **Lookup key** | Token HMAC/fingerprint | Locate the record matching the bearer token string |
| **Issuance identifiers** | `issuer`, `client_id`, `tenant_id` | Prevent cross-issuer/tenant/client misuse |
| **Subject** | `subject_id` or application principal | Provides context for RS policy enforcement |
| **Authorization** | `scopes` and `audiences` | Restricts actions and target RS |
| **Lifecycle** | `issued_at`, `not_before`, `expires_at` | Evaluates time conditions |
| **Revocation** | `status`, `revoked_at` | Ends validity before expiration |
| **Grant/session relation** | `grant_id` | Supports logout policies, revocation by grant |
| **Policy version** | `metadata_version` if needed | Supports migrating internal schemas/rules |

**Do not store extra information just because the database has room.** If the RS only needs `sub`, `client_id`, `aud`, and `scope`, copying email, address, or personal attributes into every token can raise storage costs and data leak impact. Keep metadata minimal; use reference IDs or query business services when truly needed.

### Store raw token or only fingerprint?

A bearer token is a **secret**: anyone holding an active token can try calling APIs with it. Therefore, if the AS uses tokens as lookup keys, consider:

1. Generate **32 cryptographically random bytes** via CSPRNG so the token is unpredictable; unpadded Base64url of 32 bytes is roughly **43 characters** (excluding optional prefixes).
2. Compute `fingerprint = HMAC-SHA-256(secret_key, token_bytes)` and store the fingerprint as the lookup key.
3. On introspection, the AS recomputes the fingerprint of the submitted token and finds the record.
4. Protect the **HMAC secret**, database permissions, and logs; rotating the HMAC key requires a two-version lookup plan or appropriate migration.

HMAC is not an RFC 7662 mandate; it is an operational strategy to **avoid storing original tokens**. With high-entropy tokens, an appropriate cryptographic hash function can also be considered depending on the threat model. Never use fast or slow hashing as a reason to **reduce token entropy**; a predictable token remains dangerous.

## 4. How do storage efficiency of the token string and metadata differ?

**Access token length sent over HTTP** and **record size in the AS store** are two independent quantities.

A reference token can look like:

```text
opq_s4Xv2KQd8rM7B5nYf1A...
```

It can be only a few dozen bytes/characters. Metadata on the AS side can include scope lists, audiences, principal, grant, timestamps, status, and version info. More metadata fields make the record larger, yet **do not force the access token string to grow longer**.

Conversely, a JWT access token contains claims, header, and signature so it can be longer. Still, **JWTs are not always longer than opaque tokens** and opaque tokens have no fixed size: an opaque token with an encrypted internal payload can be substantially long. Never conclude from dots, prefixes, Base64url, or length that a token is valid.

| Optimization goal | How can opaque reference tokens help? | Trade-offs |
|---|---|---|
| Reduce token size in headers | Client/RS carries only a handle instead of full metadata | Needs a state store and lookup or online verification |
| Keep metadata private at AS | Client does not directly read trusted metadata from string | AS/introspection must protect data and caller permissions |
| Change token status early | AS updates record, returns `active: false` on new checks | RS cache may keep `active: true` until TTL expires |
| Avoid leaking token schema versions to clients | Internal schema can change while keeping introspection contract | Requires migrations, internal schema compatibility, and AS–RS stability |
| Reduce RS cryptographic overhead | RS does not need to manage keys/decrypt opaque tokens itself | RS depends on AS/introspection or verified caches |

**A small token saves bytes on the wire, not necessarily overall system cost.** A 43-character opaque token can still trigger a database lookup and a backend-to-backend round trip on a cache miss.

## 5. Data lifecycle from issuance to deletion

Token storage is a **cycle**, not a single `INSERT` operation. For reference tokens:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant D as Token store
    participant R as Resource Server
    C->>A: Xin access token qua grant phù hợp
    A->>A: Sinh handle CSPRNG và fingerprint
    A->>D: Lưu metadata, exp, status=active
    D-->>A: Commit thành công
    A-->>C: opaque access token
    C->>R: API request + Bearer token
    R->>A: Introspection khi cache miss
    A->>D: Tra cứu fingerprint, đánh giá trạng thái
    D-->>A: Record hoặc không tồn tại
    A-->>R: active và metadata được phép
    opt Token bị thu hồi
        A->>D: Đổi trạng thái revoked/không còn hoạt động
    end
    opt Hết thời hạn lưu
        D->>D: TTL cleanup/retention policy
    end
```

Key design points:

**Issue after commit.** If the AS returns an access token to the client **before saving the record successfully**, the RS may receive an unfindable token. Only return tokens after required writes reach appropriate durability. When issuing many tokens concurrently, a unique constraint or fingerprint collision-handling mechanism is needed, even though collision probability for high-entropy tokens is tiny.

**Lookup during introspection.** The AS must authenticate/authorize callers and clearly distinguish **token does not exist** from **database unavailable**. Not finding a record while the store operates normally can lead to `active: false`; a database connection timeout is a dependency error and **must not be treated as proof the token was revoked**.

**Revocation.** A revocation command can flip record status, invalidate the related grant, or remove lookup capability. If investigation is needed, retain audit metadata under a separate retention policy; audit data should not be raw bearer tokens.

**Expiration and cleanup.** After `exp`, records can be cleaned up by TTL indexes, periodic jobs, or key-value store expiration mechanisms. The record not having been physically deleted yet **does not keep the token valid**: the AS must still evaluate lifetime on the introspection path.

## 6. Which storage engine should be chosen for tokens?

The storage model must match requirements for active token count, issuance rate, introspection throughput, lifetime, and revocation guarantees.

| Option | Pros | Limitations or conditions |
|---|---|---|
| **Relational database** (SQL) | Transactions, unique constraints, metadata/grant queries, structured auditing | Needs indexes, partitioning/cleanup, sizing for lookup and writes |
| **Durable key–value store** | Fast `fingerprint -> record` lookups, convenient TTLs | Must define durability, replication, eviction, consistency, and backups |
| **Redis/in-memory cache as accelerator** | Lowers lookup latency, supports TTLs, offloads primary store | Cache eviction/data loss must not imply tokens are valid; needs fallback and fault-tolerance policy |
| **Sharded/tenant-partitioned store** | Handles huge token volumes, isolates load and data domains | Sync, resharding, revocation consistency, regional failures |
| **AS-verified self-contained opaque tokens** | Can reduce stored token records | Early revocation may still need blacklists, session/grant state, or extra lookups |

OAuth standards mandate no single choice. For example, Redis can be the **primary state store** if configured with adequate durability and security policies for system goals; or it can be just a cache in front of a database. The **authoritative source of state** must be clearly defined so AS nodes do not return inconsistent answers.

### Indexes and lookup keys

The hot introspection query path is typically:

```text
input: bearer_token
fingerprint = HMAC_SHA256(lookup_key, bearer_token)
record = token_store.find_by_unique_fingerprint(fingerprint)
if store unavailable: return dependency_error
if record absent: return active_false
evaluate expiration, revocation, issuer, caller policy
```

In relational stores, fingerprints should have a **unique index**; indexes can cover `expires_at` for cleanup and `grant_id`/`client_id` when bulk revocation is required. Every index adds storage and write cost; index only actual query paths.

For multi-tenant tokens, tenant/issuer can be added to lookup keys and shard keys. Never accept an arbitrary tenant/issuer from a client to pick a trust domain unverified; routing must rely on trusted configuration and context.

### Transactions and bulk revocation

If an administrator revokes all tokens belonging to a `grant_id`, deleting tokens one by one in a loop can create **intermediate states**. One approach is storing shared grant state so every introspection checks both token and grant; another is updating multiple records with explicit transaction or consistency guarantees. Each incurs different lookup, sync, and caching costs.

Keys used to encrypt or HMAC state also have **independent lifecycles**. Rotating keys without planning can prevent the AS from locating/decrypting records for live tokens.

## 7. Estimating storage capacity: start from live tokens

For sizing, separate **concurrently valid tokens** from **physically existing records**.

Under steady issuance rates and an average lifetime of `L` seconds:

```text
N_active ≈ issuance_rate_per_second × average_valid_lifetime_seconds

logical_bytes ≈ N_active × average_record_bytes
physical_bytes ≈ logical_bytes
                 + index_overhead + storage_engine_overhead
                 + replication + retained_expired_or_revoked_records
```

This is a rough scale estimate, not a universal law for all traffic. Token renewals, multiple tokens per session, login bursts, early revocations, garbage collection lag, and actual lifetime distributions all affect the outcome.

### Quantitative example

Suppose a system issues an average of **120 access tokens/second** with an average lifetime of **15 minutes = 900 seconds**; each record occupies around **1 KiB as a planning assumption** (covering record data and some overhead, excluding all indexes/replicas):

| Quantity | Calculation | Estimated result |
|---|---|---|
| Concurrently live tokens | `120 × 900` | **108,000 tokens** |
| Logical size at 1 KiB/token | `108,000 × 1 KiB` | **~105.5 MiB** |
| Three equivalent data replicas | `105.5 MiB × 3` | **~316.5 MiB** before extra overhead |
| Tokens issued in one day | `120 × 86,400` | **10,368,000 issuances** |
| If all records retained for 7 days | `10,368,000 × 7` | **72,576,000 records**, far larger than active count |

The 1 KiB/token figure is **illustrative only**; real sizes depend on schema, encoding, indexes, HMAC storage, engine, partitioning, and metadata. The example shows that if long-term auditing is needed, **verification records should be separated** from minimized audit data rather than keeping full hot state for days past `exp`.

### What should be measured before sizing capacity?

- Newly issued tokens per second/minute and spikes during mass user logins.
- Actual lifetime distributions, not just default `expires_in` values.
- Concurrently live tokens by `client_id`, tenant, grant type, and audience.
- Actual record size and total index, replication, and backup footprint.
- Ratio of expired/revoked records awaiting cleanup, TTL job lag.
- Read load from introspection, write load from issuance/rotation/revocation.
- Connection counts, p95/p99 latency, and operational cost when a shard or region fails.

**Do not limit design to bytes/token.** In many systems, dominant costs are query volume, hot keys, read/write performance, and AS dependency limits, not just disk space.

## 8. TTL, expiration, and data deletion policies

Token lifecycles can be viewed at three timestamps:

1. **Token usability window (`exp`):** the AS must treat the token as expired past this mark, even if the record stays in the database.
2. **Record retention in the verification store:** can be deleted immediately after `exp` or kept briefly for operational handling per policy.
3. **Audit retention:** can be longer for investigation/compliance; audit logs should avoid raw bearer tokens or unnecessary data.

Never infer "the record is still in the database so the token is `active`". Introspection must **evaluate `exp` and revocation status on the read path**. Asynchronous TTL cleanup is purely a capacity-reclamation tool.

### Illustrating the difference between `exp` and store TTL

```text
12:00:00  AS phát token; exp=12:10:00
12:09:50  Token còn hạn theo AS
12:10:00  Token đã hết hạn => introspection active: false
12:10:20  Job TTL mới xóa record vật lý
```

From 12:10:00 to 12:10:20, the record may remain on disk yet the token is no longer usable. Similarly, if a token is revoked at 12:03:00, the record may remain for auditing while introspection must return `active: false` once the revocation update takes effect.

### Designing cleanup without causing load spikes

A large burst of token issuances can cause huge numbers of records to expire simultaneously. If using batch scan-and-delete jobs, factor in transaction locks, I/O, replication lag, and impact on introspection paths. TTL indexes/expiration engines, time-based partitioning, bounded batches, or distributed garbage collection can be used as needed.

When caching at the RS, **introspection cache TTL** is distinct from **AS record TTL**. Both must be designed.

## 9. Introspection caching at the Resource Server

When an RS sends an opaque token to the introspection endpoint, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**`active` is the core field** in RFC 7662; other metadata is optional depending on the AS and disclosure policy. The RS must bind audience, scope, issuer/tenant, and sufficiently trusted time conditions for its API; when required info is missing, never grant access on its own.

The RS can cache results to reduce round trips to the AS. Yet an `active: true` result can become **stale** immediately after a token is revoked.

### Example revocation detection window

```text
09:00:00  RS gọi introspection -> active: true; cache TTL 60 giây
09:00:12  AS đánh dấu token revoked
09:00:30  RS nhận request -> cache còn hạn, có thể vẫn cho phép
09:01:00  Cache hết hạn
09:01:01  RS gọi lại AS -> active: false
```

In this example, the window where the RS might accept a revoked token lasts roughly **48 seconds**, absent active cache clearing and other blocking conditions. If the AS has replication lag, add the propagation delay at the node reading state for introspection.

### Cache rules to define

| Question | Principle |
|---|---|
| How long to cache? | `TTL ≤ min(TTL_policy, remaining time until exp)` when `exp` is trustworthy; never exceed token lifetime |
| What if `exp` is missing? | Short contracted TTL or no caching; never assume an infinite token |
| What should the cache key be? | Token fingerprint combined with AS/issuer, tenant, RS, and relevant check context |
| Can `active: false` be cached? | Very briefly per policy; never cache network/`5xx` errors as negative |
| What if AS errors? | **Unexpired** cache may be used per policy; cache miss/expired entries must fail closed |
| Does cache contain sensitive metadata? | Protect memory, access controls, encrypt when appropriate, restrict logs |
| Needs near-instant revocation? | Short TTL, re-verify on sensitive actions, or reliable invalidation |
| What if record permissions change? | RS must still verify business permissions per request, independently of token caching |

With distributed caches shared across multiple RSs, pay special attention to **introspection context**: the AS may disclose differently to different callers. Never take a metadata response meant for one RS and reuse it by default to authorize another RS.

**HTTP caching and application caching** must also align. If the AS applies `Cache-Control: no-store`, do not arbitrarily ignore that HTTP directive for performance; caching must obey protocol and system security contracts.

## 10. How to store access tokens on the client?

Storage considerations for opaque tokens do not stop at the AS. **The client must still hold the access token during its usage window**, and an unreadable bearer token can still be stolen or replayed.

| Client type | Suitable storage choice | Risks to address |
|---|---|---|
| **Web backend/confidential client** | Store token in backend/secret store or protected session store, browser uses session cookie | Protect session cookies, CSRF, XSS, unauthorized token store access |
| **Backend for Frontend (BFF)** | BFF keeps tokens server-side; browser holds HttpOnly/Secure/SameSite session cookie per policy | Session hijacking, CSRF, session store operations, logout |
| **Pure SPA** | May hold access token in application memory; must address refresh flows/reload handling | XSS can read or use tokens; `localStorage` does not resist malicious scripts |
| **Native app** | Use OS-supported secure storage when persisting across sessions (Keychain/Keystore or equivalent) | Compromised device, backups, lock screens, callbacks |
| **Service-to-service** | Token in memory or credential manager with restricted access | Keep tokens out of configs, CI logs, monitoring, or images |

No **storage location is completely immune** if the client or OS itself is compromised. Choose storage according to environment and threat model; shorten access token lifetimes, limit permissions, and avoid tokens persisting longer than the working session unnecessarily.

### Why avoid putting tokens in URLs or logs?

Example to avoid:

```http
GET /orders?access_token=opq_AAA...
```

Query strings can be saved in browser history, proxies, server logs, analytics, referrers, or monitoring tools. With bearer tokens, anyone obtaining the string can attempt API calls while it remains valid.

Prefer headers:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_AAA...
```

**Never log the entire `Authorization` header**. Mask or strip token fields in access logs, exceptions, traces, and request debugging.

### Access tokens and refresh tokens should not share the same storage policy

Refresh tokens typically live longer, are used at the **token endpoint** to obtain new access tokens, and should not be sent to RSs. Protecting refresh tokens, rotation/sender-constraining where suitable, binding usage to clients, and revocation policies must be designed separately. Short opaque access tokens do not make insecurely stored refresh tokens low-risk.

## 11. Fault tolerance of the state store

A reference token design depends on **the reliability of the storage and lookup path**. If the token store fails, the AS may be unable to introspect; the RS must properly distinguish **token not found** from **data store unreachable**.

```mermaid
flowchart TD
    A["RS gửi token cần kiểm tra"] --> B{"Cache introspection còn hạn?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection"]
    D --> E{"AS tra cứu được token store?"}
    E -- Không --> F["Lỗi phụ thuộc, không có trạng thái token mới"]
    E -- Có --> G{"Record hoạt động?"}
    G -- Không --> H["active: false -> từ chối token"]
    G -- Có --> I["active: true + metadata được phép"]
    I --> C
    F --> J["RS fail closed nếu không có cache còn hạn"]
    C --> K["Kiểm tra audience, scope, quyền nghiệp vụ"]
```

**Never return `active: false` due to a database timeout.** It can cause systems to misreport users/tokens as invalid when the AS actually lost a dependency. Conversely, **never return `active: true` just to keep the API available** when no valid verification data remains.

Operational measures to consider:

- **Replication and backups:** protect the state store against hardware failures; test recovery.
- **Read consistency:** ensure a revoked token does not keep returning `active: true` longer than the SLO due to lagging read replicas.
- **Timeout/retry bounds:** use timeouts, backoff, circuit breakers, and concurrency limits to avoid amplifying errors.
- **Controlled caching:** reduce dependency on the primary store, yet bound TTL so revocation requirements are not broken.
- **Partitioning and tenant controls:** prevent one customer's traffic from bringing down the platform; block cross-tenant access.
- **Data alerts:** monitor lookup error rates, replication lag, cleanup lag, active token count, and index size.
- **Failure drills:** lost token store, Redis eviction, full disk, failover, newly issued token not yet visible on replica, cross-region revocation.

### Data loss risk when using a cache as the primary source

If the token store has **eviction** behavior like a RAM-bounded cache, uncontrolled eviction can make valid access tokens **vanish**. That is an availability incident; never recover by **allowing unfound tokens**. Choose appropriate durability/eviction policies, back with a durable store, or accept and explicitly document conditions where the system rejects tokens upon state loss.

### Recovery and migration

When changing schemas or HMAC keys, ensure live tokens remain lookable during transition. Versioned fingerprints and dual lookup over a controlled window can be used, retiring the old key once old tokens expire. Failed migrations not only lose data but can force users to re-authenticate, so test backup/restore and canaries.

## 12. Comparing storage efficiency of opaque tokens and JWTs

| Criterion | Reference opaque access token | Locally verified JWT access token |
|---|---|---|
| Does token string contain RS-readable metadata? | Untrusted by RS; metadata resides at AS | Structured, readable claims; signature and claims must be verified before trusting |
| Need to store a record for **each access token**? | **Usually yes** if using a lookup handle | **Not mandatory** if verifying only signature and lifetime |
| Early revocation | AS can update record; RS sees on re-verification | Needs extra mechanism if unwilling to wait for `exp` |
| Lookup during request handling | Usually has introspection/cache and state store reads on miss | Can verify offline if trusted keys and policy exist |
| AS record indexes/TTL | Critical for stateful systems | Not mandatory for stateless access tokens, though audit/refresh/revocation may still need state |
| Data readable by token holder | Usually minimal directly readable info in handle | Standard signed JWT payload is readable; signing is not encryption |
| Primary operational cost | State store, introspection, cache, revocation sync | Key distribution/rotation, signing algorithms, claim checks, revocation management if required |
| Resource-level authorization | **Must still be checked by RS** | **Must still be checked by RS** |

Do not claim "JWTs need no storage" in all cases: the AS may still store refresh tokens, grants, sessions, and audit logs; systems requiring early revocation may also store separate state. Nor claim "opaque always uses a database": an AS-verified self-contained opaque token has different trade-offs.

## 13. Design scenario: multi-tenant SaaS platform

Suppose a document management platform has:

- 6 Resource Servers using opaque bearer access tokens.
- AS issuing 120 access tokens/second at steady load; 15-minute token lifetime.
- Ability to revoke tokens when administrators lock sessions.
- RSs introspecting via AS, with some RSs caching `active: true` for up to 20 seconds.
- Need to isolate token data per tenant and restrict metadata disclosed to RSs.

One design approach:

**Primary token store:** high-entropy token handle; store HMAC fingerprint as lookup key and minimal metadata such as `client_id`, `sub`, `tenant_id`, `scope`, `aud`, `exp`, `status`, and `grant_id`. Unique index on fingerprint and indexes for revocation/cleanup as needed.

**AS introspection:** authenticates RS, queries record, checks unexpired/unrevoked status, and filters response by permission. When the database is unavailable, returns a dependency error rather than returning a token status without evidence.

**RS cache:** uses keys separating AS/tenant/RS, TTL ≤ 20 seconds and never exceeding `exp`. If a hard revocation target is 10 seconds, a 20-second TTL is insufficient without proven invalidation/recheck.

**Client:** browsers do not hold refresh tokens in JavaScript when a BFF architecture can keep tokens server-side; access tokens are never written to logs or URLs.

**Capacity:** at 120 tokens/second and a 900-second lifetime, roughly 108,000 concurrently active access tokens are expected at steady state. Actual storage must add records/indexes/replicas, other token types, cleanup backlog, and audits.

### An introspection load estimate

If the API handles **25,000 requests/second** requiring tokens and empirical cache hit rate reaches **90%**, ideal cache-miss requests sit around:

```text
introspection_rps ≈ 25.000 × (1 - 0,90) = 2.500 request/giây
```

This is only a rough formula: one API request can trigger multiple verifications, cache stampedes, or error retries increasing real load. Without caching, load can approach total API requests. Peak load, p95/p99 latency, and database throughput must be measured to confirm the AS and token store can keep up.

## 14. Common mistakes

| Misconception | Accurate understanding |
|---|---|
| "Opaque means you must store the entire raw token in the database." | Secure fingerprints can be stored as keys; opaque designs without per-token storage also exist |
| "Short token means small total storage." | Metadata, indexes, replication, and retention can occupy far more space than the token handle |
| "At expiration, the record disappears at the exact `exp` second." | Physical deletion can lag; the AS must still reject expired tokens |
| "If the database fails, treat tokens as nonexistent and keep going." | Must distinguish store failures from nonexistent tokens; grant no access without proof |
| "If Redis/cache has a token record, AS can skip all checks." | AS still evaluates state, lifetime, context, and introspection permissions |
| "Revoking a token at AS means every RS knows immediately." | Caches and multi-region sync can delay detection |
| "Opaque tokens can't be read so localStorage is definitely safe." | Malicious scripts can still steal or use bearer tokens; protect storage locations |
| "Introspection cache works across any audience/tenant." | Metadata and introspection permissions can differ per caller; isolate contexts |
| "JWTs are always stateless with zero storage." | Refresh tokens, grants, revocation/denylists, and audits may still require storage |
| "`active: true` alone grants access." | RS must still verify issuer, audience, scope, timing, and resource permissions |

## 15. Checklist for opaque token storage efficiency

- [ ] Clarify whether the opaque token is a **reference handle**, AS-internal self-contained, or hybrid model.
- [ ] Access tokens are generated by a CSPRNG with high enough entropy; never predictable from incrementing IDs.
- [ ] Avoid storing raw bearer tokens; consider HMAC/fingerprints and protect lookup keys.
- [ ] Token records hold minimal metadata needed by AS and RS, including scope/audience/time bindings.
- [ ] Have an authoritative token state source with appropriate durability and consistency.
- [ ] Issue tokens only after required data persists successfully; avoid issuing un-introspectable tokens.
- [ ] Have efficient lookup indexes, collision handling, TTL cleanup, and separated retention/audits.
- [ ] Size active token counts, bytes/record, indexes, replication, cleanup backlog, and introspection load.
- [ ] Introspection authenticates/authorizes callers, returns properly typed `active`, distinguishes not-found from storage failure.
- [ ] RS cache has bounded TTL, separates issuer/tenant/audience/caller; never caches network errors as `active: false`.
- [ ] Revocation latency accounting for AS replication, RS cache, and invalidation has been measured.
- [ ] Clients store access/refresh tokens according to app type, preventing leaks via XSS, URLs, logs, or devices.
- [ ] Timeouts, bounded retries, circuit breakers, failover/restore plans, and schema/HMAC key migrations are in place.
- [ ] Resource Servers still check scope, audience, tenant, and per-resource access permissions regardless of token storage.

## 16. Scenario-based self-check

**Question 1.** An RS receives a 43-character opaque token. Can one conclude the AS stores only 43 bytes for the token?

**Answer:** No. 43 characters describes the size of the transmitted handle, while the AS may store metadata, state, indexes, and replicas of the record; or it may use another opaque model that does not store per-token rows.

**Question 2.** The primary token store times out while the AS is introspecting. May the AS return `{"active": false}` as if the token does not exist?

**Answer:** Never equate store failures with token state. The AS should surface a service error; the RS grants no access without an unexpired cache/check and handles it as a dependency error.

**Question 3.** A token expires at 11:00, and the record cleanup job runs at 11:05. During those 5 minutes, is the token still usable?

**Answer:** No. The AS must evaluate `exp` and treat the token as inactive from expiration onward, regardless of whether the physical record remains.

**Question 4.** An RS caches `active: true` for 60 seconds; the AS revokes the token after 10 seconds. Does revocation take effect immediately at the RS?

**Answer:** Not guaranteed. The RS may use unexpired cached metadata until TTL ends or reliable invalidation arrives. Measure revocation detection bounds and adjust policy.

**Question 5.** A client uses opaque bearer tokens and stores them in `localStorage`. Tokens cannot be decoded into claims. Does this prevent theft via XSS?

**Answer:** No. Malicious JavaScript can still read or use tokens stored in the browser; opaqueness does not prevent bearer credential leakage.

**Question 6.** A platform wants to shrink token record volume yet still needs early revocation before expiry. Can self-contained opaque tokens be used?

**Answer:** Yes, though revocation/session/grant state or an equivalent check mechanism must be designed, reducing pure stateless benefits. Compare end-to-end architectures on cost and revocation requirements.

## Key takeaway

**Storage efficiency of opaque access tokens is a system-wide architectural issue.** In the reference token model, the token string can stay short because the AS holds lookup-capable metadata and state; this aids authorization and revocation yet incurs record, index, consistency, introspection, and caching costs. **Opaque does not strictly mean stateful per-token**, and **JWT does not strictly mean zero storage**. Good design must combine high-entropy tokens, minimal metadata, trusted state sources, proper TTL/cleanup, revocation-latency-bounded caching, secure client storage, and AS error handling grounded in denying access without sufficient evidence.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
