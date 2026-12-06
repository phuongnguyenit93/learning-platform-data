# Proof of Possession

**Proof of possession (PoP)** is an authentication principle according to which the party presenting a credential not only **knows or holds the token string** but must also **prove possession of a cryptographic key** that has been bound to that credential. In OAuth 2.0 systems, this mechanism is commonly called a **sender-constrained access token**: the token can only be used when the request is accompanied by proof from **the exact party that possesses the key or certificate bound by the Authorization Server (AS)**.

This is the fundamental difference from a **bearer token**: a copied bearer token can be presented again by another party if the token is still active and has appropriate permissions. With properly designed PoP, **exposing the access token string alone is not enough**; an attacker also needs the corresponding private key or the ability to use that key.

In the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, we learn how to build a system to verify **opaque access tokens** via **introspection**, while managing scope, audience, expiry, revocation, caching, and fault tolerance. PoP adds an independent condition: **the Resource Server (RS) must verify the token and proof of key possession on the current request**. This lesson belongs to the **Token binding** chapter, going deep into the concepts, protocols, and trust boundaries of PoP, rather than viewing it merely as an anti-replay technique.

> **Key principle:** **A valid token does not by itself prove that the sender is the key owner.** Once the AS has issued a PoP-bound access token, the RS must not skip PoP verification or downgrade it to Bearer simply because token introspection returns `active: true`.

## 1. What problem does PoP solve that bearer tokens do not?

Suppose the AS issues an opaque access token **T-orders** to `inventory-worker`, having:

```json
{
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "expires_at": "2026-12-05T10:15:00Z",
  "state": "active"
}
```

This is **illustrative internal metadata**, not a payload that can be decoded from an opaque token.

If T-orders is a **plain Bearer access token**, a party that collects the token from logs, client storage, or a misconfiguration can try:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_TOrders
```

When the RS verifies the token, it can know that the token is still active, matches the audience, and has sufficient scope. However, **the bearer token itself has no cryptographic proof that this request originates from the client to which the token was issued**. If the data policy allows the token's subject to read orders, an attacker can exploit those permissions.

PoP mitigates this risk by **binding token T-orders to a public key K-public or certificate C**. The sender must prove the ability to use the corresponding private key K-private:

| What the sender holds | Plain Bearer | PoP-bound access token |
| --- | --- | --- |
| Only the **T-orders string** | Can attempt access while the token is valid | **Not sufficient** if the RS checks binding properly |
| T-orders + **corresponding private key** | Can access | Can generate valid proof; PoP does not prevent this |
| T-orders + an **old proof** | Can access using the token | Old proof must be prevented from replay by the mechanism and freshness policy |
| Only the client's public key | Irrelevant | Cannot forge a new signature matching the private key |
| Ability to control code inside the legitimate client | Can use the token | Can abuse the client to sign proofs even if the key is non-exportable |

**PoP is not a method for verifying human identity**, nor does it replace user login/consent. It proves **the ability to use a private key**, while the AS must decide **which authorization context that key belongs to**.

## 2. Four components that make up a proper PoP model

An effective PoP design requires all four elements:

1. **Sender's key/certificate:** the client holds the private key; the public key or certificate can be known by the verifier.
2. **AS binding decision:** the AS issues the token and binds the token to a verified public key/certificate, rather than simply accepting self-asserted key information from the client and trusting it by default.
3. **Proof of key usage when calling the API:** a signed proof JWT or an authenticated mTLS handshake, bound to the **current request**.
4. **RS decision:** the RS compares the request proof against the **binding metadata from the AS**, then checks audience, scope, expiry, revocation, and record permissions.

```mermaid
flowchart LR
    K["Private key ở client"] --> P["Proof trên request hiện tại"]
    A["Authorization Server"] --> T["Opaque access token T1"]
    A --> C["Binding metadata: cnf"]
    T --> RS["Resource Server"]
    P --> RS
    C --> RS
    RS --> D{"Token active + proof hợp lệ + binding khớp?"}
    D -- "Không" --> X["Từ chối"]
    D -- "Có" --> Z["Kiểm audience, scope, object authorization"]
