# Limiting Usage Windows

> **Chapter:** Replay protection  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand how to **limit the allowed usage window of tokens, key possession proofs, and requests** to reduce the risk of **replay attacks** in OAuth 2.0. Distinguish the lifetimes of **opaque access tokens** from **refresh tokens**, **DPoP proofs**, **server nonces**, **replay caches**, and **idempotency records**; know how to design time verification, clock skew, introspection caching, revocation, sender constraints, and fault tolerance without mistakenly assuming "short-lived token" means "single-use token."

## 1. The problem: tokens replayed while still valid

A **replay attack** occurs when a previously valid credential, message, or proof is resent to execute an unintended request. With a **Bearer access token**, anyone who obtains the token value can attempt to present it to the Resource Server (RS) within its validity and permission scope.

Suppose the Authorization Server (AS) issues an opaque access token:

~~~text
issued_at = 09:00:00
expires_at = 09:15:00
scope = orders:read
audience = orders-api
type = Bearer
~~~

Client sends:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

If an attacker steals the token string at **09:02**, the attacker can try sending the same token multiple times before **09:15**. A 15-minute lifetime **limits the usage window**, but **does not completely prevent replay inside that window**.

**Three conclusions to remember:**

1. **Expiration limits time**, not automatically the **number of times** an access token is used.
2. **Short-lived Bearer tokens** can still be replayed if someone else obtains them while still active.
3. Effective replay prevention typically requires combining **a reasonable TTL, sender constraints, one-time semantics where appropriate, revocation, scope/audience, and fresh state verification**.

### 1.1. Why aren't opaque tokens immune to replay?

An opaque access token is typically an unpredictable random string that carries no claims self-decodable at the RS. High randomness makes it hard for an attacker to **guess an unknown token**, yet once they have obtained **the exact string**, the attacker no longer needs to guess.

~~~text
Token entropy mạnh    -> chống đoán giá trị token
TLS                    -> bảo vệ trên đường truyền
Expiration             -> giới hạn thời gian còn dùng
Audience + scope       -> giới hạn API và quyền
Sender constraint      -> yêu cầu thêm bằng chứng sở hữu khóa
Revocation             -> vô hiệu hóa trước hạn
Replay detection       -> phát hiện giá trị/proof đã dùng
~~~

Each layer defends against a different risk. **Do not use token length as a substitute for expiration checks or anti-replay.**

### 1.2. What does "limiting usage windows" mean?

In this lesson, the term spans multiple levels:

- **Access token validity window:** from when the token takes effect per policy until **exp/expires_at**, which can be shortened by revocation.
- **Per-request proof acceptance window:** for example, a DPoP proof has an **iat** timestamp and freshness requirement.
- **Server nonce lifetime:** the server only recognizes a nonce within a configured interval, context, or rule.
- **Anti-replay state retention duration:** the cache retains **used jti/nonce/request IDs** long enough to detect re-presentation.
- **Idempotency window:** the system records that a business operation has been processed so retries do not duplicate effects.

These durations are **not equal** and **must not use a single TTL variable for all of them**.

## 2. Distinguishing replay, expiration, revocation, and rotation

| Concept | What it does | What it does not do on its own |
|---|---|---|
| **Replay** | Resending an existing token/proof/request | Does not necessarily mean the token has expired |
| **Access token expiration** | Renders the token invalid at a timestamp | Does not block replay before that timestamp |
| **Revocation** | Invalidates a token/grant early per policy | Does not guarantee every RS knows immediately if caches are stale |
| **Refresh token rotation** | Replaces a used refresh token with a new version, marking the old one invalid | Does not automatically revoke all old access tokens |
| **DPoP proof freshness** | Limits the age/timestamp of the signed request proof | `iat` alone does not ensure a proof is only used once |
| **DPoP jti uniqueness** | Detects a reused proof identifier within the appropriate context | Does not replace verifying signature, `htm`, `htu`, `ath` |
| **Sender-constrained token** | Binds permission to use a token to a key/certificate | Does not save you if both token and key are compromised |
| **Idempotency** | Avoids duplicating business effects on retries | Does not replace API authentication/authorization |
| **Introspection caching** | Reduces RS queries to AS | Can keep `active`/revocation results stale for the TTL |
| **Record TTL** | Manages retaining/deleting state in the database | Is not evidence that a token is active |

**Replay detection** and **idempotency** are related but not identical. A valid request retried due to a network failure may not be an attack, yet the system still needs to avoid executing a payment twice.

### 2.1. Token time window differs from one-time tokens

A Bearer access token is typically used for **multiple HTTP requests** over its lifecycle:

~~~text
AT-1, active từ 09:00 tới 09:15:
  09:01 GET /orders/1
  09:03 GET /orders/2
  09:06 GET /orders/3
  ...
~~~

The RS seeing **AT-1** again is not automatically a dangerous replay; it may be the legitimate Client reusing its access token.

Conversely, an **authorization code** has a single-use rule; a **rotated refresh token** must also not be used a second time under rotation. With DPoP, the **proof jti** must be unique within the verification scope, even though the **access token** can be used across many requests with different proofs.

### 2.2. State layers that must be managed independently

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Access token + optional proof"| R["Resource Server"]
    R -->|"Introspection token"| A["Authorization Server"]
    A --> T[("Opaque token state")]
    R --> J[("Replay proof cache")]
    R --> I[("Business idempotency store")]
    A --> F[("Refresh token family")]
    R -->|"Quyết định quyền/tác động"| O["Protected API"]
~~~

**Token state**, **proof replay cache**, and **business idempotency store** can have different TTLs and consistency levels. Do not put them into one structure sharing a single expiration without a security model.

## 3. Replay window of a Bearer access token

Suppose a token has lifetime **L** seconds, is exposed at time **t_leak**, and expires at **t_exp**.

Remaining window per expiration:

\[
T_{\text{remaining}} = \max(0,\; t_{\text{exp}} - t_{\text{leak}})
\]

Without revocation or sender constraints, the token can be used by an attacker during the remaining interval, provided audience, scope, and resource permissions match.

### 3.1. Example

~~~text
09:00  Token AT-1 được cấp, exp=09:15.
09:02  AT-1 bị lộ qua một request log.
09:03  Attacker dùng AT-1 gọi orders-api.
09:04  Attacker lặp lại request.
09:07  Security team phát hiện sự cố.
09:08  AS revoke AT-1.
09:08+ RS mới kiểm tra trạng thái, hoặc cache bị invalidation.
09:15  AT-1 hết hạn dù không có revoke.
~~~

If the AS revokes successfully at 09:08 while the RS still caches `active=true` until 09:08:15, a **stale state window** can exist. The design must measure and bound that latency.

### 3.2. What does shortening TTL reduce?

Given the same permission scope and assuming the token can leak right after issuance:

| Example lifetime | Maximum window by expiration if leaked immediately |
|---|---:|
| 1 minute | Almost 1 minute |
| 5 minutes | Almost 5 minutes |
| 15 minutes | Almost 15 minutes |
| 60 minutes | Almost 60 minutes |

**There is no mandatory OAuth value for every application.** A short TTL lowers one time bound; it does not guarantee lower probability of token exposure, does not revoke tokens instantaneously, and does not stop an attacker controlling the Client from requesting new tokens.

### 3.3. Do not substitute overly short TTLs for secure design

If a token only lives 30 seconds while:

- The Client continuously leaks tokens through logs.
- The AS issues new tokens without scope restrictions.
- The RS accepts tokens with the wrong audience.
- Refresh tokens are exposed and used unchecked.
- The Client lacks retry/backoff or single-flight.

then the system can still be attacked or frequently overloaded.

**Choose TTLs based on threat model, impact if credentials are exposed, revocation capability, and operational load.**

## 4. Timestamps in OAuth to understand properly

