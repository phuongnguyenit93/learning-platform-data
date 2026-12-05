# DPoP-Bound Tokens

> **Chapter:** Token binding  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Understand the **Demonstrating Proof of Possession (DPoP)** mechanism per RFC 9449 to create **sender-constrained OAuth access tokens**; distinguish it from **Bearer tokens**, **Client authentication**, **PKCE**, and **mTLS**. Grasp how the Authorization Server (AS) binds an **opaque access token** to a public key, how the Resource Server (RS) verifies the DPoP proof, signature, **cnf.jkt, htm, htu, iat, jti, ath, nonce**, anti-replay mechanisms, scope/audience/expiration limits, handling introspection, caching, compromised keys, retries, API Gateways, and secure operations.

## 1. What is a DPoP-bound token?

A **DPoP-bound access token** is an OAuth access token **bound to a cryptographic key of the Client**. To use the token, the caller must not only present the access token value, but also send a **DPoP proof**: a short-lived JWT **signed with the private key corresponding to the public key that the Authorization Server used to bind the token**.

DPoP is defined in [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449).

Let us compare:

~~~text
Bearer token:
  Ai lấy được chuỗi token còn hiệu lực
  -> có thể thử trình nó tới đúng API, trong giới hạn quyền.

DPoP-bound token:
  Có chuỗi token + không có private key tương ứng
  -> không thể tự tạo DPoP proof hợp lệ cho request mới.

  Có chuỗi token + private key tương ứng
  -> có thể tạo proof và thử gọi API theo quyền được cấp.
~~~

This mechanism is commonly referred to as **sender constraining** or **proof-of-possession (PoP)**. Its primary goal is to **reduce the value of an access token stolen independently of its private key**.

### 1.1. Is a DPoP-bound token a JWT?

**Not necessarily.** They are two distinct objects:

- **Access token:** can be an **opaque reference token** or have another structure according to the AS profile.
- **DPoP proof:** is an **asymmetrically signed JWT**, carrying metadata about the HTTP request and the Client's key.

Example:

~~~text
Access token:
  "dG9rZW4tcmFuZG9tLXN0cmluZw..."
  -> opaque, RS không đọc được claims từ chuỗi.

DPoP proof:
  <JWT_HEADER>.<JWT_PAYLOAD>.<JWT_SIGNATURE>
  -> JWT được Client ký bằng private key.

Authorization request tại RS:
  Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
  DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Even when the access token is opaque, the AS can store the **cnf.jkt** binding information in its state store and return the corresponding metadata to the RS via introspection.

### 1.2. What problems does DPoP solve?

DPoP reduces risk when:

- An access token leaks via access logs, tracing, debug dumps, or a place that only holds the token.
- A token is copied from one service and attempted to be used on another device.
- A token is sent to an untrusted endpoint and an attacker tries to replay it against the real API.
- An old proof is replayed within its acceptance window, provided the RS has effective **jti replay detection**.

DPoP **does not automatically solve**:

- The Client's private key being stolen alongside the access token.
- Malware running inside the Client that can request signing operations.
- An API allowing incorrect scopes/audiences or having authorization bugs on individual resources.
- An OAuth Client being granted overly broad permissions.
- A business request being executed multiple times even though each attempt has a different DPoP proof.

**Conclusion:** DPoP adds a key-possession condition; it **does not replace the entirety of OAuth 2.0 security**.

## 2. Why do Bearer tokens need to be bound?

A Bearer access token has the property: **usage rights are tied to possessing the token string**.

Example:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Even when the system uses TLS, if the token has leaked at an endpoint or in logs, an attacker can establish a new HTTPS connection and attempt to send that token. The AS can detect revocation when the RS introspects, but the token still has an active window before it is revoked or expires.

With a DPoP-bound token, the request also requires a proof:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

The RS does not merely ask **“is this token active?”**, it also asks **“which key signed this proof, does that key match the one bound to the token, and does the proof match the current request?”**

### 2.1. Four independent layers of defense

| Layer | What it controls | Example |
|---|---|---|
| **Token entropy** | Prevents guessing unknown tokens | Opaque string generated from a CSPRNG |
| **TLS** | Protects data in transit | HTTPS Client–AS, Client–RS, RS–AS |
| **DPoP** | Proves private key possession and binds proof to request/token | Proof signature + cnf.jkt |
| **OAuth authorization** | Determines what and where the token is permitted to access | active, exp, scope, aud, subject/tenant |

You must not treat a **valid DPoP** as evidence that the token has a valid scope. Conversely, a token with the right scope must still be rejected when a required DPoP proof is missing or invalid.

### 2.2. DPoP differs from “encrypting the access token”

DPoP **does not encrypt** the access token string for the RS to read. It binds the token to a public key and requires a signed proof.

A system may store:

~~~yaml
opaque_token_record:
  lookup_digest: "<PROTECTED_TOKEN_DIGEST>"
  token_class: "access_token"
  client_id: "order-mobile"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  status: "active"
  expires_at: "2030-01-01T09:15:00Z"
  confirmation:
    jkt: "<PUBLIC_JWK_THUMBPRINT>"
~~~

This is an **illustrative internal schema**, not a mandatory RFC schema. The token remains opaque; metadata is checked at the AS/RS.

## 3. Components and trust boundaries

~~~mermaid
flowchart LR
    C["OAuth Client\nPrivate key + access token"] -->|"HTTPS POST + DPoP proof"| A["Authorization Server"]
    A -->|"Opaque token gắn jkt"| S[("Token state store")]
    A -->|"token_type=DPoP\nopaque access_token"| C
    C -->|"HTTPS Authorization: DPoP + proof"| R["Resource Server"]
    R -->|"HTTPS introspection + xác thực RS"| A
    A -->|"active / cnf.jkt / aud / scope / exp"| R
    R -->|"Kiểm tra signature, key, htm, htu, iat, jti, ath"| P[("Replay state")]
~~~

**OAuth Client:**

- Generates and stores the **private key** securely.
- Includes the **public key** in the DPoP proof sent to the AS.
- Creates a separate proof for each request to the RS, bound to the token.
- Manages tokens, expiration, nonces, retries, and keys per policy.

**Authorization Server:**

- Verifies the proof when the Client requests a token.
- Performs OAuth grant / Client authentication as independently required.
- Attaches the **public key thumbprint** to the access token state.
- Announces **token_type: DPoP** when issuing a DPoP-bound token.
- Protects introspection access and provides binding metadata per contract.

**Resource Server:**

- Verifies the access token via the AS/trusted source.
- Verifies the proof JWT and key binding.
- Checks method, target URI, freshness, jti, ath, and nonce where applicable.
- Checks scope, audience, expiration, tenant, and operation authorization.
- Never silently downgrades a sender-constrained token to Bearer.

**Replay state:**

- Tracks proof jtis that have already been accepted.
- Requires atomic writes and an appropriate consistency level across multiple RS instances.
- Has its own retention lifetime aligned with the proof acceptance window.

### 3.1. Three types of credentials to keep separate

| Value | Where it is used | What does it prove? |
|---|---|---|
| **Client secret/private_key_jwt/mTLS Client auth** | AS token endpoint | Identity of the OAuth Client, if the Client requires authentication |
| **Access token** | RS | Access permissions granted by the AS |
| **DPoP proof** | AS and/or RS | The caller holds the private key matching the proof's public key and request context |

**DPoP does not replace Client authentication** for confidential Clients when the AS requires it. A DPoP public key generated by any Client does not by default represent a registered Client identity.

## 4. Flow for issuing a DPoP-bound opaque access token

Suppose the Client needs an access token for **orders-api**, scope **orders:read**.

### 4.1. Creating the key pair

The Client generates an asymmetric signing key pair, such as **EC P-256** corresponding to algorithm **ES256**, according to the algorithms supported by the AS.

~~~text
Private key:
  Giữ kín ở Client, không gửi tới AS/RS.

Public JWK:
  Kích thước/thuộc tính khóa công khai cho phép AS/RS xác minh chữ ký.

Public JWK thumbprint:
  jkt = BASE64URL(SHA256(CANONICAL_PUBLIC_JWK_MEMBERS))
~~~

