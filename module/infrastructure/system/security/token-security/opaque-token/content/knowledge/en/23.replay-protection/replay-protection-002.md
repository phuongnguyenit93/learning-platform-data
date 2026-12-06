# Token Reuse

## 1. Is token reuse necessarily a replay attack?

In OAuth 2.0, **replay** is when a previously seen credential or authentication proof is re-presented in a context where the holder is not authorized, in order to create a new request or re-execute an action. However, **not every reuse of an access token is an attack**.

With a **Bearer access token**, the authentication model itself is: whoever holds the token string can present it to the Resource Server (RS) to access resources. A legitimate OAuth client typically uses **the same access token across dozens or hundreds of requests** until the token expires, is revoked, or a decision is made to issue a new token.

Example of normal operation:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
~~~

A few seconds later, the client still uses that token:

~~~http
GET /api/orders/124 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
~~~

**This is not a replay attack simply because the access token value is repeated.** OAuth 2.0 and RFC 6750 do not by default require a Bearer access token to be used only once.

On the contrary, if an attacker obtains the string `ot_c7A...opaque-example` from logs and sends requests using that token, this action is **unauthorized credential reuse**. With pure Bearer tokens, the RS cannot distinguish a legitimate request from a token thief's request **just by comparing the token string**.

| Scenario | Should it be blocked for "token reuse"? | Reason |
| --- | --- | --- |
| Legitimate browser sends multiple GETs with the same Bearer token | **No** | This is normal access token usage |
| Client retries GET due to unstable connection | **Not by default** | Retry may be valid; token and policy must still be checked |
| Another party copies the Bearer token and calls the API | **Replay/credential theft risk** | Requires theft prevention, sender constraining, monitoring, and revocation |
| Client resends the exact same already-used DPoP proof | **Must be detected/rejected per DPoP policy** | Proof has a `jti` and freshness limit, not an infinitely replayable credential |
| Old refresh token is reused after rotation | **Sign of replay/compromise** | AS must detect and apply token family policy |
| Identical HTTP POST "create order" is retried | **Side effects must be controlled** | This is also a business idempotency issue, not just OAuth |

**Core message:** distinguish **legitimate token reuse**, **token theft/replay**, **proof replay**, **refresh-token replay**, and **request replay causing duplicate business operations**. Each type has its own defense mechanism.

This lesson belongs to the **Replay protection** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, tied to opaque access tokens, introspection per RFC 7662, scope, audience, expiration, revocation, caching, Bearer token protection, and fault tolerance. The goal is to design systems that do not mistake legitimate reuse for an attack, while not assuming an active token is safe when copied.

## 2. Concepts to separate clearly

| Concept | Evidence seen by RS/AS | Primary defense |
| --- | --- | --- |
| **Bearer token reuse** | Same token across multiple requests | Allow within lifetime, always verify policy |
| **Stolen-token replay** | Valid token presented by an unauthorized party | Protect credentials, sender-constraining, detection/revocation |
| **DPoP proof replay** | Same `jti`/proof or proof invalid for `htm`/`htu`/`ath` | Verify signature, request/token binding, and replay store |
| **Refresh token replay** | Rotated or revoked refresh token reappears | Refresh-token rotation and reuse detection, sender-constraining when supported |
| **Authorization code replay** | Already-exchanged authorization code is exchanged again | Single-use authorization code, client/redirect URI binding, and PKCE |
| **Business operation replay** | Same POST/PATCH or message creates duplicate effects | Idempotency key, transaction, uniqueness, concurrency policy |
| **Captured HTTP request replay** | Copying multiple headers/body of an old request | If Bearer-only: hard to distinguish; use per-request proof or nonce, control side effects |

**OAuth scope** limits **what kinds of operations** can be performed. **Audience** limits **which RS the token was issued for**. **Expiration** and **revocation** limit **how long the token can be accepted**. These defense layers reduce replay impact but **do not themselves prove the request was sent by the original token holder**.

### 2.1. Two credentials often confused

- **Access token:** Used by the Client with the RS to call APIs. A Bearer access token is normally legitimately reused many times.
- **Refresh token:** Used by the Client at the AS token endpoint to request a new access token. When the AS uses rotation, the old refresh token can become invalid immediately after one successful exchange.

Do not apply a "single-use access token" policy to every API simply because refresh tokens use rotation. Doing so can break normal clients, increase load on the token endpoint, and fail to address the root cause of token theft.

## 3. Attack model: how do others obtain the token?

Suppose:

- AS: `https://auth.example.com`.
- Orders RS: `https://api.example.com/orders`.
- Opaque access token `T1` has `scope=orders.read orders.write`, `aud=Orders`, and has not expired.
- Legitimate client holds the token to send `Authorization: Bearer T1`.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp pháp
    participant Leak as Log / Browser / Proxy
    participant A as Kẻ tấn công
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T1, GET /orders/123
    C-->>Leak: T1 bị lộ do lỗi lưu/log/redirect
    A->>Leak: Lấy được T1
    A->>RS: Bearer T1, PATCH /orders/123
    RS->>AS: Introspect T1
    AS-->>RS: active=true, aud=Orders, scope=orders.read orders.write
    Note over RS: Bearer thuần túy không chứng minh ai đang giữ T1
    RS->>RS: Kiểm tra scope, ACL, policy và anomaly controls
    RS-->>A: Từ chối hoặc có nguy cơ chấp nhận theo quyền token
~~~

**Opaque token confidentiality does not automatically prevent copying:** the string contents are unreadable, but an attacker does not need to read them to re-present the token.

Common leak surfaces:

1. **Plaintext HTTP or misconfigured TLS:** tokens are eavesdropped or sent to a rogue server.
2. **Reverse proxy, APM, tracing, debug logs:** the `Authorization` header is logged verbatim.
3. **URL query `access_token=...`:** credentials enter history, referrers, analytics, or access logs.
4. **XSS or compromised JavaScript libraries:** malicious code reads tokens accessible to the browser app or sends requests under the current session.
5. **Compromised device/host:** tokens in config files, crash dumps, memory, shell history.
6. **HTTP redirects or global HTTP headers:** the client automatically sends credentials to origins outside the trust list.
7. **Queues, events, or support tickets:** the application copies raw Bearer tokens into other systems.

If an attacker only has a sufficiently privileged token, **client authentication at the token endpoint does not prevent the attacker from presenting the token to the RS**. A client secret protects obtaining tokens in some grants, but does not turn a Bearer access token into proof-of-possession.

### 3.1. Replay at the right audience differs from wrong-audience use

An Orders token sent to the Payments API must be rejected for **wrong audience**, even if still `active:true`. This is a good constraint that reduces the exploitation surface.

However, if a stolen token is sent to the **Orders API itself**, the audience check may still pass. Other measures are needed to reduce the attacker's chance of success or shorten the abuse window.

### 3.2. Record-level permissions do not completely solve replay

If `T1` represents `user-42`, the RS must still check whether this user can modify order 123. ACL/BOLA/tenant checks prevent accessing orders outside permissions, but **an attacker using a stolen token may also be seen by the RS as user-42** when Bearer does not constrain the sender.

Therefore ACLs are mandatory, but **do not replace credential binding or protecting tokens from exposure**.

## 4. Do opaque access tokens and introspection automatically prevent replay?

**No.** RFC 7662 Token Introspection tells the RS whether a token is active and can provide metadata such as scope, audience, issuer, client, and expiration. It does not itself say the token is being presented by the subject who held it the first time.

Request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Illustrative response:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

In RFC 7662, `active` is the required Boolean field in a successful introspection response; the remaining fields are **optional per the standard**, though they may be required under an AS–RS contract.

If two requests use the same `T1` while the token is still valid, the AS typically returns `active:true` for both. That is **correct for introspection**, and does not mean the AS detected who sent the request.

### 4.1. Do not use introspection count as a replay counter