| Field / value | Where it appears | Meaning |
|---|---|---|
| **issued_at** | AS state, optional metadata | When the token was issued |
| **expires_at** | AS state | Absolute timestamp when the token expires |
| **expires_in** | Token endpoint response | Lifetime in seconds announced by AS |
| **exp** | Introspection metadata if AS returns it | Unix epoch seconds when the token expires |
| **iat** | Optional introspection metadata; DPoP proof has `iat` | Time the token or proof was issued, depending on context |
| **nbf** | Optional metadata/token profile | Timestamp before which it must not be used |
| **revoked_at** | AS state | When the token was invalidated early per policy |
| **DPoP nonce** | AS/RS challenge and proof | Server-issued value binding freshness/context |
| **jti** | DPoP proof | Proof identifier used to prevent replay |
| **replay_seen_until** | Internal replay cache | Until when to retain seen evidence |
| **idempotency_expires_at** | Business store | Expiration of stored duplicate-operation result |

### 4.1. `expires_in` is not `exp`

Example:

~~~text
now_epoch_seconds = 1893488400
expires_in        = 900
expires_at        = 1893489300
~~~

**`expires_in`** is a 900-second duration; **`exp`** is the Unix timestamp 1893489300. If you pass **`exp`** into Redis as a relative TTL, the key could live for decades. If you treat **900** as an epoch timestamp, the token appears long expired.

### 4.2. At the exact `exp` boundary

~~~text
now < exp      -> chưa hết hạn theo điều kiện thời gian
now >= exp     -> hết hạn theo điều kiện thời gian
~~~

Example:

~~~text
exp = 1893489300

now = 1893489299 -> còn trước hạn
now = 1893489300 -> đã hết hạn
now = 1893489301 -> đã hết hạn
~~~

Do not write **`now <= exp`** when the policy is expiration exactly at `exp`. If a profile uses leeway for clock skew, it must be controlled and documented; never silently extend the time a token is accepted.

### 4.3. Timezone, epoch, and clock precision

- Use UTC/Unix epoch to represent absolute timestamps.
- Clearly document seconds, milliseconds, and nanoseconds if used.
- Ensure integer types and timestamps do not overflow.
- Use reliable clock sync on AS, RS, database, and Gateway.
- Do not guess units by counting digits in an untrusted value.
- If APIs use Python, Java, or JavaScript, normalize conversion once at the boundary.

## 5. Verification flow for time-limited opaque tokens

A Resource Server receives a Bearer access token and checks status via the AS.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    participant S as Token state

    C->>R: Bearer opaque access token
    R->>R: Kiểm tra header/định dạng/transport
    R->>A: HTTPS introspection + RS authentication
    A->>S: Tra token digest, status, expires_at
    S-->>A: Metadata và trạng thái
    A->>A: Kiểm tra now < expires_at và policy
    A-->>R: active, exp, scope, aud (khi được phép)
    R->>R: Kiểm tra active, token class, audience, scope, exp
    R->>R: Kiểm tra sender proof nếu có, quyền dữ liệu
    R-->>C: Cho phép hoặc từ chối
~~~

Per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), a response might be:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

**`active`** is a required field; **`exp`, `aud`, `scope`** are optional metadata per the standard, though they may be required by the AS–RS contract. A strict RS can reject responses missing `exp` or rely only on equivalent guarantees enforced by the AS.

### 5.1. AS must not merely check record existence

~~~python
# KHÔNG ĐỦ:
record = token_store.find(token_digest)
if record:
    return {"active": True}
~~~

A record might:

- Have expired while cleanup has not run yet.
- Have been revoked before `exp`.
- Have a grant/Client that is no longer permitted.
- Belong to a credential class other than access token.
- Not be allowed to be disclosed to or used by the querying RS.

~~~python
# MÃ GIẢ MINH HỌA:
def is_logically_active_access_token(record, now):
    return (
        record is not None
        and record.token_class == "access_token"
        and record.status == "active"
        and now < record.expires_at
        and grant_policy_valid(record)
    )
~~~

Even if the function returns `True`, the AS and RS must still verify **caller context, audience, and scope** per contract.

### 5.2. Missing `exp` does not mean an eternal token

The AS might omit `exp` in introspection; that does not allow the RS to invent:

~~~text
exp = now + 24 hours
~~~

The RS needs a clear policy: require the AS to provide `exp`, introspect fresh on every request, or use a very short cache based on AS-enforced lifetime and status guarantees.

### 5.3. Record TTL does not determine `active`

~~~text
token expires_at:   09:15:00
token record purge: 09:20:00

09:16:00: record còn, token phải inactive.
~~~

Storage TTL serves data cleanup/retention; it **does not extend allowed usage time**.

## 6. Why isn't a short-lived token a one-time anti-replay mechanism?

A Bearer token with **`exp=09:15`** can still be used at:

~~~text
09:01 GET /orders/1
09:02 GET /orders/1
09:03 GET /orders/1
...
~~~

This can be normal behavior, such as refreshing a screen. If the RS bans **every token seen a second time**, most OAuth APIs will fail to work as designed.

To protect an operation that must occur only once, identify **which object is one-time**:

| Object | Commonly reused? | Appropriate anti-duplication |
|---|---|---|
| Bearer access token | Yes, within lifetime | Expiration, scope/aud, sender constraint when needed |
| Refresh token with rotation | Not after a successful refresh | `USED` state, family, reuse detection |
| Authorization code | Not after a successful exchange | Atomic single-use, Client binding, PKCE |
| DPoP proof with a specific `jti` | Must not be re-accepted within protected context | Proof freshness + replay cache |
| Business transfer request | May retry on network failure, without duplicating effects | Idempotency key + unique transaction |
| Server nonce | Protocol-dependent: single or multiple uses within valid window | Nonce policy + proof `jti`/one-time state |

**Do not choose "mark access token as used" as a general replay-prevention approach on OAuth Resource APIs** unless the architecture truly defines access tokens as single-use with all operational impacts evaluated.

## 7. Limiting usage windows at the transport layer

**TLS/HTTPS** protects credentials from eavesdropping and modification over verified connections. However, someone who steals a token from logs or endpoints can establish a valid new TLS connection to the RS.

### 7.1. Three critical connections

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS: token request/response"| A["Authorization Server"]
    C -->|"HTTPS: access token"| R["Resource Server"]
    R -->|"HTTPS + caller authentication: introspection"| A
~~~

Need to protect:

1. **Client–AS:** Client authentication, authorization codes, refresh tokens, and token responses.
2. **Client–RS:** Authorization header containing the access token.
3. **RS–AS:** opaque token being introspected and RS credentials.

Disabling certificate verification or falling back from HTTPS to HTTP when the AS errors **is not a method for maintaining token availability**.

### 7.2. Tokens in URLs are dangerous even with TLS

Do not pass:

~~~http
GET /orders?access_token=<OPAQUE_TOKEN> HTTP/1.1
Host: api.example.vn
~~~

URLs can be recorded in logs, history, analytics, tracing, and link sharing. For Bearer Resource APIs, prefer:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_TOKEN>
~~~

Do not log the Authorization header, token endpoint responses, or introspection bodies.

### 7.3. TTL and TLS answer two questions

- TLS: **Can the credential be read/modified in transit?**
- TTL: **Is the credential still accepted at this point in time?**

If a token was previously exposed, a new HTTPS connection does not stop an attacker from re-presenting it. To reduce replay from a party lacking the key, consider **sender-constrained access tokens**.

## 8. Sender-constrained tokens: reducing replay risk when a token leaks

**Sender constraint** forces the caller to prove possession of the key/certificate bound to the token. In OAuth, two prominent mechanisms are:

- **mTLS certificate-bound access tokens** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)).
- **DPoP-bound access tokens** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)).

### 8.1. mTLS-bound opaque access tokens

The AS can bind a token to a Client certificate; introspection can publish metadata:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "cnf": {
    "x5t#S256": "CERTIFICATE_THUMBPRINT_BASE64URL"
  }
}
~~~

The RS must verify:

1. Token is still active, with matching audience/scope/expiration.
2. Client certificate is presented on an authenticated connection.
3. Certificate thumbprint matches the binding issued by the AS.

A stolen token **where the corresponding private key/certificate is not exposed** will be hard to present validly from another machine.

**However**, if an attacker compromises both the private key or the real endpoint, mTLS binding does not solve all risks. Token lifetime still needs to be bounded reasonably.

### 8.2. DPoP-bound opaque access tokens

DPoP uses a JWT proof signed per request. The access token can still be an **opaque reference token**; the RS retrieves the binding key from AS metadata and verifies the proof.

