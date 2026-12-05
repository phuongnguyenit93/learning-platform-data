# Token Binding Concepts

In OAuth 2.0, an **access token** is a credential that allows a client to call a **Resource Server (RS)** within the scope granted by the **Authorization Server (AS)**. If an access token is **opaque**, the token value is typically just a random secret string; the RS cannot read scope, audience, or expiration metadata from the string's format. The RS usually must query **token introspection** per RFC 7662 to learn whether the token is `active`, along with its `scope`, `aud`, `exp`, and related security constraints.

With a standard **bearer access token**, any party holding a still-valid token string can attempt to present it to the API. If the token is copied from logs, a browser, or an internal network, an attacker can **replay** the credential without proving they are the original client. **Token binding**, in the modern OAuth design sense, partially solves this problem: **binding an access token to a key or certificate of the presenting party**, requiring the API caller to provide additional **corresponding proof of possession**. A copied token **without the matching key/certificate** will be difficult to reuse successfully.

However, “token binding” has **two layers of meaning** that must be distinguished:

1. **The broad meaning used in OAuth architecture:** *sender-constrained access token* or *proof-of-possession (PoP)* — a token bound to the key holder, such as **DPoP (RFC 9449)** or an **mTLS certificate-bound access token (RFC 8705)**.
2. **The name of a previous protocol family:** **HTTP Token Binding** per RFC 8471, RFC 8472, and RFC 8473, based on the Token Binding mechanism at the TLS/HTTP layer. This historical protocol family must not be equated with every DPoP/mTLS model; when building new OAuth systems, evaluate **which sender constraint mechanisms the AS/RS/clients actually support** rather than assuming HTTP Token Binding is present.

This lesson belongs to the **Token binding** chapter and focuses on **concepts, trust models, binding information in the opaque token store/introspection, DPoP and mTLS verification flows, security limitations, implementation mistakes, and testing**. This is not a guide to implementing cryptographic algorithms from scratch; signatures, JWK, TLS, and certificate validation must use proven libraries and protocol stacks.

## 1. From Bearer Tokens to Sender-Constrained Tokens

### 1.1. Bearer token: presenting only the secret string

The client calls the API with:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT-opaque-example
```

If the token has not been revoked, matches the `orders-api` audience, has the `orders:read` scope, and satisfies object-level permissions, the RS can allow the request. **The security of a bearer token depends heavily on not exposing the token string**. Properly configured TLS protects data in transit, yet the token can still leak via logs, XSS, malware, proxies, or backups.

### 1.2. Sender-constrained token: adding proof of possession

With a bound token, the AS can store:

```text
opaque_access_token: AT-opaque-example
audience:            orders-api
scope:               orders:read
expires_at:          ...
confirmation:        thumbprint của public key hoặc client certificate
```

When calling the API, the client must present **both the token and proof matching the confirmation**. The RS checks:

```text
Token hợp lệ
  AND token dành cho API này
  AND token có đủ scope
  AND bên gửi chứng minh sở hữu khóa/chứng thư được bind
  AND chủ thể có quyền với đối tượng nghiệp vụ
```

**A stolen token string is no longer sufficient** if the attacker does not have the corresponding private key/certificate and cannot forge proof for the current request. However, token binding **does not eliminate** risk when the private key is also exposed, when malware has permission to sign on behalf of the client, or when the legitimate client itself performs unauthorized actions.

### 1.3. Flow comparison illustration

```mermaid
flowchart TD
    A[Client có access token] --> B{Loại token và policy RS}
    B -->|Bearer thuần| C[Gửi Authorization: Bearer]
    B -->|DPoP-bound| D[Gửi Authorization: DPoP + proof ký bằng khóa]
    B -->|mTLS-bound| E[Gửi token + kết nối TLS với client certificate]
    C --> F[RS xác minh active, aud, scope, exp]
    D --> G[RS xác minh active, cnf.jkt và DPoP proof]
    E --> H[RS xác minh active, cnf.x5t#S256 và chứng thư]
    F --> I[Kiểm tra quyền nghiệp vụ]
    G --> I
    H --> I
    I --> J{Mọi điều kiện đều đạt?}
    J -->|Có| K[Cho phép request]
    J -->|Không| L[Từ chối]
```

In every branch, **token validity and authorization still need to be checked**. Sender constraint only adds a security condition; it does not replace `scope`, `aud`, or `active` status.

## 2. Terms to Use Accurately

| Term | Meaning | Should not be confused with |
|---|---|---|
| **Bearer token** | A credential presented under the bearer-of-the-token model | JWT or opaque — both can be bearer tokens |
| **Opaque access token** | A token whose meaningful metadata the RS cannot read directly from the string | An unstealable token; an unbound token |
| **Sender-constrained token** | An access token whose usage condition is tied to the key/certificate holder | Merely having TLS or having a client ID |
| **Proof-of-possession (PoP)** | The sender proves control of the key associated with the credential | Merely knowing the token value |
| **Binding metadata** | Trusted data published by the AS describing the key/certificate bound to the token | An arbitrary header self-declared by the client |
| **Confirmation (`cnf`)** | A structure that can carry the key/certificate information to verify against | Proof that the token is still active |
| **DPoP** | Asymmetric key proof-of-possession at the HTTP application layer | Historical HTTP Token Binding or TLS mTLS |
| **mTLS certificate-bound token** | A token bound to a client certificate verified on the TLS connection | Only the AS authenticating the client with a secret |
| **Replay** | Re-sending a previously used credential or proof | Refresh token rotation — a different mechanism |
| **Token revocation** | The AS invalidates a token/grant before `exp` | Rotation/sender binding; these mechanisms can work together |

### 2.1. The name “token binding” can be misleading

Do not read the phrase `token binding` and assume that an application implements the **HTTP Token Binding RFC 8471–8473** standard. Many modern architecture documents use this phrase in the broader sense of **a token bound to a sender**. When writing an API contract, state it explicitly:

```text
access_token_transport = DPoP
binding_kind = jwk_thumbprint
binding_metadata = cnf.jkt
proof_required_per_request = true
```

or:

```text
access_token_transport = Bearer over mutually authenticated TLS
binding_kind = client_certificate_thumbprint
binding_metadata = cnf["x5t#S256"]
client_certificate_required = true
```

These snippets are **illustrative contract examples**, not literal standard configuration for a specific AS.

## 3. Why Is Token Binding Needed If TLS Is Already Present?

**TLS** protects the transport between two properly configured endpoints and verifies the server. It **does not guarantee** that the bearer token string will not be read after decryption at the client, gateway, or server. For example:

1. The client sends `Authorization: Bearer AT1` over HTTPS.
2. A reverse proxy terminates TLS and writes the full `Authorization` header to the access log.
3. An unauthorized party reads the log and copies AT1.
4. That party can resend AT1 to the same audience while it is still valid if the token is a plain bearer token without additional controls.

If AT1 is bound to a DPoP key or an mTLS certificate, **having only the AT1 string** is usually **not enough** to execute step 4.

### 3.1. What does token binding protect against?

| Scenario | Plain Bearer | Sender-constrained token |
|---|---|---|
| Only the access token is leaked in logs | Attacker can replay if permissions suffice and token is still active | Difficult to replay without the bound private key/cert |
| Token is sent to the wrong audience API | Standard RS must reject via audience check | Must also reject; binding does not replace audience |
| Access token **and** client private key are leaked | Can be abused | Can also be abused; binding no longer provides sufficient protection |
| Malware running on the device can invoke signing | Can use the token | Can generate valid proof via the key API; depends on device protection |
| Legitimate client uses token beyond its scope | RS must reject | RS must still reject; binding does not expand/reduce scope |
| Token is expired or revoked | RS must reject | RS must still reject; binding does not extend `exp` |
| Proof is copied and replayed | Not applicable if Bearer-only | Requires checking `jti`/nonce/time or TLS protection depending on mechanism |

**Token binding mitigates a specific form of replay; it is not an absolute defense against client or device compromise.**

### 3.2. Binding should not rely on guessing IP/device attributes

Do not use non-cryptographic attributes such as:

- `X-Forwarded-For`, public IP, or country.
- `User-Agent`, device model, or a client-set cookie.
- `client_id` or application name in the request.
- The domain the user currently has open.
- A self-declared `X-Token-Owner` header from the client.

These values can change legitimately, be modified by proxies, be spoofed, or fail to prove key possession. They can be used as additional risk signals, **not as a replacement for proof-of-possession**.

## 4. Where Does an Opaque Token Store Binding?

Not every access token carries self-readable claims. An opaque token may simply be:

```text
AT1 = Base64URL(CSPRNG_random_bytes)
```

The AS stores the data in the token store, for example:

```json
{
  "token_fingerprint": "<server-side-HMAC>",
  "kind": "access_token",
  "client_id": "orders-portal",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE",
  "sender_constraint": {
    "type": "dpop_jwk_thumbprint",
    "jkt": "<base64url-jwk-thumbprint>"
  }
}
```

This is an **illustrative internal schema**, not a mandatory OAuth or Redis schema. For mTLS, it can be stored as:

```json
{
  "sender_constraint": {
    "type": "mtls_certificate_thumbprint",
    "x5t#S256": "<base64url-sha256-cert-thumbprint>"
  }
}
```

Key points:

1. The AS **decides** the binding at issuance and stores trusted metadata.
2. The RS **receives the token and proof/certificate**, then compares against the binding **confirmed by the AS**.
3. An arbitrary `jkt` or `x5t#S256` sent by the client **does not prove the token was issued with that binding**.
4. **The HMAC fingerprint used for token lookup** is different from **the JWK thumbprint/certificate used for sender constraint**; do not mix the roles of the two.

### 4.1. Introspection can publish `cnf`

For a sender-constrained opaque token, the AS can return metadata:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<base64url-jwk-thumbprint>"
  }
}
```

`cnf` represents confirmation/binding according to the profile agreed upon by the AS/RS. **RFC 7662 does not require every introspection response to contain `cnf`**. A Resource Server requiring sender-constrained tokens must have a **trusted source of binding per the contract**; if required metadata is missing, do not automatically downgrade the token to bearer.

### 4.2. `cnf` metadata is not a private key

A JWK thumbprint (`jkt`) or SHA-256 certificate thumbprint (`x5t#S256`) is an **identifier of the key/certificate**, not the private key. The AS and RS do not need to receive the private key to verify. **The client must keep its private key**, and proof must be verified per current request.