```

**Important design point:** the public key in the **proof** is not necessarily the key that the AS approved for the token. If the RS only sees that “the proof has a valid signature from some key,” an attacker can **generate their own key** and sign a proof for a stolen token. There must be a **step comparing the key in the proof with the key that the AS bound to the token**.

## 3. How does PoP differ from audience, scope, expiration, and session?

| Control | Question it answers | Can PoP replace it? |
| --- | --- | --- |
| **Trusted Issuer/AS** | Who issued the token? | **No** |
| **`active`/expiry/revocation** | Is the token still valid? | **No** |
| **Audience (`aud`)** | Which API is the token meant for? | **No** |
| **Scope (`scope`)** | What types of actions are allowed? | **No** |
| **Object/tenant permissions** | Does the subject have permission on the specific record? | **No** |
| **PoP/key binding** | Does the request have proof of using the private key bound to the token? | **Not replaced by the layers above** |
| **Business idempotency** | Do two valid requests cause two unintended effects? | **No** |

For example, a client with a valid private key and a token with `aud=orders-api`, `scope=orders.read` still **cannot modify orders** merely because the proof is valid. On the other hand, a `GET /orders/42` request with an appropriate scope but without a proof must still be rejected if the token is sender-constrained.

**Do not treat IP, User-Agent, a request-declared hostname, or a self-set cookie as cryptographic PoP.** These signals can change, be spoofed, or be shared via NAT or proxies; they do not prove private-key possession.

## 4. Two common PoP mechanisms in OAuth 2.0

Two directly related standards:

- **DPoP — RFC 9449:** the client signs a **DPoP proof JWT** for the request; the AS associates the access token with the **JWK thumbprint (`jkt`)** of the public key.
- **OAuth mTLS — RFC 8705:** the client proves private key possession via **mutual TLS**; the AS binds the access token to the **SHA-256 thumbprint of the client certificate**.

| Criterion | DPoP | mTLS certificate-bound |
| --- | --- | --- |
| Primary proof | **JWT proof** signature for the HTTP request | **TLS client certificate** and authenticated TLS handshake |
| Binding in token/metadata | `cnf.jkt` | `cnf["x5t#S256"]` |
| HTTP header carrying the token | `Authorization: DPoP <token>` | Usually `Authorization: Bearer <token>`, but the token is still certificate-bound |
| Accompanying proof | `DPoP: <proof-jwt>` header | TLS handshake proof; no DPoP JWT needed |
| Operational challenges | JOSE/JWK, `iat`, `jti`, `ath`, nonce, URL canonicalization, replay store | PKI/certificates, TLS termination, propagating identity from gateway to RS |
| When only the access token is exposed | Not sufficient without the private key and a valid proof | Not sufficient without the private key/certificate |
| If the private key is exposed | Binding does not prevent unauthorized use | Binding does not prevent unauthorized use |

**Note:** mTLS **client authentication at the token endpoint** does not by itself mean every access token the AS issues is **certificate-bound**. The AS must **issue the token with binding metadata**, and the RS must **verify the cert when the token is used**. Similarly, a client sending a DPoP proof when requesting a token is not enough if the RS ignores `cnf.jkt`.

## 5. PoP at the Authorization Server: binding is established at token issuance

When a client requests an access token:

1. The AS authenticates the client if required by the grant/client type, and checks the authorization code/PKCE, refresh token, or corresponding grant.
2. The AS verifies **proof of key possession** according to the registered method: a DPoP proof for the token endpoint or a client certificate over TLS.
3. The AS checks **grant, scope, audience/resource, subject, consent, policy, and TTL** conditions.
4. The AS generates a random opaque access token using a CSPRNG.
5. The AS stores the binding such as `cnf.jkt` or `cnf.x5t#S256` together with **trusted** token metadata; the write must succeed before returning the raw token.
6. The AS returns the token response with the **`token_type` matching the method** and without leaking the private key.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client giữ private key K1
    participant AS as Authorization Server
    participant DB as Opaque token store
    participant RS as Resource Server
    C->>AS: OAuth grant + DPoP proof / mTLS certificate
    AS->>AS: Kiểm client/grant, proof sở hữu khóa, scope/audience
    AS->>DB: Ghi fingerprint token, cnf của K1, exp, revoke state
    DB-->>AS: Commit thành công
    AS-->>C: Opaque token T1 ràng buộc K1
    C->>RS: T1 + PoP proof trên request mới
    RS->>AS: Introspect T1 (RS được xác thực)
    AS-->>RS: active, aud, scope, exp, cnf
    RS->>RS: Proof key khớp cnf? Request/TTL/scope/quyền đúng?
    RS-->>C: Cho phép hoặc từ chối
