# Preventing Replay with Binding

A **replay attack** is the act of taking a credential or message that was already validly used and **resending it** to impersonate the authorized party. In OAuth 2.0, bearer access tokens have the property **"whoever holds the token can present the token"**: if stolen, a still-valid token can be reused until it expires, is revoked, or is blocked by another control.

**Preventing replay with binding** means binding the access token to **a cryptographic key or certificate** of the token recipient; on each API call, the sender must **prove possession of the corresponding key material**. Having only the exposed access token string will **not be enough** to access the Resource Server (RS). The key mechanisms are **DPoP — Demonstrating Proof of Possession (RFC 9449)** and **mutual TLS certificate-bound access tokens (RFC 8705)**.

For **opaque access tokens** in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the Authorization Server (AS) issues non-self-describing tokens and stores metadata about **scope, audience, expiration, status, and binding information**. The RS verifies the token via **OAuth 2.0 Token Introspection (RFC 7662)** or an equivalent trusted source, then checks **binding metadata confirmed by the AS** against **the key possession proof in the current request**.

> **Principle:** `active: true`, right audience, and sufficient scope **are not enough** to accept a **sender-constrained token**. The RS must also verify key/certificate possession proof **on the exact request being processed**. If proof is missing or does not match, it must **reject**; never silently downgrade to Bearer.

## 1. Threat model: bearer access token replay

Suppose the AS issues opaque token **T1** to the `sales-portal` application:

```text
Authorization Server:
  token = T1
  audience = orders-api
  scope = orders.read
  expires_at = 10:15
  status = active

Client:
  Authorization: Bearer T1

Attacker:
  có bản sao T1 do log/URL/client storage bị lộ
```

If T1 is a **pure Bearer token**, the attacker can attempt:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

The RS introspects the token, sees `active: true`, `aud=orders-api`, `scope=orders.read`. If the attacker targets an object permitted by policy under the token's identity, the RS risks returning data because **there is no built-in way to distinguish the legitimate holder of T1 from someone who copied T1**.

Binding reduces the **risk of standalone token theft**, yet its limits must be defined:

| What does the attacker hold? | Regular Bearer token | Properly verified DPoP/mTLS-bound token |
| --- | --- | --- |
| Only the access token string | Can replay if not yet expired/revoked | **Insufficient**, lacks private key/certificate |
| Token + full corresponding private key or client certificate private key | Can replay | **Can replay**, because they have all proof material |
| Token + an old already-used DPoP proof | Token can replay | Old proof must be rejected by `jti` replay cache/freshness/nonce |
| Ability to execute malicious code inside the client itself | Can extract token | Can ask the client to **sign fresh proofs**, even if the private key is non-extractable |
| Only permission to send requests without token/binding key | Insufficient | Insufficient |

Binding **does not replace** device protection, XSS/malware prevention, TLS, resource authorization, scope/audience limits, TTL, and revocation.

## 2. Binding differs from audience, scope, session, and IP address

Many systems call any "constraint" token binding, yet they serve different purposes:

| Control | Answers the question | How does it block a copied token? |
| --- | --- | --- |
| **Audience (`aud`)** | Which RS is the token for? | Blocks using the token **at the wrong target API**, does not prove who is sending |
| **Scope (`scope`)** | What types of actions is the token permitted to do? | Reduces abused permissions, does not prove the token holder |
| **Expiration/TTL (`exp`)** | Does the token still have usage time left? | Limits replay duration, does not stop replay within TTL |
| **Revocation** | Has the AS stopped recognizing the token? | Blocks after revocation status becomes known to RS |
| **Session/tenant binding in policy** | Does the grant still belong to a valid session/tenant? | Useful if verified dynamically; can still be replayed within that context |
| **IP/User-Agent binding** | Does the request come from a seemingly familiar network environment? | Weak: IPs change, NAT/proxies are shared, User-Agent can be spoofed; not proof-of-possession |
| **DPoP key binding** | Can the sender sign with the **private key** matching the token? | Blocks using the **standalone token** without the key |
| **mTLS certificate binding** | Does the current TLS channel hold the certificate/private key matching the token? | Blocks using the standalone token outside a connection proving the key |

**Device fingerprints**, random cookies, or an `X-Device-ID` header can be risk-detection signals, yet **are not equivalent to cryptographic proof** if self-asserted by the client. The OAuth client's `client_id` is also not proof of private key possession for a request.

## 3. General architecture of a sender-constrained opaque token

The AS decides whether the token is bound to **a public key or certificate** at issuance time. It stores binding metadata alongside token details:

```json
{
  "token_ref": "hmac_lookup_example",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "binding_method": "dpop",
  "confirmation": {
    "jkt": "base64url_jwk_thumbprint_example"
  }
}
```

This is an **illustrative AS record**; `token_ref` is not a raw bearer token and `confirmation` is an internal structure for the example. In an **introspection response**, confirmation key information can be represented under the standard **`cnf`** (confirmation) structure matching the applied profile.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client sở hữu private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Xin token + bằng chứng khóa theo cơ chế binding
    AS->>AS: Xác minh grant/client và bằng chứng sở hữu khóa
    AS->>AS: Sinh opaque T1, lưu aud/scope/exp/cnf
    AS-->>C: T1 (ràng buộc với khóa), token_type phù hợp
    C->>RS: T1 + bằng chứng sở hữu khóa mới cho request
    RS->>AS: Introspect T1 qua kênh được xác thực
    AS-->>RS: active=true, aud, scope, exp, cnf
    RS->>RS: Kiểm trạng thái + audience + scope + binding proof
    RS->>RS: Kiểm quyền người dùng/client trên tài nguyên
    RS-->>C: Kết quả hoặc lỗi