## 5. Who Enforces Which Part?

| Component | Primary responsibility |
|---|---|
| **OAuth client** | Create/hold the key or client certificate, send the right proof/cert; keep tokens secret and never log private keys |
| **Authorization Server** | Authenticate grant/client, verify proof or certificate at issuance, bind token to verified key/cert |
| **Token store** | Store `active`, `exp`, scope, audience, client/grant, and binding metadata; support revocation |
| **Introspection endpoint** | Authenticate the RS caller, verify token state, return binding metadata per caller permissions |
| **Resource Server** | Verify the token is actually intended for the API, is still active, and proof/cert matches **on every request** per profile |
| **Gateway/sidecar** | Can act as a verification point or forward protected information; do not trust spoofed headers from the Internet |
| **Client-side KMS/HSM/keystore** | Protect the private key, reduce key-export risk, and support lifecycle/rotation |
| **Security/Operations** | Define binding policy, monitor replay, key incidents, revocation, and recovery |

**The AS issuing a bound token does not replace the RS verifying the sender on business requests.** Introspection returning `active:true` does not know whether the client **currently** connecting to the RS holds the matching private key/certificate unless the RS performs the check and enforces a trusted verification contract.

## 6. DPoP: Sender Constraint at the HTTP Application Layer

**DPoP — Demonstrating Proof-of-Possession** (RFC 9449) uses **the client's asymmetric key**. The client creates a JWT proof signed by the private key, containing information about the request to be made. The AS binds the access token to the **thumbprint of the JWK public key**. When calling the RS, the client sends the **token and DPoP proof**; the RS verifies the signature, request details, and binding.

DPoP is designed to be used with OAuth access tokens and can be applied **to opaque tokens**: the opaque token itself remains an unstructured string, while the RS retrieves `cnf.jkt` from introspection.

### 6.1. When the client requests a token

For example, a client has a valid authorization grant and sends a token request with a DPoP proof:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-DPoP-proof-JWT-for-token-endpoint>

grant_type=authorization_code&client_id=orders-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

This is an example of a **public client using PKCE** with DPoP. A confidential client must also authenticate according to its registered method. **PKCE is not token binding**: PKCE prevents authorization code interception in the flow; DPoP binds the token to the presenting party's key.

The AS verifies the DPoP proof at the token endpoint, along with the grant, client, and policy; it can then issue:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-DPoP-opaque-value",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type=DPoP` is an important indicator:** the client must present the token to the Resource Server according to the DPoP profile, **not switch to Bearer just because the token string is still opaque**. The AS must store `cnf.jkt` corresponding to the verified public key.

### 6.2. When the client calls the Resource Server

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP AT-DPoP-opaque-value
DPoP: <fresh-signed-DPoP-proof-JWT-for-GET-orders-123>
```

The RS receives two pieces of data:

- `Authorization: DPoP ...`: the access token used for the API.
- `DPoP: ...`: the signed proof JWT, binding the **current request** to the private key.

Do not treat these two headers as two independent OAuth tokens; the proof is not an access token and does not replace the requirement that the token must be `active:true`, have the right audience, and have sufficient scope.

### 6.3. What does a Proof JWT contain?

An example proof **protected header**:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x-coordinate>",
    "y": "<public-y-coordinate>"
  }
}
```

An example payload for a GET API request:

```json
{
  "jti": "f23d05ec-420a-4f4a-8f1d-c7bba93f4e14",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/123",
  "iat": 1796461220,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-issued-nonce-when-required>"
}
```

| Field | Role | What the RS must verify |
|---|---|---|
| `typ` | Identifies the JWT proof type | DPoP proof; do not accept other JWT types |
| `alg` | Supported asymmetric signing algorithm | Valid signature and algorithm allowed by policy; no `none` |
| `jwk` | **Public key** used to verify signature | Contains no private key; thumbprint must match token `cnf.jkt` |
| `jti` | Unique proof identifier | Detect replay within the acceptance window |
| `htm` | HTTP method | Matches the actual method, e.g. `GET` |
| `htu` | Target HTTP URI | Matches the URI after normalization per RFC 9449 rules |
| `iat` | Proof creation timestamp | Within the allowed time window with a tight skew budget |
| `ath` | Hash of the current access token | Matches the hash of the **exact token presented** |
| `nonce` | Server-issued nonce when required | Matches a valid nonce, aiding replay protection per profile |