```

**Never let the client decide the final binding using `X-Token-Cnf` or a self-declared `jkt` parameter that the AS has not verified.** When the RS needs PoP metadata, the AS and RS must have a **contract to publish `cnf`** via introspection or another protected verification channel.

## 6. PoP with opaque tokens: where binding is stored and the RS's source of trust

Example record in the AS-side token store:

```json
{
  "lookup_key": "hmac_sha256_fingerprint_example",
  "grant_id": "grant-demo-52",
  "client_id": "inventory-worker",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "binding_method": "dpop",
  "confirmation": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

This is an **example internal schema**, not content encoded inside the raw opaque token. `lookup_key` can be an HMAC fingerprint used to look up the token without storing the raw bearer secret. An opaque token does not need to carry a JWK, scope, or audience in a client-decodable form.

An introspection response for an RS authorized to access binding metadata might look like:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

**RFC 7662 only requires `active`** in a valid introspection response; `aud`, `scope`, `exp`, and binding metadata are **information defined by extensions/contracts**. If an RS protects an endpoint with PoP and the AS does not provide `cnf` or equivalent trusted binding evidence, the RS **must not** default that token to plain bearer or blindly trust a client-declared public key.

**The necessary condition at the RS** is comparing *two independent sources*:

- **Source 1:** the token's binding metadata **confirmed by the AS** via introspection or a protected source.
- **Source 2:** the key/certificate that the sender has **proven it possesses on the current request**.

Only when the two sources **match** is PoP actually enforced.

## 7. DPoP: a proof JWT distinct from the access token

For DPoP, the client generates an **asymmetric** key pair. The public key can be placed in the proof's JOSE header; the private key used to sign the proof **must never be sent**.

Header of a DPoP proof JWT (sample without real keys):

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

Proof payload when using an access token at the RS:

```json
{
  "jti": "proof-id-7f2a-example",
  "htm": "GET",
  "htu": "https://orders.example.test/v1/orders/42",
  "iat": 1796460000,
  "ath": "BASE64URL_SHA256_OF_RAW_ACCESS_TOKEN"
}
```

The values above only illustrate structure and do not form a valid JWT. When the server requires a **nonce**, the proof also needs a valid `nonce` claim.

| DPoP Field | Meaning in PoP | Verification step at the RS |
| --- | --- | --- |
| **Signature** | Sender uses the private key corresponding to the public JWK | Verify signature/allowed algorithm, reject `alg=none` |
| **`typ`** | Distinguishes the proof from an ordinary JWT | Require proof type `dpop+jwt` |
| **`jti`** | Unique ID of the proof | Detect replayed proofs within the acceptance window |
| **`htm`** | HTTP method the proof is intended for | Match the request method; do not allow a GET proof to be used for POST |
| **`htu`** | Target HTTP address the proof is intended for | Match canonical URI per RFC 9449, excluding query/fragment |
| **`iat`** | Time the proof was created | Check freshness, bounded clock skew |
| **`ath`** | Hash of the presented access token | Prevent pairing a valid proof with a different token |
| **`nonce`** | Server-required value when nonce is enabled | Reject proofs that do not satisfy the freshness challenge |

**A DPoP proof is a signed JWT, but the accompanying access token can still be opaque.** Do not decode the DPoP proof and treat it as the access token; nor assume that because a system issues opaque tokens it cannot use DPoP.

## 8. DPoP at the token endpoint and at the API: two different contexts

### 8.1. Requesting a token with DPoP

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-proof-for-post-token-endpoint>

grant_type=client_credentials&scope=orders.read
```

This example does not include confidential client authentication credentials; a real deployment **must add client authentication** according to the method registered with the AS, such as mTLS or a client assertion. A DPoP proof **does not by itself replace** client authentication, nor does it replace PKCE when the flow requires PKCE.

When the AS issues a DPoP-bound access token:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_T1",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
```

**Common point of confusion:** at the **token endpoint** when requesting a new token, the proof normally **does not yet have `ath`** because there is not yet an access token being presented to the RS to hash. The AS still checks `htm`, `htu`, `jti`, `iat`, signature, and nonce if used.

### 8.2. Using the token at the Resource Server

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_T1
DPoP: <new-signed-proof-for-get-orders-42>
```

Here the **Authorization header carries the access token**, while the **DPoP header carries the proof JWT**. The RS must verify that the proof's **`ath`** matches T1, **`htm`/`htu`** match the request, and the **proof's key** matches the `cnf.jkt` bound by the AS.

**Do not send a DPoP-bound token as `Authorization: Bearer ...` and omit the proof.** If the RS allows that, the sender-constrained property is nullified and an exposed token can be replayed like a plain bearer token.

## 9. Why are `jkt` and `ath` not interchangeable?

Two hashes that are often confused:

| Value | Input | Role |
| --- | --- | --- |
| **`cnf.jkt`** | Sender's **Public JWK**, canonicalized per RFC 7638 | AS confirms **which key the token is bound to** |
| **`ath`** | **Raw access token** as ASCII bytes, SHA-256 and base64url without padding | Proof confirms **which token the request is presenting** |

`jkt` can only be trusted when the RS **computes it from the public JWK whose proof signature has been verified** and then compares it with the AS metadata. If an attacker uses an exposed token T1 and signs a proof with the attacker's key K-attacker, the signature may be valid and `ath` may also be correct for T1, but **`jkt(K-attacker) != cnf.jkt(K-client)`**. The RS must reject it.

### Python code illustrating `ath` and RFC 7638 JWK thumbprint

```python
import base64
import hashlib
import json


def b64url_sha256(data: bytes) -> str:
    return base64.urlsafe_b64encode(
        hashlib.sha256(data).digest()
    ).rstrip(b"=").decode("ascii")


def dpop_access_token_hash(raw_access_token: str) -> str:
    # Access token hợp lệ trong OAuth header là giá trị ASCII.
    return b64url_sha256(raw_access_token.encode("ascii"))


def ec_public_jwk_thumbprint(jwk: dict[str, str]) -> str:
    # Ví dụ cho khóa EC theo RFC 7638; yêu cầu đủ 4 required members.
    if jwk.get("kty") != "EC":
        raise ValueError("Only EC JWK is supported by this example")

    required = ("crv", "kty", "x", "y")
    if any(not isinstance(jwk.get(k), str) or not jwk[k] for k in required):
        raise ValueError("Invalid EC public JWK")
    canonical = {k: jwk[k] for k in required}
    data = json.dumps(
        canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return b64url_sha256(data)


assert dpop_access_token_hash("opq_demo_T1") != dpop_access_token_hash(
    "opq_demo_T2"
)
```

This is an **example of hashing/canonical JWK JSON**, not a PoP verifier. This function **does not check** whether the JWK is actually a valid EC point, proof signature, `alg`, freshness, token type, introspection, or `jti` replay. In production, a tested secure JOSE/JWK library and explicit algorithm/key-type configuration are required. Do not log raw tokens, private keys, access-token hashes, or public-key thumbprints indiscriminately as they can correlate requests.

## 10. RS workflow for verifying PoP on every request

A secure DPoP request usually passes through the following conditions (execution order can be optimized to mitigate DoS, but **no step may be skipped**):

```mermaid
flowchart TD
    A["HTTPS request tới protected API"] --> B{"Token type/scheme đúng chính sách?"}
    B -- "Không" --> DENY["Từ chối"]
    B -- "Có" --> C["Xác minh chữ ký DPoP proof / mTLS client cert"]
    C --> D{"Bằng chứng mật mã hợp lệ?"}
    D -- "Không" --> DENY
    D -- "Có" --> E["Với DPoP: htm, htu, iat, ath, jti, nonce"]
    E --> F{"Request binding/freshness/replay đạt?"}
    F -- "Không" --> DENY
    F -- "Có" --> G["Introspection opaque token hoặc cache tin cậy còn TTL"]
    G --> H{"active=true, exp hợp lệ, cnf tồn tại?"}
    H -- "Không" --> DENY
    H -- "Có" --> I{"Proof key / client cert khớp cnf từ AS?"}
    I -- "Không" --> DENY
    I -- "Có" --> J{"Audience, scope, tenant và object policy đạt?"}
    J -- "Không" --> DENY
    J -- "Có" --> ALLOW["Xử lý request"]
```

For mTLS, the **DPoP** steps `htm/htu/iat/ath/jti/nonce` do not apply; instead, **certificate verification from the TLS handshake** on the actual request path is used. Conversely, with DPoP, **a client cert is not required** unless the system separately requires mTLS.

**The RS must enforce binding on every request**, not only when the client obtains the token. **Introspection metadata** can be cached within its TTL, but “the previous request's PoP was valid” cannot be used as proof for a new request.

## 11. Preventing DPoP proof replay: `jti`, freshness, and nonce

If the RS accepts a signed proof JWT indefinitely, an attacker can replay **the exact same proof** together with the token while the token remains active. DPoP requires appropriate **freshness and replay control mechanisms**:

1. Check that `iat` falls within a short acceptance window, with a clear clock skew policy.
2. Check that `jti` has never been used **with that public key** within the replay cache scope and validity period.
3. Use **atomic insert-if-absent** at the replay store; separate `GET` then `SET` can suffer from race conditions.
4. When the server requires a **nonce**, verify that the nonce is server-provided and still valid, and generate a new proof for retries.
5. If the replay store is unavailable and the system relies on it to guarantee non-replay, **do not fail-open**.

Illustrative Redis example (conceptual syntax, no real credentials):

```text
key = HMAC(server_cache_secret, issuer_id || public_jwk_thumbprint || proof_jti)
SET key "seen" NX PX <ttl_milliseconds>

Kết quả SET thành công -> proof chưa được đánh dấu
Kết quả key đã tồn tại -> proof bị lặp/replay, từ chối
Redis lỗi/timeout -> trạng thái không chắc, không mặc định cho phép
```

The replay cache TTL must cover **the entire duration a proof could be accepted by the RS**, including clock-skew/future allowance. Storing `jti` only on each individual node **without synchronization** can allow the same proof to succeed across multiple nodes. Across multiple regions, consistency and cross-region duplicate prevention must be evaluated.

**A fresh proof with a new `jti` is not a license to perform the same business operation twice.** DPoP helps prove the key/request and prevent proof replay, but **does not sign the entire request body or query string**. If `POST /payments` creates two payments with two different proofs, a separate **business idempotency key**, payload binding, transaction constraints, and fraud controls are still needed.

## 12. mTLS proof of possession: proving key possession via TLS handshake

With **RFC 8705**, the AS can issue an access token bound to the certificate the client uses in a mutual TLS connection. The token's confirmation metadata expresses the **SHA-256 thumbprint of the certificate**:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERTIFICATE"
  }
}
```

The client calls the API with the issued opaque token, typically:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_mTLS_T1
```

**The PoP evidence is not an extra client-declared HTTP header**, but the TLS handshake that authenticated client certificate/private-key possession. The RS (or trusted gateway) must:

1. Verify the client certificate according to the system's trust policy on the **current connection**.
2. Obtain the **actually verified certificate** from the TLS stack.
3. Compute the SHA-256 of the **DER-encoded certificate**, represented in base64url without padding.
4. Compare against `cnf["x5t#S256"]` published by the AS for the opaque token.
5. Check `active`, audience, scope, expiry, revocation, and data permissions like any other access token.

Note that a certificate fingerprint **differs from a public-key thumbprint**. When a client renews a new certificate even while **reusing the same public key**, the certificate bytes may change so `x5t#S256` also changes. A token bound to the old certificate **cannot automatically be used with the new certificate**.

### Python code computing certificate thumbprint — hashing only

```python
import base64
import hashlib


def certificate_thumbprint_sha256(cert_der: bytes) -> str:
    if not cert_der:
        raise ValueError("Missing certificate bytes")
    digest = hashlib.sha256(cert_der).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# cert_der phải được lấy từ TLS stack/gateway đã XÁC MINH client certificate.
# Không lấy DER certificate từ body hoặc header do caller tự cung cấp.
```

The function does not verify the CA chain, certificate validity, or private-key possession; that is the responsibility of the TLS stack/trust policy. **Do not take a certificate string sent by the HTTP caller, hash it, and treat it as mTLS proof.**

## 13. Gateway, reverse proxy, and trust boundaries

In microservices, TLS may terminate at a gateway:

```text
Client --[mTLS đã xác minh]--> Trusted gateway
       --[kênh nội bộ đã xác thực, bảo vệ]--> Resource Server
```

The backend RS may receive verified certificate metadata from the gateway. This is only secure when:

- The gateway actually **requires and verifies the mTLS client certificate** on ingress.
- The gateway **strips/overwrites** any client-sent headers such as `X-Client-Cert` or `X-Forwarded-Client-Cert` before attaching verified information.
- The gateway → RS channel is **authenticated and integrity-protected**, with clear ACL/identity policies.
- The backend only trusts information from the **trusted ingress**, disallowing direct routes that bypass the gateway.
- The RS still verifies that the **certificate thumbprint matches the token binding**, rather than merely trusting “mTLS succeeded.”

**Critical mistake:** an attacker sends `X-Client-Cert` containing a legitimate client's public certificate while **not holding the private key**. If the backend trusts this header as TLS proof, the attacker can bypass PoP. A public certificate **is not proof of private key possession**.

DPoP usually does not require the gateway to forward client certificates, but carries a different risk: `htu` must match the **public URI** the client called. If a proxy rewrites host/path/scheme, the RS must have a **configured trusted external URI**, rather than trusting `X-Forwarded-Host` arbitrarily controlled from the Internet. Misconfiguration can cause false rejections or create canonicalization gaps.

## 14. In which cases does PoP fail?

| Case | Does PoP protect? | Explanation |
| --- | --- | --- |
| **Only access token exposed via logs** | **Usually yes** if the private key is safe | Attacker lacks the right proof/certificate |
| Both token and **private key exposed** | **Not sufficient** | Attacker can generate new proofs |
| XSS controls the application and calls signing APIs using the existing key | **Not sufficient** | Even a non-exportable key can still be used by malicious code |
| Entire client device and session stolen | **Not sufficient** | Malicious actor can operate within the legitimate client's context |
| DPoP proof copied and replayed | **Yes if anti-replay/freshness are proper** | `jti`, `iat`, nonce, and replay store prevent reuse |
| PoP token used for wrong audience | **PoP does not replace audience check** | Valid key does not grant access to the wrong API |
| PoP token has read scope but calls write | **PoP does not replace scope check** | Only read permission exists |
| Two valid business requests with two new proofs | **Not prevented automatically** | Requires business idempotency |
| Introspection returns `active: false` | **PoP does not make the token active again** | RS must reject |
| AS/replay store unavailable | **No basis to grant access** | Do not bypass a mandatory security condition |

**PoP proves the ability to use a key, not that the request was sent by the user's intent.** The client environment must be protected, XSS/malware mitigated, hardware-backed keys used where appropriate for the threat model, and OAuth grant/consent and business controls applied.

## 15. Client type and deciding between DPoP and mTLS

There is no single optimal mechanism for every application:

| Client type/environment | PoP considerations | Points to evaluate |
| --- | --- | --- |
| **Backend service-to-service** | mTLS or DPoP | PKI/service mesh infrastructure, certificate lifecycle, verification capability at the RS |
| **Mobile app** | DPoP may be suitable | Key stored in keystore/hardware, app compromise, clock skew |
| **SPA/browser** | DPoP can be used when AS/RS support it | Key retention/non-exportability, XSS, origin isolation, nonce/replay |
| **BFF (Backend for Frontend)** | Can use mTLS/DPoP between BFF and RS | Browser does not hold backend tokens directly; session cookies/CSRF still need handling |
| **Resource-constrained IoT/device** | Must evaluate case-by-case | Key protection capability, signing algorithms, nonce, and clock |

**Do not choose PoP thinking it automatically solves the problem of keeping keys secret.** PoP reduces the replayability of **a standalone token**, but a weak device/application can still allow the **private key to be extracted or misused**. For browsers, API policies still need XSS defenses, CSRF protection if cookie-based, origin trust, and request/body protection.

When a product supports both Bearer and PoP, **token policy must explicitly state which endpoint/client requires which type**, without letting clients switch schemes on their own for easier processing.

## 16. Key lifecycle: creating, storing, rotating, and revoking binding keys

A PoP system needs to manage **private keys** as long-lived credentials to which multiple access tokens may be linked.

1. **Key generation**: use a CSPRNG and trusted cryptographic library, with algorithms/key sizes per AS/RS policy.
2. **Private key protection**: secret manager, HSM/TPM/keystore/hardware-backed storage where appropriate; do not log, do not send to analytics.
3. **Registration/binding**: the AS only binds a token to a public key/certificate when sufficient proof of key possession is present.
4. **Token issuance**: each access token has a defined binding at issuance time.
5. **Key rotation**: when K1 → K2, the **AS must issue a new token bound to K2**. Do not arbitrarily mutate the binding record of an old token.
6. **Token revocation**: when compromise is suspected, the AS invalidates affected access tokens and reviews the refresh family/grant and tokens sharing the same key.
7. **Retiring old keys**: only after handling remaining valid tokens, caches, sessions, and rollback policies; **never re-enable a compromised key**.

A lost private key that was **not exposed** also causes operational issues: tokens bound to that key may no longer be usable. **Do not “fix” this by skipping PoP checks or converting the token back to Bearer.** The client must request a new token via a valid grant/flow.

### Rotation and refresh tokens

**Access-token binding** does not automatically prove that the **refresh token** is also sender-constrained. RFC 9700 places requirements on refresh tokens for **public clients**: the AS must have **sender-constraining or refresh-token rotation** to appropriately detect/prevent replay.

If the AS binds a refresh token to a DPoP key, each refresh request must include a proof at the corresponding **token endpoint**; refresh token rotation R1 → R2 still needs reuse/race/grant checks. If a user revokes a grant, both the access tokens and refresh capability within that scope must be handled according to policy.

## 17. Introspection and caching: PoP metadata is not proof for the request

An RS can cache introspection:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "PUBLIC_KEY_THUMBPRINT"
  }
}
```

Caching helps reduce AS load, but only holds **token state and binding metadata at a point in time**. From that cache **one cannot infer** that a new request has a fresh `jti`, valid `ath`, matching `htm/htu`, or valid client certificate.

| Data | Cacheable? | What must still be checked on the request |
| --- | --- | --- |
| `active`, `aud`, `scope`, `exp`, `cnf` from the AS | Yes, with TTL and protected caller/issuer context | Token is still valid per cache policy; route/policy still match |
| Proof's DPoP public JWK | Can help optimize processing under a safe policy | **Fresh signature and token binding** must still be checked |
| Used `jti` | Recorded in replay cache with TTL and atomicity | Prevent reusing the same proof |
| Result “previous request had valid PoP” | **Must not be used as authorization for a new request** | Current request's proof/certificate |
| Client certificate identity at gateway | Per TLS session/transport policy | Trusted TLS evidence, do not trust caller-supplied headers |

The introspection cache key must bind **issuer/AS, token fingerprint, and RS/caller context** when the AS restricts metadata per requester. TTL must not exceed the remaining token lifetime if `exp` is present, and must respect acceptable revocation latency. When the AS times out and the cache expires, the RS does not grant access.

**Do not use “we already cached the token as active” as an excuse to skip per-request PoP verification**; doing so turns a sender-constrained token back into a Bearer token for the duration of the TTL.

## 18. Verification pseudocode combining PoP, token state, and authorization

The following code is **Python-style pseudocode**; cryptographic/introspection helpers are **abstract placeholders** and cannot be copied and run directly:

```python
def authorize_dpop_request(request, *, expected_audience: str):
    token = extract_single_token(request, scheme="DPoP")
    proof_jwt = extract_single_header(request, "DPoP")
    if not token or not proof_jwt:
        return deny("missing_token_or_proof")

    proof = verify_signature_and_parse_dpop(proof_jwt)
    if not proof.valid:
        return deny("bad_signature_or_header")

    if proof.htm != request.method:
        return deny("method_mismatch")
    if proof.htu != trusted_public_uri_without_query(request):
        return deny("uri_mismatch")
    if not proof_iat_and_server_nonce_valid(proof):
        return deny("stale_or_invalid_nonce")
    if not constant_time_equal(
        proof.ath, dpop_access_token_hash(token)
    ):
        return deny("wrong_access_token_hash")

    # Adapter dùng AS introspection có xác thực hoặc cache còn TTL.
    metadata = trusted_introspection(token)
    if not isinstance(metadata, dict):
        return deny("verification_unavailable")
    if metadata.get("active") is not True:
        return deny("invalid_token")

    cnf = metadata.get("cnf")
    if not isinstance(cnf, dict) or cnf.get("jkt") != proof.verified_jkt:
        return deny("binding_mismatch")

    # Phải là claim nguyên tử trên replay store có consistency phù hợp.
    if not atomic_claim_unused_jti(
        proof.verified_jkt, proof.jti, proof.iat
    ):
        return deny("replayed_or_unverifiable_proof")

    if not audience_exactly_matches(metadata, expected_audience):
        return deny("wrong_audience")
    if not scopes_and_resource_policy_allow(request, metadata):
        return deny("forbidden")

    return allow()