Resource API example:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The DPoP proof contains information such as:

~~~json
{
  "jti": "c6e8b5d4-7b13-40f0-8ba9-3e0b7d82b6aa",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<BASE64URL_SHA256_ACCESS_TOKEN>"
}
~~~

**This is an illustrative payload**; a real proof must have an appropriate protected header/JWK and be signed. **`ath`** in a resource request binds the proof to the access token by hash; do not copy placeholder values as real proofs.

DPoP helps prevent someone who only steals the access token **without the private key** from using the token in profiles requiring proofs. At the same time, the RS checks **`iat`/`jti`** to prevent old or reused proofs.

### 8.3. Sender constraints do not replace permission checks

A properly signed proof from the Client still does not allow:

- An expired token.
- A revoked token.
- A wrong-audience token.
- Insufficient scope.
- Accessing records/tenants outside permissions.

**Replay prevention and authorization are simultaneous conditions**, not a choice of one or the other.

## 9. How are DPoP proof usage windows limited?

Per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), a DPoP proof contains **`iat`** (issued at) for the server to check freshness. The server defines a **reasonable acceptance window** and can use a **server-provided nonce** when needed.

Example of an internal policy:

~~~text
server_now = 09:03:00 UTC

DPoP proof accepted iat:
  Không quá 90 giây trong quá khứ.
  Không quá 5 giây trong tương lai.

proof.iat = 09:02:30 -> có thể qua kiểm tra thời gian
proof.iat = 09:00:00 -> quá cũ
proof.iat = 09:04:00 -> quá xa tương lai
~~~

**90 seconds and 5 seconds are only examples**, not mandatory RFC windows. Choose based on clock skew, network latency, replay prevention capability, nonce policy, and API risk level.

### 9.1. Do not confuse proof `iat` with token `exp`

~~~text
Access token:
  exp = 09:15:00

DPoP proof cho request #1:
  iat = 09:03:00
  jti = proof-1

DPoP proof cho request #2:
  iat = 09:03:10
  jti = proof-2
~~~

An access token may have 12 minutes remaining, yet a proof from 20 minutes ago must still be rejected if outside the window.

Conversely, a freshly signed proof **cannot revive an expired access token**.

### 9.2. Why isn't `iat` alone sufficient?

An attacker can replay **the exact same proof** multiple times within the 90-second window if the server only checks:

~~~text
abs(server_now - proof.iat) <= 90 seconds
~~~

Every copy still has a valid `iat`. Therefore, **`jti` must be checked as unused** within a scope appropriate to the proof and sender key.

### 9.3. Choosing the window based on threat model

A long acceptance window:

- Easily accommodates Clients with skewed clocks or slow networks.
- Gives stolen proofs extra time to attempt replay if the anti-replay cache fails.

A short window:

- Limits proof age.
- Easily causes rejections with skewed clocks, offline queues, or high-latency requests.

A **DPoP server nonce** can be considered to reduce dependence on the Client's clock and increase freshness control, yet other checks must still be performed.

## 10. `jti` and storage for detecting used proofs

**`jti`** is the DPoP proof identifier. A properly signed proof whose `jti` has already been accepted in the protection context means re-sending that proof may be a replay.

A conceptual replay cache:

~~~text
proof_key = HMAC(cache_secret,
  key_thumbprint || issuer_or_trust_domain || server_context || jti)

replay_cache.put_if_absent(
  key = proof_key,
  expires_at = proof_acceptance_end
)
~~~

Data must be concatenated **unambiguously**, and the cache key designed for the specific DPoP/RS profile. Information like **public key thumbprint, `jti`, issuer/RS context, and acceptance window** must be bound reliably.

### 10.1. Why must put-if-absent be atomic?

Flawed design:

~~~python
if not cache.exists(proof_key):
    cache.put(proof_key, True)
    allow()
~~~

Two concurrent requests can both observe a cache miss and both be accepted.

An **atomic insert-if-absent / unique constraint / CAS** operation at a consistent boundary is required:

~~~python
if not cache.atomic_mark_seen_if_absent(
    proof_key, expires_at=replay_window_end
):
    return reject("replayed_dpop_proof")
~~~

**Freshness checking + marking used must be race-safe**. Do not assume a mutex inside one process suffices when multiple RS instances or regions share traffic.

### 10.2. Replay cache TTL must cover the full acceptance window

Example:

~~~text
Proof iat:             09:00:00
Server accepts proof:  tới 09:01:30 theo policy
First accepted:        09:00:10

Replay-cache expiry phải đủ bảo vệ
tới khi proof không còn được chấp nhận,
không chỉ 5 giây sau lần đầu nhìn thấy.
~~~

If `jti` is deleted after 5 seconds while the proof is still permitted until 09:01:30, an attacker can replay at 09:00:20.

**Rule of thumb:** retain the used-proof marker **at least until the proof can no longer be accepted per policy**, plus any margin needed for distribution/clocks. Every implementation must compute the window and context explicitly.

### 10.3. Proof window differs from access token TTL

An AT has a 15-minute TTL, whereas a DPoP proof is only valid for tens of seconds to a few minutes depending on policy. **Do not keep replay markers around for the entire AT TTL unnecessarily**, nor delete them before the proof's window closes.

TTLs should be independent:

~~~yaml
token_validation:
  access_token_max_ttl_seconds: 900
  introspection_positive_cache_ttl_seconds: 20

dpop_validation:
  max_proof_age_seconds: 90
  allowed_future_skew_seconds: 5
  used_proof_marker_ttl_policy: "until_not_acceptable"
~~~

This configuration only illustrates the idea, **not a standard schema of any framework**.

### 10.4. Replay state data must be trustworthy

- Markers do not need to contain raw DPoP JWTs or access tokens.
- Restrict read/write/delete permissions on state.
- Do not let Clients specify cache keys, TTLs, or namespaces.
- Bound the number of submitted proofs to prevent memory exhaustion.
- If the cache runs out of space or fails to write a required marker, have a policy **not to accept proofs unprotected against replay**, instead of skipping the check.

## 11. DPoP: checks that must not be missed

A DPoP verification flow at the RS cannot merely ask "is `jti` new or old?". At least these profile-appropriate check groups are needed:

| Condition | Protection goal |
|---|---|
| **Valid proof JWT signature** | Proof genuinely created by the private key holder |
| **Valid public key/JWK header** | Do not accept disallowed algorithms/keys |
| **Correct `typ` / JWT profile** | Do not mistake another JWT for a DPoP proof |
| **`htm` = actual HTTP method** | A GET proof cannot execute a POST |
| **`htu` matches target URI** | Proof is for the target endpoint, not used elsewhere |
| **`iat` within window** | Proof is neither too old nor too far in the future |
| **`jti` not reused** | Prevents replaying the same proof |
| **`ath` matches access token** | Proof cannot be attached to a different access token |
| **Key binding `cnf.jkt`** | Proof key matches the issued access token |
| **`nonce` if required by server** | Protects freshness/context per nonce policy |
| **Token active/exp/aud/scope** | Independent OAuth authorization checks |
| **Domain authorization** | Principal is permitted to operate on the object |

### 11.1. `htu` and URLs behind a Gateway

DPoP **`htu`** represents the HTTP target URI **excluding query and fragment** per RFC 9449 mechanics. If the RS sits behind an API Gateway, the backend might see:

~~~text
External: https://api.example.vn/orders/123
Internal: http://orders-service:8080/orders/123
~~~

If the backend compares the proof against the internal URL instead of the external URI verified at the boundary, it can either falsely reject or open paths to mistaken verification.

**The source determining the external URI must be trustworthy**, not just Client-asserted `Host`/`X-Forwarded-*` headers. Gateway and backend must agree on where DPoP proofs are verified and protect forwarded headers.

### 11.2. `htm` and request method

If a proof was signed for:

~~~text
htm = GET
htu = https://api.example.vn/orders/123
~~~

it must not be used for:

~~~text
POST https://api.example.vn/orders/123/cancel
~~~

Even when an access token has broad scope, **a proof unsuitable for the request must be rejected**.

### 11.3. `ath` and opaque access tokens