In a DPoP proof for the token endpoint, **there is not yet an access token to attach `ath` to** in the normal issuance case; when **using an access token to call an RS**, `ath` is required by the profile. The `nonce` in the example above only applies **when required by the server**; not every deployment requires a nonce.

**Never include private key material in the JWT header `jwk`.** Publish only the public components.

### 6.4. How to compute `ath`

Per RFC 9449, `ath` is the **SHA-256 hash of the access token as bytes**, then **Base64URL without padding**. Node.js example code:

```javascript
import { createHash } from "node:crypto";

function computeAth(accessToken) {
  // DPoP access tokens in this example use ASCII-safe token syntax.
  return createHash("sha256")
    .update(accessToken, "ascii")
    .digest("base64url");
}

const ath = computeAth("AT-DPoP-opaque-value");
```

This is a **hash computation formula**, not code for signing or verifying a DPoP proof. Do not use `ath` alone as an authorization decision: if an attacker has the token string, they can also compute the hash, but they **cannot produce a valid signature with a private key they do not have**.

### 6.5. JWK thumbprint `jkt`

The AS and RS can identify a key via a **JWK thumbprint** per RFC 7638. For a public EC JWK, required members are canonicalized according to the corresponding RFC rules before hashing. The result is Base64URL-encoded to create the thumbprint:

```text
public JWK
    -> chuẩn hóa thành viên bắt buộc theo RFC 7638
    -> SHA-256
    -> Base64URL không padding
    -> jkt
```

**Do not hash the raw JSON arbitrarily**: key ordering, whitespace, or extra members can produce a different result. Use a tested JWK thumbprint library rather than hand-rolling canonicalization for production.

## 7. Resource Server Verifies a DPoP-Bound Opaque Token

```mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant S as Opaque Token Store
    C->>R: Authorization: DPoP AT1 + DPoP proof P1
    R->>A: POST /introspect token=AT1 (RS auth riêng)
    A->>S: Kiểm tra token, grant, expiry, revoke
    S-->>A: active + jkt + aud + scope + exp
    A-->>R: active=true, cnf.jkt=K1, aud=orders-api
    R->>R: Xác minh chữ ký proof và public JWK
    R->>R: Đối chiếu JWK thumbprint với cnf.jkt
    R->>R: Kiểm tra htm, htu, iat, jti, ath, nonce nếu cần
    R->>R: Kiểm tra audience/scope/exp và quyền order
    R-->>C: Cho phép khi tất cả điều kiện đạt
```

### 7.1. Order of security checks

Pseudocode:

```text
authorize_dpop_request(request, required_scope, object_id):
    token = extract_single_authorization_credential(request, "DPoP")
    proof = extract_single_dpop_proof(request)
    if token missing_or_malformed or proof missing_or_malformed:
        return DENY

    metadata = introspect_or_use_current_verified_cache(token, trusted_AS)
    if introspection_unavailable and no_current_cache:
        return SERVICE_UNAVAILABLE
    if metadata.active is not boolean true:
        return DENY
    if metadata.token_type != "DPoP":
        return DENY
    if metadata.cnf.jkt absent_or_malformed:
        return DENY

    public_jwk = verify_dpop_proof_signature_and_headers(proof)
    if public_jwk invalid:
        return DENY
    if jwk_thumbprint(public_jwk) != metadata.cnf.jkt:
        return DENY

    if proof.htm != current_http_method:
        return DENY
    if not htu_matches_effective_target_uri(proof.htu, request):
        return DENY
    if proof.iat outside_allowed_window:
        return DENY
    if seen_jti_for_bound_key_and_window(proof.jti, metadata.cnf.jkt):
        return DENY
    if proof.ath != SHA256_BASE64URL(access_token_bytes):
        return DENY
    if nonce_required and not verify_nonce(proof.nonce):
        return CHALLENGE_FOR_NONCE_OR_DENY

    if not audience_contains(metadata.aud, "orders-api"):
        return DENY
    if not exact_scope_match(metadata.scope, required_scope):
        return INSUFFICIENT_SCOPE
    if not time_limits_and_grant_policy_valid(metadata):
        return DENY
    if not principal_can_access_object(metadata, object_id):
        return DENY
    return ALLOW
```

**This is illustrative architecture, not production code.** Parsers and signing algorithms must comply with RFC 9449/JOSE, preventing algorithm confusion, JWK injection, token confusion, replay, and SSRF. Never allow a request if any sender constraint condition fails.

### 7.2. Checking the URI accurately in systems with a reverse proxy

DPoP `htu` binds the proof to the **HTTP URI of the request**, after normalization per profile; query and fragment are not used as the basis for `htu` matching per RFC 9449. With a gateway:

```text
Client thực gọi: https://api.example.test/orders/123
Backend thấy:    http://orders-service:8080/orders/123
```

If the backend computes the target URI from its internal hostname without a contract with the gateway, a valid proof may be rejected; if the backend **trusts `X-Forwarded-Host` injected by an Internet client**, an attacker can manipulate the result.

The design needs:

- A source to determine the **effective external URI** from trusted routing/gateway.
- Trust forwarded metadata only when set by an **authenticated proxy** with client-injected values stripped.
- Apply an `htu` normalization algorithm consistent with the profile.
- Do not replace URI matching with `startsWith("https://api.example.test")`.
- Test rewrites, prefix routing, HTTP methods, proxy TLS termination, and URL normalization.

### 7.3. Replay cache for `jti`

A properly signed proof can be copied by an attacker and sent to the **same method/URL within the valid window** if the RS does not check for replay. Track `jti` within an appropriate time window, bound to the key/sender and policy context:

```text
replay_key = HMAC(protected_key, "dpop:" || jkt || ":" || jti)
SET replay_key seen NX EX <bounded-proof-window>
```

If the `NX` operation fails because `jti` already exists, the proof may be a replay and must be rejected per policy. **The command above is illustrative only.** Real systems must consider:

- Atomicity when two requests with the same `jti` arrive concurrently.
- A shared replay store across RS nodes/regions or appropriate consistency guarantees.
- Replay window TTL, clock skew, cache outages, and capacity limits.
- Never logging the proof JWT or raw access token.
- Replay store failure state: **do not disable replay checking** just to preserve availability when policy requires strong sender constraints.

If using an RS/AS-issued nonce, still enforce `jti` requirements and the corresponding replay policy; **a nonce is not an automatic exemption from all replay checks**.

## 8. mTLS Certificate-Bound Access Tokens

**mTLS — mutual TLS** allows the **server to authenticate the client certificate during TLS connection establishment**. RFC 8705 describes both **OAuth 2.0 mTLS client authentication** and **certificate-bound access tokens**.

These two features are related but not identical:

1. **mTLS client authentication at the AS:** the client proves its identity when calling the token endpoint using a certificate according to its registered method.
2. **Certificate-bound access token:** the AS binds the issued token to the **client certificate thumbprint**, and the RS requires the matching certificate when the token is used.

