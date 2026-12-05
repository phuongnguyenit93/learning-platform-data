# Replay Attacks

**Chapter:** Replay protection  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

A **replay attack** occurs when a party obtains an authentication message or proof **that was already used validly**, and then resends it to be accepted by the system as a new transaction. In OAuth 2.0, a particularly dangerous case is when an attacker obtains a **still-valid bearer access token**, and then resends the token to access an API. If the **Resource Server (RS)** only requires a valid bearer token, the attacker copying the token may be sufficient to bypass the token authentication step.

An **opaque access token** is typically a high-entropy secret string that does not self-contain readable claims. The opaque format **does not automatically make the token replay-resistant**: the AS may still determine that the token is `active: true` when the RS calls **OAuth 2.0 Token Introspection (RFC 7662)**, regardless of whether the HTTP request comes from the original Client or from someone who stole the token. Checking `scope`, `aud`, `exp`, and revocation helps **limit the scope/damage** but does not itself prove that the party sending the request is the party to which the token was issued.

This lesson explains **what a replay attack is**, where tokens/proofs get stolen, the difference between a **bearer token** and a **sender-constrained token**, how **mTLS-bound access tokens** and **DPoP** reduce risk, the role of `jti`/`nonce`/anti-replay caches, Authorization Code, Refresh Token, and introspection flows, and practical testing/incident-response scenarios.

## 1. What is a replay attack?

Imagine a legitimate Client calling an orders API:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_SECRET_A
```

The AS issued `opa_DEMO_SECRET_A` to the Client, with audience `api://orders`, scope `orders:read`, and not yet expired. If an attacker obtains the **exact string** via logs or a compromised component, they can send the request:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_SECRET_A
```

Both requests may look identical from the RS's perspective regarding the **credential**. With a **pure bearer token**, possessing the token is sufficient to *present* it; the system has no separate cryptographic proof binding the request to the original Client's key. The AS may return `active: true` in both introspection calls if the token has not expired or been revoked.

**Replay does not require the attacker to know the user's password, client secret, or the metadata structure of the opaque token.** Having a copy of a still-accepted credential is enough. That is why protecting the transit path and storage locations of a Bearer token is just as important as generating an unpredictable token.

### Differences from related incidents

| Phenomenon | Nature | Point of distinction |
|---|---|---|
| **Replay attack** | Resending a captured valid credential/message. | The credential may still have a valid signature/state; the issue is **unauthorized reuse**. |
| **Token guessing** | Guessing an unknown token string. | Prevented by CSPRNG/entropy; does not solve already-exposed tokens. |
| **Token theft/exfiltration** | Stealing tokens from logs, XSS, proxies, storage, or malware. | A common **input source** for replay; may happen before the token is replayed. |
| **CSRF** | Tricking a browser into sending a request using automatically attached credentials. | Can cause unintended actions without necessarily obtaining a copy of a Bearer token. |
| **Legitimate duplicate request** | A Client retries a transaction due to a timeout or a user clicking twice. | Not an attack by default; duplicate side effects must still be prevented at the business layer. |
| **Credential stuffing** | Trying multiple login passwords/credentials obtained from other sources. | Different from replaying an access token of an already-issued OAuth session. |

In particular, **using the same access token twice is not automatically a replay attack**. Bearer access tokens are typically **designed to be used for multiple requests** within their lifetime. The issue is *who* is using it, *which request*, and whether that party has proof of possessing the appropriate key.

## 2. Threat model and where tokens are easily exposed

An attack typically has three steps:

1. **Credential collection:** the attacker sees the token/proof through a leak point.
2. **Replay:** sends the credential to an RS or another endpoint reachable by the attacker.
3. **Exploiting the validity window:** the token is still active, audience/scope match, and the RS has not detected or received the revocation status.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant P as Proxy / thành phần bị lộ
    participant A as Kẻ tấn công
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>P: Request với Bearer opaque token
    P->>RS: Forward request hợp lệ
    P-->>A: Rò bearer token qua log/debug
    A->>RS: Phát lại Authorization: Bearer cùng token
    RS->>AS: Introspection token
    AS-->>RS: active=true (token chưa hết hạn/thu hồi)
    Note over RS,AS: active không chứng minh người đang trình token
    RS-->>A: Có thể trả tài nguyên nếu thiếu lớp chống replay
```

### Common leak points

| Point | Example | Prevention |
|---|---|---|
| **HTTP/TLS** | Token travels over plaintext HTTP or TLS is only protected on one hop. | HTTPS, TLS/mTLS at proper boundaries, certificate and service identity verification. |
| **Reverse proxy/API Gateway** | Logging `Authorization` into access logs; forwarding tokens to unauthorized upstreams. | Redact headers, allowlist upstreams, strip tokens on hops that do not need them. |
| **Browser/SPA** | XSS reads tokens in JavaScript/storage and exfiltrates them. | Mitigate XSS, appropriate CSP, consider BFF, short-lived tokens, control storage. |
| **Mobile/desktop app** | Credentials extracted on a compromised device. | OS credential store, restrict permissions, sender-constraining if supported. |
| **Observability** | APM/tracing/crash reports capture full request headers or queries. | Redaction, safe sampling, restrict log viewing permissions and retention time. |
| **URL/query string** | `access_token` in URL saved in history, referrer, analytics. | Use `Authorization` per RFC 6750, do not pass tokens via URL. |
| **Cache/backups** | Raw bearer tokens stored in secondary systems less protected than the AS. | Do not log tokens; inside the AS prefer digest/HMAC lookup over raw tokens when appropriate. |

