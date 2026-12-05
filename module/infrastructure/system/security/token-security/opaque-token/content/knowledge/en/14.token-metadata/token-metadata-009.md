# Not-Before Time

> **Chapter:** Token metadata  
> **Lesson:** Not-before time  
> **Context:** OAuth 2.0 using opaque access tokens; the Authorization Server (AS) manages token metadata and state, while the Resource Server (RS) looks up validity via introspection.  
> **Goal:** Understand the meaning and representation of the *not-before* timestamp, design where metadata is stored and issued from, convert accurately to the `nbf` field under RFC 7662, handle optional values, consistency, caching, and risks when component clocks diverge.

## 1. What metadata is Not-before time?

**Not-before time** is the **earliest** point in time at which an access token is permitted to be used. Common field names in storage models are `not_before` or `not_before_at`; when included in an OAuth 2.0 Token Introspection response under [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), it is named **`nbf`**.

Suppose the Authorization Server creates an opaque token for reading reports, with schedule:

```text
Thời điểm phát hành:      2030-01-01 10:00:00 UTC
Thời điểm được phép dùng:  2030-01-01 10:05:00 UTC
Thời điểm hết hạn:        2030-01-01 10:30:00 UTC
```

The corresponding metadata can be stored as follows:

```json
{
  "token_ref": "internal-token-913",
  "client_id": "analytics-client",
  "scope": "reports:read",
  "audience": "https://api.example.com/reports",
  "issued_at": 1893492000,
  "not_before": 1893492300,
  "expires_at": 1893493800,
  "revoked_at": null
}
```

This is an **illustrative internal record**, not a verbatim introspection response. `token_ref` is only an internal ID; the actual bearer token is a separate secret, typically a random string with sufficient entropy linked to the record via a secure lookup key.

At **10:04:59**, the token has already been issued yet is not yet permitted for use. At **10:05:00**, the token **may** begin to be accepted if it has not been revoked and other conditions hold. At **10:30:00**, the token has expired.

**Core point:** not-before defines only the **start boundary**. It does not on its own say whether the token is still active, what scopes it holds, which RS it is meant for, or whether the subject has permissions on a specific object.

## 2. Opaque tokens do not need to contain `nbf` in the string

An **opaque reference access token** is usually an unpredictable secret handle, such as:

```text
Token client nhận:
  access_token = "mQp3T...wE71"       # Chỉ là giá trị minh họa

Authorization Server giữ:
  lookup_key    = HMAC(token)
  not_before_at = 2030-01-01T10:05:00Z
  expires_at    = 2030-01-01T10:30:00Z
  scopes        = ["reports:read"]
  audiences     = ["https://api.example.com/reports"]
```

The Client **must not** slice the token string to infer `nbf`. The Resource Server likewise should not decode random characters looking for time claims. Instead, the AS holds the trusted source of state and can disclose metadata through introspection.

```mermaid
flowchart LR
    C[OAuth Client]
    AS[Authorization Server]
    S[(Token/Grant Metadata Store)]
    RS[Resource Server]
    C -->|Xin access token| AS
    AS -->|Ghi lookup, not_before, exp, scope| S
    AS -->|Opaque token| C
    C -->|Authorization: Bearer token| RS
    RS -->|Authenticated introspection| AS
    AS -->|Tra metadata| S
    AS -->|active và metadata nếu được phép| RS
```

**Opaque** describes how token consumers treat its contents, whereas **not-before** is a time-based authorization property. They are conceptually independent: a JWT can also have an `nbf` claim, and an opaque token may have no dedicated not-before mark.

Do not confuse `nbf` with protecting a bearer token against theft. A token leaked **after reaching `nbf`** can still be replayed unless defended by measures such as short TTL, restricted scope/audience, revocation, or presenter binding (DPoP/mTLS).

## 3. Standardizing the `nbf` mark in RFC 7662

[RFC 7662, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) describes the `nbf` field in an **introspection response**:

| Attribute | Definition |
| --- | --- |
| Field name | `nbf` |
| Requirement level | **OPTIONAL** |
| Data type | **Integer timestamp** |
| Unit | **Seconds** since 1970-01-01 00:00:00 UTC (Unix time) |
| Semantics | The token must not be used before the indicated time |
| Trusted source | AS issuing the token and supplying metadata to authorized callers |

JSON example when the token is active:

```json
{
  "active": true,
  "client_id": "analytics-client",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "nbf": 1893492300,
  "exp": 1893493800
}
```

In this response, `nbf` is a **JSON integer**; not an ISO 8601 string, not a string containing a timestamp, and not milliseconds.

Examples of **wrong types or wrong units**:

```json
{"active": true, "nbf": "1893492300"}
```

```json
{"active": true, "nbf": "2030-01-01T10:05:00Z"}
```

```json
{"active": true, "nbf": 1893492300000}
```

The last example looks like milliseconds; do not assume "the system probably meant to send milliseconds" and silently fix it without a contract. Unit errors are integration errors that must be detected.