```

**Do not use verbatim in production.** A real verifier needs to check full proof type/schema, `typ`/`alg`, public JWK, signature, size limits, clock skew, `jti` TTL, server nonce, `ath`, token type, network/TLS, error propagation, issuer, cache key, audience/scope, binding, and object permissions. **Neither a duplicate proof state nor an unavailable replay store may lead to allow**.

## 19. HTTP errors and fault tolerance

| Scenario | Conclusion | Common response approach |
| --- | --- | --- |
| No access token sent | Missing credential | `401` with appropriate challenge |
| DPoP token missing proof or proof has wrong signature/`ath` | Failed to prove PoP | Reject per RFC 9449 and API policy |
| DPoP proof missing nonce required by RS | New proof with nonce needed | `use_dpop_nonce` and `DPoP-Nonce` challenge per RFC 9449 |
| Proof's `jti` already used | Replay/duplicate proof | Reject, log without exposing credentials |
| Token active but `cnf` does not match | Request did not prove the bound key | Reject |
| mTLS-bound token without verified client cert | Missing PoP certificate | Reject |
| Introspection returns `active: false` | Invalid token | Usually `401 invalid_token` |
| Token active/PoP valid but wrong audience | Not intended for this RS | Usually `401 invalid_token` |
| Token active/PoP valid but insufficient scope | Insufficient operation permissions | `403 insufficient_scope` |
| AS timeout, no valid cached token | Unable to verify token | Deny access; possibly `503` |
| Replay cache unavailable, policy mandates anti-replay | Unable to fully verify freshness | Deny access; return appropriate dependency error |

Example DPoP nonce challenge (illustrative):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server-generated-nonce>
Cache-Control: no-store
```