Computing the **JWK thumbprint** follows [RFC 7638](https://www.rfc-editor.org/rfc/rfc7638), rather than simply hashing an arbitrary JSON string with unordered members.

### 4.2. Sending the proof at the token endpoint

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json
DPoP: <SIGNED_PROOF_FOR_TOKEN_ENDPOINT>

grant_type=authorization_code&code=AUTH_CODE_PLACEHOLDER&redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&code_verifier=PKCE_VERIFIER
~~~

This is an example of a public Client using Authorization Code + PKCE. If the Client is a confidential Client, **Client authentication** according to its registered method must still be performed.

The DPoP proof at the token endpoint must be signed by the Client's private key and describe **POST** to the exact **token endpoint URI**, along with time/anti-replay fields and nonce if required by the AS.

### 4.3. AS verification and issuance

The AS performs the following groups of checks:

1. HTTPS and a trusted token endpoint.
2. OAuth grant, PKCE, and Client authentication when required.
3. DPoP proof header/payload/signature/public key.
4. **htm**, **htu**, **iat**, **jti**, and nonce when applicable.
5. Replay detection for previously used proofs.
6. Authorization of scopes, audience/resource, TTL, and policy.
7. Attaching the **jkt** computed from the proof's public key to the access token state.
8. Persisting the opaque token state with sufficient consistency before returning success.

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "OPAQUE_DPOP_ACCESS_TOKEN_EXAMPLE",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**token_type: DPoP** indicates that the access token must be used with the DPoP mechanism, not regular Bearer.

### 4.4. Sequence diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token state
    participant R as Resource Server
    C->>C: Sinh key pair và proof ký cho POST /token
    C->>A: HTTPS POST /token + DPoP proof + grant
    A->>A: Kiểm tra grant, Client auth, proof, jti
    A->>A: Tính public JWK thumbprint jkt
    A->>S: Lưu opaque AT, exp, scope, aud, cnf.jkt
    S-->>A: Commit
    A-->>C: access_token, token_type=DPoP, expires_in
    C->>C: Tạo proof mới cho GET /orders, có ath
    C->>R: Authorization DPoP + DPoP proof
    R->>A: Introspection opaque AT
    A-->>R: active, exp, scope, aud, cnf.jkt
    R->>R: Verify proof signature, jkt, htm, htu, ath, iat, jti
    R-->>C: API response nếu quyền hợp lệ
~~~

**The binding mechanism happens at the AS upon token issuance and is verified at the RS upon usage**. Simply creating a proof on the Client without the AS recording the binding will not make an access token DPoP-bound.

## 5. Structure of a DPoP proof JWT

A DPoP proof is a **JWS-signed JWT** per the RFC 9449 profile. Three-part structure:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

### 5.1. Header

Example protected header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<PUBLIC_X_BASE64URL>",
    "y": "<PUBLIC_Y_BASE64URL>"
  }
}
~~~

**Required conditions:**

- **typ** specifies a proof following the DPoP profile.
- **alg** is an allowed asymmetric signing algorithm; do not use **none** or symmetric algorithms to forge proofs.
- **jwk** contains the **public key**, with no private key or secret fields.
- The server verifies the signature using the public key in the header.
- The server checks the algorithm, key size, key type, and policy before trusting the proof.

Do not merely Base64url-decode the JWT and consider it valid. **The signature and profile must be verified by a trusted library**.

### 5.2. Payload at the Resource Server

~~~json
{
  "jti": "8fe65013-e806-4e24-a35f-a0800c91dd9b",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<BASE64URL_SHA256_ACCESS_TOKEN>"
}
~~~

Main fields:

| Claim | Function | Typical check |
|---|---|---|
| **jti** | Unique ID of the proof | Has never been accepted within the anti-replay window |
| **htm** | HTTP method | Matches the method of the request being processed |
| **htu** | HTTP target URI, excluding query/fragment | Matches the reliably determined request target |
| **iat** | Time the proof was issued | Falls within the freshness acceptance window |
| **ath** | Hash of the access token | Matches the exact token string being presented |
| **nonce** | Nonce required by AS/RS | Valid per the nonce-issuing server's policy |

At the **token endpoint**, the proof for a request to **obtain an access token** normally does not contain **ath** because at that point the Client is not yet presenting an access token at the RS. At the **Resource Server**, when using a DPoP-bound access token, **ath is a critical/mandatory binding per the profile**.

### 5.3. Proof differs from access token

~~~text
DPoP-bound access token:
  Credential có audience, scope, expiration, status được AS cấp.

DPoP proof:
  Chữ ký cho một HTTP request cụ thể, khóa Client, thời điểm, jti.

Một proof mới:
  KHÔNG cấp token mới,
  KHÔNG làm token hết hạn sống lại,
  KHÔNG bổ sung scope hoặc audience cho token.
~~~

## 6. cnf.jkt: how AS and RS agree on the bound key

**cnf** is the confirmation structure used to describe key-binding information. With DPoP, the key value is **jkt — JWK SHA-256 thumbprint** of the public key.

Internal example:

~~~json
{
  "token_digest": "<PROTECTED_OPAQUE_TOKEN_DIGEST>",
  "status": "active",
  "token_class": "access_token",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300,
  "cnf": {
    "jkt": "<PUBLIC_JWK_SHA256_THUMBPRINT>"
  }
}
~~~

Flow:

~~~text
AS khi cấp token:
  public JWK từ proof đã xác minh
    -> tính thumbprint jkt
    -> lưu cnf.jkt cùng opaque token state.

RS khi nhận token:
  introspection -> cnf.jkt tin cậy từ AS.
  public JWK từ DPoP proof -> tính jkt.
  so sánh hai giá trị -> phải khớp.
~~~

### 6.1. Why not trust a public key self-declared by the Client?

An attacker can generate their own key pair and sign a valid DPoP proof for their key. If the RS only checks the signature without **comparing the thumbprint against the access token's cnf.jkt**, the attacker can:

~~~text
Đánh cắp AT của Client thật.
Tạo key pair của chính attacker.
Ký proof bằng key attacker.
RS chỉ xác minh signature -> proof hợp lệ cho attacker key.
RS bỏ qua token binding -> attacker dùng được AT bị lấy cắp.
~~~

**This is a critical security flaw.** A properly signed DPoP proof only proves the sender possesses **a** private key; it does not yet prove **the exact private key bound to the access token**.

### 6.2. Thumbprint calculation must be consistent

For a public EC JWK, [RFC 7638](https://www.rfc-editor.org/rfc/rfc7638) specifies a canonical representation based on the required public key members and how to hash them. Do not compute the thumbprint using:

~~~text
SHA256(JSON.stringify(jwk))
~~~

if the JSON serialization does not enforce proper canonicalization, because member ordering or extra fields can produce a different value.

Use a JOSE/JWK library that supports **JWK thumbprint per RFC 7638**. Do not send or store private keys in **cnf.jkt** metadata.

### 6.3. Thumbprint is not a Client ID

A Client can rotate keys over time; the same Client ID can have multiple keys across different grants/tokens if policy allows. Conversely, the AS must avoid using `jkt` alone as proof that a Client is registered/authorized.

**OAuth Client identity** and **DPoP key identity** are two different concepts.

## 7. Opaque access tokens and introspection when using DPoP

Because the token is opaque, the RS typically does not know **cnf.jkt, audience, scope, expiration** on its own. The RS queries the AS via introspection.

### 7.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Authorization: Basic** in the example is one way the RS authenticates at the introspection endpoint, independent of the DPoP proof that the OAuth Client presents at the Resource API. The AS may support other RS authentication methods as registered.

### 7.2. Introspection response

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "order-mobile",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300,
  "cnf": {
    "jkt": "<PUBLIC_JWK_SHA256_THUMBPRINT>"
  }
}
~~~

This is an **example of an AS–RS contract**. RFC 7662 requires **active**; other fields may be optional, and **cnf** metadata is supported per the token binding profile.

**For the RS to enforce DPoP-bound tokens, the AS must provide trusted binding evidence**, such as `cnf.jkt` in introspection or an equivalent verification mechanism. You must never treat a response missing **cnf** as “the token does not need a proof” when the token was issued as DPoP-bound.

### 7.3. The RS must verify multiple conditions

