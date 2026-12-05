# Partitioning the Token Store

**Token-store partitioning** is the practice of dividing token data into smaller parts according to deterministic rules so the Authorization Server (AS) can look up, issue, revoke, and clean up tokens efficiently as load grows. With an **opaque access token**, the token held by the client is just a **non-self-describing bearer secret**: information such as **scope, audience, lifetime, and revocation state** is managed on the AS side. The Resource Server (RS) usually needs **OAuth 2.0 Token Introspection (RFC 7662)** to verify token validity and receive metadata.

When a store holds millions of tokens, a single table or node can become a bottleneck. However, partitioning incorrectly can be worse than slow queries: **introspection reading a stale replica can accept revoked tokens**; picking the wrong shard can return wrong metadata; a connection failure can be misinterpreted by an application as `active: true` and create an authentication vulnerability.

This lesson belongs to the **Token storage** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. It focuses on partitioning/sharding architectures **that do not weaken opaque token security**, especially token-based lookup, revocation, TTL, caching, multi-tenant/multi-region deployments, and fault tolerance.

> **Principle:** partitioning must remain an **internal detail of the verification system**. The client still sends **the same raw token**; the RS must never decide access based on shard, prefix, token format, or unverified cache. When unable to verify reliably, **do not grant access**.

## 1. Why Partition the Token Store?

An OAuth 2.0 system issuing opaque tokens performs several distinct operations:

| Operation | Store access pattern | Key requirement |
| --- | --- | --- |
| **Issue access token** | Write new record with lookup key, client, scope, audience, expiry | Write succeeds **before** returning the raw token to the client |
| **Introspection** | **Exact** record lookup by token/fingerprint | Low latency; avoid accepting revoked/expired tokens |
| **Revocation** | Locate token and change state or write tombstone | Durable effect, proper ordering, never “resurrected” after failover |
| **Refresh / token rotation** | Verify refresh grant, update token family, issue new token | Prevent reuse and races; usually needs consistent transactions |
| **Cleanup expired tokens** | Find/delete or archive expired records | Must not choke introspection or drop required audits |
| **Incident response** | Invalidate many tokens by client/user/tenant/session | Indexes or policy mechanisms so the request path avoids scanning every shard |

Common goals are reducing per-node index size, increasing throughput, limiting hotspots, isolating incidents, keeping data in the right region, and distributing expired-data cleanup. **Adding shards does not automatically increase security**: it introduces routing, rebalancing, replica lag, and multi-node consistency challenges.

Not every system needs sharding. At small scale, a well-indexed database with sensible read/write capacity, TTLs, and monitoring can be far simpler and more reliable.

## 2. Distinguishing Partitions, Shards, Replicas, and Regions

| Concept | Meaning | Example | Never confuse with |
| --- | --- | --- | --- |
| **DB partition** | Splitting one logical table into multiple partitions by key | PostgreSQL `PARTITION BY HASH(lookup_key)` | May still reside on **a single instance**; not automatic scale-out |
| **Shard** | Splitting data across independent databases/nodes | 256 logical buckets mapped onto 8 DB clusters | Needs routing, per-shard transactions/backups/failover |
| **Replica** | Copy of the same dataset | Primary + read replica for shard 3 | Replicas do not split data; subject to replication lag |
| **Region** | Geographic/compliance/infrastructure boundary | APAC and EU | One region can hold many shards/replicas; routing must protect data residency |
| **Introspection cache** | Temporary copy of verification results at RS/gateway | Short TTL in seconds per risk policy | **Not the authoritative state source** and does not replace the token store |

A system may combine multiple layers:

```text
Resource Servers
      |
      v
Introspection API (AS) -- routing directory / shard map
      |
      +-- shard A: partition 0..31 -> primary + replica(s)
      +-- shard B: partition 32..63 -> primary + replica(s)
      +-- shard C: partition 64..95 -> primary + replica(s)
      |
      +-- audit / events / revocation propagation
```

Bucket and shard counts are **examples**, not OAuth standards. Before picking an architecture, understand requirements for **verification latency, revocation, retention, compliance, and availability**.

## 3. Routing Input: RS Only Has an Opaque Token, No Trusted Tenant

The core token-store scenario is **token-based lookup**. The RS receives:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

The RS cannot read `tenant_id` or issuance time from an opaque token string under any universal standard. It also **must never trust** client-declared `X-Tenant-ID`, `X-Shard`, `resource`, or parameters to decide **where the token lives** or **whether the token is valid**.

Therefore, you must answer:

- **How does the AS pick the right shard when it receives only the raw token?**
- **How do we look up accurately without writing raw bearer secrets into databases/logs?**
- **If the AS has multiple issuers, namespaces, and token formats, how do we avoid mixing results?**
- **If routing fails, how do we distinguish non-existent tokens from connection errors?**

A well-suited method for access-token lookup is **hash-based partitioning**: the same raw token with the same routing key version always maps to a fixed bucket. Tenant/client/subject can live in metadata and be **checked after lookup**.

## 4. Choosing a Partition Key: Comparing Strategies