**Only the `active` field is required in a response under RFC 7662.** `nbf`, `exp`, `scope`, `aud`, `iss`, and other metadata are optional per standard. If an RS strictly needs `nbf` to enforce policy, that must be a **stricter contract between AS and RS**, not an assumption that the RFC forces every token to carry this mark.

## 4. Relationship among `iat`, `nbf`, and `exp`

Three time metadata fields often appear together, yet signify **three distinct events**:

| Field | Full name | Meaning | Typical time condition |
| --- | --- | --- | --- |
| `iat` | Issued at | When the token was issued by the AS | Info on token age; not start authorization |
| **`nbf`** | Not before | Do not accept token **before** when | `now >= nbf` |
| `exp` | Expiration time | Do not accept token **starting from** when | `now < exp` |

With the 10:00–10:05–10:30 example:

```text
  10:00                 10:05                          10:30
    |---------------------|------------------------------|
   iat                   nbf                            exp
    |   CHƯA ĐƯỢC DÙNG    |   CÓ THỂ DÙNG NẾU ĐỦ QUYỀN   |
                         [bao gồm nbf, loại trừ exp)
```

If a token has both `nbf` and `exp`, the permitted time window is:

```text
nbf <= now < exp
```

That window **includes** the exact second `nbf`, yet **excludes** the exact second `exp`. This rule corresponds to the time semantics of [RFC 7519, Sections 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html), used to explain the corresponding claims.

### Must `iat` and `nbf` be identical?

No. There are at least three scenarios:

1. **Immediately valid token:** AS issues the token at 10:00, sets no separate `nbf` or sets `nbf=10:00`.
2. **Future-valid token:** AS issues the token at 10:00, sets `nbf=10:05`.
3. **System with custom activation policy:** AS may issue a token when a condition is verified, or attach a policy-approved start time; no need to infer it from `iat`.

Do not use `iat` in place of `nbf`. A `now >= iat` check could allow a token to be used earlier than intended.

### Useful data consistency constraint

When both `nbf` and `exp` are present, the AS should verify:

```text
nbf < exp
```

If `nbf >= exp`, the token has no usable window under normal time conditions. This is a **useful data consistency rule for systems**, not to be presented as a mandatory schema for every OAuth implementation.

## 5. Why do systems store not-before time?

Not-before does not appear in every problem. It fits when the **usage start time** differs from the **token creation time**:

| Scenario | Metadata usage | Note |
| --- | --- | --- |
| Preparing read access to a report in advance | Token created beforehand, `nbf` set to the report period start time | Does not grant extra permissions when time arrives; scope/audience stay unchanged |
| Granting scheduled partner access | AS approves token yet locks usage before contract hour | Requires clock synchronization and defining schedule time zone |
| Activating a campaign | Access token for campaign API activates only at launch time | Negative-caching `active: false` can delay first use |
| Infrastructure transition with an effective date | Token issued with explicit activation mark on the new system | Must ensure consistent AS/RS issuer/audience configs |
| Locking actions before a confirmed event | AS or policy requires a time milestone before token use | If condition is not purely time, still verify separate state/events |

Do not use `nbf` as a **task-execution scheduler**: reaching `nbf` does not automatically call APIs, fire webhooks, or grant new scopes. It only participates in deciding **whether the token may be accepted at that time**.

For high-risk operations, a timestamp also does not replace business approval, re-authentication, or object-level permission checks at the RS.

## 6. Who gets to choose the not-before value?

The Authorization Server must control security-significant metadata. Multiple sources may propose a start mark:

- **AS policy:** for instance, a client may access a reporting API only starting on deployment day.
- **Approved grant:** start time of the permission accepted by the resource owner or administrator.
- **Verified business requirement:** for instance, a partner contract with an approved `valid_from`.
- **Client-requested usage schedule:** if the system permits extension parameters, the AS must **validate and bound** the proposal before writing it to the token.

Never let a client self-assert `nbf=0` or `nbf=now` to bypass an AS-decided activation schedule. Similarly, the Resource Server must not trust `X-Token-Not-Before` or a client-side request parameter as an authoritative source.

An illustrative flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant P as Grant/Policy Service
    participant S as Token Metadata Store

    C->>AS: Xin access token theo grant hợp lệ
    AS->>P: Kiểm client/grant và lịch bắt đầu
    P-->>AS: Approved scope, audience, valid_from
    AS->>AS: Quy đổi valid_from thành UTC và giây Unix
    AS->>AS: Kiểm not_before < expires_at
    AS->>AS: Sinh opaque secret đủ entropy
    AS->>S: Ghi token + not_before + expiry (atomic)
    S-->>AS: Commit thành công
    AS-->>C: access_token và response OAuth hợp lệ
