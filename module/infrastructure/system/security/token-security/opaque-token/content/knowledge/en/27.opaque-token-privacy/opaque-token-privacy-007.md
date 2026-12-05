# Metadata Retention

## 1. What is metadata retention in an opaque access token system?

**Metadata retention** is the policy that decides **where token-associated information must be kept, for what purpose, for how long, and how it is deleted or de-identified once no longer needed**. It is a privacy and data-governance problem that directly affects authentication, token revocation, incident investigation, and system availability.

In OAuth 2.0, an **opaque access token** is typically an unpredictable string. The Client does not need to understand its internal structure; the Resource Server (RS) typically verifies the token via the **Authorization Server (AS)** using **token introspection** per RFC 7662. The AS can associate a token with metadata such as:

- **Subject** identifier (user or service principal) and **OAuth client**.
- Granted **scope**, permitted **audience/resource**, **issuer**.
- Timestamps: issued at `iat`, not valid before `nbf`, expires at `exp`.
- Status `active`, `revoked_at`, and grant/token family information.
- DPoP/mTLS **sender-binding metadata** if present.
- Operational and fraud-detection data such as IP, user-agent, device, session, and deployment region.

**Not every field must exist or be returned to the RS.** RFC 7662 requires the Boolean `active` field in a successful introspection response; many other metadata fields are optional per the standard and require an explicit contract between AS and RS.

A mistake can happen in either direction:

1. **Keeping too long:** data about user activity, scopes, client/device relationships, token fingerprints, or logs persists after any legitimate reason ends, raising exposure and tracking risks.
2. **Deleting too early:** the AS lacks sufficient state to answer introspection consistently, fails to stop revoked tokens from "resurrecting" upon backup restores, loses investigative evidence, or fails mandatory retention periods under applicable regulations.

**Goal:** collect only needed metadata, separate data that **must remain for verification** from data **kept only for auditing**, enforce purpose-based deadlines and access controls, and verify that the deletion lifecycle actually works.

This lesson sits in the **Privacy** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, connecting opaque/JWT distinctions, introspection, scope, audience, expiration, revocation, caching, and fault tolerance.

### 1.1. Do not confuse four types of "durations"

| Concept | Illustrative example | Question it answers |
| --- | --- | --- |
| **Token lifetime** | Access token expires after 15 minutes | Until when will the token still be accepted by the RS? |
| **Introspection cache TTL** | RS keeps `active:true` for at most 15 seconds | How long may the RS reuse an old verification result? |
| **Metadata retention** | AS stores state/tombstones per separate policy | How long does the system keep token-associated metadata? |
| **Audit/log retention** | Event audits in a restricted-access store | How long is operational/security evidence needed? |

There is no rule saying "metadata retention = `expires_in`." An expired token may no longer belong in **online token lookup**, while a **revocation tombstone** or security audit is retained within bounds to prevent stale state and support investigations. Conversely, a request log containing raw tokens does not become acceptable to retain merely because the token had a 15-minute TTL.

### 1.2. A central question

For **every field, every copy, and every storage system**, ask:

> If this field were deleted right now, what specific security function or obligation would break? If that cannot be answered, why is it still kept?

Never use a vague "for debugging later" excuse as an automatic exception for indefinite retention.

## 2. Metadata lifecycle from issuance to deletion

The diagram below is only an **example architecture** for opaque reference tokens using a Token Store. Some AS implementations manage state differently; OAuth does not mandate one database design.

~~~mermaid
flowchart TD
    G[Client được cấp grant] --> ISSUE[AS phát opaque access token]
    ISSUE --> ONLINE[(Online Token Store)]
    ONLINE --> INTR[Introspection theo RS caller]
    INTR --> CACHE[(RS positive cache ngắn hạn)]
    CACHE --> AUTH[Scope + audience + ACL]
    ONLINE --> REVOKE[Expired / revoked / grant disabled]
    REVOKE --> CLEAN[Cleanup online state / tombstone theo policy]
    ISSUE --> AUDIT[(Audit sự kiện tối thiểu)]
    REVOKE --> AUDIT
    ONLINE --> BACKUP[(Backup / DR)]
    AUDIT --> ARCH[(Audit archive với retention riêng)]
    CLEAN --> VERIFY[Xác minh xóa / không hồi sinh token]
    BACKUP --> VERIFY
    ARCH --> VERIFY
~~~

### 2.1. What data does each stage generate?

| Stage | Key metadata | Critical privacy point |
| --- | --- | --- |
| **Grant/consent** | Client ID, subject, scopes/resources, grant time | Do not collect user info beyond authorization purpose |
| **Issue token** | Lookup handle, issuer, scope, aud, timestamps, binding | No need to store raw tokens in logs; scope/aud can reveal sensitive privileges |
| **Use token** | RS request ID, authorization outcome | Avoid storing Bearer tokens/IPs/bodies unnecessarily at every hop |
| **Introspection** | `active` and metadata subset the RS is permitted to know | Do not return every field from the AS database by default |
| **Caching** | Metadata copy at RS/gateway | Short TTL, protect caches, never use past `exp` |
| **Revocation** | `revoked_at`, token/grant ID, version, event | Keep enough state to prevent old tokens from returning active |
| **Expiration** | `exp`, cleanup results | Delete unneeded state while controlling replication/restores |
| **Audit/IR** | Event type, time, reason, request ID, verified principal | Separate from online token state, with distinct roles and retention |
| **Backup/archive** | Snapshots and event copies | Scheduled disposal, encryption, access controls, restore drills |

**Do not copy entire token records into audits** "for convenience." Audits typically need only a non-credential internal ID, event type, timestamp, and fields necessary to explain the decision.

## 3. Metadata classification: not everything has the same sensitivity

| Metadata or data | Reasonable purpose | Risk if stored/exposed |
| --- | --- | --- |
| **Raw access token** | Present token to RS; possibly in-memory lookup at AS | It is a credential; exposure enables reuse |
| **Token lookup key** | Locate state record | Weak design can aid token probing; also acts as correlator |
| **Internal token ID** | Manage revocation/cache/audit | Can link activities per token, depending on design |
| **`sub`** | Subject authorization or auditing | Cross-API user tracking/correlation |
| **`client_id`** | Grant binding, client auditing | Reveals organization, app/access relationships |
| **`scope`** | Per-API permission decisions | Reveals sensitive capabilities/roles |
| **`aud`** | Specifies intended RS for token | Reveals topology and apps accessed by user |
| **`iss`** | Identifies trusted AS | Can expose tenant/realm/identity provider |
| **`iat`/`nbf`/`exp`** | Time constraints | Enables inferring activity/session timing |
| **`revoked_at`, grant ID** | Revocation, anti-reuse/rollback protection | Links security events to users |
| **`cnf.jkt`, `cnf.x5t#S256`** | DPoP/mTLS binding | Can act as a stable key/certificate identifier |
| **IP, user-agent, device ID** | Security anomaly detection when justified | Device/location tracking and indirect identification |
| **Introspection response** | RS token validation | Can replicate `sub`, scope/aud, and metadata across many RSs |
| **Audit/correlation event** | Incident response | Behavioral history data, potentially sensitive even after token expiry |

### 3.1. Sensitivity is not just secrets

The **token value** is a credential that must stay strictly secret. Meanwhile, `sub` or `aud` are not necessarily login secrets, yet can still be **personal data or sensitive access-relationship data**.

For example, merely knowing a pseudonymous subject used both finance and healthcare APIs can expose private behavior or interests even without a real name. Therefore:

- **Credential secrecy:** never log/expose access/refresh tokens.
- **Personal data minimization:** never distribute/keep subject-related metadata beyond need.
- **Access control:** only the AS and authorized RS callers read the exact slice they need.
- **Retention:** data has its own end-of-need date; never apply one TTL to everything.

### 3.2. Pseudonymization differs from anonymization

Replacing `sub="user-42"` with `"usr_8a1..."` **does not make the data anonymous by default**. If the AS still holds a mapping table, or it can be joined with other logs to identify the user, it is **pseudonymized** data and still requires privacy controls.

Plain SHA-256 of a user ID or token also does not guarantee anonymization. For low-entropy user IDs, attackers can test candidate values. If correlation is needed, per-RS IDs or properly designed HMACs can be used; keys, identifier namespaces, and retention must be managed.

## 4. RFC 7662: which metadata should be returned to the Resource Server?

RFC 7662 allows an authenticated and authorized RS to ask the AS about token state. Request example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Illustrative minimal** response for an active token at Orders:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "sub": "orders-user-pseudonym-7"
}
~~~

