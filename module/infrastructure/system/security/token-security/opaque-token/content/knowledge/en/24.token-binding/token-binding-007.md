# Verifying Token Binding

An **opaque access token** is issued to a client to access an API. The token is not expired, introspection returns `active: true`, the `audience` is correct, and `scope` is sufficient. If an attacker **manages to copy the token string**, can they present it to the Resource Server (RS) as a legitimate user?

With a **pure Bearer token**, possessing the token string is usually enough for the recipient to attempt using it within the scope of its still-valid permissions. **Token binding** in the modern OAuth security sense—often called **sender-constraining**—adds a requirement: **the party presenting the access token must also prove possession of the key/certificate to which the token is bound**. As a result, a standalone copy of the token string may not be usable.

The **“Verifying Token Binding”** lesson in the **Token Binding** chapter explains how an RS verifies this binding in an OAuth 2.0 system using **opaque access tokens**, with two typical mechanisms:

- **mTLS certificate-bound access token (RFC 8705)**: the token is bound to the fingerprint of the client's X.509 certificate.
- **DPoP — Demonstrating Proof of Possession (RFC 9449)**: the token is bound to a public key, and each request carries a JWT proof signed by the corresponding private key.

Both mechanisms must be combined with **Token Introspection (RFC 7662)**, checking `active`, `aud`, `scope`, expiration, revocation, resource authorization, and anti-replay measures. **Binding does not replace authorization**.

> **Principle:** A token marked active only indicates that the AS currently recognizes the token's validity according to context. If the token is sender-constrained, the Resource Server must **verify proof of possession of the key/certificate on the actual request being processed**. If proof is missing or invalid, **deny**, even if every other attribute of the token is correct.

## 1. Three concepts that must be separated

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Token validity** | Is the token recognized by the AS, unexpired, and not revoked? | Introspection `active: true` |
| **Token binding / sender constraint** | Does the request come from the party possessing the key/certificate to which the token was bound? | `cnf.jkt` or `cnf["x5t#S256"]` |
| **Resource authorization** | Is that party allowed to perform the action on the specific resource? | `orders.read` and permission to read `ord-123` for the right tenant |

All three conditions must be satisfied together.

```text
ALLOW protected request
  = trusted token validity
  AND expected audience
  AND required scope
  AND valid sender binding proof (nếu token yêu cầu)
  AND subject/client/resource-level permission
```

**Note on terminology:** “Token binding” sometimes also refers to the historical **Token Binding Protocol** mechanism at the TLS/HTTP layer. In this lesson, “verifying binding” is used in the sense of **sender-constrained OAuth access tokens via DPoP or mTLS**. Do not conflate the protocols or assume modern browsers support an old TLS Token Binding extension by default.

### 1.1. Bearer tokens and sender-constrained tokens

| Criterion | Bearer access token | Sender-constrained access token |
| --- | --- | --- |
| Token presentation condition | Having a valid token string per policy | Having the token **and** proving possession of the bound key/certificate |
| If only the token string is leaked | Can be replayed | Usually not enough for valid presentation |
| If the attacker controls the key or runtime | Still risky | **Still risky** |
| RS needs binding metadata | Not required under the Bearer model | Yes, or an equivalent trusted constraint |
| Per-proof replay protection | No separate proof | DPoP requires anti-replay for proofs; mTLS relies on TLS proof-of-possession |
| Infrastructure dependencies | Token validation, AS/RS policy | Additional TLS/client cert or DPoP cryptographic verifier |

**A sender constraint does not encrypt token contents** and does not limit scope on its own. It helps prevent **someone who only has a copy of the token string** from using the credential outside where the valid key is held.

### 1.2. Why do opaque tokens still need binding?

Opaque only means that the RS **does not read claims directly from the token string**. If it is a Bearer access token, the token itself is still a secret that must be protected.

```text
Token T = opq_8k1... (opaque)

Attacker sao chép T
    |
    +-- T là Bearer:
    |     Có thể thử T tại RS trong thời hạn/quyền T còn hợp lệ
    |
    +-- T bind DPoP key K:
    |     Phải có proof mới do private key K ký đúng request
    |
    +-- T bind mTLS certificate C:
          Phải chứng minh nắm private key của C qua TLS hợp lệ
```

With a bound token, **the AS and RS must agree on the binding at issuance time and at usage time**. Simply setting a “DPoP enabled” label on the client while the AS does not bind the token, or the RS does not verify the proof, **does not create a real sender constraint**.

## 2. End-to-end architecture

A general flow:

```mermaid
flowchart LR
    C["Client<br/>giữ private key K"] -->|"Xin token + chứng minh khóa"| AS["Authorization Server"]
    AS -->|"Opaque token T<br/>metadata bind K"| C
    C -->|"T + proof / TLS cert"| RS["Resource Server"]
    RS -->|"Introspect T"| AS
    AS -->|"active, aud, scope, cnf..."| RS
    RS --> V{"Token hợp lệ<br/>AND binding đúng<br/>AND quyền đủ?"}
    V -->|Có| A["Cho phép request"]
    V -->|Không| D["Từ chối"]
```

Responsibilities are divided as follows:

1. **AS** authenticates or verifies the client's key proof when issuing the token, then records the binding metadata in the token state.
2. **Client** holds the appropriate private key and generates proofs (DPoP) or participates in the mTLS handshake.
3. **RS** receives the access token, retrieves authoritative metadata, verifies binding on the **current request**, and enforces API authorization.
4. **Gateway/reverse proxy** must protect TLS connection details or the external request URI if the RS sits behind a proxy.
5. **Token cache** must retain sufficient binding metadata without dropping the requirement to verify proof on every request.

### 2.1. Where does binding metadata come from?

With an opaque token, the RS should not try to parse it:

```text
opq_9Q2m... -> tự suy ra private key, thumbprint, scope?  // SAI
```

An example of trusted metadata via introspection:

```json
{
  "active": true,
  "client_id": "reporting-service",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "THUMBPRINT_OF_CLIENT_PUBLIC_JWK"
  }
}
```

The **`cnf` (confirmation)** field contains information helping the RS identify the key/certificate to which the token is bound under the AS–RS profile. Examples such as `jkt` for DPoP and `x5t#S256` for mTLS are explained in the following sections.

**Important:** RFC 7662 does not require every introspection response to contain `cnf`. If the API **requires a sender constraint** but the metadata does not provide the corresponding trusted binding, the RS must **not grant access**, rather than assuming the token is a valid Bearer token.

## 3. Verifying binding with DPoP (RFC 9449)

**DPoP** uses an asymmetric key pair controlled by the client:

- **Private key**: held by the client; used to sign the DPoP proof JWT.
- **Public key**: appears in the proof's protected header as a public JWK.
- **JWK thumbprint**: key identifier bound by the AS to the access token, typically represented by `cnf.jkt`.

When the client calls the RS, it sends the **access token** together with a **DPoP proof** created for that request.

### 3.1. DPoP diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client giữ key K
    participant AS as Authorization Server
    participant RS as Orders API
    C->>AS: Token request + DPoP proof được ký bằng K
    AS->>AS: Verify proof, gắn thumbprint của K vào token
    AS-->>C: Opaque access token T, token_type=DPoP
    C->>C: Tạo proof mới cho GET /orders/123
    C->>RS: Authorization: DPoP T + DPoP: proof
    RS->>AS: Introspect T qua kênh tin cậy
    AS-->>RS: active=true, aud/scope/exp, cnf.jkt
    RS->>RS: Verify proof chữ ký, jkt, htm/htu/iat/jti/ath
    RS->>RS: Kiểm tra audience, scope và quyền order
    RS-->>C: 200 hoặc lỗi