```

**Persisting the token before returning the token** is critical for reference tokens. If writing `not_before` fails yet the AS still returns the secret string, the RS may receive an unlookupable token or handle timing wrongly.

## 7. Designing a safe schema to store not-before

Column names and storage technology are not mandated by RFC 7662. A system can choose **Unix integer seconds** or a timezone-aware timestamp type, provided conversion and validity evaluation are consistent.

### Option A: store Unix integer seconds

```text
token_lookup_key:  "hmac-key..."
issued_at:         1893492000
not_before:        1893492300
expires_at:        1893493800
revoked_at:        null
```

The advantage is direct alignment with the `nbf` type in introspection and easy comparison. The downside is needing formatting helpers for audits, strict unit discipline, and susceptibility to bugs if another party sends milliseconds.

### Option B: store timestamps with timezone

PostgreSQL example:

```sql
CREATE TABLE access_tokens (
  token_lookup_key TEXT PRIMARY KEY,
  client_id        TEXT NOT NULL,
  issued_at        TIMESTAMPTZ NOT NULL,
  not_before_at    TIMESTAMPTZ NULL,
  expires_at       TIMESTAMPTZ NOT NULL,
  revoked_at       TIMESTAMPTZ NULL,
  CHECK (expires_at > issued_at),
  CHECK (not_before_at IS NULL OR not_before_at < expires_at)
);
```

The constraints only illustrate **data rules of one product**. The database may include grant, subject, audience, scope, tenant, sender binding, and audit fields. `TIMESTAMPTZ` represents an absolute instant; it does not mean the AS may ignore timezone conversion policy at the API boundary.

When returning introspection, the AS must convert `not_before_at` into **integer Unix seconds**. If timestamps are stored with fractional seconds, establish an explicit rounding policy and normalize precision at issuance so you do not inadvertently **open earlier than the authorized mark**. A simple approach is standardizing all token marks from the start at **one-second** precision.

Example PostgreSQL query converting a normalized timestamp to seconds:

```sql
SELECT
  FLOOR(EXTRACT(EPOCH FROM not_before_at))::BIGINT AS nbf
FROM access_tokens
WHERE token_lookup_key = :lookup_key;
```

If the AS accepts timestamps with fractional seconds and must **avoid early activation**, specify proper rounding instead of defaulting to `FLOOR` everywhere. For example, `10:05:00.900` floored to `10:05:00` opens 0.9 seconds early. Best is validating/canonicalizing input data to the precision the system commits to.

### Do not store datetimes "without a timezone"

A string like `2030-01-01 10:05` **does not specify whether it is 10:05 UTC or 10:05 local time**. If the same value is interpreted in two different regions, the token can become usable hours early or late.

Store an **absolute instant**, and if preserving the user's calendar intent is needed, also store a *timezone identifier* in the business schedule record (e.g., `Asia/Ho_Chi_Minh`) for accurate auditing/conversion. Never use a timezone string in place of a Unix timestamp in the `nbf` response.

## 8. Timezones, DST, and ambiguous instants

Suppose a partner schedule starts at **17:05 on 2030-01-01 Vietnam time (UTC+07:00)**. That is **10:05 UTC** the same day, corresponding to:

```text
Local schedule: 2030-01-01T17:05:00+07:00
UTC instant:    2030-01-01T10:05:00Z
Unix seconds:   1893492300
```

When the AS computes `nbf`, the system should:

1. Accept timestamps with offsets or timezones defined in the contract.
2. Resolve ambiguous or nonexistent local times in regions with **daylight saving time (DST)**.
3. Convert to an approved UTC instant.
4. Normalize to second precision and persist.
5. Return proper **integer Unix seconds** in introspection if `nbf` is disclosed.

Do not use `getHours()`, deployment host timezone, or user browser timezone to decide token validity. An AS deployed in Singapore, Frankfurt, and Vietnam must produce the exact same time outcomes when state sources and clocks are synchronized.

### Do not confuse "start date" with "start timestamp"

If a policy only states "starting 2030-01-01," that is insufficient to compute an accurate `nbf` when customers operate across multiple timezones. Specify whether start is UTC or a specific business timezone, and how that 00:00 mark is calculated.

## 9. Optional metadata: missing, null, and wrong types

In RFC 7662, `nbf` is **OPTIONAL**, meaning the AS may **omit this field from the response**, for example:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

You cannot conclude the response above violates the RFC merely because `nbf` is absent.

Distinguish the following cases:

| Received data | Meaning | Appropriate handling |
| --- | --- | --- |
| Key `nbf` absent | AS did not provide this mark in the response | Per contract: rely on `active`, or fail closed if RS strictly requires it |
| `"nbf": 1893492300` | Properly formatted Unix seconds integer | May check time after authenticating response source |
| `"nbf": null` | Key present yet value is not an integer | Do not treat as "valid absence"; handle as schema/contract error |
| `"nbf": "1893492300"` | String, not integer | Do not auto-coerce to allow |
| `"nbf": 1893492300.5` | Floating-point number, violating RFC 7662 integer type | Reject per contract |
| `"nbf": 1893492300000` | Looks like milliseconds | Do not divide by 1000 by guesswork |
| `"nbf": []` | Wrong JSON type | Do not use for authorization |

**In the database**, `not_before_at = NULL` can be a valid way to represent **"no separate not-before mark"**. **In the introspection response**, if there is no mark, the AS should **omit the `nbf` property entirely**, rather than sending `nbf: null`.

Handling when `nbf` is missing must be agreed upon:

- **AS handles all activation conditions:** RS accepts the absence of `nbf`, while still verifying `active`, other required metadata, and business permissions.
- **RS must verify not-before locally:** AS must commit to supplying `nbf` for that token/endpoint group; if missing, RS must not guess a value.

Never derive `nbf` on your own from `iat`, `exp`, `client_id`, scope names, or opaque token prefixes.

## 10. How does the AS build the introspection response from metadata?

When the RS queries the AS, the AS checks the token, grant/client status, lifetime, usability, and introspection caller permissions. For a token before its `nbf` mark, the AS typically returns **`active: false`**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant TS as Token Metadata Store

    C->>RS: Bearer opaque token trước nbf
    RS->>AS: POST /introspect (RS xác thực)
    AS->>TS: Tra trạng thái và not_before
    TS-->>AS: Tồn tại, nbf ở tương lai
    AS-->>RS: HTTP 200, {"active":false}
    RS-->>C: 401 invalid_token
    Note over C,AS: Đã đến mốc nbf, token chưa bị thu hồi và chưa hết hạn
    C->>RS: Gửi lại token theo luồng được phép
    RS->>AS: POST /introspect
    AS->>TS: Tra trạng thái mới
    TS-->>AS: Đã đạt nbf
    AS-->>RS: active=true, nbf, exp, scope, aud...
    RS->>RS: Kiểm thời gian, audience, scope và ACL
    RS-->>C: Kết quả theo quyền thực tế
```