```

**The RS must know the token type policy**. If the AS requires sender-constrained tokens for a client or API, the RS must not treat a request missing a proof as an ordinary Bearer token and accept it due to `active: true`.

## 4. Two commonly used binding mechanisms: DPoP and mTLS

| Property | **DPoP (RFC 9449)** | **mTLS certificate-bound token (RFC 8705)** |
| --- | --- | --- |
| Sender proof | **JWT proof signed with private key** per HTTP request | **TLS client certificate** and private key on current connection |
| AS binds token to | JWK thumbprint, usually `cnf.jkt` | Certificate SHA-256 thumbprint, `cnf["x5t#S256"]` |
| RS verifies via | Proof signature + `htm`/`htu`/`iat`/`jti`/`ath`/nonce when required, matching `jkt` | Authenticated mTLS connection + current cert digest matching metadata |
| Common suitable places | OAuth clients capable of signing proofs; web/mobile/backend depending on threat model | Backend/service-to-service, systems with solid certificate management |
| Dependence on TLS termination | Needs HTTPS; proof verification is relatively independent of TLS termination, though canonical URL must be right | **Critical**: RS/gateway must get client cert proof from authenticated TLS |
| Need to keep private key secret? | **Yes** | **Yes** |
| If only token leaks | Typically insufficient to replay | Typically insufficient to replay |
| If private key leaks or client is controlled | Loses binding effectiveness within key scope | Loses binding effectiveness within certificate scope |

**mTLS client authentication** and **mTLS sender-constrained access tokens** are two concepts that can work together yet **are not synonymous**. A system may authenticate clients at the token endpoint using mTLS, yet to make access tokens certificate-bound, **the AS must issue binding metadata** and the RS must check the certificate when the token is used.

## 5. How does DPoP work at the token endpoint?

**DPoP** uses an asymmetric key pair. The client keeps the private key; the public JWK can appear in the DPoP proof header. The AS verifies the proof and binds the issued access token to the **JWK thumbprint (`jkt`)**, computed per **RFC 7638**.

Flow:

1. Client creates/reads a securely managed key pair with a signing algorithm supported by the AS; never use shared secret `alg=HS256` or `alg=none` as DPoP proof-of-possession.
2. Create a **new DPoP proof JWT** for the **token endpoint's HTTP method and URL**, with unique `jti`, appropriate `iat`, and `nonce` if required by the AS.
3. Send the proof in the `DPoP` header when requesting an access token; OAuth client authentication and grant requirements **still apply**.
4. AS verifies proof and binding policy, checks reuse/freshness, issues opaque T1, and stores `cnf.jkt` with metadata.
5. The token response for a DPoP-bound token uses **`token_type: "DPoP"`**, never silently switching to Bearer.

Example HTTP request (proof is a placeholder, not a valid JWT):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <jwt-proof-da-ky-cho-POST-https-auth-example-test-oauth2-token>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

For a confidential client, the request also needs **client authentication per the registered method**; DPoP does not replace client authentication or PKCE. With Client Credentials, grant and client authentication rules differ; the binding principle remains that the AS verifies the proof and token-issuance permissions.

An illustrative token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_DPoP_T1",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
```

An opaque access token does not need to contain a client-readable public key; **binding lives in trusted AS metadata**. The client **cannot alter the opaque token string** to change the thumbprint or swap the public key.

## 6. DPoP proof JWT: fields the RS must understand

A DPoP proof is a **signed JWT**, distinct from the access token. The JWT header typically has:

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

The JWK in the header must contain the **public key**, without `d` or private key components. `alg` must be an asymmetric signing algorithm accepted by policy, matching the public key and verification result. Never trust an arbitrary `alg` self-selected by the proof.

Proof payload when using the token at an RS:

```json
{
  "jti": "8c2c1ad5-f9aa-4697-9720-demo-nonsecret",
  "htm": "GET",
  "htu": "https://orders.example.test/v1/orders/42",
  "iat": 1796460000,
  "ath": "BASE64URL_SHA256_OF_ASCII_ACCESS_TOKEN",
  "nonce": "NONCE_IF_REQUIRED_BY_SERVER"
}
```

The values are dummy; `iat` is only a Unix time numeric example, not a required timestamp for all requests. **`nonce` only appears when the server enforces a nonce mechanism**; the remaining fields must be verified per RFC 9449 context.

| Claim | Meaning | Proper check |
| --- | --- | --- |
| **`jti`** | Unique identifier of the proof | Detects proofs resent within the acceptance window |
| **`htm`** | HTTP method | Must match the actually received method, e.g., `GET` cannot be used for `POST` |
| **`htu`** | Target HTTP URI | Matches actually received URI per DPoP normalization rules; **strips query and fragment** |
| **`iat`** | Time proof was issued | Only accepted within defined freshness window/clock skew |
| **`ath`** | Hash of **raw access token** | Matches the token presented at the RS, preventing grafting another token's proof |
| **`nonce`** | Nonce required by AS/RS when applied | Matches server-issued and still-accepted nonce |