```

A DPoP token is presented to the RS using the **`DPoP` authentication scheme** per RFC 9449. Do not convert a sender-constrained token into a Bearer header just because a legacy backend only understands Bearer.

### 3.2. Example DPoP request to a Resource Server

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_H7m3...opaque-access-token...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIsImFsZyI6...EXAMPLE_PROOF...
```

The `DPoP` header contains a **JWT proof**; this is an abbreviated example, not a valid JWT to put into production.

An illustrative header of a **DPoP proof JWT**:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL",
    "y": "PUBLIC_Y_BASE64URL"
  }
}
```

The `x`/`y` values are placeholders; they are not valid elliptic curve points. **The header only carries the public JWK**, and must never contain the private key. The algorithm must be an asymmetric signing algorithm allowed by the profile; the verifier must not trust a self-declared `alg` if it is not in the allowlist.

Proof payload:

```json
{
  "jti": "unique-random-proof-id",
  "htm": "GET",
  "htu": "https://api.orders.example/v1/orders/ord-123",
  "iat": 1893455700,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN"
}
```

Important claims:

| Claim | Role | What the recipient must verify |
| --- | --- | --- |
| **`jti`** | Unique identifier of the proof | Prevent reuse of the proof within the acceptance window |
| **`htm`** | HTTP method | Must match the actual request method, e.g., `GET` |
| **`htu`** | Target URI | Must match the HTTP request URI per RFC 9449 rules, excluding query and fragment |
| **`iat`** | Proof creation timestamp | Must fall within the allowed time window and not be too far in the future/too old |
| **`ath`** | Hash of the access token being presented | Must match the current request's token; required for RS requests using an access token per RFC 9449 |
| **`nonce`** | Server-issued challenge value from AS/RS when required | Must be valid and come from the right server/context |
| **Protected header `jwk`** | Proof's public key | Signature must verify, JWK must be valid and match the binding |

`htm`/`htu` protect the target request; `ath` binds the proof to a specific access token; `jti`/`iat` and nonce support replay protection. **No single field alone is sufficient to verify DPoP**.

## 4. Verifying the DPoP thumbprint: `cnf.jkt`

An introspection response for a DPoP-bound token may include:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "B64URL_SHA256_CANONICAL_PUBLIC_JWK"
  }
}
```

Meaning:

1. The AS has bound the access token to **one public key**.
2. The RS extracts the public JWK from the **verified DPoP proof**.
3. The RS computes the **JWK thumbprint** per **RFC 7638** — not an arbitrary hash of any JSON string.
4. The RS compares the computed thumbprint with `cnf.jkt` from trusted introspection.
5. If they differ, **deny** even if the proof signature itself is valid.

### 4.1. A validly signed proof can still have the wrong binding

Suppose token T issued by the AS is bound to key A:

```text
T.cnf.jkt = thumbprint(publicKeyA)
```

An attacker steals T and creates a proof using key B owned by the attacker:

```text
proof.signatureValidWith(publicKeyB) = true
thumbprint(publicKeyB) != T.cnf.jkt
```

**Conclusion: DENY.** A valid signature using an arbitrary key **does not prove it is the key bound to the token**.

### 4.2. `jkt` is not a secret

The JWK thumbprint is a **matching value** derived from the public key. It does not replace the private key and cannot be used as proof on its own. A request sending:

```http
X-Key-Thumbprint: B64URL_SHA256_CANONICAL_PUBLIC_JWK
```

is not enough to prove key possession. It may only be accepted when there is an actual validly signed proof and all other checks pass.

### 4.3. Missing or wrong-typed `cnf`

When the API requires a DPoP-bound token:

| Introspection metadata | Appropriate behavior |
| --- | --- |
| `cnf.jkt` is a valid thumbprint, matching proof | Proceed with remaining checks |
| No `cnf` | Do not grant access unless there is an equivalent trusted binding |
| `cnf.jkt` is `null` or an object | Do not grant access; schema error |
| `cnf.jkt` is a string but differs from proof key | Deny |
| Only `cnf["x5t#S256"]` is present but route requires DPoP | Do not substitute mTLS binding for DPoP |
| `active: false` even if `cnf` matches | Deny |
| `active: true` but wrong audience | Deny |

A Bearer token valid under another profile **must not be upgraded to a DPoP-bound token** merely by the client sending a DPoP proof without AS-side binding.

## 5. DPoP verification steps at the Resource Server

A strict verifier should split the work into clear steps:

1. **Extract exactly one access token** from the Authorization header according to the scheme supported by the endpoint.
2. **Retrieve the DPoP proof** and parse the JWT with size/depth/JSON-type limits.
3. **Verify the proof header**: `typ=dpop+jwt` per profile, valid public `jwk`, and allowlisted asymmetric algorithm.
4. **Verify the signature** using the public JWK in the proof; **do not** fetch keys from an arbitrary URI pointed to by the proof.
5. **Verify `htm`** matches the actual request method.
6. **Verify `htu`** matches the effective target URI per RFC 9449, stripping query/fragment and using the true external URI behind a proxy.
7. **Verify `iat`**, nonce when applicable, and `jti` replay within the allowed time window.
8. **Compute `ath`** from the request's access token, then match it against the hash value in the proof.
9. **Introspect the opaque token** with the trusted AS, authenticate the caller, and check `active` along with required metadata.
10. **Compare `cnf.jkt`** against the thumbprint of the verified public JWK.
11. **Verify audience, scope, expiration, revocation state, and object/tenant authorization**.
12. **ALLOW only** when all conditions are satisfied.

The implementation order may be optimized to avoid having the RS make expensive AS calls for obviously invalid proofs, but **none of the mandatory checks may be skipped**. While a proof is unverified, do not use claims such as `jti`, `htu`, or the public key as trusted data sources for granting access.

### 5.1. How is `ath` computed?

Idea:

```text
ath = BASE64URL_NO_PADDING(
          SHA256(ASCII(access_token_string))
      )
```

It is the **hash of the access token string itself**, not the hash of the entire `Authorization` header, not the hash of the JWT proof, and not the hash of post-introspection claims.

Example:

```text
Authorization token = opq_H7m3...
DPoP proof ath        = hash(opq_H7m3...)

Nếu attacker đổi token sang opq_Z9...
nhưng giữ nguyên DPoP proof:
    computed ath != proof.ath
    => DENY
```

`ath` prevents a proof created for token A from being reused with token B, but **does not replace** `jti` replay detection and token-key binding.

### 5.2. Checking `htu`: reverse proxies are an easy place to get wrong

Request from the external Internet:

```http
GET https://api.orders.example/v1/orders/ord-123?view=compact
```

Behind the gateway, the backend may see:

```http
GET http://orders-service.internal:8080/v1/orders/ord-123?view=compact
```

If the backend uses the **internal URI** to compare `htu` while the proof was signed for the **external URI**, it may falsely reject requests. More dangerously, if the backend trusts client-supplied `X-Forwarded-Host` or `X-Forwarded-Proto`, an attacker can make the RS validate against the wrong URI.

The right approach:

- Determine the **external effective URI** from route/trust configuration and **authenticated** gateway information.
- Have the gateway strip/overwrite untrusted client-sent forwarded headers.
- Per RFC 9449 rules, `htu` excludes query and fragment; still compare method, scheme, host, and port/path strictly per standard/profile.
- Do not use `startsWith` matching or arbitrarily ignore paths.
- If the API rewrites paths, align on the **canonical path against which proofs are created and verified**.

**Wrong**:

```javascript
const allowed = proof.htu.startsWith("https://api.orders.example");
```

`https://api.orders.example.attacker.test` is not the same host. Use an RFC-compliant DPoP library/validator rather than concatenating URI strings manually.

### 5.3. Checking timestamps

A proof whose `iat` is too old or too far in the future must be rejected according to a reasonably bounded time window defined by the RS.

```text
now = trustedUnixSeconds()
proofIat = verifiedProof.iat

if proofIat outside configuredProofAcceptanceWindow:
    DENY
```

**Do not confuse the DPoP proof's `iat` with the access token's `exp`**. A proof may only be valid for a few seconds/minutes per policy while the token lives longer. RS clocks need synchronization and only a finite clock skew allowance.

### 5.4. `jti` and the replay cache

A DPoP proof can be copied **verbatim** and replayed. The signature remains valid, `ath` still matches, and `htm` and `htu` remain correct if the request repeats to the same endpoint. Therefore, a mechanism is needed to detect already-used proofs.

A reference cache key:

```text
replayKey = trustedIssuerOrResourceContext
          + verifiedProofKeyThumbprint
          + verifiedProofJti
```

The key/cache details are designed by the RS to ensure proper RFC context; they must not rely on an **unverified** `jti` or let different issuers/clients cause collisions.

Requirements:

- Record used proofs **atomically**.
- Set a TTL sufficient to cover the **proof acceptance window**, not an infinite cache.
- Coordinate across replicas/regions if cross-node replay prevention is required.
- Apply size limits and rate limits so an attacker cannot fill the cache with random proofs.
- Do not let a cache miss on another replica become a bypass path.
- Distinguish accidental client retries resending a proof from deliberate attacker replays; either way, a repeated proof outside policy must be rejected.

One DPoP access token can be used across multiple requests, **but each request needs its own valid proof**; the token is not single-use.

## 6. DPoP nonce: adding freshness when required by the server

The AS or RS may require the client to send a server-issued **nonce** in the proof to bind the proof to a fresh challenge and assist with anti-replay/clock skew scenarios.

Illustrative diagram:

```mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant RS as Resource Server
    C->>RS: Request với token + proof chưa có nonce phù hợp
    RS-->>C: Challenge yêu cầu nonce + DPoP-Nonce header
    C->>C: Tạo proof MỚI có nonce được cấp
    C->>RS: Gửi lại request theo retry policy an toàn
    RS->>RS: Verify nonce + chữ ký + jti + htm/htu/ath
    RS-->>C: Đáp ứng nếu đủ token validity và authorization
```

The RS must:

- Verify that the nonce was issued by the **right server/context** and is still unexpired.
- Not accept self-invented nonces from the client.
- Continue checking `jti`/`iat` and binding, rather than using the nonce to replace those steps.
- Distinguish a nonce from the **AS** from a nonce of the **RS**; do not assume the two share context by default.
- Not force infinite client retries or automatically replay business operations with side effects.

**A nonce does not make a request that already had business effects idempotent.** When retrying a payment or write POST, separate safety rules are needed, such as an idempotency key.

## 7. Verifying binding with mTLS (RFC 8705)

**Mutual TLS (mTLS)** allows the client and server to authenticate each other at the TLS layer. **Certificate-bound access tokens** per RFC 8705 bind the access token to the **client certificate**. The RS needs to verify that the client presenting the token also proves ownership of the **bound certificate's private key**.

### 7.1. General flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client với cert C1 + private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Token request qua mTLS với cert C1
    AS->>AS: Xác thực/nhận cert C1 và bind token với thumbprint
    AS-->>C: Opaque access token T
    C->>RS: Bearer token T qua TLS với cert C1
    RS->>AS: Introspect token T
    AS-->>RS: active=true + cnf.x5t#S256
    RS->>RS: Verify TLS client cert + thumbprint binding
    RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    RS-->>C: 200 hoặc lỗi
```

In this model, the HTTP header can still use:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_M9q2...opaque-access-token...
```

**The additional condition lies in the mTLS channel and token confirmation**, not because the Bearer scheme itself has proof-of-possession properties. Unlike DPoP, mTLS does not require the client to send a separate DPoP proof JWT on every HTTP request.

### 7.2. Metadata `cnf["x5t#S256"]`

The introspection response may return:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-service",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "B64URL_SHA256_DER_LEAF_CERTIFICATE"
  }
}
```

`x5t#S256` is the **SHA-256 thumbprint of the DER-encoded X.509 certificate**, Base64URL-encoded without padding according to the profile format.

Concept:

```text
certificateThumbprint =
    BASE64URL_NO_PADDING(
        SHA256(DER_ENCODING(peerLeafCertificate))
    )

if constantTimeCompare(
    certificateThumbprint,
    introspection.cnf["x5t#S256"]
):
    continue validation
else:
    DENY
```

Comparing the thumbprint **differs** from comparing organization name, Subject DN, CN, or SAN. Two certificates can share the same Subject yet have different thumbprints.

### 7.3. What the RS must check simultaneously

1. The TLS connection conforms to policy; **the client certificate was actually authenticated by the handshake**, not a PEM string sent by the caller in an arbitrary header.
2. The certificate is allowed by the TLS channel's trust policy; chain, validity period, key usage, and appropriate constraints.
3. **The thumbprint of the leaf certificate in use** matches `cnf["x5t#S256"]` from trusted token metadata.
4. The token has `active: true`, correct audience, scope, expiration, and other constraints.
5. The request is permitted to read/write the specific resource under principal/tenant policy.

**Merely authenticating a valid client certificate is not enough.** The token could have been issued for certificate A while the request uses certificate B; both may be issued by a trusted CA, yet the binding is **still wrong**.

### 7.4. Distinguishing mTLS client authentication from token binding

Two closely related concepts that are not identical:

- **mTLS client authentication to the AS**: proves the OAuth client's identity when calling the token/introspection endpoint.
- **Certificate-bound access token at the RS**: the token must be presented over a channel where the client proves possession of the private key of the **exact certificate to which the token is bound**.

A client can use mTLS to authenticate to the AS without every access token it receives **by default** being certificate-bound across all profiles. Conversely, a certificate-bound token requires the RS to verify binding even though the AS already authenticated the client at issuance.

**“The AS authenticated using mTLS” does not replace “the RS must verify cert binding when the token is used”.**

## 8. mTLS when the Resource Server sits behind a reverse proxy

A common architecture:

```text
Client --mTLS--> Gateway / TLS Terminator
                        |
                        +--HTTPS/mTLS nội bộ--> Orders Service
```

The Orders backend may **not directly see** the client certificate in the external handshake, because TLS was terminated at the gateway.

There are two valid architectural approaches, depending on the trust level:

### 8.1. The gateway enforces binding and the RS trusts the verified result

The gateway:

1. Verifies the mTLS handshake and client certificate.
2. Introspects the token and checks `cnf["x5t#S256"]`.
3. Checks audience/scope per route or forwards the token/context to the RS per policy.
4. Sends **protected identity/authorization context** downstream to the backend over an authenticated path.
5. Blocks direct bypass paths to the backend.

The backend may trust the gateway's decision only when **the channel and gateway identity are authenticated**, policy is clear, and spoofed headers from the Internet have been stripped.

### 8.2. The backend checks binding using certificate details verified by the gateway

If the backend needs to check the thumbprint itself, the gateway can provide **verified client certificate details** through a trusted internal mechanism.

**Wrong**:

```http
X-Client-Cert-Thumbprint: attacker-chosen-value
X-mTLS-Verified: true
```

Any client can populate such headers itself if the gateway does not block them. The backend **must not trust** headers simply because their names include the word “Verified”.

Requirements:

- The gateway **strips/overwrites** client-supplied certificate/identity headers.
- Protect gateway→backend with **mTLS/service identity**, signed context, or an equivalent controlled mechanism.
- The backend cannot be called directly by requests bypassing the gateway.
- Forward the exact **client leaf certificate fingerprint**, without confusing it with the gateway's own certificate used to call the backend.
- Have a mechanism for policy updates and auditing when the gateway changes its trust configuration.

### 8.3. Do not confuse the two TLS connections

```text
Connection A: Client -> Gateway
  peer certificate = Client C1

Connection B: Gateway -> Backend
  peer certificate = Gateway G1
```

If the backend takes the peer certificate of **Connection B** and compares it against `cnf["x5t#S256"]` of a token bound to **C1**, the result will be wrong. It must be clear which RS verifies the binding and what the trusted certificate source is.

## 9. DPoP and mTLS must not be substituted arbitrarily

| Property | DPoP | mTLS certificate-bound token |
| --- | --- | --- |
| Presenter proof | Signed JWT proof for the HTTP request | TLS proof-of-possession of the certificate private key |
| Typical binding metadata | `cnf.jkt` | `cnf["x5t#S256"]` |
| Token presented to RS | `Authorization: DPoP ...` | Typically `Authorization: Bearer ...` over mTLS |
| Replay protection | `jti`, `iat`, `htm`/`htu`/`ath`, nonce when applicable | TLS channel/certificate binding; token can be reused across valid requests |
| Key/certificate | Client-held public/private JWK | X.509 certificate and private key |
| Proxy impact | Must determine the external URI accurately | Must preserve verified client-certificate context |
| Browser SPA | Implementable with Web Crypto but still exposed to XSS risk | Usually difficult to deploy directly in a JavaScript SPA |
| When client rotates key | May require issuing a new token bound to the new key | May require issuing a new token bound to the new certificate |
| If attacker has private key | Still risky | Still risky |

A system can support both token types, but **the RS must determine which binding type the AS actually issued** and follow the corresponding profile. Do not accept a DPoP proof as substitute evidence for an mTLS cert or vice versa, unless the AS and RS explicitly implement a new profile with equivalent security and thorough testing.

### 9.1. When introspection returns multiple confirmation methods

If the AS returns metadata with multiple fields or a custom extension, the RS must not guess “just one of the two passing is enough”. There must be an **exact contract** between AS–RS:

- Does the token require **DPoP**, **mTLS**, or both?
- If both, is the policy **AND** or a conversion permitted by the AS?
- Which `cnf` field is the authoritative source?
- How is missing/wrong-typed metadata handled?
- Is there a risk of downgrading to Bearer?

The safe default for APIs requiring a sender constraint is to **reject the token when the issued binding cannot be proven**.

## 10. Do not let binding be downgraded to Bearer

A dangerous bug:

```text
1. AS phát hành token DPoP-bound T.
2. Client gọi RS nhưng thiếu DPoP proof.
3. RS thấy thiếu proof -> "fallback" kiểm tra active/scope.
4. RS cho phép như Bearer token bình thường.
```

Steps 3–4 eliminate the entire benefit of the sender constraint.

**Correct**:

```text
Token T được AS đánh dấu DPoP-bound
AND request không có DPoP proof hợp lệ
    => DENY
```

The same applies to mTLS:

```text
T.cnf["x5t#S256"] = fingerprint(C1)
Request không có verified client certificate
    => DENY
```

Do not add flags like `skipProofOnError=true` in production to “increase availability”. Bypassing binding when the verifier errors is **failing open**, potentially letting an attacker holding only the token string gain access.

### 10.1. Distinguish public APIs from binding-required APIs

A public route that requires no token can be accessed under public policy; not every request to every endpoint should require DPoP/mTLS. However, if a protected route requires a sender-constrained token, **it must not fall through to a public path due to a parsing/proof error**.

Define policy by route/resource, not by the client's preference:

```yaml
routes:
  /orders:
    required_audience: https://api.orders.example
    required_scope: orders.read
    token_profile: dpop-bound
    require_binding: true
  /health:
    public: true
```

This is an **example configuration**, not an OAuth standard or schema for a specific gateway.

## 11. Verifying binding in the opaque introspection model

A Resource Server may need to execute:

```mermaid
flowchart TD
    A["Protected request"] --> B{"Có token đúng profile?"}
    B -->|Không| X["DENY"]
    B -->|Có| C["Lấy introspection metadata đáng tin"]
    C --> D{"active === true?"}
    D -->|Không| X
    D -->|Có| E{"Có binding metadata đúng policy?"}
    E -->|Không| X
    E -->|Có| F{"Proof/certificate đúng khóa đã bind?"}
    F -->|Không| X
    F -->|Có| G{"Freshness + replay checks PASS?"}
    G -->|Không| X
    G -->|Có| H{"aud + scope + exp hợp lệ?"}
    H -->|Không| X
    H -->|Có| I{"Được phép thao tác trên object/tenant?"}
    I -->|Không| X
    I -->|Có| J["ALLOW"]
```

**Do not confuse** introspection caller authentication with token holder proof:

- The RS authenticates itself **to the AS** to be allowed to call introspection.
- The client presenting the token must authenticate **to the RS** via DPoP or mTLS according to the binding.
- The AS returns `cnf` metadata; the RS must verify it against the **request's proof**, not against the RS's own certificate used when calling the AS.

### 11.1. DPoP introspection example

```json
{
  "active": true,
  "token_type": "DPoP",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "aud": ["https://api.orders.example"],
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "B64URL_JWK_THUMBPRINT_A"
  }
}
```

The Orders API must still check:

- Token `active: true` and correct type per contract.
- Audience contains the **exact ID** `https://api.orders.example`.
- Scope contains the **intact element** `orders.read`.
- `cnf.jkt` matches the public JWK of the verified DPoP proof.
- Proof has the right method, target URI, token hash, timestamp, nonce, and `jti`.
- The user is authorized to read the specific order, not merely possessing `orders.read`.

### 11.2. mTLS introspection example

```json
{
  "active": true,
  "client_id": "reporting-service",
  "aud": "https://api.reports.example",
  "scope": "reports.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "B64URL_CERT_THUMBPRINT_C1"
  }
}
```

The Reports API must have **verified client certificate C1** (directly or over a trusted proxy channel). Thumbprint matching is the binding check; checking only that the certificate was “issued by the company CA” is not sufficient.

### 11.3. Missing metadata must not be assumed away

Under RFC 7662, `active` is required, whereas `cnf` is not required for all tokens. Therefore, if an API route's profile requires binding and introspection omits `cnf`:

```text
active = true
cnf    = missing
route  = requires_sender_bound_token

=> DENY, contract violation or insufficient evidence
```

Do not substitute `client_id`, `sub`, or `iss` for `cnf`. Those fields describe identity/context, not proof of the current request's key.

## 12. Can a bound token be forwarded between services?

Suppose:

```text
Browser/Client -> Orders API -> Inventory API
```

The client sends a DPoP-bound access token to Orders. Orders wants to call Inventory using **that same token**.

Problems:

- The token is bound to the **client's private key**.
- Orders may **not hold the private key** to create a new DPoP proof for the Inventory URI.
- A proof signed for Orders `htu=https://api.orders.example/...` is **invalid** for the Inventory URI.
- If the backend simply copies the proof/token, Inventory must reject it when `htu`/`ath`/`jti`/binding do not match.
- For an mTLS token, Inventory needs to see the holder certificate to which the token is bound, not an arbitrary cert of Orders.

**Do not forward the user's private key or disable proof validation** to make service-to-service calls work.

One design approach:

1. Orders validates the source request and business call permission.
2. If delegation to Inventory is needed, use **OAuth 2.0 Token Exchange (RFC 8693)** when supported by the AS, or a separate authorized service-to-service grant.
3. The AS evaluates the actor/subject, Inventory audience, scope, and sender constraint of the new token.
4. Orders receives a new token **matching the audience/holder** for the call path to Inventory.
5. Inventory verifies the access token, binding, and data permissions for its request.

**Token exchange is a controlled act of issuing a new grant**, not rewriting `cnf` or the audience of an already-issued opaque token at a gateway.

### 12.1. Gateways need to know whether binding belongs to the client or backend

If TLS is terminated at the gateway or DPoP proofs are checked at the gateway, the backend needs a **verified context**, not self-asserted evidence from the browser.

The trust boundary must answer:

- Who is the **token holder** issued by the AS?
- Who actually verifies the sender proof?
- Can the backend be accessed by bypassing the gateway?
- If the gateway only forwards the token, does the backend have a way to verify the remaining binding?
- If the gateway already verified it, how does the backend authenticate that the decision came from the legitimate gateway?
- Does auditing preserve the actor/user/client chain?

## 13. Browser binding: does DPoP solve XSS?

DPoP can be implemented by an SPA using the **Web Crypto API**, where a private key is generated and can be marked **non-extractable**. That helps mitigate certain scenarios where the key is exfiltrated out of the browser.

However:

- An XSS script running in the same origin **can use the key through the APIs accessible to the application**, if an attacker controls the runtime.
- Malicious scripts can call APIs right within the session even without extracting the raw private key.
- Browser extensions with broad permissions or compromised dependencies remain risks.
- Token/cookie/session state still needs protection.
- **PKCE** protects the authorization code flow, not DPoP access token proof validation.
- DPoP does not replace XSS defenses, CSP, object authorization, or token revocation.

A **BFF** keeping OAuth tokens on the server can reduce the risk of access-token exfiltration. If the BFF is the holder of a DPoP token, **the BFF must hold the private key and sign proofs for BFF→RS requests**, rather than letting the browser generate an arbitrary substitute proof.

## 14. Key rotation, certificate rotation, and old bindings

A sender-constrained token is linked to a **specific key/certificate**. If the client rotates keys before the token expires, the old token does not automatically transfer to the new key.

### 14.1. DPoP key rotation

```text
Token T1:
    cnf.jkt = thumbprint(key A)

Client chuyển sang key B:
    DPoP proof ký bằng B
    thumbprint(key B) != thumbprint(key A)

=> T1 + proof(B) bị từ chối
```

To continue accessing resources, it is usually necessary for the **AS to issue a new access token** bound to key B via an allowed flow. Do not edit `cnf.jkt` in cache or client-side token metadata to “match” B.

### 14.2. mTLS certificate rotation

```text
Token T1:
    cnf["x5t#S256"] = thumbprint(certificate C1)

Client renew cert C2:
    thumbprint(C2) != thumbprint(C1)

=> T1 dùng qua cert C2 bị từ chối
```

Even if C1/C2 share the same Subject DN or public key under a renewal procedure, **the certificate thumbprint may differ**. With certificate-bound tokens, plan to **issue new tokens bound to C2**, shift traffic, and revoke old tokens/certs per policy.

### 14.3. When an old key/certificate is compromised

If **private key A is compromised**, an attacker can create valid proofs for tokens bound to A. In that case, merely keeping old tokens until `exp` is not an adequate security measure if risk is high. Required actions:

1. Revoke tokens/grants bound to key A according to AS capabilities.
2. Disable/key-block certificate A at the trust layer if using mTLS.
3. Provision key/cert B in a trusted environment.
4. Issue new tokens bound to B with minimal scope/audience.
5. Invalidate the introspection cache or apply an authoritative deny policy.
6. Verify that the RS stops accepting token/key A within the target timeframe.

**Key rotation does not equal token revocation.** The two lifecycles must be coordinated separately.

## 15. Introspection caching must not cache “proof valid forever”

Caching helps reduce how often the RS queries the AS. However, there are two distinct layers of information:

| Layer | What can be cached? | What must be checked for a new request |
| --- | --- | --- |
| **Token metadata** | `active`, `aud`, `scope`, `exp`, `cnf` within a finite TTL | Token still valid, resource permissions, and policy |
| **DPoP proof replay state** | Used `jti`, nonce/replay context | New signature/proof, freshness, no duplicate |
| **mTLS session/connection state** | TLS session authenticated per stack mechanism | Correct client cert binding for the current request/token |
| **Local deny/revocation state** | Tokens/keys blocked by AS or policy | Deny must take precedence over cached allow |
| **Object authorization** | User/tenant/resource relationships per policy | Permission check on the requested resource |

A DPoP token can be used multiple times, so **caching token metadata** can be useful. However, **you must not cache “token A once had a valid DPoP proof” and skip proof verification on subsequent requests**.

### 15.1. Metadata TTL must not exceed expiration

If `exp` is returned by introspection:

```text
timeRemaining = max(0, exp - now - smallClockSkewMargin)
metadataPositiveTtl = min(configuredMaxTtl, timeRemaining)
```

If the AS does not return `exp`, use a finite TTL per contract or do not cache results on sensitive endpoints. **Do not extend the cache to keep an expired sender-constrained token active**.

### 15.2. Cache key and context

An example:

```text
introspectionCacheKey =
    HMAC(cacheSecret, opaqueAccessToken)
    + trustedIssuerNamespace
    + introspectionCallerOrResourceContext
```

If the AS returns different metadata depending on the introspection caller/audience, the cache must isolate context appropriately. Do not log raw Bearer/DPoP tokens or full proofs in monitoring.

For the DPoP proof replay cache, do not put the entire proof JWT as a metric label. Use thumbprint, `jti`, and protected context with an appropriate TTL.

### 15.3. Revocation must take precedence over cached active state

If the AS revokes token T while the RS still caches `active: true`, the token may continue to be accepted until TTL expiration without invalidation. For bound tokens, an adversary who **also possesses the key** can still exploit that window.

If an authoritative deny overlay or revocation events exist, the RS must prioritize **newer denies** over cached allows. Do not let a late-arriving stale active introspection response “revive” a revoked token.

## 16. Fail closed when binding is missing or the AS is unavailable