**An attacker does not necessarily control the network between Client and RS.** If a token has been written to centralized logs, a compromised log-reader account may be enough to perform a replay. TLS is necessary but **does not fix every risk at endpoints and token storage locations**.

## 3. Why opaque tokens and introspection do not block replay yet

Suppose the RS receives token `A` and asks the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_SECRET_A&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

The response above indicates that **the AS recognizes the token as active at the time of inspection**, and provides metadata if permitted. **It does not prove that the HTTP request to the RS actually came from `orders-web` or `employee-123`.** Someone holding a stolen token can receive the exact same introspection result.

| Mechanism | What does it protect? | What remains unsolved |
|---|---|---|
| **High-entropy opaque token** | Reduces the ability to guess an unknown token. | Does not prevent reusing an exposed token. |
| **Introspection `active`** | Checks token status, can reflect early revocation. | Does not itself authenticate the party presenting a bearer token. |
| **`scope`** | Limits granted operations. | A holder of a stolen token can still attempt operations within scope. |
| **`aud`** | Limits accepted APIs/resources. | Does not block replay directly at the valid target API. |
| **`exp` / short TTL** | Reduces the time the credential is useful to an attacker. | Does not block replay within the active window. |
| **Revocation (RFC 7009)** | Invalidates the token after the AS recognizes and applies revocation. | Has latency due to caches/replicas; requires prior incident detection or policy-based revocation. |
| **Sender-constrained token** | Forces the presenter to prove possession of the bound key/certificate. | Does not protect if both the token and corresponding key are compromised; also depends on RS implementation. |

**Do not implement a rule like "each opaque access token may only call the API once"** if the token is designed as a multi-use access token. That approach can break legitimate requests. Replay protection here is primarily **sender-constraining** or **providing per-request proof**, not merely counting how many times a token appears.

### Comparison with JWT access tokens

A JWT access token may contain `jti`, `exp`, `aud`, and a valid signature. However, **the same still-valid JWT can be resent verbatim**. `jti` in a JWT access token primarily identifies the token; **it is not a one-time proof for each request**. Do not take the access token's `jti` and reject the second request if the API expects the token to be reused.

## 4. Defense layers in order

Effective replay prevention typically requires **multiple layers of defense**:

1. **Prevent token exposure:** TLS for all hops needing protection, do not write credentials to logs/URLs, store tokens securely, restrict access.
2. **Reduce blast radius:** minimal scopes, specific audiences, sufficient TTL, session management and revocation based on risk signals.
3. **Sender-constraining:** mTLS-bound access tokens or DPoP when required and supported by the system.
4. **Anti-replay for one-time proofs/credentials:** verify `jti`/nonce, expiration, and **atomically** record used markers when appropriate.
5. **Business authorization:** the RS still checks user/tenant/object; a valid proof does not automatically make a request authorized.
6. **Detection and response:** anomaly monitoring, invalidation, token/grant revocation, measuring state propagation latency.

**No single "enable introspection" toggle is enough to block all replays.** One must first determine whether an attacker can obtain **only the token**, obtain **both token and proof**, or compromise the **Client's private key/device**. Those threat models have different countermeasures and limits.

## 5. mTLS-bound access token: proving certificate possession

**RFC 8705** describes OAuth Client authentication using mutual TLS and **certificate-bound access tokens**. With a certificate-bound token, the AS records the token's binding to a **Client certificate**; when presenting the token, the RS must verify that the Client actually uses the **corresponding certificate** on the protected connection.

### Conceptual flow

```text
1. Client có private key và chứng chỉ X.
2. AS phát hành access token A ràng buộc với chứng chỉ X.
3. Client gọi RS qua mTLS và trình A.
4. RS kiểm token còn active, đúng aud/scope/exp.
5. RS kiểm certificate thumbprint ràng buộc trong metadata A
   khớp với chứng chỉ Client đã xác thực ở TLS.
6. Chỉ khi mọi điều kiện đạt mới xét quyền nghiệp vụ.
```

If an attacker **only obtains token A** from logs without the private key of certificate X, they cannot complete the proof-of-possession step for the corresponding certificate at a properly implemented RS.

### Introspection metadata for certificate-bound tokens

The introspection response may contain binding confirmation information under `cnf` when the AS/RS follow a supporting profile:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT_DEMO"
  }
}
```

The thumbprint string is a **placeholder**, not a real certificate. The RS must verify that the thumbprint belongs to the exact certificate that the TLS stack **authenticated**, without trusting an `X-Client-Cert` header self-asserted by the caller.

### When behind a reverse proxy or API Gateway

If TLS/mTLS terminates at the gateway, the backend does not directly see the Client certificate. The architecture must **place sender-binding verification at the trusted gateway** or pass the verified certificate context over a protected internal channel. Do not accept certificate thumbprint headers controlled by an external Client.

**Different from `private_key_jwt`:** A signed JWT client assertion authenticates the Client at the **token endpoint**, but does not automatically bind the subsequently issued bearer access token to the private key. To get an mTLS-bound access token, the AS and RS must implement the corresponding **token binding**.

### Limitations of mTLS-bound tokens

- If both the **access token and private key/certificate** are compromised, sender binding can be bypassed.
- Certificate rotation, proxy permissions, trust chains, certificate selection, and TLS configuration must be handled.
- Authenticating the certificate only at the **token endpoint** is insufficient; the party **receiving the access token** must also verify the binding when the token is used.

## 6. DPoP: separate proof bound to each HTTP request

**Demonstrating Proof of Possession (DPoP, RFC 9449)** is an application-layer sender-constraining mechanism. The Client creates a **JWT proof signed with a private key** and sends it with the request; the AS issues an access token **bound to the Client's public key**. The RS checks **token + proof + freshness + target** before accepting.

Unlike a pure bearer token, **copying the DPoP-bound access token alone is not enough** to call the API if the RS enforces proof verification.

### Condensed end-to-end flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo cặp khóa DPoP
    C->>AS: Token request + DPoP proof cho token endpoint
    AS->>AS: Kiểm proof và ràng buộc public key
    AS-->>C: Access token DPoP-bound, token_type=DPoP
    C->>C: Ký proof mới cho GET /orders
    C->>RS: Authorization: DPoP token + DPoP: proof
    RS->>AS: Introspection opaque access token nếu dùng
    AS-->>RS: active=true, aud, scope, cnf.jkt...
    RS->>RS: Kiểm key binding, htm, htu, ath, iat, jti/nonce
    RS-->>C: Tài nguyên nếu đủ quyền
```