**DPoP proofs for the token endpoint and RS differ.** At the **token endpoint**, the proof is not yet accompanying an access token to call an RS so it normally **has no `ath`**; at the **RS**, a proof used with an access token **must have `ath`**. Do not blindly apply a single schema to both contexts.

## 7. Presenting a DPoP access token at the Resource Server

The client sends a DPoP-bound opaque token using the **`Authorization: DPoP`** scheme and a separate proof in the **`DPoP`** header:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_DPoP_T1
DPoP: <jwt-proof-da-ky-cho-GET-https-orders-example-test-v1-orders-42>
Accept: application/json
```

The two headers serve two roles:

- `Authorization: DPoP ...` carries the **raw access token**, not the JWT proof.
- `DPoP: ...` carries a **fresh JWT proof** to prove private key possession and bind the request.

The RS checks the token via introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-introspection-cua-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_DPoP_T1&token_type_hint=access_token
```

If the introspection contract supports confirmation key info for DPoP, the AS can return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

**The RS must compare `cnf.jkt` confirmed by the AS against the thumbprint of the public key that verified the DPoP proof signature**. Never trust a thumbprint self-sent by the client in a request body, query, or extra header.

If introspection does not supply required binding metadata per contract, the RS lacks sufficient basis to accept a sender-constrained token; it must **reject or use another trusted binding verification mechanism**, never assuming missing `cnf` means "already proven."

## 8. DPoP verification flow at the RS, in trust order

```mermaid
flowchart TD
    A["Nhận HTTPS request"] --> B{"Authorization dùng DPoP và có proof?"}
    B -- "Không" --> Z["Từ chối, không downgrade sang Bearer"]
    B -- "Có" --> C["Xác minh chữ ký JWT proof và public JWK/alg/typ"]
    C --> D{"Chữ ký + cấu trúc hợp lệ?"}
    D -- "Không" --> Z
    D -- "Có" --> E["So htm, htu, iat, nonce và ath"]
    E --> F{"Ràng buộc request hợp lệ?"}
    F -- "Không" --> Z
    F -- "Có" --> G["Đánh dấu jti atomically trong replay store"]
    G --> H{"jti mới và replay store tin cậy?"}
    H -- "Không" --> Z
    H -- "Có" --> I["Introspect opaque token / cache còn hiệu lực"]
    I --> J{"active=true và cnf.jkt khớp khóa proof?"}
    J -- "Không/AS unavailable" --> Z
    J -- "Có" --> K{"audience + scope + quyền tài nguyên hợp lệ?"}
    K -- "Không" --> Z
    K -- "Có" --> L["Cho phép request"]
```

The diagram shows **the conditions that must be verified**, without requiring every system to call introspection after the replay cache in this exact order. Introspection can be done earlier to reduce unnecessary replay caching, provided **access is never granted until all conditions pass** and DoS is avoided.

Proof verification checklist:

1. **HTTPS** and trusted endpoint policy; reject multiple ambiguous Authorization/proof headers.
2. **JWT signature** with the public JWK in the proof; check `typ=dpop+jwt`, supported `alg`, key type, public-only JWK.
3. **Exact `htm`** matching HTTP request method; prevent GET proofs from being used on POST.
4. **Exact `htu`** matching target URI per RFC 9449 rules; do not compare against a full URL containing query or fragment arbitrarily.
5. **Fresh `iat`**, clock/clock skew within bounds; **valid `nonce`** if required by server.
6. **Unused `jti`**, recorded atomically in the replay cache with TTL covering the freshness window; avoid multi-node races.
7. **`ath` matches presented token**; do not hash the `Authorization` header or JWT proof.
8. **Token active, right issuer/AS, and has binding metadata (`cnf.jkt`)** from a trusted source; proof key thumbprint **matches**.
9. **Audience, scope, expiry, grant/client/subject state, and resource permissions** are still verified.

**Not every DPoP proof JWT with a valid signature is a valid JWT access token.** A DPoP proof proves key possession for a request, and must never be used in place of an OAuth access token.

## 9. Computing `ath` and `jkt`: two different hashes

`ath` = **base64url(SHA-256(ASCII bytes of raw access token))**, without `=` padding. It binds the proof to the **presented token**.

`jkt` = **JWK SHA-256 thumbprint (RFC 7638)** of the verified **public key**, used to check against the AS-issued binding. Never use `ath` in place of `jkt`; the two values are unrelated in input.

Python example **only computing `ath`**, not verifying JWTs:

```python
import base64
import hashlib


def access_token_hash_for_dpop(raw_access_token: str) -> str:
    # Token trong OAuth HTTP Authorization là chuỗi ASCII hợp lệ.
    # Nếu adapter nhận token sai cú pháp, phải từ chối trước khi gọi hàm này.
    raw_bytes = raw_access_token.encode("ascii")
    digest = hashlib.sha256(raw_bytes).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


token = "opq_demo_DPoP_T1"  # Ví dụ giả, không phải credential thật.
ath = access_token_hash_for_dpop(token)
assert isinstance(ath, str)
assert "=" not in ath
```

