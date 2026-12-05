# Issued-At Time

In an OAuth 2.0 system using **opaque access tokens**, the Authorization Server (AS) issues a token to a client after verifying the authorization grant and permission policy. The Resource Server receives the token on an API request, then typically calls **token introspection** to learn whether the token is `active`, which audience it is for, what scopes it carries, and whether it is still unexpired. One metadata field that helps understand the token lifecycle is **issued-at time**, typically represented by the **`iat`** field.

**`iat` indicates when the token was originally issued.** Under RFC 7662, this is an **integer timestamp** measured in seconds since **00:00:00 UTC on January 1, 1970** (Unix time). When the AS issues an opaque token, this value is normally recorded in the **server-side token store** and can be disclosed to the Resource Server in an introspection response. `iat` does not need to—and does not necessarily—appear inside the opaque token string held by the client.

The most important takeaway of this lesson: **`iat` is metadata about issuance time, not a verdict that the token is currently valid.** A freshly issued token may be revoked immediately, lack the needed scope, or not be meant for the called API. Conversely, a token with an older `iat` may still be valid if it has not expired and all related policies still permit it.

## 1. Where does `iat` reside in OAuth 2.0?

In an opaque access token architecture, distinguish three places:

1. **Token endpoint:** the AS issues an access token after checking client, authorization grant, scope, audience, and policy. Here the system records the issuance time.
2. **Token store / metadata store:** the AS may store `issued_at`, `expires_at`, `client_id`, `grant_id`, `audience`, `scope`, and revocation status alongside a fingerprint of the token.
3. **Introspection endpoint:** the Resource Server sends the token to the AS for verification. The AS may return `iat` along with `active` and metadata the Resource Server is permitted to view.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token Metadata Store
    participant R as Resource Server
    C->>A: POST /token (authorization grant hợp lệ)
    A->>A: Kiểm tra grant, client, scope, audience
    A->>S: Lưu opaque AT1 + issued_at + expires_at + trạng thái
    S-->>A: Commit thành công
    A-->>C: access_token=AT1, expires_in=600
    C->>R: Authorization: Bearer AT1
    R->>A: POST /introspect (token=AT1)
    A->>S: Tra cứu trạng thái và metadata
    S-->>A: active, issued_at, expires_at, aud, scope
    A-->>R: active=true, iat=..., exp=..., aud, scope
    R->>R: Kiểm tra active, thời hạn, audience, scope, quyền
    R-->>C: Kết quả API
```

**An opaque string does not necessarily contain `iat`.** A random 32-byte Base64URL-encoded token has no self-describing structure for the Resource Server to read. The AS can store `iat` in its database and disclose it via introspection, while the client only sees `access_token` and `expires_in` if returned.

## 2. Standard definition and format

RFC 7662 defines the `iat` field in an introspection response as:

- **Name:** `iat` (*issued at*).
- **Type:** **integer**.
- **Unit:** **seconds** since Unix epoch (`1970-01-01T00:00:00Z`).
- **Meaning:** time when the token was **originally issued**.
- **Required level:** **optional** in an introspection response; `active` is the required field of RFC 7662.

For example, the timestamp `2026-12-05T09:00:00Z` can be represented by:

```json
{
  "active": true,
  "iat": 1796461200,
  "exp": 1796461800,
  "aud": "orders-api",
  "scope": "orders:read"
}
```

In the example, `exp` is **600 seconds (10 minutes)** after `iat` and assumes the Resource Server checks at a time within the validity window; both values must be interpreted as **absolute timestamps**, not seconds elapsed since the Resource Server received the response.

### 2.1. Why use UTC Unix time?

Timestamps help systems in different time zones exchange points in time consistently. An API in Vietnam (+07:00) and an Authorization Server running in a UTC data center must interpret the same `iat` as the exact same instant.

```text
AS phát hành:     2026-12-05 09:00:00 UTC
Hiển thị tại VN:  2026-12-05 16:00:00 +07:00
Giá trị iat:      1796461200
```

**Do not store `iat` as a local time string without a timezone** and convert it differently per server. When displaying to users or in audits, convert the Unix timestamp to the viewer's time zone, while **keeping protocol data in seconds and anchored to UTC**.

### 2.2. Distinguishing seconds and milliseconds

A common mistake in JavaScript or certain SDKs is using `Date.now()` directly as `iat`. That function returns **milliseconds**, whereas RFC 7662 uses **seconds**.

```javascript
// Minh họa chuyển đổi đúng đơn vị Unix seconds:
const issuedAtSeconds = Math.floor(Date.now() / 1000);

