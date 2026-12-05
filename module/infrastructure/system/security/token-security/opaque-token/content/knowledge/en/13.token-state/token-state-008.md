# Source of Truth for Token State

In the **Token state** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson clarifies the **source of truth for token state** when an OAuth 2.0 system uses **opaque access tokens**. The goal is to understand where authority resides to conclude whether a token remains valid, which data affects that conclusion, why caches/replicas can reflect stale state, and how the Authorization Server (AS) and Resource Server (RS) coordinate via **introspection** to enforce **scope, audience, expiration, revocation, and fault tolerance**.

Opaque tokens are typically unpredictable values without claims for the RS to read directly. Therefore, accepting a token is not merely string matching; it is **a decision based on authoritative state**. Misdesigning the source of truth can cause two serious errors: **newly issued tokens rejected because records have not synced**, or **revoked tokens accepted for too long because the system reads stale copies**.

After this lesson, you will be able to:

- Distinguish **authoritative state**, **introspection result**, **read replica**, and **cache**.
- List factors that make an access token active/inactive, beyond just a `revoked` column.
- Design token issuance, verification, and revocation flows with appropriate consistency.
- Quantify stale-state windows when the RS caches introspection or the AS reads replicas.
- Choose fail-closed behavior when the system cannot verify a token.
- Design testing, auditing, and operational metrics for multi-instance/multi-region systems.

## 1. What does "source of truth for token state" mean?

In a distributed system, the **source of truth** is the set of data and rules the system designates as **authoritative** when deciding token state. It answers the question:

> At verification time, what does the system rely on to know that the token was validly issued, has not expired, has not been revoked, and is still permitted for use in the context under evaluation?

For opaque access tokens, the source of truth typically belongs to the **Authorization Server and the data/policy stores managed by the AS**. The RS is **not** the issuance source or the place that independently decides whether a token was genuinely issued by the AS; the RS receives verification evidence from the AS and then applies its own API policies.

The source of truth is **not synonymous** with:

- **A static `active=true` column in a database.** State can be computed from time, revocation, grants, clients, and policies.
- **A single database machine.** There may be primaries, quorums, transaction logs, or other distributed storage systems as long as all fulfill the consistency contract together.
- **An introspection response cached at the RS.** A cache is a point-in-time decision snapshot; it can become stale after the token is revoked.
- **Self-asserted data in the client's HTTP request.** An `X-User-ID` header or opaque token value does not prove permission on its own.
- **Business permission tables at the RS.** That data is the source of truth for *resource permissions*, not proof that an AS-issued access token remains active.

### Brief example

The AS issues token `T` to Inventory Worker at 09:00, expiring at 09:15, with scope `reports:read` and audience `reports-api`. At 09:05, an administrator revokes `T`.

- **Authoritative token store/grant state** must reflect the revocation decision.
- **AS introspection** must determine `T` is inactive according to applied state and policy.
- **RS introspection cache** may still hold the pre-09:05 `active:true` result for a designed TTL window.
- **Permission to read each report** is still checked separately by the RS, even before the token is revoked.

An `active:true` result in cache **is not an immutable state** of the token.

## 2. Whose responsibility is the source of truth?

The table below separates decision authority:

| Component | Authoritative information | Should not do on its own |
| --- | --- | --- |
| **Authorization Server (AS)** | Issues tokens; determines token/grant state, client, scope, audience, and verification policies | Treat every database error as an active token |
| **Token/grant store** | Stores token references, timestamps, revocation state, grant/client/subject links | Replace all AS policy logic by itself |
| **Identity/consent/policy store** | Subject state, delegation rights, consent, and conditions applied by AS | Assume every change in those stores revokes tokens without rules |
| **Introspection endpoint** | Provides authoritative AS results to authenticated callers per RFC 7662 | Return `active:true` when state cannot be checked |
| **Resource Server (RS)** | Audience policy, endpoint scopes, API object/tenant access permissions | Decode opaque tokens itself to infer validity |
| **RS introspection cache** | Temporarily stores received verification evidence per TTL | Claim to be the permanent source of truth of the AS |
| **AS replica/read cache** | Copy serving fast queries | Guarantee instant revocation when data is out of sync |

### Distinguishing two mandatory decisions

**Decision A — Is the token still active?**

The AS evaluates the token/grant and related policies, then provides `active` via introspection. This is the **token validation** part.

**Decision B — Is the specific request permitted?**

The RS checks which API the token is for, required scopes, and whether the subject/client has permission for the requested order/report/tenant. This is the **resource authorization** part.

Only when **both** pass may the API be processed. An active token with scope `orders:read` still cannot be used to read someone else's order if the RS does not allow it.