In OAuth, a **DPoP proof is also a JWT**, but it is **distinct from the access token**. The token issued by the AS can still be **opaque**.

### Key headers and claims in a DPoP proof

Illustrative protected header:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "BASE64URL_PUBLIC_X_DEMO",
    "y": "BASE64URL_PUBLIC_Y_DEMO"
  }
}
```

Illustrative payload for a request reading an order:

```json
{
  "jti": "proof-unique-8b7a0bc1",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/42",
  "iat": 2000000010,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN_DEMO"
}
```

| Component | Meaning | Why it matters |
|---|---|---|
| **`jti`** | Identifier of the **individual DPoP proof**, must be unique per RFC 9449 policy. | Helps detect **reused proofs** within the validity window. |
| **`htm`** | HTTP method signed by the proof, e.g., `GET`. | A proof for GET cannot be used to call POST if the RS checks properly. |
| **`htu`** | Target URI signed by the proof, excluding query/fragment per DPoP rules. | Limits where the proof can be reused. |
| **`iat`** | Time the proof was issued. | Helps the RS enforce a freshness window. |
| **`ath`** | Hash of the access token presented in a protected resource request. | Prevents using this proof with a different access token. |
| **`nonce`** | Value from the AS/RS when a DPoP nonce is required. | Adds ability to bind the proof to a challenge and limit replay. |
| **`jwk` in header** | Public key to verify the proof signature. | The RS compares the public key's binding with the access token's `cnf.jkt`; does not trust any arbitrary key. |

**`ath`** is computed from the **actual access token value** per DPoP specifications, not from the token's `jti` or payload. The illustrative JWT/JWK values in the table are not valid cryptographic material.

### A resource request protected with DPoP

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_ACCESS_TOKEN
DPoP: HEADER.PAYLOAD.SIGNATURE
```

This is how a **DPoP-bound access token** is presented in the example; do not swap it to `Authorization: Bearer` and omit the proof. `HEADER.PAYLOAD.SIGNATURE` is just a placeholder.

### What to verify at the Resource Server?

1. Determine that the request is using a DPoP-bound token type per trusted contract/metadata.
2. Verify the proof's JWS signature using the public JWK in the header, with an **allowed asymmetric algorithm**; reject `alg=none`/disallowed algorithms.
3. Check `typ=dpop+jwt` and that required claims have the correct types.
4. Check `htm` matches the HTTP method, `htu` matches the target URI per DPoP rules.
5. Check `iat` is within the allowed time window; if a nonce is used, check the nonce matches the source/policy.
6. Check `jti` has not been used within the anti-replay scope/window; record it **atomically** when accepting the proof.
7. Check `ath` matches the **presented access token**.
8. Verify the opaque access token via introspection: `active`, audience, scope, expiration, issuer/tenant.
9. Check the proof's **JWK thumbprint** matches the key to which the AS bound the access token (usually `cnf.jkt` metadata per profile).
10. Check business authorization before returning data or performing mutations.

**A valid proof signature alone is not enough.** An attacker can generate another key pair and sign a proof, but if the access token is bound to the original Client's key, the thumbprints **will not match** and the RS must reject it.

## 7. DPoP: preventing replay with `jti`, freshness, and nonce

In DPoP, a proof **must not be reused like a multi-use credential**. Each request call should have a new proof with a unique `jti`. The RS must prevent re-accepting the same proof while it remains valid.

### Example of an attacker copying the entire request

```text
T0: Client gửi GET /orders/42 + token A + proof P(jti=J1)
T1: RS xác minh đúng, ghi nhận J1 đã dùng, cho phép
T2: Attacker phát lại nguyên token A + proof P
T3: RS thấy J1 đã dùng trong cửa sổ hợp lệ -> từ chối
```

Matching **`ath`, `htu`, and `htm`** is still **not enough to block a full-packet replay**, because the attacker copies those fields too. **Freshness of `jti`/nonce and time** must be checked per RFC 9449.

**Limitation to remember:** if an attacker obtains **both the token and a proof not yet seen by the RS**, they can try to **race to submit the proof before the legitimate Client**. A replay store only guarantees the proof will not be accepted **a second time** after being marked used; it does not itself know whether the first sender was the legitimate Client. DPoP also does not directly sign the entire request body or query string (`htu` rules omit query/fragment); therefore, transport protection, Client endpoint/device protection, and idempotency or business data binding are still needed when required.

### Server-provided nonce