RFC 7662 defines `active` as a required boolean. It can be `false` because the token does not exist, was revoked, expired, is not yet usable, or the caller is not permitted by the AS to know its status. **The AS should not send detailed metadata about inactive tokens.**

Response when not yet usable:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Response after reaching the mark, if other conditions are valid:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "analytics-client",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "nbf": 1893492300,
  "exp": 1893493800
}
```

**HTTP 200 from introspection does not mean the token is valid.** The RS must read `active` with strict boolean type and apply all protective conditions. If the AS cannot read the token/grant store due to a network error, that is an **infrastructure failure**, not grounds for returning `active: true`.

## 11. AS-side pseudocode: storing and disclosing `nbf`

The following JavaScript example illustrates how the AS normalizes metadata before issuing a reference token. `verifyGrant`, `approvedScopes`, `approvedAudience`, `schedulePolicy`, `tokenStore`, and `hmacLookup` are hypothetical components; a real implementation must handle full client authentication, grant protocol, and endpoint security.

```javascript
import { randomBytes } from "node:crypto";

async function issueOpaqueToken(request, deps) {
  const client = await deps.authenticateClient(request);
  const grant = await deps.verifyGrant(request, client);
  const scopes = await deps.approvedScopes(client, grant, request.scope);
  const audience = await deps.approvedAudience(client, grant, request.resource);

  const now = Math.floor(Date.now() / 1000);
  const expiresAt = now + 1800; // 30 phút, chỉ là ví dụ.
  const plannedStart = await deps.schedulePolicy(client, grant);

  // plannedStart trả null hoặc integer Unix seconds đã được phê duyệt.
  if (plannedStart !== null && !Number.isSafeInteger(plannedStart)) {
    throw new Error("Invalid not-before metadata");
  }
  if (plannedStart !== null && plannedStart >= expiresAt) {
    throw new Error("No usable token interval");
  }

  const rawToken = randomBytes(32).toString("base64url");
  const lookupKey = deps.hmacLookup(rawToken);

  await deps.tokenStore.insertUnique({
    lookupKey,
    clientId: client.id,
    grantId: grant.id,
    subjectId: grant.subjectId ?? null,
    scopes,
    audiences: [audience],
    issuedAt: now,
    notBefore: plannedStart,
    expiresAt,
    revokedAt: null
  });

  // Không tiết lộ secret trước khi trạng thái được lưu thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: expiresAt - now,
    scope: scopes.join(" ")
  };
}
```

**Note:** `expires_in` in the token endpoint response expresses remaining lifetime from response time per the OAuth contract, **not necessarily total usable duration** if `nbf` is in the future. In the example, the token is issued at 10:00, starts usability at 10:05, expires at 10:30: TTL from issuance is 30 minutes yet the maximum usable window is only 25 minutes.

The OAuth token endpoint under RFC 6749 **does not include a standard `nbf` field in the token response**. If the client needs the usage schedule, use an extension contract or a separate authenticated business schedule channel. Do not make clients rely on parsing opaque tokens or guessing marks from `expires_in`.

### Representing metadata in introspection

```javascript
function buildActiveIntrospection(record, issuer) {
  // Chỉ gọi sau khi AS đã xác minh token đang active
  // và caller được phép xem metadata.
  const result = {
    active: true,
    client_id: record.clientId,
    scope: record.scopes.join(" "),
    aud: record.audiences,
    iss: issuer,
    exp: record.expiresAt
  };

  if (record.notBefore !== null) {
    result.nbf = record.notBefore;
  }

  return result;
}
```

**Never** call the active-response builder when the AS already knows the token is revoked, expired, or has not reached `nbf`. For inactive tokens, return `{"active": false}` without attaching `nbf`, `sub`, `client_id`, or sensitive metadata. The illustrative functions also omit token type validation, introspection credentials, RS-scoped data filtering, and sender binding.

## 12. How does the RS interpret not-before metadata?

The RS typically receives an opaque token via:

```http
GET /reports/summary HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Then the RS calls the AS's introspection endpoint with **its own credentials**:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

