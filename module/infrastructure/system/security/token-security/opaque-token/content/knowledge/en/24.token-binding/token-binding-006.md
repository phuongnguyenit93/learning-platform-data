# Bearer vs. Sender-Constrained Tokens

## 1. Opening scenario: the token is still valid, but who is using it?

An application `orders-mobile` receives an **opaque access token** `T1` from the **Authorization Server (AS)** and sends the token to the **Resource Server (RS)** to read an order:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

The RS calls **token introspection** at the AS, receives `active: true`, matching issuer, audience, scope, and expiry; the request is allowed if the user also has permission to view order 42.

However, if `T1` is copied from logs or the Client device, **whoever holds the copy can attempt to send the same request**. With a bearer token that has no sender binding, **the token value itself is the proof carrying access rights**; the RS has no independent cryptographic proof that the request was sent from the original legitimate Client.

To reduce this risk, OAuth has **sender-constrained token** designs: the token is bound to a specific key or certificate; on every use, the sender must also **prove possession of that key/certificate**. Two important mechanisms are:

- **DPoP (Demonstrating Proof of Possession, RFC 9449)**: The Client signs a proof JWT with a private key and sends the proof together with the access token.
- **mTLS certificate-bound access token (RFC 8705)**: The token is bound to a TLS Client certificate; the verifying party checks that the current certificate matches the binding information.

This lesson belongs to the **Token binding** chapter, specifically the topic **“Bearer vs. Sender-Constrained Tokens”**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. We will connect these two mechanisms with **opaque tokens, RFC 7662 introspection, scope, audience, expiration, revocation, caching, replay protection, and fault tolerance**.

> **Key takeaway:** Sender-constraining does not make an access token valid on its own. It adds the question **“does the sender prove it holds the exact key/certificate to which the token is bound?”** alongside checks for `active`, issuer, audience, scope, expiration, and resource permissions.

## 2. Where do bearer and sender-constrained tokens truly differ?

### 2.1. Bearer token

Under the **RFC 6750** model, a bearer token is used based on **possessing the token value**; any party holding the token can use it within its validity scope unless other constraints exist. Therefore, a bearer token must be treated as a **secret credential** and must never be placed in URLs or logs.

```text
Request hợp lệ ở mức credential bearer:
  Authorization: Bearer <access_token>

Nếu attacker sao chép được access_token:
  attacker có thể thử gửi Authorization: Bearer <cùng token>
  RS phải dựa vào các bảo vệ khác để phát hiện/ngăn lạm dụng.
```

TLS protects the token in transit, but **cannot prevent the token from being extracted at endpoints, logs, APM, or Client storage**.

### 2.2. Sender-constrained token

The AS binds the token to a **cryptographic key** or **TLS client certificate**. The RS must verify simultaneously:

1. **The token** was issued by the AS, is still valid, and is intended for this RS.
2. **The proof** from the request uses the exact key/certificate bound to the token.
3. **Anti-replay conditions** and the request context required by the binding method are also valid.

```text
Quyết định cuối cùng:
  token_valid
  AND sender_proof_valid
  AND sender_binding_matches_token
  AND scope_and_audience_allow_request
  AND resource_authorization_allows_request
```

If an attacker only has the **token string** without the associated private key/certificate, copying the token is **usually not sufficient** to use it on an endpoint that properly enforces the sender constraint.

| Criterion | Bearer access token | Sender-constrained access token |
| --- | --- | --- |
| Proof of usage | Possession of the token | Possession of the token **and** a valid proof/certificate |
| Standalone copied token | Can be used if still valid and authorized | Usually rejected due to missing proof |
| Ease of implementation | Simpler | Must issue bindings, verify proofs, and manage keys |
| Protection against an attacker obtaining both token and key | No | **Not guaranteed** if the attacker compromises both |
| Scope/audience/object authorization | Still mandatory | Still mandatory |
| Revocation and expiry | Still required | Still required |
| Compatible with opaque tokens? | Yes | **Yes**, via introspection/binding metadata |
| Compatible with JWT access tokens? | Yes | Yes, via verified binding claims |

## 3. Sender-constrained is not synonymous with JWT, opaque, or the old OAuth “Token Binding”

Three design axes must be separated:

1. **Token format:** Opaque string or structured JWT?
2. **Token validation:** Online introspection, local JWT verification, or a hybrid model?
3. **Token presentation:** Bearer requiring only the token, or sender-constrained requiring an accompanying proof?

Architecturally valid examples:

| Token format | Validation method | Presentation style |
| --- | --- | --- |
| Opaque | RS calls RFC 7662 introspection | Bearer |
| Opaque | RS calls RFC 7662 introspection and reads `cnf` per contract | DPoP |
| Opaque | RS calls introspection and checks Client TLS certificate | mTLS certificate-bound |
| JWT | RS verifies AS signature/claims | Bearer |
| JWT | RS verifies signature/claims and `cnf.jkt`, verifies DPoP proof | DPoP |
| JWT | RS verifies signature/claims and `cnf["x5t#S256"]`, verifies mTLS client cert | mTLS certificate-bound |

**`cnf` (confirmation)** is the metadata structure used to express binding to a key/certificate according to the applicable profile. Not every token has `cnf`; not every RS is granted the same metadata by the AS during introspection.

In addition, the term **“token binding”** in the chapter title may be used in the broad sense of binding a token to its sender. Do not equate **current DPoP/mTLS profiles** with requiring browser support for a specific historical Token Binding standard.

## 4. Threat model: what attacks does sender-constraining prevent?

Suppose an attacker has permission to **read access logs** of a misconfigured proxy containing an unexpired bearer token:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant R as Resource Server
    participant X as Bên có bản sao token
    C->>R: Authorization: Bearer T1
    R-->>C: API response hợp lệ
    Note over X: Attacker lấy T1 từ log bị lộ
    X->>R: Authorization: Bearer T1
    Note over R: Không có ràng buộc bên gửi
    R-->>X: Có thể thành công nếu token và quyền còn hợp lệ
```

If `T1` is a sender-constrained token and the RS checks binding properly, the attacker **cannot simply take T1 and present it as a bearer token**. They must also possess the corresponding **DPoP signing key** or **private key used for the mTLS certificate**, depending on the profile.

However, the following situations can still be dangerous:

- **Malware/XSS running inside the Client itself** can invoke signing functions using the key even when the private key is non-exportable in some environments.
- **An attacker obtaining both the token and the private key** can generate valid proofs.
- **An endpoint with a business authorization flaw** allows reading data from the wrong tenant even with a sender-bound token.
- **An RS skipping `cnf` checks** or falling back to bearer inadvertently turns a sender-bound token into a bearer token.
- **A DPoP proof being replayed** when the freshness window or `jti` cache is implemented incorrectly.
- **TLS client certificate metadata being spoofed** at a hop behind a reverse proxy.

Therefore, the practical goal of sender-constraining is **to reduce the value of a stolen token on its own**, not to claim immunity against every form of Client compromise or API abuse.

## 5. Bearer token flow via opaque introspection

A typical bearer token flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: Authorization/token request
    A-->>C: opaque bearer access token
    C->>R: Authorization: Bearer T1
    R->>A: POST /introspect token=T1 + xác thực RS
    A-->>R: active, issuer, audience, scope, exp
    R->>R: Kiểm quyền API và bản ghi
    R-->>C: 200 nếu được phép
```

