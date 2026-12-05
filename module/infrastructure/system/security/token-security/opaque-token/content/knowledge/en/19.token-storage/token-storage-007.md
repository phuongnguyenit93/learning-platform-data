# Record TTL

> **Chapter:** Token storage  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand how to design and operate **Token Record Time To Live (TTL)** in OAuth 2.0 systems using **opaque access tokens**. Distinguish **when a token loses validity** from **when the data store deletes the record**, configure TTL on Redis/SQL/NoSQL, handle early revocation, introspection, caching, multi-node setups, and outages safely.

## 1. What Is Record TTL, and Why Can't You Rely on It Alone?

In systems using **opaque access tokens**, the Authorization Server (AS) usually generates an unpredictable string, then stores a **token state record** in a data store for lookup when a Resource Server (RS) performs introspection.

A record might store:

~~~yaml
token_record:
  token_lookup_key: "<protected-lookup-digest>"
  token_class: "access_token"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  revoked_at: null
  purge_after: "2030-01-01T09:20:00Z"
~~~

This is an **illustrative schema**, not a mandatory OAuth standard structure.

**Record TTL (Time To Live)** refers to **how long a record is retained in the store** before being considered storage-expired or eligible for deletion. Databases can enforce TTL via different mechanisms: automatic key expiration, TTL indexes, cleanup jobs, data partitioning, or retention policies.

Distinguish:

- **Token validity / token expiration:** is the token still **permitted for use**? The AS checks conditions such as **now < expires_at**, unrevoked status, and active grant/policy.
- **Record TTL / physical retention:** is the token record still **stored for lookup**, and when does the system actively clean it up?
- **Introspection cache TTL:** how long may the RS reuse a **verified introspection result** before querying the AS again?

**Most important conclusion:** *An undeleted record does not prove a token is still valid; a deleted record also does not automatically prove the system has fulfilled all revocation, audit, or replay-detection requirements.*

### 1.1. Typical Scenario

The AS issues a token at **09:00** with a 15-minute lifetime:

~~~text
09:00:00  AS phát hành token, expires_at=09:15:00
09:00:00  Token record được lưu vào database
09:15:00  Token hết hạn theo metadata
09:15:30  Database vẫn còn record vì job xóa chưa chạy
09:15:30  RS gửi introspection
09:15:30  AS PHẢI trả active=false
09:20:00  Job cleanup xóa record theo retention policy
~~~

**Wrong:** Allowing the token at 09:15:30 because the record still exists.

**Right:** The AS checks **logical expiration** and returns **active=false** starting at 09:15:00, regardless of when cleanup runs.

### 1.2. Why Is Record TTL Needed?

An AS issuing millions of tokens can generate continuously growing record volumes. Without a retention policy:

- The token store grows without bound, hurting cost, memory, indexes, and backups.
- Introspection lookups gradually slow down if indexes or data structures are unmanaged.
- Expired records continue holding metadata about Clients, subjects, scopes, and audiences.
- Data-minimization and deletion policies may go unmet.
- Recovery, synchronization, or migrations become heavy.

TTL helps **free resources and reduce how long unnecessary metadata is retained**. However, TTL must serve the authentication architecture and **must never become the sole rule deciding access permissions**.

## 2. Three Clocks: Token, Record, and Cache

| Concept | Where applied | Meaning | Decides whether token is active? |
|---|---|---|---|
| **issued_at** | AS / token record | Issuance timestamp | No, context only |
| **expires_at** | AS / token record | Boundary when token loses validity | **Yes**, time condition |
| **exp** | Introspection response | Expiration boundary published by AS | RS uses to bound acceptance |
| **expires_in** | Token endpoint response | Lifetime duration announced to Client | Client uses to schedule requesting a new token |
| **record TTL** | Redis/SQL/NoSQL | How long the record exists/is eligible for deletion | **Not directly** |
| **purge_after** | Token store/audit policy | Boundary when physical data may be purged | No, retention only |
| **positive cache TTL** | RS | How long `active=true` is cached | Affects decision freshness |
| **negative cache TTL** | RS | How long `active=false` is cached | Affects how RS detects changes |
| **grant/session expiration** | AS | Limit of grant or session | May be an additional condition per policy |
| **revocation timestamp** | AS | When the token was invalidated | **Yes**, if state has been applied |

### 2.1. Absolute Timestamps and Durations

Example:

~~~text
issued_at       = 2030-01-01T09:00:00Z
token_lifetime  = 900 seconds
expires_at      = 2030-01-01T09:15:00Z

retention_grace = 300 seconds
purge_after     = 2030-01-01T09:20:00Z

RS positive cache policy = max 20 seconds
~~~

**expires_at** and **purge_after** are absolute timestamps; **token_lifetime**, **retention_grace**, and **cache TTL** are durations.

Do not confuse **900 seconds** with Unix timestamp exp, or Unix timestamp **1893489300** with a 1,893,489,300-second TTL.

### 2.2. At the Exact Expiration Boundary

Per the meaning of exp referenced by introspection in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4):

~~~text
token chưa hết hạn: now_epoch_seconds < exp_epoch_seconds
token đã hết hạn:   now_epoch_seconds >= exp_epoch_seconds
~~~

Therefore at **09:15:00** the token in the example has already expired, regardless of whether the record is deleted at 09:15, 09:20, or later.

### 2.3. Record TTL Is Not Session TTL

A user logging out of the UI at 09:03 does not by itself prove the AS has revoked their access tokens. Conversely, a user session may remain alive after a specific access token has expired.

When session or grant deletion policies apply, the AS must explicitly define which tokens/grants are invalidated, and which records must still be retained for auditing or preventing reuse. Never use the **user session** TTL directly in place of the **opaque access token** TTL.

## 3. State Store Architecture for Opaque Tokens

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Xin token qua HTTPS"| A["Authorization Server"]
    A -->|"CSPRNG"| T["Opaque token"]
    T -->|"Lưu digest / metadata + expires_at"| S[("Token state store")]
    A -->|"access_token, expires_in"| C
    C -->|"Bearer access token"| R["Resource Server"]
    R -->|"HTTPS introspection"| A
    A -->|"Tra cứu digest"| S
    S -->|"status, expires_at, aud, scope..."| A
    A -->|"active, exp, scope, aud"| R
    S -.->|"Cleanup theo purge_after"| P["Retention / TTL worker"]
~~~

On the AS side, components may include:

1. **Token issuer:** verifies Client/grant, chooses scope, audience, and TTL.
2. **Token state store:** stores records or token references, state, and expiration.
3. **Introspection endpoint:** verifies caller, then checks token and metadata to return allowed active/claims.
4. **Revocation endpoint:** updates state upon valid revocation requests.
5. **TTL/cleanup controller:** purges eligible records per retention policy.
6. **Audit/observability:** logs appropriate events without exposing raw bearer tokens.

They can live inside one service or be split into multiple components. **Cleanup must never be the only component aware a token has expired**.

### 3.1. Lookup Keys Must Be Safe

Opaque tokens are usually high-entropy values generated by a CSPRNG. The AS can use:

~~~text
raw_token
    │
    ▼
HMAC(server_lookup_key, raw_token)
    │
    ▼
