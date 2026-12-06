# Testing Token Binding

In the **Token binding** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **Testing Token Binding** lesson guides you on how to build a testing strategy that can prove an **access token is bound to a specific party holding a key/certificate**, instead of merely checking whether the token string is valid.

The module context is **opaque access tokens in OAuth 2.0**: the Authorization Server (AS) manages authorization, scope, audience, expiry, and revocation; the Resource Server (RS) typically calls **RFC 7662 Token Introspection** to learn whether a token is still active and receive required metadata. If the system uses **sender-constrained access tokens**, the RS must additionally verify **proof of key possession** at the time of the request using the token.

The lesson focuses on two modern mechanisms:

- **mTLS certificate-bound access tokens**, per **RFC 8705**, typically verifying `cnf["x5t#S256"]` against the authenticated TLS client's X.509 certificate.
- **DPoP-bound access tokens**, per **RFC 9449**, typically verifying `cnf.jkt` against the DPoP proof JWT's key and checking signature, method, URI, timestamp, `jti`, `ath`, and nonce if required.

This is **token binding testing in the sense of binding the token presenter to cryptographic proof**, not a guide for implementing an older TLS-layer Token Binding mechanism. Each system must document the exact profile and AS–RS contract in use.

**Objectives after this lesson:**

1. Distinguish **token validation**, **binding validation**, **replay detection**, **scope/audience authorization**, and **idempotency**.
2. Define test data and invariants against downgrading from sender-constrained to bearer.
3. Test both token issuance at the AS and token usage at the RS, rather than only mocking a fingerprint comparison function.
4. Create tests for valid/invalid mTLS certificates, valid DPoP proofs, invalid signatures, invalid `htu/htm/ath`, and repeated `jti`.
5. Test gateways, service meshes, multiple RS replicas, clock skew, and race conditions.
6. Ensure introspection caching, expiry, revocation, and AS failures do not bypass binding checks.
7. Know how to observe binding failures without leaking access tokens, private keys, or DPoP proofs.

## 1. What Does Binding Protect Against?

A **Bearer token** per **RFC 6750** is a credential whose holder can present the value to request access, within issuer, audience, scope, lifetime, and RS policy limits. With a pure bearer token, **copying the token string** can be enough to attempt using the token at an API.

A **sender-constrained token** adds a condition: **having the token string is not enough**. The caller must prove possession of the private key or certificate that the AS bound to the token.

### Two Contrasting Scenarios

```text
Tình huống A — Bearer thuần túy
  Client hợp lệ giữ token T
  Attacker sao chép T
  Attacker gửi "Authorization: Bearer T"
  -> Nếu T còn active và đủ quyền, attacker có thể thử dùng T

Tình huống B — Sender-constrained token
  Client giữ token T và private key K1
  AS lưu binding T -> public key/certificate C1
  Attacker chỉ sao chép T, không có K1
  Attacker gửi T với proof thiếu hoặc không đúng K1
  -> RS phải từ chối, dù AS báo active=true
```

**What is being tested is not just “is this token `active=true`?”, but “does the request using the token carry proof that genuinely matches the binding confirmed by the AS?”.**

### Binding Does Not Replace Authorization

Suppose an mTLS-bound token has:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "x5t#S256": "THUMBPRINT_CERT_A"
  }
}
```

A client with the matching certificate A still **is not automatically permitted to read every order**. The RS must also verify:

- The token was issued by a trusted AS under the issuer contract.
- The audience is intended for the Orders API.
- The scope satisfies the route.
- The token is not expired/revoked.
- The user/service principal has permissions on the specific tenant and order.
- The TLS context and certificate binding are genuinely valid.

**Binding controls who can present the token; authorization controls what that party is allowed to do.**

## 2. Terms to Distinguish When Writing Tests

| Concept | What Does It Check? | Failure Signal |
| --- | --- | --- |
| **Token active validation** | Does the AS consider the token still active? | `active=false`, expired/revoked token |
| **Audience validation** | Is the token meant for the API receiving the request? | `aud=orders-api` sent to Billing |
| **Scope validation** | Do granted permissions cover the method/route? | Has only `read` but calls `write` |
| **mTLS client authentication at AS** | Does the OAuth client have a registered certificate and prove the private key when requesting a token? | Cert does not belong to `client_id` |
| **mTLS token binding at RS** | Does the certificate on the connection using the token match the thumbprint confirmed by the AS? | Token for cert A sent over cert B |
| **DPoP token binding at RS** | Is the DPoP proof valid and does its public key match `cnf.jkt`? | Proof signed by key B while token is bound to key A |
| **DPoP replay detection** | Has the proof JWT already been reused within the acceptance window? | Same `jti` / proof accepted a second time |
| **Rate limiting** | Has the caller exceeded the request rate budget? | HTTP 429 per policy |
| **Idempotency** | Has a business operation already been executed? | Double payment on retry |

Do not write a test named “replay protection” that only checks request rate. An attacker can send a stolen token **slower than the quota**. Conversely, valid DPoP proofs with fresh `jti` values can be used to send **two distinct business operations**; idempotency remains a separate responsibility.

## 3. Define the AS–RS Contract Before Testing

A token binding test suite must start with an **exact contract**, rather than guessing from token names or HTTP libraries.

| Decision | Illustrative Contract Example | Must Test |
| --- | --- | --- |
| Trusted issuer | `https://auth.example.test` | Metadata from another issuer is rejected |
| Opaque token validation | RFC 7662 introspection | Do not self-decode opaque tokens |
| Orders API binding profile | Accepts only mTLS-bound tokens | Do not downgrade tokens missing `cnf` |
| Reports API binding profile | Accepts only DPoP-bound tokens | Plain `Bearer` tokens do not pass through |
| mTLS binding metadata | `cnf["x5t#S256"]` | Matches TLS client certificate DER |
| DPoP binding metadata | `cnf.jkt` | Matches proof key's JWK thumbprint |
| Audience | `orders-api` or `reports-api` | No cross-API token usage |
| Scope | `orders:read`, `reports:read` | No privilege escalation |
| Expiry | Per AS, with `exp` per contract | Cache does not outlive deadline |
| Revocation | Per RFC 7009 and AS state | Rejects revoked tokens after convergence |
| DPoP proof age | Configured time window | Rejects proofs too old / too far in the future |
| DPoP replay store | Scoped by key, caller, route, and profile | Does not re-accept `jti` per policy |
| Gateway trust | Only trusts peer certs verified by TLS terminator | Does not trust forged headers |
| Incident behavior | Fail closed if verification is impossible | Does not turn AS timeout into allow |

If an RS accepts **both unbound tokens and bound tokens** on different routes, clearly specify the **policy of each route/client/token profile**. Never write logic like “if `cnf` exists then check it, if missing then skip” for an endpoint with mandatory protection.

### Pre-Business Binding Decision Table

| Route Policy | Token/Proof Type Presented | Expected Outcome |
| --- | --- | --- |
| Requires mTLS-bound | `cnf.x5t#S256` and matching cert A | Passes binding layer |
| Requires mTLS-bound | Bearer token string only | Reject |
| Requires mTLS-bound | Token for cert A but connection uses cert B | Reject |
| Requires DPoP-bound | `cnf.jkt` and valid DPoP proof of key A | Passes binding layer |
| Requires DPoP-bound | `Authorization: Bearer` without DPoP | Reject |
| Requires DPoP-bound | Token key A + proof key B | Reject |
| Allows plain Bearer on dedicated route | Valid Bearer token, policy permits | Proceed to authorization check |
| No reliable binding conclusion | Missing/invalid metadata, AS outage, proof error | Do not grant access |

“Passes binding layer” **does not mean** “allow API request”; issuer, audience, scope, expiry, object/tenant authorization, and other conditions still apply.

## 4. Test Data: Separating Tokens, Keys, and Certificates

An integration test suite should have a **dedicated test issuer**, a test or sandbox Authorization Server, a test Resource Server, TLS certificates, and dedicated DPoP keys.

### 4.1. Minimal Fixture Set

| Name | Contents | Purpose |
| --- | --- | --- |
| `AS_test` | Test issuer and introspection endpoint | Provides authoritative metadata |
| `C_A` | TLS client certificate A and private key A | Valid client for mTLS |
| `C_B` | TLS client certificate B and private key B | Wrong certificate binding |
| `C_A2` | Reissued cert for same client, different DER | Tests rotation / changed thumbprint |
| `K_A` | DPoP private/public key pair A | Valid client for DPoP |
| `K_B` | DPoP private/public key pair B | Wrong `cnf.jkt` |
| `T_m` | Opaque token bound to `C_A` | Tests mTLS |
| `T_d` | Opaque token bound to `K_A` | Tests DPoP |
| `T_unbound` | Unbound opaque Bearer token | Tests anti-downgrade |
| `T_expired` | Expired token | Tests `exp`/`active` |
| `T_revoked` | Revoked token | Tests revocation |
| `T_other_aud` | Token issued for another API | Tests cross-resource substitution |