Example introspection response:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

This is the standard model, **with no sender-binding proof**. The AS returning `active:true` does not mean the AS verified the network source or key of the **current HTTP request** to the RS.

The AS may know the token belongs to Client `orders-mobile`, but **`client_id` in introspection does not by itself prove that the request the RS is receiving actually came from an instance of that Client**. One must distinguish the Client identity in the grant record from the current request's proof.

## 6. What is DPoP and how is it attached to a request?

**RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** allows a Client to prove it holds a **private key** via a **DPoP proof JWT** signed with an asymmetric key. The AS binds the access token to the corresponding **public key**, typically represented by a **JWK thumbprint**.

DPoP does not require the RS to see the private key. The Client only sends a signed proof; the RS verifies the signature using the public key and matches the public-key thumbprint against the token's binding.

A request calling an RS with a DPoP-bound access token looks like:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_example_T2
DPoP: <signed-dpop-proof-jwt>
Accept: application/json
```

**Mandatory semantic differences:**

- `Authorization: DPoP <access_token>` presents the access token via the **DPoP authorization scheme**, not `Bearer`.
- `DPoP: <proof-jwt>` carries the signed proof intended for the **current request**.
- The token must be **bound by the AS to the public key** used by the proof. **Merely adding a DPoP header to a bearer request does not turn a bearer token into a sender-constrained token**.
- If the RS accepts a DPoP-bound token via `Bearer` and silently skips the proof, it can create a **downgrade vulnerability**.

DPoP is often suitable for Clients without convenient mTLS PKI infrastructure, yet keys must still be protected and proof checks and nonce/replay handling must be implemented per the profile.

## 7. DPoP at the token endpoint: the AS binds the access token to a key

At the token request step, the Client creates a DPoP proof for the **token endpoint** using the private key it manages.

```http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <proof-signed-for-POST-https://auth.example.test/token>
Accept: application/json

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-code-verifier>
```

The example above **has no client secret because it illustrates a public Client** using Authorization Code + PKCE. For a confidential Client, the AS may require additional **client authentication**, such as HTTP Basic, `private_key_jwt`, or mTLS depending on registration. **DPoP does not by default replace mandatory client authentication** for a confidential Client.

The AS must verify the grant/code/PKCE, DPoP proof, Client policy, scope, audience, lifetime, and key binding; if successful, the AS can return a **DPoP-bound access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "otk_example_T2",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders.read"
}
```

`token_type: "DPoP"` tells the Client it must present the token according to the DPoP profile. The AS also internally stores **token → JWK thumbprint**, even though the issued token is **opaque** and the Client cannot read the `cnf` claim.

Issuing a token with a DPoP proof **does not guarantee that subsequent API requests use the right key** if the RS does not enforce the binding. **The AS and RS must share a single verification contract**, including how binding metadata is provided to the RS.

## 8. Structure of a DPoP proof JWT

A DPoP proof is a JWT with protected header and claims specified by RFC 9449. Example **decoded header and payload for illustration**, not a usable signed JWT:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x>",
    "y": "<public-y>"
  }
}
```

```json
{
  "jti": "proof-unique-id-6df1",
  "htm": "GET",
  "htu": "https://orders-api.example.test/orders/42",
  "iat": 1893455100,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-nonce-if-required>"
}
```

Explanation:

| Field | Meaning | Key check |
| --- | --- | --- |
| Header `typ` | Proof type `dpop+jwt` | Do not confuse a proof JWT with an access token |
| Header `alg` | Allowed asymmetric signing algorithm | Reject `none` or algorithms outside policy |
| Header `jwk` | Public key to verify signature | Public part only; verify signature then compute thumbprint |
| `jti` | Unique ID of a proof | Prevent replay using appropriate state within the acceptance window |
| `htm` | HTTP method | Must match the actual request method |
| `htu` | Target HTTP URI | Compare against canonicalized request URI, **excluding query/fragment** per profile |
| `iat` | Time the proof was created | Freshness, small controlled clock skew |
| `ath` | Access token hash | **Mandatory when the proof is used at an RS with an access token** |
| `nonce` | Nonce required by the receiver, if applicable | Reject proofs with missing/wrong nonce per contract |

**Do not put the private key in the JWT header.** The JWK in the header is the **public key**. The RS must not merely decode the payload and trust its fields; it must **verify the signature and key binding**.

### `ath` is not the token hash used for database lookup

`ath` is the **base64url of SHA-256 over the access token value** per RFC 9449. It binds the proof to the **presented access token**. It is not `cnf.jkt`, not the HMAC used to store tokens at the AS, and does not replace introspection.

```text
ath = BASE64URL_NO_PADDING( SHA256(ASCII(access_token)) )

cnf.jkt = JWK_THUMBPRINT(public_key)

ath và cnf.jkt có đầu vào và vai trò HOÀN TOÀN khác nhau.
```

A DPoP proof at the **token endpoint** has a different context from a proof sent to an RS: `ath` is required when accompanying an access token to an RS, **not by adding an `ath` of an unissued access token** to the initial token request.

## 9. Flow of a DPoP-bound opaque token from issuance to RS

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client giữ private key
    participant A as Authorization Server
    participant R as Resource Server
    C->>C: Sinh key pair và DPoP proof cho token endpoint
    C->>A: POST /token + DPoP proof
    A->>A: Validate proof, grant, scope, audience
    A->>A: Lưu opaque token T2 gắn với cnf.jkt
    A-->>C: access_token=T2, token_type=DPoP
    C->>C: Ký DPoP proof mới cho GET /orders/42
    C->>R: Authorization: DPoP T2 + DPoP proof
    R->>A: POST /introspect token=T2 + RS credential
    A-->>R: active=true, aud, scope, cnf.jkt, exp...
    R->>R: Verify token metadata + chữ ký DPoP proof
    R->>R: So jkt + ath + htm/htu + iat/jti/nonce
    R->>R: Kiểm quyền đơn hàng 42
    R-->>C: 200 nếu mọi điều kiện đạt
```

The diagram **does not imply that an RSA/EC private key is automatically protected merely by using DPoP**. The Client needs key lifecycle controls. Introspection may be cached by the RS per policy, but **the DPoP proof for the current request must be verified individually on every request**, not only once on a cache miss.

## 10. In what sequence does the RS verify a DPoP proof?

An RS receiving DPoP tokens should use a vetted library/validator rather than writing a custom JOSE handler. Necessary logical conditions include:

1. **Check that the request uses the right token presentation method**: `Authorization: DPoP` and `DPoP` header per contract; reject tokens placed in URLs.
2. **Verify the access token**: introspection from a trusted AS or JWT validation per profile; require `active:true`, matching issuer, audience, lifetime, and policy.
3. **Check that the token has a sender binding**: obtain `cnf.jkt` (or equivalent verified metadata) from an authoritative source. Do not trust a thumbprint self-declared by the Client independently of the token.
4. **Parse the proof JWT with size/syntax limits**, allowed asymmetric signing algorithm, and valid `typ`/`jwk` header.
5. **Verify the proof signature** with the public key in `jwk`; compute the JWK thumbprint per the profile mechanism and compare it strictly against `cnf.jkt`.
6. **Verify `htm`/`htu`** against the method and target URI of the actual request, following specified canonicalization rules.
7. **Verify `ath`** against the hash of the exact access token presented in `Authorization`.
8. **Verify `iat`/`nonce`** per freshness policy and allowed clock skew; handle server nonce if required.
9. **Prevent `jti` replay** within the defined key context and validity window, using atomic operations when needed across multiple RS instances.
10. **Check business authorization**: route scope, tenant, subject, ownership, and quotas.