token_lookup_key ──> token_record
~~~

Storing an **HMAC digest** reduces raw token exposure risk if database dumps or logs are accessed. Practical implementations must protect the HMAC key, support rotation/migration, and restrict data read privileges.

Never use the first few characters of a token as the sole lookup key; never turn **token_lookup_key** into another bearer credential automatically accepted by the system.

### 3.2. Metadata Must Be Stored Consistently

A suitable storage record usually contains:

| Metadata group | Example | Purpose |
|---|---|---|
| Token identifier | token_lookup_key, token class | Accurate lookup and preventing token confusion |
| Subject/Client | client_id, subject (if present) | Permission context |
| Issuer | issuer ID | Avoid mixing ASs |
| Audience | orders-api | Restrict Resource Servers |
| Scope | orders:read | Restrict actions |
| Timestamps | issued_at, expires_at | Token validity |
| Status | active, revoked, invalidated | Early revocation |
| Grant/family | grant ID, refresh family | Lifecycle binding |
| Retention | purge_after | Controlled cleanup |
| Version/policy | record version, policy version | Sync, migration, cache invalidation |

**The AS must store enough metadata to return introspection per policy**; not every field has to be disclosed to the RS in the response.

## 4. Logical Expiration Differs from Physical Deletion

This is the most critical boundary when designing record TTL.

### 4.1. Logical Expiration: A Security Decision

The AS evaluates:

~~~text
logical_active =
    token_record_exists
    AND token_record.status == "active"
    AND now < token_record.expires_at
    AND grant_and_client_policy_allows_use
    AND token_context_is_valid_for_caller
~~~

The formula is illustrative; the AS may enforce additional constraints.

An expired token must be **inactive** even when the database has not deleted its record yet.

### 4.2. Physical Deletion: Resource Housekeeping

A cleanup job or TTL engine can:

- Delete records past **purge_after**.
- Clean indexes, partitions, and key-value entries.
- Adjust retention/audit data per policy.
- Reclaim memory and storage costs.

Deletion tasks **can run asynchronously**, face load, or pause. Therefore, physical deletion timing must never be used as the **sole security clock**.

### 4.3. Four States to Distinguish

| Token state | Record present? | now < expires_at? | Introspection decision |
|---|---|---|---|
| Active, unexpired | Yes | Yes | May be active=true if all other conditions pass |
| Active yet past expiration | Yes | **No** | **active=false** |
| Revoked early | Yes | Yes | **active=false** |
| Record does not exist | No | Unknown | **active=false** for token query |

For the last state, never assume a record miss means “token is active yet already cleaned up”; if the token is absent from the authoritative store, the AS has no evidence confirming the token exists. Distinguish a **true miss** from **connection errors or unsynchronized data**.

### 4.4. A Typical Security Bug

~~~python
# SAI: Bản ghi tồn tại không có nghĩa token còn hợp lệ.
record = token_store.find_by_digest(lookup_key)
if record is not None:
    return {"active": True}
~~~

Even when a token store has auto-expiring TTLs, a record may linger after the token expires; furthermore, the record may have been revoked prior to expiration.

~~~python
# ĐÚNG VỀ NGUYÊN TẮC: trạng thái và thời hạn được xét độc lập.
record = token_store.find_by_digest(lookup_key)
if record is None:
    return {"active": False}
if record.status != "active" or now >= record.expires_at:
    return {"active": False}
# Còn cần kiểm tra grant, caller policy, audience và các điều kiện khác.
~~~

## 5. Three Common Retention Policies

### 5.1. Delete Almost Immediately Upon Expiration

~~~text
expires_at = 09:15:00
purge_after ≈ 09:15:00
~~~

Suitable when access token records only serve state verification, and audit/revocation data is managed separately.

**Trade-offs:**

- Saves resources.
- Reduces ability to look up token history in the hot store.
- If cleanup runs early due to clock/TTL bugs, unexpired tokens may be rejected.
- Incident analysis must rely on audits or other data stores.

### 5.2. Retain Briefly After Expiration

~~~text
expires_at       = 09:15:00
retention_grace  = 05:00
purge_after      = 09:20:00
~~~

The grace window **does not extend the token**. It can serve:

- Tracking/auditing events after expiration.
- Diagnosing token request/response or introspection consistency.
- Ensuring state data remains available across a migration/replication window.
- Replay checks under a dedicated policy when genuinely required.

If longer retention is needed for investigation or compliance, separate **minimal audit metadata** from **token records usable for permission checks**, with separate access controls and retention durations.

### 5.3. Separating Hot Token State and Audit/Tombstones

A common design:

~~~text
Hot token store:
  token digest + active metadata
  TTL gần expiration/purge_after

Revocation/replay state:
  revoked identifiers, family status, tombstones
  TTL theo thời hạn còn rủi ro replay

Audit store:
  request ID, event type, timestamps, safe identifiers
  retention theo quy định, không chứa raw token
~~~

Never copy sensitive data into audits just to “keep everything”. Define which data types are actually needed, their retention duration, access rights, encryption, and deletion procedures.

### 5.4. Choose Retention by Purpose, Not Habit

| Policy | Pros | Risks to manage |
|---|---|---|
| Delete at expiration | Saves state-store space | No records left for investigation; early cleanup |
| Delete after expiration + grace | Easier tracing and sync | Metadata kept longer; must check logical expiry |
| Separate tokens and tombstones | Easier to keep replay/deny state separately | More complex; must design per-type TTLs |
| Audit longer than hot state | Fits separate investigation/retention | Data permissions, compliance, and redaction |

**There is no single TTL for every OAuth record type.** Access token records, refresh token families, authorization codes, grants, replay state, and audit logs serve different purposes.

## 6. Redis: Using Key TTLs Safely

Redis is a popular choice for opaque token stores or state caches because of fast access and built-in key expiration. However, you must accurately distinguish **key TTL** from **access token expiration**.

### 6.1. Attaching TTL When Storing Tokens

Suppose a token is issued with:

~~~text
issued_at  = 1893488400  (2030-01-01T09:00:00Z)
expires_at = 1893489300  (2030-01-01T09:15:00Z)
~~~

Redis commands under the implementation contract can be:

~~~text
SET token:<digest> <serialized-record> EX 900 NX
~~~

**EX 900** sets a relative 900-second TTL starting when Redis processes the write command, not necessarily at the exact `issued_at` decided by the AS.

If the app takes time between `issued_at` and writing Redis, **EX 900 may keep the key alive after `expires_at`**. This is acceptable if introspection **always checks `expires_at`**, yet key existence must never be used to conclude the token is active.

### 6.2. Absolute Expiration Using EXAT

Redis can support expiration by Unix seconds timestamp:

~~~text
SET token:<digest> <serialized-record> EXAT 1893489300 NX
~~~

Here, Redis is instructed to expire the key at an **absolute timestamp**. On supported versions, this keeps storage TTL aligned closer to token expiration than re-measuring 900 seconds at write time.

**Notes:**

- Syntax and support depend on the **Redis version**; verify against your actual deployment.
- A token store may intentionally retain records past expiration for audit/grace; then **EXAT must match `purge_after`**, not `expires_at`.
- Redis key expiration **does not replace** logical expiration checks at the AS.
- Physical eviction from memory can be affected by internal expiration mechanics.