When the AS or RS applies a **DPoP nonce** mechanism, the server can require the Client to create a new proof containing a specific nonce. A request missing a nonce or with an unsuitable nonce can be challenged:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_NONCE_DEMO
```

This is a **challenge example** for a protected resource; protocols and error codes at the token endpoint have their own rules. A nonce helps the server control freshness but **must not be treated as an absolute anti-replay secret**; validity, expiration, and proof verification must still be enforced as required. A nonce does not replace signatures/JWK binding.

### Why is a bounded time window needed?

If the server keeps `jti` values forever, memory grows without bound. If the server deletes them immediately upon receipt, an old proof can be replayed while `iat` is still valid. Therefore, one must define:

- The `iat`/nonce window accepted by the server.
- The duration to retain `jti` state **covering the entire interval during which the proof can still be accepted**, accounting for clock skew.
- Issuer/RS and DPoP key boundaries to avoid conflating proofs from different Clients.
- Policy when the anti-replay store is unavailable: **fail closed** for endpoints requiring replay protection, do not skip `jti` checks.

**Do not choose a replay store TTL shorter than the window in which a proof can still be valid.** This is a bug that creates a gap where a "proof gets re-accepted" even when nothing changes on the Client side.

## 8. Designing a safe and atomic replay store

If using DPoP, RS/gateways may need a **replay cache** or equivalent mechanism to mark a `jti` as used.

A conceptual replay key:

```text
proof_key = HMAC_SHA256(
    server_internal_key,
    encode_length_prefixed(
        trusted_issuer_or_RS_namespace,
        DPoP_public_key_thumbprint,
        jti
    )
)

ttl = entire_remaining_proof_acceptance_window
```

The HMAC value here is an **internal identifier to reduce metadata exposure**, not something the Client brings to be recognized. The RS must verify the signed proof, token binding, and request before/alongside recording the replay marker as designed.

### Atomic insert-if-absent operation

Example using Redis as part of an implementation approach:

```text
SET <proof_key> "seen" NX PX <ttl_milliseconds>

Result:
  OK   -> chưa thấy key, đánh dấu đã dùng thành công
  nil  -> key tồn tại; từ chối proof trùng
```

This is a **logical command example**, not a production Redis configuration. Key generation, TTL, connection authentication, failover, and data consistency must be designed. With a relational database, **unique constraint + insert** inside a transaction can be used. **Do not use "GET to check if absent; if absent then SET"** as two non-atomic operations because two concurrent requests could both be accepted.

### Illustrative proof verification pseudocode

```text
function verify_dpop_for_access_token(request, token_metadata):
    proof = parse_strict_JWS_from_DPoP_header(request)
    if proof malformed or algorithm_not_allowed:
        deny()
    if not verify_JWS_signature_with_header_JWK(proof):
        deny()
    if proof.typ != "dpop+jwt":
        deny()
    if proof.htm != request.method:
        deny()
    if not matches_DPoP_target_URI(proof.htu, trusted_public_URI(request)):
        deny()
    if proof.iat outside configured_freshness_window:
        deny()
    if nonce_required and not valid_nonce(proof.nonce):
        challenge_with_nonce()
    if not valid_jti(proof.jti):
        deny()
    if proof.ath != hash_presented_access_token_as_DPoP_spec(request.token):
        deny()

    proof_thumbprint = RFC7638_thumbprint(proof.public_JWK)
    if proof_thumbprint != token_metadata.cnf.jkt:
        deny()

    if not atomic_reserve_unused_jti(
        trusted_namespace, proof_thumbprint, proof.jti, sufficient_TTL
    ):
        deny()

    return PROOF_VERIFIED
```

This is **pseudocode**, not a replacement for a vetted JOSE/DPoP library. Production must also accurately handle algorithms, input types, `ath`, URI normalization per RFC 9449, clock skew, nonce policy, issuer/tenant, and token recipient.

### What risks exist in multi-node systems?

If gateway A only remembers `jti` in its own RAM while gateway B does not know, an attacker can send the same proof to two nodes and have it accepted twice. **Shared anti-replay state with appropriate consistency** is needed, or a nonce/partition mechanism designed to prevent using the proof on another node.

When Redis/the store cannot write due to a network error, a system requiring single-use proofs **must not guess and return "proof never used"**. It must report a dependency error or deny per policy.

## 9. DPoP through proxies, gateways, and routing

In a system with a reverse proxy, the public URL signed by the Client may differ from the internal URL after rewriting. For example:

```text
Client ký:
  htm = GET
  htu = https://api.example.test/orders/42

Gateway forward:
  GET http://orders-service.internal/v1/orders/42