**Do not build a DPoP verifier yourself out of a few hash functions.** Production requires a tested JOSE/JWK library, signature verification, claim validation per RFC 9449, alg-confusion prevention, clock/nonce policy, and a replay store. Do not write `ath` alongside raw tokens into sensitive logs; although the fingerprint is not a bearer credential, it can still correlate requests.

### Common mistakes

| Wrong | Right |
| --- | --- |
| Hashing JSON body or URL instead of token to build `ath` | Hash **raw access token** |
| Taking `jkt` from a client-asserted JSON field | Compute from **public JWK that verified proof signature**, compare with AS metadata |
| Using `jti` as token ID | `jti` is the ID of the **proof**; each proof needs a fresh value |
| Allowing `alg=none` or arbitrary HMAC algorithms | Only asymmetric signing algorithms approved by policy |
| Using `client_id` as proof evidence | Must verify private-key possession by signature |

## 10. Preventing DPoP proof replay with `jti`, time, and nonce

Fresh DPoP proofs only matter if the RS rejects **an already-used proof** multiple times within the allowed window. Without anti-replay, an attacker capturing **the token + one signed proof** can replay the request before `iat`'s freshness window expires.

A distributed replay store can use **atomic insert-if-absent**:

```text
replay_key = HMAC(server_replay_cache_key,
                  issuer_id || separator || public_jwk_thumbprint
                  || separator || proof_jti)

try_mark_once(replay_key, ttl=proof_acceptance_window + clock_skew)

  nếu tạo mới thành công -> proof chưa từng thấy, tiếp tục
  nếu key đã tồn tại     -> replay/duplicate, từ chối
  nếu replay store lỗi   -> không thể bảo đảm chống replay, không fail-open
```

This is **a cache design pattern**, not a mandatory RFC format. If using Redis or a database, the "mark if absent" operation must be **atomic**, such as `SET key value NX PX ttl_ms` on a replay store deployed with consistency matching the threat model. Two separate `GET` then `SET` operations are prone to **races** when two RS instances process concurrently.

The key policy in the example binds **issuer and public key thumbprint** with `jti`. Do not assume `jti` is a client-generated value with high enough entropy if a client has bugs; the RS must enforce size limits and format validation. Cache expiration should match `iat`, skew, and nonce bounds; never pick a TTL shorter than the time a proof can still be accepted.

### Pseudocode preventing two-request races

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/attacker
    participant R1 as RS node 1
    participant R2 as RS node 2
    participant Store as Replay store chia sẻ
    C->>R1: Proof jti=J1 + token T1
    C->>R2: Replay cùng proof J1 + T1
    R1->>Store: Atomic SET-if-absent(key(J1), TTL)
    R2->>Store: Atomic SET-if-absent(key(J1), TTL)
    Store-->>R1: Một request có thể thắng
    Store-->>R2: Request còn lại nhận already-exists
    R1->>R1: Tiếp tục các kiểm tra bắt buộc
    R2-->>C: Từ chối duplicate proof
```

If RS nodes only keep **separate local in-memory caches** without synchronization, the same proof can be used once at **each node**, weakening replay protection. For multi-region deployments, explicitly document synchronization scope, consistency, and anti-replay SLO. An eventually consistent cache does not automatically block concurrent duplicates across two regions.

### What role does a server nonce play?

A **server-provided nonce** enables the AS/RS to require proofs containing a server-issued value, useful for freshness control and reducing reliance on client clocks. When the server requires a nonce, the client must generate a **fresh proof** containing that nonce and the server must verify it. Nonces **do not replace** `jti` replay defense, signatures, or `ath`.

If the server requires a new proof due to a missing nonce, it can send the `DPoP-Nonce` header and error/retry guidance per **RFC 9449**. Clients must avoid infinite retries; never resend the exact old proof expecting acceptance.

## 11. DPoP binds method and URI, not the entire request

`htm` and `htu` restrict the proof to **method + URI**:

| Proof created for | Incoming request | Expectation |
| --- | --- | --- |
| `GET https://orders.example.test/v1/orders/42` | Exact GET at that path | May pass method/URI check |
| GET /orders/42 | POST /orders/42 | Rejected for `htm` |
| GET /orders/42 | GET /orders/43 | Rejected for `htu` |
| GET on `orders.example.test` | GET on `billing.example.test` | Rejected for `htu`/wrong audience |
| GET /orders/42?page=1 | GET /orders/42?page=2 | `htu` **excludes query**; other controls needed for query semantics |

Per RFC 9449, a DPoP proof does not itself sign the entire **query string, request body, or arbitrary headers**. That means **DPoP replay protection does not equate to full transaction payload integrity**.

For example, on `POST /transfers`, even when the DPoP proof is fresh and valid:

- The RS must still verify **scope/role/tenant/permissions** for the transfer.
- **Business idempotency** or transaction constraints are needed to avoid creating two transactions when the client sends two valid requests with **two distinct proofs**.
- TLS and appropriate input checks, CSRF when using cookies, XSS protection, and anti-fraud controls are needed.
- If signing the payload or binding amount/recipient is required, a **dedicated message integrity mechanism** is needed; never infer that DPoP signed that content.

**Two valid requests with different proofs yet identical business intent** are not "DPoP proof replay" by `jti`. That is an **application-layer idempotency** problem.

## 12. mTLS binding: binding the token to the client's TLS certificate