// Sai nếu gán thẳng cho iat:
const wrongIat = Date.now(); // milliseconds
```

Mixing up milliseconds and seconds can make a token appear "issued far in the future," distort TTL calculations, or make caches retain stale data past expiration. When using timestamps for security decisions, verify **data type, unit, and valid range**.

### 2.3. Avoiding 32-bit integer limits

Unix timestamps in seconds will exceed the signed 32-bit limit in 2038. Therefore, backends should use a wide-enough integer type, such as `long` in Java or a 64-bit integer type suitable for the data store. There is no need to invent a custom epoch format just to dodge the issue when you can use the right integer type.

## 3. Distinguishing `iat` from `exp`, `nbf`, and `auth_time`

The following fields all relate to time, yet **cannot replace one another**:

| Field / metadata | Meaning | Does it determine token active status on its own? |
|---|---|---|
| **`iat`** | When the token was originally issued | **No** |
| **`exp`** | When the token expires; must not be accepted after this mark | Not on its own: token can also be revoked early |
| **`nbf`** | *Not before*: mark before which the token must not be accepted | Not on its own: still must check `active`, expiry, permissions |
| **`auth_time`** (OIDC) | When the user actually completed authentication | No; describes login event, not when the AT was issued |
| Grant's `created_at` | When the authorization grant was created | No; a grant can produce many different tokens |
| `last_used_at` | Last time the token was used, if tracked | No; monitoring/session data |
| `introspected_at` | When the API/AS checked token status | No; this is **verification time**, not when the token was issued |
| `revoked_at` | When the token/grant was revoked, if applicable | May invalidate the token, yet must accompany state policy |

### Example with distinct `iat`, `nbf`, and `exp`

```json
{
  "active": true,
  "iat": 1796461200,
  "nbf": 1796461230,
  "exp": 1796461800,
  "aud": "orders-api",
  "scope": "orders:read"
}
```

In this example, the AS issued the token at **09:00:00 UTC**, yet `nbf` is set to **09:00:30 UTC**. The token **cannot be used before 09:00:30** even though `iat` was 09:00. After **09:10:00 UTC**, the token expires per `exp`, even if never revoked.

Note: to ensure an example with `active:true` is coherent, it assumes the response was generated within the validity window `nbf ≤ now < exp` and no other invalidation condition applies.

### Why does `iat` not mean "not before"?

`iat` records the **issuance time**, not an instruction "accept only after this time." If a system needs to delay validity, it uses `nbf` or an equivalent policy. The Resource Server should not replace `nbf` with `iat` on its own without an explicit contract.

However, an `iat` too far in the future relative to the API's trusted clock can be a **signal of clock skew or anomalous metadata**. Rejecting excessively future values is an extra Resource Server validation policy, not an RFC 7662 rule that "every `iat > now` means the token is not yet valid."

## 4. When is `iat` created during token issuance?

In an Authorization Server, issuance time should correspond to the **event of creating a new access token**:

1. Client sends a request to the token endpoint using a supported grant.
2. AS authenticates/identifies the client and checks grant, scope, audience, state, and policy.
3. AS generates an unpredictable opaque access token using a CSPRNG and decides TTL.
4. AS records `issued_at`, `expires_at`, metadata, and status in the token store.
5. AS commits required state **before returning the token** to the client.
6. During introspection, AS reads stored data and may return `iat` based on `issued_at`.

### 4.1. Illustrative metadata record

```json
{
  "token_fingerprint": "<server-side-HMAC>",
  "token_kind": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "grant_id": "grant-456",
  "subject_id": "user-123",
  "audience": ["orders-api"],
  "scope": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

This is an **illustrative schema**, not a mandatory OAuth 2.0 structure. An AS may store it in a relational database, key-value store, or another model. Whatever the design, `issued_at` must bind to **that exact token**, not mistakenly reuse a timestamp from the grant or user session.

### 4.2. "Issuance time" policy and consistency

In a distributed system, the time metadata is written and the time the response leaves the token endpoint can differ by milliseconds or more. Pick a consistent rule, such as recording `issued_at` from the **AS's trusted clock at token creation time**; never set `iat` to when the API received the token or when the client started the request.

If committing fails, the AS must not treat the token as successfully issued merely because it generated a random string and timestamp in memory. **Token issuance** is a stateful action and authorization contract, not merely creating an `iat`.

## 5. `iat` and `expires_in` in the token response

When the AS returns a result from the token endpoint, the client typically sees `expires_in` rather than `iat`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT1-opaque-example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

This response does not necessarily contain `iat`. The AS can store `iat` on the backend and return `iat` via introspection to an authorized Resource Server. **`expires_in=600` in the token response** describes the **access token lifetime in seconds** under the OAuth contract, not an absolute timestamp.

If the AS issues a token with a 600-second lifetime right at `1796461200`:

```text
issued_at (iat):      1796461200      // 09:00:00 UTC
token_lifetime:       600         // 10 phút
expires_at (exp):     1796461800      // 09:10:00 UTC
```

As an **internal example**, `expires_at = issued_at + 600` can be computed if the AS defines it that way. Yet the Resource Server **must not arbitrarily derive token expiration from `iat` using a guessed TTL**. If `exp` is missing, rely on a trusted AS/API contract or reject if policy requires knowing expiration.

## 6. `iat` in an RFC 7662 introspection response

The Resource Server sends the opaque access token for verification:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-example&token_type_hint=access_token
```

The **token to check** goes in the `token` form parameter; `token_type_hint` is only a hint. The Basic header in the example is the **Resource Server's authentication credentials** to the AS. The client's token **must not be used in place of the Resource Server's credentials** to authenticate introspection.

Assuming the token is active and the caller is permitted to view metadata, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "orders-api",
  "sub": "user-123",
  "iat": 1796461200,
  "exp": 1796461800
}
```

**Points to read accurately:**

- `active=true` is the AS's evaluation that the token is active, not a conclusion inferred from `iat`.
- `iat=1796461200` means this token was issued at 09:00 UTC in the example.
- `exp=1796461800` means the token expires at 09:10 UTC per policy.
- `aud=orders-api` restricts the permitted Resource Server; `scope=orders:read` restricts permissions.
- The Resource Server still needs to check **permissions on the specific order** and tenant.

### 6.1. Inactive tokens are not required to return `iat`

```json
{"active": false}
```

This is a **valid response under RFC 7662**. The AS does not have to supply `iat`, `exp`, subject, or revocation reason details for an inactive token. Returning only `active:false` reduces metadata leakage to a caller that does not need to know whether a token ever existed.

The Resource Server should reject the token on `active:false`, **not assume the token was revoked when `iat` is missing**; nor may it use an `iat` cached from an earlier call to override a fresh `active:false`.

### 6.2. `iat` is optional even for active tokens

Example:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

This can still be a valid introspection response because RFC 7662 does not require `iat`. The Resource Server should specify:

- **If `iat` is used only for auditing:** it may continue evaluating other security conditions while noting that issuance-time metadata is unavailable.
- **If API policy requires `iat`** (for example, a maximum token age limit): reject or use another trusted time source per contract; never invent `iat` from response receipt time.
- **If the AS does not provide `exp`:** do not assume the token is unexpired based solely on `iat`. The decision depends on introspection usage policy and guaranteed TTL.

## 7. What can a Resource Server use `iat` for?

`iat` is useful, yet only when the API separates **supporting facts** from **authorization evidence**.

### 7.1. Auditing and incident investigation

This metadata helps operations teams answer:

- Was the token issued **before or after** a new security configuration milestone?
- Which **issuance batch** did a token appearing in an anomalous request belong to?
- How many currently active tokens were issued prior to a policy change?
- When a client is disabled, were old active tokens blocked per policy?

To correlate events, use `token_id` or a secure fingerprint/HMAC. **Do not write raw bearer tokens into audit logs**. `iat` has only **second-level** precision, so it is neither a unique identifier nor a strict ordering across tokens created within the same second.

### 7.2. Limiting token age when required

A Resource Server can apply an extra policy: for sensitive operations, accept only access tokens issued relatively recently, say at most 5 minutes ago, **in addition to** `active`/`exp`/scope/audience checks.

```text
if not metadata.active:
    REJECT

if iat is required by local_policy:
    if iat missing or invalid:
        REJECT
    if iat > now + allowed_clock_skew:
        REJECT_OR_FLAG_CLOCK_ERROR
    if now - iat > max_token_age + allowed_clock_skew:
        REJECT

check_exp_audience_scope_and_business_rights()
```

This is a **custom policy**, not a general requirement of RFC 7662. Understand that **a newly issued token does not prove the user just re-authenticated**: a fresh access token can be issued from a refresh token without user interaction.

### 7.3. Supporting point-in-time policy selection

Suppose the AS changes an authorization policy at 09:05 UTC. The security team wants to flag tokens issued before that time to re-verify grants or revoke them. `iat` can serve as a time signal, yet you **should not rely solely on second-resolution timestamps** to build an irreversible revocation mechanism when multiple events occur in the same second.

A more reliable solution is an atomically updated **security epoch/version, grant revision, or revoke state**, using `iat` as audit-supporting metadata.

### 7.4. Observing issuance latency

Comparing the AS-recorded `iat` with when the API request starts can show elapsed time from token issuance to first use. However, host clocks can drift and responses can be cached; monitor **AS and introspection latency** with dedicated metrics rather than treating `iat` as a millisecond-accurate stopwatch.

## 8. What must `iat` NOT be used for?

| Wrong inference | Why it is wrong | Correct check |
|---|---|---|
| `iat` is recent ⇒ token is valid | Token may be revoked, wrong audience, missing scope | `active` + `exp` + scope/audience/permissions |
| Old `iat` ⇒ definitely expired | Token expiry depends on `exp`/policy, not token age alone | `exp`, AS status, and age limit if configured |
| `iat` = user login time | Token can be issued long after login, e.g., via refresh grant | OIDC `auth_time` or trusted authentication state |
| `iat` = last time token was used | Issued-at does not change on each request | Separate last-used metadata if needed |
| Just take `iat + 600` as `exp` | A 600-second TTL is not a universal contract for every token | `exp` or AS-guaranteed TTL |
| `iat` slightly greater than `now` ⇒ always fraud | AS/API clocks can drift | Clock skew policy and time-source checks |
| Use `iat` as cache timestamp | `iat` is token issuance time, not introspection time | Cache TTL computed from trusted verification result |
| Keep `iat` unchanged when issuing a new AT from refresh grant | The new AT has a **new issuance event** | Assign a new `iat` to every new AT |
| Rely on `iat` to distinguish two tokens issued in the same second | Second-level precision is not unique | Token fingerprint/ID, version, transaction order |

## 9. `iat` and refresh tokens: separating lifecycles

A client using **Authorization Code + PKCE** receives access token `AT1` and possibly refresh token `RT1`. Later the client uses RT1 to request a new access token `AT2`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    C->>A: Đổi authorization code hợp lệ
    A-->>C: AT1 (iat=t0, exp=t0+600) + RT1 nếu được cấp
    Note over C,A: Sau một khoảng thời gian, AT1 gần hết hạn
    C->>A: grant_type=refresh_token, RT1
    A->>A: Kiểm tra client, RT, grant, scope/resource
    A-->>C: AT2 (iat=t1, exp=t1+600) + RT2 nếu rotation
    Note over C,A: AT1 và AT2 có iat khác nhau
```

**Every new access token has its own issuance time.** Do not copy `AT1`'s `iat` to `AT2` merely because both tokens share the same `grant_id`. The `iat` of an authorization grant, user login time, and refresh token `iat` (if managed by the product) are independent milestones.

An illustrative timeline table:

| Event | UTC timestamp | Related metadata |
|---|---|---|
| User authenticates | 08:40 | OIDC `auth_time` if applicable |
| AS creates grant | 08:41 | Internal `grant_created_at` |
| AS issues AT1 | 09:00 | `AT1.iat = 1796461200` |
| Client uses RT1 to obtain AT2 | 09:08 | `AT2.iat` recorded at 09:08, not 09:00 |
| AS revokes RT family | 09:20 | `revoked_at`/grant state, does not rewrite `AT1.iat` |

If RTs are rotated, `RT2` can also have its own `issued_at` and lifecycle. For **public clients**, OAuth 2.0 Security BCP (RFC 9700) requires applying rotation or sender constraints for refresh tokens to counter replay; **`iat` does not replace these mechanisms**.

### 9.1. A new token does not mean a fresh authentication session

Suppose a banking app requires "the user must have authenticated within the past 5 minutes" before approving a transaction. An AT with an `iat` 30 seconds ago **does not prove this** if the AT was issued via a refresh token from a login session that has existed for hours.

The application needs an appropriate **fresh authentication** mechanism, such as `auth_time`/`max_age` in OpenID Connect or a re-authentication step, rather than substituting `iat` for `auth_time`.

## 10. Clock skew and issuance times in the future

A system may run AS instances across multiple regions and Resource Servers across many hosts. Even when timestamps normalize to UTC, **physical clocks still have error**; a token issued at an AS may carry an `iat` a few seconds greater than `now` measured by the API.

### 10.1. Appropriate check rules

If an API uses `iat` for a token age limit, it should:

1. Synchronize AS/Resource Server clocks via a trusted infrastructure mechanism.
2. Define a bounded **allowed clock skew**, such as a few seconds matching real operational accuracy.
3. Reject or alert if `iat` is in the future **beyond the allowed threshold**.
4. Never treat a slightly future `iat` as ensuring the token is not yet valid; that belongs to `nbf` and lifetime policy.
5. Never use an arbitrarily large clock skew, as it can extend the acceptance window of old tokens.

```text
now = trusted_unix_time_seconds()
future_skew = 5  // ví dụ policy 5 giây

if iat > now + future_skew:
    REJECT_OR_REPORT_CLOCK_INCONSISTENCY
```

The 5-second figure here is an **example**, not a mandatory threshold in RFC 7662.

### 10.2. Monotonic clocks differ from wall clocks

To measure **elapsed time within a single process**, a monotonic clock is usually appropriate because it does not jump when the system adjusts time. However, `iat` exchanged between systems is a **wall-clock Unix timestamp**, which cannot be replaced by a local monotonic value that lacks a shared reference across hosts.

A system can use a **wall clock to produce `iat`/`exp`** and a **monotonic clock for internal timeouts, retries, and durations**; the two serve different purposes.

## 11. `iat` in token revocation and disabled clients

One use case is **revoking tokens issued before a security event**. For example, client `orders-web` suffers credential exposure at 09:15, and the AS must block both new tokens and tokens issued before the event.

A design that only compares `iat` against a `revoked_after` carries risks:

```text
09:15:00  AT1 phát hành
09:15:00  Admin disable client
09:15:00  AT2 vô tình được tạo ở node chưa thấy disable

Cả AT1, AT2 và event disable có thể mang timestamp giây giống nhau.
```

If code uses `token.iat < disabled_at`, a token issued in the **same second** as the disable event can slip through. If it uses `<=`, valid tokens created before the event in that same second may be revoked more broadly than intended. In incident response, broader revocation may be acceptable, yet **never mistake second-level timestamps for strict transaction ordering**.

### 11.1. Security epoch prevents old tokens from reviving

A more consistent approach:

```text
client.security_epoch = 7
AT1.issued_epoch = 7

disable_client():
    atomically_set(client.status=DISABLED,
                   client.security_epoch=8)

introspect(AT1):
    active = token.status == ACTIVE
             AND token.issued_epoch == client.security_epoch
             AND client.status == ENABLED
             AND now < token.exp
```

After re-enabling the client (with approval), `AT1` still carries epoch 7, so it does not reactivate automatically when policy requires irreversible revocation. `iat` continues helping audit **when** the token was issued, while **epoch** determines which policy version the token belongs to.

This is an **implementation pattern**, not a required field or mandate of RFC 7662. Multi-instance consistency and introspection cache invalidation must also be handled so the disable event reaches Resource Servers within permitted latency.

## 12. `iat` and caching introspection results

When a Resource Server checks an opaque access token, it may cache positive introspection responses for a bounded TTL to reduce round-trips. **Do not use `iat` as the starting point of cache TTL**:

- `iat`: when the **token was issued**.
- `cache_inserted_at`: when the **Resource Server received and stored the verification result**.
- `exp`: when the **token expires** per AS metadata.

Example:

```text
AT1.iat:          09:00:00
AT1.exp:          09:10:00
Introspected:     09:07:00
Policy cache TTL: 15 giây

Cache hợp lệ tối đa đến: 09:07:15
Không phải: 09:00:15 hoặc 09:10:00 mặc định.
```

A pragmatic formula when the response has `exp`:

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - current_time))
```

If the AS does not provide `exp`, the Resource Server must have an independent cache bound, and **may have to reject** if verification policy requires knowing expiration. `iat` does not replace `exp` in this formula.

### 12.1. Impact on revocation

`iat` stays unchanged after a token is revoked. The AS transitions the token to inactive per policy; the Resource Server may receive:

```json
{"active": false}
```

If the Resource Server still holds an older `active:true` entry in cache, it **may accept the token for the remaining TTL**. The old `iat` value does not make the cache aware of revocation. Limiting revocation delay requires short TTLs, reliable invalidation mechanisms, or fresh status checks on high-risk operations.

**Do not extend cache TTL when the AS disconnects** just because `iat` suggests the token is "recent." When cache expires and introspection is unavailable, the Resource Server must fail closed per policy, possibly returning a service error rather than assuming the token is active.

## 13. Comparing `iat` of opaque tokens and JWT access tokens

| Aspect | Opaque access token | Signed JWT access token |
|---|---|---|
| Where is `iat` stored? | Usually in **AS-side metadata**, optionally disclosed via introspection | Usually a **claim in the JWT payload** if declared by the profile |
| How does the Resource Server get `iat`? | Send token to introspection / trusted AS source | Read claim **after verifying signature, issuer, audience, and policy** |
| Does `iat` make a token valid? | No | No |
| Revocation before expiration | AS updates state; API affected by cache | Needs separate policies like short TTL, denylist, epoch, or centralized state |
| Confidentiality of issuance time | Opaque token does not necessarily expose `iat` to holder | Base64URL-encoded JWT payload is normally readable unless encrypted with JWE |

In JWTs, `iat` also means "Issued At" per RFC 7519, formatted as **NumericDate** (seconds since Unix epoch; that specification permits numeric values, not strictly integers). In **RFC 7662**, `iat` of an introspection response is described as an **integer timestamp**. Data contracts must follow the standard of the context in use, rather than swapping parser rules arbitrarily.

**Do not interpret `iat` in a JWT as proof that the token has not been revoked.** A JWT must still have its signature, trusted algorithm/key, `iss`, `aud`, `exp`, `nbf` if present, and additional state policies verified when needed.

## 14. Example time handling on the Authorization Server side

The following Java snippet only illustrates generating metadata in **UTC Unix seconds** from a trusted clock. It does not include full grant logic, token store transactions, scope, or audience.

```java
import java.time.Clock;
import java.time.Instant;

public final class AccessTokenTimePolicy {
    private final Clock clock;

    public AccessTokenTimePolicy(Clock clock) {
        this.clock = clock;
    }

    public TokenTimes issueWithTtlSeconds(long lifetimeSeconds) {
        if (lifetimeSeconds <= 0) {
            throw new IllegalArgumentException("TTL must be positive");
        }

        long issuedAt = Instant.now(clock).getEpochSecond();
        long expiresAt = Math.addExact(issuedAt, lifetimeSeconds);
        return new TokenTimes(issuedAt, expiresAt);
    }

    public record TokenTimes(long issuedAt, long expiresAt) {}
}
```

Points to note:

- `getEpochSecond()` returns Unix seconds, not milliseconds.
- `long` avoids signed 32-bit bugs for timestamps after 2038.
- `Clock` is injected for **time testing** without modifying the system clock.
- `Math.addExact` detects integer overflow.
- With opaque tokens, **time values must be saved consistently with the token record before returning a success response**.

Example introspection logic on the AS side:

```text
introspect(request):
    caller = authenticate_and_authorize_resource_server(request)
    if not caller.allowed:
        return endpoint_authentication_error

    record = lookup_token_by_protected_fingerprint(request.token)
    if record missing:
        return {"active": false}

    active = record.status == ACTIVE
             AND now < record.expires_at
             AND record.grant_is_valid
             AND record.client_is_allowed
             AND any_other_policy_conditions

    if not active or not caller_may_view_token(caller, record):
        return {"active": false}

    return {
        "active": true,
        "iat": record.issued_at,
        "exp": record.expires_at,
        "aud": record.audience,
        "scope": record.scope
    }
```

This is a design model, not an RFC requirement forcing an AS to have a `record.client_is_allowed` flag or store grants in a fixed schema. Key takeaway: **`iat` is returned from metadata recorded at issuance**, whereas `active` is **computed from current state**.

## 15. Practical scenario: auditing tokens after a policy change

A company has `Orders Portal`, `Orders API`, and an Authorization Server issuing opaque access tokens with a 10-minute TTL.

Scenario:

| UTC timestamp | Event | Role of `iat` |
|---|---|---|
| 09:00:00 | AS issues `AT1`, `iat=1796461200`, `exp=1796461800` | Records token issuance time |
| 09:03:00 | API introspects `AT1`, gets `active:true` | `iat` stays 09:00, **does not change to 09:03** |
| 09:05:00 | Scope policy of `orders-web` is narrowed | `iat` helps identify tokens issued before the new policy |
| 09:05:10 | AS revokes `AT1` per policy | `iat` unchanged; `active` becomes false on a new check |
| 09:05:12 | API has unexpired `active:true` cache | May temporarily accept `AT1` until cache TTL/invalidation takes effect |
| 09:06:00 | Client uses valid RT to request new token if grant still permits | `AT2` gets a new `iat`, scope per current grant and policy |
| 09:10:00 | Absolute expiry of `AT1` arrives per `exp` | Token ceases to be valid even disregarding the revoke event |

Two lessons:

1. **`iat` helps determine "which era a token belongs to"**, useful for auditing and policy selection.
2. **Validity status depends on current data**, not solely on whether the token was issued recently or long ago.

If tokens issued before a policy change must be blocked immediately, implement versions/epochs or reliable revocation; do not merely compare second-level timestamps and assume every race condition is solved.

## 16. Error and test matrix for the `iat` field

### 16.1. Distinguishing introspection errors

| Response / situation | Meaning | Resource Server handling |
|---|---|---|
| HTTP 200, `{"active": true, "iat": ...}` | Token active per AS, `iat` gives issuance time | Proceed to check aud, scope, exp, permissions |
| HTTP 200, `{"active": false}` | Token inactive/not disclosed as active | Reject token; `iat` not needed |
| HTTP 200, active=true yet missing `iat` | Potentially valid under RFC 7662 | Apply API contract: accept if `iat` is optional, otherwise reject |
| HTTP 200, `iat` is string/object/null | Wrong type for disclosed `iat` field | Do not coerce types for an `iat`-dependent decision; reject/contract error |
| HTTP 200, `iat` too far in the future | Possible clock/unit error or issuance data bug | Reject/alert per skew policy, never allow by guesswork |
| HTTP 401 from introspection | Resource Server's credentials calling AS may be wrong | Integration error; **do not** conclude the user's access token was revoked |
| HTTP 429/5xx or timeout | Cannot obtain fresh verification result | Valid unexpired positive cache if policy permits; otherwise fail closed |

### 16.2. Test cases to run

| Test case | Input or event | Expectation |
|---|---|---|
| Issue new AT | AS uses test clock `t0` | `iat=t0`; `exp` matches token TTL |
| Refresh via RT | AT1 then AT2 at `t1 > t0` | AT2 has its own `iat=t1`; AT1's `iat` is not modified |
| UTC timestamp | Run AS on +07 and UTC hosts | `iat` metadata is identical Unix seconds for the same instant |
| Milliseconds sent by mistake | `iat=Date.now()` | Parser/policy detects unreasonable timestamp |
| Wrong JSON type | `"iat":"1796461200"` | Must not treat string as valid integer automatically |
| Missing `iat` | `active:true` without the field | Apply explicit optional/required policy |
| Future `iat` within skew | Off by a few seconds | Handle per bounded skew if policy uses it |
| `iat` exceeds skew | Beyond configured threshold | Reject or report anomaly |
| Token not yet valid | `nbf > now` even though `iat <= now` | Must not accept before `nbf` |
| Expired token | `exp <= now` | Reject even with valid `iat` |
| Revoked token | Record revoked while `iat` unchanged | Introspection `active:false` |
| Re-enable client | Old token from pre-disable epoch | Does not reactivate when policy requires irreversible revocation |
| Positive cache near expiry | `exp` has 4 seconds left, policy TTL 15 seconds | Cache does not exceed `exp` |
| AS timeout | No unexpired positive cache | Fail closed, do not infer from `iat` |
| Multiple tokens in same second | Two ATs share `iat` | Token ID/fingerprint remains unique; audits do not key on `iat` |
| Multiple AS instances | Hosts have clock drift | Monitor drift, issue/introspect under unified policy |

## 17. Common misconceptions

**"`iat` is when the Resource Server just checked the token."** False. That is when the **token was originally issued**, not when introspection ran.

**"`iat` equals the user's login time."** False. A token can be newly issued via a refresh grant; use `auth_time` or an appropriate authentication source if recent login is required.

**"A token with a very recent `iat` is definitely active."** False. A new token can still be revoked, have wrong scope/audience, or be disallowed.

**"Having `iat` lets you compute `exp` by adding a fixed TTL."** True only if that is a **verified AS/API contract**; not a general inference from RFC 7662.

**"The AS must always return `iat` for opaque access tokens."** False. `iat` is optional in introspection responses.

**"`iat` is milliseconds because JavaScript uses `Date.now()`."** False. RFC 7662 requires **integer Unix seconds**.

**"On each token refresh, keep the old access token's `iat`."** False. A newly issued access token has a new issuance event; the grant or session may remain the older one.

**"Just comparing `iat` with the client-disable time is enough to revoke every token accurately."** Not necessarily. Second-level resolution and race conditions require versions/epochs or atomic revocation state.

**"When the AS goes down, if `iat` is near present the API can let it through."** False. Without a trusted verification result or valid policy-compliant cache, fail closed.

**"An opaque token definitely contains `iat` inside its string."** False. The AS usually stores issuance time in server-side metadata; clients and Resource Servers cannot decode an opaque string to infer it.

## 18. Checklist for designing issued-at time

1. **Record `issued_at` when issuing a new access token** and store it consistently with token/grant metadata.
2. **Format per RFC 7662** if disclosing introspection `iat`: JSON integer, UTC Unix seconds.
3. **Never confuse units** seconds/milliseconds; use wide-enough integer types across API, database, and logs.
4. **Never mutate `iat` on each introspection or each token usage**.
5. **New AT issued from refresh token ⇒ new `iat`**; distinguish grant, user auth, and RT rotation times.
6. **Distinguish `iat`, `exp`, `nbf`, and `auth_time`** in code and API docs.
7. **Never infer token active status from `iat`**; check `active`, audience, scope, expiration, sender constraints, and business permissions.
8. **If the API requires `iat`**, specify it explicitly in the contract; if missing or wrong type, deny per policy rather than substituting `now`.
9. **Handle bounded clock skew**, monitor NTP/clocks, and never turn a future `iat` into a valid token.
10. **Never use second-level timestamps as unique keys or strict transaction order**; use token ID/version/epoch to avoid revocation races.
11. **Cache introspection by verification TTL and `exp`**, never using `iat` as TTL start time.
12. **Measure revocation delay** across multiple AS instances, Resource Servers, gateways, and caches.
13. **Disclose only necessary metadata** to authorized Resource Servers; avoid logging raw bearer tokens.
14. **Distinguish AS errors** (401 introspection, timeout/5xx) from `active:false`; fail closed when no valid result exists.
15. **Write automated tests with clock injection** for boundaries, refresh, revoke, re-enable, epochs, and time zones.

## 19. Conclusion

**Issued-at time (`iat`)** is metadata recording **when an opaque access token was issued**. In RFC 7662, `iat` is an **integer Unix timestamp in UTC seconds**, which the Authorization Server can store in the token store and disclose via introspection to the Resource Server; it is an **optional** field, not proof that the token is `active`.

To use `iat` safely, distinguish it from **`exp`, `nbf`, `auth_time`**, and `expires_in`; keep units consistent in seconds; handle clock skew within bounds; do not rely on `iat` alone for revocation or caching; and always verify `active`, audience, scope, and resource permissions before granting access.

**Standard reference documents:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), **RFC 7662 (OAuth 2.0 Token Introspection, Section 2.2: `iat`)**, RFC 7519 (JSON Web Token, `iat`/`exp`/`nbf`), RFC 8414 (Authorization Server Metadata), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9700 (OAuth 2.0 Security Best Current Practice), OpenID Connect Core (`auth_time`).