A token may be introspected multiple times by multiple RS instances due to cache misses, autoscaling, retries, or network recovery. Banning a token after the first introspection will break legitimate requests.

Do not implement:

~~~text
if introspection_count(token) > 1:
    revoke(token)                 # SAI cho Bearer access token thông thường
~~~

Similarly, **same IP** or **changed IP** is insufficient to confirm whether a caller is legitimate or an attacker. NAT, mobile networks, proxies, and failover can change IPs; many users can share an IP.

### 4.2. Layers where introspection still helps mitigate replay impact

The RS must verify:

- `active` is **exact Boolean `true`**; revoked/expired/disabled tokens must not be granted access.
- **Trusted issuer** and **expected audience** per configured contract, never guessed from token text.
- **Granted scope** and business permissions on the record.
- `exp`/`nbf` when required by policy and metadata is provided; never cache results past expiration.
- **Sender constraints** such as DPoP or mTLS when the token was issued with such binding.

An introspection response with `active:true` missing a contract-required field **must not be used to infer missing permissions**. If the AS implements audience-aware introspection by RS caller, that guarantee must be tested; RFC 7662 does not mandate this mechanism across every AS.

## 5. Why can't pure Bearer distinguish a thief?

Suppose two identical requests:

~~~http
POST /api/orders/123/confirm HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
Content-Type: application/json

{"confirm":true}
~~~

If both the legitimate client and the attacker have the Bearer token string, the RS **has no additional cryptographic proof** to know which request was sent by the right device. User-Agent/IP/geography, timing, or request patterns can help detect anomalies, but are not equivalent to a proof binding the token to a private key held only by the legitimate client.

Hence there are three directions:

1. **Reduce the likelihood of token exposure:** TLS, no logging, browser/BFF protection, controlling secrets and redirects.
2. **Reduce the value of an exposed token:** minimal scope/audience, short lifetime, revocation, and appropriate introspection TTL.
3. **Constrain the sender or request:** DPoP, mTLS-bound access tokens, and proofs with nonce/`jti` when supported by the protocol.

An opaque-format token can still be **sender-constrained**. Opaque and Bearer are **two different axes**: opaque refers to string format/readability; Bearer refers to how the token is presented. When using DPoP or mTLS, token usage rules change according to the binding, even though the token value remains opaque.

## 6. DPoP: per-request proof to limit token replay

**RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** describes how a client uses an asymmetric key pair to create a **DPoP proof JWT**, proving the sender possesses the private key associated with the issued access token.

Illustrative flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client có private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo key pair và DPoP proof cho token request
    C->>AS: Token request + DPoP proof
    AS->>AS: Validate DPoP, ràng buộc public key
    AS-->>C: Access token type DPoP (có binding)
    C->>C: Tạo DPoP proof mới cho GET Orders
    C->>RS: Authorization: DPoP token + DPoP: signed proof
    RS->>RS: Verify token, public-key binding, htm/htu/iat/jti/ath
    RS-->>C: Đáp ứng nếu token và request policy đều hợp lệ
~~~

With a DPoP-bound access token, the Resource Server typically receives:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP ot_k92...dpop-bound-token
DPoP: eyJ...signed-proof-jwt
~~~

**Do not** replace `Authorization: DPoP` with `Authorization: Bearer` and drop the `DPoP` proof if the AS issued the token to be used under DPoP. The RS must verify the token type/binding per protocol; having just the access token string is not enough.

### 6.1. What does a DPoP proof JWT carry?

**Illustrative** payload example of a DPoP proof for a request:

~~~json
{
  "jti": "8c6b2b9a-2a74-40e0-9f98-f6a0a02d8b22",
  "htm": "GET",
  "htu": "https://api.example.com/api/orders/123",
  "iat": 1893455200,
  "ath": "example-base64url-hash-of-access-token"
}
~~~

The signed JWT header has `typ: "dpop+jwt"`, an allowed signing algorithm, and the public JWK used to verify the signature. Important claims:

| Claim | Meaning | Risk when not verified |
| --- | --- | --- |
| `jti` | Unique identifier of the proof | An already-used proof may be accepted repeatedly |
| `htm` | Actual HTTP method | A proof for GET gets redirected to POST |
| `htu` | Target resource URI per DPoP rules | A proof for API A gets used at API B |
| `iat` | Time the proof was created | Old proofs can be replayed for too long |
| `ath` | Hash of the access token, used with protected resource requests | A proof for another token gets reused |
| `nonce` | Server-provided nonce when applicable | Fails to enforce the server's freshness policy |

**Note:** `ath` applies to DPoP proofs sent to the **Resource Server with an access token**, not every DPoP proof at every endpoint has `ath`. Requirements differ across token request, protected resource request, and refresh flows; the RS must follow RFC 9449.

`htu` must be compared using **DPoP URI rules**, not arbitrarily compared against a raw URL built from untrusted `X-Forwarded-*` headers. Query and fragment parts are handled per standard rules, and the RS must use the actual address/method determined through proxy trust configuration.

### 6.2. DPoP binding does not come from token text

With an opaque DPoP-bound access token, the AS can store the public-key thumbprint in the Token Store and provide the binding to the RS via introspection per contract (for example `cnf.jkt` metadata when supported by the profile).

The RS must verify that **the DPoP proof's public key matches the key attached to the access token by the AS**, in addition to verifying the proof signature. If only a self-signed proof is checked without binding it to the token, an attacker with a stolen access token can generate a new key pair and sign proofs.

~~~text
Token Store:
  token_id: tok-901
  token_type: DPoP
  binding: public_jwk_thumbprint_A
  audience: Orders API
  scopes: [orders.read]

Attacker có opaque access token nhưng chỉ có private_key_B:
  proof ký bởi key_B có chữ ký hợp lệ
  nhưng thumbprint_B != thumbprint_A
  => REJECT
~~~

### 6.3. DPoP does not stop every business-operation replay

DPoP prevents someone **holding only the access token string** from using the credential with another key's proof. However:

- An attacker who steals **both the private key and the access token** can still create new proofs.
- XSS running in a browser can use the signing function or cause the application to send requests, even if the key cannot be extracted.
- A valid request with a valid proof can still be **resent under a new proof** if an attacker controls the client; DPoP does not replace business idempotency.
- Replay of an old proof must be blocked using `jti`/freshness; verifying the signature alone is not enough.

Thus DPoP is **an additional defense layer**, not a replacement for scope, audience, expiry, revocation, rate limits, ACLs, or deduplication rules.

## 7. Verifying DPoP proofs on the Resource Server

When using DPoP, the RS must verify **both the access token and the current request's proof**. A conceptual pipeline:

~~~mermaid
flowchart TD
    R[Request mang DPoP access token và proof] --> P{Token đã được xác minh?}
    P -->|Không| E401[401 / từ chối token]
    P -->|Có| B{Token có key binding?}
    B -->|Không đạt contract| E401
    B -->|Có| SIG{Proof signature, typ, alg, JWK hợp lệ?}
    SIG -->|Không| EPROOF[Reject invalid DPoP proof]
    SIG -->|Có| CONTEXT{htm, htu, ath, iat, nonce đúng request?}
    CONTEXT -->|Không| EPROOF
    CONTEXT -->|Có| K{Proof key khớp token binding?}
    K -->|Không| EPROOF
    K -->|Có| JTI{jti đã được sử dụng trong cửa sổ?}
    JTI -->|Có| EPROOF
    JTI -->|Chưa: ghi atomic| POL{Audience, scope, ACL hợp lệ?}
    POL -->|Không| E403[403 hoặc 401 theo lỗi cụ thể]
    POL -->|Có| OK[Xử lý request]
~~~

Detailed ordering and error classification can vary by framework, but **Authentication must not be granted when a mandatory check is missing**.

### 7.1. DPoP validator checklist

A DPoP-supporting RS must verify:

1. **Access token:** Token was issued with an AS-approved binding, is active, has matching issuer/audience, and is not expired/revoked.
2. **Proof JWT:** Header `typ` matches DPoP; allowed signing algorithm; valid signature; reject `alg=none` or disallowed keys/algorithms.
3. **Public key:** Public JWK in proof is valid and its thumbprint **matches the access token binding**.
4. **HTTP method:** `htm` matches the request's method at the RS per standard rules.
5. **HTTP target URI:** `htu` matches the target URI per DPoP, without trusting `Forwarded`/`X-Forwarded-Host` headers not verified by the gateway.
6. **Token hash:** For protected resource requests, `ath` matches the hash of **the exact presented access token**, not a value from the request body.
7. **Freshness:** `iat` is within the allowed time window; use trusted server time.
8. **Nonce if applicable:** `nonce` is valid per policy issued by the AS/RS.
9. **Replay uniqueness:** `jti` has not been previously accepted within the freshness window **within the right validation scope**, performing safe deduplication recording.
10. **Business permissions:** Scope/audience alone is insufficient; verify ownership, tenant, object state, and idempotency of side effects.

**A DPoP proof with a valid signature that is reused with the same `jti` must still not be treated as fresh.** If the system only parses the JWT and checks the access token's `exp`, it has not implemented proof replay protection.

### 7.2. Illustrative pseudocode

~~~text
function verify_dpop_resource_request(request):
    token = extract_one_access_token_from_dpop_authorization(request)
    proof = extract_one_dpop_proof(request)

    token_info = validate_opaque_token_via_trusted_introspection(token)
    require token_info.active is Boolean true
    require token_info belongs_to_this_issuer_and_audience
    require token_info has_dpop_key_binding

    jwt = parse_dpop_proof_without_trusting_claims(proof)
    require allowed_algorithm_and_typ(jwt)
    require valid_signature_with_embedded_public_jwk(jwt)
    require thumbprint(jwt.public_jwk) == token_info.bound_jwk_thumbprint
    require jwt.htm == request_effective_method
    require matches_dpop_htu_rules(jwt.htu, effective_resource_uri)
    require jwt.ath == base64url(sha256(ascii_bytes(token)))
    require jwt.iat within_server_time_freshness_window
    require nonce_policy_satisfied_if_required(jwt)

    replay_key = binding_scoped_replay_key(
        verified_key_thumbprint, jwt.jti, replay_domain
    )
    require replay_store.atomic_insert_if_absent(
        replay_key, ttl=freshness_retention_window
    )

    require token_info has_required_scope_for_endpoint
    require caller_authorized_for_requested_resource(token_info, request)
    return authenticated_caller(token_info)
~~~

This is **pseudocode**, not the entire RFC 9449 algorithm or a directly runnable implementation. One must read profile/interop requirements when integrating, especially handling nonces, effective URI, clock skew, DPoP at the AS token endpoint, and determining the `jti` replay domain.

When using opaque access tokens, do not decode the token yourself to obtain `cnf`. The RS must obtain key binding from a **trusted source**, such as introspection metadata per the AS–RS contract.

## 8. Replay store: why is check-then-set unsafe?

If the same proof reaches two RS instances almost simultaneously, a simple per-process cache may fail to detect it:

~~~text
Request proof P, jti=J đến RS-A và RS-B đồng thời.

RS-A: get(J) -> chưa có.
RS-B: get(J) -> chưa có.
RS-A: set(J), cho qua.
RS-B: set(J), cho qua.
~~~

Similarly, a single instance with two threads checking independently can encounter a race. **An atomic test-and-insert operation is required**, not sequential `GET` then `SET`.

### 8.1. Using a unique key + atomic operation

Conceptual example with a shared store supporting an operation equivalent to Redis `SET NX EX`:

~~~text
key = "dpop:jti:" + encode(
    HMAC_SHA256(replay_store_key, issuer_id + key_thumbprint + jti)
)

inserted = shared_store.SET(
    key, "seen", only_if_absent=true, expire_seconds=policy_window
)

if not inserted:
    reject_replayed_proof()
~~~

This is **pseudocode equivalent to an atomic cache command**, not an exact Redis API. Input sizes must be bounded, proofs validated before creating keys/consuming memory, and keys protected from attacker-controlled unbounded cardinality.

**Key takeaway:** the anti-replay key scope must match the protection boundary. If a proof is required to be single-use across an entire resource server group, **every instance that can receive the same proof** must query the same uniqueness state or equivalent consistency mechanism. Per-pod local caches do not provide cross-pod uniqueness.

### 8.2. `jti` retention window must match freshness

The RS only accepts proofs whose `iat` falls within a **short bounded time window**. The replay store retains `jti` at least long enough so an accepted proof **cannot be re-accepted while it still satisfies the freshness/nonce policy**.

Design example:

~~~text
accepted_past_window = 120 seconds
allowed_future_skew  = 5 seconds
retention_margin     = 10 seconds

replay_jti_retention >= total_time_the_proof_can_still_be_accepted
~~~

Do not apply an example TTL like 120 seconds blindly to every system. **The exact length depends on RFC 9449 policy, nonces, clock skew, and how the validator defines the acceptance window**. If a replay entry expires before the old proof exits the freshness window, the proof can slip through again.

Storing `jti` forever creates a risk of **memory exhaustion and DoS**, so one must choose a bounded window, limit `jti` length, quotas, and capacity strategy.

### 8.3. What if the replay store fails?

If the RS **cannot guarantee proof uniqueness** because the replay store times out or partitions, there are two clear policy choices:

- **Fail closed** for endpoints requiring strong replay protection, such as payment or administrative operations.
- Use a **designed and verified alternative mechanism** with the same guarantee, rather than simply skipping the `jti` check.

Do not write:

~~~text
try:
    assert_not_seen(jti)
catch CacheTimeout:
    continue_as_if_new()         # SAI nếu chống replay là yêu cầu bắt buộc
~~~

A replay store outage is a **verification infrastructure failure**, not evidence that the proof is new. HTTP 503 can be returned so the client retries with backoff rather than faking a token error code.

### 8.4. What if a proof arrives a second time due to a legitimate retry?

A client experiencing a timeout may retry the request. If it sends **the exact same old proof**, the replay store may reject it even though the client is not an attacker. The proper way is for the client to **generate a fresh DPoP proof for each retried request**, with a new `jti` and valid `iat`/nonce, while still using the same DPoP-bound access token while the token remains active.

For POST/PATCH causing side effects, a fresh proof **does not automatically ensure the operation happens only once**. Idempotency or business state is required to control retries.

## 9. DPoP nonces: increasing freshness without replacing the replay store

RFC 9449 allows an Authorization Server or Resource Server to require a **nonce** via a separate challenge to bind proofs to a server-provided value.

An illustrative flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    C->>RS: DPoP-bound access token + proof chưa đạt nonce policy
    RS-->>C: DPoP nonce challenge (theo RFC 9449)
    C->>C: Tạo proof MỚI có nonce server, iat/jti mới
    C->>RS: DPoP-bound token + proof mới + nonce
    RS->>RS: Verify nonce, signature, binding, ath, htm/htu, jti
    RS-->>C: Trả kết quả nếu authorization hợp lệ
~~~

**Do not treat a nonce as a secret password:** nonces support freshness/challenges, and their values can be known to the client. The system must verify the nonce as designed, not accept any client-invented string.

A nonce can be bound to a session/caller/AS or RS context, with its own expiration and rotation policy. **A server nonce is not automatically single-use** if the protocol/policy allows using it across multiple new proofs; `jti` still serves to distinguish individual proofs.

If the client receives a new nonce requested by the server, it must **create a new proof with a valid signature**; it cannot modify the `nonce` claim inside an already-signed JWT while keeping the old signature.

### 9.1. Common mistakes with nonces