## 3. State layers in an opaque token architecture

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Bearer opaque token"| RS["Resource Server"]
    RS -->|"Introspection khi không có cache hợp lệ"| IE["AS Introspection API"]
    IE --> VE["Đánh giá hiệu lực token"]
    VE --> TS[("Token state có thẩm quyền")]
    VE --> GS[("Grant / consent / client policy")]
    VE --> T["Đồng hồ và quy tắc expires/nbf"]
    IE -->|"active, aud, scope, exp ... "| RS
    RS --> RC[("Introspection cache có TTL")]
    RS --> RP[("Dữ liệu và quyền tài nguyên của RS")]
    TS -.-> REP[("Replica / materialized view")]
    REP -.-> VE
```

The diagram uses dashed lines for replicas to emphasize: **the AS may use replicas to serve queries, but must know their consistency level and latency bounds**.

At least four information layers should be separated:

1. **Base token state:** issued token, issuance time, expiration time, revocation marker, linked metadata.
2. **Related state:** grant/consent, client, subject, policy, and token-binding keys/certificates if any.
3. **Current introspection decision:** AS combines state and time to return `active:true` or `active:false` with permitted metadata.
4. **Decision copy:** RS caches the result for a bounded window, then must re-query.

"Having a source of truth" does not require all data to reside in one table. In real systems, **state aggregation rules** are a vital part of the contract, while data stores can be organized across multiple services.

## 4. Which factors determine token state?

A **conceptual** way to model this, not a mandatory standard formula:

```text
active(token, now, caller_context) =
    token_exists(token)
    AND issuance_was_valid(token)
    AND not_before_is_satisfied(token, now)
    AND not_expired(token, now)
    AND not_revoked(token)
    AND grant_client_subject_policy_allows(token)
    AND introspection_caller_is_allowed_for_token(caller_context)
```

In practice RFC 7662 lets the AS determine `active` per state and caller permissions, and the conditions above depend on the **AS contract**. For instance, a system may omit `not_before` or not automatically revoke old access tokens when a client secret rotates.

| Factor | Data/source | Point to remember |
| --- | --- | --- |
| Token exists and validly issued | Token store or AS verification mechanism | Syntactically valid random string does not mean issued |
| `issued_at` | Issuance metadata | Useful for audit/TTL; does not prove currently active |
| `not_before` or `nbf` if present | Token/policy metadata | Not active before the allowed timestamp |
| `expires_at` / `exp` | Token metadata and trusted clock | Expiration does not depend on whether record was purged from DB |
| Token revocation | `revoked_at` marker/version/tombstone | Must invalidate within revocation policy scope and timing |
| Grant/consent | Grant or consent store | May affect old tokens if AS is designed to re-check |
| Client state | Client registry/policy | Locked client can block new issuance; whether old tokens become inactive is a separate policy |
| User/subject state | Identity/policy | Account lock can invalidate tokens if AS profile specifies |
| Scope/audience | Issuance metadata and policy | RS must still verify fit for API and operation |
| Introspection caller | RS credentials and permissions | AS may withhold state/metadata from unauthorized callers |

### Avoid misinterpreting a single `status` field

Some systems store:

```yaml
token_record:
  revoked: false
  expires_at: "2030-01-01T09:15:00Z"
  scope: ["reports:read"]
  audience: ["reports-api"]
```

If current time is past 09:15, the token **is no longer valid** despite `revoked:false`. Never use a single boolean `revoked` column as the sole check.

Conversely, a token with 10 minutes left before expiration may still be inactive if it has been revoked or its related grant is no longer valid per AS policy.

## 5. How should source-of-truth data be stored?

In a server-state opaque access token model, the AS can generate the secret value using a CSPRNG and store a **one-way lookup key** instead of the raw bearer token.

Example:

```text
raw_token = base64url_no_padding(secure_random(32))   # 256 bit
lookup_id = HMAC_SHA256(token_lookup_secret, raw_token)
```

The token is sent to the client **over TLS**; raw tokens should not be written to access logs, backups, or traces. The HMAC key must be kept secret with a rotation plan. This is an **architectural choice**, not a mandatory requirement of RFC 6749/7662.

### An illustrative schema

```sql
CREATE TABLE access_tokens (
    token_lookup_id BYTEA PRIMARY KEY,
    issuer_id       TEXT NOT NULL,
    client_id       TEXT NOT NULL,
    subject_id      TEXT,
    grant_id        TEXT,
    scope           TEXT[] NOT NULL,
    audience        TEXT[] NOT NULL,
    issued_at       TIMESTAMPTZ NOT NULL,
    not_before      TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    state_version   BIGINT NOT NULL DEFAULT 1
);

CREATE INDEX access_tokens_expiry_idx
    ON access_tokens (expires_at);