| Partition key | Strengths | Risks/limits | When to consider |
| --- | --- | --- | --- |
| **Hash of token lookup key** | Spreads random tokens fairly evenly; exact-match token lookup | Must manage hashes/keys, shard maps, and resharding | Fits token-lookup introspection flows |
| **Tenant ID** | Tenant isolation, per-tenant ops/backups/data regulations | Introspection may **not yet know tenant** from opaque token; large tenants create hot shards | When an AS-verified directory/token handle exists, or trusted tenant-aware workflows |
| **Client ID** | Easy per-application administration | Cannot infer client from raw token; large clients create hot partitions | Certain client lifecycle indexes/stores, not default for all introspection |
| **Issue/expiry time** | Easy dropping of old partitions and retention management | Opaque tokens reveal no timestamp at lookup; may have to query many partitions | Event stores, audits, or time-based cleanup tiers |
| **Region/issuer** | Isolates regions, issuers, storage policies | Cross-region requests, failover, and data residency complexity | When issuer/endpoint is already known from trusted config |
| **Random shard at issuance** | Simple write distribution | Introspection **does not know** where the token lives without a directory/handle | Only with a reliable, stable mapping mechanism |

### Pitfall: Partitioning by Tenant When Tokens Do Not Self-Carry Tenant

If an RS calls introspection with a raw token and the AS needs a tenant ID to locate the shard, the AS **cannot trust a client-supplied tenant ID**. Trusting wrong input lets a caller force introspection onto another shard, mixing data or creating a token-probing oracle.

Safer options:

1. Use a **global lookup token hash within the issuer scope** to locate metadata, then verify tenant and audience/scope bindings.
2. Use a **controlled directory** mapping token handle/fingerprint to shard, with explicit access controls, consistency, and SLAs.
3. If tokens carry an AS-issued **routing prefix**, treat the prefix as a **non-secret hint**, not proof of token validity; after routing, still verify the record, HMAC, expiry, and status.

Tenant isolation can still be enforced at the data/access-control layer after lookup. **Never sacrifice tenant verification for routing performance.**

## 5. Issuance and Introspection Flow Across Multiple Shards

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant AS as AS / token endpoint
    participant R as Token router
    participant S as Token shard
    participant RS as Resource Server
    C->>AS: Grant hợp lệ + scope/resource
    AS->>AS: Xác thực grant/client, quyết định aud, scope, TTL
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>R: Tính fingerprint + logical bucket
    R->>S: INSERT metadata vào shard đích
    S-->>AS: Commit thành công
    AS-->>C: access_token (raw), token_type=Bearer
    C->>RS: Authorization: Bearer T1
    RS->>AS: Introspect T1 (RS tự xác thực)
    AS->>R: Tính cùng fingerprint + logical bucket
    R->>S: Tra cứu chính xác và kiểm tra trạng thái
    S-->>AS: Record + policy state
    AS-->>RS: active, aud, scope, exp theo quyền caller
    RS->>RS: Kiểm audience, scope, quyền tài nguyên
    RS-->>C: Kết quả
```

**Key point:** the router executes **inside the AS's trust boundary** or AS-protected infrastructure. Clients must never supply authoritative shard IDs; the RS also does not need to know a token's physical shard.

If writing to the shard fails, the **AS must never return a token success** for an un-introspectable record. If a shard is temporarily unavailable when the RS introspects, **never fake `active: false` or `active: true`**: it is a verification/availability fault that must be distinguished.

## 6. Lookup Keys and Hash Routing Without Storing Raw Tokens

Opaque bearer tokens must have **strong entropy**: one implementation is 32 random bytes from a **CSPRNG** represented in base64url. Never use sequence numbers, user IDs, timestamps, or insecure random functions to generate tokens.

One storage design:

```text
raw_token        = token bí mật client nhận, chỉ tồn tại tạm khi xử lý
lookup_key       = HMAC-SHA256(lookup_secret, issuer_id || separator || raw_token)
routing_digest   = HMAC-SHA256(routing_secret, issuer_id || separator || raw_token)
logical_bucket   = integer(routing_digest) mod số lượng logical bucket cố định
physical_shard   = shard_map[issuer_id, logical_bucket]
metadata         = client_id, subject, aud, scope, exp, revoked_at, ...
```

The **lookup** and **routing** keys should be separated by purpose and protected in an appropriate secret manager/HSM. Never expose raw tokens, keys, or lookup HMACs in logs/metrics. Token prefixes/metadata, if present, never replace verifying the actual raw token.

**Why HMAC?** HMAC allows deterministic fingerprint lookup without the database holding raw bearer credentials. For cryptographically strong random tokens, plain SHA-256 can also work as a lookup key against guessing, though HMAC adds a separate secret against storage leaks and helps control identity linkability. This **does not replace** storage encryption, access control, or TLS.

### Illustrative Python Code for Logical Bucket Routing

```python
import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class TokenLocation:
    bucket: int
    lookup_key_hex: str