**RFC 8705** defines OAuth 2.0 mutual TLS client authentication and certificate-bound access tokens. When issuing a certificate-bound token, the AS can store the **SHA-256 thumbprint of the client certificate** used by the requester to prove private key possession.

An introspection response for a certificate-bound token may contain:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CLIENT_CERT"
  }
}
```

The RS accepts the request only if:

1. The **client's mTLS connection to the RS (or trusted TLS termination)** is authenticated and complies with security policy.
2. The RS has the **exact client certificate actually presented during the TLS handshake**, not a value self-written by the HTTP client.
3. Computes SHA-256 over the **DER bytes of the verified certificate**, encoded as unpadded base64url.
4. The digest matches **`cnf["x5t#S256"]` from the AS**; the token is still active, with matching audience, scope, and resource permissions.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client có private key và cert
    participant G as Trusted mTLS gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>G: TLS handshake: client cert + proof sở hữu private key
    G->>G: Xác minh cert theo trust policy
    C->>G: Authorization: Bearer opaque T1
    G->>RS: Request qua kênh bảo vệ + cert identity đã xác minh
    RS->>AS: Introspect opaque T1
    AS-->>RS: active=true, cnf.x5t#S256, aud, scope
    RS->>RS: Hash chứng chỉ TLS đã xác minh, so với cnf
    RS->>RS: Kiểm quyền API/tài nguyên
    RS-->>C: Kết quả được phép
```

**Example algorithm to compute certificate thumbprint** (certificate previously verified by TLS stack):

```python
import base64
import hashlib


def certificate_sha256_thumbprint(cert_der_bytes: bytes) -> str:
    digest = hashlib.sha256(cert_der_bytes).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# cert_der_bytes phải đến từ TLS stack/gateway được tin cậy;
# tuyệt đối không lấy từ header HTTP do client tự gửi.
```

**Code limitation:** only computes the hash; **does not itself verify certificate chain, hostname, expiry, revocation, or private-key possession**. Those tasks belong to the TLS layer and deployed mTLS validation policy. The RS must be certain the certificate was used **on the connection of the current request**.

## 13. mTLS behind proxies: an easily broken trust boundary

When TLS terminates at an ingress or API gateway, the backend RS may **not directly see the client certificate**. Some systems pass certificate metadata via internal headers, which is safe only when:

- The gateway **actually requires and verifies mTLS** with the client.
- The gateway **strips/overwrites** any headers such as `X-Client-Cert`, `X-Forwarded-Client-Cert` sent by external clients.
- Gateway and RS communicate over an **authenticated, tamper-resistant channel** with explicit network ACLs/identities.
- The RS trusts certificate metadata headers only from **registered gateways**, not from arbitrary services or direct paths.
- Headers are safely formatted/escaped/size-limited; the RS does not interpret a caller-supplied certificate string as an authenticated certificate.

**Dangerous bug:** the backend accepts `X-Client-Cert: <cert-A>` from the Internet, hashes it, and sees it match `cnf`, even though the client never proved possession of cert-A's private key. Then the binding becomes **a spoofable header**.

If a trust boundary between mTLS ingress and backend cannot be established, the RS **has no sender-constraint proof** and must reject mTLS-bound requests.

## 14. DPoP and mTLS are not two spellings of "Bearer"

| Mistake | Vulnerability created | Fix |
| --- | --- | --- |
| Accepting `Authorization: Bearer T1` when T1 was issued as DPoP | Exposed token reused without proof | Enforce `token_type=DPoP` and mandatory DPoP proof check |
| Having DPoP proof yet skipping `cnf.jkt` check | Attacker can sign proofs with **their own key** | Match thumbprint confirmed by AS |
| Checking only DPoP signature, skipping `ath` | Proof grafted onto another token | Verify access token hash |
| Skipping `jti`/freshness | Used proof gets replayed | Replay cache, time window, nonce when needed |
| mTLS succeeded at token endpoint yet RS skips cert check | Access token becomes Bearer at RS | Match `cnf.x5t#S256` against request's TLS cert |
| Using self-asserted certificate HTTP header | Spoofs private key possession | Trusted TLS termination and protect internal headers |
| Substituting IP/UA for `cnf` | Easily spoofed/changes on networks | Cryptographic key-based sender constraint |
| Allowing through if introspection times out | Fail-open when token/binding unproven | Do not grant access without valid result |
| Putting DPoP proof in URL query | Credential/proof exposed in logs, referrers | Use proper HTTP headers, protect logs |

A Resource Server can support **Bearer, DPoP, and mTLS-bound access tokens**, yet must have a **policy of accepted token types per endpoint/client** and **never downgrade security when binding checks fail**. Never silently convert a DPoP token into Bearer just because a client does not know how to sign.

## 15. Binding, refresh-token rotation, and revocation

Access tokens and refresh tokens have different lifecycles:

- **Access tokens** are used at the RS; binding limits standalone access token replay.
- **Refresh tokens** are used at the token endpoint; if leaked, an attacker can try requesting new access tokens, so refresh tokens also need anti-replay per OAuth policy.
- **RFC 9700** requires public client refresh tokens to have **sender-constraining or refresh-token rotation** to detect/prevent replay on refresh token use; the specific choice depends on AS and client type.
- If the AS supports binding refresh tokens to DPoP keys, the token endpoint must verify the corresponding proof on refresh, not just check the R1 string. **Binding the access token does not automatically bind the refresh token**.
- Rotating R1 → R2 and issuing access token T2 must be done safely, race-free, verifying grant/client/consent/scope/audience and blocking issuance from revoked families.