```

If the backend directly compares the proof's `htu` against the internal URL, legitimate requests may be rejected. If the backend **trusts `X-Forwarded-Host` self-declared by the Client**, an attacker can tamper with the `htu` check.

**Proper design** requires:

1. Clearly choosing the **DPoP verification point**: gateway or target RS.
2. Determining the trusted **public request URI** from system routes/configuration and RFC 9449 rules.
3. Properly handling scheme/host/path variants, excluding query/fragment in `htu` as required by the profile.
4. Not trusting `Forwarded`/`X-Forwarded-*` headers from untrusted sources; the first proxy must sanitize and reset them at the trust boundary.
5. If the gateway already verified, the backend only trusts internal context **over an authenticated channel** or verifies itself with sufficient required data.

**Do not simply edit `htu` in the JWT proof** after signing: doing so invalidates the signature. Also do not disable URI or method checks to avoid proxy errors. Standardize the canonical URL architecture and run tests.

### Token type and HTTP authentication scheme

With a DPoP-bound access token, the Client typically uses `Authorization: DPoP <access_token>` and additionally sends `DPoP: <proof>` per RFC 9449. Meanwhile, a pure bearer token uses `Authorization: Bearer <access_token>` per RFC 6750.

The RS **must not allow a DPoP-bound token to be used as Bearer** just because introspection returned `active: true`. The AS/RS contract must distinguish token type, sender binding, and proof mechanism.

## 10. Other OAuth flows that also need replay protection

Replay protection does not only concern **resource requests**. OAuth has many credential types with different reuse rules:

| Object | Intended usage rule | How to mitigate replay |
|---|---|---|
| **Bearer access token** | Can be used for multiple API requests while valid. | Protect secrecy, scope/audience/exp/revoke; sender-constrain if needed. |
| **DPoP proof** | Created **fresh per request**; do not re-accept used proofs. | `jti`, `iat`/nonce, `htu`/`htm`, `ath`, and JWK binding. |
| **Authorization code** | **Single use** at the token endpoint, very short lifetime. | Client/redirect binding, PKCE, and atomic code consumption. |
| **Refresh token** | Used to issue new access tokens; has rotation/reuse detection policy. | Sender-constraining or refresh token rotation per Client type/policy; revoke family on reuse detection. |
| **JWT client assertion (`private_key_jwt`)** | Used to authenticate Client at AS, short-lived; must not be used in place of access token. | Signature, `iss`/`sub`/`aud`/`exp`, `jti` anti-replay check per policy. |
| **Data-writing business request** | May be retried due to network even by a legitimate Client. | Idempotency key, unique business constraint, and transaction; distinct from OAuth mechanisms. |

### Authorization Code and PKCE

With Authorization Code + PKCE, the AS must bind the code to the Client, redirect URI, and `code_verifier` per grant; an authorization code must be **consumed once**. If a code is resent after being exchanged for tokens, the AS must not issue new tokens from the same code. PKCE protects against a code being intercepted and exchanged at the token endpoint, but **does not prevent replay of the already-issued access token**.

```text
Client nhận code C, có verifier V đúng
  -> POST /token(code=C, verifier=V)       -> thành công một lần
  -> POST /token(code=C, verifier=V) lại   -> invalid_grant / không cấp token
```

Do not use an already-consumed code as a reason to reissue tokens when the Client times out without a dedicated recovery/idempotency mechanism designed by the AS.

### Refresh token rotation and reuse detection

For some Clients, especially public Clients, the AS may issue **rotating refresh tokens**:

```text
T0: Client giữ refresh token R1
T1: Client dùng R1 -> AS cấp access token A2 và refresh token R2
T2: R1 không còn là refresh token được phép sử dụng
T3: Attacker phát lại R1 -> AS phát hiện reuse
T4: AS thực thi chính sách ứng cứu (ví dụ revoke token family)
```

**Rotation does not always allow the AS to tell who the attacker is.** A legitimate Client might also mistakenly retry R1 after the response at T1 was lost, or multiple tabs might refresh simultaneously. The AS needs a family/reuse detection policy; the Client needs **single-flight refresh** and a way to handle uncertain outcomes rather than retrying blindly.

Revoking a refresh token may affect access tokens per AS policy, but **not all issued access tokens are revoked immediately at every RS by default**: there are still caches, replication, and cascade contracts.

### JWT client assertion

In `private_key_jwt`, the Client signs an assertion intended for the **AS/token endpoint**. The assertion has a short `exp`, `aud` matching the AS; when required by policy, `jti` must be unique and the AS uses a replay store within the acceptance window. **A valid signature on an already-used assertion** should still not be re-accepted under a single-use policy.

## 11. Token replay protection does not equal duplicate business execution prevention

A **validly authenticated** request can still be sent twice:

```http
POST /payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer opa_DEMO_VALID_ACCESS_TOKEN
Idempotency-Key: pay-req-unique-4a29
Content-Type: application/json