### 6.3. Reading TTL Does Not Mean Checking the Token

Redis offers operations like **TTL** or **PTTL** to inspect remaining key lifetime.

~~~text
TTL token:<digest>
PTTL token:<digest>
~~~

Yet those commands **do not verify scope, audience, status, grant, or token class**. TTL returning a positive number only tells you the key still has storage lifetime at query time; the token can still be revoked.

Simultaneously, a key may **lack expiration** due to a configuration bug; its existence must never make the AS ignore the `expires_at` field.

### 6.4. Redis Expiration Differs from Eviction

**Expiration** is a key reaching its TTL limit; **eviction** is Redis removing keys under memory policies when reaching limits under memory pressure. They are two different things.

| Phenomenon | Cause | Impact on opaque token store |
|---|---|---|
| Key expired | Key TTL/storage limit reached | Lookup miss after key is treated as expired |
| Key evicted | Memory policy removes key | Token record may be lost **before `expires_at`** |
| Key deleted | App/admin actively deletes | May be revocation or cleanup; must be understood properly |
| Redis unavailable | Network/server/failover error | **No conclusion** on whether token is valid |
| Key exists yet record expired | TTL and token expiration do not match | AS must still return inactive |

If Redis is the **authoritative state store**, early eviction can reject valid tokens due to lookup misses. This is normally an availability fault, not a reason for an RS to **fail open**.

**Never pick an eviction policy that can silently drop token state without explicitly accepting the consequences**. A system may choose `noeviction` and monitor memory, or use a more durable backend depending on requirements.

### 6.5. Overwrite Commands Can Strip TTL

Some key-updating operations alter or drop expiration depending on the command and usage. Therefore, when updating token state, test that **storage expiration is not inadvertently stripped or silently extended**.

Example of a buggy design:

~~~text
Token đã cấp với exp=09:15.
09:05: SET key <record-updated>   (không bảo toàn expiration theo cách dùng)
09:15: Key vẫn còn vô thời hạn.
~~~

Although the **logical check still prevents using expired tokens**, this bug creates retention leaks and causes unbounded store growth.

**Solution:** use commands/upserts with explicit TTL policies, verify atomic updates, or reset absolute expiration to **`purge_after`** after updating. Avoid separate GET → SET when concurrent writers exist.

### 6.6. Redis Keyspace Notifications Are Not Guaranteed Revocation Sources

Redis can emit notifications on key expiration, yet those notifications must not be treated as the **sole durable event log** for token revocation or auditing. Across disconnects, restarts, or infrastructure changes, notification mechanisms do not replace a resilient state-notification workflow.

**Token state must be verified from the authoritative store** or a dedicated guaranteed state-distribution mechanism.

## 7. SQL: Managing `expires_at` and Cleanup Jobs

With relational databases, storing **`expires_at`** in a timestamp column and purging on schedule is common rather than relying on native key TTLs.

A conceptual table:

~~~sql
CREATE TABLE oauth_access_token_record (
    token_digest     BYTEA PRIMARY KEY,
    issuer_id        TEXT NOT NULL,
    client_id        TEXT NOT NULL,
    subject_id       TEXT,
    audiences_json   TEXT NOT NULL,
    scopes_json      TEXT NOT NULL,
    issued_at        TIMESTAMPTZ NOT NULL,
    expires_at       TIMESTAMPTZ NOT NULL,
    purge_after      TIMESTAMPTZ NOT NULL,
    status           TEXT NOT NULL,
    revoked_at       TIMESTAMPTZ
);

CREATE INDEX idx_oauth_token_purge_after
    ON oauth_access_token_record (purge_after);
~~~

The syntax above uses PostgreSQL style to illustrate **schema**, omitting CHECK constraints, partitioning, foreign keys, encryption, locking, and access control.

### 7.1. Introspection Must Still Check `expires_at`

A query can retrieve state and expiration conditions:

~~~sql
SELECT token_digest, issuer_id, client_id, audiences_json,
       scopes_json, expires_at, status
FROM oauth_access_token_record
WHERE token_digest = :digest;
~~~

Then the AS must check **status, `expires_at`, grant/policy, and caller authorization**. Time predicates can be pushed into the query if consistent with transactions and context, yet never equate **record exists** with **active**.

### 7.2. Cleanup Is a Separate Task

Conceptual example:

~~~sql
-- Pseudocode SQL: chạy theo batch, transaction và cơ chế phân trang phù hợp.
DELETE FROM oauth_access_token_record
WHERE purge_after < CURRENT_TIMESTAMP;
~~~

**Never run a massive DELETE statement on a production table without evaluating locks, I/O, WAL/replication lag, and rollback options.**

Recommended practices:

- Delete in bounded **batches**.
- Index to support purge queries.
- Monitor deleted row counts and cleanup durations.
- Limit contention with introspection queries.
- Use time-based partitioning when scale and queries suit.
- Design backups/restores and audit retention separately.

### 7.3. Time-Based Partitioning

With huge token volumes, partitioning by time ranges can make dropping old data cheaper than row-by-row DELETEs. However, ensure:

- Partitions contain only records truly eligible for purge.
- Tokens with longer `expires_at`/`purge_after` are not accidentally dropped.
- Foreign keys and still-needed grant/revocation state are not broken.
- Dropping partitions does not leave data exposed in backups past retention policies.

### 7.4. Transactions and Consistency at Issuance

The AS should return the access token **only after the token record is persisted at the required consistency level**. If the AS returns the token first and the transaction fails, the RS may introspect immediately and see the token as “non-existent”.

This is an issuance consistency bug, not an inherent TTL flaw. The TTL job must never delete records **before `expires_at`** due to misjudged timestamps or time zones.

## 8. NoSQL TTL: Do Not Assume Exact-Time Deletion

Many NoSQL databases support TTL, yet execution characteristics vary.

### 8.1. MongoDB TTL Indexes

A design may create a TTL index on a timestamp field such as **purge_after**, per MongoDB capabilities:

~~~javascript
// Ví dụ MongoDB: giá trị purge_after phải là kiểu Date phù hợp.
db.tokenRecords.createIndex(
  { purge_after: 1 },
  { expireAfterSeconds: 0 }
)
~~~

Key points:

- The TTL monitor typically cleans data **asynchronously**, with no guarantee of deletion at the exact microsecond of expiry.
- Introspection must never treat **record still exists** as token active.
- Stored values and Date types must be accurate; wrong field types can silently stop cleanup from running.
- Index/TTL configuration must be tested in production-like environments.

### 8.2. DynamoDB TTL

DynamoDB provides TTL using a configured timestamp attribute, commonly **Unix epoch seconds**. A record might contain:

~~~json
{
  "token_digest": "PROTECTED_DIGEST_EXAMPLE",
  "expires_at": 1893489300,
  "purge_at_epoch": 1893489600,
  "status": "active",
  "audiences": ["orders-api"]
}
~~~

**purge_at_epoch** here is the **storage TTL attribute**, whereas **expires_at** is the token's validity deadline. TTL deletes eligible items **not necessarily immediately**; an item past its TTL can still be read before the system removes it.