All tokens in fixtures are **synthetic/test-only**, not production credentials. Do not store test private keys outside managed test storage; do not log full proofs, raw access tokens, or secrets.

### 4.2. Illustrative Metadata Values

**mTLS-bound opaque token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

**DPoP-bound opaque token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "reporting-worker-test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT_K_A"
  }
}
```

The fingerprint strings are **placeholders**, not real cryptographic outputs. Integration tests must **compute real fingerprints** from the certificates/JWKs generated in the fixture and store them in AS test data.

### 4.3. Two Test Groups to Separate

- **Unit tests:** use mocked verified metadata to test valid/invalid cases, expiry, audience, scope, and decisions; fast and easy for edge cases.
- **Integration/E2E tests:** real TLS handshakes, real certificates, genuinely signed DPoP proofs, proxy connections, and real AS introspection in an isolated environment; needed to prove proofs cannot be bypassed through mocks.

**Simply mocking `tlsVerified=true` and claiming “mTLS is secure” is insufficient.** Mocks only test business logic; tests must confirm that TLS termination/transport actually supplies trustworthy proof.

## 5. Testing the Bound Token Lifecycle

Binding is not just a single middleware in the RS. There are typically two phases to test:

1. **At token issuance:** the AS authenticates the client/grant, receives or verifies the key/certificate associated with the client per profile, and issues an opaque token **with trusted binding metadata**.
2. **At token usage:** the RS receives the access token and sender proof in the request, obtains metadata from the AS via introspection (or an unexpired cache), and compares the proof against the issued binding.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant TS as Token State Store
    participant RS as Resource Server

    C->>AS: Token request + bằng chứng mTLS/DPoP theo profile
    AS->>AS: Xác thực client/grant/scope/audience
    AS->>TS: Lưu opaque token + cnf + exp + scope + aud
    TS-->>AS: Commit
    AS-->>C: Access token + token_type theo profile
    C->>RS: API request + access token + proof/cert
    RS->>AS: Introspect token (RS xác thực riêng)
    AS->>TS: Đánh giá active/expiry/revoke
    TS-->>AS: Token metadata
    AS-->>RS: active, cnf, aud, scope, exp...
    RS->>RS: Kiểm tra binding, policy và request
    RS-->>C: Cho phép hoặc từ chối
```

### 5.1. Issuance Invariants

- If configuration requires mTLS/DPoP-bound tokens, the AS **must not** accidentally issue tokens without binding metadata.
- The AS must bind the right certificate/key according to grant and profile, not take a `cnf` self-supplied by the client in the request without verification.
- `cnf` must be tied to the **specific token** or an equivalent stateful object controlled by the AS.
- Adding binding must not alter issuer, scope, audience, and expiry outside policy.
- Upon successful token issuance, introspection must see the binding metadata per the consistency contract.

### 5.2. Usage Invariants

- If a token is bound to key/certificate A, a proof from B must not be accepted.
- If an endpoint requires binding, a missing `cnf` must not fall back to plain Bearer.
- If a token is expired/revoked, a valid proof still **does not** make the token active again.
- If the proof is valid but scope/audience/tenant is wrong, the RS must still reject.
- Do not cache a “binding verified” decision and apply it to subsequent requests **without verifying the current request's proof**.
- Gateways must not allow a client to inject a fake header in place of verified TLS/DPoP proof.

## 6. mTLS-Bound Tokens: What Must Be Matched?

**RFC 8705** specifies the **certificate-bound access token** mechanism based on X.509 certificates. For opaque tokens, the AS can return confirmation metadata in introspection:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

`x5t#S256` is the **SHA-256 digest of the DER encoding of the X.509 leaf certificate**, represented in **unpadded Base64url**.

The RS must compare against the **actual TLS client certificate verified on the request connection to the RS** (or verified certificate info from a trusted proxy per contract).

### 6.1. Basic Pass/Fail Cases

| Test Case | Outcome |
| --- | --- |
| Token `T_m` bound to A, request over mTLS certificate A | **Passes binding** if TLS and metadata are both valid |
| Token `T_m` bound to A, request has no client certificate | **Reject** |
| Token `T_m` bound to A, request uses certificate B | **Reject** |
| Token `T_m` bound to A, request sends PEM A in HTTP header while TLS peer is B | **Reject** |
| Token `T_m` bound to A, request sends private key string in JSON body | **Reject**; do not treat body as TLS proof |
| Token `T_m` bound to A, certificate A is expired/revoked per TLS policy | **Reject** per trust policy |
| Token `T_m` bound to A, AS returns `active=false` | **Reject** even with valid certificate A |
| Token `T_m` bound to A, introspection missing `cnf.x5t#S256` | **Reject** if endpoint requires binding |
| Token `T_unbound` sent over TLS client A | **Reject** if endpoint requires certificate-bound token |
| Token bound to A, but `aud` belongs to another API | **Reject** despite matching binding |

### 6.2. mTLS Client Authentication at the AS Differs from Binding at the RS

An OAuth client may use `tls_client_auth` or `self_signed_tls_client_auth` to **authenticate to the AS when requesting a token**. However, that **does not automatically prove** the issued access token is certificate-bound.

Therefore, two independent tests are needed:

- **AS client-auth test:** the certificate matches the OAuth client registration, the private key is proven over TLS, and the grant is permitted.
- **RS binding test:** the access token has the right binding metadata and the request to the RS has a matching verified TLS peer certificate.

An AS might authenticate a client via mTLS yet issue an unbound token per policy. An RS with routes requiring binding **must not implicitly accept** such a token.

### 6.3. Certificate Rotation: Same Client ID Is Not Enough

Suppose a client is issued cert A2 when cert A is nearing expiration. Even if A and A2 share the same SAN or client name:

```text
T1 được bound với thumbprint(cert A)
T2 được bound với thumbprint(cert A2)

Request dùng T1 qua cert A2  -> binding mismatch
Request dùng T2 qua cert A2  -> có thể hợp lệ
```

**The fingerprint is computed over the DER of the specific certificate**, not just the public key, CN, SAN, or OAuth `client_id`. A reissued certificate normally has a new fingerprint; old tokens do not automatically update their bindings.

### 6.4. Computing the Exact Fingerprint

Node.js example:

```typescript
import { createHash, X509Certificate } from "node:crypto";

export function x5tS256FromPem(pem: string): string {
  const cert = new X509Certificate(pem);
  return createHash("sha256")
    .update(cert.raw) // DER bytes của certificate
    .digest("base64url");
}
```

**This function only computes the thumbprint**; it does not check the certificate chain, validity period, revocation policy, or TLS proof. In integration tests, obtain the certificate from a **verified TLS connection**, not from a PEM self-supplied by an attacker as the peer certificate.

## 7. Testing TLS Boundaries and Reverse Proxies / Service Meshes

In production, TLS may terminate at an **ingress, API Gateway, or service mesh proxy**. The backend RS may not directly see the TLS client certificate.

```mermaid
flowchart LR
    C["Client có cert A"] -->|"mTLS"| GW["Trusted TLS Gateway"]
    GW -->|"Kết nối nội bộ bảo vệ + verified identity"| RS["Orders API"]
    RS --> AS["AS Introspection"]
    C2["Attacker / client khác"] -.->|"Header chứng chỉ giả"| RS
```

### 7.1. Mandatory Gateway Tests

1. The gateway must validate the client certificate against appropriate trust anchors and policies.
2. The gateway must **strip/overwrite** any `X-Client-Cert` / `X-Verified-Client` or equivalent headers coming from Internet clients.
3. The backend must only accept verified peer certificate assertions from **authenticated and authorized gateways**.
4. Direct network paths to the backend must be blocked or require separate trusted identity.
5. Certificate metadata passed gateway → RS must have integrity, preventing spoofing and ambiguity across connections.
6. Tests must prove **the TLS client proves private key possession at the gateway**, not merely sending a PEM string over HTTP.
7. The gateway/RS must handle invalid certificate chains, expired certs, and another client's cert.

### 7.2. Specific Bypass Tests

| Attack | Expectation |
| --- | --- |
| Call backend directly with `X-Client-Cert: A` | Reject because caller is not a trusted gateway |
| Send `X-Client-Cert: A` to gateway, but TLS cert B | Gateway strips/overwrites header; RS sees B or rejects |
| Gateway verified cert A, but backend connection comes from an unknown host | RS rejects unauthorized source |
| TLS termination did not verify cert yet forwarded PEM A | RS does not treat this as a verified certificate |
| Two requests on two TLS sessions A and B using the same token bound to A | Request over A can pass; request over B must fail |
| Cert A revoked/expired per TLS trust policy | Do not keep accepting the certificate just because the token is unexpired |