**The AS merely using mTLS to authenticate the client at issuance does not prove the RS is enforcing certificate-bound tokens.** There must be binding metadata and enforcement on the API path.

### 8.1. AS issues a certificate-bound access token

The AS can store:

```json
{
  "kind": "access_token",
  "client_id": "warehouse-service",
  "audiences": ["inventory-api"],
  "scopes": ["inventory:read"],
  "status": "ACTIVE",
  "expires_at": 1796461800,
  "sender_constraint": {
    "type": "mtls",
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

Then the Resource Server introspects the token and receives:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "warehouse-service",
  "aud": "inventory-api",
  "scope": "inventory:read",
  "exp": 1796461800,
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

`x5t#S256` is the **Base64URL-encoded SHA-256 hash of the DER-encoded X.509 certificate** used to bind the token, per profile. It is **not** the HMAC fingerprint of the opaque token in the token store.

### 8.2. Client presents the token when calling the API

```http
GET /inventory/items HTTP/1.1
Host: inventory.example.test
Authorization: Bearer AT-mTLS-bound-opaque
```

The HTTP request above travels over **a TLS connection with a verified client certificate**. With mTLS certificate-bound tokens, the header can still be **`Authorization: Bearer`**; the binding lies in the **TLS client certificate**, not a DPoP header.

The RS needs to:

1. Verify the TLS handshake and certificate per trust policy.
2. Obtain the **actual client certificate** from the connection or from a trusted TLS terminator, via a tamper-resistant transfer path.
3. Compute the SHA-256 thumbprint of the verified cert per RFC 8705.
4. Compare it **exactly** against `cnf["x5t#S256"]` from token metadata published by the AS.
5. Check `active`, audience, scope, `exp`, token type, and data permissions.

If the certificate does not match, **reject even if the token is still active**.

### 8.3. mTLS through an API gateway

In many infrastructures, TLS terminates at the gateway:

```text
Client --mTLS--> API Gateway --mTLS/service-auth--> Inventory API
```

The backend might not directly see the client certificate. There are two models:

- **Gateway as the enforcement point:** the gateway verifies the client cert, thumbprint, and token binding; the backend only trusts an identity context protected on the internal path.
- **Backend verifies attestation forwarded by the gateway:** the gateway can forward the thumbprint/attestation over an authenticated, tamper-resistant internal channel, and the backend verifies the source and policy.

**Never accept `X-Client-Cert` or `X-Client-Cert-Thumbprint` self-supplied by an Internet client** as proof of TLS client authentication. Ingress must strip spoofed headers and only populate verified information. If the backend has a path bypassing the gateway, block it at the network layer or enforce appropriate authentication directly.

### 8.4. Certificate rotation

If token AT1 is bound to certificate C1, switching to C2 **does not automatically turn AT1 into a C2-bound token**. It is necessary to:

1. Issue a new certificate/key per PKI policy.
2. Have the AS issue a new access token bound to C2 if the grant/policy allows.
3. Have the client use the new token over a connection presenting C2.
4. Retire C1 and handle remaining live C1-bound tokens according to plan.
5. When C1 is compromised, prioritize revocation/containment rather than prolonged overlap.

Do not rebind an old access token just because the client sends a new certificate without AS approval.

## 9. Comparing DPoP, mTLS, and Plain Bearer

| Characteristic | Plain Bearer | DPoP-bound access token | mTLS certificate-bound access token |
|---|---|---|---|
| Requires a secret token? | Yes | Yes | Yes |
| Requires proof of key possession? | No in plain Bearer protocol | Yes, signed DPoP proof | Yes, private key of client certificate in TLS |
| Typical HTTP authorization scheme | `Bearer` | `DPoP` | `Bearer` (with mTLS) |
| Proof in request | Token | `DPoP` proof header | Connection's client certificate |
| Binding metadata visible via introspection | `cnf` not required | `cnf.jkt` | `cnf["x5t#S256"]` |
| Replay checks | Relies on expiry, scope, audience, revocation, and other controls | `jti`, `iat`, `htm`, `htu`, `ath`, nonce when needed | TLS connection/certificate and policy; no DPoP `jti` by default |
| Suitable for public clients | Bearer is simple but easily replayed if leaked | Can be suitable if key protection and JS/XSS risk are evaluated | Often harder for browsers/consumer devices |
| Suitable for service-to-service | Yes, but risks token leak | Yes, if libraries/key distribution support it | Often fits infrastructure with PKI/mTLS |
| When token string leaks without key/cert | Risk of reuse | Insufficient to produce a valid proof | Insufficient to authenticate with the right cert |
| Needs `active`/aud/exp/scope checks? | Yes | Yes | Yes |

**Do not choose a mechanism simply because “DPoP is stronger than mTLS” or vice versa.** Choose based on client type, key-holding capability, gateway/mesh architecture, AS/RS support, threat model, and operational cost.

## 10. Token Binding Does Not Replace Scope, Audience, and Business Authorization

Suppose the AS issues an opaque AT:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<thumbprint-key-A>"
  }
}
```

A request with a valid DPoP proof signed by key A **must still be rejected** if:

- The token has been revoked or expired.
- The token is sent to `payments-api` instead of `orders-api`.
- The endpoint requires `orders:write` while the token only has `orders:read`.
- Subject `employee-123` tries to read an order belonging to another tenant.
- The proof uses the right key, but `htm`/`htu` does not match the request.
- The DPoP `jti` was already used or `ath` belongs to a different token.

Do not use sender binding to infer **all permissions of the key holder**. The key proves a relationship to the token; it does not prove the subject is allowed to perform every operation.

### 10.1. Avoiding confusion between client ID and binding

`client_id=orders-portal` in introspection identifies the client to which the token was issued. A token thief can send that exact token string; the RS looking at metadata still sees `client_id=orders-portal`. **Client ID is not proof.** DPoP/mTLS requires proving possession of the key/certificate bound to the token on the request.

## 11. Token Binding and Refresh Tokens

A Refresh Token (RT) allows a client to request a new access token at the token endpoint while the grant remains valid. **An RT is not used to call a Resource Server.** Sender constraints can be applied to the access token, the refresh token, or both depending on the OAuth profile and AS policy.

### 11.1. DPoP or mTLS can protect an RT

If the refresh token is bound by the AS to a client key/cert, the AS must verify the corresponding proof when the client uses the RT:

```text
Client -> AS token endpoint:
  refresh_token = RT1
  proof_of_sender = DPoP proof hoặc mTLS cert phù hợp

AS:
  RT1 còn hạn/chưa revoke?
  RT1 thuộc đúng client/grant?
  Sender proof hợp lệ và khớp RT binding?
  Scope/resource không vượt grant?
  Cho phép cấp AT2 (và RT2 nếu rotation policy)?