Hence, the AS must **compare `now` against `expires_at` and check status itself**. Never let logical validation depend on when an item-sweeper runs.

### 8.3. Custom-Built Key-Value Stores

An internal store may manage TTL via an expiration priority queue or periodic sweeper. Verify:

- Which clock governs TTL?
- Are TTLs persisted reliably across restarts/failovers?
- If the process crashes before cleanup, are expired records still treated as inactive?
- If the sweeper slows under load, does introspection continue checking logical expiration?
- Are revocation updates protected against lost updates?

**Building a reliable TTL engine is no easier than checking `expires_at` on every introspection**; both parts must be implemented independently and tested together.

## 9. TTL and Revocation: Two Non-Equivalent Concepts

A token is issued with:

~~~text
issued_at  = 09:00:00
expires_at = 09:15:00
purge_after = 09:20:00
~~~

The AS revokes the token at **09:05:00** due to suspected credential exposure.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Có quyền theo grant/policy
    Active --> Revoked: Thu hồi trước exp
    Active --> Expired: now >= expires_at
    Revoked --> Retained: Giữ record/tombstone theo policy
    Expired --> Retained: Giữ metadata tới purge_after
    Retained --> Purged: Cleanup
    Purged --> [*]
~~~

At 09:06, the token is **already revoked**, even with 9 minutes remaining before exp and the record still present. Introspection must return **active=false**.

### 9.1. Revocation Should Not Just Be Lowering TTL

A flawed design:

~~~text
Bị yêu cầu revoke lúc 09:05.
AS chỉ đặt Redis TTL còn 1 giây.
Trong 1 giây đó introspection vẫn thấy status="active".
~~~

**Do not** use storage TTL in place of marking invalidation. If revocation must take effect right after a successful update, the AS must update the **logical status** to revoked/invalidated (or an equivalent deny-state mechanism) and make introspection reflect it.

### 9.2. Deleting Records to Revoke: When Is It Suitable?

In a reference store with only **present=valid** semantics, deleting a key can make introspection return inactive. However, such a design must ensure:

- No stale caches or replicas return active beyond the revocation budget.
- No old replica/backup path “restores” the record bypassing deny state.
- No tombstone requirement exists to detect reuse/rotation.
- Auditing does not depend on the record remaining present.
- All lookup errors are distinguished from **record not found**.

For systems with concurrency or refresh token families, **marking revoked / storing tombstones** usually preserves needed reuse-detection info, with tombstone TTL designed for specific requirements.

### 9.3. Do Tombstones Need to Be Kept Forever?

Not necessarily. A tombstone can be kept until the credential can no longer be accepted or replay risks remain, plus retention margins if any.

For **opaque access tokens** with fixed expiration, once all systems enforce **now >= exp → inactive**, keeping revoked records purely to block post-exp usage may no longer be necessary. However, audits, investigations, or token family models may require longer retention.

For **refresh token rotation**, anti-reuse requirements differ; never use short access-token TTLs to govern refresh family tombstones.

## 10. Refresh Tokens and Authorization Codes Need Separate TTLs

Not every credential in OAuth is an access token.

| Record type | Purpose | TTL usually designed around |
|---|---|---|
| **Opaque access token** | Access Resource Server | exp + required retention |
| **Refresh token** | Request new access tokens | refresh expiration, rotation/family state |
| **Authorization code** | One-time token exchange | Very short lifetime and single-use |
| **Revocation tombstone** | Prevent/detect reuse | Replay risk window + policy |
| **Client secret state** | Authenticate confidential Client | Credential lifecycle, never token TTL |
| **DPoP replay/jti entry** | Detect proof replay | Proof/nonce verification window |
| **Introspection result cache** | Reduce AS load | Min(policy TTL, remaining token lifetime) |
| **Audit record** | Investigation/compliance | Separate retention and privacy policy |

### 10.1. Authorization Codes Must Be Single-Use

An authorization code may not yet have reached its TTL yet **already be used**. If the AS only checks whether the record exists, the same code could be exchanged multiple times.

When exchanging codes, the AS must enforce **atomic single-use** plus Client/PKCE/redirect binding. TTL only blocks expired codes; it does not replace anti-replay.

### 10.2. Refresh Token Rotation Must Prevent Races

Suppose two requests using the same refresh token reach the AS nearly simultaneously:

~~~text
Request A: refresh_token=RT1
Request B: refresh_token=RT1
~~~

If both see RT1's record “still has TTL” and issue new tokens, rotation fails. Transactions/compare-and-swap/atomic operations plus reuse detection policies are required.

**Record TTL does not replace consumed/rotated status**, nor does it replace Client and token family binding policies.

### 10.3. Replay State TTL Does Not Equal Token TTL

A DPoP proof has its own time window and jti. Anti-replay jti caches should live for the proof validation window; never extend them to match access token lifetime by default. Conversely, an overly short TTL can allow replays within the same window.

This illustrates why systems need **multiple purpose-specific TTLs**, rather than a single **`TOKEN_TTL_SECONDS`** variable applied to every table.

## 11. “Token Lives Extra Time” Bug from Mixing Relative and Absolute TTLs

Suppose the AS records:

~~~text
issued_at  = 09:00:00
expires_at = 09:15:00
token_ttl  = 900 seconds
~~~

Yet writes to the database at **09:00:12**:

~~~text
Redis SET key value EX 900
key có thể tồn tại đến khoảng 09:15:12
~~~

If the AS **only checks key existence**, the token stays usable for nearly 12 extra seconds past expiration.

Protections:

1. AS stores **absolute `expires_at`**.
2. AS checks **`now >= expires_at`** before returning active.
3. When using native TTL, consider setting the **absolute `purge_after` timestamp** when supported.
4. If using relative duration, compute **remaining lifetime at write time** rather than blindly reusing the initial TTL.
5. Keep necessary safety margins for clock uncertainty; never add unbounded leeway.

### 11.1. Clock Values Must Come from a Trusted Source

AS node and database clocks may drift slightly out of sync. Therefore:

- Synchronize time across nodes with a reliable mechanism.
- Use epoch/UTC and explicit unit conventions.
- Monitor clock drift across issuers, introspection nodes, and storage.
- Avoid writing local timestamps lacking time zones.
- If configuring relative expirations, define the clock authority.
- When large clock skew is detected, prefer **not granting access on uncertain state**.

### 11.2. Seconds and Milliseconds

~~~text
exp_seconds       = 1893489300
exp_milliseconds  = 1893489300000
~~~

If the AS sets native TTL in the wrong unit, keys vanish far too early or linger far too long. Redis uses **EX/PX** for durations and **EXAT/PXAT** for absolute timestamps in respective units; NoSQL engines have their own data types/unit rules.

Never guess units by digit count. Use explicit variable names like **`expires_at_epoch_seconds`** and **`ttl_milliseconds`** and validate bounds during serialization.

### 11.3. Year 2038 and Overflow

Epoch seconds can overflow signed 32-bit integers after 2038. Use sufficiently wide integer and timestamp types, avoiding 32-bit bitwise operators or columns incapable of holding future timestamps.

In JavaScript, when parsing JSON numbers, verify **safe integers** and reasonable bounds before conversion.