**Unit tests with mocked headers cannot replace real network tests.** There should be at least one integration suite configuring an ingress/proxy like production and making a request **from outside the trust boundary**.

## 8. DPoP-Bound Tokens: Components That Must Be Tested

**RFC 9449 — Demonstrating Proof of Possession (DPoP)** binds an access token to an **asymmetric public key**. The client creates a **DPoP proof JWT** signed with the corresponding private key for each request.

Example request to the Resource Server:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

Opaque access tokens can still be used with DPoP: the token string **does not have to be a JWT**. The RS obtains binding metadata from the AS, such as `cnf.jkt` in the introspection response per the DPoP profile.

### 8.1. Components of a Proof

A DPoP proof consists of a JWT header and claims. Example with **actual signature values omitted**:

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

```json
{
  "jti": "unique-proof-id-for-this-request",
  "htm": "GET",
  "htu": "https://reports.example.test/v1/reports/inventory",
  "iat": 1893456030,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
```

The two JSON snippets above only illustrate the **header/payload** for explanation, **not a valid proof JWT that can be sent directly**. In integration tests, the client must generate a validly signed JWT using the JWK's private key.

### 8.2. Checks the RS Must Perform

- `typ` is valid for a DPoP proof.
- `alg` is an allowed asymmetric algorithm and is not chosen from untrusted input; reject `none` and disallowed algorithms.
- `jwk` in the header is a **public key** and must not contain private key material.
- The proof signature is valid with that public key.
- The **RFC 7638 JWK thumbprint** of the public key matches `cnf.jkt` confirmed by the AS.
- `htm` matches the actual HTTP method of the request.
- `htu` binds to the effective target HTTP URI per standard rules, excluding query/fragment components in the specified comparison.
- `iat` lies within the allowed proof time window; do not trust proofs too old or too far in the future beyond tolerance.
- `jti` has not already been used within the replay prevention domain/window per policy.
- `ath` matches the hash of the **exact access token being presented**, when the proof is used at a resource endpoint.
- `nonce` matches the server-required nonce if nonce policy is enabled.
- HTTP authorization scheme and token type follow the DPoP profile, never silently accepted as plain bearer.

### 8.3. Do Not Confuse DPoP Proofs at the Token Endpoint and RS

At the **token endpoint**, a DPoP proof serves to bind the token issuance request to the key, with `htu` and `htm` pointing to the token endpoint/request. At the **Resource Server**, the DPoP proof binds to the API request and normally must include `ath` bound to the access token.

A proof created for:

```text
POST https://auth.example.test/oauth2/token
```

is not a valid proof for:

```text
GET https://reports.example.test/v1/reports/inventory
```

Even with the same key, `htm`/`htu` differ. **Do not copy a DPoP proof from token issuance to reuse at the API**.

## 9. DPoP Proof Testing Matrix

| Proof/Token Condition | Expected Outcome |
| --- | --- |
| Signature matches key A; `cnf.jkt=A`; valid claims and nonce | Passes DPoP binding layer |
| Token `cnf.jkt=A`; proof signed by B | Reject |
| Signature modified by one byte | Reject |
| JWT `alg=none` | Reject |
| Algorithm not in allowlist | Reject |
| Header contains private JWK material | Reject |
| Wrong or missing `typ` per profile | Reject |
| Proof missing `jti` | Reject |
| `jti` previously accepted | Reject as replay |
| Two proofs with same `jti` arrive at two RS replicas simultaneously | Process at most one per replay policy; test atomicity |
| Proof has `htm=POST` while request is GET | Reject |
| Proof has `htu` set to token endpoint instead of API | Reject |
| Proof `htu` differs from target path | Reject |
| Proof `htu` contains client-spoofed host | Reject if not matching trusted effective URI |
| Valid proof, but `ath` belongs to another token | Reject |
| Proof missing `ath` on protected resource request | Reject |
| Proof `iat` too old | Reject |
| Proof `iat` too far in future | Reject |
| AS/RS requires nonce, but proof lacks it | Reject, may issue nonce challenge |
| Incorrect or expired nonce per policy | Reject |
| Token `active=false` with perfect proof | Reject |
| Token `exp` expired with perfect proof | Reject |
| Wrong audience/scope with valid proof | Reject |
| DPoP-bound token presented only with `Authorization: Bearer` | Reject |
| Token missing `cnf.jkt` on DPoP-required endpoint | Reject |
| Token bound to key A, client rotates to key B | Old token does not automatically bind to B |
| Same token A, but each request has a fresh proof with a different `jti` | Can pass binding if other conditions are valid |
| Two POST operations with different fresh proofs for the same business action | DPoP does not replace idempotency; API needs separate protection |

“Passes DPoP binding layer” still does not prove the principal has permissions for the object/tenant.

## 10. JWK Thumbprint (`jkt`): Tests Must Use Real Public Keys

`cnf.jkt` represents the **RFC 7638 JWK thumbprint** of the public key bound to the access token. It is not the SHA-256 of the entire JWT, not a hash of the raw token, and not an arbitrary chosen field.

### 10.1. Conceptual Rules

```text
DPoP public JWK (chỉ các thành phần public cần thiết)
    -> chuẩn hóa theo quy tắc RFC 7638
    -> canonical JSON của những member bắt buộc, thứ tự quy định
    -> UTF-8
    -> SHA-256
    -> Base64url không padding
    = jkt
```

Examples of required members depending on `kty`:

- EC: `crv`, `kty`, `x`, `y`.
- RSA: `e`, `kty`, `n`.
- OKP: `crv`, `kty`, `x`.

**Do not hash an arbitrary `JSON.stringify(jwk)`**: key order, non-thumbprint fields, whitespace, and JWK representation can produce the wrong value. Use a library supporting RFC 7638 and standard test vectors.

### 10.2. Test Against Spoofed Keys

1. Issue `T_d` bound to public key `K_A`.
2. Generate a DPoP proof using private key `K_B`.
3. Ensure the proof signature **is valid for `K_B` itself** (so signature errors are not confused with binding errors).
4. The RS computes `jkt(B)` and compares it with `cnf.jkt(A)`.
5. The RS must reject **due to key mismatch**.

Then test a **tampered-signature proof** of `K_A` and verify the RS rejects it due to signature verification. The two tests have different causes and both are necessary.

## 11. `ath`: Must Match the Exact Raw Access Token in Use

In a DPoP proof sent to the Resource Server, `ath` binds the proof to the presented **access token string**.

Conceptual formula:

```text
ath = BASE64URL_NO_PADDING(
    SHA256(ASCII(access_token_value))
)
```

Be careful to distinguish:

- `ath` uses the **access token string**, not `client_id` or `sub`.
- `ath` is not the `jkt` of the public JWK.
- `ath` is not the hash of the Authorization header including the `DPoP ` prefix.
- `ath` is not the AS's internal HMAC lookup ID.

### Test Swapping the Token While Keeping the Proof

```text
Token T1 bound K_A
Token T2 bound K_A

Proof P1:
    signed by K_A
    ath = SHA256(T1)
    htu/htm/iat/jti hợp lệ cho request

Gửi T1 + P1  -> có thể pass
Gửi T2 + P1  -> phải fail vì ath không khớp
```

Even if both tokens are bound to **the same key**, a proof for T1 must not automatically be valid for T2. In the second test, use a **fresh `jti`** to isolate the `ath` error from a replay error for a previously accepted proof; or test with a pure verifier that has not written to the replay cache.

### Illustrative Node.js Code for `ath`

```typescript
import { createHash } from "node:crypto";

function computeAth(rawAccessToken: string): string {
  // RFC 9449 dùng ASCII encoding của token value.
  // OAuth bearer access token thông thường có cú pháp ASCII.
  return createHash("sha256")
    .update(rawAccessToken, "ascii")
    .digest("base64url");
}
```

The function **only computes the hash**; it does not verify the DPoP JWT, signature, `jti`, nonce, issuer, or resource permissions. In production, encoding/token syntax must be validated per profile without normalizing or mutating the token before hashing.

## 12. Method and URI Binding: Testing Host, Path, and Proxy

`htm` and `htu` bind the DPoP proof to the corresponding HTTP request.

Example:

```text
Method: GET
Effective target URI:
    https://orders.example.test/v1/orders/123?include=items

DPoP htm:
    GET

DPoP htu:
    https://orders.example.test/v1/orders/123
```

Per RFC 9449, query and fragment components are **not** included in `htu`. Do not infer that just because the proof omits the query, the business handler can skip authorization or validation of query parameters.

### 12.1. URI Test Group