Failure cases must be distinguished:

| Situation | Interpretation | Security behavior |
| --- | --- | --- |
| Introspection `active: false` | Token is inactive | Deny |
| Introspection `active: true`, missing `cnf`, but route requires binding | Missing binding evidence | Deny |
| DPoP proof missing or invalid signature | Key possession not proven | Deny |
| DPoP `ath` does not match token | Proof is not bound to the sent token | Deny |
| DPoP `htu`/`htm` mismatch | Proof was not created for the request | Deny |
| DPoP proof `jti` already used | Proof replay | Deny per policy |
| DPoP proof too old or wrong nonce | Freshness not met | Deny/challenge per protocol |
| mTLS cert unauthenticated | Certificate holder not proven | Deny |
| mTLS cert valid but thumbprint differs from `cnf` | Token bound to a different cert | Deny |
| AS introspection timeout and no valid cache | No trusted token metadata | Do not grant access; dependency error |
| AS returns HTTP 401 for introspection caller | RS→AS authentication error, not proof of inactive token | Do not grant access; handle integration |
| Valid binding but wrong audience/scope | Token unsuitable for route/permission | Deny |
| Valid binding, active token, but wrong tenant | No permission on resource | Deny |

**Fail closed** means not granting access without complete evidence. It does not require returning **401 for every error**: for dependency outages preventing introspection, **503 Service Unavailable** may be appropriate; for invalid tokens, **401** is typical; insufficient scope typically uses **403** per RFC 6750.

### 16.1. Error codes and challenges

Example of a token rejected by the RS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Under the DPoP profile, **the authentication scheme and challenge** must follow RFC 9449/application contract; do not assume returning a Bearer challenge is sufficient for a DPoP client.

Example of insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

The lines above illustrate a generic Bearer error. An RS using DPoP needs to return an appropriate **DPoP scheme** challenge when requiring the DPoP profile. Do not mix challenges/validation systems in a way that causes clients to self-downgrade.

### 16.2. Do not “retry with Bearer” when DPoP fails

When a client receives an error due to a missing nonce or invalid proof:

- If the server requires a nonce, it may create a new proof with the right nonce and retry **per policy**.
- Do not resend the same token with `Authorization: Bearer` to bypass DPoP.
- Do not retry operations with side effects without determining whether the previous request was already processed.
- If the key is lost or token binding does not match, the client must obtain a **new token for the current key**, not modify `cnf`.

## 17. Pseudocode for verifying a DPoP-bound opaque token

Example Resource Server logic, independent of any specific library:

```text
function authorizeDpopOpaqueRequest(request, routePolicy):
    token = parseSingleAuthorizationToken(request, scheme="DPoP")
    if token missing or malformed:
        return DENY_INVALID_TOKEN

    proofRaw = request.header("DPoP")
    if proofRaw missing or oversized:
        return DENY_INVALID_PROOF

    proof = parseSignedJwtWithSizeAndTypeLimits(proofRaw)
    if proof.typ != "dpop+jwt":
        return DENY_INVALID_PROOF
    if proof.algorithm not in approvedAsymmetricAlgorithms:
        return DENY_INVALID_PROOF
    if proof.publicJwk is not valid public signing key:
        return DENY_INVALID_PROOF

    if !verifyProofSignature(proof, proof.publicJwk):
        return DENY_INVALID_PROOF

    if proof.htm != request.effectiveMethod:
        return DENY_INVALID_PROOF
    if !rfc9449HtuMatches(proof.htu, trustedExternalUri(request)):
        return DENY_INVALID_PROOF
    if !iatWithinAllowedWindow(proof.iat):
        return DENY_INVALID_PROOF
    if routePolicy.nonceRequired && !validServerNonce(proof.nonce):
        return DENY_OR_NONCE_CHALLENGE

    expectedAth = base64urlSha256OfAsciiToken(token)
    if !constantTimeEquals(expectedAth, proof.ath):
        return DENY_INVALID_PROOF

    thumbprint = rfc7638JwkThumbprint(proof.publicJwk)

    tokenInfo = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAsIssuerAndCallerContext
    )
    if tokenInfo unavailable:
        return DENY_DEPENDENCY_ERROR

    if tokenInfo.active is not exactly boolean true:
        return DENY_INVALID_TOKEN
    if tokenInfo.cnf.jkt missing or malformed:
        return DENY_INVALID_TOKEN
    if !constantTimeEquals(thumbprint, tokenInfo.cnf.jkt):
        return DENY_BINDING_MISMATCH

    if !audienceContainsExact(tokenInfo.aud, routePolicy.audience):
        return DENY_INVALID_TOKEN
    if !scopeContainsExact(tokenInfo.scope, routePolicy.requiredScope):
        return DENY_INSUFFICIENT_SCOPE
    if !tokenTimeAndRevocationStateValid(tokenInfo):
        return DENY_INVALID_TOKEN

    if !distributedProofReplayStore.atomicCheckAndRecord(
        thumbprint,
        proof.jti,
        configuredProofAcceptanceTtl
    ):
        return DENY_REPLAY

    principal = buildVerifiedPrincipal(tokenInfo)
    if !objectPolicyAllows(principal, request.resource):
        return DENY_RESOURCE

    return ALLOW
```

**This is conceptual pseudocode**, not a production-ready implementation. Note:

- The ordering of **recording `jti`** and performing related authorization checks is a policy decision. A proof already accepted for processing should not be freely reusable just because a downstream step returned an error.
- In production, use a standard-compliant DPoP library that defends against parser ambiguity, enforces size limits, and handles canonicalization.
- `cnf.jkt` may be optional in a normal introspection response; this example **requires** it because the route is DPoP-bound.
- `jti` must be validated for type and size before being used as a cache key.
- If the replay store loses connectivity, do not assume the proof has never been used; **fail closed** or apply an equivalent security policy.
- Routes must still be protected against BOLA and HTTP methods with side effects.
- Sender proof is not a way to decide whether a user has permission on `ord-123`.

## 18. Pseudocode for verifying an mTLS-bound opaque token

```text
function authorizeMtlsBoundOpaqueRequest(request, routePolicy):
    token = parseSingleBearerToken(request)
    if token missing:
        return DENY_INVALID_TOKEN

    tlsIdentity = trustedTlsTerminationContext(request)
    if tlsIdentity missing:
        return DENY_MISSING_CLIENT_CERT

    if tlsIdentity.clientCertWasNotVerified:
        return DENY_INVALID_CLIENT_CERT

    leafCert = tlsIdentity.verifiedClientLeafCertificate
    actualThumbprint = base64urlSha256(derEncode(leafCert))

    tokenInfo = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAsIssuerAndCallerContext
    )

    if tokenInfo unavailable:
        return DENY_DEPENDENCY_ERROR
    if tokenInfo.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    expectedThumbprint = tokenInfo.cnf["x5t#S256"]
    if expectedThumbprint missing or malformed:
        return DENY_MISSING_BINDING
    if !constantTimeEquals(actualThumbprint, expectedThumbprint):
        return DENY_BINDING_MISMATCH

    if !audienceContainsExact(tokenInfo.aud, routePolicy.audience):
        return DENY_INVALID_TOKEN
    if !scopeContainsExact(tokenInfo.scope, routePolicy.requiredScope):
        return DENY_INSUFFICIENT_SCOPE
    if !tokenTimeAndRevocationStateValid(tokenInfo):
        return DENY_INVALID_TOKEN

    principal = buildVerifiedPrincipal(tokenInfo)
    if !objectPolicyAllows(principal, request.resource):
        return DENY_RESOURCE

    return ALLOW
```