| Mistake | Consequence |
| --- | --- |
| Using one fixed nonce for all clients indefinitely | Fails to provide adequate freshness |
| Letting clients choose any nonce and RS accepting anything | Challenge has no verification value |
| Checking only nonce, skipping `jti` | A valid proof can be replayed |
| Accepting an overly old `iat` proof just because nonce is valid | Can widen the replay window |
| Returning/logging proofs and nonces without privacy considerations | Metadata leaks / logging costs |
| Each pod having an inconsistent nonce policy | Clients hit challenge loops when load-balanced |

## 10. mTLS certificate-bound access tokens and replay

**RFC 8705** describes **mutual-TLS client authentication** and **certificate-bound access tokens**. In the sender-constrained model, the AS ties the access token to a **client certificate**, and the RS must verify the caller's certificate when the token is used.

### 10.1. Opaque tokens can still be sent via the Bearer header

For example, an mTLS-bound token may be transmitted as:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_mTLS...opaque-reference
~~~

The deciding factor is **not just the Bearer header**: the RS must also see a **valid TLS client certificate** and verify the binding between the current certificate and the token per contract.

In introspection metadata, when the system uses a supporting profile, the AS may include the certificate thumbprint in the `cnf` object, such as:

~~~json
{
  "active": true,
  "client_id": "warehouse-sync",
  "scope": "orders.write",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "x5t#S256": "example-certificate-thumbprint"
  },
  "exp": 1893456000
}
~~~

The RS must verify that the thumbprint bound to the token matches **the certificate of the authenticated TLS connection itself**, not an arbitrary header such as `X-Client-Cert` that an Internet client could spoof.

### 10.2. TLS termination at the gateway

If a gateway terminates mTLS:

~~~text
Client --mTLS--> Gateway --protected internal hop--> Resource Server
~~~

The RS should only trust certificate verification results passed by the gateway when:

- The gateway **is authenticated** to the RS over a trusted channel.
- The gateway **strips forged certificate headers** supplied by clients and re-emits a protected assertion.
- Token binding and audience are enforced in the right place, not bypassed by the proxy.
- Direct access paths to the RS are blocked or must verify the binding themselves.

**Do not** treat a user-submitted PEM string in a header as proof that TLS client authentication took place.

### 10.3. What does mTLS prevent, and what doesn't it prevent?

If an attacker only obtains the token text **without the client certificate's private key**, they can hardly present an mTLS-bound token successfully at an RFC 8705-compliant RS.

However:

- If the private key/certificate is also compromised, revocation and rotation are required.
- Certificate binding does not stop a legitimate client from **intentionally** repeating a business operation.
- mTLS does not by default create a unique `jti` proof for each HTTP request like DPoP.
- It does not replace scope, audience, token lifetime, ACLs, revocation, or transaction idempotency.

**Distinction:** *mTLS client authentication at the token endpoint* and *RS verifying certificate-bound access tokens upon use* are two steps. Enabling mTLS only at the AS does not guarantee the RS enforces token binding.

## 11. Refresh token rotation: where "token reuse" really is a major signal

A **refresh token** differs from a Bearer access token. When a system uses **refresh token rotation**, the AS issues a new refresh token after each successful refresh and **invalidates the old refresh token**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    C->>AS: Refresh bằng R1 (hợp lệ)
    AS->>AS: Validate R1, client binding, grant
    AS->>AS: Đánh dấu R1 đã sử dụng; tạo R2
    AS-->>C: Access token A2 + refresh token R2
    C->>AS: Refresh bằng R2
    AS->>AS: Đánh dấu R2 đã sử dụng; tạo R3
    AS-->>C: Access token A3 + refresh token R3
    Note over AS: R1 và R2 không còn là refresh token hiện hành
    C->>AS: Một bên khác trình lại R1
    AS->>AS: Phát hiện reuse token đã rotated
    AS-->>C: Từ chối; xử lý token family theo policy
~~~

RFC 9700 (OAuth 2.0 Security Best Current Practice) describes rotation as a **refresh token replay detection** measure for public clients under applicable conditions; sender-constrained refresh tokens are another approach. Follow the actual requirements/threat model rather than blindly applying one generic rotation behavior to every AS and client type.

### 11.1. Token family and state machine

Model:

~~~text
refresh token family F-42:
    R1 --refresh--> R2 --refresh--> R3

state:
    R1 = ROTATED / CONSUMED
    R2 = ROTATED / CONSUMED
    R3 = ACTIVE

request với R1 hoặc R2 sau rotation:
    => không cấp access token
    => có thể đánh dấu family COMPROMISED theo chính sách
    => thu hồi các refresh/access tokens liên quan theo contract
~~~

**The AS may not know which party is the attacker** if both the thief and the legitimate client hold the same refresh token. Therefore, the safe reaction is typically to revoke the suspected compromised token family/grant and require re-authorization.

### 11.2. Avoiding races between two legitimate refresh requests

A client may accidentally send **two concurrent refresh requests** from two tabs or two workers:

~~~text
Tab A có R1 -> gọi /token (refresh).
Tab B cũng có R1 -> gọi /token (refresh).

Tab A thành công: R1 -> R2.
Tab B đến sau: R1 đã consumed -> bị phát hiện reuse.
~~~

One should not immediately conclude "attacker" when reuse is observed; however, **do not return a new access token for a request using invalidated R1** just to avoid inconveniencing the client.

Measures:

1. The client uses **single-flight/mutex** when refreshing the same session, updating the new refresh token for waiting callers.
2. The AS performs **atomic** state transitions, never letting two requests using R1 both receive two valid refresh tokens without a policy.
3. The response to reuse must follow the **threat model/contract**, with logging that does not expose credentials and UX handling for re-login.
4. If the AS has a designed grace/concurrency policy, it must be bounded and clearly risk-assessed, without opening an infinite window for old refresh tokens.

### 11.3. AS pseudocode for preventing refresh replay

~~~text
function rotate_refresh_token(raw_refresh, authenticated_client):
    row = lookup_refresh_token_securely(raw_refresh)
    require row.belongs_to(authenticated_client)
    require grant_and_client_are_eligible(row)

    transaction_with_atomic_state_transition:
        if row.status == CONSUMED:
            mark_family_suspected_compromise(row.family_id)
            deny_refresh_and_apply_family_policy()
        if row.status != ACTIVE or now >= row.expires_at:
            deny_refresh()

        mark row as CONSUMED
        issue new refresh token linked_to_same_family
        issue access token with no broader_scope_or_audience
        persist_all_changes_consistently
    commit
~~~

This is pseudocode. In a real product, the reuse detection branch, family revocation, and token issuance must have **transaction/race handling** so a token is never accidentally returned from a rolled-back transaction. Do not log raw refresh tokens or put them in outbox events.

### 11.4. Authorization code replay

**Authorization codes** should also be **single-use**. The AS must reject exchanging the same code a second time; per RFC 6749, if a code is reused, the AS should consider revoking tokens already issued from that code per the applicable specification.

**PKCE (RFC 7636)** adds `code_verifier`/`code_challenge` so someone capturing an authorization code cannot easily exchange it for tokens without a valid verifier. PKCE protects the **code exchange**, and does not automatically sender-constrain Bearer access tokens after issuance.

## 12. Replay of data-writing requests: idempotency differs from token replay

A `POST /orders` request can be sent twice by a client due to a timeout or retry, **both times accompanied by a completely valid token**. The system could create **two orders**, even though nobody stole the token.

~~~text
Client -> RS: POST /orders {item:p1, quantity:1}
RS ghi đơn hàng 101, nhưng response mất do mạng.

Client retry cùng POST.
RS ghi tiếp đơn hàng 102.

=> Duplicate side effect dù OAuth authentication đều đúng.
~~~

**Idempotency** handles this business issue; DPoP or mTLS **does not replace idempotency**.

### 12.1. Example idempotency key for an order-creation API

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_...opaque-access-token
Content-Type: application/json
Idempotency-Key: req-8d7a2

{"product_id":"p-1","quantity":1}
~~~