CREATE INDEX access_tokens_grant_idx
    ON access_tokens (grant_id);
```

This is only a **pedagogical data model**; a real AS may use a key-value store, different tables, transaction logs, or grant-based state storage. The `state_version` field can aid concurrent updates and invalidation, though it is not a standard OAuth field.

To make accurate decisions, bind tokens with:

- **Issuer**: which issuing domain has authority to confirm the token.
- **Client** and subject/service principal per grant type.
- **Actually granted scope/audience**, not merely client-requested scope.
- **Expiration and not-before timestamps** when applicable.
- **Grant/consent link** if policy requires cascading revocation.
- **Verifiably recorded revocation state**.
- **Binding metadata** if using sender-constrained tokens per mTLS/DPoP.

### Not everything needs to be stored in the token record

`client_disabled` info may live in the client registry, while `consent_revoked` may live in the grant store. The AS must explicitly define:

1. Which sources have authority for each type of state?
2. At introspection time, must those sources be consulted?
3. If one source is unreachable, are there still sufficient grounds to return `active:true`?
4. Which consistency level is guaranteed when multiple states change concurrently?

**The source of truth consists of data and decision algorithms**, not just the location of a database row.

## 6. State model and key transitions

```mermaid
stateDiagram-v2
    [*] --> Requested: Client xin token
    Requested --> Denied: Grant/client/policy không hợp lệ
    Requested --> Active: AS xác minh và cấp thành công
    Active --> Expired: Đến expires_at
    Active --> Revoked: Thu hồi sớm
    Active --> InactiveByPolicy: Grant/client/subject policy không còn cho phép
    Denied --> [*]
    Expired --> [*]
    Revoked --> [*]
    InactiveByPolicy --> [*]
```

The diagram describes **logical states**, without requiring all those values in a database column. `Expired` can be calculated from the clock instead of running periodic updates; `InactiveByPolicy` can come from grant store or policy engine data.

### Three security invariants to maintain

**Invariant 1 — Not active before valid issuance.** A token string must not be considered valid if the AS has not completed the authorization decision and state needed by the introspection mechanism.

**Invariant 2 — Not active past expiration or effective revocation decision per contract.** Expired tokens must not "resurrect" merely because DB cleanup has not run. Revocation must be treated as an irreversible transition for **the same access token identifier**.

**Invariant 3 — Never use stale data infinitely.** Caches, replicas, or an AS instance must not retain active results indefinitely if the authoritative source has changed.

When access must be granted again, the AS should **issue a new token under a valid grant**. Never reactivate the same revoked token simply by resetting `revoked_at` to null.

## 7. From issuance to introspectability: read-after-write consistency

One of the earliest operational bugs appears right when **a token has just been issued**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as AS Token Endpoint
    participant DB as Token Store có thẩm quyền
    participant R as Replica đọc
    participant RS as Resource Server
    participant I as AS Introspection API

    C->>AS: POST /oauth2/token
    AS->>AS: Xác thực grant, client, scope/audience
    AS->>DB: Ghi token + metadata
    DB-->>AS: Commit thành công
    AS-->>C: opaque access token
    DB-->>R: Đồng bộ bất đồng bộ (có thể trễ)
    C->>RS: API request + token vừa nhận
    RS->>I: Introspect token
    I->>R: Đọc từ replica
    alt Replica chưa có bản ghi
        R-->>I: Không tìm thấy
        I-->>RS: active=false (kết quả sai so với trạng thái mới)
    else Replica đã đồng bộ
        R-->>I: Bản ghi và metadata
        I-->>RS: active=true theo điều kiện
    end
```

**Root cause:** the token store committed on the writer, yet the replica serving introspection has not seen the data. The RS can receive `active:false` right after the AS issued the token.

### How to handle it

- Use **read-after-write consistency** or a read source guaranteed to see issued tokens before returning the token response.
- Route introspection to a sufficiently consistent read source within the fresh-token window.
- Have commit/replication acknowledgment mechanisms or design state replication to meet issuance–verification requirements.
- Measure time from **token issuance commit → introspection reading active**, across regions and instances.
- Avoid caching `active:false` for too long when the model has replica lag; negative caching can prolong fresh-token failures.

**Do not solve this by telling the RS to accept any syntactically valid new token.** If the AS returns inactive, the RS has no evidence to grant access. Fix consistency on the state/verification side, do not bypass validation.

### Failure after commit yet before client receives response

The AS may commit a token record and then lose connectivity before successfully sending the token response. A token may then exist that the client never received. TTL/cleanup and per-grant retry handling are needed; **never assume a retry will return the old token**. With a single-use authorization code, retrying may require a new authorization flow.