## 12. Race Conditions Between Token Issuance, TTL, and Introspection

### 12.1. Returning a Token Before Writing State

A buggy sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant S as Token store
    participant R as Resource Server
    A-->>C: Trả access_token trước khi commit
    C->>R: Bearer token vừa cấp
    R->>A: Introspection
    A->>S: Tìm token
    S-->>A: Not found
    A-->>R: active=false
    A->>S: Ghi record muộn
~~~

The Client holds a token yet the RS rejects it immediately. One cause is uncommitted writes/replication lag; this is a consistency bug to fix at the AS.

**Better design:** persist state at the required consistency level before returning the token, and ensure introspection can read the record immediately per system contract.

### 12.2. Concurrent Cleanup and Introspection

Suppose cleanup wants to delete a record at **`purge_after`** while introspection reads it. When `purge_after` sits sufficiently past `expires_at` per policy, the token is already inactive before cleanup. Yet with clock skew or miscalculated `purge_after`, cleanup might delete an unexpired record.

Test concurrency among:

- Grant issuance.
- Token record creation/update.
- Revocation.
- Introspection.
- TTL cleanup.
- Replication/failover.

Never test only single isolated queries.

### 12.3. Revocation and Lagging Replicas

~~~text
09:05:00  AS cập nhật revoked tại primary
09:05:01  Replica B vẫn có status=active
09:05:02  Introspection node đọc Replica B
~~~

If the AS allows reading from lagging replicas, introspection can return **stale `active=true`**, even before logical expiry.

Solutions by architecture:

- Read from sources with strong enough consistency for revocation.
- Use versions/generations or securely distributed denylists/tombstones.
- Bound and measure **revocation propagation lag**.
- Never arbitrarily fall back from primary read errors to stale replicas without evaluating freshness.
- Set RS cache TTLs aligned with revocation-detection targets.

### 12.4. Lost Updates Can Resurrect Tokens

A dangerous race:

~~~text
A: đọc status=active
B: revoke -> status=revoked
A: ghi lại bản ghi cũ status=active do update metadata
~~~

Use **conditional updates / version checks / transactions** and one-way state transitions when policy demands. Never let TTL, audit-field, or metadata updates overwrite a committed revocation.

## 13. Multi-Region and Failover: TTL Differs Across Nodes

In multi-region systems, a token may be issued in Region A yet introspected in Region B.

### 13.1. Sources of Inconsistency

| Source | Symptom | Risk |
|---|---|---|
| Clock skew | Region B computes `now` differently from A | Wrong expiration verification |
| Replication lag | New token not yet visible in B | False inactive |
| Revocation lag | B has not received revoked yet | False active |
| TTL engines running at different times | Records purged differently | Misses or excess records |
| Failover restores old snapshot | Old records reappear | Revoked tokens may look active |
| Wrong cache namespace | Token from another issuer/audience reused | Wrong permissions |
| Network partition | One region cannot reach source of truth | Cannot verify fresh state |

### 13.2. Safe Handling

- Each token record carries explicit **`expires_at`** and **`issuer`**, independent of app guesses about “how much TTL remains on arrival”.
- Design read consistency sufficient for issuance/revocation targets.
- Use invalidation or versioning mechanisms where needed.
- Never restore an old snapshot and **skip revocation events that occurred after the snapshot**.
- Never use expired cached token results to work around multi-region errors.
- When data is unavailable, RS **fails closed** unless valid verified unexpired metadata exists per policy.

### 13.3. Negative Caching Can Prolong False Inactives

Suppose Region B has not yet seen a newly issued token record and returns `active=false`, and the RS caches that result for 60 seconds. Even if replication finishes 1 second later, the Client keeps getting rejected.

Therefore **negative cache TTL** needs its own design—typically short and tied to issuance/replication consistency. Never mechanically copy token TTL or positive cache TTL to negative caches.

## 14. Record TTL and Introspection Cache Are Two Different Policies

For opaque tokens, the RS typically sends introspection requests per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

The AS checks that the **caller is permitted to introspect**, then looks up the token record and verifies status and expiration. A response:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

### 14.1. Positive Cache TTL

If the AS returns `exp`, a conceptual RS formula:

~~~text
remaining = exp - now_epoch_seconds

positive_introspection_cache_ttl = max(
    0,
    min(policy_max_cache_ttl, remaining - safety_margin)
)
~~~

Example:

~~~text
now                = 09:14:40
exp                = 09:15:00
remaining          = 20 seconds
max cache TTL      = 60 seconds
safety margin      = 3 seconds
effective cache TTL= 17 seconds
~~~

**The RS must not cache `active=true` past token expiration**. On a cache hit, still recheck `exp`, audience, scope, and request policies.

### 14.2. Negative Cache TTL

A result:

~~~json
{"active": false}
~~~

can be briefly cached to dampen repeated invalid-token attacks. However, distinguish:

- **Non-existent token** may stem from spoofed requests or replication lag.
- **Revoked token** will not self-restore under policy.
- **Expired token** never reactivates simply because cleanup has not deleted it.
- **AS error/timeout** **is not** `active=false` and must not be cached as an inactive token conclusion.

Never store negative caches indefinitely simply because a record was not yet found.

### 14.3. Cache Keys Must Carry Context

~~~text
cache_key =
    HMAC(cache_secret, raw_access_token)
    + trusted_issuer_id
    + resource_server_audience
    + tenant_or_validation_policy_context
~~~

Parts must be encoded/concatenated unambiguously.

If **orders-api** receives `active=true` from the AS for its caller context, **payments-api** must never reuse that entry and assume the token works at payments-api. Caches must separate issuer, RS, audience, policy, and tenant where appropriate.

### 14.4. `exp` Is Optional Under RFC 7662

Under RFC 7662, **`active`** is required; **`exp`** and other metadata are optional.

If the AS omits `exp`, the RS needs a clear contract:

1. Require the AS to always return `exp` by policy.
2. Introspect every request without caching `active=true`.
3. Cache very briefly if the AS guarantees expiration/active checks and the staleness risk is accepted.

**Never fabricate `exp = now + 24 hours`** because a response omitted `exp`. AS record TTL is also not an external data source the RS can know.

## 15. Pseudocode for Safely Storing Records at the Authorization Server

Python-like pseudocode example. This is not a production OAuth/Redis library; functions must be implemented and tested using trusted components.

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = validate_client_and_grant(request)
    scopes, audiences = authorize_scopes_and_resources(
        client, grant, request
    )

    lifetime_seconds = choose_access_token_lifetime(
        client=client,
        grant=grant,
        scopes=scopes,
        audiences=audiences,
    )
    if lifetime_seconds <= 0:
        raise TokenIssuanceDenied("invalid_lifetime")

    issued_at = now_epoch_seconds
    expires_at = issued_at + lifetime_seconds

    # Policy ví dụ: giữ record thêm 300 giây sau expiration.
    # Đây KHÔNG phải thời gian token còn được chấp nhận.
    retention_grace_seconds = 300
    purge_after = expires_at + retention_grace_seconds

    token = csprng_reference_token(entropy_bits=256)
    digest = hmac_token_lookup_key(token)

    record = {
        "token_digest": digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "audiences": audiences,
        "scopes": scopes,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "purge_after": purge_after,
        "status": "active",
        "version": 1,
    }

    # Ghi atomically, có khóa duy nhất và TTL phù hợp PURGE_AFTER.
    # Không trả access_token trước khi state có thể được introspect.
    token_state_store.insert_atomically(
        digest=digest,
        record=record,
        absolute_storage_expiration=purge_after,
    )

    return oauth_token_success(
        access_token=token,
        token_type="Bearer",
        expires_in=lifetime_seconds,
        granted_scopes=scopes,
        cache_control="no-store",
    )