The `trustedTlsTerminationContext` condition must ensure the backend receives the **real certificate verified on the right client→gateway connection**. If the backend simply accepts `X-Client-Cert` without a trust boundary, all subsequent logic can be bypassed.

## 19. Common implementation mistakes when verifying binding

**Mistake 1 — Checking only `active: true`.** For sender-constrained tokens, active is only a status condition. The RS must also verify the proof/certificate and match `cnf`.

**Mistake 2 — Reading `cnf` directly from the opaque string.** An opaque token is not a JWT with claims for the RS to parse directly. Obtain metadata via introspection/authoritative sources.

**Mistake 3 — Accepting a DPoP proof signed by any key.** A valid signature with key B does not prove the token is bound to B. The proof key's thumbprint must match `cnf.jkt`.

**Mistake 4 — Not checking `ath`.** An attacker could pair a proof with another token. `ath` must hash **the token being presented**.

**Mistake 5 — Not checking `htm` and `htu`.** A proof for GET Orders must not be usable for POST Billing or a different URI.

**Mistake 6 — Checking only `jti` without a replay store.** The mere presence of `jti` in the JWT does not prevent replay on its own. Atomic check-and-record within an appropriate timeframe is required.

**Mistake 7 — Each replica uses its own replay cache while promising region-wide anti-replay.** An attacker can replay the same proof to another replica. Ensure distributed coordination according to the threat model.

**Mistake 8 — Trusting `jku`/`x5u` from the JWT proof.** Do not load keys from an attacker-specified address, preventing key substitution/SSRF.

**Mistake 9 — Taking `htu` from unauthenticated forwarded headers.** Attackers can manipulate the target URI that the verifier trusts.

**Mistake 10 — Checking only mTLS CA trust.** Certificates A and B may both be issued by the CA, but a token bound to A must not be usable with B.

**Mistake 11 — Using the proxy's cert instead of the client's cert.** TLS termination changes the peer certificate seen by the backend. A proper verified client cert context is required.

**Mistake 12 — Allowing Bearer fallback when DPoP/mTLS is missing.** This is a direct downgrade that eliminates the sender constraint.

**Mistake 13 — Caching proof results per token.** Proofs must be verified for each new request; caching token metadata does not make a previous request's proof valid for subsequent requests.

**Mistake 14 — Token bound to key A while the client has rotated to B.** A new token bound to B is required; do not edit `cnf` on the client/RS.

**Mistake 15 — Allowing reads of any resource because sender proof is valid.** The token must still have the right audience/scope and the principal must have object/tenant permissions.

**Mistake 16 — Bypassing binding when the AS loses connectivity.** Missing trusted `cnf` metadata must fail closed; do not treat an outage as Bearer mode.

**Mistake 17 — Using introspection HTTP status as `active`.** HTTP 200 can contain `active: false`; parse the boolean with strict typing.

**Mistake 18 — Revoking a token while the RS caches active past expiry/invalidation.** Binding does not replace revocation; TTL/invalidation and measuring revoke-to-deny are required.

**Mistake 19 — Protecting against token replay while forgetting business request replay.** A valid proof does not prevent a client from intentionally submitting two separate transactions; the API needs idempotency/transaction safeguards.

**Mistake 20 — Using a multi-audience token and skipping the audience check.** A valid key proof does not grant access across every RS; each RS must match its exact audience.

## 20. Test matrix: valid, invalid, and replayed bindings

| Test case | Expected result |
| --- | --- |
| Opaque token `active: true` but no binding, route requires DPoP | Deny |
| DPoP-bound token, proof uses correct private key A | Continue other checks |
| DPoP-bound token A, proof signed with key B | Deny binding mismatch |
| DPoP proof signature tampered | Deny |
| DPoP proof missing valid `jwk` | Deny |
| DPoP header `alg=none` or symmetric violating profile | Deny |
| DPoP proof wrong `typ` | Deny per profile |
| DPoP proof `htm=POST` on GET request | Deny |
| DPoP proof `htu` for Orders on Billing request | Deny |
| DPoP proof `htu` different host using spoofed prefix | Deny |
| DPoP proof `htu` has different path from actual API | Deny |
| DPoP proof created for external URL but backend compares internal URL | Test detects proxy misconfiguration |
| Attacker sends fake `X-Forwarded-Host` | Header does not alter the URI used by the trusted verifier |
| DPoP `ath` hashes token A, request carries token B | Deny |
| DPoP `ath` computed from Authorization header instead of token | Test detects mismatch |
| DPoP proof `iat` too old/too far in future | Deny per window |
| Self-generated client DPoP nonce | Deny |
| DPoP client receives nonce challenge and creates new proof | May accept if other conditions pass |
| DPoP client retries same proof `jti` | Deny repeated proof |
| One access token used with multiple distinct valid `jti` proofs | Do not treat access token reuse as replay by default |
| Duplicate DPoP proof across two replicas | Shared replay state blocks per threat model |
| Replay store outage on route requiring anti-replay | Do not fail open |
| DPoP token sent with Bearer scheme | Do not downgrade, deny |
| RS receives DPoP proof for a non-DPoP-bound token | Do not automatically treat token as valid sender-bound |
| mTLS token bound to cert C1, request presents C1 properly | Continue other checks |
| mTLS token bound to cert C1, request presents cert C2 | Deny |
| Cert C2 shares Subject with C1 but has different thumbprint | Deny |
| mTLS cert fails chain/trust verification | Deny |
| mTLS token sent without client certificate | Deny |
| Backend receives spoofed `X-Client-Cert` from browser | Do not trust unauthenticated header |
| Gateway forwards exact cert fingerprint via authenticated context | RS verifies thumbprint per trust policy |
| Backend takes gateway cert G1 instead of client C1 | Test detects and blocks |
| Client rotates DPoP key A→B but uses token bound to A | Deny, require new token bound to B |
| Client rotates mTLS cert C1→C2 while token still bound to C1 | Deny, issue new token per policy |
| Active DPoP/mTLS token with Billing audience sent to Orders | Deny |
| Active DPoP/mTLS token with right aud but missing scope | Deny operation |
| Valid token binding, right aud/scope, but wrong tenant | Deny object access |
| AS introspection returns `active: false` | Deny even if proof is valid |
| AS introspection HTTP 200, missing `active` | Deny |
| AS introspection timeout, metadata cache expired | Do not grant access |
| AS introspection timeout, valid unexpired cache in right context | Handle per policy only, still verify proof/cert |
| Introspection returns `cnf.jkt` as number/null | Do not grant access when DPoP is required |
| Introspection returns `cnf["x5t#S256"]` with wrong type | Do not grant access when mTLS is required |
| Introspection metadata revoked while active cache is stale | Deny overlay/invalidation takes precedence |
| Token has 5 seconds left, configured cache TTL is 60 seconds | TTL does not exceed `exp` |
| DPoP-bound token string leaked but attacker lacks private key | RS rejects invalid proof |
| DPoP private key also leaked | Incident policy revokes token/key; do not rely on old binding |
| mTLS private key leaked | Incident policy revokes token/cert, reissues |
| Multi-audience token Orders+Inventory, valid proof | Each RS still checks aud/scope |
| BFF forwards Orders DPoP proof to Inventory | Reject mismatched `htu`/binding |
| Token exchange issues new token for Inventory | Inventory verifies new binding/token per policy |
| Replay an already-succeeded payment POST | Business idempotency prevents duplicate transaction |
| Logs/traces contain raw DPoP/Bearer token or private key | Security check detects and eliminates |

