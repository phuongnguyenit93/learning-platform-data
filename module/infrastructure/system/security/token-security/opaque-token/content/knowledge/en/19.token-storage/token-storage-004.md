# Key-Value Token Store

In OAuth 2.0, the **Authorization Server (AS)** issues access tokens for clients to call a **Resource Server (RS)**. If the access token is **opaque**, the string the client holds is usually just a random secret containing no claims for the RS to read directly. The AS needs a state management mechanism to answer questions like: does this token exist, is it still within its lifetime, which client was it issued to, what scopes and audiences does it carry, and has it been revoked?

A popular choice is a **key-value token store**: storing a metadata record under a **lookup key derived from the token**. When the RS sends a token to the **introspection endpoint** per RFC 7662, the AS computes the corresponding lookup key, retrieves the record, and verifies current conditions before returning `active` along with permitted metadata.

A good token store needs more than fast `GET` operations. It must **keep bearer tokens secret, issue atomically, bound lifetimes, revoke properly, prevent refresh token replay, remain consistent when multiple AS instances access it concurrently, and safely handle store failures**. This lesson in the **Token storage** chapter covers the data model, Redis as a key-value store example, token lifecycle algorithms, consistency/availability trade-offs, security, and an implementation test suite.

## 1. What Is a Key-Value Token Store?

A **key-value store** stores data as a unique key paired with a value. In an opaque token system:

```text
key:
  "at:v3:<HMAC-SHA-256-cua-opaque-access-token>"

value:
  {
    "kind": "access_token",
    "client_id": "orders-portal",
    "sub": "user-123",
    "audiences": ["orders-api"],
    "scopes": ["orders:read"],
    "issued_at": 1796461200,
    "expires_at": 1796461800,
    "status": "ACTIVE",
    "grant_id": "grant-456",
    "issued_epoch": 7
  }
```

This is an **illustrative schema**, not a mandatory OAuth 2.0 format. The key can be an HMAC/fingerprint or a mapped secret identifier, while the value can be stored as JSON, a Redis Hash, a binary record, or a document.

When the AS receives a valid token, it:

1. Computes the corresponding key using the configured algorithm and key version.
2. Finds the record in the store.
3. Checks status, expiration, client/grant, and required policies.
4. Only then returns metadata to an authorized introspection party.

**Having a record in the store does not mean the token is valid.** An existing record may have `status=REVOKED` or an `expires_at` in the past.

### 1.1. Why Is Key-Value a Good Fit for Opaque Tokens?

An opaque token verification flow typically fetches by **exactly one key**, needing neither full-text search nor complex joins:

```text
opaque_token -> protected_lookup_key -> token_record -> policy -> introspection
```

Key-value stores like Redis or primary-key-accessed KV/document services can deliver low latency. However, **fast access does not replace durability, consistency, and access control**. For high-security-impact tokens, the AS must choose a storage system whose properties suit issuance/revocation.

### 1.2. Distinguishing Token Store from Introspection Cache

| Component | Role | Who usually manages it? | Points to note |
|---|---|---|---|
| **Token store** | Stores state/metadata of tokens issued by the AS | Authorization Server | May be the primary data source; must support lifecycle, revocation, auditing, durability |
| **Grant/client store** | Stores authorization grants, client status, sessions, security epochs | AS/Identity Platform | May live in a separate DB; state changes can invalidate tokens |
| **RS introspection cache** | Temporarily caches **AS-verified results** to reduce round-trips | Resource Server/Gateway | Has a separate TTL; can delay revocation |
| **CDN/HTTP cache** | Caches HTTP responses per policy | Gateway/Proxy | Must never accidentally cache/share credentials or sensitive introspection responses |

In particular, **Redis is not automatically a “token store” just because the system has Redis**. Redis can act as a cache in front of a durable database, or hold the primary records itself. This choice strongly affects data loss, revocation, and recovery.

## 2. Overall Model with Authorization Server and Resource Server

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant K as Key-value Token Store
    participant G as Client / Grant State
    participant R as Resource Server
    C->>A: POST /token với grant hợp lệ
    A->>G: Xác minh client, grant, scope, audience
    G-->>A: Điều kiện và quyền cho phép
    A->>A: CSPRNG tạo opaque AT1, tính HMAC lookup key
    A->>K: SET token metadata + TTL có kiểm soát
    K-->>A: Ghi thành công
    A-->>C: access_token=AT1, token_type=Bearer
    C->>R: Authorization: Bearer AT1
    R->>A: POST /introspect, token=AT1
    A->>A: Xác thực và phân quyền caller introspection
    A->>K: GET theo HMAC(AT1)
    K-->>A: Token record
    A->>G: Kiểm tra grant/client state khi policy yêu cầu
    G-->>A: Trạng thái hiện tại
    A-->>R: active=true, aud, scope, exp...
    R->>R: Kiểm tra audience, scope, thời hạn và quyền dữ liệu
    R-->>C: Cho phép hoặc từ chối