~~~

### 15.1. Explaining the Design Decisions

- **CSPRNG** generates unpredictable tokens; time must never serve as token secret material.
- **HMAC digest** supports lookup while limiting raw bearer token exposure in storage.
- **`expires_at`** governs logical expiration.
- **`purge_after`** governs when the record becomes eligible for cleanup.
- **`insert_atomically`** must provide appropriate uniqueness, persistence, and consistency.
- **300-second grace** is only an example, not an RFC-mandated value.
- **audience/scope** are constrained by the AS per Client/grant, never copied arbitrarily from the request.
- **Client secrets / refresh tokens** must not live inside access token records without dedicated justification and protections.

### 15.2. What If the Token Store Fails to Save?

If the AS cannot persist the token record, it must not return an access token success as though issued. Return an appropriate temporary error and handle retries per idempotency/grant policy.

If a Client receives a token yet the RS cannot introspect it because the record is missing, the system has broken its contract on access token usability. Never fall back to “`active=true` if the token has a valid prefix” to mask errors.

## 16. Introspection Pseudocode Checking Logical Expiration

~~~python
def introspect_token(raw_token, caller, now_epoch_seconds):
    # RFC 7662: endpoint phải kiểm soát caller được quyền introspect.
    require_authenticated_and_authorized_caller(caller)

    if not bounded_token_input(raw_token):
        return {"active": False}

    lookup_key = hmac_token_lookup_key(raw_token)

    try:
        record = token_state_store.get(lookup_key)
    except StoreUnavailableError:
        # LỖI STORE không giống bản ghi không tồn tại.
        raise IntrospectionTemporarilyUnavailable()

    if record is None:
        return {"active": False}

    # Token phải đúng mục đích và caller được phép hỏi/nhận metadata.
    if record["token_class"] != "access_token":
        return {"active": False}
    if not caller_may_introspect(caller, record):
        return {"active": False}

    # Không dùng "record exists" hoặc storage TTL như bằng chứng active.
    if record["status"] != "active":
        return {"active": False}
    if now_epoch_seconds >= record["expires_at"]:
        return {"active": False}
    if not grant_and_client_still_authorized(record):
        return {"active": False}

    return {
        "active": True,
        "client_id": record["client_id"],
        "scope": serialize_scopes(record["scopes"]),
        "aud": record["audiences"],
        "exp": record["expires_at"],
    }
~~~

**Note:** Depending on the AS and caller contract, other token types or audiences may follow separate policies. The example above is an **introspection contract for RS access-token verification**; RFC 7662 does not mandate every AS to return `active=false` for all refresh tokens in every context.

### 16.1. Never Confuse AS Errors with `active=false`

If the token store times out, the AS has no proof the token does not exist. Internally, distinguish:

~~~text
Lookup success + no record       -> active=false trong ngữ cảnh phù hợp
Lookup success + expired record  -> active=false
Lookup success + revoked record  -> active=false
Lookup failed / store unavailable -> lỗi hạ tầng, KHÔNG tự quy về inactive
~~~

When an RS encounters introspection timeouts/5xx, it must **fail closed** unless holding valid unexpired cache, returning a temporary error per policy rather than arbitrarily turning it into **401 `invalid_token`**.

## 17. Cleanup Pseudocode by `purge_after`

A SQL-like job can scan records past retention:

~~~python
def purge_expired_token_records(now_epoch_seconds, batch_size=500):
    # Worker dọn dữ liệu, không phải cổng xác thực.
    while True:
        candidates = token_state_store.find_purge_candidates(
            purge_after_lte=now_epoch_seconds,
            limit=batch_size,
        )
        if not candidates:
            break

        for record in candidates:
            token_state_store.delete_if_eligible(
                lookup_key=record.lookup_key,
                expected_version=record.version,
                purge_after_lte=now_epoch_seconds,
            )

        report_cleanup_progress_without_raw_tokens()
~~~

**Do not run this pseudocode directly as a production cleanup job**: you need bounded iterations/batches, retries/backoff, transactions, locking, quotas, run-time limits, and error handling.

### 17.1. Why Does `delete_if_eligible` Need Conditions?

While cleanup reads a record, another component might update metadata or revocation state. If cleanup deletes based on a stale copy, it could wrongly purge a record no longer eligible under new policy.

**Conditional deletes / version checks** and controlled state rules prevent data-cleanup jobs from breaking consistency.

### 17.2. How Should Cleanup Failures Affect Introspection?

If the cleanup worker halts while the token store stays healthy:

- Introspection still **rejects** records whose `expires_at` has passed.
- Old records may consume extra storage and cost.
- Emit a **purge backlog** alert and run controlled cleanup.
- Never let an RS grant access because “the record is still in the database”.

**A cleanup backlog is an operational and data issue**, never proof an access token was extended.

## 18. When TTL/Storage Fails: Safe and Fault-Tolerant Handling

A production system must clearly separate faults impacting **availability** from faults risking **wrong security decisions**.

| Scenario | Impact | Handling |
|---|---|---|
| TTL cleanup runs slowly | Expired records remain | Logical expiration still works; alert on backlog |
| Redis evicts key early | Unexpired token gets lookup miss | Reject per authoritative data; treat as availability fault, never fail open |
| Token store timeout | Cannot look up state | AS returns temporary error; RS fails closed |
| Replica has not received new token | Newly issued token treated as inactive | Fix read-after-write consistency/replication |
| Replica has not received revocation | May return stale `active=true` | Bound lag, improve consistency/invalidation |
| Wrong DB timestamp timezone | Tokens expire too early/late | Fix serialization, use UTC, check schema |
| Redis TTL lost on update | Records linger, retention leak | Preserve TTL on updates, monitor |
| Cleanup wrongly deletes unexpired record | False inactive | Conditional deletes, validate `purge_after` |
| Old snapshot restore | Revoked tokens may reappear | Reconcile revocation/generation/deny state |
| Misconfigured HMAC lookup key rotation | Token lookup misses | Rotation/migration plan |
| Expired RS cache | Revoked/expired tokens still accepted | Cap TTL by `exp`, recheck on cache hits |
| Storage pressure | Higher latency, read/write errors | Capacity planning, backpressure, HA |
| AS 401 for introspection caller | RS credential/policy fault | Do not blame user token as expired |
| Backup holds raw tokens | Credentials can leak | Avoid storing raw tokens when unnecessary, protect backups |

### 18.1. Fail Closed Does Not Mean Every Error Is `invalid_token`

If the AS cannot verify due to a store outage, the RS can return:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