A failed step must not be silently skipped to accept the token in **Bearer** mode. If the RS supports both token types, **policy must distinguish the token type and appropriate presentation method**, preventing downgrades.

### Why does the RS need introspection even when the DPoP proof has a valid signature?

The proof signature only proves that **the sender possesses the private key for the public key in the proof**. It **does not prove that the AS issued the token**, that the token is still active, matches the audience, has not been revoked, or carries `orders.read`. The RS still needs **authoritative token metadata**, which for opaque tokens is typically introspection.

## 11. Preventing DPoP replay: `jti`, `iat` window, and nonce

An attacker can copy **the entire signed request** from a proxy/log. Even without the private key to sign a new request, they can try **replaying that exact old proof** within a short window if the receiver has no anti-replay control.

Defenses include:

- **Unique `jti`** per proof; track accepted IDs within the required window.
- **`iat` freshness**: proofs that are too old or too far in the future are rejected per profile and clock policy.
- **Server nonce** if the mechanism applies: the Client must use the valid nonce issued by the receiver.
- **`htm`/`htu`/`ath`**: restrict using the proof for a different method, URI, or access token.

```text
replay_key =
  HMAC(replay_cache_secret,
       receiver_identity || public_key_thumbprint || jti)

if proof_is_valid_and_fresh:
    inserted = atomic_insert_if_absent(replay_key, ttl=freshness_window)
    if not inserted:
        reject_duplicate_proof()
else:
    reject_invalid_proof()
```

**The example above only illustrates a replay cache management method**, and does not replace the specific rules of RFC 9449. The receiver must ensure the replay cache and retention period **match the freshness/nonce acceptance**, and RS instances share state or route requests via an appropriate secure mechanism.

### Two common mistakes

1. **Replay cache stored only in per-node RAM:** the same request routed via a load balancer to a different node can be accepted again.
2. **Checking only `jti` without verifying signature/key:** an attacker can send arbitrary `jti` values to fill the cache, causing DoS or false alerts.

Do not write raw DPoP proofs, access tokens, or private keys into APM/logs. Proofs contain public keys and metadata that may be collected, yet data volume, size, and access permissions must still be restricted.

## 12. `htu` and reverse proxies: do not compare the wrong URL

`htu` describes the target HTTP URI according to DPoP rules. In requests traversing a reverse proxy:

```text
Client gửi:
  https://orders-api.example.test/v1/orders/42

Gateway route nội bộ:
  http://orders-service.internal/orders/42

DPoP htu:
  https://orders-api.example.test/v1/orders/42
```

If the RS only looks at the **URI after proxy rewriting**, it can **mismatch** `htu` and reject legitimate requests. Conversely, if the RS trusts any Client-sent `X-Forwarded-Host`/`X-Forwarded-Proto`, an attacker can attempt to trick the match.

Design requirements:

- Define an authoritative **public target URI** for the API and how it maps to internal routes.
- Only trust forwarded headers via a configured **trusted proxy chain**; strip spoofed headers from outside.
- Apply RFC 9449 URI normalization rules rather than approximating with ad-hoc string comparisons.
- Remember that `htu` **excludes query and fragment** per profile; do not rely on DPoP as a signature covering the entire query, body, or request headers.
- If body/query carry sensitive business parameters, protect them with appropriate **TLS, authorization, input validation, integrity, and idempotency**.

**DPoP binds method/target and access token, but does not turn the entire HTTP request into an end-to-end signed message.** Modifications to the request body/query may still require application-layer controls even when the proof is valid.

## 13. Computing `ath` correctly

When a Client sends a DPoP-bound **access token** to an RS, the `ath` claim is the hash of **the exact access token string** presented:

```javascript
import { createHash } from "node:crypto";

function accessTokenHashForDPoP(accessToken) {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    throw new Error("invalid_access_token");
  }
  // Theo RFC 9449: SHA-256 trên ASCII representation
  // của access token, rồi base64url không padding.
  return createHash("sha256")
    .update(Buffer.from(accessToken, "ascii"))
    .digest("base64url");
}
```

Because OAuth access tokens are represented using appropriate token characters, use ASCII strictly per the profile. **Do not hash the JSON introspection response, a database token ID, or a “guessed” Base64-decoded token** instead of the actual sent access token.

`ath` differs from the **HMAC token fingerprint used for logging** and differs from the **HMAC token lookup** at the AS. Do not use the `ath` result as an authorization mechanism: it only binds the proof to the token; you still must verify the signature, `jkt`, freshness, `jti`, `htm`/`htu`, and token metadata.

## 14. What is an mTLS certificate-bound access token?

**RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens** describes both using **mutual TLS** for client authentication and **binding an access token to a TLS Client certificate**.

When a token is certificate-bound:

1. The Client establishes a TLS connection with a **client certificate**.
2. The AS binds the access token to the **appropriate certificate**.
3. When calling the RS, the Client again presents the certificate in the mTLS handshake.
4. The RS matches the **current certificate** against the binding the AS attached to the token.
5. The RS also verifies token `active`, issuer, audience, scope, expiration, and business permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client có TLS private key
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: mTLS handshake + token request
    A->>A: Đăng ký/kiểm tra TLS cert theo profile
    A->>A: Cấp opaque token T3 gắn cert thumbprint
    A-->>C: access_token T3
    C->>R: mTLS handshake với cert của Client
    C->>R: Authorization: Bearer T3 qua TLS đã xác thực
    R->>A: Introspection T3 với credential RS
    A-->>R: active, aud, scope, cnf x5t#S256...
    R->>R: So fingerprint chứng chỉ TLS hiện tại và cnf
    R->>R: Kiểm scope, audience và quyền dữ liệu
    R-->>C: Kết quả sau kiểm tra
```

In the mTLS example, **HTTP Bearer syntax can still be used** to carry the access token; the difference lies in **the accompanying TLS certificate and the RS enforcing the binding**. Do not conclude a certificate-bound token is bearer-only just because `Bearer` appears in the header.

### Are mTLS client authentication and certificate-bound tokens the same thing?

**Not entirely**:

- **mTLS client authentication**: the AS uses a TLS certificate to authenticate the Client at the token endpoint according to the profile and Client registration.
- **Certificate-bound access token**: the AS records the binding and **the RS checks the Client cert** when the token is used.

These two capabilities are often used together but can be governed separately per profile. Do not assume that merely having the AS authenticate a Client via mTLS makes every issued access token **automatically certificate-bound**, or that merely having an RS use HTTPS means an mTLS client certificate is present.

## 15. `cnf["x5t#S256"]`: verifying mTLS certificate matching

For a certificate-bound token, metadata usually contains a **certificate hash confirmation**:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "<base64url-sha256-of-der-client-certificate>"
  }
}
```

Under the RFC 8705 profile, `x5t#S256` expresses the **base64url-encoded SHA-256 thumbprint** of the DER-encoded client certificate. The RS takes the Client certificate authenticated by the TLS layer and computes the corresponding fingerprint:

```javascript
import { createHash } from "node:crypto";

function tlsCertificateThumbprint(derCertificateBuffer) {
  if (!Buffer.isBuffer(derCertificateBuffer) ||
      derCertificateBuffer.length === 0) {
    throw new Error("missing_client_certificate");
  }

  return createHash("sha256")
    .update(derCertificateBuffer)
    .digest("base64url");
}
```

**This code only computes the thumbprint** and does not implement mTLS connection validation. Before comparing the binding, the RS/gateway must verify the certificate and trust configuration per the TLS/PKI model, ensuring it reads the exact certificate presented by the peer and never trusts certificate bytes from a Client-set HTTP header.

Note that `cnf["x5t#S256"]` and `cnf.jkt` are **two different binding representations**, not interchangeable; one is the **TLS certificate** thumbprint, and the other is the **public JWK** thumbprint.

## 16. DPoP vs. mTLS: choosing a method based on Client and infrastructure

| Aspect | **DPoP — RFC 9449** | **mTLS certificate-bound — RFC 8705** |
| --- | --- | --- |
| Sender proof | JWT proof signed with private key | TLS Client proves possession of private key during handshake |
| Token binding | Public JWK thumbprint `cnf.jkt` | Client certificate thumbprint `cnf["x5t#S256"]` |
| How token is presented at RS | `Authorization: DPoP` + `DPoP` proof | Usually `Authorization: Bearer` over an mTLS connection |
| Request context | `htm`, `htu`, `ath`, freshness, `jti`, nonce if enabled | TLS connection/certificate + token binding |
| Proof anti-replay | Must check `jti` and time/nonce per profile | TLS connection-layer replay protection; RS still checks token and binding |
| Key management | Key pair/JWK, keys can be tied to app/device | TLS cert, private key, PKI, and cert lifecycle |
| Browser/public Client | Can be deployed if AS/RS/Client support it | Browsers are usually inconvenient for custom Client cert management |
| Backend service-to-service | Can be used | Fits infrastructure with solid mTLS/certificate management |
| Reverse proxy | Must know public URI to compare `htu` | Must preserve/propagate mTLS evidence across trust boundaries |
| When raw token is exposed | Missing proof-signing key → usually blocked | Missing TLS private key/cert → usually blocked |
| If private key is exposed | Sender-binding advantage may be lost | Sender-binding advantage may be lost |
| Is a valid token alone sufficient? | **No** | **No** |

**There is no single best method for every system.** DPoP often reduces the requirement to distribute PKI certificates to application Clients, while mTLS suits backend systems with reliable certificate governance. Security depends on **key storage, binding verification, avoiding downgrades, and operations**, not merely the technology label.

## 17. Opaque tokens and `cnf` via RFC 7662 introspection

With opaque tokens, the RS cannot read claims inside the access token on its own. The AS must provide **binding token metadata** over a trusted channel if the RS needs to check sender constraints.

Example of an RS introspecting a DPoP-bound token:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T2&token_type_hint=access_token
```

An authenticated/authorized RS may receive from the AS:

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  }
}
```

**`cnf` is profile-specific binding metadata**, not a required attribute of every RFC 7662 response. If an RS requires a DPoP-bound token, **missing `cnf.jkt` cannot be interpreted as “accept bearer.”** That constitutes insufficient binding evidence for the required route/profile, so it must be rejected per policy.

For mTLS, the introspection response may contain `cnf["x5t#S256"]` as shown earlier. The RS must compare that thumbprint with the authenticated **certificate of the connection to the RS**, not with the certificate the RS uses to **call AS introspection**. These are two separate connections and can have **two different identities**:

```text
Client -> RS:
  certificate của Client khi trình mTLS-bound token.

RS -> AS /introspect:
  credential của chính RS để được phép hỏi token.

Không lấy certificate RS->AS làm proof Client->RS.
```

### The AS must protect the introspection endpoint

RFC 7662 requires the introspection endpoint to be protected so callers cannot read arbitrary token metadata. The AS must **authenticate and authorize the RS/caller**, restricting returned metadata to what is necessary. The RS only uses responses from a **trusted configured issuer**, over certificate-verified TLS, and never queries an arbitrary URL supplied by the Client.

## 18. How do sender-bound JWT access tokens differ from opaque tokens?

With a JWT access token, the binding can reside in the signed **JWT's `cnf` claim**. The RS must:

1. Verify the signature, algorithm, issuer, and valid key from trusted configuration.
2. Verify audience, time claims, and token type/profile.
3. Read `cnf.jkt` or `cnf["x5t#S256"]` **after the JWT has been verified**, never trusting claims of an unverified JWT.
4. Verify the current request's proof/certificate and compare the binding.
5. Check scope and business permissions.

With opaque tokens, steps 1–3 are **replaced/supplemented** by introspection returning authoritative metadata. The **request sender proof** checks remain.

| Aspect | Opaque + introspection | JWT + local verification |
| --- | --- | --- |
| Obtaining `cnf` | AS returns via introspection/trust contract | RS reads from verified JWT |
| Checking revocation status | AS can return `active:false` | Requires additional state to block before `exp` |
| AS outage | RS depends on cache/introspection availability | Can verify locally while keys and policy remain valid |
| Downgrade risk | RS ignores `cnf` from introspection | RS ignores `cnf` from JWT |
| Sender proof anti-replay | Separate per-request DPoP/mTLS verifier | Same |

**Token format does not determine “Bearer vs. sender-constrained.”** Do not assume a JWT inherently has proof-of-possession because it has an AS signature; the JWT signature proves the **issuer**, not that **the presenter holds the Client's key**.

## 19. Do not treat a DPoP token as bearer when proof is missing

Suppose the AS issues an opaque token **T2 bound to `cnf.jkt=K1`**. An attacker obtains T2 without private key K1.

**Wrong:**

```text
if request has DPoP proof:
    verify DPoP
else:
    process Authorization: Bearer with token T2
```

If token T2 can be accepted on the bearer branch, **sender-constraining is defeated**.

**Correct in principle:**

```text
token_metadata = trusted_introspection(T2)

if token_metadata.active != true:
    reject

if token_metadata indicates DPoP binding:
    require Authorization: DPoP and valid matching proof
else if token_metadata indicates mTLS certificate binding:
    require matching authenticated TLS client cert
else if bearer token is explicitly allowed for this route/client:
    evaluate bearer policy
else:
    reject

always check issuer + audience + scope + expiration + object rights
```

If an RS **only allows sender-constrained tokens**, it must reject tokens missing binding per contract even when `active:true`. If an RS allows both bearer tokens and sender-constrained tokens, **the token type must be determined from AS metadata**, not from the caller choosing a laxer header.

Do not accept an “additionally sent” `cnf` in a Client-declared body/header. The binding must be issued by the **AS** and verified by the RS from a trusted source.

## 20. How to migrate from Bearer to sender-constrained?

Enabling DPoP/mTLS all at once can break legacy Clients. A bounded transition process without creating backdoors is required.

### Phase 1 — Inventory

- List **OAuth Clients**, public/confidential types, grant types, and RSs/audiences in use.
- Determine the current level of AS/RS support for **DPoP, mTLS, `cnf` metadata, and introspection**.
- Inspect proxies, ingress, service mesh, mobile SDKs, browsers, and logging systems.
- Assess risk: how far can an exposed bearer token be used, and what is the specific risk-reduction target?

### Phase 2 — Standardize the token contract