In a Resource Request using a DPoP access token, **`ath`** is the Base64url encoding of the SHA-256 hash of the presented access token.

~~~text
ath = BASE64URL(SHA256(ASCII(access_token_value)))
~~~

The hash here links the proof to a **specific token**, not for the RS to "decode" the opaque token. The RS still introspects the token to obtain active status, scope, audience, `exp`, and binding metadata.

### 11.4. Do not downgrade DPoP to Bearer

A token issued with **DPoP binding** whose proof is missing/invalid must not be treated by the RS as a Bearer token just because introspection returns `active=true`.

**Sender binding is a mandatory authentication condition of a bound token**, not an optional feature skippable when proof validation fails.

## 12. Server nonces: how are time windows used?

A **server nonce** is a value issued by the AS or RS for the Client to include in the next proof as required. With DPoP, nonces allow the server to enforce a server-controlled freshness policy.

### 12.1. Exchange illustration

~~~mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant R as Resource Server
    C->>R: Request DPoP proof thiếu nonce cần thiết
    R-->>C: DPoP-Nonce + lỗi/challenge phù hợp
    C->>C: Tạo proof mới: htm, htu, iat, jti, ath, nonce
    C->>R: Request với proof mới và nonce
    R->>R: Kiểm tra chữ ký, binding, nonce, iat, jti
    R-->>C: Kết quả nếu được phép
~~~

**Exact response and error formats must conform to RFC 9449 and the endpoint type**. The sequence example only emphasizes the challenge/response.

### 12.2. Nonces must be managed by policy

A nonce design needs to decide:

- Is the nonce generated randomly or via an authenticated structure?
- Is it bound to server/trust domain, Client/key, or time?
- How long is the acceptance lifetime?
- Can the nonce be used across multiple different proofs or only one proof?
- Should server state be stored or cryptographically verified nonces used?
- When rotating nonces, how many generations must be accepted concurrently to avoid race failures?
- How are invalid nonces rejected and new challenges returned?

**Nonce does not automatically mean one-time use**. Some profiles may accept a nonce across multiple requests within a time interval; **`jti` uniqueness** is still needed to prevent replaying the same proof.

### 12.3. Nonce and clock skew

A server nonce can help reduce dependence on an accurate Client clock, as described in RFC 9449. However, if the system still checks `iat` using a time window, the corresponding clock policy must apply.

**Do not allow arbitrary `iat` values simply because a nonce is present**, unless an appropriate server-controlled freshness verification profile exists and is implemented properly.

### 12.4. Do not mix nonces across endpoints

Nonces issued by the **AS** for the token endpoint and nonces issued by the **RS** for Resource APIs can belong to different trust domains.

Do not assume a nonce issued by one endpoint is valid for every endpoint, host, or tenant. Client configuration must track challenge context rather than keeping only one global nonce.

## 13. Time limits of refresh token rotation

A **refresh token** typically lives longer than an access token and is used at the AS token endpoint to request new access tokens. When implementing **refresh token rotation**:

~~~text
R1 ACTIVE
  -> Client refresh thành công
  -> R1 USED
  -> AS cấp R2 ACTIVE

Client hoặc attacker dùng lại R1:
  -> AS phát hiện token đã USED
  -> từ chối và áp chính sách reuse detection
~~~

### 13.1. Lifetime is only one condition

A refresh token still before `exp` can still be rejected because:

- It has already been used/rotated.
- The grant was revoked.
- The family was invalidated.
- Client mismatch.
- Wrong sender constraint.
- Idle timeout or absolute family cap has passed.

**Do not validate refresh tokens solely by `exp` or record TTL.**

### 13.2. Inactivity limits and absolute family lifetime

An illustrative policy:

~~~text
Access token lifetime:        15 phút
Refresh token idle timeout:   7 ngày
Refresh family absolute cap:  30 ngày
~~~

Continuous rotation **must not automatically extend a family past its absolute cap** if policy sets a ceiling. Idle expiration may be updated upon valid refresh, yet the absolute cap and grant permissions must always be evaluated.

### 13.3. Reuse detection must be protected against races

Two nearly simultaneous requests using R1:

~~~text
Request A reads R1 ACTIVE
Request B reads R1 ACTIVE
A creates R2-A
B creates R2-B
~~~

If the AS does not use consistent transactions/CAS/locking, both can independently create valid tokens. **Rotation must consume R1 once, atomically on the same family state**.

### 13.4. Old `USED` tokens may need to be retained

If the AS deletes R1's record immediately, a re-presentation of R1 becomes merely a lookup miss; the AS may lose track of which family it belonged to.

To detect reuse, lineage or tombstones are needed **long enough per the replay-detection policy**, distinct from the access token TTL.

## 14. Time limits do not replace one-time authorization codes

An **authorization code** in the Authorization Code Flow is issued with a short lifetime and may only be exchanged once at the token endpoint.

A code may have:

~~~text
issued_at = 09:00:00
expires_at = 09:02:00
state = UNUSED
~~~

Request A exchanges the code successfully at 09:00:10 → the code becomes **USED**. Request B reusing it at 09:00:11 must be rejected, even though `expires_at` has not arrived.

Must verify:

- Client ID and redirect URI binding.
- PKCE verifier/challenge when applicable.
- Code TTL/expiration.
- Atomic single-use.
- Reuse response per profile.
- Do not log codes in the system.

**Short code lifetime does not replace atomic single-use.** This is a different replay protection case from normal Bearer access tokens.

## 15. Idempotency protects business operations from duplicate retries

Suppose the access token is still valid and the Client executes a funds transfer:

~~~http
POST /payments/transfer HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Idempotency-Key: transfer-req-7f2e
Content-Type: application/json

{"to":"account-b","amount":500000,"currency":"VND"}
~~~

If the Client does not receive a response, it may retry the same request. Without idempotency, the system risks **executing the transaction twice**, even though the token and TLS are both valid.

### 15.1. Distinguishing idempotency from credential replay protection

- **Token replay:** someone else reuses an access token or proof to send requests on their own.
- **Business replay:** the same business action is repeated, possibly from a legitimate Client retrying.
- **Idempotency:** the API recognizes an already-processed operation and does not duplicate side effects.

**Both authorization and idempotency are needed**; do not use idempotency keys in place of Bearer/DPoP proofs.

### 15.2. Idempotency records should bind to context

An illustrative structure:

~~~yaml
idempotency_record:
  key: "transfer-req-7f2e"
  actor_or_client_id: "user-42"
  tenant_id: "tenant-a"
  operation: "POST /payments/transfer"
  normalized_request_digest: "<SHA256_OF_CANONICAL_REQUEST>"
  status: "completed"
  result_reference: "transfer-9842"
  first_seen_at: "2030-01-01T09:03:00Z"
  expires_at: "2030-01-02T09:03:00Z"
~~~

**Do not use a Client-supplied `Idempotency-Key` as authorization to access another principal's result**. The server must bind the key to Client, principal/tenant, endpoint, request content/semantics, and authorization policy.

### 15.3. Atomic business commit

Ensure:

~~~text
Nếu chưa có operation key:
  Ghi nhận operation và thực hiện nghiệp vụ atomically
  Lưu kết quả/dấu vết hoàn thành

Nếu đã có key với cùng nội dung và cùng security context:
  Trả kết quả đã xử lý hoặc trạng thái đã biết
  KHÔNG tạo side effect thứ hai

Nếu key đã dùng với payload khác:
  Từ chối conflict
~~~

Exact operations depend on the database, queue, and API protocol. **Caching HTTP responses only in one instance's memory is insufficient** if the backend has multiple nodes or can crash.

### 15.4. Idempotency TTL is not DPoP TTL

A payment transaction may need to keep duplicate markers longer than the DPoP proof acceptance window. If the idempotency record is purged too early, a legitimate retry after a disconnection could duplicate effects.

**Choose idempotency retention based on retry windows and business invariants**, not access token TTL or `jti` cache TTL.

## 16. Long requests, streaming, and when expiration is checked

A request might start while a token is still valid, yet finish after `exp`.

~~~text
09:14:50  Client bắt đầu upload; token exp=09:15.
09:14:51  RS xác minh token active.
09:15:30  Upload hoàn tất.
09:15:31  Backend chuẩn bị commit dữ liệu.
~~~