Upon receiving the challenge, the client must **generate a new proof** containing the nonce, rather than resending the old proof JWT. For endpoints not using DPoP, Bearer errors per RFC 6750 may differ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Do not treat every proof failure as a revoked token**, nor treat an AS `5xx` as `active: false`. The system needs to distinguish key verification errors, authorization errors, inactive tokens, and infrastructure errors. Limit retries to avoid overloading the AS/replay store; do not leak tokens/keys in responses, URLs, or logs.

## 20. Composite scenario: same token, three different senders

The AS issues an opaque DPoP token T1 to `inventory-worker` with `aud=orders-api`, `scope=orders.read`, `cnf.jkt=JKT(K1)`, TTL 10 minutes.

| Time | Sender | Data presented to RS | Decision |
| --- | --- | --- | --- |
| **10:00** | Legitimate client | T1 + proof P1 signed with K1, valid `ath(T1)`, matching `htu/htm`, fresh `jti` | RS introspects, binding matches; proceeds to data permission checks |
| **10:01** | Attacker with only T1 | `Authorization: DPoP T1` without proof | **Reject**, missing PoP |
| **10:02** | Attacker with T1 and own private key K-A | Valid proof with K-A, valid `ath(T1)` | **Reject**, JKT(K-A) differs from JKT(K1) |
| **10:03** | Attacker with copy of P1 | Replays P1 and T1 | **Reject** because `jti` was already seen, or proof expired freshness window |
| **10:04** | Client with K1 | Fresh P2, valid PoP, but calls `POST /orders` | May return **403 insufficient_scope**, T1 only has `orders.read` |
| **10:05** | Client with K1 | Valid P3 but calls `billing-api` | **Reject audience** |
| **10:06** | AS revokes T1 | Valid P4 from K1, token revoked | **Reject** once RS receives `active: false` state per SLO |
| **10:07** | Client rotates key to K2 | Uses T1 with K2 proof | **Cannot change binding automatically**, must request a new token via AS |