{
  "order_id": "order-42",
  "amount": 10000
}
```

For example, a Client sent a payment request, the API executed the transaction, but the response was lost. The Client retries. Even if the token is DPoP-bound and the Client generates a **new valid proof** for the retry, the RS could still process **two payments** if the API does not deduplicate at the business layer.

**Distinguish the two layers:**

- **OAuth replay protection:** prevents unauthorized parties from reusing tokens/proofs/codes/refresh credentials.
- **Business idempotency:** prevents a business operation from executing multiple times unexpectedly, even by a legitimate Client.

### Safe idempotency design patterns

An endpoint performing financial mutations can:

1. Accept a unique **`Idempotency-Key`** per logical operation generated by the Client.
2. Bind the key to the **principal/tenant, endpoint, and request content** using a fingerprint per policy, preventing others from using the key to read results outside their permissions.
3. Record processing status and result **atomically** with a transaction/unique constraint when feasible.
4. If the same key and same request are retried, return the recorded result or processing status per contract.
5. If the key matches but payload/context differs, reject as a conflict instead of executing another transaction.
6. Set business-appropriate retention, monitor duplicates, and do not use DPoP `jti` as a business idempotency key.

**A new DPoP proof does not mean a new business operation must be executed.** Conversely, rejecting a replayed DPoP proof does not replace idempotency when a legitimate request has a new proof.

## 12. How revocation, expiration, and caching affect the attack window

Suppose bearer token `A` is exposed before expiring:

```text
T0: AS phát A, exp=T0+600
T1: Kẻ tấn công lấy A
T2: Attacker bắt đầu replay tại RS
T3: AS phát hiện và revoke A
T4: RS hết positive introspection cache hoặc nhận invalidation
T5: RS từ chối mọi lần dùng A mới theo chính sách
```

**From T1 until the revocation status takes effect at the RS** is the risk window. For bearer tokens, narrow scope/audience/short TTL reduce the scope of damage, whereas sender-constrained tokens make the **standalone token** hard to use by another party even while `active: true`.

### Introspection caching

The RS/gateway may cache `active: true` results if allowed by the AS. In that case:

- **Do not cache beyond the token's `exp`** when metadata includes this field.
- **Do not ignore `Cache-Control: no-store`** or AS limits.
- **TTL must meet the revocation latency budget**; a 60-second active cache is unsuitable for a 5-second revocation SLA without reliable invalidation.
- **Do not treat introspection errors as proof the token is active**; with an expired cache, fail closed.
- **Cache keys must bind issuer/tenant/token kind** and avoid exposing raw tokens in logs/metrics.
- Even with a valid `active` cache hit, the RS must still verify the **new DPoP proof of the current request** or mTLS binding; do not cache the conclusion `proof P was valid` as permission to reuse `P`.

### Fault handling when AS is unavailable

An RS receives an opaque access token and a DPoP proof, but AS introspection times out. The RS must not conclude on its own that "the proof is validly signed so the token must be active." A DPoP proof is **sender proof**, not a replacement for the AS's token status. If there is no unexpired, permitted cache entry, **do not grant access**, typically returning a dependency error such as HTTP 503.

### Revoking tokens after detecting replay

When there are signs of genuine replay, the AS may revoke the token, grant, or refresh token family per policy. A duplicate DPoP proof `jti` can also occur due to improper Client retries or proxy duplication; **do not automatically conclude an account is compromised from a single duplicate** without context and risk assessment.

## 13. Verification across Gateways and multiple Resource Servers

Replay protection can break if only one RS validates properly while another route/backend lets the token through.

| Architecture | Points to protect |
|---|---|
| **Pass-through gateway** | Backend RS must verify token, audience, scope, and sender binding when applicable. |
| **Gateway as shared verification point** | Gateway verifies fully, internal context is protected; backend cannot be bypassed directly or receive spoofed headers. |
| **Both gateway and backend verify** | Both must have a clear contract on proof, key binding, URI, and anti-replay; avoid one accepting a replayed proof unseen by the other. |
| **Multi-region/multi-node** | Replay store/nonce policy must have appropriate consistency; do not use isolated local RAM allowing cross-node replay. |
| **Token exchange between APIs** | Do not forward a token with `aud=A` to API B; must obtain a token with the right audience via AS/appropriate policy. |

### Untrusted headers

An attacker can send self-asserted `X-User-Id`, `X-Client-Cert`, `X-DPoP-Verified`, or `X-Scopes`. No header automatically becomes verified proof just because its name contains "Verified". The gateway must **strip external headers**, reset verified context over an authorized internal connection, or use signed messages/trusted contracts.

If DPoP is verified at the gateway, the backend can skip parsing the raw proof **only if** it is protected from direct requests and verified context is passed securely. If the backend is an independent RS, it may need the token/proof and public URL to verify on its own, and must be designed accordingly.

## 14. Test matrix for detecting replay

A sample system has AS `https://auth.example.test`, Resource Server `orders-api`, audience `api://orders`, scope `orders:read`.

### A. Bearer tokens and introspection

| Test case | Expectation |
|---|---|
| Client uses a valid bearer token multiple times within TTL. | May be accepted multiple times; **this is expected behavior** for bearer tokens. |
| Attacker copies a valid bearer token, calls matching audience/scope. | If **only bearer protection** exists, the token may be accepted: proves additional defense layers are needed. |
| Random nonexistent token or token modified by one character. | Introspection inactive, RS rejects. |
| Expired or revoked token. | RS rejects once the new status takes effect per policy/cache. |
| Active token with wrong audience. | RS rejects tokens not intended for the target API. |
| Active token missing scope. | RS rejects operation lacking permission, typically 403. |
| Introspection timeout and no valid cache. | Fail closed, typically 503; do not substitute proof/Client ID for AS status. |
| Token revoked while RS still holds positive cache within allowed TTL. | Measure detection window and compare to SLA; do not promise instant effect if design does not guarantee it. |

### B. DPoP tokens and proofs

| Test case | Expectation |
|---|---|
| DPoP-bound access token + fresh proof signed with matching key, matching method/URI/ath, valid nonce if required. | Passes DPoP check, proceeds to token and permission checks. |
| Only DPoP-bound token exposed, attacker signs proof with another key. | Rejected because JWK thumbprint does not match token binding. |
| Attacker resends exact token + already-used proof `jti=J1`. | Rejects duplicate proof within validity window. |
| Proof for `GET` used at `POST`. | Rejected for wrong `htm`. |
| Proof for `/orders` used at `/payments`. | Rejected for wrong `htu`; token audience must also be checked. |
| Proof has `ath` of token B while request presents token A. | Rejected for `ath` mismatch. |
| Proof is outside allowed `iat` window. | Rejected; valid signature does not override time window. |
| Server requires nonce but proof has missing/wrong nonce. | Challenged/rejected per DPoP nonce policy. |
| Proof has invalid signature, `alg=none`, wrong claim types. | Rejected; do not fall back to bearer mode. |
| Two requests with same `jti` hit two RS nodes simultaneously. | Replay store/equivalent mechanism allows **only one use** per policy. |
| Replay store network error or loss of consistency. | Do not allow proof when anti-replay cannot be guaranteed. |
| DPoP-bound token sent under `Authorization: Bearer` without proof. | Rejected; do not downgrade sender binding mechanism. |

### C. mTLS, code, refresh, and business logic