def locate_token(
    raw_token: str,
    *,
    issuer_id: str,
    lookup_secret: bytes,
    routing_secret: bytes,
    bucket_count: int = 256,
) -> TokenLocation:
    if not raw_token or not issuer_id:
        raise ValueError("token and issuer are required")
    if bucket_count <= 0:
        raise ValueError("invalid bucket count")

    # Không normalize token: mỗi byte thuộc bearer secret đều có ý nghĩa.
    token_bytes = issuer_id.encode("utf-8") + b"\x00" + raw_token.encode("utf-8")

    lookup = hmac.new(lookup_secret, token_bytes, hashlib.sha256).digest()
    routing = hmac.new(routing_secret, token_bytes, hashlib.sha256).digest()
    bucket = int.from_bytes(routing[:8], byteorder="big") % bucket_count

    return TokenLocation(bucket=bucket, lookup_key_hex=lookup.hex())


# Key được cấp từ secret manager trong triển khai thật.
# shard_map[issuer_id][result.bucket] -> kết nối shard vật lý.
# Tuyệt đối không log raw_token, lookup_key_hex hoặc các secret.
```

This is an **algorithmic illustration for application-level sharding**, omitting DB, networking, caller auth, input bounds, key-rotation evaluation, transaction durability, or error handling. `bucket_count=256` is an example choice; changing the modulo divisor directly would **relocate most tokens**. Keep logical bucket counts stable and remap buckets to physical shards via a **versioned shard map**.

**Do not confuse** this Python algorithm with **PostgreSQL's internal hash partitioning**: PostgreSQL uses its own partition hash function, not application-side HMAC/modulo. Choose **one clearly defined routing mechanism** per tier; never compute “partition 3” yourself and assume it matches `PARTITION BY HASH` in PostgreSQL.

## 7. Hash Partitioning in PostgreSQL: Single-Database Example

If multiple independent databases are not yet needed, **one logical table** can be split into hash partitions by fingerprint.

```sql
-- Ví dụ minh họa, không chứa credential thật.
CREATE TABLE token_state (
    lookup_key      text PRIMARY KEY,
    issuer_id       text NOT NULL,
    client_id       text NOT NULL,
    subject_id      text,
    audiences       text[] NOT NULL,
    scopes          text[] NOT NULL,
    issued_at       timestamptz NOT NULL,
    expires_at      timestamptz NOT NULL,
    revoked_at      timestamptz,
    admin_state     text NOT NULL DEFAULT 'active',
    state_version   bigint NOT NULL DEFAULT 1,
    CHECK (expires_at > issued_at),
    CHECK (admin_state IN ('active', 'suspended', 'revoked'))
) PARTITION BY HASH (lookup_key);

CREATE TABLE token_state_p0 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 0);
CREATE TABLE token_state_p1 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 1);
CREATE TABLE token_state_p2 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 2);
CREATE TABLE token_state_p3 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 3);
CREATE TABLE token_state_p4 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 4);
CREATE TABLE token_state_p5 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 5);
CREATE TABLE token_state_p6 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 6);
CREATE TABLE token_state_p7 PARTITION OF token_state
    FOR VALUES WITH (MODULUS 8, REMAINDER 7);

-- Chỉ mục phục vụ job cleanup; đánh giá chi phí ghi và VACUUM thực tế.
CREATE INDEX token_state_exp_idx ON token_state (expires_at);
```

Introspection queries need **exact** lookups on `lookup_key`:

```sql
SELECT issuer_id, client_id, subject_id,
       audiences, scopes, expires_at, revoked_at,
       admin_state, state_version
FROM token_state
WHERE lookup_key = :lookup_key;
```

Parameters must be **bound** by the DB library; never concatenate raw tokens or lookup keys into SQL strings. PostgreSQL can **partition-prune** when the partition key value is known; inspect execution plans for your prepared statement forms and DB version.

**Limitation:** hash partitioning within a single instance mainly helps data/index/partition management; it neither creates multiple physical servers nor solves single-host I/O limits. Benchmark `EXPLAIN`, p95/p99 latency, and contention before claiming it outperforms a well-indexed single table.

### Cleaning Up Expired Tokens

Hash partitions **cannot easily drop all old tokens** by time like time partitions. Cleanup jobs can delete **in batches** per partition, combining `expires_at` and retention policy to avoid huge transactions stalling introspection. If daily partition dropping is a priority, an **auxiliary** time-based structure for audits/expiry or a hybrid design may be needed — without trading token lookup into scanning every partition.

## 8. Application-Level Sharding: Logical Buckets and Shard Maps

When one DB instance lacks capacity, the token store can be split into **physical shards**. A two-step pattern is useful:

```text
Token raw
   -> HMAC routing digest
   -> logical bucket [0..255], ổn định
   -> shard map phiên bản 12:
        bucket 0..63    -> shard-A
        bucket 64..127  -> shard-B
        bucket 128..191 -> shard-C
        bucket 192..255 -> shard-D
   -> truy vấn exact-match lookup_key trong shard đích