If `active: false`, the RS rejects; do not use `nbf` to guess that the token might soon become valid. If `active: true` and `nbf` is present, the RS can re-check the timestamp under its policy while also verifying all remaining required metadata.

An example set of conditions:

```text
active === true
AND trusted_issuer
AND expected_audience IN token_audiences
AND (nbf không có OR now >= nbf)
AND now < exp
AND required_scope IN token_scopes
AND subject_or_client_allowed_for_resource
```

This is an implementation model for **an API with a comprehensive metadata contract**; it does not mean RFC 7662 requires every AS to return `aud`, `exp`, `scope`, or `iss` in every response.

### Schema and boundary check snippet

```javascript
function checkTokenStart(introspection, nowSeconds) {
  if (!introspection || introspection.active !== true) {
    return { usable: false, reason: "inactive_token" };
  }

  const hasNbf = Object.prototype.hasOwnProperty.call(introspection, "nbf");

  if (hasNbf && !Number.isSafeInteger(introspection.nbf)) {
    return { usable: false, reason: "invalid_introspection_schema" };
  }

  if (hasNbf && nowSeconds < introspection.nbf) {
    return { usable: false, reason: "not_yet_valid" };
  }

  return { usable: true };
}

const nowSeconds = Math.floor(Date.now() / 1000);
// Trường hợp này chỉ kiểm điều kiện not-before.
// Kiểm issuer, audience, expiry, scope và ACL phải diễn ra riêng.
```

At **exact `now === nbf`**, the not-before check passes. Yet this **does not grant access** if the token is expired, wrong audience, or lacks business permissions.

If AS policy returns `active: false` before `nbf`, the RS must not use clock-skew leeway to **turn `active: false` into `true`**. That is a verification verdict from the AS, not a time claim that can be arbitrarily relaxed.

## 13. Clock skew and time precision

**Clock skew** is drift among AS, RS, gateway, and token store clocks. The `nbf` field is especially sensitive right when a token begins to be usable.

```text
Thời gian thực tế: 10:05:00
AS clock:           10:05:00
RS clock:           10:04:58   (chậm 2 giây)
not_before:         10:05:00
```

The AS may have just returned `active: true`, while the RS checks `now < nbf` and rejects for two more seconds. Conversely, if the RS runs fast and a system lacks `nbf` enforcement at the AS, the RS could accept the token **before** the actual mark.

[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) allows a small leeway when handling JWT `nbf` to compensate for clock skew. With introspection systems, any leeway **if present** must be defined in the AS–RS policy; it is not a default right to open early.

| Policy | `nbf` check condition | Trade-off |
| --- | --- | --- |
| Strict | `now >= nbf` | Never intentionally accepts early; may reject slightly longer if RS lags |
| Leeway `L` seconds | `now + L >= nbf` | Reduces false negatives yet can allow up to `L` seconds early on RS clock |
| Exact activation mark required | AS verifies trusted state and entire system evaluates under consistent model | Requires tight time, infrastructure, and error policy design |

**Preference:** use UTC, synchronize clocks, monitor drift, and choose small leeway per threat model. For "must not open before the hour" privileges, `L=0` or a centralized state-activation mechanism is usually more suitable. Do not use multi-minute leeway to mask clock-sync bugs.

### Second-level precision

In JavaScript, `Date.now()` returns milliseconds:

```javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

// nbf trong RFC 7662 là integer giây.
const nbf = 1893492300;
const correct = nowSeconds >= nbf;

// SAI: milliseconds luôn lớn hơn rất nhiều so với nbf giây.
const wrong = nowMilliseconds >= nbf;
```

If the system stores millisecond-precision timestamps, convert deliberately before computing and disclosing `nbf`. Never compensate by comparing mixed units.

## 14. Caching: how does `nbf` metadata affect freshness?

Introspection can cost a round trip so RSs commonly cache results. With not-before, examine both **caching inactive state** and **caching active state**.

### 14.1. Caching `active: false` before activation

```text
10:04:55  RS introspect token: active=false do chưa tới nbf.
          RS cache inactive 30 giây.
10:05:00  AS có thể xem token active.
10:05:05  RS vẫn dùng cache active=false -> từ chối.
10:05:25  Cache inactive hết TTL; RS hỏi AS và thấy trạng thái mới.
```

This is a **false negative**: the token has reached its start time yet is still rejected at the RS due to stale data. The AS usually **does not return `nbf` in an `active: false` response**, because leaking metadata of inactive tokens creates risk. Therefore, the RS cannot rely on a standard inactive response to compute the exact time to expire its cache.