Tests should run against **real APIs** with gateways, multiple replicas, AS timeouts, clock simulation, DPoP nonces, and key rotation. Checking `cnf.jkt` in isolation inside a JSON object does not prove the system enforces binding properly.

### 20.1. Some important boundary tests

**Test A — Pairing a valid proof from another token**

```text
AS cấp token T_A bind key A.
Client tạo proof P_A với ath(T_A).
Attacker dùng T_B cùng P_A.

Expected: ath mismatch hoặc cnf mismatch => DENY.
```

**Test B — DPoP proof reused across two instances**

```text
Replica 1 nhận proof P (jti=J), ghi replay record.
Replica 2 nhận lại P (cùng key, J, URI, thời gian).

Expected: DENY trên replica 2 nếu threat model yêu cầu anti-replay phân tán.
```

**Test C — mTLS cert with a different thumbprint**

```text
AS cấp T bound to thumbprint(C1).
RS nhận T với cert C2 hợp lệ do cùng CA cấp.

Expected: DENY vì thumbprint(C2) != thumbprint(C1).
```

**Test D — Introspection outage**

```text
RS nhận T + proof P hợp lệ.
AS timeout, RS không có metadata cnf/active còn hạn.

Expected: không cho phép request.
```

**Test E — Token revoked while cache is active**

```text
RS cache active=true và cnf.jkt=A.
AS revoke T; deny event tới RS.
Client trình T với proof(A) mới.

Expected: DENY dù proof binding đúng, vì token đã revoke.
```

## 21. Observability model for token binding

Useful signals:

- **Binding mismatch count** by issuer, client, audience, and route.
- **DPoP invalid signature, invalid `ath`, wrong `htm`/`htu`**.
- **DPoP replay cache hit/miss**, duplicate `jti` count, and distributed state errors.
- **DPoP nonce challenge/retry success** per RS.
- **mTLS certificate thumbprint mismatch** and TLS handshake failures per route.
- **Missing/invalid-type `cnf` metadata** from introspection.
- **Sender constraint downgrade attempts**: DPoP token presented as Bearer, missing proof.
- **Introspection cache TTL, stale responses, revoke-to-deny latency**.
- **Token binding failures after key/cert rotation**, helping detect out-of-sync rollouts.
- **Audience/scope/object authorization failures** after a valid proof.
- **Count of requests through gateway bypass paths** or with untrusted identity headers.

Auditing should record a **secure HMAC token fingerprint**, issuer, client ID, error code, key/thumbprint ID as needed, timestamp, and operation ID. **Do not log raw access tokens, refresh tokens, private keys, full DPoP proof JWTs, or certificate private keys**. Collect IP and device data in accordance with appropriate purpose, retention, and privacy controls.

### 21.1. Distinguishing replay alerts from misconfiguration

- Mass DPoP `htu` mismatches after reverse proxy changes may be an **incorrect external URL configuration**, not an attack.
- mTLS thumbprint mismatches after certificate renewal may occur because the client **rotated the cert without obtaining a new token**.
- Missing `cnf` after an AS upgrade may be an **introspection/profile contract error**.
- Duplicate `jti` after client retries may be a **retry bug** or an attacker replay.

Even when misconfiguration is likely, **the API path must still reject invalid proofs** while operations resolve the root cause; never bypass binding just to reduce alerts.

## 22. Secure binding verification design checklist

1. **Identify the token profile**: pure Bearer, DPoP-bound, or mTLS certificate-bound; do not “guess” from client-sent headers.
2. **AS binds token at issuance**: create/record trusted confirmation metadata; only return results the RS can verify.
3. **Opaque RS must introspect** or use an authoritative state source; do not parse the token to extract `cnf`.
4. **Verify `active` is boolean true**, correct audience, scope, expiration, and revocation status.
5. **DPoP:** verify protected header `typ`, `alg`, public JWK, signature, and thumbprint per RFC 7638.
6. **DPoP:** compare `cnf.jkt` against the proof key; missing binding means deny on required routes.
7. **DPoP:** verify `ath` of the access token, `htm`, `htu`, `iat`, and nonce as required.
8. **DPoP:** enforce `jti` replay detection with TTL, atomicity, and distribution matching the threat model.
9. **mTLS:** verify the exact client certificate in the handshake, compute `x5t#S256` from the DER leaf cert, and compare against `cnf`.
10. **Proxy:** preserve trusted external URI/verified client cert context; block spoofed headers and backend bypasses.
11. **No downgrade:** sender-constrained tokens missing proof/cert must not fall back to Bearer.
12. **Sender constraint differs from authorization:** continue checking tenant/owner/ACL/BOLA.
13. **Metadata cache does not cache proof success permanently:** verify proof/cert on every request per profile.
14. **Finite cache TTL:** do not exceed `exp`, meet revocation targets; newer denies take precedence over stale active state.
15. **AS outage must fail closed:** do not use introspection results that lack `cnf` or are expired.
16. **Key/cert rotation must be paired with token reissuance** if the binding changes.
17. **Service-to-service delegation:** do not forward wrong-target proofs/keys; use token exchange/separate credentials per policy.
18. **Browser threat model:** DPoP non-extractable keys do not eliminate XSS; consider BFF where appropriate.
19. **Restrict log privileges and data:** do not output tokens/keys; log fingerprints and error codes with access control.
20. **Negative testing:** different mTLS cert, DPoP proof with different key, wrong URI/method/ath, multi-replica replay, AS errors, and revoked tokens.

**Conclusion:** **Verifying binding** is the step that ensures **the party presenting a token actually proves ownership of the key/certificate to which the access token is bound**. With **opaque access tokens**, the RS must retrieve binding metadata from **introspection/a trusted source**, then check it against the **DPoP proof** (`cnf.jkt`, signature, `ath`, `htm`/`htu`, `iat`, `jti`, and nonce) or **mTLS client certificate** (`cnf["x5t#S256"]`). A valid proof **does not automatically make a token active**, and an active token **does not automatically make a proof valid**. Audience, scope, expiration, revocation, and resource permissions must be checked simultaneously, while preventing downgrades, replays, and proxy/caching bugs with **fail closed** mechanisms.

### Reference standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client, Authorization Server, Resource Server, and access tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token presentation and Resource Server errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` and metadata of opaque access tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and `cnf["x5t#S256"]`.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof, `cnf.jkt`, `htm`, `htu`, `ath`, nonce, and replay checks.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** standard thumbprint calculation for a public JWK.
- **RFC 7515 — JSON Web Signature (JWS):** signature and protected header of JWT proofs.
- **RFC 7517 — JSON Web Key (JWK):** JWK/JWKS public key format.
- **RFC 7519 — JSON Web Token (JWT):** claims and timestamps in JWT proofs.
- **RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs):** `cnf` confirmation claim.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens before expiration.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing a token suitable for a new delegation path.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** restricting access tokens to a target audience/resource.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth 2.0 security recommendations, sender-constraining, and token management.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** object-level authorization in APIs.