A **200 + `{"active":false}`** is an AS conclusion in the token context. **503/timeout** is an inability to verify. Never conflate them, avoiding infinite Client refresh loops or corrupting security metrics.

### 18.2. Caching During AS Failures

You may use **unexpired verified introspection metadata within TTL** matching issuer/audience/tenant/policy and under `exp` if that risk is accepted.

Never use expired **stale cache** simply because the AS is down. When valid evidence runs out, stop granting access.

### 18.3. Capacity Planning

Estimate live records in the store:

~~~text
approx_live_records =
    token_issuance_rate_per_second
    × average_retention_seconds
~~~

Example:

~~~text
100 token/giây × (900 giây token TTL + 300 giây grace)
≈ 120.000 record trong steady state
~~~

This is a simplified steady-state estimate assuming uniform issuance and fixed retention. Reality is also shaped by bursts, revoked records, refresh state, replicas, index overhead, backups, and cleanup lag.

Longer TTLs increase storage costs **even when access tokens already terminated early via revocation**.

## 19. Monitoring TTL and Token Data

An AS can track metrics such as:

| Metric | Meaning |
|---|---|
| Token issuance rate | Rate of creating new records |
| Token lookup latency p50/p95/p99 | Introspection responsiveness |
| Active / inactive counts | State distribution per policy |
| Logical expired record count | Records already past `expires_at` |
| Purge backlog | Records past `purge_after` not yet deleted |
| Oldest purge delay | Maximum cleanup lag |
| Token store memory/storage usage | Capacity and resource pressure |
| Redis eviction events | Detects keys dropped before expiration |
| TTL missing/invalid count | Records missing TTL or with bad `purge_after` |
| Revocation propagation lag | Delay from revocation to nodes/RSs |
| Replica lag / failover events | Data inconsistency |
| Introspection errors vs `active=false` | Separates outages from inactive tokens |
| RS cache hit/miss, TTL distribution | Tracks freshness and AS load |
| Expiration clock drift | Compares clocks across components |

### 19.1. Safe Logging

**Never log:**

- Raw access tokens or refresh tokens.
- Authorization headers, Client secrets, or client assertions.
- Full introspection requests containing tokens.
- Token store dumps reusable to call APIs.

**Log minimally:** request ID, operation type, issuer/Client/RS ID when permitted, error category, processing duration, cleaned record counts, and safe derived token identifiers unusable as bearer credentials.

Audit log retention policies must be managed separately without copying full personal token metadata indefinitely.

### 19.2. Priority Alerts

- Continuously rising **purge backlog**.
- Abnormal rate of tokens lacking TTL/`purge_after`.
- Redis evictions inside an authoritative store.
- Active tokens returned when `now >= exp`.
- Introspection returning `active=true` post-revocation beyond committed budget.
- Spikes in **store unavailable** or `5xx` rates.
- Newly issued tokens not immediately introspectable.
- Clock skew exceeding tested thresholds.
- Restores/failovers dropping revoked state.

Never put **raw tokens** in metric labels because they leak credentials, explode cardinality, and retain secrets too long.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Record exists ⇒ active=true** | Expired/revoked tokens retain access | Check status, `expires_at`, and policy |
| **Slow cleanup ⇒ token extended** | Unintended access extension | Separate logical expiration from deletion |
| **Record TTL = RS cache TTL** | Active cached too long or purged too early | Design separate TTLs by purpose |
| **Deleting Redis key alone marks revocation** | Active window before deletion or stale replicas/caches | Update logical status/deny state and invalidation |
| **Updating records with SET drops expiration** | Retention leaks, storage bloat | Ensure TTL is preserved on updates |
| **Using EX 900 long after issuance** | Key outlives token `exp` | Compute remaining lifetime or use absolute expiration |
| **Mixing epoch ms with seconds** | Deletes far too early or far too late | Strict schemas/units |
| **Trusting TTL indexes to delete on the dot** | Expired tokens treated as active | Compare `expires_at` explicitly |
| **Redis eviction instead of expiration** | Valid tokens lost, false inactives | Capacity/`noeviction` or proper authoritative store |
| **AS returns token before committing record** | RS introspection fails to find it | Consistent write and read before response |
| **Reading stale replicas during revocation** | Revoked tokens stay active | Consistency, versioning, propagation |
| **Backup restore resurrects revoked tokens** | Revocation violated | Reconcile deny state/generations |
| **Not keeping refresh family tombstones** | Fails to detect reuse | Dedicated replay-state retention |
| **Logging raw tokens to debug TTL** | Credentials exposed | Use safe identifiers/redaction |
| **AS timeout returns active=false as if lookup succeeded** | Wrong semantics, refresh storms | Distinguish infrastructure errors |
| **RS fails open when AS disconnects** | Unverified tokens accepted | Unexpired valid cache only; otherwise reject |
| **One TTL for access, refresh, grant, audit** | Deletes data too early or holds too long | Per-record-type policies |
| **Unbounded cleanup batches** | Heavy locks/I/O slowing introspection | Quota/index/monitored cleanup |
| **Cache key using only token prefix** | Wrong context/collisions | Full HMAC + issuer/audience/policy |

## 21. Record TTL Test Matrix

| Scenario | Expected result |
|---|---|
| Newly issued record, valid TTL | Status and `purge_after` saved properly |
| Record present, `now < expires_at`, active | Can return `active=true` when grant/caller/policy pass |
| **`now = expires_at`** | **Introspection returns `active=false`** |
| `now > expires_at`, record still present | `active=false` even before cleanup runs |
| Record purged accurately at `purge_after` | Lookup miss → `active=false` |
| Record revoked before `expires_at` | `active=false` |
| Revocation only shortened storage TTL without changing status | Test catches flawed design |
| Metadata update dropped Redis TTL | Tests/alerts catch missing TTL |
| Relative Redis EX after issuance delay | Does not extend token life; AS still checks `expires_at` |
| Absolute Redis EXAT | Key expires at configured timestamp; still runs logical check |
| Redis evicts unexpired key | Never fail open; logs availability issue |
| Redis unreachable | Infrastructure error, never pretends token is inactive |
| MongoDB TTL cleanup runs late | Token still rejected per `expires_at` |
| DynamoDB item past TTL yet still readable | `active=false` once expired |
| Large SQL cleanup backlog | Does not extend permissions; triggers alert |
| SQL cleanup deletes before `purge_after` | Conditional guard blocks or test catches |
| Node A issues token, Node B introspects immediately | Reads record per consistency contract |
| Node A revokes, Node B replica lags | Lag bounded/monitored |
| Failover restores old snapshot | Does not resurrect revoked tokens |
| Refresh token consumed yet record unexpired | Cannot be reused |
| Authorization code has TTL left yet already used | Cannot be exchanged a second time |
| Tombstone purged before replay window ends | Test detects insufficient retention |
| HMAC lookup key rotation | Unexpired tokens still looked up per plan |
| Token store missing real key/record | Never confirms `active=true` |
| Active token, valid audience, missing scope | RS rejects operation |
| Active token yet audience differs from RS | RS rejects |
| Expired token yet RS cache has `active=true` | RS rejects via `exp` |
| Positive cache TTL higher than remaining token lifetime | TTL capped to remaining time |
| Overly long negative cache right after issuance | Test catches prolonged false inactives |
| Introspection timeout, expired cache | Fail closed, infrastructure error |
| Introspection timeout, policy-valid cache | Usable without exceeding `exp` |
| Cleanup deletes audit logs before retention | Test catches policy violation |
| Store backup holds raw bearer tokens | Checks protection/redaction/storage design |
| Issuance burst fills storage | Backpressure/alerts; never returns unpersisted tokens |
| Clock drift across AS/DB/RS | Never expands permissions; monitored and boundary-tested |
| `now < exp` yet record purged early | Token rejected; investigates availability/data loss |
| Token class is not `access_token` | RS access-token introspection does not confirm active |
| Revoked token overwritten back to `status=active` | Conditional update/version blocks lost updates |