If the system needs tokens usable right around activation time, consider **not caching inactive** or using a very short TTL, with rate limits to deter token probing and explicit budgeting for introspection cost.

### 14.2. Caching `active: true` after activation

When `active: true` and `nbf` is present, the RS can cache metadata per policy. However, time checks still need to run on **every request**. Never convert a response into an immutable `authorized=true` skipping `exp`, audience, scope, or object permissions.

If the AS fails yet the RS holds an unexpired cache and policy permits using it, it may rely on cached data within committed bounds. Never extend an expired cache merely because the AS is temporarily down.

### 14.3. Caching and revocation

Not-before sets **when usage begins**, whereas revocation can terminate permissions **before expiry**. After the AS revokes a token, an `active: true` cache at the RS can remain valid until TTL expires or a reliable invalidation event arrives.

An expiry-bounded TTL:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Never let TTL exceed `exp`; also factor in the permitted revocation window. If a token has `nbf` in the future yet the AS still returns `active: true`, the RS must **reject** per `nbf` check and monitor the inconsistency rather than exploiting cache to legitimize early usage.

## 15. Can `not_before` of an issued token be modified?

At the database level, metadata can be edited; at the security level, **changing the start time of the same bearer token** alters usage permissions of an already-issued credential. Therefore treat it as an **authorization policy change**, not an arbitrary field update.

Two kinds of edits have different effects:

- **Pushing `nbf` later:** a previously accepted token may become not yet valid under the new policy; RSs caching `active: true` may not see the change yet.
- **Pulling `nbf` earlier:** a previously pending token becomes usable before the originally announced mark. This can break approval requirements or contract schedules.

When strict schedule changes are required, an easier-to-verify design is **revoking the old token and issuing a new token** at the approved mark. If the product must support in-place `not_before` edits:

1. Authenticate/authorize the person or service allowed to make changes.
2. Use transactions/versioning to prevent concurrent update races.
3. Audit before/after values and reason (never log bearer tokens).
4. Invalidate relevant AS/RS caches with bounded latency.
5. Never automatically reactivate a revoked/expired token merely by editing timestamps.

Adjusting `nbf` does not increase scope or audience. If business permissions change, that is a separate decision requiring separate control.

## 16. Multi-region consistency and common failure modes

A distributed system may have AS replicas across multiple regions, read-replicated token stores, and hundreds of RSs. Even if all read the same `nbf`, active decisions can diverge because:

- An AS replica has **clock drift**.
- A token metadata replica has not yet received a `not_before` or revocation update.
- Internal AS or RS caches still hold stale `active`.
- The gateway checked the token, yet the backend enforces a different policy.
- One RS mistakenly uses milliseconds instead of seconds.
- One RS treats `nbf` as optional while another requires the field.

```mermaid
flowchart TB
    POLICY[Approved Not-before Policy]
    STORE[(Token Metadata Source)]
    POLICY --> STORE
    STORE --> AS1[AS Replica A]
    STORE --> AS2[AS Replica B]
    AS1 --> RS1[Orders API / Cache]
    AS2 --> RS2[Reports API / Cache]
    RS1 --> DEC1[Request decision]
    RS2 --> DEC2[Request decision]
```

To prevent RSs from producing surprising results:

- Normalize `nbf` at the data source as integer Unix seconds or UTC instants.
- Use a unified introspection schema/contract.
- Synchronize clocks and monitor drift across nodes.
- Measure replication lag, cache TTL, and propagation time of state updates to RSs.
- Determine required consistency for sensitive APIs; critical operations may require fresher state checks instead of long caches.
- Never mix database/AS errors with a verified `active: false` status; never fail open when evidence is missing.

A commitment that "the token cannot be used **before** 10:05:00 UTC" requires considering **clock sources**, **tolerance margins**, **where policy is enforced**, and **requests already approved before a change**, not just one database column value.

## 17. Common not-before metadata design mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Sending `nbf` as string or milliseconds | RS miscomputes time, may allow early use | Normalize integer seconds, validate schema |
| Taking a timezone-less datetime as `nbf` | AS instances in different regions interpret different instants | Use UTC instants; store business timezone separately if needed |
| Using `iat` instead of `nbf` | Token opens immediately at issuance | Separate issuance metadata and activation mark |
| Using `now > nbf` instead of `now >= nbf` | Wrongly rejects right at the activation second | Check boundaries per standard semantics |
| Comparing `Date.now()` directly against `nbf` | Mixes milliseconds and seconds, may accept early | Convert `Date.now()` to seconds |
| Sending `nbf: null` in introspection | Violates integer type when field is present | Omit `nbf` property if unset |
| Treating missing `nbf` as always an RFC error | Rejects valid tokens needing no separate start mark | Distinguish RFC OPTIONAL from RS-specific contract |
| Trusting not-before fields from unauthenticated client/gateway | Client can adjust when usage is allowed | Use verified metadata from AS |
| AS returning `active: true` before `nbf` mark | Some RSs may accept token early | AS applies time condition when computing active |
| Caching `active: false` too long | Token past start time remains rejected | Short negative cache TTL or no caching |
| Treating `nbf` as a substitute for revocation | Token past `nbf` can still leak or be locked | Check revoked/grant/exp and other policies |
| Editing `not_before` directly without audit/invalidation | AS/RS disagree on validity window | Transactions, versioning, auditing, invalidation, or reissue |