~~~mermaid
flowchart TD
    A["Request: Authorization DPoP + DPoP proof"] --> B{"Token và proof có mặt?"}
    B -->|"Không"| X["Từ chối"]
    B -->|"Có"| C["Introspection hoặc cache tin cậy"]
    C --> D{"active, token class, exp đúng?"}
    D -->|"Không"| X
    D -->|"Có"| E{"audience và scope phù hợp?"}
    E -->|"Không"| X
    E -->|"Có"| F{"DPoP signature/header hợp lệ?"}
    F -->|"Không"| X
    F -->|"Có"| G{"Proof jkt == cnf.jkt?"}
    G -->|"Không"| X
    G -->|"Có"| H{"htm, htu, ath, iat/nonce hợp lệ?"}
    H -->|"Không"| X
    H -->|"Có"| I{"jti chưa được dùng, ghi atomic?"}
    I -->|"Không"| X
    I -->|"Có"| J{"Quyền trên tài nguyên/tenant?"}
    J -->|"Không"| X
    J -->|"Có"| K["Cho phép theo policy"]
~~~

An **HTTP 200 with active=true** from the AS **does not automatically authorize the API operation**. It only supplies metadata for the RS to execute the remaining checks.

### 7.4. When introspection omits exp

Per RFC 7662, **exp** is an optional field. An RS can mandate that **the AS must return exp** to enforce strict caching and expiration.

If `exp` is missing yet allowed by contract, the RS must rely on another policy with equivalent guarantees: fresh introspection on every request or a very short cache TTL, never assigning an infinite lifetime to the token.

## 8. htm and htu: proofs are bound to the HTTP request

### 8.1. HTTP method

~~~text
Proof:
  htm = "GET"

Request hợp lệ về method:
  GET /orders/123

Request không khớp:
  POST /orders/123/cancel
~~~

The RS must verify `htm` against the **actual HTTP method** of the request being processed, per the profile. Do not take the method from a Client-supplied header that could override the method confirmed by the Gateway.

### 8.2. HTTP target URI

Example:

~~~text
Proof htu:
  https://api.example.vn/orders/123

Request đích:
  https://api.example.vn/orders/123
~~~

Per RFC 9449, **htu does not contain query and fragment parts**. This means the proof does not sign the full query string or request body.

Example:

~~~text
GET https://api.example.vn/orders/123?view=summary
GET https://api.example.vn/orders/123?view=private
~~~

Both requests can share the same `htu` under DPoP's definition. Therefore, the system must still enforce **authorization over query/body, jti anti-replay, and business operation controls**.

### 8.3. Gateways altering the observed URI

~~~text
External:
  https://api.example.vn/orders/123

Backend:
  http://orders-service:8080/orders/123
~~~

If the DPoP proof is created for the **external URI** while the backend compares against the **internal URI**, false rejections may occur.

A proper design must define the boundary:

- The Gateway verifies DPoP and forwards the **authenticated result** over a protected channel; or
- The backend obtains the **trusted external request URI** from an authenticated Gateway, without trusting Client-declared `X-Forwarded-Host`/`Proto`.

**Do not use raw Host, X-Forwarded-* headers, or untrusted URI parameters to determine the proof's htu.**

### 8.4. DPoP does not sign the request body

DPoP is not a full HTTP request body signature mechanism. If an API handles operations like money transfers, in addition to DPoP it also needs:

- TLS.
- OAuth authorization.
- Proof anti-replay protection.
- Business data validation and tenant/ownership checks.
- Idempotency or risk-based transaction authorization.
- If application-layer body integrity beyond TLS is required, a dedicated payload-signing mechanism designed appropriately is needed.

## 9. ath: linking the proof to the presented access token

At the Resource Server, **ath** is the hash of the access token used in the request:

~~~text
ath = BASE64URL(SHA256(ASCII(access_token)))
~~~

Example:

~~~text
Authorization: DPoP <AT-1>
Proof.ath:             SHA256(AT-1)

Attacker thay token trong header:
Authorization: DPoP <AT-2>
Proof.ath vẫn SHA256(AT-1)
  -> Không khớp, RS phải từ chối.
~~~

The purpose is to prevent the same proof from being used as proof of key possession for **a different access token**.

### 9.1. ath does not contain the literal access token

`ath` contains a hash normalized per the profile, not the raw token. It does not help the RS decrypt an opaque token or replace introspection.

### 9.2. Exact verification

The RS needs to compute `ath` from **the exact access token string received in the Authorization header**, using the standard algorithm and encoding, then compare it with the signed claim.

Do not take `ath` from a field supplied by the Client outside the proof; do not treat `ath` as valid if the proof's signature has not been verified.

### 9.3. Token endpoint and Resource Server differ

| Request target | What does the DPoP proof do? | ath |
|---|---|---|
| **AS token endpoint to request an access token** | Proves the key that will be bound to the issued token | Not used like an `ath` in an RS proof |
| **RS Resource API** | Proves possession of the key bound to the presented token | **Mandatory per the DPoP access token profile** |
| **AS token endpoint refresh** | Proves the key matches refresh token binding when applied | Per DPoP rules for token requests; do not confuse with RS `ath` |

Do not copy a proof generated for the AS token endpoint and send it unchanged to the RS: **htm/htu and purpose differ**, and the proof may lack `ath`.

## 10. iat, jti, and anti-replay for DPoP proofs

**A DPoP proof is normally evidence with a short validity window**, and must not be reused arbitrarily. Two important fields:

- **iat:** when the proof was issued.
- **jti:** unique ID to detect already-used proofs.

### 10.1. Checking the iat timestamp

Illustrative internal policy:

~~~text
server_now = 09:03:00

Max proof age:           90 giây
Allowed future skew:      5 giây

proof iat = 09:02:30 -> có thể qua kiểm tra thời gian
proof iat = 09:00:00 -> quá cũ
proof iat = 09:04:00 -> quá xa tương lai
~~~

**90 seconds and 5 seconds are illustrative values**, not mandatory RFC constants. Choose the window based on clock skew, network latency, threat model, and server nonce mechanisms.

### 10.2. Why is checking iat alone insufficient?

The same proof could be sent multiple times within 90 seconds:

~~~text
09:03:01  Proof P(jti=J1, iat=09:03:00) -> hợp lệ theo tuổi.
09:03:02  Proof P(jti=J1, iat=09:03:00) -> vẫn hợp lệ theo tuổi!
~~~

If the RS does not store **accepted jtis**, both requests can pass the freshness check. Therefore, a system needs **replay detection per RFC 9449** within its protection scope.

### 10.3. Atomic replay markers

One way to model this:

~~~text
replay_key = HMAC(replay_cache_key,
  public_key_thumbprint || trust_domain || jti)

mark_if_absent(replay_key, expires_at=proof_acceptance_end)
~~~

Concatenate data **unambiguously**, use the proper context, and set a TTL covering the time during which the proof could be accepted.

Incorrect:

~~~python
if not cache.exists(key):
    cache.set(key, True)
    allow_request()
~~~

Two concurrent requests can both observe a miss.

Correct in principle:

~~~python
inserted = replay_store.atomic_put_if_absent(
    key, expires_at=proof_acceptance_end
)
if not inserted:
    reject("replayed_dpop_proof")
~~~

**A jti may be permitted once per key within the protection scope**, provided the replay state has proper consistency across RS instances. Do not rely solely on an in-process mutex in multi-node deployments.

### 10.4. Replay marker TTL

If a proof is accepted until **09:04:30**, a marker created at **09:03:10** must not be deleted at **09:03:15** while the server still accepts the old proof until 09:04:30.

~~~text
Proof acceptance window:
  09:03:00 ............. 09:04:30

First accepted:
  09:03:10

Replay marker:
  Phải tồn tại đủ cho tới khi proof không còn được chấp nhận,
  có safety margin phù hợp.
~~~

Do not use the **opaque access token's TTL** as the default marker TTL, and do not use a TTL so short that the same proof could pass a second time.

## 11. AS and RS nonces in DPoP

[RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) supports **server-provided nonces** to strengthen control over proof freshness.

### 11.1. AS token endpoint context

The AS may require the Client to use a nonce:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: NONCE_FROM_AS
Cache-Control: no-store

{"error":"use_dpop_nonce"}
~~~

The Client extracts **DPoP-Nonce** from the response, creates a **fresh proof** for that exact token endpoint containing the nonce, and resends a valid request per policy. This example is illustrative; do not reuse an old proof or call another endpoint arbitrarily.

### 11.2. Resource Server context