## 8. Introspection is the authoritative state-read interface

**RFC 7662** defines **OAuth 2.0 Token Introspection** for a protected resource/RS to ask the AS about a token.

Illustrative request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-value&token_type_hint=access_token
```

Here:

- `token` is the opaque string the RS received from the client.
- `token_type_hint` is an optional hint, not proof of an active token.
- The RS must authenticate to the introspection endpoint as required by the AS; the Basic header in this request is the **RS's credential with the AS**, distinct from the bearer token sent to the RS.
- The RS calls only the **configured trusted AS/endpoint** over TLS; never take the introspection URL from the client to prevent token leakage and SSRF.

### When the AS confirms the token is active

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "token_type": "Bearer",
  "iat": 1893456000,
  "exp": 1893456900
}
```

**`active` is the mandatory field of RFC 7662**; `iss`, `client_id`, `scope`, `aud`, `iat`, `exp`, and other metadata depend on the AS/RS contract. The two illustrative timestamps are 900 seconds apart.

The response is not a **DB record usable to bypass RS policy**. The RS must also verify:

1. The result comes from a **trusted AS**, within an allowed issuer context.
2. `active=true` and metadata satisfies time conditions if specified by AS/RS.
3. `aud` is Reports API, not Billing API.
4. `scope` contains exact `reports:read` for the called endpoint.
5. Client/principal is allowed to read the requested report or tenant.
6. Sender constraints if the token is mTLS/DPoP-bound per applicable profile.

### When the token is inactive

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` means the **introspection request succeeded**, while the token is **inactive**. The AS typically omits additional token metadata when inactive to avoid becoming an information-probing tool.

**`active:false` is completely different from a verification error.** If the data store is unreachable, AS times out, JSON is malformed, or RS authentication fails, never turn an **unknown state** into `active:true`.

## 9. Current truth and cached snapshots are not the same

The RS usually does not query the AS on every request due to latency and load. It may **cache introspection results**, while recognizing the cache is only a **time-limited copy**.

| Data type | Has original decision authority? | When it changes |
| --- | --- | --- |
| AS token/grant/policy state | Yes, per AS contract | Updated via issuance, revocation, and policy operations |
| AS read replica | May serve as query copy | Updated via replication mechanism, may lag |
| AS in-process cache | Not original decision | Reflects data only at previous read |
| RS introspection cache | No | Reflects response at verification time |
| Log/audit pipeline | No | Used for investigation, does not replace live token state |
| Client `expires_in` cache | No | Helps client know when to request a new token |

### 9.1. A cache hit is not fresh verification

Suppose the RS introspects at 10:00:00 receiving `active:true`, caching for a 20-second TTL. At 10:00:03, the AS revokes the token. A request at 10:00:05 **may** still be accepted by the RS under the old cache if no invalidation occurred.

This is a **stale-state acceptance window**, not that the AS "failed to revoke". The design must define acceptable limits for that risk.

### 9.2. TTL must be bounded by token expiration

An illustrative formula when the AS provides `exp`:

```text
remaining_seconds = exp - trusted_now_seconds - safety_margin_seconds
effective_cache_ttl = max(0, min(configured_ttl, remaining_seconds))
```

If policy TTL is 30 seconds while the token has only 8 seconds left, the cache must not hold `active:true` for 30 seconds.

If the response lacks `exp`, the RS needs a tight TTL based on the AS contract; **do not infer the token has no expiration**. Cache keys must bind to issuer, RS/audience, and policy context when appropriate.

### 9.3. Cache keys avoiding token leaks and issuer confusion

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

HMAC is only an **illustrative design**, not an RFC requirement. It avoids placing raw bearer tokens into key names that might appear in Redis monitoring or logs. The `cache_secret` key must be protected, properly synced/rotated, and metadata cached with least-privilege access.

Do not use cached AS A results to validate tokens for AS B, and do not use Orders API's `active:true` as sufficient evidence for Billing API.

### 9.4. Caching `active:false` requires caution

Negative caching can reduce load when many junk tokens are sent, yet newly issued tokens can temporarily receive inactive from an AS replica due to lag. Caching negative results for too long turns transient errors into prolonged outages.

**Do not cache timeouts/HTTP 5xx/malformed responses as valid active or inactive results.** Infrastructure failures and token state conclusions must be classified separately.

## 10. Revoking a token: updating the source of truth and when the RS learns

Under **RFC 7009**, an authorized client can send a request to the revocation endpoint asking the AS to invalidate a token; the AS can also revoke tokens via admin UI, incident response, or its own policies.

Example revocation request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=<form-encoded-token>&token_type_hint=access_token
```

Real requests must **properly form-encode the token**; the example above uses a placeholder. Revocation authority, credentials, and impact on related tokens depend on AS policy.