**If K1 is also stolen or the client is controlled by malware to sign P5**, the attacker can bypass the PoP layer. In that case, you must **revoke T1 and related tokens, rotate keys, evaluate refresh tokens/grants, and remediate client compromise**. PoP mitigates *token theft alone*, not guaranteeing that the device is always safe.

## 21. Proof of possession security testing matrix

| Test | Expected result |
| --- | --- |
| T1 is sender-constrained but client uses Bearer scheme without proof | Reject, do not downgrade |
| DPoP proof JWT has `alg=none` or disallowed key/alg | Reject |
| Proof header contains private JWK member or malformed JWK | Reject |
| Invalid proof signature | Reject |
| Proof signed with key K2, token bound to `cnf.jkt(K1)` | Reject, even if `ath` is valid |
| Proof has `ath` of T2 while Authorization contains T1 | Reject |
| Proof intended for GET but request is POST | Reject `htm` |
| Proof intended for `/orders/42` but request is `/orders/43` | Reject `htu` |
| Query changes with same method/URI | Do not assume DPoP signed the query; business policy must still check |
| Proof `iat` outside freshness/skew window | Reject |
| Server requires nonce but proof lacks it | Challenge/reject per policy |
| Reuse proof `jti` at the same RS | Reject |
| Reuse proof concurrently across two RS nodes | Atomic replay store does not allow both to succeed |
| Replay store unavailable | Do not fail-open |
| Introspection returns `active: true` but lacks required binding metadata | Reject |
| Introspection returns `active: false` even with valid proof | Reject |
| Valid token/proof but wrong audience | Reject |
| Valid token/proof but insufficient scope | `403 insufficient_scope` |
| Valid token/proof but different tenant/record | Reject object-level authorization |
| mTLS-bound token sent without client cert | Reject |
| HTTP client spoofs `X-Client-Cert` | Backend does not trust unverified header |
| TLS cert C2 does not match `cnf.x5t#S256(C1)` | Reject |
| Gateway TLS termination loses verified cert info | Do not treat request as valid mTLS-bound |
| Certificate renewed while keeping same public key | Check new cert thumbprint; old token may no longer work |
| DPoP key K1 lost/rotated to K2 | Must request new token, do not arbitrarily rebind T1 |
| Token still cached as `active: true` after revocation | Enforce TTL/invalidation limits and SLO |
| AS introspection timeout with no valid cache | Deny access |
| Attacker has both token and private key | Threat model notes PoP no longer provides sufficient protection |
| Two business POSTs with two different valid proofs | Business idempotency must prevent duplicate effects when required |
| Trace/log/metric contains access token, proof JWT, or private key | Redaction tests detect and strip them |