```yaml
# Cấu hình minh họa, không phải schema OAuth tiêu chuẩn.
resources:
  orders-api:
    allowed_token_presentation:
      - dpop
      - mtls
    require_sender_binding: true
    accepted_issuers:
      - https://auth.example.test
    required_metadata:
      - active
      - aud
      - exp
      - cnf
```

If an RS requires sender binding, the AS must return full metadata or another trusted binding mechanism. Do not “temporarily” let bearer through while `cnf` is not yet implemented in the AS/RS.

### Phase 3 — Rollout by Client/audience

1. Update Clients/SDKs to store keys/certificates properly and send proofs.
2. Configure the AS to issue new tokens **with sender binding**, not merely accepting proofs while still issuing bearer-only tokens.
3. Configure the RS to verify `cnf` and proofs; test all paths traversing proxies.
4. Issue DPoP/mTLS tokens **separately by client/profile**; observe errors before enforcing.
5. Stop accepting bearer tokens on target routes/audiences according to plan, while handling remaining valid legacy bearer tokens under a clear transition policy.

**During the dual-stack period**, do not let a Client take an old bearer token and send an arbitrary DPoP proof to escalate privileges or bypass checks. Token type and proof must match the **AS-issued binding**.

## 21. What lifecycle do DPoP keys and mTLS certificates need?

Sender-constrained tokens add another credential layer: the **private key**.

| Scenario | DPoP | mTLS |
| --- | --- | --- |
| Key provisioning | Client creates key pair using CSPRNG/crypto provider | Client holds private key and certificate per PKI infrastructure |
| Key storage | WebCrypto/OS keystore/secure enclave/HSM per platform | Keystore/HSM, workload secret manager, cert automation |
| Private key exportability | Restricted, prefer non-exportable when appropriate | Restrict private key distribution |
| Rotation | New key has new thumbprint, requiring AS to issue new bound token | New cert has new thumbprint, must account for impact on old tokens |
| Revocation | Revoke related tokens/grants/refresh tokens, force issuance under new key | Revoke/rotate cert + related tokens; manage PKI/TLS |
| Lost key with active token | Token cannot be used without a valid proof | Token cannot be used without the client TLS private key |
| Key compromise | Evaluate tokens bound to that key | Evaluate certificates/tokens and related trust chain |

**Changing the private key alone does not automatically move an old token to the new key.** If token T2 is bound to `jkt(K1)`, a proof signed with `K2` cannot satisfy T2's binding. The Client must obtain a **new token from the AS** via an appropriate flow.

If the application uses sender-constrained refresh tokens, the AS must also verify that the **refresh request** carries a proof/certificate bound to that refresh token per the profile. Losing a key may require **reauthorization**; do not “unlock” refresh by temporarily dropping the proof.

### Non-exportable keys do not mean immunity to XSS

A WebCrypto key marked non-extractable can prevent **exporting the raw private key** via API, yet malicious JavaScript running in the same origin can still **invoke signing** if it has access to the key handle/permissions. DPoP reduces token misuse elsewhere when only the token is copied; it **does not replace** XSS defenses, CSP, third-party restrictions, and session protection.

## 22. Binding refresh tokens and detecting replay

For public Clients, **RFC 9700 (OAuth 2.0 Security BCP)** requires appropriate replay prevention mechanisms if the AS issues refresh tokens, such as:

- **Refresh token rotation:** each valid refresh invalidates the old token; the AS detects reuse when an already-consumed token is presented again.
- **Sender-constrained refresh token:** the AS requires proof-of-possession when the Client presents a refresh token under a supported profile.

Both mechanisms can be combined when needed. Do not confuse them:

| Event | Mechanism |
| --- | --- |
| Same bearer access token calls 10 legitimate APIs | **Not replay by default**; tokens are normally reusable |
| Already-ROTATED refresh token R1 is used again | **Refresh reuse signal**; handle token family/grant per policy |
| DPoP proof with already-accepted `jti` appears again | **DPoP proof replay**; reject proof per freshness/replay policy |
| Attacker only copies DPoP-bound token without private key | **Sender-binding failure**; reject request |
| Client loses private key of sender-bound refresh token | Cannot refresh as before; requires valid recovery/reauthorization |

**Rotation does not replace sender-binding** if an attacker uses the token before the legitimate Client and reuse is only detected when the Client uses it later. **Sender-binding does not guarantee safety** when an attacker steals both the token and the key. Combining key protection, TTL, revocation, log redaction, and user/device security remains necessary.

## 23. Does revoking a sender-constrained access token differ from a bearer token?

Regarding **token state**, both types still must expire or be revoked when needed. What differs is **the proof condition when presenting the token**, not an exemption from revocation.

With opaque tokens, the AS can mark a token/grant revoked or no longer active; new introspection returns:

```json
{
  "active": false
}
```

The RS must reject even if the Client still signs a valid DPoP proof or presents a valid mTLS cert. **A valid proof does not resurrect an inactive token.**

Conversely, if the AS returns `active:true` but the DPoP/mTLS binding fails, the RS must reject even though the token has not expired.

```text
case A: active=false, proof valid   -> REJECT
case B: active=true,  proof invalid -> REJECT
case C: active=true,  proof valid, wrong audience/scope -> REJECT
case D: active=true,  proof valid, rights valid -> MAY ALLOW
```

RFC 7009 defines the revocation endpoint for Clients to ask the AS to revoke tokens; it does not by itself determine whether every revoked sender-bound access token propagates to RSs immediately. If an RS positively caches introspection, **revocation latency** must still be designed for.

## 24. Introspection caching: cache token metadata, not “already valid” proof for later requests

Opaque tokens often require introspection; to reduce AS load, the RS may cache metadata for a **specific token** for a short TTL:

```text
cache_entry:
  issuer
  token_reference_hmac
  rs_identity
  active=true
  cnf.jkt or cnf["x5t#S256"]
  scope, audience, expires_at
  ttl / received_at
```

**Principles:**

1. The cache key must isolate issuer, RS/caller, tenant/trust domain, and token whenever those dimensions affect the result.
2. Positive caches must have a TTL bounded by `exp` if known, revocation policy, clock skew margin, and acceptable staleness.
3. Do not store **raw tokens** in readable cache keys/logs; a protected HMAC fingerprint can be used.
4. **Binding metadata `cnf` can be cached**, but the RS **must still verify the DPoP proof/certificate for every request**. One valid proof does not grant a “permanent pass” for the token.
5. For DPoP, the `jti` replay cache is **separate state** from the introspection cache; TTLs, permissions, and cache keys differ.
6. For mTLS, proof-of-possession occurs at the TLS connection; the RS must bind the request to the authenticated connection/peer certificate.
7. When the introspection cache expires and the AS times out, **do not use a stale cache to allow access**, unless an independent approved mechanism satisfying policy exists; default to fail closed.

Conservative TTL example:

```text
positive_ttl = min(
  configured_max_positive_ttl,
  remaining_access_token_lifetime - clock_safety_margin,
  revocation_staleness_budget,
  other_security_limits
)
if positive_ttl <= 0:
    do_not_cache_positive()
```

If AS introspection **does not return `cnf`** for a token on a route requiring sender binding, **do not cache a “no proof needed” decision**; treat the response as missing required evidence per contract.

## 25. Fail closed when the AS, nonce service, replay cache, or TLS gateway fails

Sender-constrained tokens introduce additional dependencies:

| Incident | Impact | Proper behavior |
| --- | --- | --- |
| AS introspection timeout | Unknown latest active/binding status on cache miss | Deny access, return appropriate infrastructure error |
| Introspection response missing required `cnf` | Cannot verify binding | Reject token per contract |
| DPoP proof has invalid signature or `ath` | Invalid proof | Reject request |
| DPoP proof outside freshness window | Does not meet time requirement | Reject proof, let Client generate a new proof per appropriate flow |
| Replay cache unavailable | Cannot enforce `jti` single-use condition per policy | Do not silently skip checks; fail closed on endpoints requiring this protection |
| Nonce service failure | Cannot verify nonce per policy | Do not disable nonce automatically; handle errors/challenges in a controlled manner |
| mTLS cert lost at gateway | RS has no peer certificate evidence | Do not trust Client-sent headers; reject/fix trust boundary |
| AS returns `active:false` | Inactive token | Reject regardless of valid proof |
| RS clock skew | Incorrect `iat` freshness or cache TTL | Sync NTP/chrony, small leeway, detect clock health |
| Client private key lost | Client cannot sign appropriate proof | Request new token via reauthorization/recovery, do not downgrade |
| Token has valid proof but lacks scope | Insufficient business permissions | `403` or appropriate authz response |

**Fail closed does not necessarily mean HTTP 401 for every error.** If the AS or replay store is unavailable, that is a service issue; returning `503` can be appropriate so the Client does not assume the token is definitely invalid. Invalid proofs or inactive tokens are a different error category.

## 26. Reverse proxy and service mesh: whose evidence do you trust?

A typical architecture:

```text
Client --HTTPS/mTLS--> Edge Gateway --mTLS internal--> orders-api RS
                                           |
                                           +--> AS introspection
```

In this architecture, the **mTLS cert of the Client → Gateway connection** is not the certificate of the **Gateway → RS connection**. If the RS reads the peer certificate of the internal connection, that is normally the **Gateway's** certificate, not the Client's.

For certificate-bound tokens to work, one of the following protective designs is needed:

- **The RS directly terminates Client mTLS** and verifies the actual certificate;
- **The Gateway is a trusted policy enforcement point** and checks token/cert binding at ingress;
- The Gateway forwards an **authenticated and integrity-protected assertion/metadata** about the Client certificate over an internal channel with a clear trust boundary, and the RS only trusts the identified gateway while preventing header spoofing.

**Do not trust `X-Client-Cert` or `X-SSL-Client-Cert` merely because the header name sounds security-related.** A Client can send those headers directly if the gateway does not strip or protect them.

DPoP can be more convenient with TLS-terminating proxies because the proof lives at the HTTP layer, yet the RS must still determine the correct public URL for `htu` and preserve the DPoP header across the proxy chain. A reverse proxy that rewrites method/path or strips headers can invalidate valid proofs.

## 27. RS policy example: check active first, proof second, permissions last

This **pseudocode JavaScript** example focuses on **not downgrading**; cryptographic, introspection, and business authorization functions are assumed to be implemented with trusted libraries:

```javascript
const RESOURCE_POLICY = Object.freeze({
  issuer: "https://auth.example.test",
  audience: "https://orders-api.example.test",
  requiredScope: "orders.read",
  acceptedPresentation: ["DPoP", "MTLS"],
  requireSenderBinding: true
});

async function authorizeRequest(request, deps) {
  // Parse duy nhất một credential nguồn tin cậy.
  const presented = deps.parseAuthorization(request);
  if (!presented.ok) return { allow: false, reason: "missing_or_invalid_auth" };

  // Có thể trả metadata cache còn hạn, tách issuer/RS/tenant.
  const metadata = await deps.getTrustedTokenMetadata(presented.token);
  if (!metadata || metadata.active !== true) {
    return { allow: false, reason: "inactive_or_unverified_token" };
  }
  if (metadata.iss !== RESOURCE_POLICY.issuer ||
      !deps.audienceMatches(metadata.aud, RESOURCE_POLICY.audience)) {
    return { allow: false, reason: "wrong_issuer_or_audience" };
  }
  if (!deps.isWithinLifetime(metadata)) {
    return { allow: false, reason: "expired_or_not_yet_valid" };
  }

  const binding = metadata.cnf;
  if (binding &&
      typeof binding.jkt === "string" &&
      typeof binding["x5t#S256"] === "string") {
    // Ví dụ không định nghĩa profile kết hợp nhiều binding.
    return { allow: false, reason: "unsupported_combined_binding" };
  }
  if (typeof binding?.jkt === "string") {
    if (!RESOURCE_POLICY.acceptedPresentation.includes("DPoP") ||
        presented.scheme !== "DPoP") {
      return { allow: false, reason: "dpop_required" };
    }
    // verifyDpopForCurrentRequest phải kiểm chữ ký, JWK, jkt,
    // htm, htu, ath, iat, jti, nonce và replay cache.
    if (!(await deps.verifyDpopForCurrentRequest(request, presented, binding.jkt))) {
      return { allow: false, reason: "invalid_dpop_proof" };
    }
  } else if (typeof binding?.["x5t#S256"] === "string") {
    if (!RESOURCE_POLICY.acceptedPresentation.includes("MTLS") ||
        presented.scheme !== "Bearer" ||
        !deps.hasAuthenticatedClientCertificate(request) ||
        !deps.matchesMtlsCertificateBinding(request, binding["x5t#S256"])) {
      return { allow: false, reason: "invalid_mtls_binding" };
    }
  } else {
    // Route này chỉ nhận sender-constrained token.
    // Không tự cho qua Bearer khi thiếu cnf.
    return { allow: false, reason: "required_sender_binding_missing" };
  }

  // Proof hợp lệ không thay các điều kiện authorization.
  if (!deps.hasScope(metadata.scope, RESOURCE_POLICY.requiredScope)) {
    return { allow: false, reason: "insufficient_scope" };
  }
  if (!(await deps.canReadOrder(metadata, request.params.orderId))) {
    return { allow: false, reason: "forbidden_order" };
  }

  return { allow: true, principal: metadata.sub ?? null };
}
```

**Do not use this snippet directly as a production implementation**:

- You must verify **allowed token presentation methods per binding** and accurately determine token type per contract, rather than relying only on `presented.scheme` in one branch.
- `parseAuthorization` must handle duplicate headers, multiple token sources, size limits, and standard syntax.
- `verifyDpopForCurrentRequest` must implement RFC 9449 properly using a trusted JOSE library, not merely decoding the JWT and comparing `jti`.
- `matchesMtlsCertificateBinding` must use a **TLS-authenticated** certificate or a gateway assertion with a trusted boundary.
- `getTrustedTokenMetadata` must classify an **AS outage** separately from `active:false`, rather than returning `null` and causing all outages to be mistaken for revoked tokens.
- Authorization for tokens with sufficient scope but wrong tenant/owner must still be denied.

The crux is **selecting the binding type from trusted AS metadata and never falling back to Bearer when proof is absent**.

## 28. HTTP error codes and profile challenges

Not every sender-binding error is a scope error:

| Scenario | Usually appropriate outcome |
| --- | --- |
| Missing required token | `401` with appropriate challenge |
| Expired/revoked token or wrong audience | `401 invalid_token` per profile |
| Missing/invalid signature/`ath`/`jkt` in DPoP proof | Reject per DPoP authorization/challenge rules |
| Required DPoP nonce missing or wrong | Challenge/nonce negotiation per RFC 9449 |
| mTLS certificate does not match token | Reject token-bound request; TLS handshake may fail before HTTP |
| Valid token + valid proof but missing scope | `403 insufficient_scope` when appropriate |
| Token has right scope but lacks object permission | `403` or `404` per policy |
| AS introspection/replay-store outage | `503` or appropriate infrastructure error; do not allow |
| Rate limited due to anomalous behavior | `429` when appropriate; do not automatically mark token invalid |

Example Bearer challenge (only for bearer tokens if supported by the endpoint/profile):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For DPoP-bound tokens, a **DPoP-aware error/challenge flow** per RFC 9449 is needed; do not return a generic Bearer-only instruction telling the Client to present a DPoP token as Bearer. If the AS/RS requires a server nonce, the Client must update the nonce per a valid response, and never send raw tokens in URLs to “refresh proof.”

Token endpoint errors for Client authentication/grant (`invalid_client`, `invalid_grant`) differ from RS errors when an **access token** or sender proof is invalid. Do not lump all errors into `invalid_token` and trigger a refresh storm.

## 29. Monitoring and auditing without leaking tokens, keys, or certificates

Sender-constraining increases useful signals but also increases telemetry leakage risks:

| Metric/event | What is it used for? | What should not be logged |
| --- | --- | --- |
| `dpop_proof_validation_failure_total` | Distinguish bad signature, `htm`/`htu`/`ath` | Raw proof JWT and raw access token |
| `dpop_jti_replay_rejected_total` | Detect proof replay per key/receiver | Unnecessary `jti` in public metric labels |
| `dpop_nonce_challenge_total` | Track nonce handshake/Client retries | Nonce and full token in logs |
| `mtls_binding_mismatch_total` | Detect mismatched cert thumbprints | Private keys, TLS session secrets |
| `sender_bound_tokens_issued_total` | Ratio of tokens actually bound at the AS | Raw tokens or uncontrolled user–token linkage |
| `bearer_fallback_blocked_total` | Detect downgrade attempts | Tokens in URL/header logs |
| `introspection_binding_missing_total` | AS/RS contract failing to return `cnf` | Sensitive response dumps into APM |
| `introspection_cache_hit_ratio` | Optimize performance and TTL | Raw token as logged cache key |
| `revocation_commit_to_enforced_ms` | Measure token blocking latency across all RSs | Measuring only DB commit and claiming RSs already blocked |
| `tls_peer_cert_validation_failure_total` | Monitor trust boundary/PKI | Unnecessary full sensitive cert chains |

If requests need correlation by token, an **internal HMAC token fingerprint** can be computed using a dedicated telemetry key. Fingerprints can still correlate behavior and require RBAC/retention, and must not be placed into unbounded high-cardinality metric labels.

### Recognizing operational errors

A spike in `htu_mismatch` after deployment may be caused by a gateway changing public path rewriting, not necessarily an attack. A spike in TLS cert mismatches may be due to unsynchronized certificate rotation. **Do not disable sender validation to fix availability errors**; pinpoint the mismatch and fix the contract/trust boundary.

## 30. Checklist for testing bearer and sender-constrained tokens

| Scenario | Security expectation |
| --- | --- |
| Valid bearer access token on a bearer-supported route | RS checks active/issuer/audience/scope/permission |
| Copied bearer token without sender binding | Can be reused in bearer terms; monitor and mitigate appropriately |
| Route requires sender binding but token lacks `cnf` | RS rejects, no fallback |
| DPoP-bound token presented with `Authorization: Bearer` | RS rejects downgrade |
| DPoP-bound token has `DPoP` header but wrong scheme | RS rejects per profile |
| Proof signed by key other than `cnf.jkt` | RS rejects |
| Proof payload/signature tampered with | Signature verification fails |
| Header `alg=none` or disallowed algorithm | RS rejects |
| Invalid public JWK/`typ` | RS rejects |
| `ath` generated from another access token | RS rejects |
| `htm` differs from HTTP method | RS rejects |
| `htu` differs from target public URI | RS rejects |
| `htu` matches but request query/body differs | Test recognizes DPoP does not sign full body/query; authorization must still protect |
| `iat` too old/too far in future | RS rejects per freshness policy |
| `jti` replayed at another RS instance | Shared replay defense must block per policy |
| Replay cache outage | Do not silently skip checking |
| Server nonce wrong/missing when required | RS/AS rejects/challenges per profile |
| DPoP client loses key after token issuance | Cannot use that token with a new key; proper recovery |
| mTLS-bound token used with matching valid cert | RS verifies cert and binding |
| mTLS-bound token used with different cert | RS rejects |
| Untrusted Client fabricates `X-Client-Cert` header | Spoofed header cannot forge binding |
| TLS Client certificate unverified | RS does not accept peer certificate info |
| RS mistakenly takes RS→AS cert as Client→RS proof | Test detects and blocks |
| Opaque introspection `active:false` with valid DPoP proof | RS still rejects |
| Introspection response missing required audience/exp per contract | RS rejects/does not positively cache |
| Opaque token has valid binding but lacks scope | RS returns appropriate insufficient-permission error |
| Opaque token has sufficient scope but wrong tenant/object | RS rejects at business layer |
| RS previously cached `cnf`, new request has invalid proof | RS rejects **on every request** |
| AS revokes while RS still has positive cache | Stale window/invalidation limits meet SLO |
| AS timeout and cache TTL expired | Fail closed |
| DPoP token presented to RS with different audience | RS rejects |
| Client refreshes using proof/key different from refresh token binding | AS rejects per profile |
| Migrating from Bearer to DPoP with legacy Bearer tokens remaining | Migration creates no bypass |
| Protecting logs/APM | Contains no raw access/refresh tokens, proof JWTs, or private keys |

**Unit tests** need fake clocks, parser/schema tests, signature/proof failure cases, and token policy; **integration tests** need AS–RS introspection with real `cnf`, TLS/proxy boundaries; **end-to-end tests** need multiple RS instances, load balancers, caching, and revocation. Testing a valid proof once on a single node **does not prove anti-replay works in a cluster**.

## 31. Case study: B2B backend using opaque tokens via an API Gateway

A B2B platform has:

- **Authorization Server** issuing opaque access tokens.
- **billing-worker** and **orders-worker** as two separate confidential Clients.
- **orders-api** behind an API Gateway/Service Mesh, with a positive introspection cache of at most 5 seconds.
- Previously, Clients used **Bearer tokens**; the system wants to reduce risk if proxy logs are exposed.

### Option A — keep Bearer tokens and improve logging

Clients continue sending:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A1
```

The operations team removes raw tokens from logs, enables TLS, restricts scope/audience/lifetime, adds auditing and rate limiting. These are **still necessary measures** but do not stop a copy of a bearer token taken from a Client from being used over another network.

### Option B — DPoP-bound opaque tokens

Each Client has its own key pair; the AS issues opaque tokens with `cnf.jkt`. When calling `orders-api`:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: DPoP otk_example_D2
DPoP: <signed-proof-for-orders-42>
```

The Gateway/RS needs to preserve the DPoP header, determine the right public URI for `htu`, verify the proof, and compare `cnf.jkt` from introspection. If an attacker only obtains `otk_example_D2`, requests without the private key are rejected. If the attacker also steals the private key, the threat model and other defense layers must be reviewed.

### Option C — mTLS certificate-bound opaque tokens