| Test case | Expectation |
|---|---|
| mTLS-bound token sent with matching certificate and all other constraints met. | May be allowed. |
| mTLS-bound token exposed, attacker uses another certificate. | Rejected for sender binding. |
| Gateway receives spoofed `X-Client-Cert` without real mTLS. | Does not trust header, does not bypass certificate check. |
| Successfully used authorization code sent a second time. | Do not issue tokens a second time; typically `invalid_grant` error. |
| Refresh token R1 rotated to R2, R1 resent. | Reuse detected, family/revocation handled per policy. |
| Already-used JWT client assertion `jti` replayed. | AS rejects per assertion anti-replay policy. |
| Legitimate Client retries payment POST with **new** DPoP proof. | Business idempotency prevents unintended duplicate transaction. |
| Tenant A's token used at tenant B. | Rejected per issuer/tenant/audience, even with a validly signed proof. |

### Time and concurrency tests

Set a fake clock in epoch seconds and a separate monotonic clock for TTL:

```text
T0       : RS chấp nhận proof J1 và reserve replay key
T0 + 1s  : Proof J1 được gửi lại, phải từ chối
T0 + 2s  : Client tạo proof J2 mới, đúng binding, có thể được chấp nhận
T0 + W   : Proof J1 đã quá freshness window, vẫn không được chấp nhận
T0 + W+1 : Replay entry J1 có thể được dọn sau khi proof chắc chắn hết hạn
```

Test **exact time boundaries**, not just `sleep`. If the replay key's TTL expires before the proof's acceptable expiration, the test must catch the ability to replay an old proof. If multiple nodes handle requests, use a barrier to fire two requests simultaneously and verify atomicity.

## 15. Distinguishing errors and HTTP responses

An RS must classify errors by **security boundary**, instead of turning every issue into a Bearer token error:

| Case | Typically appropriate response | Notes |
|---|---|---|
| Missing/invalid access token; token expired/revoked. | **401 Unauthorized**, `WWW-Authenticate` per appropriate scheme. | Do not expose raw token, subject, or revocation details. |
| Token active but missing scope/permission. | **403 Forbidden**, possibly `insufficient_scope`. | Refreshing the token does not automatically solve missing permissions. |
| DPoP proof invalid signature, invalid binding, or replayed. | **401** / DPoP challenge per RFC 9449. | Do not switch to Bearer or skip proof checks. |
| Missing required nonce when using DPoP nonce. | Challenge with `use_dpop_nonce` and nonce per profile. | Must use a new proof; do not replay the old proof verbatim. |
| AS introspection timeout/HTTP 5xx, invalid cache. | **503 Service Unavailable** or dependency error per contract. | Do not infer active/inactive from network errors. |
| Replay store/KMS unavailable. | Do not grant access; monitored dependency error. | Do not allow due to inability to record `jti` marker. |
| Duplicate idempotency key with different payload. | **409 Conflict** or code per API contract. | This is a business error/condition, not a conclusion that the token was replayed. |

**HTTP 200 from the introspection endpoint does not mean the token is valid** if the body is `{"active":false}`. And even `{"active":true}` **does not prove sender possession** for sender-constrained tokens; the RS must verify the proof/certificate separately.

## 16. Replay detection, audit, and response

Not every rejected request is an attack. Signals must be observed to distinguish network/Client bugs from suspicious situations.

### Telemetry to record

| Metric/event | Meaning |
|---|---|
| Rate of `invalid_token` and introspection `active:false` results. | Track invalid, expired, or revoked tokens. |
| `DPoP jti duplicate` by issuer/RS and protected key thumbprint. | Sign of proof reuse or improper Client retry. |
| Proof `htm`/`htu`/`ath` mismatch. | Detect proxy misconfiguration, token substitution, or replay attempts at wrong target. |
| mTLS certificate binding mismatch. | Token does not match sender certificate proof. |
| Proof/nonce expiration rejections. | Clock skew, old proof replay, or Client misconfiguration. |
| Single token used abnormally across many sources/regions in a short time. | Suggests shared/exposed token; **not definitive proof** due to NAT/proxy/mobile. |
| Revoke-to-RS rejection latency, positive cache age. | Evaluate response capability and revocation SLA. |
| Replay key store errors, rate limits, and concurrent requests. | Detect fail-open windows or overload. |

**Do not log** raw bearer tokens, refresh tokens, `Authorization`, full DPoP proofs, or private keys. Correlation IDs and permissioned internal/HMAC identifiers may be used to link events, avoiding creating credential copies in observability systems.

### Response procedure on suspected replay

1. **Contain** the affected token/Client/issuer/tenant, credential type, and detection point.
2. **Revoke** the token/grant/family as policy and risk level permit; if DPoP/mTLS private key compromise is suspected, handle the **key/certificate lifecycle** as well.
3. **Invalidate caches** via a reliable mechanism or wait out bounded TTLs; measure blocking latency at each RS.
4. **Investigate the leak source**: proxy logs, APM, frontend XSS, Client device, secret store, backend forwarding.
5. **Audit side effects already executed**; revocation does not roll back changes already performed by APIs.
6. **Adjust policies** for TTL/audience/scope, endpoint validation, replay store, and monitoring based on findings.

An attacker who already has the token and corresponding key can generate **valid new proofs**; `jti` anti-replay does not solve a **compromised device or signing key**. The key must be protected/rotated and corresponding permissions revoked.