```

When adding shard E, the system can **move selected buckets** from old shards to the new shard and update mappings under control; **no raw tokens or hash functions need to change**.

Shard map requirements:

1. **Versioned**, distributed via a trusted config/directory source; all AS nodes route consistently.
2. Explicit **moving / cutover** states to avoid writing in one place and reading from another during moves.
3. Never let clients or RSs alter shard maps via request headers/queries.
4. Alert on routing to failed shards, stale mappings, or failed lookups; never fall back to “try every shard” unboundedly.
5. Rollback/migration procedures and **revocation testing** while buckets move.

Without sufficient trusted routing info, an introspection request must never guess “token does not exist” just because it queried the wrong shard. **Bad routes and lost connections are infrastructure errors, not inactive token conclusions.**

## 9. Key Rotation, Changing Bucket Counts, and Token Format Changes

The two HMAC keys in the previous example directly determine **where to find a token** and its **lookup key**. Changing keys without a plan leaves unexpired tokens “missing”.

| Change | What can happen | Required handling |
| --- | --- | --- |
| **Changing lookup HMAC secret** | Same raw token yields new fingerprint, fails to find old records | Key versioning, migration, or trying a **bounded set of still-valid key versions** per policy |
| **Changing routing HMAC secret** | Same raw token may shift logical buckets | Migration/routing compatible with old tokens before retiring key |
| **Changing `bucket_count` via new modulo** | Most tokens change buckets | Use stable virtual buckets and update shard maps instead of changing modulo directly |
| **Changing opaque token format** | Clients and gateways may hold old validators | Run valid format versions concurrently; never treat prefixes as proof |
| **Changing AS issuer or region** | Token → issuer/shard mappings may no longer hold | Clear issuer isolation, relocation, and trust boundary strategies |

If tokens **contain no key version info**, the AS may have to compute lookup/routing candidates for a small set of active transition key versions. This must **cap version counts, shard lookups, timeouts, and rate limits** to avoid amplification DoS. An AS-issued version prefix can lower cost, yet prefixes **are not proof of validity**: the AS must still verify the raw token.

For short-lived access tokens, one strategy is keeping the old key version until **all tokens issued under it have definitely expired**, plus safety margins and operational policy. **Never rotate keys and delete unexpired tokens/data**, unless it is an approved intentional invalidation action.

## 10. Introspection: Distinguishing Inactive Tokens from Unavailable Shards

The RFC 7662 introspection endpoint receives tokens in the **form body**, while the calling RS is **authenticated and authorized** by the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

The AS must authenticate the caller before disclosing metadata, then route the token to a trusted shard. For an active token and an authorized RS, the AS can return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Per RFC 7662, `active` is the core attribute; other metadata is optional under the AS–RS contract. The RS must never trust a request merely because introspection returned HTTP 200; it must check **`active: true`, audience, scope, expiration, and resource permissions**.

### Classifying Outcomes After Partitioning

| Situation at AS | Sufficient basis for token state? | Appropriate behavior |
| --- | --- | --- |
| Right shard queried and no record found | **Yes**, if shard reflects trusted state with no stale mapping | Return `{"active": false}` |
| Record found yet token expired/revoked/suspended per policy | **Yes** | Return `{"active": false}` |
| Active record found, caller authorized, metadata sufficient | **Yes** | Return `active: true` with permitted metadata |
| Shard connection timeout / storage error | **No** | Return appropriate infrastructure error; never mark token inactive |
| Shard map failing/inconsistent | **No** | Handle routing error and alert; never “guess across shards” |
| Replica unsure to reflect fresh revocation | **Uncertain** | Read from source matching security SLO consistency or use extra state checks |
| RS caller lacks introspection permission | **Must not disclose** | Reject caller; never let endpoint serve as token-probing oracle |

With introspection, `active: false` usually omits detailed reasons to avoid leaking whether a token existed. **Storage errors are not `active: false` in protocol semantics**. If a shard fails and the AS fakes inactive, the RS may fail safely on access, yet operations will misdiagnose an outage as broken tokens; faking active is **fail-open**, which is far worse.

## 11. Token Revocation in a Partitioned Store

Revoking an opaque token typically updates the exact record on **the token's shard**. Illustrative example (after authorizing revocation rights):

```sql
UPDATE token_state
SET revoked_at = CURRENT_TIMESTAMP,
    admin_state = 'revoked',
    state_version = state_version + 1
WHERE lookup_key = :lookup_key
  AND revoked_at IS NULL;