```

**Sender-constrained RT** and **refresh token rotation** are **two distinct measures**. RFC 9700 requires public clients with RTs to use an appropriate replay-prevention mechanism, such as sender constraints or RT rotation per the BCP. Applying both can increase control, but requires handling concurrency and key lifecycle.

### 11.2. RT rotation and bound keys

When RT1 is single-use and the AS issues RT2:

- The AS must enforce **single-use** if implementing rotation.
- Multi-tab/multi-process clients need **single-flight** coordination to avoid unintentional resending of RT1.
- The AS needs **atomic state change/CAS** to prevent two concurrent refresh requests with the same RT1 from both succeeding.
- If rotating the DPoP/mTLS key at the same time as refreshing, the AS must define a clear **rebind** policy; do not let a client arbitrarily rebind a stolen RT to a different key.
- Replay detection may revoke the entire RT family; recovery and auditing are required.

**The binding of a new access token is not automatically required to be 100% identical to the binding of the old RT** in all implementations; the AS decides based on profile/grant and valid proof. Never allow privilege escalation or key swapping that bypasses authentication.

### 11.3. PKCE, RT rotation, and token binding complement each other

| Mechanism | Primary problem addressed |
|---|---|
| PKCE | Prevents authorization code interception in the code flow |
| RT rotation | Detects/mitigates abuse of a reused RT |
| Sender-constrained RT | Reduces RT replay if the attacker lacks the key/certificate |
| Sender-constrained AT | Reduces replay of a copied AT |
| Introspection/revocation | Checks status and blocks tokens before expiry |

**Do not pick one mechanism and ignore the other requirements.** A secure OAuth system typically combines multiple layers.

## 12. Binding and Key Lifecycle

### 12.1. DPoP key rotation

An AT is bound to `jkt(K1)`. If the client switches to key K2:

```text
AT1.cnf.jkt = JWK-thumbprint(K1)
DPoP proof với K2 + AT1 -> RS từ chối
```

Typically, the client must request a **new AT bound to K2** following the AS-approved flow. Do not replace `cnf.jkt` using client-supplied data at the RS. When K1 is compromised, evaluate both K1-bound tokens and related RTs/grants; revoke and issue new credentials as needed.

### 12.2. mTLS certificate rotation

```text
AT1.cnf["x5t#S256"] = thumbprint(C1)
Client kết nối với C2, trình bày AT1 -> RS từ chối
```

Planned cert rotation can have a window where **the client uses AT1+C1 and AT2+C2 in parallel**, but each pair must match properly. If C1 is compromised, do not keep old tokens/certs active merely to wait for rollout completion.

### 12.3. Opaque token store lookup HMAC is not a sender key

A system may use:

```text
lookup_key = HMAC(K_AS_lookup, opaque_access_token)
```

`K_AS_lookup` is held by the AS to look up token records. **This is not a DPoP private key or mTLS client private key.** Rotating `K_AS_lookup` must handle live tokens via key versions/dual-read/migration; doing so does not rebind tokens to a different client key.

### 12.4. Revocation faster than rotation schedules

If a key is compromised:

1. Assess which tokens/grants/RT families are bound to that key.
2. Revoke according to risk scope and security policy.
3. Update the AS/token store, synchronizing state and caches.
4. Issue new tokens/keys from a trusted source, avoiding restoration of the compromised key.
5. Verify that RSs/gateways in all regions actually reject old tokens.

**Do not wait for `exp` or the scheduled key rotation** if evidence of compromise requires immediate blocking.

## 13. When a Token Is Revoked: Sender Constraint Has No Veto Power

An opaque token can be marked `REVOKED` by the AS in the KV store or invalidated via grant/client epoch. New introspection:

```json
{"active": false}
```

The RS **rejects the token**, even if the request carries a properly signed DPoP proof or a valid mTLS certificate. Binding only proves a **key-possession relationship**; it does not revive an invalidated token.

### 13.1. Introspection cache and proof replay cache are two separate stores

| Cache component | What it stores | Survival rules |
|---|---|---|
| **Positive introspection cache** | Verified `active:true`, scope, audience, `exp`, `cnf` | TTL must not exceed token `exp` and revocation policy |
| **DPoP replay cache** | Used `jti`/thumbprint or proof fingerprint | TTL per proof window, atomic anti-replay |
| **AS token store** | Token/grant/key binding state | Authoritative source for `active`/revocation per policy |
| **Client token cache** | AT/RT and usage deadline | Protect credentials, refresh on time; does not decide RS authorization |

An RS caching `cnf.jkt` from introspection **must still verify the DPoP proof on every request**. Do not cache a decision that “the client proved key possession once” and skip `jti`, `htm`, `htu`, and `ath` on subsequent requests.

### 13.2. Bounding positive cache by `exp`

```text
positive_cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

For example, if the RS caches for 15 seconds but the token has 4 seconds left until `exp`: do not use `active:true` metadata for more than 4 seconds. If the AS does not provide `exp` and the RS contract requires an absolute limit, reject or use a guaranteed alternative time source; do not guess lifetime from token length.

### 13.3. AS/introspection outage

If the AS times out or returns `5xx`:

- The RS may only use a **still-valid positive introspection cache** if policy allows, while still verifying the proof/cert for the current request.
- Do not extend the cache past its TTL because the AS is unavailable.
- Do not treat an unintrospected token as valid solely because the DPoP proof has a good signature.
- If no valid trusted token result is available, **fail closed**, typically with a service error such as HTTP `503`.
- The replay cache also needs its own fail-safe; do not skip replay checks when the `jti` store is unavailable if policy mandates them.

**A timeout is not proof that `active:false`**, and a valid proof is not proof that `active:true`.

## 14. Threat Model: What Does the Attacker Have?

A sender constraint evaluation must specify which components the attacker has compromised.

### 14.1. Only the bearer/DPoP-bound token string

The attacker has `AT1` but does not have key K1. If AT1 is **plain Bearer**, the attacker can use it while valid and for the right audience. If AT1 is **DPoP-bound**, the attacker cannot generate a valid proof with K1; if **mTLS-bound**, without C1/private key the attacker cannot complete the appropriate client certificate authentication step.

### 14.2. Token and an old proof

The attacker obtains `AT1` and a previously used DPoP proof P1. With a **`jti` replay cache**, the repeated proof must be rejected. `htm`/`htu`/`ath` also limit reusing the proof on a different method, URL, or token. Short time windows, nonces where applicable, and replay store synchronization policies further reduce risk.

**If the replay cache is only local to one node and another request hits a different node**, the proof can be reused unless consistency/routing guarantees prevent it. This is a **distributed security state** problem, not merely signature verification.

### 14.3. Token and private key/certificate

If the attacker has both the token and the key/certificate, sender constraint is no longer sufficient to stop replay. You must:

1. Revoke affected ATs/RTs/grants.
2. Rotate keys/certs via a secure process.
3. Prevent issuing new tokens from compromised credentials.
4. Investigate logs, client sessions, and the exfiltration vector.
5. Verify actual denial at the RS after cache/replication.

### 14.4. Malware or XSS with permission to call signing functions

A private key marked **non-exportable** may not be readable, yet malicious code running in the same environment can still **ask the key API to sign a proof**, depending on the access model. Therefore, DPoP does not by itself solve XSS, compromised client runtimes, or API permission abuse by a legitimate application.

Browser architectures can consider BFF, CSP, session/CSRF protection, and appropriate key storage areas. **Choosing DPoP does not permit skipping XSS defenses and object-level authorization.**

### 14.5. Legitimate client using the wrong scope/audience

This is not a token-copying attack; the proof may still be completely valid. The RS must reject if the token is not intended for the API or lacks sufficient scope. Binding does not guarantee that every action by the client is permitted.