| Actual Request | DPoP `htu` | Expectation |
| --- | --- | --- |
| `GET https://orders.example.test/v1/orders/123` | Same URI without query | Passes `htu` |
| `GET https://orders.example.test/v1/orders/123?x=1` | URI without query per standard | Passes `htu` if the rest is valid |
| `GET /v1/orders/123` | Reports API URI | Fail |
| `GET /v1/orders/123` | `https://orders.example.test/v1/orders/12` | Fail |
| `POST /v1/orders/123` | `htm=GET` | Fail |
| `GET /v1/orders/123` | URI using `http://` instead of `https://` | Fail per canonicalization rules and policy |
| `GET /v1/orders/123` | Lookalike hostname URI | Fail |
| `GET /v1/orders/123` | URI with fragment / non-standard | Must not be accepted due to invalid parser/contract |

Do not perform `startsWith("https://orders.example.test")` matching; an attacker could craft a lookalike hostname or fake path prefix.

### 12.2. Reverse Proxy Modifying Host/Scheme

When TLS terminates at a gateway and the proxy rewrites Host/path, the backend needs a **trusted** way to determine the URI the client actually called. If the backend takes arbitrary `Host` or `X-Forwarded-Proto` from the caller, an attacker can influence the `htu` comparison.

Tests:

- The gateway strips/normalizes client-supplied forwarded headers.
- The backend trusts forwarding information only from the authenticated ingress.
- `htu` is compared against the **public URI** per contract and RFC, not against internal hostnames like `orders-pod-17`.
- Do not allow selecting accepted hosts from self-reported request parameters.
- Include tests for gateway path rewrites, trailing slashes, default ports, and percent-encoding according to the implemented URI normalization rules.

**Do not invent a custom algorithm to “normalize every URI to look alike”**; follow RFC 9449 rules and a clear routing contract.

## 13. `jti` Replay Cache: Testing Single-Instance and Multi-Instance Repeats

A DPoP proof carries a `jti` to support reuse detection. An unseen `jti` must be recorded with a **TTL suited to the proof acceptance window**, alongside the key/context per policy.

### 13.1. One Request, Presenting the Same Proof Twice

```text
Request 1:
    access token T_d
    proof P_A: jti=abc, iat=t, signed by K_A
    -> nếu valid, RS đánh dấu proof đã dùng

Request 2:
    access token T_d
    proof P_A Y HỆT
    -> RS phải từ chối replay theo policy
```

Point to test: the RS **must not** use an introspection cache hit as a reason to skip the `jti` check. The token state cache and proof replay cache are two separate structures.

### 13.2. Race Across Two RS Replicas

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker
    participant R1 as RS replica 1
    participant R2 as RS replica 2
    participant RC as Shared Replay Store

    par Gửi proof P tới replica 1
        A->>R1: Token T + proof P (jti=X)
        R1->>RC: Atomic put-if-absent(key X)
        RC-->>R1: Accepted
        R1-->>A: Tiếp tục validation/authorization
    and Đồng thời gửi proof P tới replica 2
        A->>R2: Token T + proof P (jti=X)
        R2->>RC: Atomic put-if-absent(key X)
        RC-->>R2: Already exists
        R2-->>A: Reject replay
    end
```

A test running only a single RS instance will miss the case where both check “not yet present” before writing. Use an **atomic operation** or equivalent mechanism within the published replay protection domain.

### 13.3. Replay Cache Keys and Privacy

Design example:

```text
replay_key =
    trusted_dpop_key_thumbprint + ":" +
    authorized_scope_for_replay + ":" +
    HMAC(replay_cache_key, jti)
```

The `authorized_scope_for_replay` component is a **system-defined validation namespace/domain**, not the OAuth `scope` field blindly taken from the token. It must comply with the uniqueness scope per RFC 9449 and implementation design; do not allow replays across domains when proofs cross different endpoints.

- The system must ensure the keyspace cannot suffer a cardinality attack.
- The replay TTL must not be shorter than the window during which a proof could still be accepted.
- Keys used for HMAC/Redis must not be written to logs.
- If running multi-region, test atomicity or accurately document consistency limits.
- If the replay cache backend fails, the RS **must not let requests pass** when the profile requires anti-replay.

### 13.4. Do Not Use Nonce as an Automatic Replacement for `jti`

A nonce can improve proof freshness control, especially when client clocks skew or to coordinate server challenges. However, **a nonce does not automatically eliminate the requirement for proper replay handling**. Tests must follow the specific profile rules and test repeated proofs under the same nonce.

## 14. Clocks, Nonces, and DPoP Proof Freshness

DPoP uses `iat` to describe when the proof was created, along with a nonce when required by the server. Key tests:

| Test Case | Expectation |
| --- | --- |
| Current `iat`, within allowed time | Can pass time check |
| `iat` too old | Reject |
| `iat` too far in the future beyond policy | Reject |
| `iat` is a string instead of NumericDate | Reject invalid type |
| Missing `iat` when required by profile | Reject |
| Server requires nonce, client omits it | Reject / challenge per standard |
| Nonce does not match issuer/server context | Reject |
| Tampered nonce | Reject |
| Client receives new nonce and issues new proof | Can pass when other conditions are met |
| Replayed `jti` within same nonce/window | Reject |
| Skew between AS and RS clocks | System applies controlled policy tolerance |

### 14.1. Use a Fake Clock When Testing

Unit tests should not depend on real `Date.now()`. Inject a clock into the verifier or adapter:

```typescript
type Clock = {
  nowSeconds(): number;
};

const fixedClock: Clock = {
  nowSeconds: () => 1893456030
};
```

Test at boundaries `iat = now`, `iat = now - window`, `iat = now - window - 1`, and similarly on the future side. Clearly define **inclusive/exclusive** boundaries per contract before writing assertions.

### 14.2. A Nonce Challenge Is Not a Logout

The server may send a response requesting a fresh proof with an appropriate nonce per RFC 9449. The client should generate a **new proof** and retry with limits, not loop infinitely with the failed proof.

**Do not turn a nonce challenge into a bypass path:** requests with a missing or wrong nonce must be blocked until the new proof is properly verified. Without a valid binding, no business side effects may execute.

## 15. Unit Testing the mTLS Binding Checker: TypeScript

The code snippet below intentionally focuses only on the **metadata matching decision**. It receives a **verified TLS peer certificate** from a trusted adapter; in production, an HTTP caller must never be allowed to forge a `VerifiedTlsPeer` object by sending JSON/headers.

```typescript
import { createHash, timingSafeEqual } from "node:crypto";

type VerifiedTlsPeer = {
  // Chỉ được tạo bởi trusted TLS adapter sau handshake thành công.
  verified: true;
  leafCertificateDer: Buffer;
};

type Introspection = {
  active: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
  cnf?: unknown;
};

type MtlsDecision =
  | { allowed: true }
  | { allowed: false; reason: string };

function safeEqualText(a: string, b: string): boolean {
  const left = Buffer.from(a, "utf8");
  const right = Buffer.from(b, "utf8");
  return left.length === right.length &&
    timingSafeEqual(left, right);
}

function validateMtlsBoundOrdersToken(
  evidence: Introspection,
  peer: VerifiedTlsPeer | undefined,
  nowSeconds: number
): MtlsDecision {
  if (evidence.active !== true) {
    return { allowed: false, reason: "inactive" };
  }

  if (!peer || peer.verified !== true ||
      !Buffer.isBuffer(peer.leafCertificateDer)) {
    return { allowed: false, reason: "no_verified_peer_cert" };
  }

  if (!Number.isFinite(nowSeconds) ||
      typeof evidence.exp !== "number" ||
      !Number.isFinite(evidence.exp) ||
      nowSeconds >= evidence.exp) {
    return { allowed: false, reason: "expired_or_invalid_exp" };
  }

  const audiences =
    typeof evidence.aud === "string"
      ? [evidence.aud]
      : Array.isArray(evidence.aud) ? evidence.aud : [];

  if (!audiences.every((x) => typeof x === "string") ||
      !audiences.includes("orders-api")) {
    return { allowed: false, reason: "wrong_audience" };
  }

  if (typeof evidence.scope !== "string") {
    return { allowed: false, reason: "missing_scope" };
  }

  const scopes =
    new Set(evidence.scope.trim().split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allowed: false, reason: "insufficient_scope" };
  }

  if (typeof evidence.cnf !== "object" || !evidence.cnf ||
      Array.isArray(evidence.cnf)) {
    return { allowed: false, reason: "missing_binding" };
  }

  const claim = (
    evidence.cnf as Record<string, unknown>
  )["x5t#S256"];

  if (typeof claim !== "string" ||
      !/^[A-Za-z0-9_-]{43}$/.test(claim)) {
    // SHA-256 digest base64url không padding có độ dài 43 ký tự.
    return { allowed: false, reason: "invalid_binding_claim" };
  }

  const actual = createHash("sha256")
    .update(peer.leafCertificateDer)
    .digest("base64url");

  if (!safeEqualText(actual, claim)) {
    return { allowed: false, reason: "binding_mismatch" };
  }

  return { allowed: true };
}
```

### What the Example Does **Not** Do

- Does not call introspection itself, authenticate the AS caller, or check the issuer.
- Does not verify the TLS handshake, certificate chain, EKU, certificate revocation, or trusted proxy.
- Does not verify the sender binding profile/token type of the entire OAuth server.
- Does not check the subject/tenant or permissions on a specific order.
- Does not configure timeouts, retries, cache protection, or logging.
- Requiring `exp` in the example is an **application contract**; RFC 7662 does not mandate that `exp` is always present.

For production use, all of these layers must be assembled using an **adapter that verifies the true trust source**. Unit tests for this function only prove the function's decision branches.

## 16. Writing mTLS Tests with Vitest

One unit-testing approach is to create test DER certificate samples and matching `cnf` metadata; thumbprint values are computed for real using SHA-256.

```typescript
import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";