```

The token store sits behind the **Authorization Server** and is not required to be exposed directly to Resource Servers. In the standard model, the RS calls an **authenticated introspection endpoint** so the AS controls who sees metadata and how `active` is evaluated.

### Why Not Let Every Resource Server Read the KV Store Directly?

Direct reading can cause APIs to:

- Depend on internal schemas and sensitive database credentials.
- Miss grant state, disabled clients, security epochs, or sender constraints.
- Inconsistently check expiration/revocation across services.
- Struggle to restrict which metadata is disclosed to each Resource Server.
- Widen the blast radius if KV access credentials leak.

If an architecture lets RSs look up directly, it must be a **purpose-built verification mechanism** with strict contracts, access controls, state synchronization, and rigorous testing; never assume being able to read a Redis key completes OAuth token validation.

## 3. Choosing Lookup Keys: Strictly Avoid Arbitrarily Storing Raw Tokens

An opaque bearer token is a **credential**. If the database stores the raw access token string in a field or Redis key, anyone reading the data can take that token to the API and use it while active.

One strategy is:

```text
opaque_secret = CSPRNG(32 byte)
access_token = Base64URL_no_padding(opaque_secret)
lookup_key = "at:v3:" + hex(
    HMAC_SHA256(server_hmac_key, "access-token:" || access_token)
)
```

With 32 proper CSPRNG bytes, the secret has **256 bits of entropy**. Base64URL **only changes representation** and creates no entropy. The `at:v3:` prefix categorizes and versions lookup keys; the prefix adds no secret material.

### 3.1. Why Use HMAC?

- The AS can look up the same token deterministically.
- The store never has to retain the raw bearer token in keys or values.
- The HMAC secret resides in an AS-side key/secret manager, separate from token-store read permissions.
- The `"access-token:"` prefix provides **domain separation**, avoiding ambiguous reuse of the same input/key across access tokens, refresh tokens, or other credentials.

For **high-entropy random tokens**, an unkeyed cryptographic hash can also be an option in some models. HMAC adds a separation layer using a server key and requires a **key rotation policy**. Do not reuse this logic to store **user passwords**: passwords usually have low entropy and require dedicated password hashing.

### 3.2. HMAC Keys and Lookup-Key Rotation

When rotating `server_hmac_key`, the HMAC value of **already-issued tokens** changes as well. If the AS only computes HMAC with the new key, it will not find older token records.

Design options:

1. Attach a **key version** to the token format or lookup metadata to know which key to use, without revealing the HMAC key.
2. During transition, let the AS compute lookup keys using a **bounded set of old keys** until corresponding tokens expire.
3. Safely migrate indexes/records if feasible; afterward retire the old key on schedule.
4. Use distinct **domain separation** for access tokens and refresh tokens.
5. Audit old-key usage and protect keys from logs, plaintext configs, or shared access with the KV store.

Never loop indefinitely over hundreds of keys or keep old keys forever. **The support lifetime for old keys must be tied to credential lifetimes** and revocation plans.

### 3.3. Public Token ID Plus Random Secret

Another design issues tokens shaped like:

```text
at_<public-token-id>.<random-secret>
```

The AS looks up the record by `public-token-id` and compares the **fingerprint of the secret part** via a safe mechanism. Here `public-token-id` is only an identifier; **it must not count toward secret entropy**, and the API must never accept a token merely because the ID was found. With multiple components/tenants, prevent out-of-context token retrieval and avoid metadata leaks via ID enumeration.

In both approaches, **the secret must come from a CSPRNG**. Never concatenate timestamps, user IDs, or counters and hash them to fake an unpredictable secret.

## 4. Designing Values: Which Metadata Should Be Stored?

A practical access-token record might include:

| Attribute | Example | Role |
|---|---|---|
| `kind` | `access_token` | Prevents confusing access tokens with refresh tokens |
| `client_id` | `orders-portal` | Client issued the token |
| `subject_id` | `user-123` or service subject | Subject of the grant |
| `grant_id` | `grant-456` | Links the authorization grant if applicable |
| `audiences` | `["orders-api"]` | Resource Servers permitted to accept the token |
| `scopes` | `["orders:read"]` | Permission scopes bound to the token |
| `issued_at` | Unix seconds | Issuance timestamp |
| `expires_at` | Unix seconds | Absolute expiration timestamp |
| `status` | `ACTIVE` / `REVOKED` | Credential state |
| `issued_epoch` | `7` | Client/grant policy version for invalidating token cohorts |
| `sender_binding` | `cnf.jkt` or certificate thumbprint | DPoP/mTLS binding if applicable |
| `schema_version` | `3` | Reading/writing records across migrations |
| `created_by_grant_type` | `authorization_code` | Internal analysis/auditing when needed |

**This is a suggested schema**, not a mandatory RFC 7662 field set. The `scope` field in an **introspection response** is normally a space-delimited string; internally in the KV store it can be a string array. When returning responses, the AS converts per the **protocol contract** rather than exposing internal structures arbitrarily to the RS.

### 4.1. Access Token Records and Refresh Token Records Must Be Distinguished

Refresh tokens have different purposes and lifecycles:

| Characteristic | Access token | Refresh token |
|---|---|---|
| Where used | Resource Server/API | AS token endpoint |
| Lifetime | Usually shorter | Usually longer, per client/policy |
| Specific metadata | Audience, scope, exp, sender binding | Client/grant, family ID, rotation generation, absolute expiry, consumed/revoked |
| If copied | Can call APIs until expired/revoked | Can request new ATs without binding/replay protection |
| Revocation effect | Causes introspection to return inactive per policy | Blocks refresh; may affect entire token family/grant |

Never accept a refresh token at a Resource Server simply because both live in the same KV store. Separate **namespaces, HMAC keys, and validation logic** for each type.

## 5. Choosing a KV Store Type: Redis, Managed KV, or Primary Data Source?

No single storage product is optimal for every system. The choice depends on **latency SLOs, durability, distribution, transaction mechanisms, revocation demands, and operational budget**.

| Option | Strengths | Risks/limits to evaluate |
|---|---|---|
| In-memory Redis | Low latency, native TTL, atomic per-key ops, scripts/transactions | Eviction, durability/restarts/failover, replica/cluster consistency |
| Managed key-value/document DB | Durability, scale, and managed operations | Request cost, read consistency, asynchronous TTL cleanup |
| Relational DB with unique index on fingerprint | Multi-table transactions, easier audit/grant joins | High introspection loads need tuning/caching, scaling |
| Redis cache in front of a durable database | Low latency plus durable primary records | Cache invalidation, read-after-write, revocation races |
| Dedicated token-state service | Centralized policy, caller control, and caching | Extra network dependency; must design availability and least privilege |

**A managed KV store's TTL does not necessarily delete records instantly at `exp`.** Even if a record has not been purged from storage, the AS must still check `expires_at` before returning `active:true`.

### 5.1. When Redis Is the Source of Truth

If Redis is the **sole** holder of token/grant state, losing records can make valid tokens unrecognized. This usually **fails closed for security**, yet can trigger mass logouts or break timely revocation after failover.

Must design:

- Persistence/replication aligned with recovery requirements.
- Appropriate `maxmemory-policy`; avoid automatic eviction of live token records.
- Monitoring write acknowledgments and failover consistency.
- Backup/restore can **resurrect revoked tokens** if old snapshots are restored.
- Testing restarts, failovers, and revocations during replication lag.

For systems requiring zero token resurrection after revocation, relying on an old Redis snapshot alone may **not satisfy** criteria. An immutable log, revocation epoch, or a more durable security-state source may be necessary.

### 5.2. Redis Only as a Cache in Front of a Primary Database

When a durable database is the trusted source:

```text
AS introspection
  -> Redis cache hit còn hạn? -> đọc metadata đã kiểm chứng
  -> cache miss? -> DB primary / token-state service
  -> xác minh trạng thái -> trả response và cache có TTL