### Processing sequence

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Client/Admin
    participant AS as Authorization Server
    participant DB as Authoritative State
    participant Rep as Replica
    participant RS as Resource Server

    Admin->>AS: Revocation request / policy event
    AS->>DB: Đánh dấu token revoked, commit
    DB-->>AS: Ghi thành công
    AS-->>Admin: Xác nhận theo hợp đồng API
    DB-->>Rep: Replicate thay đổi (có độ trễ)
    opt Có cơ chế invalidation
        AS-->>RS: Sự kiện xóa introspection cache
    end
    RS->>AS: Introspect sau cache miss/expiry
    AS->>Rep: Đọc trạng thái token
    Rep-->>AS: Trạng thái đã/ chưa cập nhật
    AS-->>RS: active theo trạng thái nhìn thấy
```

If the AS returns `active:true` from a replica **that has not received the revocation record**, revocation effect lags **even when the RS does not cache**. If the RS also caches, the lag window can lengthen further.

### Revocation effectiveness bounds

Actual lag depends on:

- When the revocation transaction commits.
- Replication lag and consistency of read paths serving introspection.
- Cache TTLs at the AS and RS.
- Latency/consequences of lost invalidation events.
- When a new request is actually processed.

Therefore, **do not look solely at RS cache TTL to claim revocation takes full effect in exactly N seconds**. Measure latency **from revocation write until the last time the RS still accepts the token** under realistic load and across deployment regions.

### Is deleting the record enough to revoke?

Deleting a token record can cause lookups not to find the token and return inactive. However, in systems with replicas/caches, old records might still appear after deletion on primary. A **tombstone** or `revoked_at` marker retained long enough can help avoid "resurrection" caused by replication or resyncing old records.

Exact implementation depends on the storage engine. The goal is: **once a token is revoked, all authoritative read sources must converge to inactive; no recovery process may silently turn an old token back to active**.

## 11. Grant, client, and user revocations are not synonymous

An access token may be linked to a grant, refresh token, client, and subject. The following events do not necessarily have identical impacts:

| Event | Commonly desired impact | Must explicitly define |
| --- | --- | --- |
| Revoke **access token** T | T is no longer active | Invalidation and cache TTL of T |
| Revoke **refresh token** R | R can no longer obtain new tokens | Are already-issued access tokens revoked? |
| Revoke **consent/grant** | Prevent delegated authority from continuing | Do unexpired tokens become inactive, and when? |
| Disable **client credential** | Prevent client from authenticating to request new tokens | Are old access tokens revoked separately? |
| Lock **user account** | Restrict access per identity policy | Does AS re-introspect user status? |
| Edit **business scope/role** | Adjust applied permissions | Does AS change active/metadata or does RS check new policy itself? |
| Remove an **issuer** from RS allowlist | Reject tokens from that issuer | Purge or invalidate all caches that previously trusted this issuer |

**Do not assume rotating a client secret, logging out, or revoking a refresh token automatically invalidates all unexpired access tokens.** This must be behavior supported by the AS contract and tested.

For instance, an RS must still check a user's permission on a report in current data, even if the opaque token remains active. Changing permissions on a resource **does not necessarily** cause the AS to return inactive; the RS can deny via object-level policy itself.

## 12. Multiple regions and replicas: choosing consistency by risk

Within one region, the AS can read from primary or replica. In multi-region architectures, data can propagate with higher latency.

### Three reference models

| Model | Advantage | Security/operational risk |
| --- | --- | --- |
| **Strongly consistent primary/quorum reads** | Reduces stale state after issue/revoke | Network latency, region dependency, cost, and lower availability on partition |
| **Asynchronous replica reads** | Low latency, good scaling | New tokens get false inactive; revoked tokens get false active |
| **Read-through cache with TTL + invalidation** | Reduces store load | Stale-state window; lost/delayed invalidation events |

No single strategy suits all systems. Financial transaction APIs or sensitive administrative privileges may require different consistency levels from low-sensitivity read-only statistics APIs.

**What must be written into the contract:** once a revocation decision is confirmed successful by the AS, which read paths are allowed to continue seeing the old record and for how long?

### Do not confuse availability with access permission

When the link to the source of truth is partitioned, a surviving replica may return stale state. If policy requires immediately blocking revoked tokens, RS/AS cannot simultaneously **guarantee continuous access using stale data** and **guarantee instant revocation** in every partition scenario.

Design must choose priority requirements, cache limits, and appropriate denial behaviors, instead of implicitly claiming both zero downtime and zero stale state.

### Versioning and fencing

One design approach can use monotonically increasing state versions:

```text
token_lookup_id = ...
state_version = 7
revoked_at = 2030-01-01T09:05:00Z
```

When receiving change events, cache/replica updaters can reject overwriting `state_version=7` with `state_version=6`. This mechanism helps prevent backward state sync **if implemented properly from the authoritative source**.

However, **having a version does not automatically guarantee strong consistency**: a replica that has not yet seen the new version record can still return old data. It must be combined with read policies, tombstones, message ordering, invalidation, and real-world observability.

## 13. Example safe transaction for revocation

One principle is making the **active → revoked** transition for the same token **monotonic**.

Illustrative SQL example:

```sql
UPDATE access_tokens
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + CASE
        WHEN revoked_at IS NULL THEN 1 ELSE 0
    END