// Hai Buffer chỉ đóng vai DER giả lập ở tầng unit;
// integration test phải dùng certificate X.509 thật.
const certA = Buffer.from("synthetic-cert-a");
const certB = Buffer.from("synthetic-cert-b");

const thumbprint = (bytes: Buffer) =>
  createHash("sha256").update(bytes).digest("base64url");

const baseEvidence = {
  active: true,
  exp: 1893456900,
  aud: ["orders-api"],
  scope: "orders:read",
  cnf: { "x5t#S256": thumbprint(certA) }
};

const nowSeconds = 1893456030;

describe("mTLS token binding decision", () => {
  it("accepts metadata when verified peer cert matches", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certA },
      nowSeconds
    );
    expect(result).toEqual({ allowed: true });
  });

  it("rejects a different verified peer certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certB },
      nowSeconds
    );
    expect(result).toEqual({
      allowed: false,
      reason: "binding_mismatch"
    });
  });

  it("rejects missing peer certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      undefined,
      nowSeconds
    );
    expect(result.allowed).toBe(false);
  });

  it("does not downgrade when AS omits cnf", () => {
    const { cnf, ...withoutBinding } = baseEvidence;
    const result = validateMtlsBoundOrdersToken(
      withoutBinding,
      { verified: true, leafCertificateDer: certA },
      nowSeconds
    );
    expect(result).toEqual({
      allowed: false,
      reason: "missing_binding"
    });
  });

  it("rejects expired token despite correct certificate", () => {
    const result = validateMtlsBoundOrdersToken(
      baseEvidence,
      { verified: true, leafCertificateDer: certA },
      1893456900
    );
    expect(result.allowed).toBe(false);
  });
});
```

Here `certA` and `certB` **are not valid X.509 DER**. They are only sufficient to test the **digest comparison** function given input from the adapter. **You cannot conclude that TLS/PKI works properly** from these unit tests.

In the integration suite, create real A/B certificates, configure a TLS listener requiring client certs, and send requests through the real infrastructure.

## 17. mTLS Integration Testing with a Real TLS Handshake

A useful E2E test can set up a sandbox:

```text
Client A
  - cert-A.pem
  - key-A.pem
  |
  | mTLS + Authorization: Bearer T_m
  v
Gateway/RS TLS listener
  - verify client certificate
  - map verified certificate into request context
  |
  v
RS binding middleware
  - introspect T_m
  - compare x5t#S256
  |
  v
Orders handler
```

### 17.1. Execution Scenario

1. Use a **test CA** and issue two certificates A and B with different private keys.
2. Register certificate A with the AS test profile and issue opaque token `T_m` bound to A.
3. Call the Orders API over mTLS certificate A: expect binding to pass, then authorization runs.
4. Call the same API with `T_m` over mTLS certificate B: expect binding rejection.
5. Call the same API with no client cert: TLS may reject the handshake before HTTP or the RS returns 401 depending on architecture; must not reach the business handler.
6. Use a valid cert whose certificate chain is untrusted or expired: reject per TLS policy.
7. Omit `cnf` from the AS test response: binding-required endpoint must reject.
8. Inject a forged `X-Client-Cert` header: must not change the outcome.
9. Reissue cert A2 for the same client and try `T_m` over A2: must fail if the thumbprint differs.
10. Reissue a new token bound to A2 and retry over A2: can pass when authorization is satisfied.

### 17.2. Illustrative Shell Example Calling the Test API

```bash
# Chỉ chạy với AS/RS và chứng chỉ của môi trường test cô lập.
# Không đưa token thật lên terminal history hay CI logs.
curl --fail-with-body \
  --cert ./fixtures/cert-a.pem \
  --key ./fixtures/key-a.pem \
  --cacert ./fixtures/test-ca.pem \
  -H 'Authorization: Bearer <SYNTHETIC_TEST_TOKEN>' \
  https://orders.example.test/v1/orders/123
```

The command illustrates **client certificate syntax**, not a complete test; the placeholder token will not actually work, and `--fail-with-body` may not be available in some older cURL versions. In real CI runs, retrieve the test token from memory/secret fixtures, minimize shell history, and **do not** print raw tokens to logs.

**Do not run commands with production credentials**, and do not use cURL `-k`/`--insecure` to “skip” TLS server validation.

## 18. DPoP Verifier Pseudocode and Test Injection Points

A real production DPoP verifier must use a **proven JWT/JWK library**. You should not write a full parser/signature implementation yourself just for testing.

Illustrative pipeline:

```text
function verifyDpopBoundOpaqueToken(request, introspection):
    require introspection from trusted AS or fresh cache
    require introspection.active == true
    require issuer/audience/scope/expiry and route policy
    require route expects DPoP-bound access token
    require authorization scheme == "DPoP"
    require exactly one DPoP proof header

    proof = cryptographicallyVerifyDpopJwt(
        request.DPoP,
        allowedAsymmetricAlgorithms,
        requirePublicJwk=true,
        requireTyp="dpop+jwt"
    )
    if verification failed:
        DENY

    require proper htm, htu, iat, jti, ath, nonce if required
    require computeRfc7638Thumbprint(proof.publicJwk)
            == introspection.cnf.jkt
    require computeAth(exactPresentedAccessToken)
            == proof.ath

    require replayCache.atomicPutIfAbsent(
        trustedKeyScope + proof.jti,
        configuredProofWindow
    )
    if duplicate or replay store unavailable:
        DENY

    require object/tenant authorization
    return authenticated request to handler
```

**Verification order can be optimized to save resources**, but security checks must never be skipped and side effects must never run before the final decision. When the replay cache is unavailable and the profile requires replay checks, a proof whose freshness cannot be verified must not be permitted.

### What Should DPoP Unit Tests Mock?

Components at an **already-verified** layer can be mocked:

- `cryptographicallyVerifyDpopJwt` returns a verified public JWK or a signature error.
- `computeRfc7638Thumbprint` is tested separately using test vectors.
- `computeAth` is tested separately using test vectors.
- `replayCache.atomicPutIfAbsent` can simulate first-use and duplicate.
- Clock `nowSeconds` is fixed.
- AS introspection evidence is mocked to test binding logic.

However, the integration suite still needs **genuinely signed JWTs**, real HTTP requests, and a real replay store to test data crossing system boundaries.

## 19. Classifying Failures Properly When Binding Fails

Binding failures can occur at different layers.

| Failure | Detection Layer | Expected Behavior |
| --- | --- | --- |
| Untrusted TLS server certificate | OAuth client | Client refuses connection |
| Missing cert on mandatory TLS listener | TLS gateway/RS | Handshake failure or rejection before handler |
| Unverified TLS cert | Gateway/RS | Do not treat as having a verified peer |
| Token `active=false` | RS via AS introspection | Reject API call, typically 401 |
| Token missing `cnf` when route requires binding | RS | Reject token, typically 401 |
| Cert mismatch with `cnf.x5t#S256` | RS | Reject, typically 401 |
| DPoP proof invalid signature, `ath`, `htu`, or `jkt` | RS | Reject per RFC 9449/profile |
| DPoP `jti` replay | RS/replay store | Reject proof; do not enter handler |
| DPoP missing nonce when server requires it | RS/AS | DPoP nonce challenge per profile |
| Token active, valid binding, but insufficient scope | RS | 403 `insufficient_scope` per RFC 6750 where applicable |
| Token active, valid binding, wrong object/tenant | RS | 403 or 404 per policy |
| AS introspection timeout, no unexpired cache | RS | Do not grant access; temporary error such as 503 |
| Replay cache unavailable | RS | Do not accept proof when replay cannot be evaluated per policy |

### 19.1. Avoid Returning Sensitive Details

Do not return `cnf.jkt` values, full certificate thumbprints, raw tokens, user IDs, or secrets to clients in error messages. Use safe reason enums for internal auditing, for example:

```json
{
  "event": "oauth.binding_validation_denied",
  "service": "reports-api",
  "reason": "dpop_key_mismatch",
  "http_status": 401,
  "request_id": "req-904"
}
```