The RS may issue a challenge requiring a fresh nonce for the Resource API proof:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: NONCE_FROM_RESOURCE_SERVER
Cache-Control: no-store
~~~

The Client creates a fresh proof containing the corresponding nonce and a **new jti**, then resends it per RFC/profile rules.

### 11.3. A nonce does not have to be single-use

A server may allow a nonce to remain valid over a window, and the Client generates **multiple proofs with distinct jtis** under the same nonce if policy permits.

**Do not treat “nonce present” as sufficient anti-replay.** The RS must still check the proof, jti, timestamps, and binding.

### 11.4. An AS nonce is not automatically valid at the RS

A nonce issued for the token endpoint can differ from a nonce issued by orders-api. The Client needs to store/select nonces by **server/trust context**, without arbitrary substitution.

### 11.5. Browsers must be able to read DPoP-Nonce

If the Client is a browser app calling a cross-origin AS/RS, the **CORS** configuration must permit the necessary headers, which may include:

~~~http
Access-Control-Allow-Headers: Authorization, DPoP, Content-Type
Access-Control-Expose-Headers: DPoP-Nonce, WWW-Authenticate
~~~

This is an **example CORS policy**; apply the appropriate origin/credentials and framework settings for your actual environment. Do not indiscriminately enable wildcard CORS; CORS only governs browser interaction and does not replace OAuth authorization or XSS prevention.

## 12. Is DPoP Client authentication or token binding?

**DPoP is primarily proof of key possession and sender-constraining for tokens**, not an arbitrary replacement for all **OAuth Client authentication**.

### 12.1. Confidential Client

A confidential Client may register **private_key_jwt**, **client_secret_basic**, or another method to authenticate at the token endpoint. At the same time, it sends a DPoP proof to **bind the issued token**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
DPoP: <SIGNED_DPOP_PROOF_FOR_TOKEN_ENDPOINT>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

In the request:

- **Authorization: Basic** authenticates the Client per its Client Password registration.
- **DPoP** proves the Client possesses the key proposed for binding the token.
- **grant_type, scope** describe the authorization request.

The AS must verify **both Client authentication and the DPoP proof** if required by profile/policy.

### 12.2. Public Client

A browser/mobile app cannot reliably keep a shared `client_secret` the way a server-side confidential Client can. A public Client can generate a DPoP key pair and use **Authorization Code + PKCE**.

However:

- A DPoP key **does not by itself prove this is a trusted registered application**.
- PKCE protects the authorization code flow; DPoP protects sender binding of the token.
- The AS still needs to verify the **redirect URI, code, PKCE, user authorization, and scopes/audiences**.
- If the private key can be used by Client-side malware, the token remains at risk of abuse.

**Do not replace PKCE with DPoP** in flows that require PKCE.

### 12.3. A sender-constrained token does not equal user authentication

A DPoP key may belong to an application without proving that the end user has just logged in. The AS must resolve user identity, consent/authorization, and grants per the OAuth/OIDC profile.

## 13. DPoP-bound refresh tokens and token rotation

DPoP is not limited to access tokens. Per the RFC 9449 profile, **refresh tokens issued to public Clients when using DPoP need to be bound to the DPoP key** to prevent an attacker who steals only the refresh token from using it without the key.

### 13.1. Refresh flow

~~~text
Client:
  Có refresh token RT-1 đã gắn với public key K1.
  Giữ private key K1.

POST /token grant_type=refresh_token:
  Mang RT-1.
  DPoP proof ký bằng private key K1, cho đúng token endpoint.

AS:
  Kiểm tra Client/grant, RT-1 active, thời hạn và key binding K1.
  Kiểm tra DPoP proof.
  Cấp access token mới (DPoP-bound).
  Có thể cấp refresh token mới nếu dùng refresh token rotation.
~~~

If an attacker obtains only RT-1 **without K1**, the attacker cannot produce a proof matching the binding.

### 13.2. DPoP and rotation are different

| Mechanism | What does it prevent/mitigate? | Conditions |
|---|---|---|
| **Refresh token rotation** | Old token cannot be reused after rotation; detects reuse | Family state, atomic transactions, tombstones |
| **DPoP-bound refresh token** | A party without the private key cannot use a stolen RT | AS verifies proof and binding |
| **Refresh token expiration** | Stops issuing new tokens after expiration | Exp/idle/absolute lifetime |
| **Grant revocation** | Halts the refresh lifecycle per policy | AS state and propagation |
| **Client authentication** | Authenticates confidential Clients when required | Registered credentials |

These mechanisms complement one another. **DPoP does not automatically make a refresh token single-use**, and rotation does not automatically prove the holder possesses a private key.

### 13.3. Do not let the Client arbitrarily swap keys on refresh

If RT-1 is bound to **K1**, the Client must not be allowed to arbitrarily use **K2** and ask the AS to issue a new token merely because it holds RT-1.

Changing keys requires a **secure re-binding/re-authorization process** per AS policy, preventing an attacker who has RT-1 and their own key from transferring privileges to K2.

### 13.4. When both token and key leak

If an attacker obtains **both RT-1 and private key K1**, DPoP cannot stop them from proving key possession. The system still needs key protection, lifetime limits, revocation, anomaly detection, and potentially refresh rotation/reuse detection.

## 14. Choosing and storing the private key

### 14.1. Keys must be generated securely

Use a CSPRNG and a trusted cryptographic library to generate a key pair matching an algorithm supported by the AS/RS, e.g., EC P-256/ES256.

Do not:

- Derive keys from timestamps, Client IDs, or short passwords.
- Reuse the same private key across all tenants/devices without justification.
- Output the private key to URLs, logs, telemetry, or the DPoP header JWK.
- Use weak signature algorithms or ones incompatible with the profile.
- Implement ECDSA from scratch for production use.

### 14.2. Where are keys stored?

| Environment | Protection approach | Limitations |
|---|---|---|
| **Backend** | Secret manager, HSM/KMS, or least-privilege keystore | A compromised process can still request signing |
| **Native mobile** | Available Keystore/Keychain/Secure Enclave | A compromised device can still be controlled |
| **Browser** | WebCrypto non-extractable keys when feasible, proper security architecture | XSS running in the same origin can use the key to sign |
| **Service worker/BFF** | Clear key-storage boundary, reduces token exposure | Must control sessions, CSRF, origins, and trust |
| **Multiple instances** | Keys/identities aligned to each Client boundary, clear lifecycle | Sharing keys increases blast radius |

**A non-extractable key does not mean malware cannot use the key**; a malicious script in the same environment can still invoke the signing API even without reading raw private key bytes.

### 14.3. Key lifecycle

A key management policy includes:

1. Secure key pair generation.
2. Binding tokens to the corresponding `jkt`.
3. Restricting where the private key may be used.
4. Rotating keys at end-of-life or suspected compromise.
5. Having a flow to re-request tokens after a key change.
6. Revoking affected tokens/refresh grants when a key leaks.
7. Deleting old keys when no valid credentials depend on them.

**Key rotation does not automatically update cnf.jkt on already-issued tokens.** Old tokens remain bound to the old key until they expire or are revoked per policy.

## 15. Opaque token expiration, revocation, and introspection caching

DPoP-bound tokens still have lifetimes and can be revoked like other access tokens.

### 15.1. An expired token cannot be rescued by a new proof

~~~text
Access token exp = 09:15:00

09:15:01:
  Client ký proof mới (iat=09:15:01).
  Chữ ký đúng, htm/htu đúng, jti mới, ath đúng.

RS:
  Token đã hết hạn -> từ chối.
~~~

**A valid proof does not extend an access token's lifetime**. The AS must issue a new token under a valid grant.

### 15.2. Token revoked before expiration

The AS may mark a token inactive upon detecting risk. The RS queries introspection and receives:

~~~json
{"active": false}
~~~

The RS must reject the request even when the new proof has a valid signature and matching key binding.

### 15.3. Positive introspection caching

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_for_resource,
        remaining - clock_safety_margin
    )
)
~~~

Cache TTL must not exceed expiration when the AS publishes `exp`. **Each request still requires its own proof** and replay protection, even when introspection metadata comes from cache.

### 15.4. Do not share the introspection cache and replay cache

~~~text
Introspection cache:
  AT digest -> active, exp, aud, scope, cnf.jkt.

Replay cache:
  DPoP key context + jti -> already seen.