Tests should be run in an environment with **real AS, RS, gateway, token store, and replay cache**, using fake test credentials. Do not turn replay tests into storing production credentials in test snapshots or telemetry.

## 22. Implementation checklist and self-check questions

**Architecture checklist:**

- The AS distinguishes **Bearer** and **sender-constrained tokens**; tokens are bound to a verified key/cert before issuance.
- The opaque token store saves **confirmation binding metadata** alongside scope/audience/expiry/revocation, without needing to embed a readable payload in the raw token.
- The RS only trusts `cnf` from the AS via **authenticated introspection** or an equivalent trusted mechanism; it does not trust request-declared keys/certs.
- DPoP requires a JWT proof signature with verified `typ/alg/public JWK`, valid `htm/htu/iat/jti/ath`, and `nonce` when required.
- DPoP-bound access tokens are presented via **`Authorization: DPoP`** together with the **`DPoP`** header; do not downgrade to Bearer.
- The replay store prevents `jti` reuse with appropriate atomicity/consistency across nodes, with a TTL matching the freshness window.
- mTLS-bound tokens are compared against the **verified TLS client certificate** of the current request, not from caller-fabricated headers.
- Gateway and RS have clear trust boundaries: HTTPS/mTLS, header sanitization, trusted public URI, no ingress bypass.
- The RS still checks **issuer/AS, `active`, audience, scope, expiration, revocation/grant state, and object-level authorization** before allowing access.
- Introspection cache has TTL and context; it does not cache a previous request's PoP decision as a license for a new request.
- AS/replay store errors do not lead to default allow; there are timeouts, retries/backoff, and separate availability metrics.
- Complete key lifecycle: CSPRNG, private key protection, issuing new tokens after key/cert rotation, revoking upon compromise, not “resurrecting” revoked tokens.
- Distinguish proof anti-replay from **business idempotency**, and do not treat a DPoP signature as a signature over the entire body/query.
- Audit/trace/logs do not contain bearer tokens, refresh tokens, private keys, client secrets, or DPoP proofs; measure mismatches, replays, and revocation/cache delays under control.