Even so, do not expose the proof JWT itself or PEM private keys via request logging, exceptions, or tracing.

## 20. Introspection Caching: Always Check Binding on the Current Request

This is a bug that appears during performance optimization.

Suppose the RS caches introspection:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CERT_A"
  }
}
```

**First request:**

```text
T_m + cert A  -> introspection cache MISS
              -> RS validate cert A với cnf
              -> request có thể được phép
```

**Second request:**

```text
T_m + cert B  -> introspection cache HIT
              -> RS vẫn phải so cert B với cnf
              -> REJECT
```

Never cache a final decision “`token T_m allowed=true`” and reuse it for all requests while skipping the current certificate/proof.

### 20.1. Cache TTL Bounded by `exp`

If the AS returns `exp`:

```text
remaining_seconds = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_cache_ttl, remaining_seconds))
```

In RFC 7662, `exp` is an optional field; if the profile requires expiry metadata, missing `exp` must be rejected, while other profiles need contractual TTL/assurance.

### 20.2. Token Revocation While Cache Is Still Active

```text
10:00:00   AS introspection T_m -> active=true
10:00:01   RS cache metadata T_m trong 15 giây
10:00:05   AS revoke T_m
10:00:08   Request T_m + cert A đúng
           -> RS có thể còn cache active theo policy
10:00:16   RS cần đánh giá lại active qua AS khi cache hết
           -> active=false -> reject
```

Valid binding **does not replace revocation**. Tests must measure the lag from AS revoke commit until the RS stops accepting the token; do not assume revocation takes effect immediately at the RS if caches/replicas have not converged.

### 20.3. Cache Keys Must Bind Context

An illustrative key:

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  token_validation_policy_version + ":" +
  HMAC_SHA256(cache_secret, raw_opaque_token)
```

Do not use raw access tokens as Redis keys/logs/metric labels. Do not use a cache entry from issuer A or Orders audience to grant access at issuer B / Billing API.

**The DPoP proof replay cache and the introspection cache are two separate structures**, with distinct TTLs, keying, and purposes. Do not skip the `jti` replay check because “token state was already cached”.

## 21. Revocation, Expiration, and Rotation: Testing Interactions

### 21.1. Revoked Token with Valid Proof

A token `T_d` with a completely valid proof from `K_A` can be revoked early by the AS. Once revocation takes effect per contract, introspection must return `active:false`; the RS rejects it.

This test catches the bug **“checking only the DPoP signature is enough”**.

### 21.2. Expired Token with Valid Cert

At exact time `now >= exp`, the token must be rejected per the expiry contract, even if certificate A is valid and unexpired.

This test catches the bug **“the certificate is valid so the token can be used indefinitely”**.

### 21.3. mTLS Certificate Rotation

When a client replaces certificate A with A2:

- New tokens can be issued by the AS bound to A2.
- Old tokens bound to A **do not automatically rebind to A2**.
- If both A and A2 are accepted by the AS for client authentication during the transition period, the RS still checks **each token's individual binding**.
- If private key A is compromised, the plan may require revoking related tokens, revoking cert A, and reissuing credentials.

### 21.4. DPoP Key Rotation

When a DPoP client switches its private/public key from `K_A` to `K_B`:

```text
T1.cnf.jkt = thumbprint(K_A)
T2.cnf.jkt = thumbprint(K_B)

T1 + proof(K_B) -> reject
T2 + proof(K_B) -> có thể pass
```

Do not confuse DPoP key rotation with refresh token rotation or mTLS certificate renewal. Each mechanism has its own lifecycle and tests.

### 21.5. Changing the AS–RS Policy

If an RS previously allowed plain Bearer tokens and now only accepts DPoP-bound tokens, test that there is **no downgrade window** caused by stale policy caches or un-updated instances. `policy_version` and invalidation can be used to limit stale decisions.

## 22. Attack Scenarios to Simulate

### 22.1. Token Theft, Attacker Without Key

**Setup:** Client owns `T_d` bound to `K_A`; attacker has only the raw token.

**Attack:** Attacker sends `Authorization: DPoP T_d` without a proof.

**Expectation:** Reject. Creating a proof with a different key must also be rejected. This is the most fundamental case for sender-constrained tokens.

### 22.2. Token Substitution Between Two APIs

**Setup:** Active token, bound to key A, audience Orders.

**Attack:** Send the token to the Billing API with a DPoP proof from key A whose `htu` matches Billing.

**Expectation:** Reject due to **audience mismatch** even though the proof was created for Billing. Binding and audience are two independent conditions.

### 22.3. Request Replay with an Already Accepted DPoP Proof

**Setup:** A proof `P` for GET Orders was accepted by the RS.

**Attack:** Resend the exact `P` within the acceptance window, concurrently across two replicas if applicable.

**Expectation:** Replay cache rejects the subsequent attempt. If two requests arrive concurrently, at most one may pass the replay check per the atomicity contract.

### 22.4. HTTP Header Spoofing Through a Gateway

**Setup:** Token is mTLS-bound to cert A; attacker uses cert B.

**Attack:** Attacker adds `X-Client-Cert: <PEM_A>`.

**Expectation:** Header is stripped/overwritten. RS uses verified cert B from the gateway and rejects.

### 22.5. Downgrade from DPoP to Bearer

**Setup:** RS route requires DPoP and the token has `cnf.jkt`.

**Attack:** Send the same token in `Authorization: Bearer`, with no proof.

**Expectation:** Reject. **Must not** fall back to the bearer mechanism just because the token is `active:true`.

### 22.6. Downgrade Due to AS Introspection Missing `cnf`

**Setup:** RS policy mandates mTLS/DPoP binding.

**Attack/fault:** AS test response accidentally omits `cnf` while returning `active:true`.

**Expectation:** RS rejects or reports an integration error per policy. Do not treat missing `cnf` as a valid plain token.

### 22.7. Client Compromised with Both Token and Private Key Stolen

Sender constraints **do not stop an attacker** if the attacker steals **both the access token and the corresponding private key/certificate**.

This test must confirm:

- The system does not claim DPoP/mTLS protects against complete client compromise.
- Token revocation, key/cert revocation, and audience/scope/object-level policies still work.
- Alerts can detect anomalous behavior in accordance with privacy policy.
- Keys must be stored in a secret manager/HSM/keystore when appropriate.

### 22.8. Retrying the Same Operation with a New DPoP Proof

A client sends `POST /payments`, times out, and then signs a new proof with a different `jti` to retry.

The new DPoP proof may be valid, but **does not automatically prevent double payment**. The API needs separate idempotency keys and transaction semantics. Binding tests and idempotency tests must be organized independently.

## 23. Fault Injection: AS, Gateway, and Replay Store Failures

A safe test suite must deliberately inject the following faults:

| Fault | What Data Is Known? | Permitted Behavior |
| --- | --- | --- |
| AS introspection timeout, no unexpired cache | Token active status unknown | Do not grant access, e.g., 503 |
| AS HTTP 5xx or 429 | No new introspection evidence | Do not turn error into fake `active:false` or `active:true` |
| AS HTTP 200 + `active:false` | Token inactive | Reject |
| AS HTTP 200 + `active:true` but missing required `cnf` | Missing binding evidence | Reject |
| AS JSON invalid `cnf.jkt` / `x5t#S256` schema | Invalid metadata | Reject |
| DPoP replay store timeout | Cannot verify `jti` is unused | Do not accept proof when policy requires replay check |
| Gateway loses verified cert info | No TLS peer evidence | Reject mTLS-bound token |
| Gateway receives certificate header from attacker | Untrusted | Do not use as peer certificate |
| RS active cache TTL expired | No unexpired evidence | Re-introspect or return temporary error |
| Token just revoked while RS cache is still unexpired | Active snapshot may be stale | Do not extend beyond TTL; measure revoke lag |
| RS has large clock skew | DPoP `iat`/token `exp` may be misjudged | Alert, sync clocks, and bound policy |
| Two RS regions receive the same proof | Possible race | Atomic/consistent replay protection per contract |

### 23.1. Do Not Turn “Network Unavailable” into “Valid Token”

Wrong:

```text
try introspect(T)
catch timeout:
    if proof signature valid:
        return allow    # SAI: không biết token còn active
```

Correct in principle:

```text
if introspection unavailable and no fresh trusted cache:
    return verification_unavailable

if metadata active=true:
    continue proof/binding, audience/scope/expiry and object auth

if metadata active=false:
    return invalid_token
```

**A DPoP proof or TLS certificate is not a license to substitute for token state.**

### 23.2. Can a Circuit Breaker Use the Cache?

An RS may use an introspection cache **within its policy-allowed lifetime** when the AS loses connectivity. However, **on every request** it must still verify the corresponding binding/proof. Never use a stale cache past `exp` or past its configured TTL just because the system is degraded.

## 24. Multi-Region, Concurrency, and Distributed Testing