`Idempotency-Key` is **an application contract** (not a standard OAuth claim). The RS can store the **first result** keyed by key, caller, endpoint, and content hash to return consistent results for legitimate retries.

### 12.2. Designing idempotency properly

| Requirement | Goal |
| --- | --- |
| Key bound to **caller/tenant** and action | Prevent client A from reading/reusing client B's result |
| Hash or fingerprint **request parameters** | Prevent using the same key to execute two different payloads |
| Atomic claim of unique key | Only one request executes the side effect at a time |
| Result stored consistently with transaction | Avoid a state where "order saved but idempotency not saved" causing duplicates |
| Business-defined TTL/retention | Block retries within the necessary window without storing every key forever |
| Authorization still runs on every call | An existing key must not bypass token/ACL checks on replay |
| Retry key carries no secrets | Do not use raw access tokens as idempotency keys |

Pseudocode example:

~~~text
function create_order(verified_caller, idempotency_key, request):
    require authenticated_caller_has_scope("orders.write")
    require caller_can_create_order(verified_caller, request)
    request_fingerprint = hash_canonical_business_payload(request)

    transaction:
        record = claim_unique_key(
            tenant_id, verified_caller.id, "create_order", idempotency_key
        )
        if record completed:
            require record.fingerprint == request_fingerprint
            return stored_safe_response(record)
        if record in_progress_by_other_request:
            return retry_after_or_conflict()

        order = create_one_order(request)
        store_result_and_mark_key_completed(record, request_fingerprint, order)
    commit
    return order
~~~

This is a conceptual model. For **financial transactions**, refer to business contracts and database/transaction guarantees; do not rely solely on a cache key that might expire before the side effect completes.

### 12.3. New DPoP proof on retry must still go with the old idempotency key

Suppose the client uses DPoP for an order-creation POST:

~~~text
Attempt 1:
  DPoP proof: jti = P1
  Idempotency-Key: K1
  POST /orders {same payload}

Timeout, client retry:
  DPoP proof: jti = P2   # MỚI, không bị từ chối là proof replay
  Idempotency-Key: K1    # GIỮ NGUYÊN, tránh tạo hai đơn
  POST /orders {same payload}
~~~

**Same token**, **new DPoP proof**, **old idempotency key** is the meaningful combination for a legitimate retry. These are three distinct concepts: credentials are allowed to be reused, proofs must not be replayed, and side effects must be deduplicated.

## 13. Detecting suspected token theft and reuse in operations

Not every system can use DPoP/mTLS for every client. Where Bearer tokens are still used, **anomaly signals** help detect and reduce damage even though they do not prove cryptographic possession.

| Signal | Possible interpretation | What to avoid |
| --- | --- | --- |
| A token is presented from distant networks in a short time | Token may be exposed | IP changes do not prove theft due to NAT, VPN, roaming |
| Same token appears with an unusual user-agent | App spoofed or token exposed | User-Agent headers can be forged |
| Write scope used on a new endpoint or spike in frequency | Increased abuse risk | Client might be running a legitimate campaign |
| Many 401 `invalid_token` responses after revocation | Attacker retrying old credentials | Buggy client caching also produces 401s |
| Consumed refresh token re-presented | Replay or race between refresh requests | Must handle safely, not rely solely on heuristics |
| Duplicate DPoP `jti` within freshness window | Proof reuse/replay | Could also be buggy client retry or proxy retransmission |
| Bearer token appears in URLs, logs, or support tickets | Credential leak with reuse potential | Do not copy the token to investigate in new places |

**Heuristics are signals**, not replacements for token acceptance policies. Systems can combine rate limiting, anomaly detection, and step-up authentication for sensitive transactions, while limiting false positives and not using simple network behavior to precisely identify users.

### 13.1. Audit logging without exposing tokens

An event:

~~~json
{
  "event": "dpop.proof.rejected",
  "reason": "REPLAYED_JTI",
  "issuer_id": "commerce-as",
  "resource_server": "orders-api",
  "request_id": "req-7349",
  "timestamp": "2026-12-05T03:12:00Z"
}
~~~

**Do not write raw access tokens, refresh tokens, DPoP proofs, client secrets, or private keys** into audit logs. An internal token ID or an HMAC fingerprint with appropriate key/retention may be used if event correlation by credential is genuinely needed.

When debugging:

- Redact `Authorization`, `DPoP`, `token`/`refresh_token` form fields, and `access_token` queries.
- Do not use raw tokens as Prometheus labels (both a leak and high cardinality).
- Restrict permissions and retention for logs containing subject/client/tenant metadata.
- Distinguish **proof replay confirmed** from **suspected bearer theft** in incident records.

### 13.2. When should auto-revocation happen?

If the AS has solid evidence that an old refresh token was reused after rotation, policy may require **revoking the token family/grant**. For the same Bearer access token called from two IPs, auto-revoking every case can disrupt legitimate users.

Define **thresholds, confidence, impact, and recovery mechanisms**, especially when the system has mobile users, multi-instance apps, or enterprise environments behind proxies.

## 14. How do expiration, revocation, and caching affect replay?

An attacker with an exposed Bearer token can only use it while the RS still accepts the token. **Short lifetimes and revocation** shrink the abuse window; **positive introspection caches** can delay visibility of revocation.

### 14.1. Revocation propagation example

~~~text
10:00:00  Orders RS introspect T1 -> active=true.
          Cache kết quả tối đa 20 giây.

10:00:05  AS thu hồi T1 do phát hiện token lộ.
10:00:06  AS introspection mới đã trả active=false.

10:00:10  Attacker gửi Bearer T1 tới Orders RS.
          Nếu RS dùng cache active=true vẫn còn TTL:
          có thể tạm chấp nhận theo chính sách cache.

10:00:20  Cache hết TTL, RS introspect lại -> active=false.
          Token bị từ chối.
~~~

Therefore, **revoking at the AS does not mean every RS stops accepting immediately**. If a response under 5 seconds is required, a 20-second positive cache TTL may fall short without push invalidation or fresh state checks.

### 14.2. Ensure TTL does not exceed token lifetime

Example:

~~~text
max_positive_cache_ttl = 15 seconds
clock_safety_margin = 2 seconds

ttl = max(0, min(
    max_positive_cache_ttl,
    token_exp - trusted_now_utc_seconds - clock_safety_margin
))
~~~

If the token only has 7 seconds left before `exp`, the example TTL is at most **5 seconds**, not 15. These values are designed by the system; RFC 7662 does not mandate a fixed TTL.

With opaque tokens, `exp` is **optional metadata in RFC 7662**. If the AS does not return `exp`, the RS must have a maximum TTL specified by the AS–RS contract or not cache; never treat an active token as eternal.

### 14.3. Cache keys and trust boundaries

~~~text
cache_key = (
    trusted_issuer,
    authenticated_introspection_caller,
    expected_resource_audience,
    HMAC_SHA256(local_cache_key, raw_access_token)
)
~~~

Do not share Orders results with Payments, or tenant A's issuer with tenant B. Identical token text does not guarantee identical context, especially if the AS performs caller-based audience-aware introspection.

**Introspection cache and DPoP `jti` cache serve different purposes:**

- Introspection positive cache: reduces round-trips verifying the **access token**, with TTL not exceeding `exp`.
- DPoP replay store: remembers **already-used proof `jti` values** while the proof can still be accepted.
- Idempotency store: remembers **business operation results** for the same request key under separate retention.

Do not share one TTL across all three merely because they all use Redis.

### 14.4. Push invalidation and races with stale responses

Even when the AS emits a `TOKEN_REVOKED` event to the RS, watch out for races:

~~~text
t0  RS gửi introspection T1.
t1  AS đọc active=true, response bị chậm.
t2  AS revoke T1, gửi event.
t3  RS nhận event và xóa cache.
t4  Introspection response từ t1 tới RS, active=true.
t5  Nếu RS cache lại => T1 có thể bị hồi sinh tạm thời.
~~~