Must define **at which points permissions are checked**:

1. **At request start:** suitable for some fast-processing APIs.
2. **Before high-side-effect actions:** recheck permissions/session/conditions when needed.
3. **Periodically during streaming/WebSocket:** require reauthentication or terminate session per policy.
4. **In background jobs:** do not treat an access token checked at job creation as an indefinite permit.

### 16.1. Do not apply one rule to all requests

Handling "token expired mid-request" has no single method mandated by OAuth 2.0 across all Resource APIs.

A short read API can verify at request start; a financial transaction may require status checks before commit and idempotency controls; long streams may need a well-defined refresh/reauthorize mechanism.

**Policy must be explicit and testable**, not assumed that `exp` only matters when the TCP connection starts.

### 16.2. Do not let long-running jobs use one Bearer token forever

A batch job running for hours does not necessarily need an access token living for hours:

~~~text
Scheduler/client identity
  -> xin access token ngắn hạn đúng audience/scope
  -> thực hiện phần công việc được phép
  -> xin token mới khi cần theo grant hợp lệ
  -> dừng khi grant bị thu hồi hoặc policy không cho phép
~~~

For systems acting on behalf of users, obtaining a new token must preserve the proper delegated authorization and actor/subject; do not silently switch to `client_credentials` with broader permissions if the action requires delegated permission.

## 17. Clock skew and time-drift limits

Servers do not always have identical clocks. **Clock skew** can cause an RS to reject tokens/proofs too early or accept them too late.

### 17.1. Three kinds of clocks

~~~text
Authorization Server clock -> issued_at / expires_at
Resource Server clock      -> kiểm tra now < exp, proof.iat
Client clock               -> tạo DPoP proof.iat và refresh schedule
~~~

In addition, databases/Redis may have their own clocks for TTLs. **Not every clock necessarily has the same accuracy**.

### 17.2. Leeway must be controlled

Example proof policy:

~~~text
now - proof.iat <= max_age_seconds
proof.iat - now <= max_future_skew_seconds
~~~

In real implementations, **inclusive/exclusive boundaries**, data types, range limits, and behavior right at the boundary must be defined.

For access token `exp`, positive leeway after `exp` expands the window in which a token can be accepted. If applied, it must have justification, explicit bounds, and awareness of increased replay risk.

### 17.3. Do not arbitrarily increase leeway when encountering errors

Dangerous design:

~~~text
DPoP iat quá cũ?
  -> tăng max_age từ 90 giây lên 1 giờ.

Access token hết hạn?
  -> cho phép thêm 10 phút để tránh lỗi người dùng.
~~~

Widening windows without risk assessment weakens replay protection. Fix clock sync, latency, request queueing, or the Client's ability to generate fresh proofs.

### 17.4. Seconds, milliseconds, and integer overflow

~~~text
proof.iat_seconds = 1893488460
client_now_ms     = 1893488460000
~~~

Directly comparing 1893488460000 with 1893488460 yields severely wrong results. Normalize per schema, reject invalid data types, and use sufficiently wide integers.

## 18. Choosing DPoP proof acceptance times by policy

Do not pick "one minute" just because it is easy to remember. Consider:

- Clock accuracy across Client/RS/AS.
- Network latency and queueing at edge/RS.
- Request frequency and ability to generate fresh proofs.
- Whether a server nonce is present.
- Ability to maintain an **atomic replay cache across all RS instances**.
- Sensitivity of the scope/resource.
- Risk of proofs leaking from Clients or loggers.
- Retry rules and Client behavior when requests receive no response.

### 18.1. Example policy matrix

| Illustrative profile | Proof `iat` window | Allowed future skew | Goal |
|---|---:|---:|---|
| Low-latency internal API | 60 seconds | 5 seconds | High freshness, well-managed clocks |
| Multi-region public API | 120 seconds | 10 seconds | Tolerates measured skew/latency |
| Sensitive API with nonce | Per nonce and profile | Per policy | Tighter server-controlled freshness |
| Mobile on flaky network | Determined from telemetry | Per policy | Avoids overly old proofs from offline queues |

**All numbers are only candidate examples**, not RFC requirements or recommendations for verbatim use. If a proof is too old, the Client can generate a fresh proof when actually making the request; avoid sending pre-signed proofs sitting in a queue too long.

### 18.2. A short window with a broken replay cache is still dangerous

Suppose a proof is valid for 60 seconds while the RS stores `jti` markers for only 5 seconds. An attacker can still replay before the proof expires.

Conversely, a cache marker stored long enough but not shared across two RS instances can still let the same proof pass across two different nodes.

**Freshness and used-marker detection must both be right.**

## 19. Pseudocode for verifying opaque DPoP tokens with time/replay protection

This is pseudocode intended to clarify condition ordering, **not production code or a complete OAuth library**.

~~~python
def validate_dpop_request(request, now_epoch_seconds):
    # HTTPS, trusted route/external URI đã được xác lập.
    if not trusted_https_context(request):
        return reject(400, "secure_transport_required")

    token = parse_dpop_authorization_token(request)
    proof_jwt = parse_single_dpop_header(request)

    if token is None or proof_jwt is None:
        return reject(401, "invalid_token")

    # Không tự coi bearer token là DPoP-bound token.
    info = trusted_as_introspection_or_valid_cache(token)
    if info.is_infrastructure_error:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audience(info.get("aud")):
        return reject(401, "invalid_token")

    # Xác minh profile và chữ ký proof JWT, key/JWK và protected header.
    proof, public_key_thumbprint = verify_dpop_jwt_signature_and_header(
        proof_jwt
    )
    if proof is None:
        return reject(401, "invalid_dpop_proof")

    if public_key_thumbprint != verified_cnf_jkt(info):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htm") != trusted_http_method(request):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htu") != trusted_external_uri_without_query_fragment(request):
        return reject(401, "invalid_dpop_proof")

    if not valid_access_token_hash_binding(proof.get("ath"), token):
        return reject(401, "invalid_dpop_proof")

    iat = proof.get("iat")
    if type(iat) is not int:
        return reject(401, "invalid_dpop_proof")

    max_age = 90
    allowed_future_skew = 5
    if iat < now_epoch_seconds - max_age:
        return reject(401, "invalid_dpop_proof")
    if iat > now_epoch_seconds + allowed_future_skew:
        return reject(401, "invalid_dpop_proof")

    if not valid_server_nonce_if_required(proof, request):
        return challenge_with_dpop_nonce()

    if not valid_bounded_jti(proof.get("jti")):
        return reject(401, "invalid_dpop_proof")

    replay_key = make_secure_replay_key(
        public_key_thumbprint,
        proof["jti"],
        trusted_resource_context(request),
    )
    replay_expiration = determine_end_of_proof_acceptance(
        iat=iat,
        now=now_epoch_seconds,
        max_age=max_age,
        allowed_future_skew=allowed_future_skew,
        nonce_policy=trusted_nonce_policy(),
    )

    try:
        first_use = replay_store.put_if_absent_atomically(
            replay_key, expires_at=replay_expiration
        )
    except ReplayStoreUnavailable:
        return reject(503, "proof_validation_unavailable")

    if not first_use:
        return reject(401, "replayed_dpop_proof")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    return authorize_order_and_respond(request, trusted_principal(info))
~~~

**Mandatory notes when converting to production code:**

- The code chooses a **policy requiring `exp` and `aud`** even though RFC 7662 allows omitting that metadata.
- Proof **`iat`** may be protected under a different nonce policy; the example illustrates time-based freshness.
- DPoP must fully verify JWT profile, signing algorithm, public JWK, key binding, and challenge cases per RFC 9449.
- **`htm`/`htu`** must come from a trusted request, especially with Gateways/rewrites/proxies.
- **`ath`** must strictly follow the Resource Request context presenting a DPoP access token.
- Replay key and expiration must cover the exact proof verification scope; do not concatenate strings loosely in ways prone to collision.
- Markers can be recorded after cryptographic/structural validation passes to reduce DoS; what must be atomic and the order of side effects must be designed per policy.
- **Any failure of a required replay store must never be turned into "temporarily skip checking `jti`"**.
- DPoP does not replace **business idempotency**. A request with a fresh proof can still duplicate business actions without separate controls.