### Example refresh using DPoP

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <jwt-proof-moi-da-ky-cho-token-endpoint>

grant_type=refresh_token&refresh_token=<refresh-token-gia>
```

This is a conceptual request; registered **client authentication** is also present when needed. A DPoP proof for the **token endpoint** has no `ath` since it is not presenting an access token to an RS; the AS checks nonce/`jti`/freshness and refresh token binding when policy applies.

### Key rotation when a token is already bound

If a client rotates DPoP key pairs **K1 → K2**, an access token T1 already bound to `cnf.jkt(K1)` **does not automatically become bound to K2**. To use K2, the client needs a **new token issued by the AS with the new binding** via an allowed grant/token exchange/refresh flow. Do not arbitrarily mutate `cnf` in the database to "transfer ownership" of T1, especially if K1 is suspected compromised.

With mTLS, changing the client certificate also changes `x5t#S256`; old tokens may not work with the new certificate. The system needs an **appropriate overlap period to issue new tokens** rather than disabling certificate checks to maintain uptime.

## 16. Introspection caching and fault tolerance with binding

The RS can cache introspection metadata to reduce latency:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

**Cache only token state/metadata results, never cache the decision "DPoP proof verified for all subsequent requests."** Each request requires a fresh proof and validation, or mTLS evidence on that request's connection. An `active: true` introspection entry still within TTL does not prove a fresh `jti`, valid `htm`, or valid client cert.

| Component | What can be cached? | What must not be skipped |
| --- | --- | --- |
| RS introspection cache | `active`, `aud`, `scope`, `exp`, `cnf` per contract | TTL, revocation, right issuer/RS, current permissions |
| DPoP replay store | Seen `jti` markers by key/time | Atomicity, freshness, nonce, key consistency |
| TLS session cache | TLS session mechanics per TLS stack | Client certificate verification and channel identity per policy |
| AS grant/binding store | Token metadata and binding keys | Revocation, user/client/grant state, and key rotation |

### AS or replay store unavailable

| Scenario | Conclusion | Protective behavior |
| --- | --- | --- |
| AS introspection returns `active: false` | Token not recognized | Reject, usually `401 invalid_token` |
| AS introspection times out, no unexpired verified cache | Unknown whether token is valid | **Do not grant access**, possibly `503` |
| DPoP replay store unavailable | Cannot ensure `jti` is unused under chosen policy | **Do not grant access** or transition to equivalent-guarantee mechanism, never skip replay check |
| RS only has `active: true` cache yet client sends no proof | Token has cached state yet lacks sender proof | Reject |
| mTLS gateway provides no verified cert | Missing current certificate evidence | Reject, never trust self-asserted headers |
| Token revoked while RS cache is active | Cache may reflect revocation with delay | TTL/invalidation and revoke SLO must be evaluated |

Introspection cache keys must bind **issuer/AS, token fingerprint, and RS/caller context** if the AS filters metadata by caller. Never store raw access tokens, private keys, client cert private keys, or sensitive DPoP proofs in logs/metrics. `jti` should also not be used as an individual metric label value.

## 17. End-to-end DPoP verification pseudocode

This is **Python pseudocode** for adapter design, not complete security middleware. Functions `verify_dpop_jwt`, `get_introspection_metadata`, and `atomic_claim_jti` are **abstract helpers** that must be implemented using tested JOSE libraries and trusted infrastructure:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str


def verify_dpop_bound_request(request, *, expected_aud, now_utc):
    # 1) Header token phải mang scheme DPoP, proof phải tồn tại.
    token = extract_single_authorization_token(request, scheme="DPoP")
    proof_jwt = extract_single_header(request, name="DPoP")
    if not token or not proof_jwt:
        return Decision(False, "missing_dpop_token_or_proof")

    # 2) JOSE layer: alg/typ/public JWK và signature được xác minh.
    proof = verify_dpop_jwt(proof_jwt)
    if not proof.valid:
        return Decision(False, "invalid_dpop_proof")

    # 3) Kiểm ràng buộc HTTP request và freshness/nonce.
    if proof.htm != request.method:
        return Decision(False, "method_mismatch")
    if proof.htu != externally_visible_uri_without_query(request):
        return Decision(False, "uri_mismatch")
    if not acceptable_iat_and_nonce(proof, now_utc):
        return Decision(False, "stale_or_missing_nonce")
    if not constant_time_equal(
        proof.ath, access_token_hash_for_dpop(token)
    ):
        return Decision(False, "access_token_hash_mismatch")

    # 4) Introspection được xác thực hoặc cache metadata còn TTL.
    metadata = get_introspection_metadata(token)
    if not isinstance(metadata, dict):
        return Decision(False, "token_verification_unavailable")
    if metadata.get("active") is not True:
        return Decision(False, "invalid_token")
    cnf = metadata.get("cnf")
    if not isinstance(cnf, dict) or cnf.get("jkt") != proof.verified_jkt:
        return Decision(False, "confirmation_key_mismatch")

    # 5) Chống proof replay; thao tác atomically trên replay store đáng tin.
    if not atomic_claim_jti(proof.verified_jkt, proof.jti):
        return Decision(False, "duplicate_or_unverifiable_proof")

    # 6) Policy OAuth + authorization nghiệp vụ trên tài nguyên.
    if not audience_matches(metadata, expected_aud):
        return Decision(False, "wrong_audience")
    if not required_scopes_and_resource_policy_allow(request, metadata):
        return Decision(False, "insufficient_permission")
    return Decision(True, "allowed")