```

This is not the entire **OAuth 2.0 Token Revocation endpoint (RFC 7009)**; the AS must handle client authentication, revocation rights, and scope of impact per protocol/policy before updating. The SQL only shows the state mutation concept.

**Correctness guarantees needed:**

- **Revocation is a one-way transition** for the same bearer token under normal policies; never let late resumes/syncs resurrect a revoked token.
- Across multiple AS replicas, revocation outcomes must be visible within the **revocation SLO**. Reading lagging replicas may observe stale `active` records.
- When a shard moves, revocations must not land on the old shard while introspection reads a new shard lacking updates. Use versions/CAS, event logs, and consistency checks during cutover.
- If revocation times out, distinguish **“commit uncertain”** from **“definitely failed”**; resolve with idempotent retries or trusted source re-reads.
- **Expired tokens** may be deleted after retention; missing records on the right shard are never treated as active.

### Why Might Tombstones Be Needed?

If a revoked record is **deleted too early** while old replicas/migration snapshots remain, stale data could reappear after restores or rebalancing. **Revocation tombstones**, monotonic state versions, or a durable **revocation event log** ensure old records are never restored as active.

Tombstone retention must align with **token lifetime, replication lag, backup/restore windows, and retention policies**, rather than growing forever unchecked.

## 12. Replica Lag, Multi-Region, and Rapid Revocation

On the introspection path, replication lag is a **security** problem, not merely a performance issue.

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Security operator
    participant P as Token store primary
    participant RR as Read replica
    participant RS as Resource Server
    participant AS as AS introspection
    Admin->>P: Revoke T1 (commit)
    Note over P,RR: Replication có thể trễ
    RS->>AS: Introspect T1
    AS->>RR: Đọc trạng thái từ replica
    RR-->>AS: Trả bản ghi cũ: active
    Note over AS: Nguy cơ thông báo active=true sai thời điểm
    AS-->>RS: active=true (nếu tin replica cũ)
    Note over P,RR: Replica sau đó nhận update revocation
```

No single strategy fits every system, yet the **consistency contract must be explicit**:

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| **Read primary/linearizable store** | Prevents stale state after commit | Higher load/latency and leader dependency |
| **Read replicas with monitored lag** | Scales read capacity | Revocation may lag; needs lag limits and safe fallback |
| **Fast-synced revocation denylist/epoch** | Blocks tokens even if replica records lag | Operational/consistency overhead for the denylist itself |
| **Push invalidation to RS** | Shrinks cache staleness | Events can lag/drop; needs reconnect/replay/versioning |
| **Short token/cache TTLs** | Limits how long a token stays useful | Increases AS/token endpoint load; not instant |

If a system requires “revocations take effect within at most N seconds”, measure **from revocation commit** to **the latest token acceptance at an RS**. That figure includes **replication lag + introspection latency + cache TTL/invalidation + clock skew**, not merely writing `revoked_at`.

### Multi-Region and Data Residency

Across multiple regions, choosing regional token storage may tie to issuer, tenant, or personal data regulations. However:

1. The target region must derive from **AS/issuer config, verified metadata, or a trusted routing directory**, never a self-declared client header.
2. Cross-region failover must preserve **reading the freshest revocation state**, never accepting stale replicas because the primary region failed.
3. Metadata like `sub`, client, tenant, scope, audience, and audits may be sensitive data; cross-border replication/backups must comply with applicable data policies.
4. Issuers and introspection endpoints must stay isolated in trust; never share token stores between staging and production without strict namespace/access isolation.

## 13. Introspection Caching: Another Stale Data Tier Beyond Shards

Even when the AS reads shards with strong consistency, the RS may have **cached `active: true`** from a prior introspection. Distinguish:

| Tier | Where data can go stale | Risk mitigation |
| --- | --- | --- |
| Token store primary | Uncommitted transactions or write failures | Commit before token response; conditional transitions |
| Read replica | Replication lag | Appropriate read consistency, lag thresholds, and fallbacks |
| AS lookup/cache | Internal cache holding stale records | TTL/invalidation bound to revocation state |
| RS introspection cache | Unexpired `active: true` result after revocation | Risk-aligned short TTL, invalidation if needed |
| Shard map cache | Bucket already moved shards while node uses old map | Map versions, migration states, refreshes, and cross-checks |

Cache keys must bind **token fingerprint, issuer/AS, and caller/resource context** when the AS filters introspection per RS. Never let `orders-api`'s cache validate requests for `billing-api`. RSs always check audience and scope per request, even on cache hits.

When the AS times out:

- **Unexpired valid cache within policy:** RS may use it strictly within approved policy bounds, then check business permissions.
- **Expired or absent cache:** RS **does not grant access**; may return `503` because verification infrastructure is unavailable.
- **Never silently extend TTL** or treat `active: false` and `timeout` as the same event.

Example TTLs like 5 or 20 seconds are not universal recommendations; configuration must stem from **revocation SLOs and data risk**.

## 14. Expiration, TTL, Garbage Collection, and Backups

Each opaque access token should have a lifetime determined by the AS. **Expiration** is a logical condition checked at introspection, independent of whether cleanup jobs have deleted the record:

```text
effective_active =
    token_exists
    AND not_revoked
    AND administrative_state_allows
    AND now < expires_at
    AND client/subject/grant_policy_allows
    AND caller_authorized_to_inspect
```

This is a **conceptual expression**, not a replacement for all RFC 7662 logic. The AS can return `active: false` if token status may not be disclosed to the caller, and the RS must still verify aud/scope/permissions.

### Does Hash Partitioning Speed Up Cleanup?

Hash partitioning **distributes lookups** yet makes removing “all expired records from last month” via a single `DROP PARTITION` difficult. Options:

- **Batch delete by `expires_at`** inside each partition/shard, monitoring locks, I/O, WAL/replication lag, and vacuuming.
- **Expiry index / scheduler** tracking soon-to-expire records, never used as final active/inactive authority if jobs lag.
- **Separate time-partitioned audit/event tier:** drops time-bounded data post-retention without touching token lookup paths.
- **Hybrid designs** with clear justification, ensuring introspection still knows which partition to query without scanning all time-range partitions.

**Never delete records merely because `expires_at` passed while ignoring retention, audit evidence, token families, or anti-replay needs.** Conversely, retaining every token forever increases data exposure and cost.

### Can Backup Restores “Resurrect” Tokens?

Yes. Restoring a snapshot **from before a revocation** without replaying fresh state events can leave a shard holding stale `active` records. Before reopening introspection, run **revocation reconciliation/replay**, verify versions/epochs, and restrict granting access from uncertain data. Backup restores must be tested as **a security test**, not just checking that the DB boots.

## 15. Refresh Token Families and Cross-Shard Transactions

Access tokens and **refresh tokens** are two credentials with different responsibilities. RSs use **access tokens**; refresh tokens should only be used at the token endpoint and controlled by the AS.

A refresh rotation flow may need to run **atomically**:

1. Verify refresh token R1 is valid, matches client/grant, and has not been used before.
2. Mark R1 used/rotated and update the **token family** per anti-reuse policy.
3. Generate refresh token R2 when rotation applies and access token T2 with valid scope/audience/TTL.
4. Persist state durably before returning new credentials.

If R1, the token family, and T2 sit on **different shards**, a local DB transaction **does not automatically guarantee cross-shard atomicity**. Options:

| Organization approach | Pros | Trade-offs |
| --- | --- | --- |
| Collocate refresh family and rotation state by `grant_id` | Easy single-use and concurrency guarantees for refreshes | Lookup by raw refresh token may require a trusted directory |
| Use evaluated/supported distributed transactions | Can preserve cross-store atomicity | Complex, higher latency, must understand failure modes |
| State machine/outbox/idempotent workflows | Fits large distributed architectures | Must define recovery, intermediate states, and duplicate-issuance prevention |
| Keep access token store sharded yet refresh families in a separate strongly consistent store | Separates access-token read paths from refresh mutations | Adds a managed component and logical foreign keys |

**Never treat access token HMAC lookups and refresh token HMAC lookups as serving the same purpose.** Refresh token partitioning, lifecycles, access controls, and storage policies usually need dedicated controls because leaking a refresh token can mint many new access tokens.

## 16. Capacity Calculations and Detecting Hot Partitions

Roughly estimate record counts to retain:

```text
N ≈ issue_rate_tokens_per_second × (token_lifetime_seconds + retention_seconds)
```

For example, **100 access tokens/second**, **15-minute (900s)** token lifetime, and retaining records **60 minutes (3,600s)** after expiry:

```text
N ≈ 100 × (900 + 3600)
  ≈ 450.000 bản ghi đang nằm trong token store
```

If an average record + storage takes an estimated 1 KiB, logical data size is around **440 MiB**, **excluding** indexes, WAL, replicas, backups, tombstones, fragmentation, and DB engine overhead. 1 KiB is an illustrative assumption; measure with real data.

With **10,000 API requests/second** and a **90%** RS introspection cache hit rate, assuming one introspection per cache miss without coalescing, the AS receives roughly:

```text
introspection_qps ≈ 10.000 × (1 - 0,90) = 1.000/giây
```

Actual traffic also depends on concurrency, cache policies, refreshes, single-flight, multiple audiences, and other requests; **never** substitute this estimate for load testing.

### Metrics to Track

- `token_store_lookup_duration_seconds` by shard, outcome, controlled issuer category.
- `token_store_reads_total`, `writes_total`, `revocations_total`, `timeouts_total`.
- Unexpired/expired token counts, storage size, and index size **by logical bucket and physical shard**.
- p95/p99 latency, queue depth, lock contention, replication lag, replica replay delay.
- `shard_map_version`, misrouting rate, moving buckets, and resharding duration.
- `introspection_active_false_total`, AS unavailable errors, and RS cache hit/miss.
- Latency from **revocation commit → last RS acceptance**, compared to approved SLO.

Never put raw tokens, lookup HMACs, emails, subjects, or token IDs into metric labels. Those values are both sensitive and create huge cardinality. For audits, use **event/correlation IDs** and protected record identifiers only when truly needed.

### Why Can a Good Hash Still Have Hot Shards?

Random token hashes **distribute records** fairly evenly, yet workloads can still skew due to:

- Specific tokens introspected at extremely high frequency; **per-token read hotspots** differ from per-shard record counts.
- One shard having weaker hardware/indexes/replicas or running cleanup.
- Clients running unbounded retry loops on AS errors, causing traffic amplification.
- Bulk revocations or migrations placing abnormal load on certain buckets.

Mitigations include verification caches **with valid TTLs**, single-flight, rate limiting, batched cleanup, capacity balancing, adding appropriate shards, and load testing with realistic access distributions; never treat uniform hashes as guaranteeing uniform QPS.

## 17. When a Shard Fails: Which Failure Decisions Are Safe?