Business idempotency store:
  Client/tenant + operation key -> status/result.
~~~

If the RS caches `active=true` for 20 seconds, that **does not allow reusing the same proof jti during those 20 seconds**. Both caches have distinct functions and TTLs.

## 16. mTLS-bound and DPoP-bound access tokens

Both are **sender-constrained access token** mechanisms, but the way the Client proves the key and where binding occurs differ.

| Criterion | DPoP-bound | mTLS certificate-bound |
|---|---|---|
| Proof of key possession | Signed JWT in the **DPoP** header | TLS Client certificate + private key |
| Token binding | **cnf.jkt** | Typically **cnf.x5t#S256** |
| Requires mutual TLS for the entire API flow? | No | Requires a Client certificate on the corresponding verifying connection |
| Supports Clients without control over TLS stack? | Can be more suitable for browsers/mobile | Depends on platform and TLS infrastructure |
| Method/URI targeting | **htm/htu** in the proof | Does not follow the same DPoP JWT mechanism |
| Proof replay protection | **iat/jti/nonce** per policy | Certificate possession at the TLS layer, not a jti proof |
| Still requires TLS server authentication? | **Yes** | **Yes** |
| Automatically guarantees valid scope/audience? | No | No |
| When private key is compromised | Binding can be bypassed | Binding can be bypassed |

### 16.1. mTLS Client authentication differs from mTLS token binding

- **Client authentication:** the AS authenticates the OAuth Client using a TLS certificate.
- **Token binding:** the AS issues a token bound to the certificate, and the RS verifies the certificate when the token is used.

Similarly, a DPoP proof at the token endpoint is **evidence for key binding**; it does not automatically eliminate OAuth Client authentication when the AS requires it.

### 16.2. Choosing a solution based on infrastructure

DPoP can fit environments where end-to-end mTLS is hard to deploy or where HTTP-layer proofs are desired. mTLS can be convenient for service-to-service workloads that already have PKI/workload identity.

You must evaluate **private key protection capabilities, Gateway handling, TLS termination, Client stability, and RFC profile characteristics**. Do not assume one mechanism is universally more secure in every system.

## 17. Pseudocode for creating a DPoP proof at the Client

Below is **pseudocode** illustrating the data to be signed; it is not complete production-ready code. Use a JOSE/OAuth library that supports RFC 9449.

~~~python
def make_dpop_proof(
    private_key,
    public_jwk,
    method,
    trusted_target_uri,
    now_epoch_seconds,
    access_token=None,
    nonce=None,
):
    # Tạo ID duy nhất với RNG phù hợp.
    proof_id = secure_random_uuid_or_identifier()

    payload = {
        "jti": proof_id,
        "htm": method.upper(),
        "htu": uri_without_query_or_fragment(trusted_target_uri),
        "iat": now_epoch_seconds,
    }

    if access_token is not None:
        # Dùng tại Resource Server, liên kết proof với access token.
        payload["ath"] = base64url(
            sha256(ascii_encode(access_token))
        )

    if nonce is not None:
        payload["nonce"] = nonce

    header = {
        "typ": "dpop+jwt",
        "alg": "ES256",
        "jwk": public_only_jwk(public_jwk),
    }

    # Hàm ký JWS thực sự, không chỉ encode JSON.
    return trusted_jose_sign_jwt(
        protected_header=header,
        payload=payload,
        signing_key=private_key,
    )
~~~

### 17.1. Client sending a request to the RS

~~~python
def fetch_order(dpop_token, signing_key, public_jwk, nonce=None):
    url = "https://api.example.vn/orders/123"

    proof = make_dpop_proof(
        private_key=signing_key,
        public_jwk=public_jwk,
        method="GET",
        trusted_target_uri=url,
        now_epoch_seconds=trusted_current_epoch_seconds(),
        access_token=dpop_token,
        nonce=nonce,
    )

    return http_client.get(
        url,
        headers={
            "Authorization": "DPoP " + dpop_token,
            "DPoP": proof,
        },
        tls_verification=True,
        follow_redirects=False,
        timeout_seconds=5,
    )
~~~

In a real application:

- Do not generate proofs from an attacker-controlled URL without verifying a trusted API endpoint.
- Do not forward the DPoP Authorization header across cross-host redirects.
- Do not log proofs/tokens/private keys.
- Every new request has a **new jti**; when the server challenges with a nonce, create a new proof for the new context.
- Handle clock skew and bounded retries.
- Do not protect the raw private key while writing it into the same logs as the token.

## 18. Pseudocode for AS binding an opaque token to a DPoP key

~~~python
def issue_dpop_bound_access_token(request, now_epoch_seconds):
    # HTTPS và Client/grant validation được thực hiện theo profile.
    client, grant = validate_oauth_client_and_grant(request)

    proof = verify_dpop_proof_signature_and_profile(
        request.headers["DPoP"]
    )
    if proof is None:
        return oauth_error("invalid_dpop_proof")

    if proof["htm"] != "POST":
        return oauth_error("invalid_dpop_proof")

    if proof["htu"] != trusted_token_endpoint_uri():
        return oauth_error("invalid_dpop_proof")

    if not proof_fresh_and_nonce_valid_if_required(proof, now_epoch_seconds):
        return oauth_error("invalid_dpop_proof")

    jkt = rfc7638_public_jwk_thumbprint(proof.public_jwk)

    if not token_endpoint_replay_cache.atomic_mark_if_absent(
        key=make_proof_replay_key(jkt, proof["jti"]),
        expires_at=proof_acceptance_end(proof, now_epoch_seconds),
    ):
        return oauth_error("invalid_dpop_proof")

    scopes, audience = authorize_scopes_and_resources(
        client, grant, request
    )

    lifetime = choose_access_token_ttl(client, grant, scopes, audience)
    if lifetime <= 0:
        return oauth_error("invalid_request")

    raw_token = csprng_reference_token(entropy_bits=256)
    digest = protected_lookup_digest(raw_token)

    state = {
        "token_class": "access_token",
        "token_digest": digest,
        "issuer": trusted_issuer_id(),
        "client_id": client.id,
        "scope": scopes,
        "aud": audience,
        "expires_at": now_epoch_seconds + lifetime,
        "status": "active",
        "cnf": {"jkt": jkt},
    }
    token_store.insert_atomically(state)

    return oauth_token_success(
        access_token=raw_token,
        token_type="DPoP",
        expires_in=lifetime,
        cache_control="no-store",
    )
~~~

**Pseudocode limitations:**

- Incomplete handling of Authorization Code + PKCE, Client assertions, refresh grants, consent permissions, rate limits, standard AS errors, and cross-step transactions.
- **verify_dpop_proof_signature_and_profile** must enforce JWT header validation, asymmetric algorithm policy, size limits, nonce, and claim checks per RFC 9449.
- The replay key must properly bind the proof public key and trust domain; marker duration must be sufficient.
- If using key-bound refresh tokens, the AS must verify **key binding of the existing refresh token**, not allowing someone holding an RT to switch arbitrarily to a new key.
- The token issuance state must be persisted with sufficient consistency before returning the access token.
- Error names in the pseudocode are conceptual; specific HTTP statuses/challenges must adhere to the RFC/profile on the corresponding endpoint.

## 19. Pseudocode for Resource Server verifying a DPoP opaque access token