If a system has 3 RS replicas/regions, the following bugs will rarely appear in single-process unit tests:

- `jti` replay accepted concurrently on two replicas.
- DPoP replay cache replication lag allowing a proof to be reused in another region.
- AS introspection replica returning stale binding metadata or unsynchronized token state.
- Region A proxy using the right public URI while region B uses an internal URI for `htu` comparison.
- Token binding cached in region A while region B accidentally drops `cnf`.
- Unsynchronized rotating certificate/key rollout causing one region to accept old tokens against policy.
- Rate limiter / denial-of-service overloading the replay store or AS, while the route still lets requests reach the handler.
- Clock skew between regions A/B leading to differing `iat` decisions.

### 24.1. How to Structure a Concurrency Test

1. Create a test DPoP-bound token.
2. Create **a single proof** with a fixed `jti` and valid signature.
3. Dispatch the exact same proof concurrently to two or more RS instances with the matching route.
4. Record outcomes at the **binding/replay layer**, not just the final HTTP status.
5. Assertion: **no two requests both pass the replay check** under the profile's consistency contract.
6. Repeat many times under stable timing assumptions to surface races.
7. If the replay store is partitioned, test fail-closed behavior or defined safety bounds.

Do not rely on **random sleep delays** as the sole way to trigger races: tests must synchronize request starts and observe real atomicity.

### 24.2. Running Chaos Tests Without Leaking Credentials

- Run on an isolated test issuer/RS.
- Use short-lived fake/test credentials.
- Do not print access tokens/DPoP proofs to the console when a test fails.
- Log only request IDs and reason enums.
- Do not push PEM private keys into CI artifacts or tickets.
- Clean up the replay cache and test token state after the suite.

## 25. Testing Pyramid from Low to High

| Level | Objective | Tools/Environment | Cannot Be Proven at This Level |
| --- | --- | --- | --- |
| **Unit** | Matching `cnf`, audience, scope, exp, parsers, and rejection reasons | Vitest/Jest + fake clock | Real TLS/crypto integration |
| **Contract** | Introspection schema, proper `cnf` types, token types, and policy | AS/RS test doubles + schema tests | Proxy/network bypasses |
| **Crypto integration** | Signing/verifying DPoP, JWK thumbprint, `ath`, cert fingerprint | Crypto libraries + test keys | Deployment trust boundaries |
| **Transport integration** | TLS handshake, proxy cert verification, Host/htu | TLS test listener + ingress | Multi-region races |
| **System E2E** | AS issues bound token, RS introspects and uses proof, revocation | Isolated AS/RS/stores | Region-wide failures without fault injection |
| **Concurrency/chaos** | `jti` replay across replicas, cache lag, outages | Multiple RSs, shared replay store, fault injection | Any production configs differing from test |

**Do not call a test E2E when the entire AS, TLS, and replay store are mocked**. Test names and scopes must accurately state what was verified.

## 26. Comprehensive Test Matrix: Binding + Opaque Token Lifecycle

| # | Scenario | Expectation |
| ---: | --- | --- |
| 1 | Active opaque token, matching mTLS cert, sufficient audience/scope | Can proceed to data authorization |
| 2 | mTLS-bound token for cert A, using cert B | Reject |
| 3 | mTLS-bound token, no client cert | Reject |
| 4 | mTLS-bound token, client self-asserts `X-Client-Cert=A` | Do not trust unverified header |
| 5 | mTLS-bound token, cert A2 replaces A | Do not automatically accept token bound to A |
| 6 | Cert A same CA, matching SAN, but token bound to cert B | Reject due to fingerprint mismatch |
| 7 | Active token, valid cert A, Billing `aud` at Orders | Reject |
| 8 | Active token, valid cert A, insufficient scope | Reject |
| 9 | Active token, valid cert A, wrong tenant/object | Reject |
| 10 | Expired token, valid cert A | Reject |
| 11 | Revoked token, valid cert A | Reject once state converges |
| 12 | mTLS-bound token missing `cnf` | Reject when endpoint requires binding |
| 13 | Introspection `cnf.x5t#S256` wrong type | Reject |
| 14 | Introspection HTTP 200 `active:false` | Reject token |
| 15 | DPoP token bound to K_A, proof signed by K_A, valid claims | Can proceed to data authorization |
| 16 | DPoP token K_A, valid proof signed by K_B | Reject |
| 17 | DPoP proof invalid signature | Reject |
| 18 | DPoP proof `alg=none` or symmetric alg | Reject |
| 19 | DPoP proof with `jwk` containing private key | Reject |
| 20 | DPoP proof missing `jti` | Reject |
| 21 | DPoP proof repeated `jti` | Reject replay |
| 22 | Repeated proof concurrently sent to two RSs | Do not accept twice per atomic replay contract |
| 23 | Proof `htm` does not match HTTP method | Reject |
| 24 | Proof `htu` differs from public API URI | Reject |
| 25 | Proxy replaces Host/Proto with untrusted header | Do not use that header to relax `htu` |
| 26 | `ath` hashes a different token | Reject |
| 27 | `ath` missing on Resource Server DPoP request | Reject |
| 28 | DPoP `iat` too old or too far in future | Reject |
| 29 | Nonce required but missing/wrong | Challenge or reject per profile |
| 30 | DPoP-bound token presented via Bearer without proof | Reject |
| 31 | DPoP token introspection missing `cnf.jkt` | Reject if profile requires |
| 32 | DPoP key rotated, old token used with new key | Reject |
| 33 | Valid DPoP token, fresh proof, but wrong `aud` | Reject |
| 34 | Valid DPoP token, fresh proof, insufficient scope | Reject |
| 35 | Valid DPoP token, fresh proof, wrong tenant | Reject |
| 36 | Revoked token, perfect DPoP proof | Reject once revocation is visible |
| 37 | Active cache hit, mTLS request uses different cert | Still reject |
| 38 | Active cache hit, repeated DPoP proof | Still reject replay |
| 39 | Active cache past `exp` | Do not use |
| 40 | AS introspection timeout, no valid cache | Fail closed, temporary error |
| 41 | Replay cache unavailable | Do not skip replay check when mandatory |
| 42 | AS metadata wrong issuer | Reject |
| 43 | Unbound token sent to binding-required route | Reject |
| 44 | Cache key mixes issuer/RS | Test catches disallowed cross-context reuse |
| 45 | Duplicate `Authorization` header or wrong scheme | Reject per parser/profile |
| 46 | Duplicate DPoP proof, newly issued bearer token | Does not turn old proof into a valid proof |
| 47 | Same plain Bearer token legitimately used multiple times | Do not automatically treat token string reuse as replay |
| 48 | Payment POST with fresh proof for same operation | Idempotency handles separately |
| 49 | Logs contain raw token/proof/private key | Privacy/security test fails |
| 50 | Direct backend access from Internet client | Cannot bypass trusted ingress |
| 51 | Newly issued token but AS replica lacks `cnf` yet | Do not downgrade; detect consistency lag |
| 52 | AS returns stale `cnf` after key rotation | Do not accept proof with mismatched binding |
| 53 | DPoP proof sent to wrong endpoint / token-endpoint proof reused | Reject via `htu/htm` and replay |
| 54 | Quota/RL outage during verification | Do not bypass authentication/binding |

Tests should assert an **expected reason** to confirm the right failure was caught. For example, a token with wrong `ath` rejected due to an expired `iat` **does not prove the `ath` check works**. Keep all other conditions valid so you test the exact intended branch.

## 27. Given–When–Then for Core Scenarios

```gherkin
Feature: Kiểm thử sender-constrained opaque access token

  Scenario: mTLS token chỉ được dùng với certificate đã bind
    Given Authorization Server đã cấp opaque token T cho cert A
    And introspection trả active=true và cnf.x5t#S256 của cert A
    When client gửi T qua TLS client certificate B
    Then Resource Server từ chối request vì binding mismatch
    And business handler không được thực thi

  Scenario: DPoP token không được hạ cấp thành Bearer
    Given Authorization Server đã cấp opaque token D bound với key K1
    And route yêu cầu DPoP
    When client gửi Authorization Bearer D không có DPoP proof
    Then Resource Server từ chối request
    And token active=true không làm thay đổi quyết định

  Scenario: DPoP proof gắn với token cụ thể
    Given token T1 và T2 cùng bound với key K1
    And DPoP proof mới có ath của T1
    When client gửi T2 và proof đó
    Then Resource Server từ chối do ath mismatch
    And không dựa vào việc hai token cùng public key để cho qua

  Scenario: DPoP proof bị replay đồng thời trên hai RS replicas
    Given cùng DPoP proof P đã được ký hợp lệ
    And hai RS replicas dùng replay store có kiểm tra atomic
    When P được gửi đồng thời tới cả hai replicas
    Then nhiều nhất một request vượt qua replay check
    And các request còn lại bị từ chối là replay

  Scenario: Token đã thu hồi dù proof vẫn hợp lệ
    Given AS đã commit revoke token T
    And RS không còn cache active hợp lệ
    And client gửi T với proof đúng khóa binding
    When RS introspect T và nhận active=false
    Then RS từ chối token
    And không cho phép xử lý nghiệp vụ

  Scenario: AS timeout không được bypass binding
    Given RS không có metadata introspection còn hạn
    And AS introspection không sẵn sàng
    When client gửi opaque token và một DPoP proof hợp lệ
    Then RS không coi token active chỉ từ proof
    And RS trả lỗi tạm thời theo hợp đồng
```