Every mistake should be tested with real requests across AS–RS, not merely local time-comparison unit functions.

## 18. Practical scenario: partner reading scheduled reports

Suppose a provider opens report access to a partner:

```text
Issuer:              https://auth.example.com
Resource audience:   https://api.example.com/reports
Client:              partner-analytics
Scope:               reports:read
Cấp token:           2030-01-01 10:00 UTC
Bắt đầu sử dụng:     2030-01-01 10:05 UTC
Hết hạn:             2030-01-01 10:30 UTC
Token:               opaque reference bearer token
```

AS stores:

```json
{
  "client_id": "partner-analytics",
  "scopes": ["reports:read"],
  "audiences": ["https://api.example.com/reports"],
  "issued_at": 1893492000,
  "not_before": 1893492300,
  "expires_at": 1893493800,
  "revoked_at": null
}
```

Outcomes across timestamps:

| UTC timestamp | Metadata and state condition | Expected outcome at RS |
| --- | --- | --- |
| 10:00 | Token issued; `nbf` in future | `401 invalid_token` if client calls early |
| 10:04:59 | Before `nbf` | Reject |
| **10:05:00** | Exactly reaches `nbf` | May be used after all checks pass |
| 10:10 | `nbf` reached, token not revoked | May accept if audience/scope/permissions match |
| 10:15, AS revokes token | `revoked_at` recorded | RS must reject upon receiving new state; cache may add lag |
| **10:30:00** | Reached `exp` | Reject even though bearer secret still resides at client |
| AS outage before 10:05 | No trusted introspection result | Fail closed; do not allow early to avoid disruption |

### Questions that must be locked down in design

- Does the partner need to know 10:05 beforehand? If so, the **validity schedule** should be published via an authorized management UI, rather than leaking token metadata via `active: false`.
- If the partner retries right at 10:05, will an inactive cache keep rejecting them for 30 more seconds?
- If `nbf` moves from 10:05 to 10:10, should the old token be revoked and a new one issued instead of editing the record in place?
- Which regions host AS and RS, and how are clocks and replica lag monitored?
- Once the token reaches its start time, is scope `reports:read` sufficient for the specific report and tenant requested?

These questions turn a timestamp into a **testable behavioral contract**.

## 19. Not-before metadata test matrix

| Test | Expected result |
| --- | --- |
| Token needing no separate start mark | AS may omit `nbf`; RS follows contract |
| Token with future `not_before` | AS does not return `active: true` before usable time |
| `now = nbf - 1` | Fails not-before condition when leeway is 0 |
| **`now = nbf`** | Passes not-before condition; must still check other conditions |
| `now = nbf + 1` | Passes not-before condition |
| `now = exp - 1` | Unexpired if all other conditions remain valid |
| **`now = exp`** | Expired |
| `nbf >= exp` at issuance | AS detects configuration with no usable window |
| `nbf` as string, null, float, or array | RS rejects invalid schema if field is returned |
| `nbf` sent mistakenly as milliseconds | Detect contract error, do not silently fix |
| `nbf` absent, endpoint strictly requires it | Fail closed; report AS–RS contract error |
| `nbf` absent, endpoint does not require it | Continue per `active` and other conditions |
| AS returns `active: false` because before time | RS does not infer `nbf` or leak token schedule |
| AS returns `active: true` with future `nbf` | RS rejects and monitors inconsistency |
| RS clock drift ±2 seconds | Follows configured leeway and security requirements |
| AS returns token yet storing `not_before` fails | Token is not treated as successfully issued |
| AS updates `not_before` while RS caches | Measure cache invalidation and stale policy window |
| Token revoked after reaching `nbf` | Rejected once revocation state is observed |
| Token passes `nbf` yet wrong audience | Not accepted at another RS |
| Token passes `nbf` yet missing scope | Denied by authorization |
| Introspection timeout, no valid cache | Fail closed, do not assume token is active |
| Input schedule changes timezone/DST | Converts to the exact same approved UTC instant |

Use a **mock clock** and JSON input fixtures to verify `nbf-1`, `nbf`, and `nbf+1` accurately; avoid `sleep()` tests dependent on machine speed. Integration tests should cover issuance, storage, introspection, and RS, because seconds/milliseconds unit bugs often surface only as data crosses multiple layers.

## 20. Checklist for bringing not-before metadata to production

### Data contract