## 20. AS pseudocode issuing short-lived opaque access tokens

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = authenticate_and_validate_grant(request)

    scopes, audiences = authorize_scope_and_resource(
        client=client,
        grant=grant,
        requested_scopes=request.scopes,
        requested_resources=request.resources,
    )

    lifetime_seconds = choose_lifetime_by_risk(
        client=client,
        grant=grant,
        scopes=scopes,
        audiences=audiences,
    )
    if lifetime_seconds <= 0:
        return oauth_error("invalid_request")

    # Token random không thay thế expiration, revocation và sender binding.
    raw_token = csprng_opaque_token(entropy_bits=256)
    token_digest = protected_lookup_digest(raw_token)

    token_record = {
        "digest": token_digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "scopes": scopes,
        "audiences": audiences,
        "issued_at": now_epoch_seconds,
        "expires_at": now_epoch_seconds + lifetime_seconds,
        "status": "active",
        "sender_binding": grant.sender_binding_if_any,
    }

    # Ghi đủ nhất quán trước khi trả token, có thời hạn lưu record riêng.
    token_store.insert_atomically(token_record)

    return oauth_token_response(
        access_token=raw_token,
        token_type=grant.token_type,
        expires_in=lifetime_seconds,
        no_store=True,
    )
~~~

**Token TTL is decided by the AS**, not taken from an arbitrary `expires_in` requested by the Client. If a token is mTLS/DPoP-bound, the AS must genuinely record the binding in state and the RS must verify the proof; do not just add a `"sender_bound=true"` flag.

### 20.1. A new token does not automatically invalidate old tokens

When the Client refreshes and receives AT-B, AT-A still has its own `exp`/state. It may stay active until `exp` or be revoked per policy.

**Do not treat issuing a new token as a guarantee that the old token has lost permissions** unless the AS enforces an explicit replacement/revocation policy.

## 21. Distributed replay cache: consistency matters more than just TTL numbers

A multi-Resource-Server system:

~~~text
                  +--> RS node A --+
Client / Attacker -+                +--> Shared replay state
                  +--> RS node B --+
~~~

Suppose the same DPoP proof is sent simultaneously to A and B.

If each node only has an in-memory cache:

~~~text
Node A: jti chưa thấy -> chấp nhận
Node B: jti chưa thấy -> chấp nhận
~~~

This is a replay-protection failure. A storage mechanism matching the scope over which proofs are permitted is required.

### 21.1. Architectural options

- **Shared atomic cache** with insert-if-absent and expiration.
- **Database unique constraint** by proof key/acceptance window when load allows.
- **Partition/affinity** routing the same key to one verification authority, if routing and failover are guaranteed.
- Dedicated **nonce/replay state service** when multi-region or multi-trust-domain distribution is required.

There is no free lunch among consistency, availability, latency, and cost. In particular, **multi-region eventual consistency** does not by itself guarantee a `jti` is accepted only once.

### 21.2. Races when saving markers

~~~mermaid
sequenceDiagram
    participant X as Attacker/Client
    participant A as RS A
    participant B as RS B
    participant S as Atomic Replay Store
    X->>A: DPoP proof jti=J1
    X->>B: DPoP proof jti=J1
    A->>S: put_if_absent(J1)
    B->>S: put_if_absent(J1)
    S-->>A: inserted=true
    S-->>B: inserted=false
    A-->>X: Có thể tiếp tục xét quyền
    B-->>X: Từ chối proof replay
~~~

If two nodes use independent stores without a single authority or proper synchronization mechanism, both can receive `inserted=true`.

### 21.3. Key TTL and eviction

Do not confuse:

- **Expiration:** deleting markers once past the replay acceptance window.
- **Eviction:** the store deleting markers early due to memory pressure.
- **Outage:** inability to read/write markers.
- **Replication lag:** another node not yet seeing the marker.

If eviction drops a marker early, an old proof can be accepted a second time. Capacity planning, memory policies, and monitoring are needed so replay state is never silently lost.

### 21.4. AS and RS replay caches differ

DPoP proofs used at the **token endpoint** and at a **Resource Server** have different contexts. The AS and RS can have separate replay stores, yet each store must fully cover the endpoints it protects.

Do not assume a `jti` record at `orders-api` can serve as proof for `payments-api` or vice versa; proper namespaces and trust domains must be designed.

## 22. Revocation and introspection cache latency

Opaque access tokens have the advantage that the AS can update status before expiration. However, the RS may cache introspection to reduce latency.

### 22.1. Timeline

~~~text
09:00:00  AS cấp AT-1, exp=09:15:00.
09:04:55  RS introspect AT-1: active=true.
09:04:55  RS cache active trong tối đa 20 giây.
09:05:00  AS revoke AT-1.
09:05:01  Một request tới RS có thể còn được cache cho qua.
09:05:15  Cache hết TTL, RS introspect lại.
09:05:15  AS trả active=false, RS từ chối.
~~~

This is an example; actual latency depends on when the cache entry was created, replicas, and invalidation mechanisms.

### 22.2. Positive cache TTL formula

When introspection returns `exp`:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_by_resource_policy,
        remaining - clock_safety_margin
    )
)
~~~

**Do not cache `active=true` past `exp`**. On every cache hit, current time and request scope/audience/tenant requirements must still be checked.

### 22.3. Context-scoped caching

A conceptual cache key:

~~~text
HMAC(cache_secret, raw_access_token)
+ trusted_issuer_id
+ resource_server_audience
+ tenant_or_policy_context
~~~

Parts must be combined unambiguously. An `active=true` result for **orders-api** is not proof the token may be used at **payments-api**.

### 22.4. Introspection cache does not replace replay cache

- **Introspection cache:** remembers active token/metadata.
- **Replay cache:** remembers already-accepted DPoP proof `jti` values.
- **Idempotency store:** remembers already-processed business operations.

A token may enjoy a valid introspection cache hit while the DPoP proof was already used; **the RS must still reject the proof replay**.

## 23. When the AS or replay store is unavailable

Errors must be classified:

| Failure | What does the system know? | Safe handling |
|---|---|---|
| **AS returns `active=false`** | Token is not confirmed active by AS | RS rejects |
| **AS returns `active=true` with sufficient metadata** | Has data to evaluate authorization | RS checks `exp`/`aud`/`scope`/sender |
| **Introspection timeout / 5xx** | No fresh conclusion | Unexpired verified cache per policy or fail closed |
| **Wrong RS introspection credentials** | RS caller is unauthenticated/unauthorized | Fix configuration, do not treat user token as expired |
| **Wrong AS TLS certificate** | Endpoint cannot be trusted | Do not send token/credentials, fail closed |
| **Replay store cannot write marker** | Cannot prove proof is unused in required scope | Do not bypass anti-replay |
| **Replay marker already exists** | Proof `jti` was already accepted in context | Reject proof |
| **Business store cannot write idempotency** | Cannot guarantee side effect happens once | Do not execute sensitive operation unchecked |

### 23.1. Fail closed does not mean 401 for every error

An infrastructure error may lead to:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

By contrast, a genuinely unaccepted token at the Resource API may lead to:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

For DPoP, error codes and `WWW-Authenticate` challenges follow RFC 9449 rules; do not blindly apply the Bearer scheme to all DPoP errors.

**Core principle:** do not grant access when valid evidence is missing, while distinguishing policy/credential errors from upstream errors.

### 23.2. Protecting against DoS

An attacker can send millions of fake tokens/proofs to fill up the replay store. The system should:

- Check structure/size before storing state.
- Verify signature and necessary conditions before writing expensive markers.
- Apply rate limits per client/key/source appropriately.
- Limit sizes of `jti`, `iat`, JWT header, and payload.
- Put an upper bound on marker TTL.
- Monitor throughput, memory, and quotas.

Do not skip replay protection to solve DoS; design proper capacity and admission control.

## 24. Comprehensive example: opaque DPoP token for a payments API

### 24.1. Context