**`active` is required in successful responses**; fields such as `scope`, `sub`, `aud`, `iss`, and `exp` are **optional per the RFC**, though a specific AS–RS contract may mandate certain fields for sound verification. **Never return all metadata merely because the AS stores it.**

### 4.1. Privacy by minimization per RFC 7662

RFC 7662 includes a dedicated **Privacy Considerations** section: introspection responses can hold sensitive info like user identifiers and must be kept from unauthorized parties. The AS may use **opaque service-specific identifiers** and **omit unnecessary fields**. See [RFC 7662, Section 5](https://www.rfc-editor.org/rfc/rfc7662#section-5).

Practical application:

~~~text
Token state tại AS:
  subject_global_id = person-987654
  client_id = shop-web
  granted_scopes = orders.read, payments.refund, profile.email
  audience = Orders, Payments
  email = hidden@example.test       # Nếu AS cần lưu theo mục đích khác
  device_risk_score = restricted_internal

Orders RS introspection:
  active = true
  sub = orders-subject-8a1
  scope = orders.read
  aud = Orders
  exp = token-exp

Không trả:
  email, payments.refund, device_risk_score, user_global_id
~~~

This example is an **illustrative policy**, not a mandatory response format. When the AS filters scopes by RS caller, it must preserve **authorization correctness** and clear `aud`/`scope` contracts; never interpret a missing field as default permission.

### 4.2. `active:false` should not disclose extra metadata

When a token does not exist, is expired, revoked, or the AS is not permitted to disclose info to the caller, return pattern:

~~~json
{"active": false}
~~~

Per RFC 7662, inactive responses **SHOULD NOT** include claims beyond `active:false` to avoid exposing internal state. Never include email, subject, device, detailed reasons, or grant history in public responses just for debugging. See [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662#section-4).

Internal audits can record reason codes on an authorized channel; **never use the introspection endpoint as a user-profile lookup API**.

### 4.3. Context by RS caller

Suppose the AS issues a token for **Orders**, while Payments receives that token string due to a buggy client or credential leak:

~~~text
Orders RS authenticated caller:
    AS may return active=true + minimal Orders scope.

Payments RS authenticated caller:
    AS may return active=false or a contract-defined
    response that does not authorize Payments.
~~~

RFC 7662 **permits the AS to respond differently per protected resource**. However, audience/caller filtering **is not automatically enabled on every AS**; the RS must enforce trusted audience and issuer contracts rather than relying on token naming.

### 4.4. Limiting extra metadata via introspection extensions

If the RS sends client IP, device score, or request context via a custom introspection extension, that **creates extra data whose retention and privacy must be governed** at the AS. Purpose, necessity, accuracy, access rights, and lifetime must be defined for the extension fields themselves; never dump all request contexts into the Token Store.

## 5. Purpose problem: who needs what data for what task?

**Define purpose before choosing retention periods**. A design can maintain independent datasets:

| Purpose | Example minimal fields | Authorized people/systems | End of purpose |
| --- | --- | --- | --- |
| **Online token validation** | Lookup key, active state, issuer, scope, audience, exp, binding | AS/introspection service | When token can no longer be accepted, after consistency safety |
| **Revocation enforcement** | Token/grant ID, revoked state/version/tombstone | AS, replication, authorized RS cache events | When no copy or related token can ever resurrect |
| **RS authorization** | `active`, aud/scope, principal ID needed for ACL, exp | Right-audience RS | When cache TTL expires or request finishes |
| **Session/grant management** | Grant ID, client, subject, scopes/resources, status | AS consent/session service | When grant ends and retention obligations complete |
| **Security audit** | Event time/type, verified IDs, decision/reason | Security/audit role | Per approved audit retention |
| **Fraud/anomaly analysis** | Approved minimal signals | Restricted risk analytics | When investigation/model window ends |
| **Operational metrics** | Route template, status, latency, result category | SRE/observability | Per telemetry/SLA retention |
| **Backup/DR** | Snapshot/token state or control logs | DR automation/admin | When snapshot expires and restore no longer needs old copy |

If one field serves two purposes, **two different storage forms** may be needed: online records hold validation metadata; audit records hold only minimal IDs/events. Avoid copying full online records to every data sink.

### 5.1. Separating access controls alongside retention

Short retention alone is insufficient if too many people can read the metadata. For example, the Token Store database may be encrypted with 15-minute retention, yet an APM vendor recorded `sub`/scope/device/IP and keeps it 90 days readable by many accounts.

A sound retention policy requires **inventorying every copy**, including:

- Online AS Token Store and grants DB.
- Replicas, Redis caches, authorization decision caches.
- RS local/distributed introspection caches.
- Gateway/auth proxy caches.
- Audit logs, access logs, tracing, metrics, SIEM.
- Analytics lakes, exports, customer support, and incident tickets.
- Backups, snapshots, disaster recovery, immutable archives.

**There is no "system-wide retention = 30 days"** when each copying system has a different retention schedule.

## 6. Retention matrix: tying each record to purpose and deadline

An effective **retention schedule** does not simply say "delete after N days." It should specify:

1. **Dataset/field** being retained.
2. Responsible **owner**.
3. **Purpose** and lawful/authorized processing condition.
4. **Start trigger** for counting retention.
5. **End condition or TTL**.
6. **Copies** and remaining backups/exports.
7. **Action upon expiration**: delete, archive, aggregate, pseudonymize, or retain under valid legal hold.
8. **Verification evidence**: job metrics, record counts, overdue checks, access logs, restore drills.

### 6.1. Illustrative table, not standard deadlines

| Dataset | Example retention in a hypothetical system | Why | After purpose ends |
| --- | --- | --- | --- |
| **Access token online state** | Until `exp` + approved consistency window | Introspection, expiration/revocation | Delete/mark inactive; ensure stale replicas do not resurrect |
| **Refresh token/grant online state** | Until refresh/grant ends per policy | Refresh rotation, reauthorization | Clean active state and appropriate family/tombstone |
| **Revocation tombstone** | Until related tokens cannot be accepted/restored, plus DR safety | Prevent token resurrection from old state | Compact/anonymize after verification |
| **RS positive introspection cache** | E.g., max 10 seconds, never exceeding `exp` | Reduce AS round-trips | Evict/expire; never send to analytics |
| **RS negative cache** | Very short or uncached per contract | Reduce repeated invalid-token load | Evict; never treat timeout as inactive token |
| **Request telemetry** | E.g., 7 days if meeting operational needs | Latency, error rates, correlation | Delete/aggregate by route, containing no tokens |
| **Security audit** | E.g., 60 days if sufficient for IR and lawful under applicable rules | Security incident investigation | Delete or restricted-archive if allowed |
| **Backup snapshots** | E.g., 14-day cycle under specific DR policy | Service restore, data-loss protection | Delete snapshots and revoke access on schedule |
| **Aggregated metrics** | Per approved SLO purpose | Trends, capacity | Aggregate free of personal IDs or delete |

**The numbers in the table are design examples, not mandatory timelines from OAuth, RFC 7662, or privacy laws.** Real values depend on data type, sector, legal obligations, snapshot recovery probability, incident-response windows, SLAs, and privacy reviews.

### 6.2. Two retention start triggers often confused

A record may have:

~~~text
issued_at        = 10:00
expires_at       = 10:15
revoked_at       = 10:07
audit_event_at   = 10:07
deleted_at       = 10:20   # ví dụ cleanup online
~~~

If the token is revoked at 10:07, **authorization must stop per revoked status**, not wait until 10:15. Yet **deleting online metadata** at 10:07 may be premature if replicas/caches or grant families still require management.

Conversely, a "token revoked" audit event may measure retention **from when the event occurred** (10:07), not from `issued_at` (10:00), depending on the retention schedule.

### 6.3. Using event-based vs. absolute deadlines

Two rule types exist:

- **Time-to-live:** delete after a fixed interval from creation/event.
- **Event-based retention:** delete only when a condition is met, e.g., "after the token expires *and* all RS caches have expired *and* the replication/restore safety window has closed."

For distributed security, **event-based conditions** are often more accurate than a single fixed TTL; yet jobs must have verifiable checks rather than retaining indefinitely out of "uncertainty whether replicas caught up."

## 7. Defining deadlines for the online Token Store

A simple opaque reference token architecture:

~~~text
raw_token = random_opaque_handle(secure_random_bytes)
lookup_key = keyed_hash(secret_for_token_lookup, raw_token)

TokenStore[lookup_key] = {
    token_id: "tok-7f2",
    issuer_id: "commerce-as",
    subject_ref: "principal-42",
    client_id: "shop-web",
    grant_id: "grant-19",
    granted_scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: 1893455100,
    expires_at: 1893456000,
    revoked_at: null,
    state_version: 8
}
~~~

This is an **illustrative schema**, not an OAuth format. The Token Store can use HMAC, random lookup keys, salted/peppered hashes, or another mechanism suited to entropy and threat model; **the AS is not required to store raw tokens in retrievable form** to verify them.

### 7.1. Why not use plaintext tokens as searchable database keys?

If database logs, APM queries, admin UIs, or exports leak raw access tokens, readers can present those tokens to RSs while still active.

A **lookup key unusable as a Bearer credential** reduces risk if the Token Store is read unauthorizedly, though metadata may still be private data.

One option:

~~~text
lookup_key = HMAC_SHA256(secret_lookup_key, raw_access_token)
~~~

HMAC does not make a database secure by itself. You still need:

- Protecting the HMAC key separately from the DB.
- Access controls on reads/writes and backups.
- Keeping raw tokens out of query logs and traces.
- Planning lookup key rotation while live tokens remain unexpired.
- Evaluating collisions/entropy, input bounds, and safe comparison by design.

If you rotate the HMAC key without a migration window, the AS may **fail to locate valid tokens**, disrupting introspection. Never swap lookup keys without accounting for online token lifetimes.

### 7.2. Cleaning up records after expiration

Pattern:

~~~text
if token is active and now < exp:
    retain_online_state_needed_for_introspection()

if token is expired or revoked:
    deny_for_authentication_immediately()
    schedule_cleanup_according_to_consistency_and_legal_policy()
~~~

A lookup miss can lead to `active:false`, yet you must ensure **no stale copy can re-write an active state**. Cleanup must align versioning/tombstone/replication semantics with backup restores.

### 7.3. Do not delete active grants on access token expiry

One grant may issue many access tokens over hours or days per policy, while each access token lives only 10 minutes. Deleting a grant record because **access token A1 expired** can:

- Break valid refresh flows.
- Lose the ability to revoke grant-based tokens.
- Accidentally wipe user consent preferences.
- Lose refresh-token rotation/reuse signals.

**Grant lifecycles differ from access token lifecycles.** Maintain a separate retention schedule for refresh tokens/grants/families.

## 8. Revocation tombstones: why some state must stay past expiration?

A **tombstone** is a status marker showing that a token/grant was invalidated, usually with a version or timestamp. It prevents stale records from replicas, caches, or backups from **resurrecting a revoked token**.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát token
    Active --> Expired: now đạt exp
    Active --> Revoked: revoked_at được commit
    Expired --> CleanupEligible: hết safety window phù hợp
    Revoked --> CleanupEligible: không còn khả năng nhận token bị thu hồi
    CleanupEligible --> MinimalAudit: chỉ giữ audit tối thiểu nếu cần
    CleanupEligible --> Deleted: không còn mục đích hợp lệ
    MinimalAudit --> Deleted: retention audit kết thúc
    Deleted --> [*]
~~~

### 8.1. Monotonic state and versioning

Example:

~~~text
Token T1 active version=8.
AS-A revoke T1 -> version=9, state=REVOKED.
AS-B replica còn version=8.

Đúng:
  consumer chỉ chấp nhận version >= known version.
  stale version=8 không ghi đè REVOKED version=9.

Sai:
  "last write wins" không có version/ordering phù hợp
  -> token T1 có thể thành ACTIVE trở lại.
~~~

Keeping tombstones has a privacy cost: it is historical evidence that a credential existed and was revoked. Store the **fewest fields** needed to prevent resurrection: a non-credential token/grant ID, issuer/tenant context, revoked version, expiry horizon, and essential routing metadata.

### 8.2. Tombstone retention windows

There is no universal rule like:

~~~text
tombstone_retention = 90 days
~~~

for every system. Instead, ask:

1. Until when can the token still be accepted (`exp`/clock uncertainty)?
2. How long can replication and event queues lag at most?
3. What is the maximum gateway/RS cache TTL, and is invalidation present?
4. What active state could the **oldest restorable backup/snapshot** reintroduce?
5. Are there a *revocation journal* and restore reconciliation preventing state rollback?
6. How long are approved audits needed?

If tokens are never accepted past `exp` and every reader enforces that rule, online tombstones can stay fairly short. If backup restores still risk reviving old state, **restore guards/journals** or appropriate retention are required rather than deleting tombstones solely to save disk space.

### 8.3. Do not keep the full subject profile as a tombstone

A tombstone does not by default need email, historical IP, user-agent, scopes of every grant, or device risk scores.

~~~json
{
  "token_id": "tok-7f2",
  "issuer_id": "commerce-as",
  "state": "REVOKED",
  "state_version": 9,
  "expires_at": 1893456000
}
~~~

This schema is only an example; issuer/grant data may need tenant-boundary alignment. Multiple events can be **compacted** into one versioned revoked state, while preserving audits and event consistency per contract.

## 9. Introspection caching: even very short retention matters for privacy

RSs often cache positive introspection responses to cut AS load. However, responses can carry `sub`, scope/audience, issuer, timestamps, and bindings: **this cache is also a copy of user-related data**.

### 9.1. Bounding TTL per RFC 7662 and `exp`

RFC 7662 permits caching introspection results while warning data goes stale when tokens are revoked; if the response contains `exp`, **never cache past `exp`**. See [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662#section-4).

An example policy:

\[
TTL_{\text{cache}}=\max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

Where `δ` is a clock/latency safety margin. Example:

~~~text
max_positive_ttl = 20 seconds
time_until_exp  = 9 seconds
safety_margin   = 2 seconds

effective_ttl = max(0, min(20, 9 - 2))
              = 7 seconds
~~~

**The maximum positive TTL is 7 seconds** here, not 20. AS/RS clocks must be synchronized; a 2-second safety margin **cannot compensate** for an RS drifting 30 seconds behind.

If `exp` is absent from the response (optional per RFC), the RS needs an explicit contracted TTL policy or must not cache; **never pick infinite retention** just because `active:true`.

### 9.2. Context-bound cache keys and avoiding token exposure

~~~text
key = (
    trusted_issuer,
    authenticated_rs_caller,
    expected_audience,
    HMAC_SHA256(local_cache_key_secret, raw_access_token)
)
~~~

This is a **design suggestion**, not an RFC-mandated field/algorithm. In particular:

- Never use raw Bearer tokens as **metric labels**, log lines, or debug cache keys.
- Never share cache decisions across different issuers/RS callers/audiences.
- Protect cached metadata with memory/security access controls.
- If the cache stores pseudonymous `sub`, include the cache in the personal-data inventory.
- Cache hits must **never extend TTL on a sliding basis** without a fresh verification.

### 9.3. Purge caches on revocation; never turn timeouts into false

AS returning `active:false` means the token is not verified active. If the AS times out / returns HTTP 5xx, that is an **infrastructure failure**, not an `active:false` response.

~~~text
on_introspection_timeout():
    if valid_cached_entry_for_same_context_and_hard_ttl():
        proceed_under_approved_cache_policy()
    else:
        fail_closed_verification_unavailable()
~~~

Never "keep stale metadata for 24 hours to tolerate AS outages." Doing so both **creates unnecessary retention** and can **keep accepting revoked tokens**.

### 9.4. Positive and negative caches serve different purposes

**Positive caches** hold verified token metadata and may include subject/scope. **Negative caches** typically only store a brief *inactive* marker to reduce load without leaking internal info. Negative caching must consider newly minted tokens not yet replicated across AS replicas; never cache AS errors as `active:false`.

With push invalidation, guard against races where a `active:true` introspection response generated before revocation reaches the RS **after** the revocation event and gets cached again. Generations/tombstones help prevent stale reinsertion. Privacy cleanup and revocation consistency must be tested together.

## 10. Retention in logs, traces, and security audits

An AS storing Token Store metadata short-term while APM logs entire introspection responses can cause **user IDs and scopes to persist far longer** in another system.

### 10.1. Never log raw credentials

Data that must avoid raw logging:

- `Authorization: Bearer <access_token>`.
- `Authorization: Basic <rs-credential>` at introspection.
- Form fields `token`, `refresh_token`, `client_secret`, authorization `code`.
- DPoP proof JWTs and private keys.
- Cookies/session identifiers and full URLs carrying tokens in queries/paths.

The difference between opaque tokens and JWTs **does not change this principle**. Leaked opaque tokens can still be replayed; JWS JWTs also expose payload claims.

### 10.2. Log outcomes and timing instead of profiles

Example:

~~~json
{
  "event": "oauth.introspection.completed",
  "issuer_id": "commerce-as",
  "resource_server": "orders-api",
  "result": "inactive",
  "duration_ms": 18,
  "request_id": "req-55",
  "status_code": 200
}
~~~

There is no need to log `sub`, `aud`, full scopes, email, or raw tokens to tell whether introspection is failing. If specialized audits require a principal ID, use a **separate authorized pipeline** instead of turning every access log into a user-identity store.

### 10.3. Audit retention is not cache retention

An organization might choose:

- RS caches `active:true` for a few seconds.
- Access logs keep request IDs and routes for a few days.
- Security audit records remain longer for investigations per purpose/applicable laws.

This **can be reasonable** if data is collected for a valid purpose with restricted access. Conversely, do not retain entire introspection payloads inside security audits just because "audits are long-term."

### 10.4. Traces and analytics are also copies of metadata

OpenTelemetry/APM can capture `url.full`, request/response headers, exception attributes, or user/device IDs depending on config. Audit **source instrumentation, collectors, exporters, backends, dashboards, and exports**. Masking only in the UI does not mean the data is absent from underlying storage.

Long-retention telemetry should prefer **counts/aggregates** by API/status/region over event-level identities once individual investigation needs pass.

## 11. Backups, replicas, and disaster recovery: where is data deleted?

Deleting a row from the Token Store **does not mean every copy vanished**:

~~~text
Online AS primary     -> cleanup row
Read replica          -> chờ replication
Cache Redis           -> có thể giữ bản sao tới TTL
Snapshot mỗi ngày     -> chứa row ở thời điểm tạo
Object storage backup -> có lifecycle riêng
Disaster recovery     -> có thể restore snapshot cũ
Audit export          -> có record sự kiện riêng
~~~

### 11.1. Delete from primary first or backups first?

Typical systems delete/revoke access on the **online primary** first, propagate via replication, and govern backups via approved retention lifecycles. However, plan for **the possibility of old records returning after a restore**.

If a backup was taken before a token was revoked and a restore replaces the Token Store without replaying a revocation journal, old tokens can reappear as `active:true`.

Safeguards:

1. Maintain a secure, durable **monotonic revocation state or journal** per runbook.
2. Upon restore, **reconcile** all revoked/expired states before serving introspection.
3. Never place a newly restored AS replica into a load balancer before verifying state.
4. Test revoked tokens across both single-region and multi-region setups.
5. Tie backup retention to restore capability and token TTLs; never retain snapshots indefinitely without purpose.

### 11.2. Do not mix backup retention with legal holds

**DR backups** serve recovery; **legal holds** or retention mandates serve different purposes. Govern them separately:

- Backups must have expiration dates, encryption, restore permissions, and recovery testing.
- Legal holds, if any, must be properly authorized, **narrowly scoped**, justified, and have review dates; never block all expired data from deletion automatically.
- Never "keep the entire Token Store forever" out of fear of some hypothetical future incident.
- When a legal hold ends and no retention basis remains, data returns to normal deletion lifecycles.

### 11.3. Crypto-erasure and encryption keys

In some architectures, **destroying decryption keys** renders ciphertexts stored in snapshots practically unreadable (*crypto-erasure*). This is a design capability, not automatic proof of deletion:

- Do copies of keys remain in KMS, backups, host memory, or recovery vaults?
- Does a shared key encrypt data for **many different subjects**?
- Are there plaintext copies in logs/search indexes/exports?
- Do applicable regulations accept that method in the specific context?

**Never promise individual erasure by destroying a whole-Token-Store key** while that key is still needed for other valid tokens.

### 11.4. Snapshot TTL is not the TTL of data inside

A 30-day snapshot can contain a token that expired after 10 minutes. The snapshot does not make the token **valid** for 30 days; yet it still contains subject metadata for 30 days unless addressed appropriately.

Therefore measure **data presence duration** in backups rather than equating it with token usability as a credential.

## 12. Privacy, data deletion requests, and retention obligations

Across many data protection regulations, core principles include **clear purpose, data minimization, and storage limitation**. For example, the EU GDPR in **Articles 5(1)(c) and 5(1)(e)** sets data minimization and storage limitation principles where GDPR applies.

**There is no universal mandatory number of days to retain OAuth metadata across all countries and businesses.** Determine the rules applicable to your sector, jurisdiction, processing basis, contractual duties, and specific security needs; citing GDPR as an example **does not imply every system is subject to GDPR**.

### 12.1. Which metadata can be personal data?

Depending on context:

- `sub`/user ID linked to a user.
- IP addresses, device identifiers, or session/correlation IDs.
- `client_id` when it reveals a person's relationship with an application.
- Scopes, audiences, and access timestamps revealing behavior.
- Token ID/HMAC fingerprints if linkable to a user via lookup tables.
- Revocation events, compromise reasons, or security incident histories.

Pseudonymization can **reduce direct exposure risk** without automatically exempting data from privacy obligations when re-identifiable.

### 12.2. Deletion or restriction-of-processing requests

A request to "delete account-related data" can affect:

1. **AS online user/grant state** — must tokens be revoked first?
2. **RS caches** — do they hold `sub`-related personal data, and for how much remaining TTL?
3. **Audits/history** — which data must be retained on valid grounds, and which can be deleted/pseudonymized?
4. **Backups/archives** — directly erasable or protected until lifecycle expiry?
5. **Analytics/logs** — were token metadata or user identifiers copied?
6. **Downstream systems** — do other RSs hold AS-distributed copies?

**Not every deletion request means "immediately erase all security audits,"** nor does it mean "audits stay forever." Determine grounds and obligations under applicable rules, minimize retained fields, and document approved decisions.

### 12.3. Never leave tokens active after accounts cease to exist

When deleting/disabling a principal or grant, ensure RSs **stop accepting tokens representing the disabled subject** per policy.

A safe sequence:

~~~text
receive_authorized_deletion_or_deactivation_request()
verify_caller_and_scope_of_requested_action()
revoke_or_disable_affected_grants_and_tokens()
verify_introspection_and_cache_invalidation_policy()
apply_data_deletion_or_pseudonymization_plan_by_dataset()
retain_only_audit_fields_with_valid_purpose_and_retention()
record_completion_without_copying_sensitive_payload()
~~~

This is **business pseudocode**, not a substitute for legal counsel or AS contracts. Determine which tokens are affected by deactivation and propagation windows; never assume deleting a user DB row automatically revokes all access tokens instantly.

### 12.4. User-facing transparency

For services obligated to explain data processing, documentation should distinguish:

- Metadata for authentication/authorization.
- Security logs and audits.
- Retention durations and termination criteria.
- Subprocessors/vendors receiving telemetry if any.
- Scope of deletion and valid exceptions.

Never publish arbitrary retention numbers when real backup/export systems follow different schedules. Policies must **match technical implementation and be verifiable**.

## 13. Cross-region and data boundaries during introspection

Opaque tokens have a benefit: RSs do not need to parse token payloads for info. Yet **every introspection sends the token to the AS** and can generate new metadata at both ends.

### 13.1. Supply the right amount of data to the right region

Example:

~~~text
Region A:
  AS lưu global user ID, grant, device-risk metadata.

Region B:
  Orders RS chỉ cần pseudonymous subject,
  orders.read scope và aud=Orders để kiểm tra ACL.
~~~

A reasonable policy can return a **service-specific subject ID** instead of a global ID and **omit device risk scores** to Orders if the RS does not need them. However:

- The AS must keep reliable mappings and manage mapping lifecycles.
- The RS needs lookups/ACLs capable of operating with only pseudonymous IDs.
- When user/deletion requests arrive, mappings must help locate related copies without exporting full profiles.
- Cross-region transfers, vendor logs, and snapshots must be evaluated under applicable privacy obligations.

### 13.2. Audience is both a permission boundary and a privacy boundary

If a token was issued for Orders, Payments RS should not receive all token metadata merely because it knows the Bearer string. Require:

1. Authenticating RS callers at the introspection endpoint.
2. Authorizing callers by issuer/tenant/resource.
3. Returning metadata needed by the right-audience endpoint.
4. Restricting scopes, subjects, and supplemental fields.
5. Never reusing **Orders' introspection cache** for Payments.

**Never let one RS learn the full list of APIs a user is allowed to access** when it only needs to verify its own permissions.

### 13.3. Cross-border transfers and data residency

A centralized AS and RSs across different regions can transmit metadata/subject IDs across borders. Inventory:

- Which regions host the online Token Store, RS caches, SIEM/traces, and backups.
- Which metadata is returned via introspection to RSs in other countries.
- Log/APM providers or remote support staff with read access.
- Appropriate legal/contractual mechanisms **if** cross-border transfer rules apply.

Do not conclude that *opaque tokens carry no claims* means **no personal data is transferred**: introspection responses can contain `sub`, scopes, and other metadata.

## 14. De-identification techniques: service-specific subjects and data separation

An AS can store an internal global principal ID while returning different identifiers per audience/RS:

~~~text
Global principal: user-42
Orders identifier: orders-pseud-73f
Payments identifier: payments-pseud-18c

Orders RS sees: orders-pseud-73f
Payments RS sees: payments-pseud-18c
~~~

This **reduces RSs' ability to join data via a shared subject identifier**. Yet if both systems hold matching IP/device logs, or one party accesses the mapping table, correlation remains possible.

### 14.1. Deriving identifiers by contract

One technical option:

~~~text
service_subject_id = encode(
    HMAC_SHA256(
        secret_for_pairwise_identifiers,
        "pairwise-sub-v1" || issuer || sector_or_rs_id || global_user_id
    )
)
~~~

This is an **illustrative pattern**. Production requires standardized domain separation, length-prefixed or unambiguous delimiter encoding, key security/rotation, and identity-contract compliance. Never treat this as an RFC 7662 mandate; a system can use protected random-ID mapping tables instead.

### 14.2. Deleting an identifier may require deleting the mapping

Suppose Orders RS stores only `orders-pseud-73f`. When a deletion request arrives for user-42, the AS still needs to resolve the mapping between user-42 and the Orders pseudonym **during the authorized processing phase**.

If the AS deletes the mapping too early, locating related RS caches/audits becomes harder. Keeping mappings forever "just in case" increases privacy risk.

Designs need a **dedicated mapping lifecycle**, serving data-subject workflows and deleting promptly after requests finish and remaining obligations are settled.

### 14.3. HMAC fingerprints are not proof of non-identifiability

A token fingerprint created via HMAC can be a **pseudonymous tracking handle**. If the security audit service holds the key and can trace token↔user, the fingerprint remains linkable. Therefore apply:

- Purpose limitation on fingerprints.
- Access controls separate from general log readers.
- TTL/retention and key rotation.
- Never using fingerprints as tokens to access resources.
- Never sending fingerprints to vendor analytics unless truly necessary.

## 15. Data lifecycle and auditability: how to prove deletion?

A one-off `DELETE FROM tokens WHERE expires_at < now` does not suffice to prove retention compliance:

- Did the query miss any partitions/tables?
- Is there a separately approved legal hold?
- Did the job fail/retry midway?
- Are there records with active tokens whose `expires_at` is malformed or null?
- Did replicas/backups/search indexes receive the change?
- Could snapshot restores reintroduce old records?

### 15.1. State machine for cleanup jobs

~~~mermaid
flowchart TD
    S[Scheduled cleanup] --> E[Identify retention-eligible records]
    E --> V{Check token/grant/tombstone policy}
    V -->|Not eligible| KEEP[Keep until next evaluation]
    V -->|Eligible| Q[Quarantine / soft delete if required]
    Q --> DEL[Delete / compact online state]
    DEL --> REP[Verify replica and cache state]
    REP --> AUD[Record aggregate audit of cleanup]
    AUD --> DR[Restore guard / backup lifecycle verification]
    DR --> DONE[Complete with measured evidence]
~~~

**Soft deletes** do not solve privacy if records remain normally accessible. When using soft deletes for operational safety, enforce physical deletion deadlines or data minimization and read restrictions; never let soft-deleted rows become infinite storage.

### 15.2. Controlled cleanup pseudocode

~~~text
function retention_cleanup(now):
    policy = approved_retention_policy_version()

    for batch in token_store.find_candidates(
            expired_before=now, batch_size=bounded_batch_size):

        for record in batch:
            if record.in_legal_hold_or_authorized_security_retention:
                continue_with_restricted_access_and_review_date()
            if record.grant_still_requires_state:
                preserve_minimum_grant_metadata()
            if replicas_or_restore_can_resurrect_active_state(record):
                retain_minimal_version_or_tombstone_guard()
            else:
                delete_online_token_record_and_unneeded_fields(record)

        commit_batch_idempotently()
        emit_aggregate_cleanup_metrics_without_raw_token()

    verify_replication_and_snapshot_policies()
~~~

**This is pseudocode**. There is no single standard API for AS cleanup; real implementations need transactions, pagination/cursors, rate limiting, leases/concurrency, and proper permissions to avoid overloading the Token Store or deleting ineligible data.

### 15.3. Audits of deletion jobs must not copy deleted data

A safe event:

~~~json
{
  "event": "token_metadata_retention_cleanup",
  "policy_version": "privacy-retention-v3",
  "dataset": "access_token_online_state",
  "deleted_count": 1834,
  "retained_tombstone_count": 19,
  "duration_ms": 420,
  "job_run_id": "cleanup-2026-12-05-01",
  "result": "success"
}
~~~

There is no need to log each raw token, email, or user ID to prove cleanup ran. If proving individual record deletion is required, store a **controlled audit reference** in a separate store with minimal retention, never in broad telemetry.

### 15.4. Verifying the revocation-decision invariant

Restore test:

~~~text
1. Issue opaque token T1, exp ở tương lai.
2. Tạo snapshot Token Store khi T1 active.
3. Revoke T1, xác nhận introspection active=false.
4. Chạy cleanup theo policy, giữ guard/journal cần thiết.
5. Restore snapshot cũ vào môi trường cách ly.
6. Reconcile revocation journal trước khi phục vụ request.
7. Introspect T1 -> active=false.
8. Không được đưa T1 vào đường phục vụ như active.
~~~

If step 7 returns `active:true`, the retention/backup policy is **not yet secure**, even if the online deletion ran cleanly.

## 16. Designing AS metadata storage: separating online state from audit

An illustrative relational schema:

~~~sql
-- Chỉ là lược đồ giáo dục; KHÔNG phải schema OAuth chuẩn.
CREATE TABLE access_token_state (
    token_id          VARCHAR(64) PRIMARY KEY,
    issuer_id         VARCHAR(128) NOT NULL,
    token_lookup_key  VARBINARY(32) NOT NULL UNIQUE,
    subject_ref       VARCHAR(128),
    client_id         VARCHAR(128) NOT NULL,
    grant_id          VARCHAR(128),
    scopes_json       TEXT NOT NULL,
    audiences_json    TEXT NOT NULL,
    issued_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    revoked_at        TIMESTAMP WITH TIME ZONE,
    state_version     BIGINT NOT NULL
);

CREATE TABLE token_revocation_guard (
    token_id          VARCHAR(64) PRIMARY KEY,
    issuer_id         VARCHAR(128) NOT NULL,
    state_version     BIGINT NOT NULL,
    expired_horizon   TIMESTAMP WITH TIME ZONE NOT NULL,
    cleanup_eligible_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE security_audit_event (
    audit_event_id    VARCHAR(64) PRIMARY KEY,
    event_type        VARCHAR(64) NOT NULL,
    occurred_at       TIMESTAMP WITH TIME ZONE NOT NULL,
    actor_ref         VARCHAR(128),
    resource_ref      VARCHAR(128),
    reason_code       VARCHAR(64),
    retention_until   TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

This is a **conceptual schema**, not portable DDL runnable verbatim on every DBMS. For example, `VARBINARY` syntax varies across PostgreSQL/MySQL/SQL Server, and JSON columns/indexes, encryption, and constraints need technology-specific adaptation. Production systems need indexes/partitions, foreign keys, and state-consistent transaction strategies.

**Intentionally separating three purposes:**

- `access_token_state`: serves introspection and currently valid permissions.
- `token_revocation_guard`: prevents stale state rollback/replay with **fewer data fields** and separate retention.
- `security_audit_event`: stores events and deadlines for investigative purposes, containing no raw tokens.

### 16.1. No need to copy email/IP into every row

The Token Store typically needs only a `subject_ref` stable within its permitted scope. Email, profile, and contact details can be managed in a user/profile service with separate permissions and retention.

When an RS needs email for a specific feature, do not add email to **every introspection response** for every API just because one endpoint displays it. Consider an authorized userinfo/profile endpoint or minimal contract-compliant token claims.

### 16.2. Separating versions and retention policies

An organization may store `retention_until` **computed at event creation**, yet when policies change it must check:

- Can the new policy apply retroactively to old records?
- Are there other legal holds/contracts/incident preservation needs?
- Is there a **`policy_version`** to explain the current decision?
- Are there tests when shortening retention to prevent premature deletion?

Never take client-sent `retention_until` as the trigger to delete AS metadata. That policy belongs to **server governance**, not claims freely chosen by OAuth clients.

### 16.3. Safer SQL cleanup via application steps

Example query **selecting candidates only**:

~~~sql
-- PostgreSQL-style example. Chưa được phép xóa ngay khi chỉ đạt điều kiện này.
SELECT token_id, issuer_id, expires_at, state_version
FROM access_token_state
WHERE expires_at < CURRENT_TIMESTAMP
ORDER BY expires_at
LIMIT 500;
~~~

These are merely **expiration-candidate** records, before checking replication guards, grant relations, legal holds, or DR horizons. A direct `DELETE` based on this query is valid **only when** the architecture guarantees the remaining conditions.

### 16.4. Prefer TTL partitioning matching real workloads

At millions of tokens/day, row-by-row deletion can cause locking, massive transaction logs, or slow introspection. Consider:

- Partitioning by expiry windows.
- Batched cleanup with cursors and rate limits.
- Token record compaction after expiration.
- Primary/replica health gates.
- Backup/restore schedules compatible with cleanup.

**Never choose partition drops merely for speed** if they mix active states, still-needed tombstones, or audits with different retention. Partitions must match data lifecycles.

## 17. Spring Security Resource Server: keeping metadata minimal

Spring Boot can configure an OAuth 2.0 Resource Server using opaque introspection:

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

This is basic configuration assuming the AS supports corresponding client authentication. Introspection credentials are **RS → AS** secrets and must live in a secret manager/runtime config, never in repositories or logs.

### 17.1. Checking permissions differs from storing metadata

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

The example requires imports/dependencies matching your Spring Security version. Having the framework run introspection and map scopes to authorities **does not require the application to persist the raw introspection response into databases or logs**.

**Do not confuse:** keeping a principal **in request memory** for authorization checks is one thing; persisting that principal into logs, caches, audits, or analytics is a separate retention decision. If the application adds an introspection cache around the framework, TTL and metadata must be controlled.

### 17.2. Put only needed fields into the authorization context

Pseudocode for a **wrapper introspector**:

~~~text
function privacy_aware_introspector(raw_access_token):
    response = trusted_delegate_introspector.introspect(raw_access_token)
    require response.active is Boolean true
    require trusted_issuer_and_expected_audience_contract(response)
    require authorized_scopes_and_token_time_policy(response)
    require sender_constraint_if_required(response)

    principal = {
        subject_ref_for_this_rs: select_authorized_subject(response),
        authorities: map_only_allowed_scopes(response),
        expiry: verified_token_expiry_or_contract(response),
        issuer: trusted_issuer_identifier(response)
    }

    # Không giữ IP/device score, email, raw token, all_grant_scopes
    # nếu endpoint không cần chúng để quyết định quyền.
    return principal
~~~

This is **pseudocode**, not compilable Java API code. If the AS returns metadata under a caller-bound introspection contract, the RS must still verify matching issuer/audience. **Never drop mandatory security fields** in the name of privacy minimization.

### 17.3. Cache the minimized verification result itself

~~~text
validated = privacy_aware_introspector(token)
ttl = bound_ttl_by_policy_and_exp(validated)
key = HMAC_SHA256(local_secret, issuer + rs_caller + aud + token)

cache.put(
    key,
    validated_minimal_principal,
    hard_ttl=ttl
)
~~~

This is also pseudocode: string concatenation needs unambiguous encoding, trustworthy context binding, replay/lookup-key protection, and hard-expiry enforcement.

Prefer caching **needed principal/authorities**, not caching the entire introspection body if it includes unused email/device/IP. If sender-binding `cnf` metadata is required, it **must be preserved completely** so validators enforce DPoP/mTLS token bindings.

### 17.4. Minimal structured audit example

~~~java
logger.info(
    "authz outcome={} route={} reason={} requestId={}",
    authorizationOutcome, trustedRouteTemplate,
    approvedReasonCode, safeRequestId
);
~~~

Never log `Authentication.getCredentials()`, raw `Authorization` headers, entire `OAuth2AuthenticatedPrincipal` objects, or full attributes maps.

**Security audits needing verified caller identity** can write to a separate pipeline, with strict limits on who reads them and purpose/duration bounds. Never push every principal attribute to APM on every request.

## 18. Trade-offs: longer retention helps investigations, yet enlarges incident blast radius

Retention should not be evaluated solely by storage cost.

### 18.1. Value of keeping longer

- Enables investigating late-discovered token leakage.
- Provides audit/compliance evidence where regulations apply.
- Enables analyzing refresh-token abuse or replay patterns within permitted windows.
- Supports detecting recurring incidents by client/service.

### 18.2. Costs and risks of keeping longer

- More API usage history and principal IDs exposed if SIEM/backups are breached.
- Data from multiple apps can be joined into behavioral profiles.
- Multiple copies complicate privacy requests and retention cleanup.
- Increases IAM, encryption, incident response, data residency, and vendor governance demands.
- Risk of logs holding raw credentials long after credentials expire.

### 18.3. Changing the unit of storage

Instead of keeping 1 million event-level introspection records with detailed `sub` and scopes for 180 days, you can:

1. Keep **necessary event-level audits** for an approved short window.
2. Afterward retain **aggregate metrics** by day/service/outcome.
3. Delete or pseudonymize subject mappings per policy.
4. Keep raw token values out of both datasets.

Aggregation counts as reducing identifiability only if outputs cannot reasonably be traced back to individuals; overly small groups or rare attributes can still identify people.

### 18.4. Never optimize privacy by dropping security controls

Anti-pattern:

~~~text
"Để không lưu metadata người dùng, AS không cần lưu
revoked token state; sau khi người dùng bấm logout,
RS tự chấp nhận token đến exp."
~~~

This is not a good privacy outcome if the threat model demands revocation before expiration. The right path is **retaining minimal metadata sufficient for safe revocation**, deleting only once security/consistency conditions are met.

## 19. Case study: Orders API and Payments API sharing an Authorization Server

### 19.1. Context

System:

- AS `https://auth.example.com` issues opaque access tokens.
- Orders RS with audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- Payments RS with audience `https://api.example.com/payments`, scope `payments.charge`.
- Client `shop-web` uses Authorization Code + PKCE.
- Online Token Store, Redis introspection cache, Security Audit service, and log collector/SIEM.
- Two regions: primary Token Store in Region A and replica in Region B.

The following timelines are **examples for analysis only**:

~~~text
Access token lifetime      = 15 phút
Orders positive cache TTL  = tối đa 15 giây
Payments positive cache    = tắt cho giao dịch nhạy cảm
Audit event-level retention= 30 ngày
Backup retention           = 14 ngày
~~~

Not an OAuth standard or suitable for every company.

### A. AS metadata has a global ID, yet Orders needs only a pseudonym

AS record:

~~~json
{
  "subject_ref": "user-42",
  "client_id": "shop-web",
  "scope": ["orders.read", "payments.charge"],
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/payments"
  ],
  "expires_at": 1893456000
}
~~~

Orders needs only `orders-sub-7`, `orders.read`, `aud=Orders`, and `exp` for verification/ACLs. The AS can use a caller-bound introspection policy to return less metadata without disclosing Payments scopes or the global subject ID.

**Benefit:** even if Orders RS caches/logs leak, account data and Payments privileges are not automatically exposed. **Condition:** Orders must still enforce record-level permissions using the pseudonymous subject.

### B. RS cache holds past token expiry

Orders caches `active:true` for 60 seconds, yet the token has only 8 seconds left until `exp`.

**Wrong:** keeping the entry alive 60 seconds lets the RS accept an expired token.

**Right:** hard TTL capped at `exp-now-margin`, e.g., 6 seconds with a 2-second margin, while protecting cached metadata from logging/exports.

### C. Early revocation and tombstone deleted too soon

Token T1 is active; AS-A revokes and increments version. Cleanup immediately deletes all revoked markers; AS-B still holds the old active version, and replication/restore brings old state back into the AS.

**Consequence:** the token can "resurrect" or the AS replica serves stale active status.

**Solution:** sufficient version/tombstone retention, replication barriers, and restore guards, storing minimal fields and deleting once the token can no longer be accepted.

### D. APM inadvertently retains entire introspection responses

The RS application does not save `sub` to its DB, yet tracing logs:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"]
}
~~~

The APM vendor retains events for 90 days, while Token Store retention is just 20 minutes. **System-wide retention is not 20 minutes.**

**Fix:** strip response bodies from traces; log result category/latency, and govern vendor exports and existing retention.

### E. Account deletion request

A user requests account deletion per service policy. The AS must revoke tokens/grants, identify valid audit retention, purge profile mappings/RS caches once relevant conditions pass, and govern backup lifecycles.

**Never** delete email from the user DB and declare completion while SIEM still holds linkable user IDs or backups hold old profiles unhandled by policy.

### F. Restoring a snapshot containing active T1

After a database outage, the AS restores a snapshot predating T1's revocation. Without replaying the revocation journal, T1 appears active in the Token Store.

**Fix:** isolate restore, apply revoked versions, verify expiration, and only then allow introspection to serve production. Privacy retention and authentication consistency **must be tested together**.

### G. Raising audit retention for incident investigation

The security team wants to keep logs for 365 days to investigate late-breaking incidents. Yet the logs contain IPs, subject IDs, detailed routes, token fingerprints, and even emails.

**Trade-off:** keeping longer can help some investigations, yet raises behavioral linkage and data-exposure risks. Try **shorter event-level retention, longer aggregates, and retaining only specific high-risk events on separate grounds** instead of extending all logs.

### H. Security audit needing proof of a revocation

To prove the AS processed a revocation, the audit can store:

~~~json
{
  "event": "token.revoked",
  "token_id": "tok-7f2",
  "issuer": "commerce-as",
  "occurred_at": "2026-12-05T03:00:00Z",
  "reason_code": "USER_WITHDRAWN_CONSENT"
}
~~~

No need to store raw tokens, full scopes, emails, client IPs, or profiles in this event. Token ID remains a correlator needing access control, not a public identifier.

### 19.2. Takeaways from the case study

**Good retention** is not necessarily the shortest duration for every record; it is **purpose-aligned, data-minimized, justified in duration, verifiable in cleanup, and preserves revocation/DR integrity**.

## 20. Observability: measuring data age without creating extra sensitive data

An approved policy without monitoring can become a "paper-only" policy. Measure both **timely cleanup** and **continued safety of verification systems**.

### 20.1. Suggested metrics

| Illustrative metric | Interpretation | Alert when |
| --- | --- | --- |
| `token_metadata_online_rows` | Online record count by status/issuer | Abnormal growth mismatched with issuance QPS |
| `token_metadata_oldest_expired_age_seconds` | Age of oldest uncleaned expired record | Exceeds retention policy/safety window |
| `token_metadata_cleanup_lag_seconds` | Time from eligibility to deletion | Batches/jobs delayed or failing |
| `token_metadata_cleanup_deleted_count` | Rows deleted by dataset and job | Flat despite candidates present |
| `revocation_guard_retained_count` | Tombstones retained to block resurrection | Spikes or premature deletion before horizon |
| `revocation_restore_violation_count` | Revoked tokens seen active during restore tests | **Any positive value** requires investigation |
| `introspection_response_fields_by_rs` | Field set returned by AS per RS profile | Sensitive field returned outside allowlist |
| `introspection_positive_cache_age_seconds` | Age of cached decisions at RS | Exceeds TTL/`exp` |
| `introspection_cache_invalidation_lag_seconds` | Time from revocation to RS eviction | Misses propagation SLO |
| `audit_retention_overdue_rows` | Audit events past `retention_until` unprocessed | Non-zero beyond grace policy |
| `backup_snapshot_over_retention_count` | Snapshots held past expiration | Orphan backups/exports exist |
| `privacy_erasure_backlog` | Unfinished deletion requests | Grows/misses approved SLA |
| `telemetry_sensitive_field_detected_count` | Canary/secret scanner detects out-of-schema credentials/metadata | Any token leakage |

These names are **application metric suggestions**, not RFC requirements. Never put raw tokens, user emails, `sub`, or fingerprints into Prometheus labels. Limit cardinality and privacy on issuer/client/region labels too.

### 20.2. Cleanup lag differs from "token expired"

Suppose:

~~~text
10:00:00  Token phát hành, exp=10:15:00.
10:15:00  AS bắt đầu coi token inactive.
10:30:00  Cleanup job xóa online row.
~~~

The token is **inactive starting at 10:15** if the AS enforces expiry properly. Online metadata stays an extra 15 minutes until 10:30; that is **cleanup lag / protective retention buffer** needing justification, not an extended token lifetime.

If the RS caches `active:true` until 10:45, that is an **authorization bug**, distinct from the AS holding expired rows. Maintain separate metrics/tests for the two issues.

### 20.3. Measurable example SLOs

~~~text
Online token metadata cleanup:
  99.9% eligible rows processed within 1 hour.

Revocation:
  99.9% affected RS reject revoked tokens
  for new requests within a measured target.

Audit:
  100% records with elapsed retention and no valid hold
  are scheduled for deletion within defined operations window.

Backups:
  No snapshot older than approved backup lifecycle remains
  outside documented exceptions.
~~~

This is an **SLO template**, not a legal threshold or standard specification. A technical SLO does not replace deletion duties under applicable laws; align specific targets with data governance.

### 20.4. Evaluating policy changes

When shortening retention from 90 days to 30 days, do not immediately purge all data via an unreviewed migration. Instead:

1. Inventory datasets/copies and confirm which purposes are no longer needed.
2. Review retention grounds and approved exceptions.
3. Dry-run how many records will be affected.
4. Assess backup/DR and audit/incident dependencies.
5. Roll out cleanup in batches/transactions, with a rollback plan **that never resurrects revoked tokens**.
6. Measure deletion success and check copies/exports.
7. Update privacy notices, runbooks, and monitoring if needed.

**Cleanup rollback** differs from code rollback: never restore lawfully deleted personal data merely because a software release had a bug. Separate restore authority, purpose, and processing limits.

## 21. Metadata retention and privacy test matrix

| Test | Input/condition | Expected result |
| --- | --- | --- |
| Issue opaque access token | AS issues token `T1` | Minimal online state sufficient for verification; raw token unlogged |
| Active token | `now < exp`, valid grant | Introspection active per policy |
| Token reaches `exp` | `now = exp` | AS treats inactive even if row not yet deleted |
| Expired token with row still present | Cleanup job hasn't run | RS still rejects token per expiry |
| Cleanup before `exp` | Job miscomputes cutoff | Active state not deleted out of policy |
| Cleanup right after `exp` | Unsynced replica | Stale state cannot resurrect token |
| Revoked token with future `exp` | `revoked_at` committed | Fresh introspection returns inactive |
| Duplicate revocation | Repeated event | Does not reset `revoked_at`/version |
| Tombstone retention expires | Past safety horizon | Eligible for cleanup per policy |
| Tombstone deleted too early | Replica holds old active version | Test detects resurrection risk |
| Restore pre-revocation snapshot | T1 active in snapshot | Reconciles revocation; T1 stays inactive |
| Token Store replica lag | AS-B holds stale state | Does not promise false consistency; guard/policy active |
| Multi-region caches | RS-A/B have differing TTLs | Never exceeds hard TTL or `exp` |
| Introspection with `exp` | Token near expiry | Cache TTL <= remaining time to exp |
| Introspection without `exp` | RS contract mandates exp | Never caches indefinitely |
| Introspection `active:false` | Unknown/revoked token | Returns only `active:false` per policy, no sub/email leak |
| Unauthenticated introspection caller | Missing RS credentials | AS discloses no metadata |
| RS caller wrong audience | Payments queries Orders token | No permissions/metadata outside policy |
| Per-RS scope filtering | Token has Orders and Payments scopes | Orders sees only needed fields/rights |
| Unneeded global `sub` | Orders requests introspection | Service-specific subject ID if supported by contract |
| RS needs DPoP binding | Token has `cnf.jkt` | Binding preserved for verification, not stripped accidentally |
| RS does not need email | AS record has email | Email omitted from Orders response |
| RS does not need IP | AS has IP fraud signal | IP not added to introspection response |
| Cached metadata holds sub | RS evicts entry | No copy left in debug caches/stale snapshots out of policy |
| Raw token cache key | Cache logs/metrics enabled | Raw credentials never emitted |
| Positive cache extended during outage | AS timeout | Never extended past TTL |
| AS timeout | No valid cache remains | RS fails closed, never treats active=true |
| HMAC lookup secret rotation | Live tokens remain | Lookup capability preserved per plan |
| HMAC pseudonym rotation | Mapping still needed for ACLs | Migration/reauthorization matches contract |
| Audit event has raw token | Logging accidentally serializes request | Canary tests catch; redact at source |
| Audit event has reason only | `TOKEN_REVOKED` | Sufficient for scoped investigation without excess profile |
| Audit past retention | No valid hold | Cleaned up per policy |
| Audit with valid legal hold | Approved exception | Restricted access, reviewed and deleted post-hold |
| Backup past retention | Orphan snapshot | Detected/purged per lifecycle |
| Backup holds old token | Snapshot still holds T1 | Protected storage; restore grants no access |
| Tracing logs full response | OTel/APM contains `sub`/scope | Filter/drop fields; inspect real sinks |
| Client secret logged | AS token endpoint debug | Zero credentials in logs |
| User deletion request | Active principal/grants | Revoke/disable properly scoped before cleanup |
| User deletion and audit retention | Approved retention | Retain minimum valid fields, not full profiles by default |
| Cross-region introspection | AS A → RS B | Minimal needed data complying with applicable regional policies |
| SDK test with synthetic token | Canary in query/header/body | Token absent from logs/APM |
| Retention policy updated | Shortened timeline | Dry-run, review, apply, and verify copies |
| Cleanup query race | Concurrent token refresh/revoke | Transactions/locks/versions prevent bad deletions |
| Cleanup job crashes mid-batch | Next retry | Idempotent, no wrong deletions or raw token logging |
| Multiple grants for one subject | Delete one token | Other valid grants untouched |
| Profile service deletes user | Token Store/grants retain records | Consistent authorization/erasure workflow |
| Pseudonym used across 2 RSs | Pairwise IDs | No global subject ID emitted outside contract |
| Analytics aggregated post-retention | Event-level IDs gone | No off-policy re-identifiability |
| Cleanup metrics per user ID | `sub` label | Prevent metric cardinality/privacy leaks |

**Testing priorities:** introspection responses disclose no out-of-audience metadata; caches never exceed `exp`; tokens never resurrect from replicas/backups; expired audits are purged; and personal data is not endlessly replicated across logs/analytics.

### 21.1. Timeline-based testing

~~~text
Given T1:
    issued_at=10:00
    expires_at=10:15
    cleanup_eligible_at=10:30

At 10:14:59:
    token may be active if all other policy checks pass

At 10:15:00:
    introspection active=false, regardless of row presence

At 10:20:00:
    expired row can remain temporarily under documented retention
    but must not authorize API access

At 10:30:01:
    cleanup candidate is eligible, subject to
    replica/restore/hold guards
~~~

Never alter production system clocks to run tests; inject a mock Clock/fixed time in AS logic and use isolated staging environments for integration/restore tests.

### 21.2. Testing that metadata is gone from unneeded places

Do not test only the primary database. A thorough test can:

~~~text
1. Create synthetic user + token in staging.
2. Exercise token issuance/introspection/revocation.
3. Wait for safe test retention/cleanup boundaries.
4. Inspect assigned staging AS store, RS cache, gateway,
   traces, SIEM, analytics exports and test backups.
5. Assert each dataset contains only allowed fields
   and only for its approved retention interval.
6. Restore a test snapshot and confirm revoked token
   cannot become active again.
7. Record anonymized/pass-fail evidence.
~~~

When lacking read access to a vendor sink, explicitly document the **verification gap**; never treat "not visible on the dashboard" as proof that storage lacks it.

## 22. Production checklist for metadata retention

### 22.1. Classification and purpose

1. **Inventory:** Is there a list of all copies of token state, introspection responses, audits/logs/caches/backups?
2. **Data classification:** Are raw tokens treated as credentials; do subject/scope/aud/device/IP have privacy classifications?
3. **Purpose limitation:** Does every dataset/field have a clear purpose, owner, and retention rule?
4. **Data minimization:** Does the AS avoid storing metadata "just in case"?
5. **Opaque/JWT:** Do you avoid relying on opaque format to assume metadata/logging are safe?
6. **Pseudonymization:** Is it understood that pseudonymous IDs/HMAC fingerprints remain linkable?
7. **Pairwise IDs:** If needed, does the AS scope subject identifiers per RS and protect mappings?

### 22.2. Authorization Server, Resource Server, and introspection

8. **Token lifecycle:** Do online records carry semantically accurate `issued_at/expires_at/revoked_at` with proper timezones?
9. **Grant lifecycle:** Is refresh/grant/family retention separated from access token lifetime?
10. **RFC 7662:** Are RS callers authenticated, receiving only needed metadata, with `active:false` leaking no excess claims?
11. **Issuer/audience:** Even with minimized metadata, can RSs still verify issuer, audience, scope, and ACLs?
12. **Sender binding:** For DPoP/mTLS-bound tokens, do RSs still receive trusted `cnf` to verify?
13. **Caching:** Are hard TTLs capped by `exp` and never extended indefinitely during AS outages?
14. **Cache privacy:** Are cache keys free of loggable raw tokens, and cache values free of unneeded full profiles?
15. **No cross-caller reuse:** Are introspection results isolated from wrong tenants/RSs/audiences?
16. **Fail closed:** Are AS timeouts/invalid metadata never interpreted as active tokens?

### 22.3. Revocation, cleanup, and DR

17. **Revocation:** Do revoked tokens stay inactive across cleanup, replication, and restores?
18. **Tombstones:** Do tombstones store only minimal revoked ID/version for the safety horizon without excess profiles?
19. **Cleanup jobs:** Are there idempotent batches, transactions/safety guards, and metrics?
20. **Policy changes:** Are dry-runs and legal-hold/DR reviews performed when shortening retention?
21. **Backup lifecycle:** Are snapshot schedules, encryption, restore guards, and data-copy inventories in place?
22. **Data subject workflows:** Do deletion/restriction requests propagate to AS, RS, SIEM, vendors, and backups per policy?
23. **Legal review:** Were applicable regulations/bases checked rather than treating example retention numbers as law?
24. **Restore testing:** Are pre-revocation snapshots tested to prove T1 stays inactive after restore?

### 22.4. Observability and verification

25. **Logs:** Do logs exclude raw Authorization headers, introspection bodies, and token/refresh/client secrets?
26. **APM:** Are header/query/body/exception attributes filtered at ingestion rather than merely hidden in UI?
27. **Audit:** Do audits store only needed verified IDs/events/reasons with separate access rights and retention?
28. **Analytics:** Is data aggregated once event-level user metadata is no longer needed?
29. **Metrics:** Are user IDs, raw tokens, and fingerprints excluded from general labels?
30. **Cleanup evidence:** Are expired row ages, overdue records, job errors, and backup policy exceptions reported?
31. **Canary tests:** Are all log sinks/caches checked after issuing synthetic canary tokens?
32. **Access governance:** Is it controlled who can read the Token Store, audits, snapshots, exports, and mappings?
33. **Incidents:** Is there a runbook for metadata leaks covering token revocation, log access restriction, and copy investigation?
34. **Ownership:** Are clear owners assigned for policy versions, retention exceptions, reviews, and timely deletion?

## 23. Conclusion

**Metadata retention** for opaque access tokens is designing a verifiable **secure data lifecycle**, not merely adding a TTL to a database.

A balanced design requires:

- The AS keeps **minimal metadata sufficient to verify** tokens, grants, and revocations; raw credentials are never logged.
- Introspection returns **only fields the RS caller needs and is allowed to know**, separating subject identities per service where appropriate.
- The RS holds introspection results under **short hard TTLs not exceeding `exp`**, never sharing caches across wrong issuers/audiences.
- Tombstones/versions and DR guards persist **long enough to block resurrected revoked tokens**, without retaining full user profiles.
- Logs, audits, analytics, backups, and exports have **distinct purposes, access controls, retention, and cleanup** that are regularly tested.
- All retention/deletion decisions rest on **threat models, purposes, and applicable obligations**, avoiding confusing token lifetimes with data retention or applying one default day count to every system.

**Final principle:** retain only **the right data, for the right authorized party, for the right purpose, for the right time**, while ensuring data reduction **never breaks authorization, revocation, or restore correctness**.

## Standards and references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token issuance, grants, access/refresh tokens, and token response handling.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer tokens, credential exposure risks, and token transport.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` field, metadata, caller filtering, caching/`exp`, and Section 5 on privacy.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and token/grant relationships.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, refresh-token rotation, sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs and key binding.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims for comparison with opaque tokens.
- [EU GDPR — Regulation (EU) 2016/679, Article 5](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/): data minimization and storage limitation principles **when GDPR applies**; sets no specific OAuth retention period.
- [OWASP Cheat Sheet Series — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging, avoiding credentials and log injection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection integration.