~~~python
def authorize_dpop_order_request(request, now_epoch_seconds):
    if not trusted_tls_and_external_uri_context(request):
        return reject(400, "secure_transport_required")

    raw_token = parse_one_authorization_header(
        request, required_scheme="DPoP"
    )
    proof_jwt = parse_one_dpop_header(request)

    if raw_token is None or proof_jwt is None:
        return reject(401, "invalid_token")

    try:
        info = introspection_or_verified_cache(
            raw_token,
            issuer="https://auth.example.vn",
            resource_audience="orders-api",
        )
    except IntrospectionUnavailable:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if info.get("token_type") != "DPoP":
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    # Việc xác minh JWT gồm header, thuật toán, chữ ký và schema.
    proof, public_jwk = verify_dpop_jwt(proof_jwt)
    if proof is None:
        return reject(401, "invalid_dpop_proof")

    bound_jkt = verified_cnf_jkt_from_as(info)
    proof_jkt = rfc7638_public_jwk_thumbprint(public_jwk)

    if bound_jkt is None or proof_jkt != bound_jkt:
        return reject(401, "invalid_dpop_proof")

    if proof.get("htm") != trusted_http_method(request):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htu") != trusted_external_uri_without_query(request):
        return reject(401, "invalid_dpop_proof")

    if not valid_ath_binding(proof.get("ath"), raw_token):
        return reject(401, "invalid_dpop_proof")

    if not proof_iat_within_policy(proof.get("iat"), now_epoch_seconds):
        return reject(401, "invalid_dpop_proof")

    if not server_nonce_valid_if_required(proof, request):
        return challenge_with_new_nonce()

    if not valid_bounded_jti(proof.get("jti")):
        return reject(401, "invalid_dpop_proof")

    replay_key = secure_replay_key(
        proof_jkt, proof["jti"], trusted_rs_context(request)
    )

    try:
        first_use = replay_store.atomic_mark_if_absent(
            replay_key,
            expires_at=proof_acceptance_end(proof, request),
        )
    except ReplayStoreUnavailable:
        return reject(503, "dpop_replay_check_unavailable")

    if not first_use:
        return reject(401, "invalid_dpop_proof")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    return authorize_order_resource(
        principal=verified_subject(info),
        tenant=trusted_tenant_context(request),
        order_id=trusted_route_params(request)["order_id"],
    )
~~~

### 19.1. Checks that must not be separated

The RS must verify **proof signature + cnf.jkt** and **simultaneously** verify token active status, exp, audience, scope, and subject/tenant.

If only the proof is valid while the token is inactive, reject. If the token is active while the proof is signed with a different key, reject. If both are valid yet the Client does not own the order, also reject.

### 19.2. Do not treat an introspection error as an invalid token

If the AS times out or the RS introspection credentials are invalid, that may be a **verification capability outage**, not proof that the user's token has expired.

Returning **503** for infrastructure errors is an example; any case lacking verification evidence must **fail closed**, never skipping the DPoP proof or permitting a token merely because the string has a valid format.

### 19.3. Policy values in the pseudocode

For instance, requiring **exp, aud, token_type, cnf.jkt** to always be present in introspection even though not all metadata fields are mandatory under RFC 7662. That is a **strict AS–RS deployment contract**; if the AS does not supply them, the RS must have reliable equivalent verification or reject per policy.

## 20. Anti-replay in multi-node and multi-region systems

A DPoP proof can be sent concurrently to two RS instances:

~~~mermaid
sequenceDiagram
    participant C as Client hoặc attacker
    participant A as RS node A
    participant B as RS node B
    participant S as Shared atomic replay store
    C->>A: Request, proof jti=J1
    C->>B: Request, proof jti=J1
    A->>S: mark_if_absent(key(K1,J1))
    B->>S: mark_if_absent(key(K1,J1))
    S-->>A: Inserted
    S-->>B: Already exists
    A-->>C: Tiếp tục xét quyền
    B-->>C: Reject replay
~~~

If A and B only have separate in-memory maps, both can accept the same proof. That violates the requirement that **a jti must not be reused** within the protection scope.

### 20.1. Shared cache and consistency

Options include:

- Redis with atomic set-if-not-exists operations and an appropriate TTL.
- Database unique constraints / conditional writes.
- A replay validation service with sufficiently strong consistency.
- Partitioning/routing architecture by public key/`jti`, with guaranteed failover.

**Eventual consistency** across multiple regions does not by itself guarantee that only one proof is accepted system-wide. If the anti-replay scope spans the entire Resource Server, there must be an authority boundary and consistency level that meets the goal.

### 20.2. Replay-store eviction

**Expiration** after the window ends differs from **eviction** due to memory exhaustion. If the store evicts a marker before the proof's window closes, the same `jti` could be accepted again.

You must size memory, apply admission controls, prevent eviction policies from breaking replay state, and define safe behavior when the store cannot write markers.

### 20.3. A fresh proof does not solve business replay

Someone holding a valid private key or a buggy Client can sign **two proofs with different jtis** for the same payment operation. The replay cache will not detect it because both individual proofs are valid.

You need **business idempotency**, unique transaction IDs, concurrency controls, or dedicated business-level transaction authorization.

### 20.4. DDoS via forged proofs

An attacker can generate a massive number of JWTs or distinct jtis to consume CPU/memory. The system should:

- Enforce size limits on headers/JWTs/jtis.
- Rate-limit by Client, key, tenant, and appropriate source.
- Validate syntax and algorithm before expensive processing.
- Not write replay markers for unverified forged proofs.
- Monitor signature errors, nonces, jtis, and replay store capacity.
- Never disable anti-replay checks simply due to high load.

## 21. Handling OAuth/DPoP errors and retries

### 21.1. Missing or invalid proof at the RS

An example challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="invalid_dpop_proof"
Cache-Control: no-store
~~~

**Specific errors, statuses, and challenges** must be implemented per RFC 9449 and the endpoint context. Do not use standard Bearer responses wholesale for `token_type` DPoP.

### 21.2. Server requires a nonce

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: NONCE_FROM_RS
~~~

The Client must:

1. Verify that the response truly came from a trusted RS.
2. Store the nonce bound to the correct server/trust context.
3. Create a **new proof** (new `iat`/`jti`) for the exact method/URI/token.
4. Perform **bounded** retries.
5. Ensure sensitive business requests have idempotency.

Do not retry infinitely when the nonce is invalid or clocks are skewed.

### 21.3. Replayed DPoP proof

If the RS finds the same `jti`/key in the replay cache, the request must be rejected per profile. A Client should not blindly resend **the exact old proof** after a timeout.

Creating a new proof can resolve **proof replay**, but does not undo a business operation already processed on the first attempt. If the operation has side effects, idempotency is required.

### 21.4. AS timeouts and uncertainty

At the token endpoint, if the Client does not receive a response, it cannot know for certain whether the AS already issued a DPoP-bound token or rotated the refresh token.

You must separate:

- **DPoP proof retry:** create an appropriate new proof if policy allows.
- **OAuth grant retry:** authorization codes/refresh tokens may be single-use/rotated; do not retry blindly.
- **Client state recovery:** use an AS–Client contract without opening dangerous replay windows.

### 21.5. Do not self-downgrade via fallback

If unable to create a DPoP proof, the Client must not replace:

~~~text
Authorization: DPoP <TOKEN>
~~~

with:

~~~text
Authorization: Bearer <SAME_TOKEN>
~~~

and ask the RS to skip binding. The RS must also reject such an attempt.

## 22. API Gateway, TLS termination, and trusted external URI

A real-world system may look like:

~~~text
Client
  -- HTTPS --> API Gateway
  -- TLS/mTLS --> Resource Server
  -- HTTPS --> Authorization Server introspection
~~~

The Gateway can:

1. Simply forward the `DPoP` header for the backend to verify.
2. Verify DPoP itself at the edge, passing an authenticated context over a trusted channel.
3. Coordinate token and proof verification under a centralized architecture.

Each approach must clearly specify **who has authority to validate proofs**, who manages replay state, and where audience/scope are checked.

### 22.1. Do not trust self-declared headers

A header:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.vn
~~~

is not inherently trustworthy if the Client can send it directly. The Gateway must strip/overwrite untrusted forwarded headers and secure the connection to the backend.

### 22.2. When the Gateway verifies the proof

The backend may trust the verification result from the Gateway only if:

- The Gateway genuinely verifies the signature and binding, rather than merely decoding the JWT.
- The Gateway–backend channel is authenticated and protected.
- Clients cannot call the backend directly to bypass the Gateway.
- The result carries identity/context with integrity and clear authorization.
- Replay state has sufficient scope across all relevant routes/instances.

### 22.3. CORS and nonces

A browser Client must send both **Authorization** and **DPoP** headers. If cross-origin, CORS must allow the headers and expose nonce responses when needed, while ensuring CORS is not overly permissive and does not leak tokens.

**CORS does not replace TLS, Client authorization, or DPoP signature validation.**

## 23. Common DPoP vulnerabilities