~~~text
AS:                  https://auth.example.vn
RS:                  payments-api
Client:              payment-web
Access token format: opaque reference
Access token TTL:    5 phút (ví dụ)
Token type:          DPoP-bound
Required scope:      payments:initiate
Replay policy:       kiểm tra iat + jti + nonce khi yêu cầu
Business policy:     idempotency theo transfer operation
~~~

### 24.2. Client requests a token

The AS authenticates the Client/grant per profile; the Client presents a proof so the AS binds the corresponding key to the issued access token. The AS stores metadata:

~~~yaml
opaque_token_state:
  lookup_key: "<HMAC_TOKEN_DIGEST>"
  client_id: "payment-web"
  aud: ["payments-api"]
  scope: "payments:initiate"
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:05:00Z"
  status: "active"
  cnf:
    jkt: "<PUBLIC_KEY_JWK_THUMBPRINT>"
~~~

### 24.3. Client calls API the first time

~~~http
POST /payments/transfer HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JTI_A>
Idempotency-Key: business-transfer-9842
Content-Type: application/json

{"to":"account-42","amount":500000,"currency":"VND"}
~~~

RS:

1. Authenticates token via AS/introspection and policy.
2. Checks token is within lifetime, with valid audience and scope.
3. Verifies DPoP proof signature, `htm`/`htu`, `ath`, key binding.
4. Checks `iat`/`jti`/nonce per policy.
5. Records used `jti` via an atomic mechanism.
6. Verifies object permissions, tenant, and financial rules.
7. Atomically records idempotency/side effect.

### 24.4. Attacker replays verbatim

Attacker resends the same token and **the same proof `JTI_A`**:

~~~text
Token exp chưa tới:            CÓ
DPoP proof iat vẫn trong hạn: CÓ
Proof signature đúng:          CÓ
JTI_A đã được ghi trong cache: CÓ

=> RS từ chối proof replay.
~~~

**Timestamps alone are not enough**; it is the used-`jti` marker that detects replaying the same proof within the window.

### 24.5. Legitimate Client retries after timeout

Client generates a **new** DPoP proof with a different `jti` to retry. Then:

- The new proof may be cryptographically valid.
- The token is still active and authorized.
- Yet transaction **business-transfer-9842** already completed on the first attempt.

**Idempotency** ensures funds are not transferred twice and returns the result/status per contract. **A fresh DPoP proof does not prove this is a new transaction**.

### 24.6. Token expires afterward

At **09:05:00**, the token is rejected due to expiration even if the Client generates a fresh proof, an unused `jti`, and a valid nonce. To continue, the Client must request a new access token under a valid grant.

## 25. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| **Short TTL = one-time token** | Ignores replay within lifetime | Distinguish Bearer reuse from one-time proofs/credentials |
| **Only checking that access token record exists** | Expired/revoked tokens remain active | Logical `exp` + status/grant policy |
| **Introspection cache TTL equals token lifetime** | Revocation becomes visible too slowly | TTL bounded by `exp` and revocation budget |
| **Checking only DPoP `iat`, skipping `jti`** | Proof replayed within the same window | Atomic replay marker |
| **`jti` marker expires before the proof** | Proof gets re-accepted | Marker TTL covers until proof is no longer valid |
| **Separate in-memory replay cache per node** | Replay across multiple RS nodes | Shared authority/atomic mechanism |
| **Non-atomic GET then SET** | Two requests both pass | Atomic insert-if-absent/CAS |
| **Nonce present = automatic one-time use** | Accepts proofs with duplicate `jti` | Nonce policy + replay detection |
| **DPoP `htm`/`htu` unchecked** | Proof for another API reused | Verify method/target URI |
| **Skipping `ath`** | Proof can be attached to wrong token | Verify hash binding |
| **Not checking `cnf.jkt`** | Proof from unrelated key accepted | Check AS-issued key binding |
| **Fallback from DPoP to Bearer** | Drops proof-of-possession | Do not downgrade |
| **Trusting Client-sent `X-Forwarded-Proto`/`Host`** | Wrong `htu` comparison or spoofing | Trusted Gateway metadata |
| **Token right audience but wrong scope** | Privilege escalation | Independent authorization |
| **Token right scope but wrong tenant** | BOLA/IDOR | Domain ownership check |
| **Letting tokens live infinitely for skew** | Widens replay window | Sync clocks, bounded leeway |
| **Confusing milliseconds and seconds** | Tokens/proofs live far too long | Strict schema/validation |
| **Keeping raw tokens in logs** | Others gain credentials to replay | Redaction + incident response |
| **Using new proof to retry payment without idempotency** | Duplicate side effects | Idempotency + transaction |
| **Using idempotency key instead of OAuth auth** | Strangers access others' results | Bind principal/tenant/request |
| **USED refresh token accepted during open grace** | Replay of stolen RT | Strict rotation/reuse detection |
| **Not retaining RT lineage** | Cannot detect reuse of old tokens | Appropriate family/tombstones |
| **AS outage permits unverified tokens** | Fail open | Only use valid cache or reject |
| **Replay store failure skips `jti`** | Fake/replayed proofs pass | Fail closed and monitor |
| **Accepting tokens via URL query** | Credentials leaked in logs/history | Authorization header over TLS |

## 26. Test matrix for limiting usage windows and replay

| Scenario | Expected result |
|---|---|
| Valid Bearer token, `now < exp`, `active=true` | Passes time check; proceed to authorization |
| **`now = exp`** | Rejected |
| `now > exp` | Rejected |
| Token revoked before `exp` | Rejected once RS receives new status |
| AS cleanup hasn't purged expired record yet | Still `active=false` |
| Short-TTL token replayed before `exp` | Can still be used if Bearer-only; additional defense layers required |
| Wrong-audience token still within lifetime | Rejected |
| Missing-scope token still within lifetime | Operation rejected |
| Right-scope token on wrong tenant | Rejected per domain policy |
| Introspection missing `exp` when RS requires `exp` | Rejected per contract |
| Introspection cache has entry yet `now >= exp` | Rejected |
| Cache TTL larger than remaining token lifetime | TTL is clamped |
| AS introspection timeout, cache expired | Fail closed, infrastructure error |
| AS introspection 401 due to RS credentials | Do not infer user token expired |
| DPoP proof `iat` too old | Proof rejected |
| DPoP proof `iat` too far in future | Proof rejected |
| DPoP proof `iat` in window, `jti` unseen | May pass replay step |
| DPoP proof `iat` in window, `jti` seen | Replay proof rejected |
| Two requests with same `jti` hit one RS | At most one atomic insertion succeeds |
| Two requests with same `jti` across two RS nodes | Duplicates rejected within trust boundary |
| Replay store evicts marker early | Test catches re-acceptance risk |
| Replay store unavailable | Anti-replay check not skipped |
| Proof has invalid signature | Rejected |
| Validly signed proof with wrong `htm` | Rejected |
| Validly signed proof with wrong `htu` | Rejected |
| Proxy alters external URI | Verify trusted metadata, do not trust Client headers |
| Proof `ath` mismatches access token | Rejected |
| Proof key mismatches `cnf.jkt` | Rejected |
| Nonce required yet missing/wrong | Challenged/rejected per RFC/profile |
| Nonce still valid yet `jti` already used | Replay proof rejected |
| AS nonce mistakenly sent to different RS context | Rejected if outside policy |
| DPoP token sent under Bearer scheme | Sender binding not downgraded |
| mTLS-bound token presents wrong certificate | Rejected |
| mTLS-bound token right cert yet past `exp` | Rejected |
| Already-USED refresh token before expiration | No refresh; reuse policy |
| Refresh token rotation two concurrent requests | At most one rotation succeeds |
| Refresh family past absolute lifetime | No new credentials issued from family |
| Already-exchanged authorization code before `exp` | Not exchanged a second time |
| Transfer retry with same idempotency key/payload/actor | No duplicate transfer |
| Retry same key with different payload | Conflict/rejected |
| Retry another user's key | No leaked results or permissions |
| Payment retry with fresh DPoP `jti` | Valid auth must not cause double charge |
| Streaming request outlives `exp` | Behavior per re-authentication/commit policy |
| Client disconnects before response | Handle retry safely without widening replay window |
| Token appears in proxy logs | Redaction test detects and remediates |
| DPoP `iat` sent in milliseconds | Detects wrong schema/unit |
| Clock skew exceeds policy | Do not loosen bounds uncontrollably |
| Multi-region failover loses replay markers | Do not silently allow replay; alert and handle |