```

However, a revocation change in the DB **does not automatically delete** stale metadata in Redis. Invalidation, TTLs, or version checks are needed. Simply “having a primary DB” does not automatically keep the cache consistent.

## 6. Issuing Access Tokens: Write First, Return Later

When the AS issues an opaque access token, a safe workflow is:

1. Authenticate/identify the client under the grant; check client status.
2. Verify the grant, consent, and PKCE/client credentials/refresh constraints per grant type.
3. Determine the **actually granted scopes, audiences, TTL, and sender constraints**.
4. Generate a new secret with strong CSPRNG entropy; e.g., 32 bytes.
5. Compute the HMAC/fingerprint lookup key and build metadata.
6. **Write the token record with TTL and uniqueness condition** into the KV store.
7. Ensure issuance is recorded consistently with grant/client state per policy.
8. Only after persistence succeeds, return `access_token` to the client.

If the write step fails, the AS **must not return the token as if issued**, because immediate RS introspection would fail to find it. If persistence succeeded yet the client response was lost, an unclaimed token exists; TTL should clean it up, and the raw token must never be logged to “recover” it.

### 6.1. Atomic Write Principle

With Redis, a string record and TTL can be written in **one command**:

```redis
SET at:v3:<fingerprint> <serialized-record> NX EX 600
```

In this example:

- `NX` requires writing only if the key **does not already exist**, preventing accidental overwrites of another token.
- `EX 600` attaches a 600-second expiration alongside the write.
- Record data **must not contain the raw bearer token**.
- If the command fails because the key already exists, the AS must generate a new secret/token and perform bounded retries.

This is an **illustrative command**; `<fingerprint>` and `<serialized-record>` are placeholders, not literal runnable Redis values. In production, define durability policies, commit latency, and safety on AS/Redis errors.

### 6.2. Race Between Issuance and Disabling a Client

Suppose the AS checks `client.status=ENABLED` and then, before writing the token, an administrator disables the client. If the AS does not check/synchronize at the point of issuance commit, a new token could be issued **after the disable event**.

Solutions depending on architecture:

- Same database/transaction: serialize client checks and token issuance.
- Use **version/security epoch**: store `issued_epoch` and require the version to still match during introspection.
- Use compare-and-set or a state source with linearizable reads/transactions when strictness is required.
- If client/grant state and the KV token store live in **two different systems**, never assume a single Redis command creates a cross-system transaction; an explicit consistency model is needed.

**Atomic SET does not prove the entire OAuth issuance is atomic.** It only guarantees atomicity of the supported KV write, not of external checks.

## 7. TTL: A Record Cleanup Mechanism, Not a Substitute for Expiration Checks

Many KV stores support **time-to-live (TTL)** to automatically delete expired keys. For short-TTL access tokens, this prevents accumulating unneeded records.

Suppose the AS issues a token at `issued_at` with lifetime `600` seconds:

```text
issued_at  = 1796461200
expires_at = 1796461800
ttl        = 600 seconds
```

At the AS:

```text
active = record_exists
         AND record.status == ACTIVE
         AND now < record.expires_at
         AND grant_and_client_policy_valid
         AND other_effective_state_checks
```

**Important consequence:** a record remaining in the store **after** `expires_at` does not make the token valid. Conversely, if a record is deleted early due to eviction/failure, the AS cannot verify the previously issued token; depending on the model, this leads to rejecting the token.

### 7.1. Relative TTL and Absolute Expiration

Redis supports relative TTL (`EX`/`PX`) and absolute expiration (`EXAT`/`PXAT`) depending on version:

```redis
SET at:v3:<fingerprint> <serialized-record> NX EX 600
SET at:v3:<fingerprint> <serialized-record> NX EXAT <expires_at_unix_seconds>
```

**Choose one of the two**, do not run them sequentially as a workflow. With relative TTL, delay between computing `expires_at` and committing can leave the key alive past `exp`; therefore **the AS must check absolute `expires_at`**. With EXAT, synchronize clocks and handle cases where the deadline has already passed.

### 7.2. Access Token TTL Differs from Refresh Token TTL

Refresh tokens may need longer storage than ATs; expiration can combine:

- **Absolute expiration:** permanently expires at a fixed timestamp.
- **Idle expiration:** expires if unused for a defined duration.
- **Rotation family lifetime:** never extend indefinitely simply because RTs keep rotating.
- **Tombstone retention:** retain evidence of consumed/revoked RTs to detect replay.

If old RTs are deleted immediately on rotation **without keeping usage traces**, the AS cannot distinguish “token never existed” from “token was reused”, weakening replay detection in some rotation designs.

### 7.3. When Should Tombstones Be Kept After Revocation?

A tombstone record can hold only **fingerprint, family ID, revoked/consumed status, and expiration timestamp**, without raw tokens. Retention duration depends on:

- Remaining lifetime of the credential/family.
- Required replay detection or audit window.
- Personal data and retention policies.
- Ability to prevent revoked tokens from resurrecting via backups/re-enablement.

Do not default to keeping every expired token forever; retention is both a security and operational decision.

## 8. How Does Introspection Read the Token Store?

For opaque tokens, the RS calls the introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

The AS must:

1. **Authenticate and authorize** the Resource Server/introspection caller.
2. Read the token from the form body; `token_type_hint` is only a hint, not proof.
3. Compute the safe lookup key and retrieve the record from KV.
4. Check status, `expires_at`, client/grant, and required policies.
5. Limit disclosed metadata by caller permissions and audience.
6. Return boolean `active`, plus metadata if appropriate.

### 8.1. Response When Token Is Active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "iat": 1796461200,
  "exp": 1796461800
}
```

`active:true` does not replace Resource Server checks:

- `aud` must match the target API.
- `scope` must cover the endpoint's permissions.
- `exp`, token type, and sender constraints must satisfy policy.
- Subject/client must be permitted to read/write the **specific object** and right tenant.

### 8.2. When Key Does Not Exist or Token Is Inactive

```json
{"active": false}
```

This is the normal response shape under RFC 7662 when a token is inactive, unrecognized, or the caller should not receive detailed metadata. The AS does not have to reveal whether the token ever existed, was revoked, or which client owned it.

**Mandatory distinction:** a KV `GET` returning “key missing” differs from a **KV timeout/connection error**. Never catch all exceptions into `active:false` as if the AS had authoritatively verified the token does not exist.

### 8.3. Introspection Response Pseudocode