| Scenario | What can be known | Appropriate AS/RS behavior |
| --- | --- | --- |
| Right shard returns active record and policy passes | Verified at trusted source | AS may return `active: true`; RS checks aud/scope/permissions |
| Right shard consistently returns “not found” | Token has no valid record at that source | AS may return `active: false` |
| Shard unavailable/timeout | Unknown if token is active or revoked | AS returns infrastructure error; RS denies access without valid cache |
| Shard map version skew during move | Unknown if record currently sits elsewhere | Do not declare inactive until routing is consistent; bounded repair/retry |
| Read replica lags behind revocation | Risk of stale active record | Prefer source with proper consistency, monitor lag and denylists |
| Audit sink fails while token store works | Token decision may be valid, yet audit proof is missing | Enforce audit-outbox/backpressure policy; never skip token checks |
| Introspection cache within TTL | Metadata from prior verification exists | RS uses within policy limits; continues checking audience/scope/permissions |
| Cache TTL expired while shard still fails | No approved verification basis left | RS rejects, e.g. `503`; never silently extend cache |

**Error handling paths must separate availability from authentication.** A `503` from unavailable introspection does not mean the token is bad; a `401 invalid_token` from `active: false` does not mean the database is broken. Separating them lets clients do bounded retries and operations investigate the right cause.

## 18. Resharding Safely in Production

Moving a logical bucket from shard A to B must be treated as a **stateful data migration**, not merely editing one config line:

1. **Prepare:** record bucket, shard map version, B's capacity, and rollback point; verify backups, encryption, service permissions, network ACLs.
2. **Snapshot/backfill:** copy token records and critical states (revoked, expired, versions), verifying per-bucket checksums/counts **without exporting raw tokens**.
3. **Catch up new writes:** use change streams/dual-writes with idempotency and clear ordering; never let revocations on A be lost while B receives an older snapshot.
4. **Synchronize versions:** ensure B holds state at least as fresh as A; check `state_version`/watermarks before cutover.
5. **Controlled cutover:** update shard map version across AS instances; routing/retries must remain consistent while some nodes lag behind on config.
6. **Observe:** watch for unusual lookup misses, p95 introspection, revocation propagation, issuance errors, and active/inactive mismatches across sources.
7. **Rollback:** ability to revert to the old route **without losing revocations or newly issued tokens from the move window**; plan compensating/bidirectional sync events.
8. **Clean up old shard:** delete old copies only after completing observation, verification, and retention; never delete just “because traffic dropped”.

**Critical test:** during backfill, revoke token T1; after cutover, introspecting T1 **must not return `active: true`** merely because B held a pre-revocation snapshot. Simultaneously, newly issued token T2 must introspect accurately, avoiding “issued token cannot be found” failures.

## 19. End-to-End Walkthrough: Issuance, Introspection, Revocation, Failover

Suppose the AS manages opaque tokens for `orders-api` using **256 logical buckets** mapped onto **4 physical shards**, HMAC lookup fingerprints, and a **15-minute** token TTL. The RS caches introspection results for up to **10 seconds** under an assumed policy.

| Timestamp | Event | Where it happens | Safety condition |
| --- | --- | --- | --- |
| **09:00:00** | AS issues T1, `aud=orders-api`, `scope=orders.read` | AS computes bucket 73, shard B; commits record | Return raw token **only after commit** |
| **09:00:02** | RS introspects T1 | AS routes bucket 73 to B | `active: true` from trusted source; RS verifies audience/scope/permissions |
| **09:02:00** | Security team revokes T1 | Writes revocation on B, emits invalidation | Never lose revocation across lagging replicas/regions |
| **09:02:03** | Client uses T1 again | RS may still hold old verification cache | Governed only by approved TTL/invalidation and current permissions |
| **09:02:11** | RS re-introspects | AS reads B with appropriate consistency | `active: false`; RS rejects `401` |
| **09:05:00** | Shard B fails | AS cannot fetch fresh record | **Never** infer token inactive/active; RS never fails open |
| **09:07:00** | B restored from snapshot | Recovery/revocation replay | Do not open traffic before reapplying T1's revocation |
| **09:15:00** | T1 expires per original TTL | Time condition at AS | Even if record remains, token is no longer active |

**Takeaway:** sharding does not alter opaque token format, scopes, audiences, or Bearer header contents. The system must preserve an unbroken chain of evidence: **committed issuance → right shard lookup → sufficiently fresh trusted state → RS verification and authorization**.

## 20. Partitioned Token Store Test Matrix