| Mistake | Consequence | Defense |
|---|---|---|
| **Verifying only the signature, skipping cnf.jkt** | Attacker signs with their own key to use a stolen token | Compare public JWK thumbprint against the AS binding |
| **Not storing the binding at the AS** | RS does not know the right key | Store `cnf.jkt` when issuing the token |
| **Introspection missing binding then falling back to Bearer** | DPoP unintentionally becomes Bearer | Strict AS–RS contract; reject missing proofs |
| **Accepting alg=none/HS256 against profile** | Forged proofs or algorithm confusion | Allowlist asymmetric algorithms |
| **Putting a private key inside the JWK header** | Private key leak | Public JWK only |
| **Only decoding the JWT without verifying the signature** | Accepts attacker-crafted payloads | Use a standard JOSE validator |
| **Not checking htm** | Reuses a GET proof for POST | Compare against actual method |
| **Not checking htu** | Proof used against the wrong API | Compare against trusted target URI |
| **Not checking ath** | Proof can be paired with a different token | Verify `ath` from raw access token |
| **Not checking iat** | Old proofs stay valid too long | Freshness window and nonce |
| **Not checking jti replay** | Proof is replayed within the window | Atomic replay cache |
| **Per-node local jti cache** | Replay across nodes | Shared authority or proper partitioning |
| **Replay marker evicted too early** | Old proof becomes valid again | TTL covers proof acceptance window |
| **Treating nonce presence as sufficient** | Proof can still be replayed with an old jti | Nonce policy + `jti` check |
| **Reusing an AS nonce at the RS arbitrarily** | Wrong trust context | Namespace nonces per server |
| **Treating DPoP as Client authentication** | Bypasses registration/grant checks | Separate Client authentication |
| **Treating DPoP as replacing PKCE** | Weakens authorization code flow | PKCE when required by profile |
| **Assuming non-extractable keys fully stop XSS** | Malware calls the signing API | Prevent XSS; restrict scripts |
| **Treating a DPoP token as a JWT** | RS tries to parse an opaque reference | Introspection metadata from AS |
| **Not checking active/aud/scope** | Valid proof but privilege escalation | Full OAuth authorization |
| **Using an expired token with a new proof** | Expired token still accepted | `now < exp` |
| **Gateway matching htu against internal URL** | False rejections or bypass | Trusted external URI |
| **Assuming DPoP signs the body when it does not** | Requests with side effects get abused | TLS, idempotency, authorization |
| **Silent public key rotation for old tokens** | Breaks token binding | Secure re-authorization/re-binding |
| **Not revoking tokens on key compromise** | Attacker signs valid proofs | Incident response and revocation |
| **Allowing requests when replay store fails** | Unlimited replay during outage | Fail closed |
| **Logging Authorization and DPoP headers** | Leaks tokens and proofs | Redaction, least privilege |
| **Following redirects with credentials to other hosts** | Leaks tokens and proofs | Do not forward credentials cross-host |

## 24. Practical scenario: opaque token for orders-api

### 24.1. Context

~~~text
AS:            https://auth.example.vn
RS:            https://api.example.vn/orders
Client:        order-mobile
Grant:         Authorization Code + PKCE
Access token:  Opaque reference, token_type DPoP
Scope:         orders:read
Audience:      orders-api
TTL:           15 phút (chỉ là ví dụ)
DPoP key:      EC P-256 trong keystore Client
~~~

### 24.2. Token issuance

The Client generates **K1** and signs a proof for **POST /oauth2/token**. The AS verifies the OAuth grant, PKCE, and DPoP proof, then stores:

~~~yaml
token_state:
  digest: "<OPAQUE_TOKEN_DIGEST>"
  active: true
  token_type: "DPoP"
  aud: ["orders-api"]
  scope: ["orders:read"]
  expires_at: "2030-01-01T09:15:00Z"
  cnf:
    jkt: "<THUMBPRINT_OF_K1_PUBLIC_JWK>"
~~~

The Client receives opaque access token AT-1.

### 24.3. Valid API call

The Client creates a fresh proof:

~~~text
jti: J1
htm: GET
htu: https://api.example.vn/orders/123
iat: 09:03:00
ath: SHA256(AT-1)
key: K1
~~~

The RS introspects AT-1 and then verifies:

- `active=true`, `now < exp`.
- `audience=orders-api`.
- `scope` covers `orders:read`.
- `jkt(proof public key)=cnf.jkt`.
- signature, `htm`, `htu`, `ath`, `iat`, and `nonce` if required.
- `jti` has not appeared; atomically record marker.
- user/tenant has permission to read order 123.

The request can be accepted.

### 24.4. Attacker steals only AT-1

The attacker creates K2 and signs a new proof:

~~~text
Token: AT-1 (đánh cắp được)
Proof key: K2 (attacker tự sinh)
jkt(K2) != cnf.jkt(K1)
~~~

**The RS rejects it** even though the token is still active and the proof signature is valid for K2.

### 24.5. Attacker obtains both token and proof J1

If proof J1 has already been accepted by the RS and the marker is still present, the attacker replaying J1 will be **rejected by the replay cache**.

If the attacker captures the proof **before** the Client sends the request and uses it first, the `jti` mechanism can allow only one copy to be accepted; it does not necessarily know which party is legitimate. Reducing this risk requires TLS, Client/key protection, proof lifetimes, and anomaly detection.

### 24.6. Attacker compromises private key K1

If the attacker obtains both AT-1 and K1, the attacker can create fresh valid proofs. DPoP is not enough; incident detection, revoking AT/grants, handling key compromise, and assessing accessed data are required.

### 24.7. Token expiration

At **09:15:00**, AT-1 expires. Even if the Client creates a new proof J2, it cannot revive AT-1; a new token must be obtained under a valid grant.

## 25. Test matrix for DPoP-bound opaque access tokens

| Scenario | Expected outcome |
|---|---|
| AS receives valid proof and valid grant | Issues opaque access token bound to `cnf.jkt` |
| AS receives proof with invalid signature | Reject |
| AS receives proof with `alg` `none` | Reject |
| Header JWK contains a private key | Reject per security profile |
| Header missing `typ` `dpop+jwt` | Reject |
| AS token endpoint proof `htm` is not POST | Reject |
| AS token endpoint `htu` differs from actual endpoint | Reject |
| Proof `jti` already used at AS | Reject replay |
| Proof `iat` too old or too far in the future | Reject per policy |
| AS requires nonce, proof omits it | Appropriate challenge |
| Client sends valid AS nonce and fresh proof | Can continue verification |
| DPoP proof present but confidential Client auth is wrong | Do not issue token |
| Public Client missing PKCE when policy requires it | Do not issue token |
| Client requests unauthorized audience | Do not issue token |
| AS returns `token_type` DPoP | Client uses `Authorization: DPoP` at RS |
| AS stores opaque token without `cnf.jkt` | Tests detect missing binding contract |
| RS receives DPoP token with `Authorization: Bearer` | No fallback |
| RS receives `Authorization: DPoP` without `DPoP` header | Reject |
| RS receives valid token and K1 proof with matching `jkt` | Passes key-binding check |
| RS receives AT-1 with proof signed by K2 | Reject |
| Signature valid but `jkt` wrong | Reject |
| `jkt` matches but signature invalid | Reject |
| Proof `htm` GET, request POST | Reject |
| Proof `htu` orders/123, request orders/456 | Reject |
| External URI rewritten by Gateway | Match against trusted external URI |
| Client self-declares `X-Forwarded-Host` | Must not spoof trusted `htu` |
| Proof `ath` does not match token in header | Reject |
| Proof missing `ath` at RS | Reject |
| Proof `iat` too old | Reject |
| Proof `jti` unseen, marker written atomically | Can proceed to authorization checks |
| Same `jti` sent a second time | Reject |
| Two requests with duplicate `jti` across two RS nodes | At most one accepted |
| Replay marker evicted before expiration | Tests/alerts detect issue |
| Replay store cannot write | Do not skip replay checks |
| RS requires nonce, Client uses stale nonce | Challenge/reject per policy |
| Valid nonce but already-used `jti` | Reject |
| AS nonce used at RS invalidly | Reject if different context |
| AT active but past `exp` | Reject |
| AT revoked before `exp` | Reject when status is verified |
| AS introspection returns `active=false` | Reject |
| AS introspection times out, cache expired | Fail closed |
| Cache `active=true` but RS proof invalid | Reject |
| RS caches `active=true` past `exp` | Reject |
| Token with audience `payments-api` used at `orders-api` | Reject |
| Token with scope `orders:read` used for `orders:write` | Reject |
| Token has right scope but does not own order | Reject |
| Client signs proof with new key after AT was bound to K1 | Reject for old AT |
| DPoP-bound refresh token used with a different key | AS rejects |
| Rotated refresh token already USED | Do not refresh again |
| Client retries POST with new DPoP proof | Does not bypass business idempotency |
| Token/proof logged | Redaction test must catch it |
| Key leak requires revocation | Related tokens/grants handled per incident policy |
| AS/RS TLS certificate verification disabled | Configuration blocked by security baseline |
| DPoP proof for URI with query string | `htu` per RFC excludes query; query permissions still checked |
| Payment payload changes with same method/`htu` | DPoP does not sign body; business validation/idempotency must block |