```text
introspect(request):
    caller = authenticate_and_authorize_caller(request)
    if not caller.allowed:
        return HTTP_401_OR_OTHER_ENDPOINT_AUTH_ERROR

    token = read_required_form_field(request, "token")
    if token malformed:
        return REQUEST_ERROR

    fingerprint = HMAC_SHA256(protected_lookup_key, "access-token:" + token)
    try:
        record = kv.get("at:v3:" + hex(fingerprint))
    catch store_unavailable:
        return SERVICE_UNAVAILABLE  # Không tự kết luận token inactive.

    if record missing:
        return HTTP_200_JSON({"active": false})
    if record.kind != "access_token":
        return HTTP_200_JSON({"active": false})
    if record.status != ACTIVE or now >= record.expires_at:
        return HTTP_200_JSON({"active": false})
    if not current_grant_client_and_epoch_policy_valid(record):
        return HTTP_200_JSON({"active": false})
    if not caller_may_introspect_this_token(caller, record):
        return HTTP_200_JSON({"active": false})

    return HTTP_200_JSON({
        "active": true,
        "client_id": record.client_id,
        "sub": record.subject_if_applicable,
        "aud": record.audiences,
        "scope": join_space_delimited(record.scopes),
        "exp": record.expires_at,
        "iat": record.issued_at
    })
```

An AS may have other token types sharing introspection, yet must enforce clear **namespaces/lookup policies and credential kinds**, preventing a refresh token from being returned as an access token.

## 9. Revoking Opaque Access Tokens in a KV Store

**Revocation** stops a token from being accepted before its scheduled expiration. With KV, two basic strategies exist:

### 9.1. Deleting the Key

```redis
DEL at:v3:<fingerprint>
```

After deletion succeeds on the state source used by the AS, fresh introspections will no longer find the token and will return `active:false`.

Pros: simple, no need to retain revoked records. Cons:

- Does not keep enough internal info to investigate or stop old tokens from resurrecting via backups.
- If revocation must be distinguished from never-existed, a separate audit/tombstone is needed.
- If replication/read paths have not seen `DEL`, an AS instance can still read stale `ACTIVE`.
- Introspection caches at the RS may keep holding `active:true` for their remaining TTL.

### 9.2. Marking the Record Revoked

```text
record.status = REVOKED
record.revoked_at = now
record.revocation_reason = "admin_action"
```

Introspection then checks `record.status` before declaring `active`. This can aid auditing, yet **must not drop TTL/retention** when updating a Hash or value. Overwriting metadata with `SET` while forgetting the TTL can leave records lingering indefinitely.

### 9.3. Revoking a Cohort of Tokens by Client/Grant

Keying solely by fingerprint makes `GET token` fast, yet **makes finding all tokens of a client or grant hard**. When needing to “revoke every token of client X”, options include:

1. **Reverse index:** store mappings `client_id -> set of fingerprints` or `grant_id -> set of fingerprints`; keep indexes synchronized with TTL/cleanup.
2. **Security epoch/version:** tokens store `issued_epoch`, and the AS reads the client/grant's current epoch to invalidate older versions.
3. **Grant-state gating:** introspection checks whether the grant has been revoked.
4. **Event-driven invalidation:** emit events to caches/AS instances, backed by a trusted source-of-truth check.

Do not run `KEYS at:*` on production Redis just to locate a client's tokens: scanning a large keyspace spikes load/latency, and key names might not even contain `client_id`. If using secondary indexes, evaluate **atomicity and consistency** when updating records + indexes.

## 10. Refresh Token Rotation and Atomic Compare-and-Swap

**Refresh tokens** are not used to call APIs; clients send them to the token endpoint to obtain new access tokens. Because refresh tokens usually live longer, theft and reuse risks are higher. The OAuth 2.0 Security BCP (RFC 9700) requires public clients to use **refresh token rotation or sender-constrained refresh tokens** to detect/mitigate replay risk.

### 10.1. Illustrative State Machine

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Phát hành RT1
    ACTIVE --> CONSUMED: Refresh hợp lệ và rotation
    ACTIVE --> REVOKED: Admin / grant revoke
    ACTIVE --> EXPIRED: Hết hạn
    CONSUMED --> REPLAY_DETECTED: RT1 bị gửi lại
    REPLAY_DETECTED --> [*]: Vô hiệu family theo policy
    REVOKED --> [*]
    EXPIRED --> [*]
```

An RT family record might contain:

```json
{
  "family_id": "family-123",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "generation": 8,
  "current_refresh_fingerprint": "<HMAC-of-RT8>",
  "status": "ACTIVE",
  "absolute_expires_at": 1799000000,
  "issued_epoch": 7
}
```

**Never** store a raw `current_refresh_token` record for comparison. Store fingerprints/metadata, protect the HMAC key, and enforce anti-reuse mechanisms.

### 10.2. Why Is Atomic Rotation Needed?

Suppose two requests using the same `RT1` arrive at the AS nearly simultaneously:

```text
Request A: kiểm tra RT1 ACTIVE
Request B: kiểm tra RT1 ACTIVE
Request A: cấp RT2 + AT2
Request B: cấp RT3 + AT3
```

If there are only independent `GET` then `SET` operations, both can succeed. This breaks the **single-use** property of refresh tokens and makes replay harder to detect.

An atomic flow requires:

1. Verify RT1 matches current fingerprint/`generation` and is not `CONSUMED`.
2. Verify client, grant, absolute expiry, and rotation conditions.
3. Mark RT1 `CONSUMED` and save the new RT2/generation **within the same transaction or reliable compare-and-swap step**.
4. Issue the new AT under the grant/scope/audience with consistent state handling.
5. If RT1 is reused later, evaluate replay and revoke the family/grant per policy.

### 10.3. Redis Atomicity and Redis Cluster

Redis can support Lua scripts or transaction/compare-and-set operations depending on deployment model. If rotation touches multiple keys in **Redis Cluster**, those keys must share the same **hash slot** for multi-key scripts/transactions to work as expected. Namespaces can use **hash tags by family ID** when appropriate, while checking load balancing and hotspot risk.

Never assume a Redis script creates an atomic transaction across **Redis + SQL + Kafka**. If client/grant lives in another system, define which system is the **authority for RT lifecycle** and how to recover from partial multi-system failures.

### 10.4. Retaining Old RT State to Detect Replay

If RT1 is `CONSUMED` and its record is deleted immediately, the AS may lose evidence that RT1 was ever used. Consider keeping tombstones/fingerprints for a **replay detection window** matching RT family lifetime and policy. On reuse detection, the AS can revoke the entire family and require client re-authorization/re-authentication.

## 11. Secondary Indexes, Bulk Revocation, and Multi-Tenant Data

KV optimizes **single-key** lookups, yet operations often need to answer:

- How many active tokens does client `orders-portal` currently hold?
- How do we revoke all tokens issued from `grant-456`?
- Tenant A is offboarded; how do we block tokens for all clients of that tenant?
- Do we need to list active tokens for auditing?

### 11.1. Reverse Indexes

One idea:

```text
at:v3:<fingerprint>           -> token metadata
idx:client:<client-id>        -> set of token fingerprints
idx:grant:<grant-id>          -> set of token fingerprints
```

Pro: faster finding of related tokens than scanning the whole store. Trade-offs:

- Must keep **indexes consistent** with token creation/deletion.
- Tokens whose TTL expires can leave fingerprints behind in indexes without cleanup.
- Indexes hold sensitive client/grant relationships requiring access control/retention.
- Multi-key updates require atomicity/transactions or compensation mechanisms.

If exact per-token listing is unnecessary and you only want to **lock out all tokens prior to an event**, security epochs/grant-state gating may be simpler.

### 11.2. Multi-Tenancy

Do not place a client-declared tenant ID into a key and use it as proof of permission. On introspection, the AS must read tenant/client/grant from **verified metadata** and check what the caller/Resource Server is allowed to see.

A token belonging to tenant A has no automatic rights over tenant B's data even with the same scope. The Resource Server still needs **object-level/tenant authorization** after receiving metadata from the AS.

### 11.3. Do Not Share One Namespace for All Credentials

Separate:

```text
at:<version>:<fingerprint>   // access token
rt:<version>:<fingerprint>   // refresh token
grant:<grant-id>             // authorization grant state
client:<client-id>           // client status / security epoch
```

Naming is illustrative. **Do not use the same HMAC domain for AT and RT** if you want to reduce token confusion. If sharing one KV cluster, restrict access by service/namespace and never let business apps arbitrarily modify token state.

## 12. Disabled Clients, Revoked Grants, and Security Epochs

The AS may maintain client/grant state in a separate source. When a client is disabled or a grant is revoked, **already-issued access tokens do not automatically become invalid** unless the AS ties that state into introspection decisions.

Example:

```text
client.security_epoch = 8
token.issued_epoch     = 7
token.status           = ACTIVE
token.expires_at       > now