## 15. Token Binding in Gateways, Service Meshes, and Multi-Region

### 15.1. Gateway performs full verification

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Authorization Server
    participant S as Orders Service
    C->>G: AT + DPoP proof hoặc mTLS certificate
    G->>A: Introspect AT bằng RS credentials
    A-->>G: active, aud, scope, exp, cnf
    G->>G: Kiểm tra binding và quyền route
    G->>S: Internal authenticated context
    S->>S: Kiểm tra quyền object/tenant
    S-->>G: Kết quả
    G-->>C: HTTP response
```

This model is only secure if:

- The backend **cannot be called directly** from untrusted networks to bypass the gateway.
- The gateway strips client-supplied internal headers before constructing the identity context.
- The gateway → backend connection is authenticated/protected; the backend verifies the context came from the actual gateway.
- DPoP `htu` is computed from the **URI the client actually called**, not a contextually wrong internal host.
- The gateway checks sender constraints on every request or passes sufficiently strong proof for the backend to enforce properly.
- The backend continues checking **permissions on business resources**.

### 15.2. mTLS certificate at the TLS terminator

If the gateway terminates mTLS, the backend should not simply read `req.headers["X-Client-Cert"]` and trust that as the caller's certificate. A **trusted channel** and verification performed by the gateway are needed; if external headers are forwarded intact, an attacker can spoof the binding.

### 15.3. DPoP replay across multiple nodes

With multiple RS instances:

```text
Request 1: P1 jti=abc -> node A -> accept
Request 2: P1 jti=abc -> node B -> nếu B không biết A đã thấy jti
```

A **shared replay detection mechanism or other proven consistency guarantee** must be designed. When multi-region uses eventual replication, evaluate the cross-region replay window rather than measuring only local test success.

### 15.4. Token exchange between microservices

A backend receives a token bound to the client key with `aud=frontend-api`, and then needs to call `payments-api`. Do not simply forward that token:

- The wrong audience may cause the downstream service to reject it.
- The client's proof is signed for the request to the frontend, not automatically matching the backend → downstream request.
- The backend does not possess the client's private key and must not impersonate the client.

If delegation is needed, use **token exchange** per RFC 8693 or an AS-supported on-behalf-of mechanism to obtain a new token intended for downstream, with subject/actor/permissions controlled by the AS.

## 16. Setting Policy at the AS and RS

An explicit **binding contract** should be written for each API and client type.

| Item | Illustrative value |
|---|---|
| Resource Server | Orders API |
| Trusted Issuer | `https://auth.example.test` |
| Audience | `orders-api` |
| Token format | Opaque access token |
| Sender constraint | `DPoP` mandatory for public clients |
| Token type | `DPoP` |
| Confirmation metadata | `cnf.jkt` |
| Proof per request | Mandatory |
| Proof signing algorithms | Allow reviewed asymmetric algs |
| Proof replay | Check `jti` within configured window |
| Method/URI/token hash | Check `htm`, `htu`, `ath` |
| Audience/scope | Exact audience match, per-endpoint scope |
| Positive cache | TTL bounded by `exp` and revoke SLO |
| Missing `cnf` | Reject on binding-required endpoints |
| Unable to verify | Fail closed, appropriate service error |
| Key rotation | New AT must bind to new key |

This table is an **illustrative contract**, not values to use verbatim for every AS. For APIs using mTLS, replace the proof method with certificate verification and `cnf["x5t#S256"]` metadata.

### 16.1. Migration policy from Bearer to DPoP

If an API currently accepts bearer tokens and wants to migrate:

1. Inventory clients/SDKs/browsers/BFFs and their ability to generate and store private keys.
2. Configure the AS to issue DPoP-bound ATs for the appropriate grants.
3. Deploy RS/gateway support for DPoP verification **before** requiring clients to use it.
4. Canary a group of clients; verify `cnf.jkt` and proofs on real request paths.
5. Monitor `invalid_dpop_proof`, nonce challenges, URL rewrites, and replay.
6. If temporarily accepting Bearer and DPoP concurrently, **tie clear policy to token type and endpoint**; never allow a DPoP-bound token to be used as Bearer.
7. Complete the migration, disable unauthorized fallbacks, and measure errors and audits.

**Accepting legacy Bearer tokens during a transition period is a time-bounded risk decision**, not an automatic mechanism of RFC 9449. Do not maintain fallbacks indefinitely just because a few clients have not upgraded.

## 17. Error Handling for Bound Tokens

Errors must be categorized by layer:

| Scenario | Meaning | Illustrative handling |
|---|---|---|
| No access token on token-required endpoint | Missing credential | `401`, appropriate challenge |
| Token revoked/expired | Invalid | `401`, `invalid_token` where appropriate |
| DPoP-bound token but request uses `Bearer` | Wrong presentation scheme | Reject, do not downgrade |
| Token active but missing `cnf` on binding-required API | Missing trusted binding evidence | Reject |
| Proof JWT has invalid signature/`alg`/`typ` | Invalid proof | Reject per DPoP profile |
| `jkt` does not match token | Sender did not prove the right key | Reject |
| Wrong `ath`/`htm`/`htu` | Proof meant for a different token/request | Reject |
| Reused `jti` | Proof replay | Reject, log risk signal |
| New nonce needed | No valid nonce yet | DPoP nonce challenge per RFC 9449 |
| mTLS certificate does not match `x5t#S256` | Wrong sender constraint | Reject |
| Right binding but missing scope | Insufficient permissions | `403`, `insufficient_scope` if appropriate |
| Right binding and scope but wrong object tenant | Missing business permission | `403` or `404` per policy |
| AS/introspection `5xx` error | Unable to verify token | Valid non-expired cache or fail closed, e.g. `503` |
| Replay cache outage | Cannot prove proof wasn't replayed | Handle per fail-safe policy; never silently bypass check |

### 17.1. DPoP nonce challenge example

A Resource Server enforcing nonces may respond per profile:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server-generated-nonce>
```

The client creates a **new proof** containing the requested nonce, a valid signature, and a fresh `jti`; do not merely resend the old proof. Error responses at the token endpoint may differ from the RS; follow RFC 9449 and the AS/RS libraries in use. **A nonce challenge does not mean the access token was granted additional permissions.**

### 17.2. HTTP 401 from introspection is not a failed proof

If the RS calls AS introspection and the AS returns 401 because the **RS credentials** are wrong, that is an integration/caller-authentication error. Do not conclude the user's token was revoked. Only when the AS returns **200 with `{"active":false}`** is it an inactive token result per contract.

## 18. Practical Scenario: Orders API and Payments API

The platform has:

- **Orders Portal:** OAuth public client with Authorization Code + PKCE and DPoP.
- **Authorization Server:** issues opaque ATs, stores `cnf.jkt` in the token store, and supports introspection.
- **Orders API:** `aud=orders-api`, scope `orders:read`/`orders:write`, requires DPoP.
- **Payments API:** audience `payments-api` and its own policy.

The AS issues AT1:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800,
  "cnf": {
    "jkt": "<key-A-thumbprint>"
  }
}
```