A **revocation generation/version or tombstone** and atomic compare-before-cache can prevent the cache from re-storing stale results. A short hard TTL remains a fallback when events are lost or consumers lag.

### 14.5. When the AS or replay store is unavailable

| Incident | Safe conclusion |
| --- | --- |
| Introspection timeout, no valid cached token | **Fail closed**, do not authenticate from token string |
| Introspection returns `active:false` | Reject, must not be flipped to true by local cache/clock |
| Positive cache TTL expires during AS outage | Do not extend cache automatically |
| DPoP replay store timeout when proof needs uniqueness | Do not skip check; handle as verification unavailable |
| AS returns 401 due to wrong RS introspection credentials | RS–AS configuration error, does not prove client token invalid |
| Redis loses `jti` data or cache failover | Do not treat previously used proofs as fresh while replay window is open |

**Fail closed** means denying access when required evidence is missing; still distinguish **verification infrastructure errors** (possibly 503) from invalid tokens (401) or insufficient permissions (403) to protect the system from futile retries/refreshes.

## 15. Gateway, browser, BFF, and service-to-service

### 15.1. Browser tokens and XSS

If JavaScript in an origin can read a Bearer access token, XSS can steal the token or send requests under the application's privileges. **DPoP does not eliminate XSS**: malicious code running in the same origin can trigger signing commands if the app allows it, even if the private key is non-extractable.

Measures still include:

- Mitigating XSS via context-aware escaping, CSP, controlling third-party libraries.
- Limiting access token privileges, lifetime, and storing per threat model.
- Not putting tokens into URLs, logs, or local storage by default without assessment.
- Considering a **Backend For Frontend (BFF)** keeping tokens on the backend rather than in the browser.

### 15.2. BFF does not eliminate all replay

A BFF can send Bearer tokens to the RS while the browser only holds a session cookie:

~~~text
Browser --session cookie--> BFF --Bearer access token--> Orders RS
~~~

This reduces the chance JavaScript reads the access token, but the session cookie needs **Secure, HttpOnly, SameSite, and CSRF protection** per model. If an attacker steals the session cookie or executes CSRF, there is a risk of unauthorized requests at the BFF even when the Bearer token was never exposed.

**CSRF and Bearer replay are not the same problem**, yet both can cause side effects if authorization architecture is lax.

### 15.3. Do not forward tokens across APIs with different audiences

~~~text
Shop Web -> Orders API (aud=Orders)
Orders API -> Payments API
~~~

Orders must not simply send raw `T-orders` onward to Payments just because both services share an issuer. A token with the right **Payments audience** is required via client credentials or AS-authorized delegation/token exchange. With DPoP/mTLS, downstream must also enforce sender binding on the new token.

### 15.4. Service mesh and mTLS binding

Service-to-service mesh mTLS **does not itself prove** that an access token was bound to the client certificate per RFC 8705. The RS must verify the binding from the AS and the identity of the connection where the token is presented.

Similarly, a gateway receiving a DPoP proof that merely forwards an unprotected `X-Proof-Verified: true` leaves the RS vulnerable to spoofing. If offloading validation at the gateway, a verified **mTLS/trust assertion channel**, stripping spoofed headers, and route/audience binding are required.

### 15.5. Retries through proxies

A reverse proxy may retry a network request after a timeout. If the proxy resends **the same DPoP proof**, the RS may reject it because `jti` was recorded. If the proxy creates a new proof without holding the legitimate private key, it cannot and must not do so either.

The design must be clear on **who is responsible for signing proofs** and **which layer may retry**. For POST/PATCH, restrict automatic proxy retries and apply idempotency/transaction policies to avoid double side effects.

## 16. HTTP errors and client behavior when replay is suspected

**RFC 6750** defines Bearer errors like `invalid_token` and `insufficient_scope`. **RFC 9449** has DPoP-specific errors/challenges, such as invalid DPoP proof or server requiring a nonce.

| Scenario | Typical behavior |
| --- | --- |
| Bearer access token invalid, expired, revoked | HTTP 401 with Bearer `invalid_token` when appropriate |
| Token valid but missing `orders.write` | HTTP 403 `insufficient_scope` |
| DPoP-bound token missing/invalid proof | Reject; appropriate DPoP challenge/error |
| DPoP proof has replayed `jti` | Reject proof; do not execute business logic |
| RS requires a fresh DPoP nonce | Return DPoP challenge/nonce per spec; client creates new proof |
| Replay store unavailable | Fail closed; possibly HTTP 503 |
| Consumed refresh token reappears | AS rejects refresh and applies token-family policy |
| Two POSTs with same idempotency key but different payload | Reject as conflict/validation error per contract |
| Request rejected due to ACL despite valid token | 403 or 404 per information-concealment policy |

Example of a revoked Bearer token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Example of insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

**Do not fake an `invalid_token` when the replay store is actually experiencing an outage**, as that can push clients into infinite refreshes and mask HA issues. Do not expose tokens, private keys, DPoP proofs, or raw `jti` in public error bodies unnecessarily.

### 16.1. Client retrying properly after a nonce challenge

A protocol-aware DPoP client will:

1. Read the challenge/nonce from the proper trusted RS/AS.
2. Bound retry counts and verify origin/resource.
3. Generate a **new proof** for the current method/target, with a new `jti`, new `iat`/nonce, and `ath` matching the token when calling the RS.
4. Resend the request if the operation allows; if it has side effects, apply idempotency.
5. If the proof is still rejected, do not loop indefinitely; log the error safely and request appropriate handling.

**Do not use a nonce received from an untrusted RS to drive requests sent to another RS**, avoiding confused deputy and credential forwarding issues.

## 17. Spring Security: verifying opaque tokens and integrating replay protection

A Spring Boot/Spring Security Resource Server application can accept opaque Bearer tokens and call RFC 7662 introspection:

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

Introspection credentials belong to the **backend Resource Server**; sourced from a secret manager/runtime configuration, not hardcoded in source or exposed to browsers. The example assumes the AS supports Basic RS client authentication; if the AS requires mTLS or another method, the HTTP client/introspector must be configured per contract.

### 17.1. Standard Bearer scope configuration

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

The snippet above requires imports/dependencies and configuration matching the actual Spring Security version. It only illustrates scope checking for opaque Bearer tokens; **it does not claim DPoP or replay-proof `jti` validation is included by default**.

What remains to be done:

- Verify issuer/audience/expiry and caller-bound introspection contracts before creating a successful Authentication.
- With **pure Bearer**, allow legitimate reuse across multiple requests; do not treat it as single-use and revoke.
- If the AS issues **DPoP-bound opaque tokens**, add DPoP scheme support + proof validator, token key binding, and a shared replay store; **do not use the default Bearer pipeline in place of that validation**.
- If tokens are **mTLS-bound**, verify actual certificate binding from the TLS connection/proxy trust policy.
- Protect all endpoints and data-level ACLs; unconfigured paths must never fall back to `permitAll`.

### 17.2. Custom introspector logic

Pseudocode:

~~~text
function trusted_introspector(raw_token):
    result = AS.introspect(raw_token, authenticated_RS_credentials)
    require result.active is Boolean true
    require correct_trusted_issuer_or_equivalent_endpoint_binding(result)
    require expected_audience_or_verified_caller_binding(result)
    require time_and_sender_binding_metadata_valid(result)

    return principal_and_granted_scopes(result)
~~~

When a token has `cnf` or a token type requiring DPoP/mTLS, the introspector must preserve binding metadata for the request verification layer. **Do not just map `scope` to authorities and drop `cnf`**: doing so can accidentally turn a sender-constrained token into a normal Bearer token.

### 17.3. Java example providing `Clock` for freshness policy