```

**Do not copy and run verbatim:** helper functions are intentionally undefined. Strict type/schema checks are required for the entire proof, `cnf`, and AS response, signature/algorithm confusion prevention, RFC-compliant URL canonicalization, atomic replay cache, and timeouts. If distinguishing `duplicate` and `unavailable` errors matters operationally, `atomic_claim_jti` should return a multi-state result instead of a Boolean, while **neither case grants access**.

## 18. Distinguishing HTTP errors at AS/RS when proof is invalid

| Context | Error | Behavior |
| --- | --- | --- |
| Token endpoint receives invalid DPoP proof | Proof invalid signature/claims or invalid binding | Return appropriate OAuth/DPoP error, do not issue access token |
| AS/RS requires fresh DPoP nonce | Proof missing/invalid nonce per policy | Issue challenge/`DPoP-Nonce` per RFC 9449 and bound retries |
| RS receives DPoP token without proof | Missing proof of key possession | **Reject** request |
| RS receives proof whose `ath` mismatches token | Proof not bound to used token | **Reject** request |
| RS detects already-used `jti` | Proof replayed/duplicated | **Reject**, log metric/audit without exposing credentials |
| RS token `active: false` | Token expired/revoked/unknown or unrecognized | Usually `401 invalid_token` |
| RS token active, proof valid, yet wrong `aud` | Token for wrong RS | Usually `401 invalid_token` |
| RS token active, proof valid, yet missing scope | Missing operation permission | `403 insufficient_scope` |
| AS/replay store unavailable, no trusted evidence | Cannot verify | Do not grant access, possibly `503` |

A typical Bearer challenge for an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For endpoints supporting **DPoP**, schemes and error codes in `WWW-Authenticate` must **follow RFC 9449 and integration contracts**, without assuming every DPoP error is represented like the Bearer error above. For example, the RS can request a DPoP nonce via headers:

```http
HTTP/1.1 401 Unauthorized
DPoP-Nonce: <server-issued-nonce>
WWW-Authenticate: DPoP error="use_dpop_nonce"
Cache-Control: no-store
```

Placeholders are not real nonces/credentials. Clients generate a new proof per challenge; never resend the old proof as a replay. Do not return private key details, sensitive thumbprints, raw tokens, or `jti` in public error bodies.

## 19. Practical scenario: token exposed while key stays safe

Suppose the AS issues **opaque DPoP access token T1** to `sales-portal`, audience `orders-api`, scope `orders.read`, 10-minute lifetime. Private key K1 resides in the app's keystore; AS stores `cnf.jkt(K1)`.

| Milestone | Event | What happens when binding is verified properly |
| --- | --- | --- |
| **10:00** | Client uses proof P1 with K1 to request T1 | AS issues T1 bound to K1's thumbprint |
| **10:01** | Client sends T1 + proof P2 for `GET /orders/42` | RS verifies signature, `ath`, `jti`, `htu`/`htm`, and `cnf.jkt` |
| **10:02** | Logs accidentally leak **only T1** | Attacker obtains token string without K1 |
| **10:02:05** | Attacker sends `Authorization: DPoP T1` and proof signed with K-A | `cnf.jkt(K-A) != cnf.jkt(K1)` so rejected |
| **10:02:10** | Attacker resends observed proof P2 | Replayed `jti`/freshness/nonce must be rejected |
| **10:03** | Security team detects T1 leak | Revokes T1, investigates logs, and assesses risk to K1 |
| **After AS revokes/cache invalidates** | T1 is introspected again | `active: false`, RS rejects regardless of proof |
| **10:04** | Client requests new token T2 under valid grant | AS checks policy and new/current binding before issuing |

**Critical limitation:** if an attacker **also steals private key K1**, or can command the client to sign fresh proofs, binding cannot distinguish the attacker from the legitimate party based on the key alone. At that point, **revoke the token/family/grant, rotate keys, and recover the device/application** per incident response procedures.

## 20. Test matrix for preventing replay with binding

| Test | Expectation |
| --- | --- |
| Opaque Bearer access token leaked without binding | Shows replay risk if other conditions still hold |
| DPoP T1 sent missing `DPoP` header | Rejected |
| DPoP T1 sent with `Authorization: Bearer` | Do not downgrade sender-constrained token to Bearer |
| Proof JWT `alg=none` or disallowed symmetric alg | Rejected |
| Proof JWT contains private JWK fields or wrong `typ` | Rejected |
| Proof signed with K-A while AS stores `cnf.jkt(K1)` | Rejected for mismatch |
| Proof right key yet `ath` of T2 while using T1 | Rejected |
| Proof GET `/orders/42` used for POST `/orders/42` | Rejected for `htm` |
| Proof `/orders/42` used for `/orders/43` | Rejected for `htu` |
| Proof `iat` too old or future beyond skew policy | Rejected |
| Server requires nonce yet proof missing/wrong nonce | Challenged/rejected per policy |
| Two RS nodes receive same `jti` concurrently | At most one atomic claim succeeds in replay domain |
| Replay store unavailable | Do not pass by skipping `jti` check |
| RS uses unsynchronized per-node replay cache | Test exposes cross-node replay risk |
| Introspection returns `active: true` missing required `cnf` | Rejected or equivalent trusted binding mechanism |
| Introspection returns `active: false` despite valid proof | Token rejected |
| Token active, proof valid, yet wrong audience | Rejected |
| Token active, proof valid, yet missing scope | `403 insufficient_scope` |
| Token right audience/scope yet different tenant | Rejected by business authorization |
| mTLS-bound token sent without TLS client cert | Rejected |
| Client spoofs `X-Forwarded-Client-Cert` from Internet | Gateway strips/overwrites, never treated as TLS proof |
| Valid certificate yet thumbprint differs from `cnf.x5t#S256` | Rejected |
| TLS termination fails to pass trusted cert info | RS rejects, does not guess |
| Rotate DPoP key K1 → K2 yet reuse T1 bound to K1 | No automatic rebinding; new token required |
| Refresh token rotation/reuse | Refresh replay blocked per AS policy |
| Two identical business POST requests with different proofs | DPoP may accept both; separate business idempotency needed |
| Access token revoked while RS still caches `active: true` | Latency bounded by TTL/invalidation SLO |
| AS introspection times out, no trusted cache | Do not grant access |
| Logs/tracing/metrics contain raw tokens, private keys, or cert keys | Redaction tests detect and eliminate |