WHERE token_lookup_id = :lookup_id
RETURNING revoked_at, state_version;
```

Meaning:

- If the token is unrevoked, record the timestamp and increment the version.
- If the token is already revoked, do not transition it back to active.
- If no record exists, do not disclose to unauthorized callers whether that token exists. RFC 7009 also has information-protecting response rules for invalid tokens.

This is a **conceptual example**, not a standard RFC procedure or SQL statement suited to every dialect/transaction isolation. In real applications, protect the `token_lookup_id` key, authenticate caller revocation authority, and determine impacts on grants/refresh tokens.

### Cleanup does not alter validity

An expired-token cleanup job may delete or archive old records to save space. A token past `expires_at` **must already be inactive even before cleanup runs**. Never use record existence in the DB as an `active=true` condition.

When purging tombstones/revoked records, consider replication lag, replay, and how long tokens may still appear in caches. Deleting too early can create ambiguity in unsafe sync systems.

## 14. When the source of truth fails: "unknown" is not "active"

A system can observe three kinds of results:

1. **Verification succeeded — active:** AS confirms the token is active and supplies metadata per contract.
2. **Verification succeeded — inactive:** AS confirms the token is inactive, e.g., expired or revoked.
3. **Unable to verify:** AS/store error, timeout, wrong RS introspection credentials, or invalid response.

Result **3** must not be merged into result **1**.

| Failure | Does source of truth suffice to decide? | Safe behavior |
| --- | --- | --- |
| Token absent from authoritative store | Can conclude inactive if query is trusted and appropriately consistent | `active:false` |
| Token expired per trusted clock | Yes | Inactive, without waiting for cleanup |
| Token revoked and state read consistently | Yes | Inactive |
| DB timeout looking up token | No | Do not return `active:true` |
| AS cannot reach mandatory grant/policy store | No | Do not grant access; return appropriate error |
| Read replica known to lag beyond safety requirement | Insufficient guarantee | Read from another source or refuse verification |
| Introspection response HTTP 200 + `active:false` | Negative conclusion obtained | RS denies |
| Introspection response HTTP 5xx/timeout | No fresh conclusion | RS uses valid unexpired cache per policy or returns temporary error |

### How should the RS handle this?

```text
verification = introspect_or_valid_cache(token)

if verification == VERIFIED_INACTIVE:
    return HTTP_401_INVALID_TOKEN

if verification == UNAVAILABLE_OR_MALFORMED:
    return HTTP_503_TEMPORARILY_UNAVAILABLE
    # Không chuyển thành active=true

if verification == VERIFIED_ACTIVE:
    require_trusted_issuer_and_audience()
    require_required_scopes()
    require_resource_and_tenant_authorization()
    return handle_business_request()