A component can accept a `Clock`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProofFreshnessPolicy {
    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;

    public ProofFreshnessPolicy(
            Clock clock, Duration maxPast, Duration maxFuture) {
        this.clock = clock;
        this.maxPast = maxPast;
        this.maxFuture = maxFuture;
    }

    public boolean isWithinWindow(long iatEpochSeconds) {
        Instant iat = Instant.ofEpochSecond(iatEpochSeconds);
        Instant now = clock.instant();
        return !iat.isBefore(now.minus(maxPast))
            && !iat.isAfter(now.plus(maxFuture));
    }
}
~~~

This is **an independent time-checking component**, not a complete DPoP validator. It does not verify proof signatures, token binding, `ath`, `htm`, `htu`, nonce, or `jti` replay. `iat` domain validation and overflow protection are required in production code.

### 17.4. Unit test at time boundaries

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

long nowSec = 1893456000L;
Clock fixed = Clock.fixed(
    Instant.ofEpochSecond(nowSec),
    ZoneOffset.UTC
);

ProofFreshnessPolicy policy = new ProofFreshnessPolicy(
    fixed, Duration.ofSeconds(120), Duration.ofSeconds(5)
);

assert policy.isWithinWindow(nowSec - 119);
assert policy.isWithinWindow(nowSec + 5);
assert !policy.isWithinWindow(nowSec - 121);
assert !policy.isWithinWindow(nowSec + 6);
~~~

The snippet uses Java assertions for illustration; in real tests use JUnit assertions so execution does not depend on JVM assertion flags. The `120` and `5` second thresholds are **hypothetical policies**, not fixed defaults of RFC 9449.

### 17.5. Do not treat Redis `SETNX` alone as a complete DPoP implementation

If using Redis/DB to store `jti`, you still need:

- Shared atomic uniqueness across all instances in the replay domain.
- Appropriate retention window and clock skew handling.
- Failover policy and no-loss guarantees matching the risk level.
- Protection against cache-key collisions and attacker memory exhaustion.
- RFC 9449-compliant DPoP cryptographic proof validation.
- Audit/idempotency when requests have side effects.

A Redis set-if-absent demo without these elements **is not enough to be called production-safe replay protection**.

## 18. Case study: Orders, Payments, and token reuse

### 18.1. Context

- AS: `https://auth.example.com` issues opaque access tokens and manages refresh tokens.
- Orders API: audience `https://api.example.com/orders`, scopes `orders.read`/`orders.write`.
- Payments API: audience `https://api.example.com/payments`, scope `payments.charge`.
- `shop-web`: public client using Authorization Code + PKCE for user-42.
- `warehouse-sync`: confidential service client using Client Credentials.
- For high-risk Payments, the system considers DPoP or mTLS-bound tokens alongside idempotency.

### A. One access token used for two GET requests

AS issues opaque Bearer `T1` to `shop-web`, `scope=orders.read`, `aud=Orders`, TTL 10 minutes.

The client uses `T1` to call `GET /orders/123` then `GET /orders/124`. The RS performs introspect/cached validation per policy and verifies user-42 is allowed to view each order.

**Result:** both requests can succeed. **Do not automatically treat the second request as a replay attack.**

### B. Someone steals a Bearer token from logs

A proxy accidentally logs `Authorization: Bearer T1` in access logs. An attacker grabs the token and sends requests to Orders.

AS introspection sees `T1` is still `active:true`. The RS cannot cryptographically distinguish the caller from the token text alone. Scope/audience/ACLs still apply, but the attacker can exploit the token's permissions on behalf of user-42.

**Handling:** fix the log leak, revoke the token or grant as appropriate, reduce TTL/control caching, investigate side effects, and evaluate sender-constrained tokens for the risk surface.

### C. Orders token used at Payments

Attacker sends `T1` to Payments. Although `active:true` at the AS, the token has `aud=Orders`, so Payments **must reject**. Audience limits damage, though it does not protect when `T1` is sent to Orders itself.

### D. Only the string of a DPoP-bound token is exposed

AS issues opaque token `T2` bound to shop-web's public key `K1`. Attacker steals `T2` without private key `K1`.

Attacker generates `K2` and creates a proof validly signed by K2. RS checks `K2`'s thumbprint, finds it **does not match binding K1** from the AS, and rejects even though the token is still active.

### E. Same DPoP proof reaches two pods

Attacker replays exact proof `P1` (`jti=J1`) over two parallel connections to RS-A/RS-B. If `jti` is cached per-JVM, both may think they have not seen J1 yet.

**Solution:** shared replay store with atomic check-and-insert within the right replay domain; all instances must enforce the same uniqueness policy or route requests under a model with equivalent guarantees.

### F. Client refreshes token simultaneously in two tabs

Client holds refresh token `R1`. Tab A and Tab B call the AS concurrently. Tab A succeeds, receiving `R2`; Tab B presents already-consumed `R1`.

AS rejects the second request and applies reuse/family policy. The client needs single-flight refresh to reduce false positives, yet old R1 must never be allowed to mint tokens repeatedly.

### G. Order creation retried after timeout

Client uses DPoP-bound token `T2`, sends POST to create an order with proof P1 and idempotency key K1. API records order 101, but the response is lost.

Client retries with **new proof P2** while **keeping K1 and the old payload**. The RS does not mistake P2 for proof replay; the idempotency layer returns order 101's result per contract without creating a new order.

### H. DPoP replay store goes down

RS receives a validly signed proof and valid token, but the `jti` anti-replay Redis times out. For endpoints requiring strict uniqueness, RS **fails closed** (possibly returning 503), never skipping `jti` just to keep HTTP 200 rates up.

### I. Token revoked, RS still has positive cache

AS marks `T1` revoked, yet RS recently cached `active:true`. Until the TTL expires or an invalidation event arrives, RS may still accept the token per design policy. **Revocation propagation SLO** must be measured, and revocation must not be described as instant without guarantees.

## 19. Test matrix for token reuse protection

| Test | Input/condition | Expected result |
| --- | --- | --- |
| Legitimate access token reuse | Two GETs with same Bearer token, token still active | Both evaluated independently; not auto-revoked |
| Stolen Bearer token | Same token string from another caller | Scope/audience/ACL still apply; detection/revocation policy operates |
| Opaque text with valid prefix | Fake `ot_` | Introspection inactive, rejected |
| Introspection `active:false` | HTTP 200 + false | Does not create Authentication |
| Introspection string `active` | `"active":"true"` | Do not coerce to Boolean true |
| Token wrong audience | Orders token at Payments | Rejected even if active |
| Token wrong issuer | Token from another AS/tenant | Rejected |
| Token missing write scope | POST requiring `orders.write` | HTTP 403/`insufficient_scope` |
| Token right scope but wrong owner | Modify another user's order | Rejected by ACL/BOLA |
| Expired token | `now >= exp` | Rejected, cache not extended |
| Revoked token | Fresh AS introspection `active:false` | Rejected |
| DPoP scheme missing proof | DPoP-bound token with only Authorization | Rejected |
| DPoP header wrong `typ` | JWT not `dpop+jwt` | Proof rejected |
| DPoP invalid signature | Proof with tampered payload | Rejected |
| DPoP disallowed `alg` | `alg=none` or algorithm outside allowlist | Rejected |
| DPoP proof public key mismatches `cnf.jkt` | Token bound to K1, proof K2 | Rejected |
| DPoP wrong `ath` | Proof for T1 sent with T2 | Rejected |
| DPoP wrong `htm` | GET proof used for POST | Rejected |
| DPoP wrong `htu` | Orders proof used for Payments URI | Rejected |
| DPoP `iat` too old | Outside freshness window | Rejected |
| DPoP `iat` too far in future | Exceeds allowed clock skew | Rejected |
| Invalid DPoP nonce | Missing/wrong nonce per challenge | Rejected/challenged per RFC |
| Same DPoP `jti` used twice | Identical proof within window | Second attempt rejected |
| Two pods receive same `jti` concurrently | Race test | Atomic replay store allows only one insertion |
| `jti` cache entry evicted before freshness end | Replay old proof | Must not be accepted again |
| DPoP retry with fresh proof | Fresh `jti`, bound token still valid | Not flagged as proof replay |
| Replay store timeout | Uniqueness uncertain | Fail closed, possibly 503 |
| mTLS-bound token used with wrong cert | `cnf.x5t#S256` thumbprint mismatch | Rejected |
| Forged mTLS certificate header | Client sends `X-Client-Cert` | Unverified header untrusted |
| Consumed refresh token R1 | R1 re-presented | AS rejects, handles token family per policy |
| Two concurrent refresh requests | Same R1 across two tabs | At most one valid state transition |
| Authorization code used twice | Same code exchanged second time | AS rejects and enforces code reuse policy |
| Wrong PKCE verifier | Intercepted code lacking verifier | Token not issued |
| POST retry same idempotency key | Unchanged payload/caller | No duplicate side effect |
| POST same key different payload | Different fingerprint | Conflict/rejected per contract |
| Another tenant's idempotency key | Same key string, different caller | No data leak/cross-tenant collision |
| AS outage without cache | Introspection timeout | Fail closed |
| Positive cache past TTL | AS not yet recovered | No access granted |
| Delayed revocation event | RS still caches active | Does not exceed committed revocation SLO |
| Stale response arrives after revoke event | Race | Old active not re-written into cache |
| Logging check | Real headers/proofs/tokens | Tokens and proofs never appear in logs |
| Gateway sends wrong-audience token downstream | Orders → Payments | Payments rejects |
| In-flight write after revoke | Authenticated before revoke | Behavior follows defined revalidation/transaction policy |