| Request / event | Token/proof | Checks | Result |
|---|---|---|---|
| Read order of an allowed tenant | AT1 + DPoP proof signed by K-A with valid `htm`/`htu`/`ath` | Active, key, scope, audience, tenant all valid | Allow |
| Attacker takes AT1 from logs | Only AT1, no K-A | Cannot generate valid proof | Reject |
| Attacker reuses old proof | AT1 + proof with seen `jti` | Detected by replay cache | Reject |
| Client switches to K-B but uses AT1 | K-B proof, AT1 bound to K-A | `jkt` mismatch | Reject |
| Client sends AT1 as Bearer | `Authorization: Bearer AT1` | Wrong token presentation profile | Reject |
| Read Orders with valid proof but token lacks `orders:read` | AT has right binding but wrong scope | Insufficient scope | 403 / `insufficient_scope` |
| Read order of another tenant | Binding and scope valid | Object-level/tenant policy fails | Reject |
| Send AT1 to Payments API | DPoP proof matches Payments URL but `aud=orders-api` | Wrong audience | Reject |
| AT1 revoked at AS | Proof K-A still valid | Introspection `active:false` | Reject |
| AS timeout, cache expired | Proof valid but token state unverified | Fail closed | Service error |

Key takeaway: **both the token and the proof can be cryptographically valid while the request is still unauthorized** due to missing scope, wrong audience, or insufficient data permissions.

## 19. Practical Scenario: Inventory Service Using mTLS

Backend `warehouse-sync` has client certificate C1 and access token AT2 bound to C1's thumbprint:

```text
AS:
  client_id = warehouse-sync
  aud = inventory-api
  scope = inventory:read
  cnf["x5t#S256"] = thumbprint(C1)

RS request:
  Authorization: Bearer AT2
  TLS client certificate = C1
```

The API verifies mTLS and introspection:

1. TLS connection carries certificate C1 valid under trust policy.
2. Introspection `active:true` and `aud=inventory-api`.
3. `cnf["x5t#S256"]` matches C1's thumbprint.
4. Scope `inventory:read` suffices for the endpoint.
5. Accessed data is within service permissions.

If certificate C1 is replaced with C2 during a rotation while the client still sends AT2, **the RS must reject** until the AS issues a token bound to C2 or a trusted transition mechanism is designed. Never turn off certificate binding to fix a cutover error.

## 20. Token Binding Test Matrix

| Test case | Input / scenario | Expected |
|---|---|---|
| Valid opaque token, no proof on DPoP-only API | Active AT but missing DPoP header | Reject |
| DPoP AT using Bearer scheme | `Authorization: Bearer AT-DPoP` | Reject, do not downgrade |
| Valid DPoP proof | Valid signature, `jkt`/request/hash/replay pass | Pass sender constraint step |
| Proof with invalid signature | JWT payload tampered | Reject |
| Proof using `alg=none` | No accepted signature | Reject |
| JWK contains private member | Header includes secret/private key | Reject per parser/profile, never accept invalid JWK |
| JWK differs from bound key | `cnf.jkt=K-A`, proof signed with K-B | Reject |
| Missing `cnf.jkt` | Token active but RS requires DPoP binding | Reject |
| Wrong `htm` | GET proof used for POST | Reject |
| Wrong `htu` | Orders proof used for Payments | Reject |
| Proxy URL rewrite | `htu` uses public URI, backend sees internal URL | Accept only per canonical trusted route |
| Wrong `ath` | Proof for AT1 used with AT2 | Reject |
| Missing `ath` at RS | DPoP proof request carrying access token | Reject per RFC 9449 |
| `iat` outside window | Proof too old/too far in future | Reject |
| Duplicate proof `jti` | Request 2 reuses same proof | Reject via replay detection |
| Duplicate `jti` across nodes | Replay across multiple RS instances | Must not bypass due to local cache |
| Wrong or missing nonce when required | Server requires nonce | DPoP nonce challenge/deny per profile |
| Valid proof but inactive AT | Introspection `active:false` | Reject |
| Valid proof but wrong audience | `aud=payments-api` calls Orders | Reject |
| Valid proof but missing scope | Endpoint needs write, token only read | Reject `insufficient_scope` where appropriate |
| Valid proof but wrong tenant | User lacks data permission | Reject |
| Client key rotation | AT1 bound to K1, K2 proof | Reject, requires AT bound to K2 |
| Token leaked, key not leaked | Attacker only has AT1 | Insufficient to call DPoP RS |
| Token + key leaked | Attacker has both | Assume binding insufficient; revoke/incident response |
| mTLS cert matches | AT has `cnf.x5t#S256` matching cert | Pass sender check |
| mTLS cert mismatch | AT bound to C1, request uses C2 | Reject |
| mTLS termination at gateway | Backend receives protected identity context | Do not trust spoofed client headers |
| mTLS without client cert | Bound token but request has no cert | Reject |
| AS introspection error | Timeout, token cache expired | Fail closed, do not treat proof as valid token |
| Active cache near `exp` | Token has 4s left, cache TTL policy is 15s | Positive cache does not exceed 4s |
| Token revoked | Cache TTL expires/invalidated | RS rejects after revoke within SLO |
| Replay store outage | Unable to write/read `jti` | Do not bypass proof replay policy |
| Multi-issuer | Same `jkt` but different token issuer | Reject untrusted issuer/AS |
| AS HMAC lookup key rotation | Old tokens still have accurate binding | Introspection works per key-version policy |
| Token exchange | Frontend-bound token sent downstream with wrong aud | Do not forward directly; must use valid grant/exchange |
| Log redaction | Request contains AT/proof | Do not log raw AT, proof, private key, or secret |

Testing must go end-to-end through **client → proxy/gateway → RS → AS/introspection → token store**, covering HTTP/1.1/HTTP/2, multiple instances, and branches for timeouts, invalidation, and certificate rotation. Signature unit tests alone **do not prove** the system properly enforces token binding.

## 21. Monitoring and Operations

### 21.1. Required metrics

| Metric | Operational question |
|---|---|
| `sender_constraint_required_requests` | How many requests require DPoP/mTLS? |
| `dpop_proof_invalid_signature` | Is there a spike in invalid proof signatures? |
| `dpop_jwk_binding_mismatch` | How many requests fail to match `cnf.jkt`? |
| `dpop_ath_mismatch` | Are proofs being paired with the wrong access token? |
| `dpop_jti_replay_detected` | Are proofs being replayed? |
| `dpop_nonce_challenges` | Are clients having nonce synchronization issues? |
| `mTLS_certificate_mismatch` | Are there client/cert rotation errors? |
| `missing_confirmation_metadata` | Is AS introspection omitting `cnf` when APIs require it? |
| `introspection_latency_p95_p99` | Is token verification causing high load/latency? |
| `positive_cache_hit_miss` | Is token caching working with proper TTL? |
| `revocation_to_denial_latency` | How quickly are compromised tokens blocked? |
| `replay_store_errors` | Is the anti-replay store failing or out of sync? |
| `gateway_forwarded_identity_rejections` | Are requests spoofing trusted headers? |

Do not include **raw access tokens, DPoP proofs, private JWKs, refresh tokens, client secrets, or full certificate private material** in logs/tracing/metrics. Use request IDs, protected token fingerprints/HMACs, error codes, and key versions.

### 21.2. Common symptoms during rollout