Backend services use mTLS to the gateway. The AS issues tokens bound to `cnf["x5t#S256"]`. The gateway can be the place to verify binding if explicitly designated as the **policy enforcement point**, or pass integrity-protected verification results to the RS under a trusted contract.

If the gateway terminates mTLS while the RS checks the **gateway's internal cert**, all Clients could be conflated or verified incorrectly. The fix is **preserving the mTLS peer's identity**, not switching to Client-declared headers.

### Decisions for the system

| Question | What must be answered |
| --- | --- |
| Which Clients can store keys/certs securely? | Keystore, HSM, workload identity, rotation |
| Is multi-region/multi-gateway needed? | Shared DPoP replay state or suitable architecture |
| Which binding metadata does the AS return? | `cnf.jkt` or `cnf["x5t#S256"]` per profile |
| Where does the gateway terminate TLS? | Who verifies the mTLS certificate and how the RS trusts it |
| How to ensure the RS does not downgrade? | Token type/policy based on AS-issued metadata |
| Blocking delay after revocation? | Introspection TTL, invalidation, replica lag, and SLO |
| Token expiration or key rotation? | Request a new token bound to the new key/cert |
| Is data access protected? | Audience, scope, tenant, and object-level authorization |

**Desired outcome:** A token stolen from logs is **not sufficient** to gain access if Clients properly use sender-bound tokens, while legitimate requests continue to undergo comprehensive verification at the RS.

## 32. Common misconceptions

1. **“A Bearer token with a JWT signature is automatically sender-constrained.”** False: a JWT signature verifies the issuer, not that the sender holds the Client's key.
2. **“Opaque tokens cannot use DPoP because the RS cannot read claims.”** False: the RS can obtain `cnf.jkt` from authoritative introspection.
3. **“Merely adding a DPoP header to a bearer request binds the token.”** False: the AS must issue the binding and the RS must match it.
4. **“DPoP has `jti`, so the token does not need `active` verification.”** False: proof validation and token validation are two separate layers.
5. **“Having a valid DPoP proof grants every scope.”** False: scope, audience, and business permissions are still required.
6. **“DPoP signs the entire HTTP body and query.”** False: the proof contains `htm`, profile-defined `htu`, and `ath`, not a full-request signature.
7. **“`ath` is the public JWK thumbprint.”** False: `ath` is the access token hash, whereas `jkt` is the JWK thumbprint.
8. **“`cnf.jkt` and `cnf.x5t#S256` are equivalent.”** No: they bind different objects.
9. **“Using mTLS to authenticate a Client at the AS means issued tokens are automatically certificate-bound.”** Not by default; an issuance profile and RS enforcement are required.
10. **“mTLS certificate-bound tokens cannot traverse proxies.”** They can, provided trust boundaries and proof forwarding/enforcement are protected.
11. **“`X-Client-Cert` sent by a request is mTLS proof.”** False: headers can be spoofed unless coming through an authenticated gateway.
12. **“DPoP at the RS needs no replay cache if the JWT is within the `iat` window.”** No: the proof can still be replayed within the window if not blocked.
13. **“If the DPoP key is non-exportable, XSS cannot do anything.”** False: malicious scripts can attempt to use signing capabilities within the compromised origin.
14. **“If the private key is lost, the token can still be used with a new key.”** False: bindings do not change automatically; a new token must be issued.
15. **“Sender-constrained tokens do not need HTTPS.”** False: TLS protects requests, proofs, responses, and infrastructure.
16. **“Sender constraints automatically revoke tokens when the AS revokes them.”** No; revocation still requires status mechanisms and RS cache policies.
17. **“One valid DPoP proof on a cache miss suffices for subsequent requests.”** False: the current proof must be verified per request.
18. **“A DPoP-bound token can be used as Bearer if the Client library forgets the proof.”** False: that is a downgrade.
19. **“Public Clients with DPoP do not need PKCE.”** No: PKCE protects the authorization code flow; DPoP serves a different role.
20. **“If the private key is compromised, DPoP still guarantees the token cannot be abused.”** No; an attacker can sign proofs if they control the key.
21. **“When `cnf` is missing from introspection, the token can default to bearer on a route requiring sender-binding.”** False: evidence is insufficient and must be rejected.
22. **“Using mTLS between the RS and AS proves the Client used mTLS with the RS.”** False: the two connections serve two different identities.

## 33. Self-check questions

1. In what proof presented when calling the RS does a bearer access token differ from a sender-constrained token?
2. Why can an opaque access token still be replayed if it is not sender-constrained?
3. How are token format, token validation, and token presentation three distinct architectural axes?
4. What mechanism enables the RS to know which public key a DPoP-bound opaque token is tied to?
5. In DPoP, how do the `Authorization` and `DPoP` headers play different roles?
6. Why must a properly signed DPoP proof still be rejected if `cnf.jkt` does not match the token?
7. From what data is `ath` computed? How does it differ from `jkt` and the stored token hash?
8. Along which dimensions do `htm`, `htu`, `iat`, `jti`, and nonce limit replay?
9. Why must one not merely decode a proof JWT and trust the public JWK and claims?
10. Does a DPoP proof protect the query string or HTTP request body from being modified?
11. When a reverse proxy rewrites path/host, how should the RS determine the target public URI?
12. Why must a `jti` replay cache have atomic insert and account for multiple RS instances?
13. How does mTLS client authentication differ from certificate-bound access tokens?
14. From which certificate is `cnf["x5t#S256"]` computed? Why not use the RS→AS cert?
15. If mTLS terminates at the Gateway, what evidence does the RS need to trust that a valid Client certificate was present?
16. Compare the benefits and operational costs between DPoP and mTLS for mobile/public Clients and backend services.
17. When the RS requires a sender-bound token but introspection lacks `cnf`, what behavior is safe?
18. If an attacker obtains both the token and the private key, what can sender-constraining still prevent?
19. How does rotating a DPoP private key or mTLS certificate affect already-issued tokens?
20. Why do public Clients with DPoP still need PKCE with the Authorization Code Flow?
21. How do refresh token rotation and sender-constrained refresh tokens differ in detecting/preventing replay?
22. How must the RS handle a valid proof when the AS returns `active:false`?
23. Why is caching introspection metadata permissible, whereas caching “proof permanently valid” is wrong?
24. Which outage scenarios must fail closed, and why do not all of them return `401 invalid_token`?
25. Design a migration plan from Bearer → DPoP or mTLS without creating fallbacks/downgrades.
26. Which end-to-end tests prove that the AS, RS, Gateway, replay cache, and revocation work together properly?

**Takeaway:** **Bearer tokens** rely on possessing the token value; a copy of the token can be used within its validity window. **Sender-constrained tokens** bind the access token to a **DPoP key** or **mTLS certificate**, requiring the sender to prove possession of the corresponding credential on every request per profile. For **opaque access tokens**, the RS can obtain binding metadata **`cnf.jkt`** or **`cnf["x5t#S256"]`** via **RFC 7662 introspection**; it must verify the proof/cert properly, prevent replay, and **never fall back to bearer** when a token requires sender binding. DPoP/mTLS reduce risks when **only the token is copied**, but do not replace **TLS, protecting private keys from exposure, PKCE where applicable, scope, issuer, audience, expiry, object-level authorization, revocation, cache TTL, and fail-closed behavior**. A secure architecture must protect **the token issuance path, the token presentation path, and the token verification point**.