**Self-check questions:**

1. Why does `active: true` for an opaque token not yet prove that the caller holds the private key bound by the AS?
2. What is the core difference between a **bearer token** and a **proof-of-possession token**?
3. In DPoP, why must the RS check both the **proof signature** and **`cnf.jkt` from the AS**?
4. From which data is `ath` computed, and from which data is `jkt` computed?
5. Why does a DPoP proof at the token endpoint usually omit `ath`, whereas a proof when calling the RS includes it?
6. Why must `jti` replay be checked atomically if there are multiple RS nodes?
7. In mTLS, why is an HTTP header containing a public certificate not enough to prove private-key possession?
8. When a client rotates a certificate while keeping the same public key, can a token bound to the old `x5t#S256` automatically be used with the new certificate?
9. Does PoP replace audience/scope/authorization on records? Why?
10. If an attacker controls JavaScript in a client and signs proofs using a non-exportable key, where do PoP's limits lie?
11. When introspection times out or the replay store is unavailable, why must PoP not be skipped to reduce 5xx errors?
12. Do two valid POST requests with two fresh `jti` values automatically guarantee that a business action is executed only once?

**Takeaway:** **Proof of possession is cryptographic proof from the key owner using the access token**, not merely an unexpired token or a matching client name. With **opaque tokens**, the AS keeps the binding in metadata, typically via **`cnf.jkt` for DPoP** or **`cnf.x5t#S256` for mTLS**; the RS must verify the proof/certificate **on every request**, compare it against the binding from the AS, and then continue checking **audience, scope, expiry/revocation, caching, and resource permissions**. Binding makes replay harder when **only the token is exposed**, but does not replace private key protection, anti-malware/XSS defenses, business idempotency, or revocation workflows.

**Reference standards:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7638 — *JSON Web Key (JWK) Thumbprint*: https://www.rfc-editor.org/rfc/rfc7638.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