### 21.1. Boundary Testing with a Fake Clock

~~~text
expires_at = 1893489300
purge_after = 1893489600

now = 1893489299  -> token chưa hết hạn theo thời gian
now = 1893489300  -> token đã hết hạn
now = 1893489301  -> token đã hết hạn
now = 1893489599  -> record có thể vẫn lưu nhưng token inactive
now = 1893489600  -> record đủ điều kiện purge
~~~

Use a controlled **fake clock** rather than relying on wall-clock time that causes flaky tests. For storage TTLs with asynchronous cleanup, test **logical active rules** and **cleanup eligibility conditions** separately without forcing cleanup to fire within the exact same second.

### 21.2. Integration Test: Issuance → Introspection → Cleanup

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token store
    participant R as Resource Server
    participant P as TTL cleanup
    C->>A: Xin opaque access token
    A->>S: Ghi record với expires_at, purge_after
    S-->>A: Commit
    A-->>C: access_token + expires_in
    C->>R: Bearer token trước expiration
    R->>A: Introspection
    A->>S: Đọc status/expires_at
    A-->>R: active=true nếu đủ điều kiện
    P->>S: Cleanup kiểm tra purge_after
    Note over A,S: Tại now >= expires_at, record có thể còn tồn tại
    R->>A: Introspection sau expiration
    A->>S: Đọc record hoặc lookup miss
    A-->>R: active=false
~~~

End-to-end tests must ensure **token semantics never depend on cleanup speed**.

## 22. Token Record TTL Implementation Checklist

- [ ] Distinguished **token `expires_at`**, **record `purge_after`**, **RS cache TTL**, and **grant/session TTL**.
- [ ] Token store keeps logical expiration and status unmodifiable by the Client.
- [ ] Introspection **never** treats record existence or positive Redis TTL as proof of active.
- [ ] Introspection returns inactive when **`now >= expires_at`**, even if the record is undeleted.
- [ ] Early revocation updates logical status, not merely shrinking storage TTL.
- [ ] Separate retention policies exist for access, refresh, code, replay/tombstones, and audits.
- [ ] Tokens are not auto-extended when Clients keep calling APIs or records are updated.
- [ ] Tokens are CSPRNG-generated; token lookup keys are protected.
- [ ] Raw bearer tokens are omitted from logs, metrics, traces, and unnecessary backups.
- [ ] Token state is written with sufficient consistency before returning access tokens to Clients.
- [ ] Native TTLs use accurate units and timestamps, preserving expiration across overwrites.
- [ ] Redis eviction/memory policies match the store's authoritative role.
- [ ] For SQL, cleanup uses indexes, batches, transactions, and monitoring.
- [ ] For NoSQL TTL, never assume physical cleanup runs at exact expiration.
- [ ] Revocation/rotation cannot suffer lost updates from TTL or metadata writes.
- [ ] Replicas/failovers cannot resurrect revoked tokens.
- [ ] Multi-region deployments define clock sync, consistency, and revocation propagation lag policies.
- [ ] RS cache keys isolate token digest, issuer, audience, tenant, and policy.
- [ ] Positive cache TTL never exceeds remaining token lifetime when the AS returns `exp`.
- [ ] Negative cache TTL does not unreasonably prolong false inactives after issuance.
- [ ] On AS/token store errors without valid cache, RS **fails closed**.
- [ ] Metrics/errors distinguish **lookup not found**, **`active=false`**, and **storage unavailable**.
- [ ] Alerts exist for purge backlogs, missing TTLs, evictions, clock drift, and replication lag.
- [ ] Tests cover `now=expires_at`, early revocation, late cleanup, premature deletion, races, and failovers.
- [ ] Data cleanup jobs are never treated as the sole token protection mechanism.

## 23. Review Questions

1. How does **record TTL** differ from an **opaque access token's `expires_at`**?
2. Why does a record still existing past `expires_at` fail to prove the token remains active?
3. Should **Redis TTL > 0** ever be used as the sole condition for returning `active=true`?
4. Can **`purge_after`** exceed `expires_at`? Does that extend the token?
5. Why is database TTL cleanup usually not a security clock?
6. How do Redis **EX** and **EXAT** differ in their expiration reference points?
7. When a record is written 12 seconds late, what discrepancy can setting **EX 900** introduce?
8. How do **expiration** and **eviction** differ in Redis?
9. If Redis evicts an unexpired record, may the AS/RS permit the token because “its format looks right”?
10. Why does refresh token rotation need consumed state and anti-replay instead of TTL alone?
11. When a token is revoked before expiration, is cutting TTL to 1 second enough to guarantee immediate inactivity?
12. By what criteria should a tombstone be retained?
13. Why must an **authorization code** remain single-use while still within TTL?
14. A record exists on a replica while primary already marked it revoked: what risk arises?
15. When restoring an old backup, which states can “resurrect” and how must that be prevented?
16. Does an introspection response omitting `exp` mean the access token has no expiration?
17. What is the formula for computing positive cache TTL from `exp`, policy, and safety margin?
18. Why does a **negative cache** need a separate TTL from a positive cache?
19. Which metrics help detect cleanup backlogs and token records missing TTLs?
20. Why should a newly issued access token be returned to the Client only after the record is stored consistently?
21. How can SQL token records be purged without causing excessive table locks?
22. If the AS token store times out, is returning `active=false` a trustworthy verification conclusion?
23. Why can a token with the right audience and unexpired TTL still be rejected by an RS?
24. In multi-region designs, what roles do absolute expiration timestamps and clock synchronization play?

**Remember:** **Record TTL** governs **how long token data is stored**, while **`expires_at`/`exp`** governs **when a token stops being accepted**. With opaque access tokens, the **Authorization Server must verify status, expiration, grant/policy, and context** before returning introspection; the **Resource Server** continues checking **active, audience, scope, expiration, and resource permissions**. Redis/SQL/NoSQL TTLs only assist cleanup and performance, never replacing logical validation. A proper design also needs **revocation/tombstones, concurrency safety, multi-region consistency, `exp`-bounded cache TTLs, and fail-closed behavior when state cannot be verified**.

## Standards References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection requests/responses, active, exp, and token query authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, token endpoint, grants, and `expires_in`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): early credential revocation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token protection and `invalid_token` errors at RSs.
- [RFC 7519 — JSON Web Token, Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): semantics of the `exp` timestamp.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): token and certificate binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and anti-replay proofs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.