**Testing priorities:** same Bearer token legitimately used multiple times; multi-instance `jti` race; proof key binding, `ath`/`htm`/`htu`; rotation reuse; POST idempotency; stale cache and AS/replay-store outages. These cases separate a system that "has tokens" from one that has genuine replay protection.

## 20. Production checklist: token reuse

### 20.1. Classification and token issuance

1. **Exact definitions:** Are legitimate access-token reuse, Bearer theft, DPoP-proof replay, refresh replay, code replay, and duplicate operations distinguished?
2. **Bearer semantics:** Are Bearer access tokens not automatically invalidated on second use unless the contract requires single-use tokens?
3. **Client/grant policy:** Does the AS validate grant, client, scope, audience, and lifetime before issuing tokens?
4. **Least privilege:** Do tokens have narrow audiences, minimal scopes, and TTLs matching risk?
5. **Opaque tokens:** Does the RS only trust metadata from trusted AS/introspection, never inferring permissions/expiry/binding from token text?
6. **Refresh tokens:** Is rotation or sender-constraining implemented as required, with reuse detection and token-family policy?
7. **Authorization codes:** Are single-use enforcement, client/redirect URI binding, and PKCE applied properly?

### 20.2. Protecting sender and proof replay

8. **Threat model:** Is it decided which APIs need standard Bearer and which need DPoP/mTLS sender-constrained access tokens?
9. **DPoP scheme:** Do Client and RS enforce `Authorization: DPoP` with proof per RFC, never conflating with plain Bearer?
10. **Key binding:** Does the RS verify the proof's public key matches the binding from AS/`cnf.jkt` or an equivalent trusted method?
11. **DPoP checks:** Are signature, `typ`, allowlisted algorithms, `htm`, `htu`, `ath`, and `iat` freshness verified?
12. **Nonce:** When required, are nonces verified by the server and fresh proofs generated by clients matching the challenge?
13. **`jti`:** Is there an atomic check-and-insert replay store with retention covering the freshness window?
14. **Shared state:** Do all RS instances sharing a replay domain share the uniqueness guarantee rather than relying on per-pod local caches?
15. **Replay store outage:** Are uniqueness checks never skipped when Redis/DB is unavailable?
16. **mTLS-bound:** Does the RS check certificate-bound tokens using verified certificates, never trusting client-forged headers?
17. **Gateway/offload:** Are gateway identity authentication, header-spoofing prevention, and binding preservation across hops implemented?

### 20.3. HTTP, business logic, and operations

18. **Bearer transport:** Do APIs use `Authorization` over HTTPS, never leaking tokens into URLs/logs/untrusted redirects?
19. **RS authorization:** Are `active`, issuer, audience, scope, `exp`, and record permissions verified on every protected endpoint?
20. **Idempotency:** Do risky POST/PATCH endpoints prevent duplicate side effects via keys, transactions/uniqueness, and caller binding?
21. **Retries:** Do DPoP retries create fresh proofs/`jti`, while business retries keep the same idempotency key per contract?
22. **Concurrency:** Do refresh rotation, `jti` replay store, and idempotency layer use atomic operations against multi-node races?
23. **Introspection cache:** Does positive cache have a hard TTL, never exceed `exp`, and bind to issuer/audience/RS context?
24. **Revocation:** Is there a revoke endpoint/mechanism with measured propagation delay to every gateway/RS/cache?
25. **Fail closed:** Do AS/replay store/certificate binding outages prevent successful Authentication?
26. **HTTP errors:** Are 401 `invalid_token`, 403 `insufficient_scope`, DPoP nonce/proof errors, and 503 infrastructure errors distinguished?
27. **Observability:** Are rates/metrics tracked for proof replay, refresh reuse, stale caches, and revocation without logging tokens/proofs/private keys?
28. **Clock:** Is UTC synchronized, with `iat`/`exp` units checked and margins managed?
29. **Security tests:** Have token theft, wrong audience, concurrent `jti` replay, refresh races, idempotent retries, and network partitions been tested?
30. **Incident plan:** When tokens or private keys are exposed, is there a runbook to revoke tokens/grants/families, rotate keys, eliminate leaks, and audit side effects?

## 21. Summary by reuse type

| When seeing "token reused" | First question to ask | Right direction to handle |
| --- | --- | --- |
| **Bearer access token** appears a second time | Is this the client's next legitimate request? | Allow reuse within lifetime; verify scope/audience/ACL and mitigate theft risk |
| **Bearer token** appears on another client | Is there evidence of exposure or merely network/proxy change? | Investigate, risk signals, revoke with grounds; prefer sender-constraining when needed |
| **DPoP proof** has duplicate `jti` | Was the proof already accepted within the freshness window? | Atomic replay check, reject duplicate proof, require fresh proof for new requests |
| **Rotated refresh token** is resent | Legitimate race or token family compromise? | Reject old token; apply reuse/family policy and fix client refresh concurrency |
| **Authorization code** exchanged twice | Was the code already consumed? | Reject duplicate exchange, apply code reuse protection per RFC |
| **HTTP POST** resent | Did the first side effect already commit? | Idempotency/transactions/unique constraints; do not confuse with token authentication |

**Conclusion:** Opaque access tokens help the Resource Server verify validity via **introspection**, yet **do not by themselves stop someone holding a stolen Bearer token from re-presenting the credential**. Reusing a Bearer access token multiple times is normal behavior; avoid "accept first use only" designs that break OAuth clients. When real replay protection is needed, constrain the sender with **DPoP or mTLS**, verify **proof `jti`/freshness/nonce** per RFC, use **refresh-token rotation/reuse detection** at the Authorization Server, and apply **idempotency** for write operations. All of this must still be combined with scope, audience, expiration, revocation, cache TTLs, business authorization, and **failing closed** when verification is not possible.

## Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, authorization codes, grants, client binding, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer properties, token presentation, HTTP errors, and token theft risks.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/metadata, RS caller authentication, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens and related state.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting against authorization code theft in PKCE flows.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens, `cnf.x5t#S256`, and mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `jti`/`htu`/`htm`/`ath`, key binding, and nonces.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh-token rotation, replay detection, sender-constrained tokens, and modern OAuth defenses.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding, reducing cross-RS token misuse.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging/delegating tokens for downstream RS with the right audience.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and JWT mechanics used as proofs.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): handling opaque Bearer access tokens via introspection and authorities.