| Test | Expectation |
| --- | --- |
| Issue 10,000 random tokens, recompute buckets repeatedly | Same token always routes to same bucket under same key version |
| New token hits unexpected fingerprint collision | AS never returns two credentials with overwritten state; checks uniqueness/collision handling |
| Introspect newly issued T1 immediately | Finds committed record without SLA-breaking replica-lag false inactives |
| T1 revoked then RS introspects | `active: false` from sufficiently fresh state within SLO |
| T1 expired before cleanup runs | `active: false` because `expires_at` is checked |
| Right shard lacks record | Returns inactive if read state is consistent |
| Right shard times out | Never returns fake active/false; dependency error logged |
| Shard map version skew | Never misroutes into false inactive or accepts stale metadata |
| HMAC lookup/routing keys rotated while old tokens remain unexpired | Old/new key versions follow tested compatibility strategy |
| Modulo/bucket mapping altered | No lost tokens during migration, no misdirected lookups |
| Token revoked on A, bucket moves to B | B preserves revoked state |
| Token newly issued during dual-write/backfill | Readable on both new and old routes per cutover plan |
| Replica reads pre-revocation record | System detects lag and never accepts outside SLO |
| Snapshot restored from before revocation | Reconcile/replay events before serving introspection |
| AS loses a region | Failover neither resurrects tokens nor violates data residency |
| Spoofed tenant header pointing to another shard | Does not alter authoritative routing or metadata |
| Single token introspected at very high QPS | Rate-limiting/single-flight/caching dampens hotspot without failing open |
| RS caches active then token is revoked | Rejection lag bounded by cache/invalidation policy |
| Token with audience for API A sent to B | B rejects even though AS once recognized token active |
| Valid token scope yet subject lacks tenant permission | RS rejects at object-level authorization |
| Logs, metrics, error trackers across all shards | Contain no raw tokens, refresh tokens, Basic credentials, or HMAC secrets |

Test these scenarios with **dummy test-environment credentials**, avoiding production tokens in tests/snapshots. When running chaos tests, ensure explicit authorization and environment boundaries; never disrupt live infrastructure outside approved scope.

## 21. Implementation Checklist and Self-Check Questions

**Design checklist:**

- Pick partition keys from **real access patterns**: introspection looks up by token/fingerprint, not client-declared user/tenant.
- Distinguish DB partitions from **physical sharding, replicas, and regions**, never expecting single-instance partitions to create scale-out.
- Raw opaque tokens are CSPRNG-generated and **not stored/logged as plaintext credentials** unnecessarily; lookup keys/HMACs are protected.
- Routers and shard maps are AS-controlled, versioned, with stable logical buckets and rollback-capable resharding procedures.
- Issuance **commits metadata before token responses**; introspection rejects false inactives caused by un-updated replicas/routes.
- Token store keeps scope, audience, expiry, revoked state, and client/subject/grant policy consistent per token.
- Introspection callers are authenticated/authorized; RS trusts `active` and metadata only from trusted AS/verification mechanisms.
- Revocation has clear consistency/SLOs, never letting read replicas, caches, migrations, or restores **resurrect tokens**.
- TTL and cleanup are separated: **expired tokens are always rejected** even if records remain; retention/audits are honored.
- Refresh token families have transaction/reuse-detection strategies **unbroken by cross-shard mutations**.
- AS and RS distinguish `inactive`, **timeouts/unavailable**, and missing scope/wrong audience; never fail open on shard faults.
- Introspection caches enforce TTLs, issuer/caller/audience context, and invalidation aligned with revocation requirements.
- Dashboards track QPS, latency, hot buckets, shard map versions, replication lag, revocation lag, cleanup backlogs, and log data protection.
- Tests cover key rotation, resharding mid-revocation, failover, snapshot restores, tenant spoofing, and stale caches.

**Self-check questions:**

1. Why can partitioning by client-sent `tenant_id` be dangerous when introspecting opaque tokens?
2. How does PostgreSQL hash partitioning differ from application-level sharding across multiple DBs?
3. Why can changing `bucket_count` in modulo arithmetic make unexpired tokens go “missing”?
4. What role does the HMAC lookup key play; why omit raw tokens and fingerprints from metric labels?
5. If the AS committed a revocation yet introspection reads a lagging read replica, what mistake can the RS make?
6. When a shard times out, should the AS return `{"active": false}`? Distinguish from a token absent on a trusted shard.
7. Why can restoring a snapshot from before revocation resurrect a token, and how do you prevent it?
8. Once the token store has `expires_at`, why check expiry on every introspection even if cleanup runs hourly?
9. Why can refresh token rotation hit atomicity issues if token family data spans multiple shards?
10. During resharding, what must be guaranteed for newly issued tokens and newly revoked tokens?

**Remember:** token-store partitioning is an **internal storage and routing choice**, never turning an opaque token into a self-describing token. Good architectures typically use **exact fingerprint lookups**, stable logical buckets, and protected shard maps; keep token state **consistent across issuance, introspection, and revocation**; and separate roles of replicas, caches, TTLs, and regions. When the AS cannot verify due to shard/routing/replication failures, **never grant access by default**. Only when the RS has proof a token is active, targets the right audience, carries sufficient scope, and meets resource permissions should a request be accepted.

**Standards references:** RFC 6749 (*The OAuth 2.0 Authorization Framework*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 7009 (*OAuth 2.0 Token Revocation*); RFC 7662 (*OAuth 2.0 Token Introspection*); RFC 8707 (*Resource Indicators for OAuth 2.0*); RFC 9700 (*Best Current Practice for OAuth 2.0 Security*).