- [ ] Not-before has clear business meaning: when usage starts and who approves it.
- [ ] Source of the timestamp is a trusted policy/grant, not an unchecked client-asserted field.
- [ ] Store UTC instants or integer Unix seconds; standardize precision and rounding.
- [ ] Check `nbf < exp` for tokens having both marks; do not confuse `nbf` with `iat`.
- [ ] When no separate mark exists, distinguish `NULL` in database from **omitting `nbf`** in introspection.
- [ ] `nbf` is disclosed per RFC 7662 as **integer Unix seconds**.
- [ ] AS and RS agree whether `nbf` is optional or required metadata per endpoint.

### Verification flow and security

- [ ] AS evaluates `nbf`, `exp`, revocation status, and policy conditions when computing `active`.
- [ ] Inactive tokens return `active: false` without leaking `nbf` or sensitive metadata.
- [ ] RS authenticates introspection over HTTPS, distinguishing AS errors from inactive tokens.
- [ ] RS checks timestamps, issuer, audience, scope, sender binding if present, and object permissions.
- [ ] Never allow tokens early merely because `nbf` is close or clock-skew leeway is overly large.
- [ ] Never log bearer tokens, refresh tokens, client secrets, or session cookies.

### Consistency and operations

- [ ] Clock synchronization and clock-drift metrics exist across AS, RS, and gateways.
- [ ] Negative-cache TTL suits pending tokens, avoiding blocking past activation.
- [ ] Active-cache TTL never exceeds `exp`; invalidation exists when policy/time updates.
- [ ] Post-issuance `not_before` changes are authorized, audited, and concurrency-controlled.
- [ ] Tests cover multi-region, replica lag, timeouts, and exact second boundaries.
- [ ] Fail closed when required verification data is missing.

## 21. Self-check questions

**1. In an RFC 7662 introspection response, is `nbf` required or optional?**

*Optional.* Only `active` is a required field. An RS may require `nbf` under its own contract with the AS.

**2. Token issued at 10:00, `nbf=10:05`. Can it be used starting at 10:00 just because the client already received the token string?**

*No.* Token existence does not mean validity. Before `nbf`, the AS must enforce not-before policy when computing `active`.

**3. Should `nbf` metadata be embedded directly into the opaque reference token string?**

*Unnecessary.* The opaque string can be a random handle; the AS stores metadata and returns it to authorized parties via introspection.

**4. `nbf` has value `"1893492300"` as a JSON string. Should the RS coerce it to a number?**

*No.* Under RFC 7662, when present, `nbf` is an integer timestamp. Wrong types should be handled as schema/contract errors.

**5. The AS sets no `not_before` in the database. Should it return `"nbf": null`?**

*No.* An optional field with no value should be omitted from the response to avoid violating the integer type when `nbf` appears.

**6. `nbf=10:05`, `exp=10:30`. At exact 10:05, does the not-before condition pass?**

*Yes.* The standard time window `nbf <= now < exp` includes the start mark and excludes the expiration mark.

**7. `nbf=10:05`, `exp=10:30`, and the token is revoked at 10:15. Does reaching `nbf` make the token valid again?**

*No.* Revocation is a separate condition; a revoked token must not revive as time passes.

**8. Why can caching `active: false` for 60 seconds cause problems with not-before?**

*A token not yet at its time can become active within seconds*, yet the RS keeps using the inactive cache and rejects after the start mark has arrived.

**9. Is using `Date.now() >= nbf` in JavaScript correct?**

*No*, because `Date.now()` returns milliseconds while RFC 7662's `nbf` is Unix seconds; convert to the same unit before comparing.

**10. Does not-before replace checking `aud` and `scope`?**

*No.* It is only a time condition. A token past `nbf` must still match audience, scope, and resource permissions.

**11. If you want to move `nbf` earlier after a token was already issued, what needs attention?**

*Approval, auditing, cache control, and consistency.* Revoking the old token and issuing a new one is usually easier to verify for sensitive schedule changes.

**12. Why cannot a schedule starting at 10:05 be stored solely as the string `"2030-01-01 10:05"`?**

*Because it lacks a timezone or UTC offset.* Different systems may interpret the mark as different instants, opening the token at the wrong hour.

## 22. Reference documents

- [RFC 7662 — OAuth 2.0 Token Introspection, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): defines optional `nbf`, integer timestamp in Unix seconds, and `active` structure.
- [RFC 7519 — JSON Web Token, Section 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5): *Not Before* semantics and small clock-skew leeway.
- [RFC 7519 — Sections 4.1.4 and 4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html): distinguishing `exp` and `iat` from `nbf`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client/AS/RS roles, access token, grant, scope, `expires_in`, and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): presenting bearer access tokens and `invalid_token`, `insufficient_scope` error responses.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): changing validity via early revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): scoping tokens to target audience/resource.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): security best practices for access tokens and grants.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens to reduce replay risk if a token is stolen.

> **Key takeaway:** **Not-before time is metadata about when an opaque access token becomes eligible for use**, not a property inferred from the token string or `iat` issuance time. In RFC 7662, it is represented by the **optional `nbf` field of type integer Unix seconds**. Proper design normalizes timezones/precision at the AS, handles missing fields per contract, evaluates timing alongside `active`, `exp`, scope/audience/business permissions, and controls caching, clock skew, and policy updates so tokens cannot be used early.