Policy: token.issued_epoch == client.security_epoch
Kết quả: active=false (epoch không khớp).
```

This prevents old tokens from “resurrecting” if the client is re-enabled. However, **there is no mandatory epoch rule in RFC 7662**; it is a design pattern to enforce revocation policies.

### 12.1. Impact of Read Replicas and State Caches

If the AS reads the token record from primary while reading client epoch from a lagging replica, it may:

- Accept a just-disabled token because the replica still reports `ENABLED`.
- Reject a valid new token because the replica does not know the new epoch yet.

Therefore, document consistency levels for each check type. When emergency token lockouts are needed, **unbounded eventual consistency** may fail the SLO; stronger read paths or designed invalidation/coordination are needed.

### 12.2. Race on Re-Enable

If the AS only checks `client.status == ENABLED` during introspection, an unexpired token could return to `active:true` when the client is re-enabled. For credential compromise incidents, use irreversible revocations/tombstones/epochs or an equivalent policy.

Never clear revocation state just to “unlock a client” if the security requirement is that **only tokens issued after recovery are valid**.

## 13. Durability and Failure Modes of the Token Store

The key-value token store is on the **authentication path**, so data faults here directly impact both security and availability.

### 13.1. Scenarios to Design For Upfront

| Incident | Impact | Safe handling |
|---|---|---|
| KV unavailable during issuance | Cannot save new token | Do not return token success; monitored service error |
| KV timeout during introspection | AS has no state result | Never default to `active:true`; distinguish service errors from missing tokens |
| Key does not exist | Token record not found | AS may return `active:false` per contract |
| Corrupt/malformed record | Cannot reliably evaluate state | Reject safely and report data error; do not ignore fields |
| Eviction of active record | Valid token loses record | Fail closed yet impacts availability; tune memory/eviction |
| Lagging replica after revocation | Old token may appear active | Use read consistency/invalidation matching SLO |
| Old snapshot restore | Risk of **resurrecting revoked token state** | Durable revocation log/epoch, verify restore before serving |
| Delayed expiry cleanup | Expired record still exists physically | Always compare absolute `expires_at` |
| Misconfigured/lost TTL | Record lingers forever in store | Alert on missing TTL and check `expires_at` independently |
| HMAC key lost | AS cannot find old tokens | Controlled key recovery or accept invalidating tokens per policy |
| HMAC key leaked | Can weaken fingerprint/index security | Rotate, investigate impact, audit access to related data |

### 13.2. Read Durability and Revocation Consistency

In a distributed system, “SET/DEL succeeded” does not necessarily mean “all replicas/regions have observed the change”. The AS must choose:

- Appropriate **RPO/RTO** for the token store.
- Read-after-write policies for newly issued tokens.
- Read consistency requirements after revocation/disablement.
- Mechanisms to prevent stale state resurrection during failover/restore.
- Procedures measuring **revocation-to-denial latency** at real APIs, including RS caches.

You cannot achieve “instant global revocation” merely with a single-node `DEL` when replicas, caches, and in-flight requests exist. Latency requirements must be expressed as **tested SLOs**.

### 13.3. Memory Pressure and Eviction

When Redis is the token-state source, silent eviction can drop token records. That **must not turn into accepting tokens automatically**; normally it causes tokens to fail verification. Yet the number of affected users can be large.

Measures:

- Capacity planning from token issuance rate × token lifetime × record/index size.
- Appropriate eviction policies, such as considering `noeviction` for critical token-state stores and handling out-of-memory write errors.
- Monitor memory fragmentation, TTL distribution, key counts, and evictions.
- Provision headroom before hitting memory ceilings; never raise TTL or delete revocation state to save space.
- Test high token volumes under concurrent refresh/revoke bursts.

`noeviction` is a **configuration option**, not a guarantee against errors: when memory is full, writes will be rejected and the AS must treat that as **failed token issuance**.

## 14. Key-Value Store and Data Protection

### 14.1. Threat Model

| Attacker or mistake | What could happen | Mitigation |
|---|---|---|
| Reads KV snapshot | Sees client, scope, subject, grant metadata | Least privilege, encryption at rest, data minimization, token fingerprints |
| Reads raw token from logs | Can replay bearer token | Redact Authorization/headers/form tokens at every layer |
| Has permission to edit token records | Can escalate scope/audience or flip `REVOKED` to `ACTIVE` | KV RBAC/ACL, integrity monitoring, write separation |
| Business app holds Redis credentials | App can read/modify token-state directly | Only AS/token service permitted access |
| Leak of HMAC key + KV data | Increases inference/lookup exploitation ability | Secret manager, rotation, incident response |
| Sends token to fake introspection endpoint | Leaks bearer credential | Trusted issuer allowlist/metadata, TLS verification, anti-SSRF |
| Restores old data | Revoked tokens can work again | Audits/epochs and restore procedures preserving invalidation state |
| Abuses introspection with random tokens | Heavy KV load and higher cost | Rate limits, quotas, bounds, monitoring, and caller auth |

### 14.2. Protecting Connections and Access

- Use TLS between AS and KV store over networks; verify server identity/certificates.
- Restrict network access and per-component read/write permissions.
- Never expose Redis to the public Internet merely because a password is enabled.
- Manage KV access secrets, HMAC keys, and client introspection credentials in a separate secret system when possible.
- Enable audits/monitoring for sensitive actions while **never logging raw access/refresh tokens**.
- Control backups and restore permissions because token-state backups hold security-sensitive data.
- Minimize user data in records: store only what is truly needed to evaluate policy.

### 14.3. Fingerprints Do Not Replace Strong Token Secrets

If a secret is created from predictable user IDs/timestamps, HMAC lookup may disguise the string in the store yet does not make the external bearer token unguessable. New tokens must be generated with a **high-entropy CSPRNG**; HMAC is only an additional protection and lookup layer.

## 15. Illustrative Python Example: Opaque Token + Redis Key-Value

The snippet below illustrates **principles of token generation, HMAC lookup key calculation, TTL storage, and reading for introspection**. It is **not a complete Authorization Server**: it does not implement OAuth grant validation, client authentication, grant/client state, cross-system revocation, DPoP/mTLS, auditing, or retry/failover.

```python
import base64
import hashlib
import hmac
import json
import secrets
import time