### 25.1. Testing timestamps with a fake clock

~~~text
Access token exp = 1893489300
Proof iat         = 1893488460

Token:
  now = 1893489299 -> chưa hết hạn
  now = 1893489300 -> đã hết hạn

Proof policy ví dụ max age 90 giây:
  now = iat + 89 -> có thể hợp lệ về thời gian
  now = iat + 90 -> phụ thuộc quy tắc biên đã định nghĩa
  now = iat + 91 -> quá cũ
~~~

Do not treat these example numbers as default RFC limits. Use a fake clock so tests do not suffer from flakiness.

### 25.2. Concurrency replay test

~~~text
Given:
  Một DPoP proof P hợp lệ cho K1, jti=J1, ath đúng.
  RS có nhiều node, cùng trusted issuer và audience.

When:
  Gửi P đồng thời vào 100 request được load balance.

Then:
  Trong phạm vi replay protection, tối đa một proof được
  chấp nhận là chưa từng dùng.
  Các bản sao bị từ chối.
  Không có side effect trái phép hay double charge.
~~~

When testing business logic, also verify idempotency with a **new proof and new jti** while retrying the same operation.

## 26. Implementation checklist for DPoP-bound tokens

- [ ] Distinguish between an **opaque access token** and a **DPoP proof JWT**.
- [ ] Understand the goal of sender-constraining: a leaked token alone is insufficient without the key.
- [ ] Use TLS, verify AS/RS endpoints, and do not log tokens/proofs.
- [ ] Client generates asymmetric key pairs using a trusted cryptographic library.
- [ ] Private key is protected according to the Client environment and threat model.
- [ ] Protected header `typ`, `alg`, and public JWK conform to RFC 9449.
- [ ] Reject `alg` `none`/symmetric algorithms or JWKs containing private keys.
- [ ] AS verifies the proof at the token endpoint before issuing a DPoP-bound token.
- [ ] AS performs Client authentication and OAuth grant/PKCE independently when required.
- [ ] AS computes `cnf.jkt` per RFC 7638 and saves it into token state.
- [ ] AS returns `token_type` `DPoP` for DPoP-bound access tokens.
- [ ] Opaque tokens are generated with a CSPRNG, with proper status, `exp`, audience, and scope.
- [ ] RS obtains binding metadata from the AS/trusted source, never self-declared by the Client.
- [ ] RS requires `Authorization: DPoP` and the `DPoP` proof header.
- [ ] RS verifies the signature and compares the proof public-key thumbprint against `cnf.jkt`.
- [ ] RS checks `htm`/`htu` against trusted method/target URI.
- [ ] RS verifies `ath` from the exact presented access token.
- [ ] RS checks `iat` against an evaluated window with a clock-skew policy.
- [ ] RS/AS checks `jti` anti-replay using atomic state.
- [ ] Replay marker lives for the full proof acceptance window; no premature eviction.
- [ ] When server nonces are enabled, Client/AS/RS use the proper trust context and challenge flow.
- [ ] Never downgrade a DPoP token to Bearer when a proof is invalid.
- [ ] RS always verifies `active`, token class, `exp`, audience, scope, and tenant/ownership.
- [ ] Positive introspection cache TTL does not exceed token expiration.
- [ ] Introspection cache is separate from the replay cache and idempotency store.
- [ ] Gateway determines trusted external URI and prevents bypassing DPoP validation.
- [ ] Multi-node/region deployments have sufficiently strong replay state consistency.
- [ ] DPoP-bound refresh tokens are verified against the matching key on refresh.
- [ ] Refresh token rotation and reuse detection are enabled if required by policy.
- [ ] Key rotation/re-binding does not let an attacker arbitrarily change `cnf.jkt`.
- [ ] When a key is compromised, have procedures to revoke tokens/grants and re-issue keys.
- [ ] Sensitive business requests have idempotency and separate payload validation.
- [ ] Timeout/nonce retries are bounded; old proofs are never blindly reused.
- [ ] Replay store/introspection failures never cause the system to fail open.
- [ ] Tests cover signature, `jkt`, `ath`, `htm`/`htu`, `iat`, `jti`, nonce, `exp`, audience, scope, race conditions, and gateway.

## 27. Review questions

1. What is a **DPoP-bound access token**, and how does it differ from a Bearer token?
2. Why can an opaque access token still be bound to a DPoP key?
3. What kind of token is a DPoP proof, and is it the access token itself?
4. Why is the public key in the proof header not enough to prove the token belongs to that key?
5. What is **cnf.jkt**, and from what data does the AS generate it?
6. Why should you not compute a JWK thumbprint by hashing an arbitrary JSON string?
7. How do Client authentication and DPoP proof at the token endpoint differ?
8. Does a public Client using DPoP still need PKCE when the authorization code flow requires it?
9. Why must the AS return **token_type: DPoP**?
10. When calling a Resource API, which HTTP headers does the Client send?
11. Which part of a request does **htm** bind the proof to?
12. Does **htu** include the query string? What limitation does that lead to?
13. From what value is **ath** computed, and what context mismatch does it prevent?
14. Is **iat** the access token's expiration time or the proof's issuance time?
15. Why does `iat` falling within the window not stop a proof from being sent twice?
16. What scenario do **jti** and an atomic replay cache protect against?
17. Why does a multi-node replay cache need consistency rather than per-process in-memory maps?
18. Why is a server-issued nonce not necessarily one-time use?
19. Is an AS nonce automatically valid when calling a Resource Server?
20. If an access token is stolen while the private key stays safe, how does DPoP help?
21. If an attacker captures both the private key and the token, what risk remains?
22. Can an RS automatically downgrade a DPoP-bound token to Bearer when the proof is invalid?
23. Why must the RS still check scope, audience, expiration, and resource permissions?
24. What metadata should the introspection response of an opaque DPoP token provide?
25. If introspection returns `active=true` without `cnf.jkt`, how should the RS handle it under the DPoP contract?
26. Why does DPoP not sign the full body and not replace business idempotency?
27. How does API Gateway URI rewriting affect `htu`?
28. How do mTLS-bound and DPoP-bound tokens differ in where key possession is proven?
29. Why does rotating the Client's private key not automatically update `cnf.jkt` in old tokens?
30. Does a DPoP-bound refresh token need to be checked against the same key upon refresh?
31. If the RS loses its replay store, may it skip `jti` checks to maintain uptime?
32. Can a freshly signed DPoP proof make a revoked access token active again?
33. Do DPoP-bound tokens and DPoP proofs still require TLS?
34. Which tests are most critical for catching key-binding flaws?
35. Why cannot DPoP be treated as the sole OAuth security measure?

**Remember:** A **DPoP-bound token** binds an access token to **a public JWK thumbprint** verified by the AS and stored as **cnf.jkt**. The Client must present a **DPoP proof JWT signed with the corresponding private key**; the RS must verify **the signature, key binding, htm, htu, ath, iat, jti, and nonce when required**, while checking **active status, expiration, scope, audience, and resource permissions** via trusted metadata. **An opaque access token remains opaque**; the JWT here is the **proof**, not the access token. DPoP reduces the usability of an access token stolen on its own, but **does not replace TLS, PKCE, Client authentication, distributed anti-replay, idempotency, revocation, or private key protection**.

## Standard reference documents

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, sender-constrained tokens, ath, cnf.jkt, nonce, replay, and token endpoint.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): canonical thumbprint algorithm for a public JWK.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS verification of opaque tokens and active, scope, aud, exp metadata.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/grant authentication, token issuance, and refresh tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constraining, refresh token protection, and OAuth security practices.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-based sender-constraining mechanism.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK specification.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWT signature mechanism.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and time claims.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): limiting resource/audience.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE in the Authorization Code Flow.