- **DPoP proof valid locally but RS reports wrong `htu`:** check TLS termination, public host/prefix, URL normalization, and proxy metadata trust.
- **Spike in `invalid_dpop_proof` after key rotation:** clients may be using a K1-bound token with a K2 proof.
- **One node accepts a replayed proof while another does not:** replay cache is not shared consistently.
- **Newly issued AT shows inactive in introspection:** AS instance or token store has not seen issuance yet; check consistency/read-after-write.
- **mTLS cert mismatch after canary:** client rotated its cert without rotating the access token bound to the new cert.
- **Binding valid but API returns 403:** check scope and object-level authorization; never disable binding to “fix” the error.

## 22. Common Misconceptions

**“Opaque tokens cannot do token binding because they don't contain JWT claims.”** False. The AS stores the binding in token metadata and publishes it via introspection; the RS checks the proof/cert.

**“Token binding just means having TLS.”** False. TLS protects the transport; a bearer token read from logs can still be replayed. Sender constraint adds proof of key/certificate possession.

**“Token binding means tying the token to an IP or User-Agent.”** Incorrect under PoP. IP/UA is not cryptographic proof of the key holder.

**“`client_id` in introspection proves the caller is the client.”** False. A stolen token still has the same `client_id`; PoP per profile is needed to resist replay.

**“DPoP only works with JWT access tokens.”** False. A DPoP proof is a JWT, while **the bound access token can be opaque**; binding metadata can come via RFC 7662 introspection.

**“The DPoP proof is the access token.”** False. The proof JWT is signed for the request, whereas the access token is a separate credential.

**“A valid DPoP signature is enough.”** False. You must check that `jkt` matches the token, plus method, URI, time, `jti` replay, `ath`, nonce when required, and token scope/audience/status.

**“Having `cnf.jkt` means every request is already proven.”** False. `cnf` only describes the binding; the RS must verify the current proof.

**“Using a DPoP-bound token with `Authorization: Bearer` is fine too.”** False per the DPoP profile. Never downgrade sender constraints.

**“An mTLS-bound token must use `Authorization: mTLS`.”** False. The token can use the **Bearer header** while being bound at the TLS client certificate layer.

**“The AS using mTLS client authentication means the RS automatically enforces certificate-bound tokens.”** False. Binding metadata must be issued and enforced at the RS.

**“An `X-Client-Cert` header proves mTLS.”** False if clients can set that header themselves; only trust information from an authenticated terminator/proxy.

**“DPoP/the key holder has permissions across every tenant.”** False. Sender binding does not replace audience, scope, or tenant/object authorization.

**“DPoP completely protects against XSS.”** False. Malware/XSS can abuse the client runtime or signing functionality depending on the environment, even if the private key is non-exportable.

**“DPoP proof `jti` doesn't need caching because the JWT has `iat`.”** False. A proof within a valid `iat` window can still be replayed; `jti` must be controlled per profile.

**“Rotating a DPoP key/cert automatically updates the binding for old tokens.”** False. Old tokens remain bound to the issued key/cert; a new token or an AS-approved rebind mechanism is required.

**“If a token is revoked but the proof is valid, the RS can let it through.”** False. `active:false` always causes the token to be rejected.

**“An active introspection cache means DPoP proofs can be skipped for 15 seconds.”** False. Caching token metadata does not replace verifying a fresh proof on every request.

## 23. Token Binding Design Checklist

1. **Choose the right threat model:** aim to reduce replay of copied tokens, without treating PoP as complete protection against a compromised client.
2. **Distinguish bearer, opaque, sender-constrained, and legacy HTTP Token Binding** in architecture documentation.
3. **Select a concrete mechanism** suited to clients and infrastructure: DPoP RFC 9449 or mTLS RFC 8705 where supported.
4. **Define AS issuance policy:** grant/client/resource/scope, proof of key possession, token type, and binding metadata.
5. **Protect private keys/certificates** with an appropriate keystore/KMS/HSM; never log or export private material.
6. **Store trusted `cnf`/binding** in the opaque token store and publish it to RSs via an authorized introspection channel.
7. **RS verifies `active`, right issuer/AS, and audience**, never treating proof as a substitute for token verification.
8. **DPoP RS checks** signature/JWK, `typ`/`alg`, `jkt`, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when present.
9. **Atomic DPoP replay store** with consistency suitable for multiple instances/regions; never bypass on outage.
10. **mTLS RS verifies the current certificate**, chain/trust policy, and `cnf["x5t#S256"]`.
11. **Protect proxy/gateway boundaries**: do not trust forwarded certificate/identity headers from the Internet, and block bypasses.
12. **Do not downgrade DPoP/mTLS tokens** to plain bearer when proof or cert is missing.
13. **Scope and object-level authorization** remain enforced on every endpoint/tenant.
14. **Cache introspection with proper TTL**, never exceeding `exp`/revocation policy; proof validation is a separate per-request step.
15. **AS errors never become default authorization**; fail closed when the token has no trusted verification result.
16. **Token binding and RT rotation** are configured separately; handle RT family replay/concurrent refreshes with CAS.
17. **Key/cert rotation must accompany new token bindings**, not using old tokens with different keys.
18. **Revoke rapidly on compromise**, assessing ATs/RTs/grants/keys rather than merely swapping certs/secrets.
19. **Test multi-issuer, multi-region, proxy rewrites, and replay**, not just a single successful HTTP request.
20. **Observe secure auditing**: fingerprints, correlation IDs, and error codes, without leaking tokens/proofs/secrets.
21. **Time-bound migration** if moving from Bearer to DPoP/mTLS, without maintaining indefinite fallbacks.
22. **Explicitly define “binding” in contracts** to avoid confusing historical HTTP Token Binding with modern sender constraints.

## 24. Conclusion

**Token binding** in the broad OAuth 2.0 sense is **binding access token usage rights to the ability to prove possession of a key/certificate held by the request sender**. It reduces **replay risk when only the access token string is exposed**, but does not replace checks for **status, audience, scope, expiration, tenant, and object permissions**.

With **opaque access tokens**, the Authorization Server can store binding in the token store and publish `cnf` metadata via **RFC 7662 introspection**. The Resource Server must verify the sender proof/cert **on the current request**: **DPoP** uses a signed proof JWT and `cnf.jkt`; **mTLS certificate-bound tokens** use a client certificate alongside `cnf["x5t#S256"]`. These mechanisms are independent of whether the token is opaque or JWT, and independent of the HMAC key used for token lookup.

A design can operate safely when it properly handles **key protection, replay detection, trusted proxies, multi-region, key rotation, caching, revocation, and fail-closed behavior**. Most importantly: **an exposed token is no longer sufficient to access an API if the attacker lacks the appropriate sender proof**, yet a token with a valid proof is still only permitted to perform what the AS and Resource Server policies have granted.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint); RFC 7800 (Proof-of-Possession Key Semantics for JWTs); RFC 8471 (The Token Binding Protocol Version 1.0); RFC 8472 (Token Binding over HTTP); RFC 8473 (Token Binding for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); **RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens)**; RFC 8707 (Resource Indicators); **RFC 9449 (Demonstrating Proof-of-Possession — DPoP)**; RFC 9700 (OAuth 2.0 Security Best Current Practice).