# redis_client: kết nối Redis đã bật xác thực/TLS, cấu hình ngoài code.
# hmac_key: 32+ bytes từ secret manager, không hard-code trong source.

def lookup_key(access_token: str, hmac_key: bytes) -> str:
    digest = hmac.new(
        hmac_key,
        ("access-token:" + access_token).encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return "at:v3:" + digest

def issue_access_token(
    redis_client,
    hmac_key: bytes,
    client_id: str,
    subject_id: str,
    audiences: list[str],
    scopes: list[str],
    lifetime_seconds: int = 600,
) -> str:
    # Precondition: OAuth client, grant, resource, scope, consent
    # and sender-binding policy have already been validated.
    if lifetime_seconds <= 0:
        raise ValueError("Token lifetime must be positive")

    for _attempt in range(3):
        raw = secrets.token_bytes(32)  # 256-bit CSPRNG output
        token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
        now = int(time.time())
        exp = now + lifetime_seconds
        record = {
            "kind": "access_token",
            "client_id": client_id,
            "sub": subject_id,
            "audiences": audiences,
            "scopes": scopes,
            "issued_at": now,
            "expires_at": exp,
            "status": "ACTIVE",
            "schema_version": 3,
        }
        # SET with NX + EX is one atomic KV write in Redis.
        stored = redis_client.set(
            lookup_key(token, hmac_key),
            json.dumps(record, separators=(",", ":")),
            nx=True,
            ex=lifetime_seconds,
        )
        if stored:
            return token  # Only return after storage succeeds.
    raise RuntimeError("Could not allocate a unique token")

def read_token_record(redis_client, hmac_key: bytes, token: str):
    # Redis connection errors must propagate as service failures:
    # DO NOT turn them into {"active": False}.
    raw_record = redis_client.get(lookup_key(token, hmac_key))
    if raw_record is None:
        return None
    return json.loads(raw_record)

def record_is_temporally_active(record: dict) -> bool:
    # Only a partial token-state check, not a full OAuth decision.
    return (
        record.get("kind") == "access_token"
        and record.get("status") == "ACTIVE"
        and isinstance(record.get("expires_at"), int)
        and int(time.time()) < record["expires_at"]
    )
```

The example uses Python 3.9+ `list[str]` type hints. In production, **never return a token before verifying all OAuth conditions and committing under the consistency contract**; also handle:

- Redis timeouts, failover, and durability acknowledgments.
- Corrupt JSON schemas, oversized inputs, and unknown key versions.
- Client/grant revocations, disabled clients, security epochs, and introspection caller permissions.
- Sender-constrained token bindings and atomic refresh rotation.
- Exact TTL aligned with commit time, clock drift, and token record exp.
- Keeping raw tokens out of logs/traces/debug/metrics.

### 15.1. Why Not Catch Exceptions and Return Inactive?

Wrong:

```python
try:
    record = redis_client.get(key)
except Exception:
    return {"active": False}  # Che giấu lỗi KV thành token invalid.
```

Better: distinguish **key does not exist** from **storage error**. On timeout/availability errors, the AS returns a monitored service error, while the Resource Server acts per valid cache or fails closed. Never accept unverified tokens, yet never turn an outage into a false conclusion that “the token is definitely revoked”.

## 16. Issuance and Revocation Across Multiple AS Instances

When two AS instances read/write the KV store concurrently:

- **Token uniqueness:** `SET NX` or unique constraints; never overwrite existing records on key collision.
- **Issuance visibility:** an RS introspecting a newly issued token immediately after issuance must find the committed record.
- **Refresh single-use:** two AS instances must never exchange one RT into two valid new RTs.
- **Revocation visibility:** `active:false` after revocation must meet defined consistency/SLOs.
- **Client/grant updates:** never accept a token invalidated in the registry merely because one node's local cache is stale.

### 16.1. Multi-Region and Eventual Consistency

Using multi-region KV with eventual replication can create conflicting state:

```text
Region A: revoke AT1
Region B: vẫn còn record AT1=ACTIVE vài giây
Client gọi RS ở region B -> introspection có nguy cơ active=true
```

When strict revocation is required, the design must bound read staleness, use a state source with appropriate consistency, or use global invalidation/epoch mechanisms. Do not just raise TTL or promise “eventual consistency will sort itself out”.

### 16.2. Testing Restoration and Token Resurrection

This is an under-tested scenario:

```text
10:00  Backup token store: AT1 ACTIVE
10:05  Admin REVOKE AT1
10:06  Store gặp lỗi, phục hồi từ backup 10:00
10:07  AT1 có thể lại có status ACTIVE nếu chỉ đọc backup
```

Recovery procedures must **preserve revocation info** or ensure old tokens are not accepted after restore. Examples: durable revocation journals, security epochs from a safe source, policy-driven signing/lookup context rotation, or invalidating affected token cohorts. Each option trades off availability and logout scope.

## 17. Capacity and Latency Calculations

Suppose an AS issues **2,000 access tokens/second** with an average TTL of **600 seconds** at a steady issuance rate. Live tokens are roughly:

```text
active_records ≈ issuance_rate × average_lifetime
               ≈ 2,000 × 600
               ≈ 1,200,000 records
```

If each record's metadata, key, index, and overhead average **1 KiB in memory by estimate**, active token storage is about **1.2 GiB**, excluding replication, fragmentation, secondary indexes, tombstones, backups, and growth headroom.

This is a preliminary planning estimate, **not actual per-record Redis memory usage**. Measure under simulated load, real memory profiles, and key/index counts for your chosen schema.

### 17.1. Optimizing Latency Without Sacrificing Verification

- Use connection pooling between AS and KV.
- Batch administrative operations in a controlled way; never unboundedly batch user token introspections.
- Separate token-state queries from heavy analytics/listing jobs.
- Limit concurrency, timeouts, and retries with backoff/jitter.
- Cache introspection at the RS within valid TTL, with invalidation when policy requires.
- Consider partitioning/sharding by workload if needed, avoiding hot keys on high-traffic clients/grants.

### 17.2. Positive Cache Formula at the Resource Server

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - now))
```

If a token has 4 seconds until `exp` and the cache policy is 15 seconds, do not cache the positive response beyond 4 seconds. If the AS does not return `exp`, the RS needs an independent strict TTL or must reject per contract. Cache keys should bind token/issuer/RS/policy; never put raw tokens in logs or dashboards.

**Introspection cache TTL is distinct from KV token record TTL.** Revocation in the token store may already be effective while the RS continues accepting its cached `active:true` result for its remaining TTL. Measure **revocation-to-denial latency** end-to-end.

## 18. System Failures: Fail Closed While Clearly Classifying Errors

| Where failure occurs | Actual state | Appropriate action |
|---|---|---|
| AS issuing and KV write fails | No committed token record exists | Do not return token as success; service error |
| AS introspecting and KV returns key missing | Token not found | May return `200 {"active":false}` |
| AS introspecting and KV times out | State unknown, no fresh verification proof | Return monitored service error |
| RS calls introspection, AS returns `200 {"active":false}` | Token inactive per AS | RS rejects, typically 401 |
| RS calls introspection, AS returns HTTP 401 | RS introspection credential not authenticated by AS | RS integration/credential error; do not treat user token as revoked |
| RS calls introspection, AS returns 5xx/timeout | No fresh verification result | Unexpired positive cache per policy or fail closed, e.g., 503 |
| AS returns `active:true` | Token active per AS | RS must still verify aud/scope/exp/sender proof/permissions |
| KV record has invalid schema | Cannot evaluate safely | Do not default active; audit and isolate error |

**Fail closed does not always mean returning 401.** When verification fails due to a KV/AS outage, a service error such as **503** may more accurately reflect the cause, avoiding making clients delete credentials or forcing users to log in again.

## 19. Real-World Scenario: Orders API and Payment System

A platform has:

- **Orders Portal:** client using OAuth Authorization Code + PKCE.
- **Authorization Server:** issues opaque tokens, stores metadata in a key-value token store.
- **Orders API:** accepts tokens with `aud=orders-api`, requiring `scope=orders:read` or `orders:write`.
- **Payments API:** separate audience `payments-api`, separate scope `payments:create`.

The AS issues token `AT1` to Orders Portal:

```json
{
  "kind": "access_token",
  "client_id": "orders-portal",
  "sub": "employee-100",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

The client sends `AT1` via `Authorization: Bearer ...`. Orders API calls introspection; the AS reads KV and returns `active:true` with metadata.

| Event | Verification path | Correct outcome |
|---|---|---|
| Client reads an authorized tenant's order | KV record active, valid aud/scope, valid object permissions | Allow |
| Client writes an order using `AT1` | KV record has only `orders:read` | 403 `insufficient_scope` when appropriate |
| Client calls Payments API with `AT1` | `aud` does not contain `payments-api` | Reject wrong-target token |
| Admin revokes `AT1` | KV deleted/marked revoked; fresh introspection inactive | API rejects after cache TTL/invalidation |
| Redis key expires TTL right during introspection | No record found and no other valid source | `active:false` |
| Redis timeout during introspection | State unverifiable | Do not grant access by default; service error |
| Client disabled | AS checks client/grant/epoch policy | Old tokens handled per chosen policy, no guesswork |
| AS failover reads stale replica | May see pre-revocation state | Needs consistency/invalidation meeting SLO |
| Backup restored from before revocation | Old record may revert to ACTIVE | Must have mechanisms preventing token resurrection |

### 19.1. Incident Response Procedure for Leaked Bearer Tokens

1. Identify impact and affected tokens/grants/clients via fingerprints without spreading raw tokens.
2. Revoke the token or grant; if locking out the whole client is required, increment security epoch/disable per policy.
3. Confirm the **KV source** has recorded the new state.
4. Invalidate introspection/gateway caches if supported.
5. Verify in practice from multiple Resource Servers/regions: requests using old tokens must be rejected within target time.
6. Check RT families/replay, rotate affected secrets/keys.
7. Retain minimal necessary audits and plan recovery so revoked tokens do not resurrect.

## 20. Key-Value Token Store Test Matrix

A token-state system needs **unit tests**, **integration tests**, **load tests**, and **failure-injection tests**. Minimum test cases:

| Test case | Condition | Expectation |
|---|---|---|
| Issue new AT | CSPRNG, valid client/grant | New secret unpredictable, record persisted before response |
| Prevent duplicate writes | Two issuances collide on lookup key | Unique/NX rejects overwrite, safely re-issues |
| Write failure | KV rejects `SET` | Does not return access token success |
| Retrieve new token | Immediately after issuance | Introspection from another AS instance finds token per consistency contract |
| HMAC lookup | Exact token vs one character altered | Only exact token finds record |
| Raw token redaction | Inspect Redis keys/backups/logs | No raw bearer token exposed |
| Expired token | `now >= expires_at` | Inactive even if key not yet purged by TTL |
| Key deleted by TTL | No record | Inactive per contract |
| Lost TTL after update | Metadata still has `expires_at` | Never accept past expiry, alert on missing TTL |
| Revoke via DEL | Key deleted | Fresh introspection inactive; verify propagation |
| Revoke via status | `status=REVOKED` | Introspection inactive even while record stays in store |
| RT used at RS | Refresh token sent as Bearer AT | Rejected for wrong token kind |
| Concurrent RT rotation | Two requests use RT1 simultaneously | Only one exchange succeeds under single-use policy |
| RT reuse | Consumed RT1 re-submitted | Replay detected/family revoked per policy |
| Bulk revoke grant | Grant switches to REVOKED | All linked tokens inactive per policy without unbounded key scans |
| Client disabled | Client epoch incremented | Old `issued_epoch` tokens inactive when policy requires |
| Re-enable client | Client re-enabled after incident | Old tokens do not resurrect if irreversible revocation required |
| Wrong scope/audience | KV record active yet permissions differ | RS rejects after introspection |
| Malformed metadata schema | Record missing `kind`, `expires_at`, or bad types | Never grant access by guesswork |
| KV timeout | Redis connection failure | Distinguish service error from `active:false` |
| AS failover/replica lag | Revoke on node A, introspect node B | Measure state lag bounds, no SLO breach |
| Redis eviction | Memory pressure, eviction policy | Fail closed and alert, never auto-active |
| Old snapshot restore | Revocation happened after backup | Revoked tokens do not return active per recovery design |
| Positive RS cache | Token revoked before cache TTL expires | Measure exact latency and invalidation |
| HMAC key rotation | Unexpired tokens under old key version | Looked up properly during support window, invalidated once policy ends |
| Multi-tenant isolation | Tenant A token calls tenant B object | RS rejects even with matching scope |
| Introspection stress | Sudden QPS spike | Latency, memory, error rate within SLO; never skip auth |

### Metrics to Collect

- Tokens/second newly issued, expired, revoked, and total existing records.
- `SET/GET/DEL` success rate, timeouts, retries, p95/p99 latency.
- Keys missing TTL, schema-invalid records, unique collisions, Redis evictions.
- Memory, CPU, replication lag, failover events, and keyspace size.
- Introspection `active:true/false`, caller credential errors, `5xx`, and cache hit/miss.
- Refresh token reuse and number of revoked RT families.
- Revocation-to-denial latency across each Resource Server and region.
- HMAC key-version usage and alerts on anomalous token-store access.

**Never log raw tokens, refresh tokens, client secrets, or HMAC keys** into metric labels/tracing. Use fingerprints, event codes, and non-sensitive metadata per access permissions.

## 21. Misconceptions to Avoid

**“Redis `GET` returning a record means the token is valid.”** False. Must check `status`, `expires_at`, client/grant policy, and other validity conditions.

**“Deleting a Redis key makes the token vanish from every API immediately.”** Not completely. Replicas/regions and RS introspection caches can still hold stale state for a period.

**“A key-value store is a cache so losing data has no effect.”** False if it is the **sole state source** for tokens/grants. Key loss can trigger mass logouts or break revocation/recovery assumptions.

**“Redis TTL automatically handles all token expiration.”** False. The AS must still check `expires_at`; TTL is a cleanup mechanism and varies across storage products.

**“Using the raw bearer token as the Redis key makes lookup simple and safe.”** Avoid this. Keys can leak through logs, monitoring, backups, or KV read privileges; use HMAC/fingerprints instead.

**“Hashing tokens is enough; any random source is fine.”** False. A CSPRNG and secret entropy still determine whether tokens can be guessed.

**“A single SET command is a transaction for all of OAuth issuance.”** False. Client/grant state, events, and KV may live across different systems; an explicit consistency model is needed.

**“Refresh token rotation just needs swapping the string and deleting the old RT.”** Insufficient. Must guarantee single-use, prevent races, and keep replay-detection data per policy.

**“Using `KEYS *` to revoke all of a client's tokens in production.”** Dangerous due to massive scan overhead and inability to cleanly resolve multi-index data; use a proper bulk revocation design.

**“Restoring a Redis snapshot always recovers safely.”** False. Old snapshots can wipe out revocation state; recovery designs must prevent token resurrection.

**“On AS timeout, returning `active:false` from introspection is right.”** Not an accurate conclusion about the token; distinguish **unverifiable** from **inactive token**.

**“An `active:true` token grants permission at every API.”** False. The RS must still verify audience, scope, lifetime, sender binding, and data permissions.

**“With the HMAC key, business applications can read the token KV directly.”** Not recommended. Access to token-state should be restricted, and the AS/introspection enforces metadata disclosure policies.

## 22. Design and Operations Checklist

1. **Define the state source:** is KV primary or cache; specify RPO/RTO and consistency contract.
2. **Use a CSPRNG** to issue high-entropy opaque ATs/RTs; never turn user IDs/timestamps into secrets.
3. **Compute fingerprint/HMAC lookup keys** instead of storing raw bearer tokens; protect HMAC keys in a secret manager.
4. **Separate AT and RT namespaces/logic**, with clear domain separation and key-version rotation.
5. **Store minimal metadata:** token kind, client, grant, subject, audience, scope, exp, status, and sender binding when needed.
6. **Commit token records before returning tokens;** use unique/NX and handle write errors safely.
7. **Maintain consistency with client/grant state**, preventing issuance when a client is disabled or a grant is revoked.
8. **Use TTL properly**, yet always compare absolute `expires_at`; never rely on KV cleanup to decide active.
9. **Define revocation:** DEL, revoked flag, tombstones, epochs, and propagation bounds.
10. **Design bulk revocation** using reverse indexes or grant/client epochs; avoid production full scans.
11. **Rotate RTs atomically**, handling concurrent refreshes and replay/tombstones.
12. **Protect storage:** TLS, network ACLs, least privilege, backups, encryption, and log redaction.
13. **Introspection distinguishes KV errors** from missing/expired tokens; never return false active.
14. **Resource Servers verify scope/audience/expiry and business permissions**, never reading raw KV without a contract.
15. **Introspection caches have bounded TTLs**, never exceeding `exp`, supporting proper revocation/invalidation.
16. **Design failover/replica consistency**, testing read-after-write and revocation-to-denial.
17. **Evaluate Redis eviction and durability** if Redis is source of truth; ensure memory headroom.
18. **Test restores against token resurrection**, especially after revocations/disabled clients/security epochs.
19. **Monitor QPS, latency, memory, expiry, rotation/replay, and revocation SLOs** without logging raw tokens.
20. **Document trade-offs** among speed, durability, revocation lag, and failure blast radius.

## 23. Conclusion

A **key-value token store** is an efficient way to store metadata and state for **opaque access tokens** in OAuth 2.0. The foundational pattern is **random secret from CSPRNG → protected lookup key → token metadata in KV → validity checks at Authorization Server → introspection → Resource Server enforcing audience, scope, and business permissions**.

A secure design requires more than fast `SET/GET/DEL` operations: **never store raw bearer tokens arbitrarily, commit before issuance, verify `expires_at` independently of TTL, revoke consistently, rotate refresh tokens atomically, handle caches and failovers, prevent token resurrection from backups, and fail closed when verification fails**. Only when these conditions are agreed through policy, implementation, and end-to-end testing does a KV store become a trustworthy foundation for the opaque token lifecycle.

**Standards references:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 7519 (JWT claims — for comparison with opaque tokens), RFC 8705 (OAuth 2.0 Mutual-TLS), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), official Redis documentation on `SET`, `EXPIRE`, transactions, persistence, eviction, and Redis Cluster.