These are behavioral scenarios, not an executable test file; the specific framework still needs fixtures, setup/teardown, and assertions on side effects.

## 28. Dedicated Monitoring and Auditing for Binding

Important signals:

- Rejection counts for `missing_binding`, `mtls_cert_mismatch`, `dpop_key_mismatch`.
- Counts of DPoP proofs with invalid signatures, invalid `htm/htu/ath`, and `iat` outside the window.
- Counts of rejected `jti` replays, replay store latency, and errors.
- TLS client certificate handshake failures at the gateway.
- Counts of AS introspection responses missing `cnf` on binding-required routes.
- Rates of `401`, `403`, and `503` separated by cause, not lumped together improperly.
- DPoP nonce challenge rate and abnormal retry loops.
- AS introspection latency, cache hit/miss, token expiry, and revocation lag.
- Discrepancies in binding mismatch rates across RS replicas/regions.
- False-positive tests during certificate/key rotation.

### Credential-Free Auditing

Example:

```json
{
  "event": "oauth.binding_validation_denied",
  "request_id": "req-1051",
  "service": "orders-api",
  "binding_profile": "mtls",
  "reason": "certificate_mismatch",
  "http_status": 401
}
```

Do not log:

- Raw opaque access/refresh tokens or Authorization headers.
- Raw DPoP proof JWTs (may contain identifiers/key metadata).
- TLS private keys, client secrets, or HTTP client assertions.
- Raw introspection request/response bodies if they contain credentials or PII.
- Certificate PEMs or full SANs/subjects when unnecessary for auditing.
- Raw `jti` or token fingerprints as high-cardinality metric labels.

If correlation is needed, use request IDs and **controlled HMAC fingerprints** per privacy requirements; do not build unnecessary linkable profiles by token/proof.

## 29. Checklist Before Accepting the Binding Feature

### AS and Metadata

- [ ] Sender-constrained token profile is clearly defined: mTLS or DPoP, without ambiguity.
- [ ] AS issues tokens with `cnf.x5t#S256` or `cnf.jkt` per profile.
- [ ] RFC 7662 introspection returns properly typed `active` and sufficient metadata for the RS to check binding.
- [ ] When the AS omits required metadata, the RS does not downgrade the token to bearer.
- [ ] Audience, scope, expiry, and revocation policies still work.
- [ ] Newly issued tokens have introspection read-after-write consistency per contract.

### mTLS

- [ ] Real TLS handshake with certificate A passes and B fails per binding.
- [ ] Certificate thumbprint is computed from the leaf certificate DER, not from client name or CA.
- [ ] Certificate rotation A → A2 does not automatically transfer old tokens' bindings.
- [ ] Gateway strips client-asserted certificate headers and authenticates the backend path.
- [ ] `tls_client_auth` at the AS is not treated as proof that the token is certificate-bound.
- [ ] TLS chain/time/revocation trust policies are tested.

### DPoP

- [ ] Proof JWT signature, `typ`, algorithm, and public JWK are verified.
- [ ] `cnf.jkt` is computed accurately per RFC 7638 and matches the key that signed the proof.
- [ ] `htm` and `htu` are checked against the true method/URI via a trusted proxy.
- [ ] `ath` is computed from the exact presented access token.
- [ ] `iat`, `jti`, and nonce (if required) are verified.
- [ ] Replay cache operates atomically across multiple replicas/regions.
- [ ] A token bound to K_A cannot be used with a proof from K_B.
- [ ] A DPoP-bound token is not accepted via `Authorization: Bearer`.
- [ ] A proof from the token endpoint cannot automatically be reused at the RS.

### RS, Caching, and Operations

- [ ] Binding check runs **on every request**, including introspection cache hits.
- [ ] Cache TTL does not exceed `exp` when present and complies with revocation policy.
- [ ] Active tokens with wrong issuer/audience/scope/object policy are still rejected.
- [ ] AS introspection unavailability does not turn into `active:true`.
- [ ] Replay store unavailability does not skip replay checks if required by profile.
- [ ] Tests exist for concurrency, key/cert rotation, proxy spoofing, failover, and clock skew.
- [ ] No raw tokens, DPoP proofs, or private keys are logged.
- [ ] Monitoring distinguishes binding errors from token inactivity and infrastructure failures.
- [ ] Rollback/canary rollout creates no downgrade window.

## 30. Self-Check Questions

1. Why is `active=true` alone insufficient to allow a request with a sender-constrained token?
2. Which field in `cnf` is typically used for mTLS token binding per RFC 8705?
3. Why does a certificate with the same `client_id` but a different DER still fail to match an old token automatically?
4. Does authenticating an OAuth client with mTLS at the token endpoint automatically make the access token certificate-bound?
5. How can you prove a forged `X-Client-Cert` header cannot get past the gateway?
6. For DPoP, does `cnf.jkt` represent the public key or the raw access token?
7. Why is an arbitrary `JSON.stringify(jwk)` not the standard way to compute a JWK thumbprint?
8. What data does `ath` in a DPoP proof at the Resource Server bind to?
9. Tokens T1 and T2 are bound to the same key; can a proof containing T1's `ath` be used for T2?
10. Which parts of the request do `htm` and `htu` protect? Is the query included in `htu`?
11. Why does the `jti` check require atomicity when the RS runs multiple replicas?
12. How does the replay cache differ from the introspection cache?
13. When the server requires a nonce, can the client retry using the same proof?
14. If a DPoP proof has a valid signature but the token was revoked, what should the RS decide?
15. If the RS caches `active:true`, may it skip checking the cert/DPoP proof on subsequent requests?
16. Why can time skew cause false positives for `iat` and `exp`?
17. On AS timeout, can a valid proof substitute for introspection's `active` status?
18. Are sender-constrained tokens still helpful if an attacker obtains the private key as well?
19. Why does DPoP not replace idempotency for `POST /payments`?
20. Which tests strictly require real TLS/crypto/replay stores rather than mocks alone?
21. When an RS switches policy from Bearer to DPoP-only, what downgrade bugs must be tested?
22. What should be logged to investigate binding mismatches without leaking credentials?

## 31. Key Takeaways

**Token binding testing must prove two independent things:** the AS bound the token to the **right certificate or key**, and the RS only accepts the token when the **current request** carries matching proof of possession. With opaque access tokens, binding metadata is received by the RS via **RFC 7662 introspection** (or an equivalent authoritative AS–RS mechanism), not inferred from the token string.

- With **mTLS certificate-bound tokens (RFC 8705)**, verify `cnf["x5t#S256"]` against the SHA-256 thumbprint of the DER of the **verified TLS client certificate**. Certificates with the same client name but different fingerprints do not match automatically.
- With **DPoP-bound tokens (RFC 9449)**, verify `cnf.jkt`, proof signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if required. `jti` replay requires synchronous/atomic checking within the protection scope.
- **Valid binding does not replace active status, issuer, audience, scope, expiry, revocation, or object/tenant permissions.** An introspection cache hit likewise does not replace per-request proof verification.
- When `cnf` is missing, proof is missing, cache/replay store fails, AS times out, or a proxy lacks verified identity, **never downgrade to plain bearer or allow access by default**.

A trustworthy test suite must progress from **unit → contract → crypto/TLS integration → E2E → concurrency/fault injection**, using isolated test credentials and verifying exact failure branches. The goal is not merely getting “HTTP 401 on bad cases”, but **proving that an adversary holding only the token, without a valid private key/certificate, cannot get past the binding check** in the deployed architecture.

### Standard Reference Documents

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication via mTLS, certificate-bound access tokens, and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `jkt`, `ath`, `htu`, `htm`, `jti`, and nonce.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): method for computing public JWK thumbprints.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access tokens and `active`/confirmation metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting Bearer tokens and HTTP errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): clients, grants, token endpoints, scopes, and foundational OAuth.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting resource/audience at token issuance.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security recommendations, including mitigating token replay impact.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, URIs, and foundational HTTP rules.

*The TypeScript, Vitest, TLS fixture, replay cache, and TTL policy examples are illustrative test designs; adjust them to the Authorization Server, Resource Server, runtime, TLS infrastructure, and OAuth profile being deployed.*