```

This is conceptual pseudocode. Error code details depend on the API contract; per **RFC 6750**, RSes typically use `401` for invalid bearer tokens, `403` for insufficient scope, and an appropriate `WWW-Authenticate: Bearer` challenge.

**Fail closed** is the default when valid evidence is missing. Using cache past TTL during an outage can raise availability but alters the risk boundary; it should only be done with an **explicitly designed, approved, and bounded exception**, never as an automatic fallback.

## 15. Combining the source of truth with principal, scope, and audience

Active state is only the first step. The AS can provide metadata:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

The RS must verify:

- Issuer/AS is trusted; never send opaque tokens for introspection to arbitrary client-specified URLs.
- Audience contains Reports API or satisfies the resource contract.
- Scope includes `reports:read` via distinct token matching; never use substrings.
- Workload `inventory-worker-prod` has permission to read the exact tenant/report; never assume machine-to-machine is an end user.
- Token remains within time bounds and unrevoked per fresh evidence/caching policy.
- If sender-constrained tokens apply, the RS must also verify mTLS/DPoP proof per relevant profile.

Even though the AS is the source of truth for token state, **the RS remains the final decision source for permissions on API objects**. Do not confuse "access token is alive" with "allowed to perform every action".

## 16. How does token state differ between opaque tokens and JWTs?

| Perspective | Opaque access token + introspection | Self-contained JWT access token |
| --- | --- | --- |
| Where does RS observe state from? | AS/introspection or TTL cache | JWT signature and claims, optionally with state checks |
| State changes on AS side | Can be reflected on next introspection | Signed claims do not change; may need denylist/external state |
| Needs token store for verification? | Usually has state/lookup at AS, depending on opaque design | Not required for pure signature verification |
| Early revocation | AS can mark inactive, though cache/replicas still add lag | Can use denylist, short TTL, or extra lookup |
| AS outage during RS verification | Can impact on cache misses | RS can usually keep verifying signatures if trusted keys/config remain |
| Scope and audience | AS returns metadata; RS checks | RS reads verified claims; still must check |
| Resource permissions | Determined by RS/policy engine | Determined by RS/policy engine |

**JWT does not mean "entirely stateless system"**, and opaque does **not automatically guarantee instant revocation**. The two models differ in where the RS obtains evidence, network dependencies, and state synchronization approaches.

With JWTs, the RS must verify signature, algorithm, issuer, audience, `exp`, and profile conditions per RFC 9068 when applicable. With opaque tokens, the RS does not decode the string itself to trust claims: it uses introspection per RFC 7662.

## 17. Practical scenario: token just issued, then revoked in a multi-region system

**Context:** Inventory Worker requests an opaque access token to read Reports API. The AS has a writer in region A, a replica in region B, and Reports API in both regions. Token TTL is 15 minutes; RS caches introspection for up to 15 seconds.

### Timeline

1. **09:00:00:** AS region A validates client credentials, scope `reports:read`, audience `reports-api`, generates token `T` via CSPRNG, and commits metadata to the authoritative source.
2. **09:00:01:** Client receives `T` and calls Reports API in region B. If introspection in region B reads an unsynced replica, it may return `active:false` even though the token was issued.
3. **Fix:** System designs appropriate read-after-write/routing so newly issued tokens are verifiable per contract; never skip validation at the RS.
4. **09:03:00:** Once replica syncs, RS introspects `active:true`, `aud=reports-api`, `scope=reports:read`, and caches for 15 seconds.
5. **09:03:03:** Admin detects exposed token and requests revoke. AS writes `revoked_at` in the authoritative source.
6. **09:03:05:** Region B RS may still hold `active:true` cache and accept requests without invalidation; if cache expires while replica has not synced revoke, AS may also return stale state.
7. **After state and caches converge:** introspection returns `active:false`, RS rejects token. System measures time from revoke commit to last accepted request.
8. **When region B AS experiences outage:** RS uses unexpired cache per policy or returns temporary error; never assumes token active due to unreachable authoritative state.

### Four decisions to document

| Architectural question | Choice that must be documented |
| --- | --- |
| When does AS return token success? | After the record is verifiable per consistency contract |
| Where does introspection read state from? | Primary/quorum/replica with defined lag bounds |
| How long until revocation takes effect at RS? | Bound from DB replication + AS cache + RS TTL/invalidation measured |
| What if AS loses connection? | Use unexpired cache or fail closed, no unconditional active fallback |

The lesson is that **a source of truth only matters when every read path and cache respects it within published consistency bounds**.

## 18. Monitoring, auditing, and testing the source of truth

### 18.1. Operational metrics to track

- Count of successfully issued tokens, write errors, and tokens not found immediately after issuance.
- **Read-after-write visibility lag:** time from token commit until each introspection path sees active.
- **Revocation propagation lag:** time from revoke commit until each AS/replica sees inactive.
- **End-to-end revoke enforcement lag:** time from revoke until the last time an RS still accepts the token.
- Cache hit/miss, effective TTL, number of invalidated entries, and negative-cache rate.
- Rates of introspection `active:true`, `active:false`, HTTP 5xx, timeouts, and protocol errors.
- p50/p95/p99 latency of token endpoint, introspection endpoint, and API requests.
- Replica lag, replication errors, quorum/primary failovers, version conflicts.
- Count of RS denials for scope, audience, tenant/object policy; do not mix with inactive errors.

**Do not write raw bearer tokens, refresh tokens, client secrets, or full introspection responses into logs.** Use request IDs, trace IDs, and suitable one-way fingerprints/HMACs for correlation, with access restrictions and retention limits.

### 18.2. Test matrix

| Scenario | Expected result |
| --- | --- |
| Newly issued and successfully committed token | RS/AS can verify per read-after-write contract |
| Token never issued by AS | Introspection `active:false` |
| Token expired, record not yet cleaned up | Introspection inactive |
| Token with future `not_before` | Not accepted before permitted time |
| Token revoked on primary, replica lags | Behavior stays within designed consistency/propagation limits |
| Token revoked then replica replays old record | Does not resurrect token via replication/recovery |
| Token revoked while RS holds active cache | Lag window stays within TTL/invalidation policy |
| Grant revoked | Related tokens handled per cascade policy |
| Refresh token revoked, access token unexpired | Do not assume cascade rules absent from contract |
| Client disabled | Old tokens active/inactive per published policy |
| AS cannot read token store | Does not return `active:true` by guessing |
| Introspection returns HTTP 200 + `active:false` | RS denies token |
| Introspection times out, no unexpired cache | RS fails closed |
| Introspection returns string `active:"true"` | RS rejects mistyped response |
| Active token with Billing API audience | Reports API denies |
| Active token, scope missing `reports:read` | RS denies for insufficient permission |
| Active token, right scope, wrong tenant | RS denies per resource policy |
| Same token sent to AS of another issuer | Do not blindly trust answers from unauthorized source |
| Cache key contains raw token | Violates credential protection requirement |
| Client Credentials Grant without user `sub` | RS uses service principal per contract |
| RS receives revocation events out of order | Does not overwrite newer state with older state |

### 18.3. Testing architecture via fault injection

A practical test:

1. Issue a test token in an environment without sensitive data.
2. Send the token continuously across RS instances to measure when all introspection paths return active.
3. Revoke the token and record the authoritative commit timestamp.
4. Continue controlled API calls, recording the last timestamp still allowed.
5. Repeat under replica lag, flaky networks, lost cache-invalidation events, and AS failovers.
6. Compare results against **designed revocation lag limits and fail-closed behavior**.

Tests should rate-limit frequency to avoid overloading infrastructure, and never save raw tokens into logs or report files.

## 19. Source-of-truth design checklist

- [ ] AS has a definition of **authoritative token state**, including data and applied rules.
- [ ] Token store/grant store/client state have clear owners and read paths consistent with required decisions.
- [ ] New tokens are returned only once state is verifiable; read-after-write has been tested.
- [ ] Expiry and not-before are computed accurately; cleanup does not determine whether a token has expired.
- [ ] Revocation of the same token is a monotonic transition, preventing "resurrection" from replay/replicas.
- [ ] Clear rules exist on how revoking refresh tokens, consent, clients, and users impacts old access tokens.
- [ ] Introspection endpoint uses TLS, authenticates RS, types `active` properly, and discloses metadata only to authorized callers.
- [ ] RS checks issuer, audience, scope, and object/tenant permissions, not only `active=true`.
- [ ] Introspection cache is namespaced by issuer/RS/policy, with TTL capped by token expiry when `exp` is known.
- [ ] Policies exist for negative caching, event invalidation, and measuring stale-state windows.
- [ ] No code path turns timeouts/HTTP 5xx/DB outages into `active:true`.
- [ ] Issuance-to-verification lag and revocation-to-enforcement lag are measured across all regions.
- [ ] Audits/monitoring do not expose raw tokens or client secrets.
- [ ] Tests cover multi-region, out-of-order events, replica lag, and failovers.

## 20. Reinforcement questions

1. Why can a `revoked=false` column not prove an access token is still active by itself?
2. What is the difference between the **token state source of truth** and **RS introspection response caching**?
3. Why can a newly issued token receive `active:false` at the RS in a replica-based architecture?
4. How must the AS respond when it cannot read a mandatory grant store needed to decide whether a token remains valid?
5. Can a token be evaluated as expired before a cleanup job deletes the record? Why?
6. Why does revoking a refresh token not always mean all issued access tokens immediately become inactive?
7. How do a 20-second RS cache and slow AS revocation replication affect enforcement time?
8. Which information fields must be included in cache keys to avoid cross-issuer confusion?
9. With Client Credentials Grant, why can `sub` not be assumed by default to represent a logged-in user?
10. In a multi-tenant API, why is `active:true` plus matching scope insufficient to read every record?

### Takeaways

**The source of truth for opaque access token state** is the set of **authoritative data and policies at the Authorization Server** used to determine whether a token is active. Introspection per **RFC 7662** delivers that result to the Resource Server; **caches, replicas, and logs are only potentially stale views**, not immutable truth.

Secure design must ensure **new tokens are verifiable per issuance contract**, **expired/revoked tokens are never resurrected**, **revocation latency bounds are measured**, and **access is never opened without verification evidence**. After token validation, the RS must still check **issuer, audience, scope, expiration, and actual permissions on the resource**.

### Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, grants, AS, and RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` state and token metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens at Resource Servers and error codes.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by audience/resource.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): AS info and introspection endpoints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): contrasting self-contained token models.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security recommendations and OAuth constraints.