### 26.1. Boundary testing with fake clock

~~~text
token_exp = 1893489300
proof_iat = 1893488460

Token:
  now = token_exp - 1 -> chưa hết hạn
  now = token_exp     -> hết hạn
  now = token_exp + 1 -> hết hạn

DPoP proof age policy (ví dụ 90 giây):
  now = proof_iat + 89 -> trong cửa sổ
  now = proof_iat + 90 -> xét đúng inclusive policy
  now = proof_iat + 91 -> ngoài cửa sổ
~~~

Use a **fake clock** to test boundaries, not random sleeps or relying on the developer machine's wall-clock.

### 26.2. DPoP concurrency test

~~~text
Given:
  Proof P has valid signature, binding, htm, htu, ath.
  P.iat is within accepted time window.
  P.jti = J-42 has never been seen.

Run:
  100 concurrent requests, all presenting proof P.
  Route requests across several RS instances.

Expect:
  At most one proof replay marker insertion succeeds
  in the protected replay domain.
  Other identical proofs are rejected.
  No forbidden business side effect occurs.
~~~

If a test runs only on a single RS process with an in-memory map, it does not prove replay protection across a multi-node deployment.

### 26.3. Expiration and revocation test

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as RS
    participant A as AS

    C->>R: Token AT, proof J1
    R->>A: Introspection AT
    A-->>R: active=true, exp=T
    R->>R: Xác minh proof và ghi J1
    Note over A: AT bị revoked trước T
    C->>R: Token AT, proof J2 mới
    R->>R: Kiểm tra cache status còn TTL
    Note over R: Sau cache expiry/invalidation
    R->>A: Introspection AT lại
    A-->>R: active=false
    R-->>C: Từ chối
~~~

**A fresh proof does not make a revoked token valid**. If the RS still holds an active cache prior to revocation, the stale window must be bounded per policy.

## 27. Checklist for implementing usage window limits

- [ ] Correctly identify the **object being replayed**: access token, refresh token, proof, or business request.
- [ ] Do not treat a short-lived Bearer access token as a one-time token.
- [ ] AS issues access token TTLs based on risk, scope, audience, and Client/grant.
- [ ] AS stores absolute `expires_at`; introspection checks logical expiration.
- [ ] RS rejects tokens when **`now >= exp`** per time policy.
- [ ] Distinguish **`expires_in`**, **`exp`**, **`iat`**, and record TTL.
- [ ] If introspection omits `exp`, have a clear handling contract rather than defaulting to forever.
- [ ] RS checks `active`, token class, audience, scope, and domain authorization.
- [ ] Positive introspection cache TTL does not exceed remaining lifetime.
- [ ] Revocation latency and cache stale window are measured and monitored.
- [ ] When AS is unavailable without a valid unexpired cache, fail closed.
- [ ] All flows carrying credentials use TLS with endpoint verification.
- [ ] Never put tokens into URLs, logs, traces, or exceptions.
- [ ] When strong Bearer anti-replay is needed, evaluate DPoP/mTLS-bound access tokens.
- [ ] Do not downgrade sender-constrained tokens to Bearer when proof fails.
- [ ] DPoP proofs have signature/JWK/header/profile verified.
- [ ] Verify DPoP `htm`, `htu`, and `ath` against actual request/token.
- [ ] Verify key thumbprint matches the AS-issued binding.
- [ ] Verify proof `iat` and future skew per approved policy.
- [ ] If using DPoP nonces, apply proper issuer/server context and freshness policy.
- [ ] Valid nonce does not replace `jti` replay detection when required.
- [ ] Replay cache uses atomic insert-if-absent or equivalent guarantee.
- [ ] Replay markers live at least through the entire proof acceptance window.
- [ ] Multi-node/region deployments never allow the same `jti` to be accepted in multiple places.
- [ ] Store outages/evictions do not cause the RS to skip replay checks.
- [ ] Refresh token rotation has `USED` state, family, and reuse detection.
- [ ] Authorization codes are consumed once atomically.
- [ ] Sensitive business POSTs have idempotency bound to principal, tenant, and payload.
- [ ] Idempotency record retention follows business needs, not DPoP proof TTL.
- [ ] Long requests, streaming, and jobs have permission re-check policies.
- [ ] Synchronize clocks and test seconds/milliseconds.
- [ ] Alert on replay spikes, `jti` conflicts, nonce errors, and revocation lag.
- [ ] Test boundary timestamps, concurrency, failover, and infrastructure outages.

## 28. Review questions

1. Does **limiting usage windows** equate to **single-use replay prevention**?
2. Why can a Bearer access token with a 1-minute TTL still be replayed before `exp`?
3. What does a high-entropy opaque token protect against, and what does it not protect against?
4. How do expiration, revocation, and refresh token rotation differ?
5. Why can an access token be used multiple times while an authorization code is single-use?
6. In introspection, what roles do `active` and `exp` play?
7. If an introspection response omits `exp`, can the RS treat the token as having no expiration?
8. Can record TTL in Redis replace logical `expires_at`?
9. Why can an access token leaked via logs still be used over a new HTTPS connection?
10. What risk does a sender constraint prevent when only the access token leaks without the private key?
11. What is **`iat`** inside a DPoP proof used for?
12. Why is checking `iat` within a 90-second window insufficient to stop the same proof from being resent?
13. What do **`jti`** and the replay cache prevent?
14. Why must the replay cache write markers **atomically**?
15. How should the TTL of a `jti` marker relate to how long the proof can still be accepted?
16. Is a server-provided nonce always one-time?
17. Can an AS nonce and an RS nonce be used interchangeably?
18. Why must DPoP verify `htm` and `htu`, not just the signature?
19. How does **`ath`** link a DPoP proof to a token?
20. What is **`cnf.jkt`** in opaque access token metadata used to check?
21. Why must a DPoP-bound token never fall back to Bearer?
22. Does a valid mTLS certificate permit an expired token to be used?
23. If two RS nodes use separate in-memory replay caches, what risk arises?
24. How does early Redis eviction of a `jti` marker differ from timely expiration?
25. When the replay store is unavailable, why shouldn't proofs pass without checking?
26. If the AS revokes a token while the RS still holds a positive `active` cache, what time limit applies?
27. Can a Client retrying a transfer with a fresh DPoP proof cause the transaction to execute twice?
28. Why must an idempotency key be bound to principal/tenant/payload?
29. Can a refresh token still before `exp` yet already `USED` be refreshed again?
30. What policy is needed for a request that starts before access token `exp` but commits after `exp`?
31. How can clock skew and leeway expand the replay window?
32. Why is testing `now=exp` important?
33. Which metrics indicate rising proof replay or refresh token reuse?
34. How do you distinguish an AS timeout error from a token confirmed inactive?
35. What minimum conditions must hold before an RS allows a sensitive operation?

**Remember:** **Limiting usage windows** shrinks the period during which a credential or proof can be accepted, yet **does not automatically ensure a token/proof is single-use**. With **opaque Bearer access tokens**, the AS manages expiration and revocation; the RS verifies via introspection, checks `exp`/scope/audience, and avoids caching `active` too long. With **DPoP**, combine **signature, key binding, `htm`/`htu`, `ath`, `iat`, `jti`, and `nonce` when required**; the replay store must be **atomic with retention covering the window**. With **refresh token rotation** and **authorization codes**, one-time state is required. With **business operations**, independent **idempotency** is needed. TLS, short lifetimes, sender constraints, revocation, and failing closed combine into a layered replay defense strategy.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, access tokens, refresh tokens, `expires_in`, and authorization code rules.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token usage, leak prevention, and replay.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `exp`, scope, audience, and protecting the introspection endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): invalidating tokens before expiration.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based sender constraints.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, `jti`, `iat`, `htm`/`htu`, `ath`, nonce, and token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token replay prevention, rotation, and OAuth security controls.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): meaning of `iat`, `exp`, and JWT timestamps.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes with PKCE.