## 17. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming opaque tokens have no payload so they cannot be replayed. | Exposed token remains a valid bearer credential. | Protect tokens and use sender-constraining when needed. |
| Only introspecting `active:true` and letting all requests pass. | Fails to check sender, audience/scope, and binding state. | Verify all conditions and proof/certificate. |
| Using access token's `jti` as a single-use code per API request. | Blocks legitimate requests using the same access token. | Distinguish access token ID from **DPoP proof jti**. |
| Checking only DPoP signature, skipping `cnf.jkt` or `ath`. | Attacker's proof might not be bound to the presented token. | Verify key thumbprint and access token hash per spec. |
| Storing DPoP `jti` in local RAM on each gateway node. | Proof can be replayed across other nodes. | Atomic shared state/equivalent mechanism, proper TTL. |
| Replay cache TTL shorter than proof freshness window. | Old proof can be re-accepted once the key is evicted. | Ensure retention covers the acceptance window. |
| Using check-then-set instead of atomic reserve. | Two concurrent requests both see `jti` as absent. | Atomic insert-if-absent/unique constraint. |
| Skipping `htm`/`htu` when a proxy rewrites URLs. | Proof reused on wrong method/path or RS URL spoofed. | Trusted canonical public URI and test at gateway. |
| Accepting DPoP-bound token as Bearer when proof is missing. | **Downgrade** bypassing sender binding. | Enforce token type and scheme, fail closed. |
| Assuming `private_key_jwt` automatically makes access tokens DPoP/mTLS-bound. | AS authenticates Client at issuance but bearer token can still be reused. | Implement separate token binding at AS/RS. |
| Setting only a long `exp` without revocation/caching policy. | Replay window is too large if token is exposed. | Appropriate TTL, revocation, and monitoring. |
| Allowing requests when replay store/AS fails. | Fail open under infrastructure failure, increasing replay risk. | Do not grant access if required proof/evidence is missing. |
| Assuming DPoP automatically prevents duplicate payments. | Legitimate request with a new proof still creates duplicate side effects. | Business-layer idempotency. |
| Logging full tokens/proofs for investigation. | Telemetry itself becomes a new replay source. | Redact and use safe audit references. |

## 18. Design checklist and self-check questions

Before deploying replay protection to production, review:

1. **Clear threat model:** can an attacker obtain only the token, both token and proof, or use the Client's private key?
2. **Bearer tokens protected end-to-end:** HTTPS/mTLS on required hops, no leaks via logs, URLs, proxies, and caches.
3. **AS issues properly scoped tokens:** minimal scopes, narrow audience, suitable TTL and revocation policy.
4. **RS verifies trusted status:** opaque tokens via introspection or equivalent authoritative source; checks `active`, audience, scope, expiration, and object permissions.
5. **Sender binding enforced where the token is received** if using mTLS-bound access tokens or DPoP; not merely enabled at the token endpoint.
6. **DPoP proof fully checked:** algorithm/signature, `typ`, `jwk`, `jti`, `htm`, `htu`, `iat`, `ath`, nonce if required, and `cnf.jkt`.
7. **Consistent replay store:** atomic reserve, TTL covering valid proof window, bound to key/issuer/RS, handles multi-node and outages fail-closed.
8. **Gateway and backend have a trust boundary:** do not trust Client-sent certificate/identity headers, do not skip checks due to URL rewriting.
9. **Refresh/code/Client assertion have separate anti-reuse mechanisms:** PKCE + single-use code, refresh rotation/sender-constraining, assertion `jti` per policy.
10. **Business logic has separate idempotency** for critical write operations; do not use DPoP proof as an idempotency key.
11. **Full-path and fault-injection testing:** exposed token, duplicate proof, key mismatch, URI/method mismatch, caching, revocation, concurrency, and store outage.
12. **Safe incident response and observability:** correlation, replay metrics, revoking tokens/grants/keys when needed, no credential leaks in logs.

### Self-check questions

**1. Does an opaque token still showing `active: true` prove the current request was sent by the Client to which the token was issued?**  
No. Introspection confirms token status, not the party holding the bearer credential. Someone with a stolen token can get the same result.

**2. Why is a JWT access token having a `jti` not enough to prevent replay?**  
Because the same JWT can still be used multiple times within its lifetime. `jti` in an access token is usually the token's ID, **different from the `jti` of a per-request DPoP proof**.

**3. When using DPoP, can an attacker with an access token but without the corresponding private key create a valid new proof?**  
No, if the RS properly checks the `cnf.jkt` binding. A proof signed with another key will not match the access token bound by the AS.

**4. Why must `jti` reuse be prevented in DPoP?**  
Because an attacker can copy **the entire proof** along with the token/HTTP method/URI. The signature and `ath` remain valid when replaying the entire packet; replay store/nonce/freshness protect against that scenario.

**5. Can DPoP completely replace introspection for opaque tokens?**  
No. DPoP proves key possession and binds the request; introspection/trusted AS source determines whether the token is active, has the right audience/scope/expiration.

**6. If a legitimate payment request is retried with a new DPoP proof, does the system automatically prevent double payment?**  
No. Idempotency and transactions/unique business constraints are needed at the API.

## 19. Takeaways

- **A replay attack** is reusing captured credentials/messages; **opaque tokens do not automatically prevent replay** even though they are hard to guess and claims cannot be read.
- **Bearer tokens can be legitimately used multiple times**, so do not handle replay by treating every second appearance of an access token as an attack.
- **RFC 7662 Introspection** checks token status but **does not prove the identity of the party presenting a bearer token**. Scope, audience, TTL, and revocation help limit risk, not replace sender binding.
- **mTLS-bound access tokens (RFC 8705)** require the recipient to check that the Client certificate matches the token's binding.
- **DPoP (RFC 9449)** uses per-request JWT proofs binding `htm`, `htu`, `ath`, `iat`, `jti`, nonce when applicable, and the token's public key thumbprint; proof replay must be prevented **atomically** across nodes.
- **Authorization codes, refresh tokens, and client assertions** have their own single-use/rotation/anti-replay rules, distinct from bearer access tokens.
- **OAuth replay protection differs from business idempotency**; both are needed when API operations can cause side effects.
- **Every verification point must fail closed**, protect caches and gateway/backend paths, and monitor/revoke according to the real risk window.

### Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