## 21. Design checklist and self-check questions

**Implementation checklist:**

- Distinguish **Bearer replay**, **DPoP proof replay**, **refresh-token reuse**, and **duplicate business operations**; they require different defenses.
- AS issues tokens bound to a **verified key/certificate**, storing confirmation metadata (`cnf.jkt` or `cnf.x5t#S256`) alongside scope/audience/expiry.
- RS uses authenticated introspection or a trusted verification source; **never accept a token just because `active: true`** when policy requires binding.
- For DPoP: verify signature/`alg`/`typ`/public JWK, `htm`, `htu`, `iat`, `jti`, `ath`, and `nonce` when required by server.
- `jti` must have reuse prevented within the **validity window**, with an **atomic and consistent** replay store across nodes in the replay domain; never fail-open on store failures.
- Match AS-confirmed `cnf.jkt` with the verified public key thumbprint, never taking it from client-asserted headers/queries.
- For mTLS: verify TLS client certificate and private-key possession at a trusted TLS layer; match `cnf.x5t#S256`; never trust certificate headers from the Internet.
- Never downgrade **DPoP/mTLS-bound** tokens to **Bearer** when proof/cert is missing or backend does not understand metadata.
- RS continues verifying **audience, per-operation scope, expiration, revoke/grant state, and resource/tenant permissions**.
- Distinguish **introspection `active:false`** from **AS/replay store unavailable**; never grant access when unable to verify.
- Design **token/key rotation and incident response**: old tokens do not automatically change bindings when private keys/certificates rotate; revoke/reissue per policy.
- Never log raw tokens, refresh tokens, DPoP proofs, private keys, client secrets, or sensitive certificate data; use controlled audit/correlation IDs.
- Measure replay rejections, freshness failures, key mismatches, replica/cache lag, and revocation SLOs; test end-to-end across gateway/AS/RS with multiple nodes.
- For financial/data-writing operations, add **business idempotency**, rather than relying solely on DPoP proof `jti`.

**Self-check questions:**

1. Why can an opaque token with `active: true` and right scope still be replayed if it is a pure Bearer token?
2. How does binding with DPoP/mTLS differ from audience, scope, and IP binding?
3. In DPoP, from which two objects are `jkt` and `ath` computed? Why can't they be used interchangeably?
4. Why must a `jti` replay store be atomic and shared across RS nodes handling the same replay domain?
5. What do `htm` and `htu` claims protect? Why doesn't DPoP automatically protect the entire query/body?
6. With a DPoP token sent to an RS, how do the `Authorization` and `DPoP` headers carry different information?
7. Why doesn't an HTTP header `X-Client-Cert` sent by a client prove mTLS private-key possession?
8. If a client rotates its DPoP private key, can an opaque token already bound to the old key immediately work with the new key?
9. Is a DPoP token exposed together with its private key still protected by binding? What measures are needed?
10. When AS introspection or the replay store times out, why can't proof verification simply be skipped?
11. Are two fund-transfer commands with fresh JWT proofs and different `jti`s necessarily one single business operation?

**Remember:** **preventing replay with binding** transforms an access token from a credential "needing only the string" into a credential **that must be accompanied by proof of possessing the recipient's private key/certificate**. With opaque tokens, the AS stores and publishes trusted binding metadata via introspection; the RS matches **DPoP `cnf.jkt` + JWT proof** or **mTLS `cnf.x5t#S256` + verified TLS certificate** on **every request**. Do not skip `jti` anti-replay, never downgrade to Bearer on errors, and always add scope, audience, TTL, revocation, caching/fail-closed, and resource permissions.

**Reference standards:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7638** — *JSON Web Key (JWK) Thumbprint*: https://www.rfc-editor.org/rfc/rfc7638.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
