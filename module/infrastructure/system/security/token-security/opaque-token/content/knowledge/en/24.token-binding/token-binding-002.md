# mTLS-Bound Tokens

An **mTLS-bound token**, or **certificate-bound access token**, is an access token **bound to a client-side TLS certificate**. Someone who merely copies the token string does **not have enough** to use the token at the Resource Server (RS): they must also prove possession of the private key corresponding to the certificate that the Authorization Server (AS) associated with the token upon issuance. This mechanism reduces the risk of **replaying a stolen access token** (*bearer token replay*), though it does not eliminate the need to check the token, scope, audience, expiration, revocation, or business authorization.

In OAuth 2.0, **RFC 8705** specifies **mutual-TLS (mTLS) client authentication** and **certificate-bound access tokens**. These two features are related, but they are not the same thing:

- **mTLS client authentication:** The AS authenticates a confidential client via a certificate/key on the TLS connection to the AS.
- **Certificate-bound access token:** The AS attaches a **certificate fingerprint** to the token; the RS must require the **corresponding certificate and proof of key possession** on the TLS connection using the token.

This lesson belongs to the **Token binding** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The focus is on **opaque access tokens** issued by the AS and verified by the RS via **RFC 7662 introspection**, along with the `cnf.x5t#S256` structure, transport-layer mTLS mechanisms, TLS termination handling, scope/audience constraints, expiration, revocation, caching, and fault tolerance.

> **Principle:** **`active:true` is not enough to accept an mTLS-bound token.** The RS must also receive a **client certificate whose key possession has been verified by TLS**, compute the fingerprint of **that exact certificate**, and match it against `cnf.x5t#S256` reliably provided by the AS. Never skip this step when the token is still valid or when the AS/mTLS encounters an error.

## 1. Why Bind an Access Token to the Sender?

A **plain bearer token** works in the sense that a request sending a valid `Authorization: Bearer ...` value can be accepted by the RS if all other conditions pass. If the token is copied from logs, process memory, a proxy, or a compromised client, an attacker can attempt to reuse it.

```text
Client hợp lệ                   Attacker
  |                              |
  |-- Bearer T --> Orders API    |
  |                              |-- Bearer T --> Orders API
  |                                  (nếu T còn hợp lệ và đúng audience,
  |                                   RS có thể chấp nhận token thuần Bearer)
```

A **sender-constrained token** adds the requirement that the token presenter must hold a **secret key** corresponding to the binding information. With mTLS, proof of key possession happens inside the **TLS client authentication handshake**, not in a self-declared header.

```text
AS:
  Khi cấp T, gắn T với chứng chỉ M:
  thumbprint = BASE64URL(SHA256(DER(M)))

RS:
  Nhận T qua kết nối TLS có chứng chỉ client M_actual
  So thumbprint(DER(M_actual)) với thumbprint đã bind trong T
  Chỉ khi khớp + token active + quyền phù hợp mới có thể cho phép
```

**What this mechanism protects against:** an attacker who holds token T but **does not have the private key** of certificate M generally cannot complete the corresponding TLS client authentication step when calling the RS.

**What this mechanism does not protect against on its own:** if the attacker has both the token and the private key, compromises the workload holding the key, abuses a legitimate application to send requests, or compromises a trusted TLS proxy, the risk remains. mTLS binding is a replay-mitigation layer, not a replacement for runtime security or authorization.

## 2. Four Objects That Must Not Be Equated

| Object | Role | Example |
|---|---|---|
| **Client identity** | The application's OAuth registration | `client_id=orders-bff` |
| **TLS client certificate** | Exposes public key/identity, used in the TLS handshake | X.509 certificate M whose private key is held by the client |
| **Opaque access token** | Credential issued by the AS for the client to use at the RS | `opq_k8Z4...` |
| **Token binding metadata** | Certificate fingerprint that the token must accompany | `cnf: {"x5t#S256":"..."}` |

**`client_id` is not a certificate.** A single client can have multiple certificates under a rotation strategy and multiple tokens bound to different certificates.

**A certificate is not a token.** The mTLS handshake verifies key possession, but does not by itself grant the `orders:read` scope or permission to view orders.

**An opaque token does not carry metadata readable directly at the RS.** The RS must query the AS via introspection or an established verification mechanism. `cnf` from an introspection response is metadata confirmed by the AS, completely different from a `cnf` self-sent by the caller.

## 3. Distinguishing mTLS Client Authentication from mTLS-Bound Access Tokens

A common mistake is thinking “the client called the token endpoint over mTLS, so **every** issued access token is definitely bound to the certificate”.

**Incorrect.** You must verify **both the client authentication configuration** and **the certificate-bound token issuance policy**.

| Dimension | mTLS client authentication | Certificate-bound access token |
|---|---|---|
| Question | Who is calling the **AS token endpoint**? | Who can **use the access token at the RS**? |
| Where verified | AS | RS |
| Evidence | Client cert + TLS proof at AS | Client cert + TLS proof at RS, compared against binding in token |
| What is protected | Authenticating the OAuth client at the AS | Preventing access token replay outside the cert holder |
| Metadata/registration | `tls_client_auth` or `self_signed_tls_client_auth` when supported | Certificate-bound token issuance policy; `cnf` in token/introspection |
| If deployed alone | AS can authenticate the client via mTLS yet issue unbound tokens | Client can use another auth method at AS while presenting a cert to bind the token, per supported contract |
| If the certificate is rotated | Client auth needs the new cert accepted at AS | Old tokens remain bound to the old cert fingerprint; RS does not automatically accept the new cert |

### Two mTLS client authentication methods in RFC 8705

1. **`tls_client_auth`:** Authenticates the client using a certificate under a PKI model, with registered certificate identification rules.
2. **`self_signed_tls_client_auth`:** Authenticates using a registered self-signed certificate/public key per policy.

**Certificate-bound access tokens are not limited only to the `tls_client_auth` method.** An AS/RS implementation may support certificate-bound tokens when the client authenticates at the AS in another way, provided the AS receives the necessary client certificate to create the binding and both sides enforce the profile properly.

**mTLS authentication at the AS and sender constraints at the RS must be tested independently.** An mTLS connection between the RS and the introspection endpoint is not proof of the certificate of the client calling the RS.

## 4. End-to-End Flow: AS Issues an Opaque mTLS-Bound Token

Suppose the system has:

- Confidential client/BFF: `orders-bff`.
- Authorization Server: `https://auth.example.com`.
- Resource Server: `https://api.example.com/orders`.
- Client certificate used for binding: `M1`, with the private key held solely by the client.
- The AS issues **opaque access token** `T1`, with scope `orders:read` and audience Orders API.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF (cert M1)
    participant A as Authorization Server
    participant D as AS Token Store
    participant R as Orders API (Resource Server)
    C->>A: TLS handshake, client certificate M1 + proof of private key
    C->>A: POST /token (grant + client authentication theo cấu hình)
    A->>A: Kiểm tra grant, scopes, audience và certificate
    A->>A: fingerprint(M1) = base64url(SHA-256(DER(M1)))
    A->>D: Lưu T1/fingerprint + cnf.x5t#S256 + exp + status
    A-->>C: Opaque access token T1 (token_type Bearer)
    C->>R: TLS handshake, client certificate M1 + proof of private key
    C->>R: Authorization: Bearer T1
    R->>A: POST /introspect token=T1 bằng credential riêng của RS
    A-->>R: active:true, aud, scope, exp, cnf.x5t#S256
    R->>R: So hash cert M1 thực tế với cnf; kiểm tra aud/scope/ACL
    R-->>C: Trả dữ liệu hoặc từ chối
```

**Three distinct connection legs:**

1. **Client → AS:** TLS with a client cert so the AS obtains the fingerprint when issuing the token; may simultaneously serve as client authentication.
2. **Client → RS:** TLS with the **exact bound certificate** (or an equivalent certificate matching the fingerprint); the RS verifies private-key possession in TLS and matches `cnf`.
3. **RS → AS/introspection:** The RS authenticates using **the RS's own** credentials/permissions. Any RS certificate used on this leg is **not** the certificate to compare against token T1's `cnf`.

Separating these trust relationships avoids a critical bug: the RS comparing the certificate of the **introspection channel** instead of the certificate of the **API request channel**.

## 5. Certificate Binding Represented via `cnf.x5t#S256`

RFC 8705 uses a confirmation structure `cnf` containing the **`x5t#S256`** field to represent the **SHA-256 certificate thumbprint**.

Example introspection response for an RS:

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-certificate>"
  }
}
```

The string inside `<...>` in the example is a **placeholder**, not a usable real thumbprint. In real data, `x5t#S256` is the Base64url string of a **32-byte SHA-256 digest**, **with no `=` padding**.

### Formula

```text
certificate_der = DER_encode(X509_certificate)
digest          = SHA256(certificate_der)
thumbprint      = BASE64URL_NO_PADDING(digest)
```

**Do not use:**

- SHA-256 of the **PEM text** string including `-----BEGIN CERTIFICATE-----` and newlines.
- SHA-256 of only the **public key** if the contract requires a full-certificate hash.
- `Subject DN`, `CN`, serial number, or filename as the certificate-bound token match.
- SHA-1 `x5t` instead of `x5t#S256`.
- A fingerprint value self-supplied by the client in JSON/headers where the RS has not verified the source and key possession.

### Why hashing the **entire certificate** matters

Two certificates with the **same public key** but different serials, validity periods, or extensions produce **different DER certificates**, hence different `x5t#S256` values. Rotating to a renewed certificate with the same private key can still **make tokens bound to the old cert unusable with the new cert**.

This directly impacts certificate rotation strategy and cutover testing.

## 6. Binding at the Authorization Server on Token Issuance

A client credentials token request can go over mTLS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-if-method-basic>

grant_type=client_credentials&scope=orders%3Aread
```

**What does not appear in the HTTP snippet:** certificate `M1` is part of the **TLS handshake**, **not** inside an HTTP header named `X-Client-Certificate` self-set by the caller. `Authorization: Basic` in the example is only for client authentication when the registered method is Basic; if the AS uses `tls_client_auth`, the request follows the mTLS client authentication contract and does not simultaneously use another client auth method.

The AS must:

1. Know the configured **token endpoint/mTLS endpoint** and proper TLS connection.
2. Receive the **actual certificate whose private-key possession was verified by the TLS stack**, or a context securely handed off by a trusted mTLS gateway.
3. Authenticate the OAuth client **using its registered method**.
4. Validate grant, scope, resource/audience, tenant, lifetime, and **certificate-bound token** issuance policy.
5. Compute `x5t#S256` from the **DER of the client cert itself**, not using a self-declared thumbprint.
6. Attach the fingerprint to the issued token as trusted metadata; for opaque reference tokens, this typically resides in the token store.
7. Return the access token and lifecycle metadata; never leak the cert private key or raw token via logs.

Illustrative token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_y7N4xQ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type: "Bearer"` and `Authorization: Bearer` can still be used** for certificate-bound access tokens. Binding is enforced at the RS via `cnf` and TLS client proof; **do not infer that a token is unbound merely from the string “Bearer” in the response**.

## 7. Registration Configuration and mTLS Endpoint Aliases

Not every AS uses the same hostname/port for both the authorization endpoint and the mTLS-enabled token endpoint. **RFC 8705** supports **mTLS endpoint aliases** so clients can discover the appropriate endpoints when published in AS metadata (e.g., via OAuth Authorization Server Metadata per RFC 8414).

Illustrative metadata:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth2/token",
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.com/oauth2/token",
    "introspection_endpoint": "https://mtls.auth.example.com/oauth2/introspect",
    "revocation_endpoint": "https://mtls.auth.example.com/oauth2/revoke"
  }
}
```

This is a **configuration example**, not a full discovery response. Actual aliases depend on the AS and the endpoints it supports. The client uses the appropriate alias **from verified AS metadata**, not an arbitrary mTLS URL taken from an access token or user request.

### Configuration checkpoints

- `issuer` matches the trusted domain and profile.
- The token endpoint host performs TLS client-certificate negotiation.
- The AS server certificate is verified by the client, preventing sending client credentials/refresh tokens to an imposter server.
- Certificate-bound token issuance policy is enabled for permitted clients/grants.
- The certificate bound by the AS is the certificate on the **actual token-issuance connection**.
- Load balancer and TLS termination configs do not cause the AS to mistake the **proxy's** certificate for the client's certificate.
- If an AS supports both a regular endpoint and an mTLS alias, clients must not accidentally fall back to the non-binding endpoint when policy requires sender-constrained tokens.
- When using introspection/revocation aliases from the RS, **RS authentication to the AS** remains a separate relationship.

**Do not hardcode a UI flag like `mTLS=true` and assume the AS has bound the token.** Tests must read trusted token metadata or introspection where authorized to verify that `cnf.x5t#S256` actually exists.

## 8. What Must the Resource Server Do When Receiving an mTLS-Bound Token?

The RS is where the sender constraint is **enforced**. If the RS only checks `active:true`, an mTLS-bound token can be downgraded into a plain bearer token.

Verification flow for a request:

1. Parse a valid Bearer credential.
2. Obtain the **actual client certificate from the TLS peer** or context from a trusted ingress that verified TLS/PoP.
3. Verify the TLS client authentication condition of the call path per policy. Do not rely on self-declared certificates/headers.
4. Introspect the opaque token via a trusted configured AS, or use a **non-expired** cached result per policy.
5. Require `active` to be boolean `true`.
6. For endpoints/tokens requiring binding, `cnf.x5t#S256` must be present with valid schema/encoding.
7. Compute the SHA-256 hash of the verified DER certificate from the TLS peer and compare with the `cnf` value.
8. Only when binding is valid should remaining conditions be checked: issuer, audience, scope, `exp`/`nbf` if present, sender policy, tenant, and ACL.
9. If any mandatory condition is missing/invalid, **deny authorization** and perform no side effects.

### Flowchart

```mermaid
flowchart TD
    A["Client kết nối API qua TLS"] --> B{"Client certificate/proof có đáng tin?"}
    B -- "Không" --> X["Từ chối, không xử lý nghiệp vụ"]
    B -- "Có" --> C["Lấy DER peer certificate thực tế"]
    C --> D["Đọc Bearer access token"]
    D --> E{"Introspection/cache còn bằng chứng?"}
    E -- "Không/AS lỗi" --> Y["Fail closed; lỗi phụ thuộc phù hợp"]
    E -- "Có" --> F{"active là boolean true?"}
    F -- "Không" --> Z["401 invalid_token"]
    F -- "Có" --> G{"cnf.x5t#S256 tồn tại và hợp lệ?"}
    G -- "Không" --> Z
    G -- "Có" --> H["SHA256(DER(cert)) và so với cnf"]
    H --> I{"Thumbprint khớp?"}
    I -- "Không" --> Z
    I -- "Có" --> J{"Issuer/audience/scope/expiry/ACL?"}
    J -- "Không" --> K["Từ chối theo lý do"]
    J -- "Có" --> L["Cho phép tài nguyên"]
```

**The ordering is explanatory**, not a requirement that every framework must call introspection before or after certificate parsing. What matters is that no branch reaches **ALLOW** when binding evidence, token state, or resource permissions are missing.

## 9. Computing the Thumbprint Correctly from the DER Certificate

A reference computation in Node.js when **an X.509 certificate from a verified TLS channel is already available**:

```typescript
import { createHash, timingSafeEqual, X509Certificate } from "node:crypto";

function certThumbprintS256(certPem: string): string {
  // X509Certificate.raw là DER của toàn bộ chứng chỉ X.509.
  const cert = new X509Certificate(certPem);
  return createHash("sha256")
    .update(cert.raw)
    .digest("base64url"); // Node.js trả Base64url không padding.
}

function matchesBoundCertificate(
  certPemFromTrustedTlsContext: string,
  expectedThumbprint: unknown
): boolean {
  if (typeof expectedThumbprint !== "string") return false;

  // SHA-256 -> 32 byte; Base64url unpadded có đúng 43 ký tự.
  if (!/^[A-Za-z0-9_-]{43}$/.test(expectedThumbprint)) return false;

  const actual = Buffer.from(certThumbprintS256(certPemFromTrustedTlsContext), "base64url");
  const expected = Buffer.from(expectedThumbprint, "base64url");
  if (actual.length !== 32 || expected.length !== 32) return false;

  return timingSafeEqual(actual, expected);
}
```

**Important:** The function above **only computes/compares thumbprints**; it **does not verify the TLS handshake or prove the caller possesses the private key**. The parameter `certPemFromTrustedTlsContext` must only be taken from an **mTLS endpoint that actually proved private-key possession**, or an ingress passing context authenticated over a separate trusted channel. **Never call this function with PEM uploaded or declared in headers by an HTTP client.**

### Why check canonical encoding?

The `x5t#S256` field is the Base64url encoding of a 32-byte digest. The parser must reject malformed values (wrong length, invalid characters) rather than fixing/guessing and accepting them. If strict canonical string checking is needed, you can **decode and re-encode** and require an exact string match. Use a constant-time comparison on the **digest bytes** to reduce timing side channels, though this does not replace secret/TLS protection.

### Avoid digest mistakes

```text
ĐÚNG:
  SHA-256( DER của X.509 certificate hoàn chỉnh )

SAI:
  SHA-256( PEM text của certificate )
  SHA-256( raw access token )
  SHA-256( Subject Public Key Info )   # khác x5t#S256
  SHA-256( client_id )
  SHA-1( DER của X.509 certificate )
```

## 10. Introspection Outcomes and Acceptance Decisions

For opaque tokens, the RS calls the trusted endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_y7N4xQ...&token_type_hint=access_token
```

### Case A — Token active and has certificate binding

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-bff",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<digest-M1>"
  }
}
```

The RS **allows only if** the TLS peer proves use of certificate M1, the fingerprint matches, and all issuer/scope/audience/expiry/ACL requirements pass.

### Case B — Token inactive

```json
{"active": false}
```

The RS **rejects**, even if the TLS peer presents the exact M1 certificate. **Having the right certificate does not resurrect an expired or revoked token.**

### Case C — Active but missing `cnf`

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

For an endpoint requiring an **mTLS-bound token**, the RS **denies authorization**. The token might be plain bearer, or the AS failed to publish required metadata. Never infer binding from `client_id` or the current connection's certificate.

### Case D — AS timeout, RS has no valid cache

The RS **has no conclusion** about `active` and `cnf`. It must fail closed, potentially returning an HTTP 503 dependency error. Do not turn a network outage into `active:true` or “skip binding” to maintain availability.

### Case E — `active:true` but thumbprint differs

The RS rejects per sender-binding policy, typically using an appropriate bearer `invalid_token` response, **without disclosing the expected fingerprint**. This could be a replay, misconfigured certificate rollout, or faulty TLS proxy mapping.

## 11. “Bearer” on the Wire, No Longer Plain Bearer at the Security Layer

A request using an mTLS-bound access token can still have the header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_y7N4xQ...
Accept: application/json
```

**There is no mandatory standard `X-Proof-Of-Possession` header required to complete mTLS binding.** The proof lies in the TLS handshake of the request to the RS.

Distinguish clearly:

| Aspect | Plain Bearer | mTLS-bound access token |
|---|---|---|
| Typical HTTP header | `Authorization: Bearer T` | `Authorization: Bearer T` |
| Requires token active? | Yes | Yes |
| Requires scope/audience/ACL? | Yes | Yes |
| Requires proving private key possession? | No general requirement | **Yes, via mTLS on the API request** |
| Has `cnf` metadata? | Not required | **Has trusted binding per profile** |
| Copied token without private key | Can be replayed | Normally unusable at a binding-enforcing RS |
| Client/cert compromised along with token | Still dangerous | **Still dangerous** |
| Can cookies/JavaScript create the proof? | No proof needed | Browser/BFF must have a valid mTLS path; cookie alone is insufficient |

When the frontend calls a BFF using a cookie and the BFF calls the RS over mTLS, the **BFF** is the party holding the certificate/key for the channel to the RS. Do not have browser JavaScript send a private key or inject a PEM header to “fake mTLS”.

## 12. Browser → BFF → Resource Server Architecture

For web apps, it is generally best to have a **BFF/server-side confidential client** hold the access token and private key, while the browser only holds a session cookie:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF (cert M1 + key)
    participant A as AS
    participant R as Orders API
    B->>F: HTTPS + __Host-session cookie
    F->>F: Xác minh session và CSRF nếu thao tác ghi
    F->>A: mTLS /token, nhận opaque token bound với M1
    A-->>F: T1
    F->>R: mTLS client cert M1; Authorization: Bearer T1
    R->>A: Authenticated introspection T1
    A-->>R: active + cnf.x5t#S256 + aud/scope/exp
    R->>R: Kiểm chứng M1 binding + quyền tài nguyên
    R-->>F: Dữ liệu
    F-->>B: Response ứng dụng
```

### Boundaries to protect

- **Browser → BFF:** Session cookie with appropriate `Secure`, `HttpOnly`, `SameSite`; CSRF/XSS protections.
- **BFF → AS:** BFF verifies the server TLS, uses its registered client authentication, and presents **cert M1** so the AS binds the token.
- **BFF → RS:** BFF performs **TLS client authentication** with certificate M1 and sends Bearer token T1.
- **RS → AS:** RS introspects using the RS's own credentials, not the BFF's secret/private key.
- **Business authorization:** RS checks principal/tenant/ownership/ACL; do not skip checks simply because the BFF is trusted.

**Never send the private key to the RS/AS.** TLS enables proving key possession via the handshake; the server only receives the public certificate and cryptographic proof handled by TLS.

### What when a browser calls an API directly?

Browsers can support client certificates in some enterprise environments, but certificate selection, UX, cross-origin behavior, and automation vary. **Do not assume an SPA can manage mTLS client keys as safely as a BFF.** Evaluate browser/device/TLS profiles; for many web apps, a BFF reduces complexity and avoids raw tokens in the browser.

## 13. TLS Termination: Architectural Mistakes That Easily Break Token Binding

Many RSs do not handle TLS directly; a **load balancer/API gateway/ingress** terminates TLS and forwards HTTP or another TLS connection to the app.

```text
Client --mTLS(cert M1)--> Gateway --TLS/service mesh--> RS application
                                   |
                                   +-- forwarded authenticated client-cert context?
```

If the app only sees the connection to the gateway, it may see the **gateway's** certificate instead of the caller's M1. Comparing `cnf` against the gateway cert will fail. Worse, if the app trusts headers self-sent by an Internet client, an attacker can spoof the expected fingerprint.

### Insecure pattern

```http
GET /orders/42 HTTP/1.1
Authorization: Bearer opq_y7N4xQ...
X-Client-Cert: <PEM-of-the-expected-certificate>
```

**This header does not prove the attacker possesses the private key.** If the gateway/app accepts the header without stripping values from the caller and without verifying the TLS context, token binding has been bypassed.

### Principled secure deployment pattern

1. Gateway enforces **client certificate** on routes requiring token binding.
2. The TLS stack verifies **proof of private-key possession**; certificate chain/registration trust follows policy.
3. Gateway reads **cert bytes from the verified TLS context**, not from client-sent HTTP headers.
4. Gateway **strips all previously client-sent identity headers**.
5. Gateway can either **enforce binding directly** after introspection, or pass the authenticated cert context to the RS over a **secure, controlled internal channel**.
6. RS only trusts the certificate context if the request comes from the authenticated gateway/workload; it can use a signed context, mTLS internal service identity, or a trusted interface.
7. There is no direct bypass path to the RS or HTTP route that skips binding verification.
8. Test failover/gateway replacement configs to ensure certificate data is not lost.

### Distinguishing two gateway roles

**Gateway as security enforcement point:** It introspects the token, checks `cnf`, and sets a trusted security principal for downstream. The app must know the boundary was verified by the gateway and prevent request bypass.

**Gateway only forwards cert context:** The RS app will perform introspection and binding comparison itself. In that case, the authenticity/integrity of the **forwarded peer cert context** is critical; never accept raw `X-Forwarded-Client-Cert` from the public Internet without source verification and sanitization.

**Do not treat “TLS between gateway and RS” as sufficient**: that connection only authenticates the gateway, not the original client's possession of private key M1.

## 14. TLS Trust: PKI Validation Differs from Binding Verification

There are two separate questions:

1. **Did the client actually prove possession of the private key** corresponding to X.509 certificate M1 in the TLS handshake?
2. **Is certificate M1 accepted by the endpoint's trust policy?** For example: PKI CA trust, certificate registration, pinning, or self-signed policy.

**Certificate-bound tokens** compare M1's fingerprint against `cnf` confirmed by the AS, so the certificate can use an appropriate trusted validation method **not necessarily identical to PKI client identity validation**. A system supporting self-signed certs must have an appropriate registration/matching policy; relying solely on global CA trust may accidentally block self-signed certs or trust too broadly.

**Never set `rejectUnauthorized=false` and assume any certificate is usable.** If the architecture allows self-signed certs, ensure TLS proof-of-possession is verified and the RS/AS has an authoritative mechanism to trust/match certificate bindings.

### TLS aspects to test

- Certificate request is enabled at the right TLS endpoint.
- The TLS handshake actually performs client/key possession verification.
- Anonymous/no-client-certificate connections are rejected when the endpoint requires token binding.
- Certificate chain, identity, and EKU are checked per environment policy when applicable.
- Cipher suites/protocol versions comply with security policy.
- Expired/revoked certificates are handled per PKI and sender-constraint rules.
- TLS resumption/session tickets do not drop or mix up authenticated client identities.
- TLS termination and header forwarding do not allow attackers to spoof mTLS context.

## 15. mTLS-Bound Tokens Do Not Replace Scope, Audience, or ACL

A single certificate M1 can be used for **multiple tokens**, and those tokens can have different permission scopes.

Example:

| Access token | Binding | Scope | Audience | Result at Orders API |
|---|---|---|---|---|
| T1 | M1 | `orders:read` | Orders API | Can read if ACL passes |
| T2 | M1 | `orders:write` | Orders API | Can write if ACL passes |
| T3 | M1 | `billing:read` | Billing API | **Reject** due to wrong audience |
| T4 | M2 | `orders:read` | Orders API | **Reject** if connection presents M1 |
| T5 | M1 | `orders:read` | Orders API, expired | **Reject** because expired |
| T6 | M1 | `orders:read` | Orders API, revoked | **Reject** because inactive |

**A matching binding grants no additional scope.** Upon succeeding on `cnf`, the RS has only verified **that the sender holds the private key of the certificate to which the token is bound**, not **that the token is authorized to perform the operation**.

### Relationship to `client_id` and `sub`

- `client_id` in introspection identifies the client to which the AS issued the token.
- `sub` can represent a user or a service principal depending on the grant/profile.
- `cnf` binds the token to the presenter's certificate.
- `aud` identifies which RS may accept the token.
- `scope` describes the granted permission scope.

**Do not infer `sub = certificate CN` without a dedicated identity policy.** A certificate may solely prove sender possession, not identify the business principal.

## 16. Expiration and Clock Skew: A Valid Certificate Does Not Extend a Token

An opaque access token may have:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "cnf": {"x5t#S256": "<digest-M1>"}
}
```

If `now >= exp` per the trusted time contract, the RS **must not authorize**, even if the certificate and thumbprint match.

Distinguish clearly:

| Deadline | Applies to | Consequence |
|---|---|---|
| **Access-token `exp`** | Token T | Token expires |
| **Certificate NotAfter** | Certificate M1 | TLS trust policy may reject expired cert |
| **Refresh-token expiry** | Credential to request new AT | AS rejects refresh if expired |
| **Client credential validity** | Secret/cert/key to authenticate at AS | Token endpoint may fail client auth |
| **Introspection cache TTL** | Token metadata at RS | Stale result must be re-verified |
| **BFF session expiry** | Browser–BFF session | BFF rejects session even if AT may still be valid |

**Do not use Certificate NotAfter as the access token `exp`.** A token has its own lifetime issued by the AS. Rotating/swapping a certificate does not increase the original token's `exp`.

### Leeway

If the RS uses `exp` from introspection, it must synchronize clocks with the AS. Clock skew leeway, if any, must be **small, bounded, and contracted**, and never override an `active:false` conclusion from the AS. If an mTLS-bound token is active yet `exp` has passed, **do not bypass expiration by allowing it because the certificate is still valid**.

## 17. Revocation and Propagation: A Revoked Token Can Still Remain in Cache

The AS may revoke opaque T1 before `exp`, while the RS still holds an `active:true` response in cache. For example:

```text
10:00:00  RS introspect T1 -> active:true, cnf=M1, cache 30 giây
10:00:07  AS revoke T1
10:00:14  Client dùng T1 cùng cert M1, RS còn cache dương
10:00:30  Cache hết TTL
10:00:31  RS introspect T1 -> active:false
```

**mTLS binding does not automatically notify the RS of revocation.** When a token is revoked while the party holding the token and private key can still call the API, RS caching can create a **detection delay**.

### Controls needed

- Small positive cache TTL per threat model, never exceeding trusted `exp`.
- Cache must store the required `cnf`, not just `active` and scope.
- A cache entry for a token must not be shared across issuers/tenants/RS identities when introspection responses are caller-specific.
- Every new request **must compare the current certificate against `cnf`**, even when the introspection result comes from cache.
- When the AS revokes a token, a trusted invalidation event can be used to reduce latency.
- Do not serve stale cache past TTL simply because the AS is unreachable.
- Do not store raw bearer tokens in cache keys/logs when a keyed fingerprint can be used.

### What is the impact of a revoked certificate?

If only the certificate is revoked in PKI, how long it takes the RS to stop accepting TLS client connections depends on **TLS validation, revocation checking, connection pooling/resumption**, and operations. If the security goal is to block an exposed/compromised token, consider **revoking the access token at the AS** and RS invalidation rather than relying solely on CRL/OCSP.

**Certificate revocation** and **OAuth access token revocation** are two different mechanisms; an incident may require both.

## 18. Introspection Cache: Binding Metadata Must Share Lifecycle with Token State

A cache entry can store:

```json
{
  "token_fingerprint": "<rs-cache-key>",
  "issuer": "https://auth.example.com",
  "rs_identity": "orders-rs",
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<digest-M1>"
  },
  "cached_at": 1924988400,
  "valid_until": 1924988430
}
```

Illustrative schema. When a client calls using cert M2, **do not use cached metadata bound to M1 and skip certificate comparison**.

### TTL formula

```text
effective_positive_ttl = max(
  0,
  min(policy_max_ttl, trusted_exp - trusted_now - safety_margin)
)
```

If the AS does not provide `exp`, the RS must follow the `active` contract and a conservative TTL; do not infer a long lifetime. If the AS sends `Cache-Control: no-store`, honor caching directives and relevant security policies.

### Context-scoped cache key

```text
key = HMAC(
  rs_cache_secret,
  canonical_encode(
    opaque_access_token,
    trusted_issuer,
    rs_identity,
    tenant,
    audience,
    introspection_policy_version
  )
)
```

**Do not put the client certificate sent to the RS into the cache key as a substitute for verification.** Token metadata can be cached independently of certificates, provided **every request proves the current certificate matches the binding**. If optimizing a cache for access decisions that already includes the certificate, ensure the key/TTL/policy cannot cause cross-certificate authorization.

### States to distinguish

| AS/cache outcome | Meaning | RS handling |
|---|---|---|
| `active:true` + valid `cnf` | Token active per AS at verification time | Proceed to compare TLS cert and scope/aud/ACL |
| `active:false` | AS does not confirm token is active | 401 `invalid_token` |
| AS timeout + cache miss | No conclusion yet | Fail closed; possibly 503 |
| AS timeout + valid cache | Previously verified evidence within TTL | Use per policy, still verify cert binding |
| Cache expired TTL | No valid evidence | Do not use stale data |
| Missing/invalid-schema `cnf` | Cannot verify sender constraint | Deny authorization for routes requiring mTLS-bound tokens |

## 19. Certificate Rotation: Why Can Old Tokens Become Unusable?

When certificate M1 is nearing expiration, the client needs to switch to M2. **Even if M2 reuses the same private key**, the DER certificate typically changes, so `x5t#S256` changes.

```text
T1 được cấp dưới chứng chỉ M1:
  cnf(T1) = SHA256(DER(M1))

Client đổi sang M2:
  SHA256(DER(M2)) != SHA256(DER(M1))

Client dùng T1 qua mTLS M2:
  binding mismatch -> RS phải từ chối
```

### A safe rotation process

1. Register or configure certificate M2 with the AS/PKI before shifting traffic.
2. Verify mTLS handshake and client authentication permissions with M2 per configuration.
3. **Request a new access token T2 while the client is presenting M2** so the AS binds T2 to M2.
4. Verify introspection of T2 returns `cnf.x5t#S256=hash(DER(M2))`.
5. Verify the RS accepts **T2 + M2** and rejects **T2 + M1**.
6. If a transition period is needed, use **T1 + M1** within the permitted window, but never allow **T1 + M2** to become valid.
7. Revoke/retire T1 and M1 according to plan and incident response requirements.
8. Monitor 401s from binding mismatches, certificate expiry, handshake failures, and rollout rates.

### Is a parallel overlap window always safe?

**No**, if M1 has been compromised. During an incident, it may be necessary to invalidate M1 and revoke T1 immediately rather than keeping an overlap for “zero downtime”.

During normal rotation, overlap can aid availability if it allows two independent pairs **(T1, M1)** and **(T2, M2)**; **never turn overlap into “any token + any certificate”**.

### Token refresh and binding

If the client has a refresh token, requesting T2 from the refresh token must obey the AS's **grant, client authentication, certificate binding, and refresh-token rotation policies**. Do not assume an old refresh token can arbitrarily change certificate binding; the AS may require new proof/authorization or reject when the refresh token's sender binding does not match.

## 20. Private Key Compromise: mTLS-Bound Tokens Do Not Exempt Incident Response

Suppose an attacker obtains **T1 and M1's private key**. They can establish an mTLS connection proving possession of M1 under conditions where TLS/RS still accept the cert, so binding **no longer stops replay**.

An appropriate playbook:

- Isolate the workload or device suspected of compromise.
- Invalidate certificate/credential M1 per PKI/AS policy.
- Revoke T1 and potentially affected tokens/grants at the AS.
- Invalidate the refresh token family if exposure is indicated per policy.
- Update RS cache/invalidation and check revocation latency.
- Enroll M2 with a **new private key**, not merely reissuing a certificate with the old key.
- Request new tokens via a valid grant and check scope/audience/tenant.
- Investigate requests that used T1 without logging raw tokens or private keys.
- Only restore the client after addressing the root cause of the leak.

**Token binding mitigates token-only leaks.** If the private key is also leaked, comprehensive handling is required.

## 21. How Does Binding with JWT Access Tokens Differ from Opaque Tokens?

**RFC 8705** applies to certificate-bound access tokens regardless of whether the RS sees a self-describing token or not. The difference lies in how the RS obtains binding metadata.

| Aspect | Opaque access token | JWT access token |
|---|---|---|
| Where RS gets `cnf.x5t#S256` | Typically from trusted **introspection** | From the `cnf` claim inside a **signature/profile-verified** JWT |
| Online `active` | AS evaluates via introspection | Offline JWT typically lacks state checks unless supplemented |
| Early revocation | Introspection can observe `active:false` after propagation | Needs deny/state checks/invalidation to revoke before `exp` |
| Issuer/audience/scope checks | Mandatory per policy | Mandatory per policy |
| Comparing TLS peer cert with `cnf` | **Mandatory** for bound-token routes | **Mandatory** for bound-token routes |
| Missing/invalid `cnf` | Deny authorization | Deny authorization |
| Invalid JWT signature | Not an opaque token check | Reject before trusting `cnf` |

An illustrative JWT payload:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "<digest-M1>"
  }
}
```

**Only trust the payload after verifying the signature and mandatory claims.** A valid JWT signature **does not replace comparing the mTLS certificate**, and a valid certificate **does not replace `exp`/`aud`**.

## 22. Comparing mTLS-Bound Tokens with DPoP

**DPoP (RFC 9449)** is another sender constraint mechanism, using signed proofs at the HTTP application layer to prove key possession.

| Criterion | mTLS-bound access token | DPoP-bound access token |
|---|---|---|
| Where proof appears | **TLS handshake/client certificate** | **DPoP proof JWT** in HTTP request per profile |
| Binding information | `cnf.x5t#S256` | `cnf.jkt` (JWK thumbprint) in DPoP profile |
| What client must hold | X.509 certificate + private key | Private key signing DPoP proofs |
| What RS must verify | TLS client cert proof + hash match | DPoP proof signature, method/URI/time/nonce/jti/binding |
| TLS termination impact | Critical: must obtain peer cert from trusted TLS context | Proof is at HTTP layer; still must verify origin, proxy, and URL canonicalization |
| Common fit | Confidential services, service mesh/API gateways with PKI management | Web/native/mobile and environments where client TLS certs are hard to deploy |
| Replay if only token leaks | Mitigated if attacker lacks cert private key | Mitigated if attacker lacks proof private key |
| Replaces authorization? | No | No |

**Do not use `cnf.jkt` to check an mTLS certificate-bound token** if the token profile requires `x5t#S256`. The two mechanisms are not simply a renamed fingerprint algorithm.

Do not automatically treat a DPoP proof as `private_key_jwt` client authentication at the AS. Depending on the grant, the client must also authenticate with its registered method.

## 23. HTTP Errors: Distinguishing Invalid Tokens, Insufficient Permissions, and Dependency Errors

API errors must be classified accurately to prevent clients from retrying or refreshing tokens incorrectly.

| Scenario | Layer | Typically appropriate handling |
|---|---|---|
| Token revoked/expired | RS | **401 `invalid_token`** |
| No client cert on mTLS-required endpoint | TLS ingress/RS | Can **reject the TLS handshake** before an HTTP response |
| Token `cnf=M1` but request presents M2 | RS | **401 `invalid_token`** or token-binding error per profile; deny |
| TLS peer proof unverified | Ingress/RS | Reject, possibly terminate at TLS layer |
| Introspection returns `active:true` but missing mandatory `cnf` | RS | Deny authorization; classify as contract error/invalid token per policy |
| Token has right cert but lacks `orders:write` | RS | **403 `insufficient_scope`** when appropriate |
| Token has right cert/scope but does not own order | RS | 403 or 404 per policy |
| Introspection timeout/5xx and cache miss | RS | Fail closed; possibly **503** |
| Wrong RS introspection credentials, AS returns 401 | RS–AS | Internal connection/authorization error; do not conclude client token expired |
| Client cert expired or untrusted | TLS ingress | Reject per TLS/certificate policy |
| Client uses new cert at AS but not yet registered | AS | `invalid_client` or error matching authentication method |

A response when a verified token is rejected:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token"}
```

**Never include the expected `cnf.x5t#S256`, raw tokens, sensitive certs/subjects, or internal PKI details in error responses.** Use a correlation ID in secure logs to distinguish binding mismatches from expired tokens.

## 24. Handling Difficult Failures: AS, TLS Gateway, Cache, and Multi-Region

### AS introspection fails

```text
RS có positive cache còn hạn chứa cnf M1:
    Có thể dùng theo policy; mỗi request vẫn kiểm tra TLS peer cert.

RS không có cache còn hạn và AS timeout:
    Không cấp quyền.
    Trả lỗi phụ thuộc phù hợp (ví dụ HTTP 503).

AS trả active:false:
    Từ chối, dù cert khớp.

AS trả active:true nhưng thiếu cnf theo hợp đồng:
    Không cấp quyền; không fallback thành bearer thuần.
```

### TLS gateway fails or cannot forward client cert context

**Never replace `peer_certificate=null` with “certificate matched”.** This represents lost sender-constraint proof. The RS must block the request or let the gateway block it.

### Multi-region

If AS region A issues a token bound to M1, yet region B introspection metadata lacks `cnf` due to replication failure, the RS must not allow it simply because “the token is still active”. Ensure consistency of **token state and binding metadata** across the entire AS.

### Multiple APIs

Orders API and Billing API may both accept client cert M1 yet have **different audiences**. Never use Orders API's introspection result to authorize Billing API when the AS scopes metadata by caller.

### TLS session resumption

TLS session resumption can alter how the handshake appears. The system must ensure **the authenticated peer identity is securely bound to the resumed session** per the TLS stack/ingress, rather than reading an empty certificate and skipping binding comparison. Test session tickets, reconnects, HTTP/2 multiplexing, and load balancer failovers in your environment.

## 25. Gateway Architecture: Checking Trust Boundaries by Example

Suppose:

```text
Internet
   |
   v
API Gateway G1 (terminates client mTLS)
   |
   | internal mTLS: G1 <-> Orders API
   v
Orders API backend
   |
   v
Authorization Server introspection
```

**Safe pattern A — gateway enforces:**

- G1 requires a TLS client cert, verifies proof, introspects the token, checks `cnf`, and checks API-level authorization.
- G1 passes a **source-authenticated security context** down to Orders API over a connection only G1 is permitted to establish.
- The backend has no public bypass path via another port.
- When G1 hits an AS timeout or missing binding, the request is blocked.

**Safe pattern B — backend enforces:**

- G1 verifies mTLS and forwards the **verified DER peer cert** via a trusted internal mechanism.
- Orders API backend verifies G1's origin and checks `cnf` using that certificate context.
- If a request hits the backend directly or carries a fake header, the backend must reject it.

**Insecure pattern:**

```text
Backend:
    thumbprint = request.header["X-Client-Cert-SHA256"]
    if thumbprint == introspection.cnf["x5t#S256"]:
        allow()
```

If the header is controlled by the browser/attacker, knowing the **public fingerprint** is enough to impersonate the private key holder. This is a **proof-of-possession bypass**.

## 26. Common Mistakes with mTLS-Bound Tokens

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| “The AS uses mTLS so tokens are bound automatically.” | Client authentication does not automatically enable certificate binding | Verify token issuance policy and `cnf` |
| “`Authorization: Bearer` means the token is unbound.” | The header still uses Bearer; binding is in TLS and `cnf` | RS verifies sender proof |
| “`active:true` is enough.” | Thumbprint has not been compared and permissions haven't been checked | Check cert, aud/scope/exp/ACL |
| “Caller sending PEM in a header is enough.” | A header does not prove private key possession | Read cert from trusted TLS context |
| “Comparing Subject DN equals comparing fingerprint.” | Multiple certs can share a subject | Compare SHA-256 of **full DER cert** |
| “Hashing PEM text gives `x5t#S256`.” | PEM text differs from DER bytes | Decode X.509, hash DER |
| “Can swap cert M1 for M2 and keep using T1.” | Full cert fingerprint has changed | Request a token bound to M2 |
| “If certs share a public key, the binding is the same.” | Hash is over the full certificate | Verify hash of the exact certificate |
| “TLS between gateway and RS proves client M1.” | That may only prove the gateway | Preserve/verify client identity securely |
| “If AS fails, skip `cnf` to keep uptime.” | Turns sender-constrained into plain bearer | Fail closed |
| “Valid cert means the access token doesn't expire.” | Token `exp` is independent of cert expiry | RS checks deadlines |
| “Valid cert means having all scopes.” | Possession is not authorization | RS checks scope, aud, and ACL |
| “Revoking cert automatically invalidates all tokens.” | AS token state/cache are separate | Revoke AT/grant and invalidate cache |
| “mTLS proves the end user is logged in.” | Cert may represent a BFF/service | Check `sub`/session and user permissions |
| “`cnf` from client JSON request is trustworthy.” | Caller can self-declare | Only use metadata from AS/verified JWT |
| “The cert on the introspection connection is the bound client cert.” | That is usually the RS's credential | Get cert from client→RS |
| “One `active:true` cache works for any cert.” | Binding must be verified per request | Compare peer cert against `cnf` on every request |
| “mTLS-bound tokens stop attackers who stole the private key.” | Attacker can prove possession | Incident response and revoke tokens/credentials |

## 27. Designing End-to-End Tests

A test suite must prove **two things at once**:

1. **The AS issues tokens with accurate bindings** to the certificate presented at issuance.
2. **The RS rejects copied tokens** when requests use a different certificate or no certificate, even if the token is `active:true`.

### Test fixture

```yaml
fixture:
  authorization_server: "https://auth.test.example"
  resource_server: "https://api.test.example/orders"
  oauth_client:
    client_id: "orders-bff-test"
    grant_types: ["client_credentials"]
    token_endpoint_auth_method: "tls_client_auth"
  certificates:
    M1: "test-client-cert-1"
    M2: "test-client-cert-2"
  expected_scope: "orders:read"
  expected_audience: "https://api.test.example/orders"
  token_policy:
    certificate_bound_access_tokens: true
    access_token_ttl_seconds: 600
  introspection:
    rs_caller: "orders-rs-test"
    max_cache_ttl_seconds: 30
```

**This is only a descriptive fixture**, not a standard AS syntax. Tests need dedicated test certificates/private keys with appropriate permissions; never use production secrets.

### Test layers

- **Unit:** DER hashing, Base64url, thumbprint comparison, `cnf` schema validation, audience/scope/expiry.
- **Integration AS:** Client presents M1 → AS issues token T1 with `cnf=M1`.
- **Integration RS:** T1+M1 is accepted when authorized; T1+M2 and T1+no cert are rejected.
- **Gateway:** TLS termination, trusted context, header spoofing, direct-backend bypass.
- **Resilience:** AS outage, cache TTL, revocation, failover, cert rotation.
- **Security:** Token replay without private key, stolen key incident, cross-client/tenant/issuer.
- **Performance:** Cost of TLS handshake, introspection, and certificate parsing, without caching wrong authorization decisions.

## 28. 60-Case Test Matrix

| # | Scenario | Expected outcome |
|---:|---|---|
| 1 | AS issues opaque token over mTLS with M1, binding policy on | Introspection of T1 contains `cnf.x5t#S256=hash(DER(M1))` |
| 2 | Client uses T1 + mTLS connection with M1 | RS proceeds to check active/aud/scope/ACL |
| 3 | Client uses T1 + mTLS connection with M2 | RS rejects binding mismatch |
| 4 | Client uses T1 without presenting a client cert | Rejected at TLS/RS |
| 5 | Caller only sends header `X-Client-Cert=M1` | Not treated as PoP |
| 6 | Caller sends public PEM M1 without private key | Fails mTLS handshake |
| 7 | AS receives certificate M2 while client self-declares M1 fingerprint | AS binds to actual TLS cert, ignores declaration |
| 8 | Client uses valid cert M1 but wrong OAuth credentials | AS does not issue token |
| 9 | `tls_client_auth` registered cert identity M1, client uses mismatched cert | AS rejects client authentication |
| 10 | `self_signed_tls_client_auth` with registered cert | AS verifies per dedicated policy |
| 11 | Valid TLS proof but certificate not yet permitted | Rejected per trust policy |
| 12 | Token active but missing `cnf` on bound-only route | RS denies authorization |
| 13 | Token active with wrong-type `cnf.x5t#S256` | RS rejects schema |
| 14 | `cnf.x5t#S256` is not canonical Base64url | RS rejects |
| 15 | `cnf.x5t#S256` decodes to other than 32 bytes | RS rejects |
| 16 | Hash computed from PEM text instead of DER | Test detects incorrect calculation |
| 17 | Hash computed on public key only | Does not match `x5t#S256` |
| 18 | Two certs with same key but different DER | Different thumbprints, not interchangeable |
| 19 | Token `active:false` even though cert M1 matches | RS rejects |
| 20 | Token past `exp` even though cert M1 matches | RS rejects |
| 21 | Token before `nbf` when profile requires it | RS rejects |
| 22 | Token active/bound to M1 but wrong audience | RS rejects |
| 23 | Token active/bound to M1 but missing scope | RS rejects `insufficient_scope` |
| 24 | Token active/bound to M1 but wrong tenant/ACL | RS rejects |
| 25 | Token from issuer B with same client_id as issuer A | RS does not use wrong-issuer metadata |
| 26 | Introspection response returns `active:"true"` | RS rejects |
| 27 | AS timeout, RS cache miss | Fail closed, possibly 503 |
| 28 | AS timeout, valid cache containing `cnf=M1` | RS still compares cert on every request |
| 29 | AS timeout, cache past TTL | Do not use stale data to allow |
| 30 | Positive cache still valid while token is revoked at AS | Measure delay, verify SLO/invalidation |
| 31 | Cache entry lacks `cnf` due to old version | Do not fall back to plain bearer |
| 32 | Cache metadata from RS-A used at RS-B | Do not reuse without appropriate permission/contract |
| 33 | Cache TTL exceeds `exp` | Test fails; RS must not allow past expiry |
| 34 | RS receives M1 via TLS gateway, protected context | Binding verified accurately |
| 35 | Client injects `X-Forwarded-Client-Cert` | Gateway strips/overwrites from trusted TLS context |
| 36 | Backend has direct route bypassing gateway | Route blocked or backend enforces directly |
| 37 | Gateway restarts and loses verified cert context | Deny request |
| 38 | Gateway forwards its own certificate instead of client M1 | Do not confuse peer identity |
| 39 | TLS resumption where client identity is not safely preserved | Reject or restore context accurately |
| 40 | HTTP/2 multiplexing with verified identities | Do not mix up certificates across connections |
| 41 | Client renews cert M1→M2 keeping the same key | T1 does not auto-bind to M2 |
| 42 | Client requests T2 over cert M2 | Introspection of T2 has `cnf=M2` |
| 43 | T2 used with M1 | RS rejects |
| 44 | T1 used with M1 still within valid overlap | Handled per token state/cert policy |
| 45 | Cert M1 compromised, AS revokes T1 | RS rejects after receiving new state |
| 46 | Client certificate expired | TLS/RS handles per certificate validation policy |
| 47 | Private key M1 leaked, attacker has T1 | Assess incident response; binding cannot stop key-holding attacker |
| 48 | New mTLS cert not yet registered at AS | Authentication/issuance rejected per policy |
| 49 | mTLS token binding enabled but regular token endpoint lacks client cert requirement | AS does not issue fake bound tokens |
| 50 | Token is certificate-bound but RS only reads `active:true` | Security test catches bypass |
| 51 | Wrong RS introspection endpoint credentials | Do not equate AS-RS error with expired token |
| 52 | `cnf` has matching thumbprint but principal cannot view order | RS rejects ACL |
| 53 | RFC 7009 revokes T1, RS cache not yet expired | Monitor delay and invalidation |
| 54 | Refresh token requests new AT using cert M2 when policy forbids changing binding | AS does not change binding against policy |
| 55 | BFF logs out session while AT remains in AS | BFF blocks session; separate token lifecycle |
| 56 | Browser sends session cookie to BFF without private key | Browser cannot directly call RS using bound token |
| 57 | RS uses introspection connection's cert to compare `cnf` | Test detects role confusion |
| 58 | AS region B lacks `cnf` due to replication lag | RS does not allow by default |
| 59 | `active:true` result but `cnf` contains legacy SHA-1 `x5t` | Do not substitute SHA-1 for `x5t#S256` |
| 60 | Logs/tracing contain raw access token, certificate private key, or secret | Redaction test fails; fix before release |

**Tests must verify zero side effects:** when a token is inactive, missing a certificate, has a binding mismatch, wrong scope/audience/ACL, or the AS cannot verify, Orders API **must not read/return confidential data or commit operations**.

### Given–When–Then test example

```text
Given:
  AS has issued opaque token T1 bound to certificate M1
  Introspection(T1) returns active:true and cnf.x5t#S256 = hash(DER(M1))
  T1 has scope orders:read and audience Orders API
  Test caller owns certificate M2 but not private key M1

When:
  Caller establishes mTLS to Orders API using M2
  Caller sends Authorization: Bearer T1

Then:
  RS computes thumbprint of actual TLS peer certificate M2
  RS observes thumbprint(M2) != cnf.x5t#S256
  RS rejects request before business handler
  No protected order data is returned
  No raw token or key material is logged
```

## 29. Reference Pseudocode for RS Middleware

The following function expresses the **security contract**, not code to drop directly into a framework:

```text
authorize_mtls_bound_request(request, required_scope, resource):
    bearer = parse_single_bearer_token(request)

    if bearer missing_or_malformed:
        return HTTP_401_OR_INVALID_REQUEST

    tls_context = trusted_ingress.get_verified_client_tls_context(request)

    if tls_context missing or private_key_possession_not_verified:
        return DENY_CERTIFICATE_REQUIRED

    peer_cert_der = tls_context.actual_peer_certificate_der
    if peer_cert_der missing:
        return DENY_CERTIFICATE_REQUIRED

    trusted_as = configured_issuer_for_this_resource()
    info = introspection_cache_get_if_valid(bearer, trusted_as, resource)

    if info missing:
        info = authenticated_introspection(trusted_as, bearer)
        if info unavailable or invalid_schema:
            return SERVICE_UNAVAILABLE_OR_DENY_FAIL_CLOSED

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    bound_thumbprint = parse_base64url_sha256_digest(info.cnf["x5t#S256"])
    if bound_thumbprint invalid:
        return HTTP_401_INVALID_TOKEN

    actual_thumbprint = SHA256(peer_cert_der)
    if not constant_time_equal(actual_thumbprint, bound_thumbprint):
        return HTTP_401_INVALID_TOKEN

    if trusted_exp_exists_and_now_at_or_after_exp(info):
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(info, trusted_as)
    require_expected_audience(info, resource)
    require_required_scope(info, required_scope)
    require_business_acl(info.principal, request.resource)

    return ALLOW
```

**Explanation:** If an API allows both plain bearer and mTLS-bound tokens, there must be a **per-route/resource policy** defining exactly when each type is allowed. Never write `if cnf exists then check, else allow` on a route requiring mTLS-bound tokens: that is a **downgrade vulnerability**.

## 30. Monitoring and Operations

Some key metrics:

| Metric | Meaning |
|---|---|
| `mtls_peer_certificate_missing_total` | Requests missing a client cert per route |
| `mtls_handshake_failure_total` | TLS/cert failures on ingress |
| `mtls_token_binding_mismatch_total` | Token active but certificate fingerprint does not match |
| `mtls_bound_token_missing_cnf_total` | Binding metadata missing or malformed |
| `mtls_bound_token_success_total` | Requests passing binding check, before/after authorization per definition |
| `mtls_certificate_expiring_soon` | Warning for certs approaching expiration |
| `mtls_certificate_rotation_fail_total` | Cutover failures for M1→M2 |
| `oauth_introspection_unknown_total` | AS timeout/5xx/protocol errors |
| `oauth_introspection_cache_hit_ratio` | RS cache hit rate |
| `oauth_revocation_detection_delay` | Latency to detect revocation |
| `oauth_invalid_token_total` | Rejected tokens |
| `oauth_insufficient_scope_total` | Active tokens lacking required scope |
| `oauth_cross_tenant_denial_total` | API denials for cross-tenant privilege attempts |

### Safe logging

```json
{
  "event": "mtls_bound_access_rejected",
  "reason": "certificate_binding_mismatch",
  "issuer": "https://auth.example.com",
  "rs": "orders-api",
  "client_id": "orders-bff",
  "request_id": "req-4b8f",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

**Never log raw access tokens, Authorization headers, private keys, client secrets, or full certificates unless there is an exceptional need.** SHA-256 certificate fingerprints may be logged selectively based on permissions/retention, though they can still correlate events and should not be used as high-cardinality metric labels.

### Revocation and certificate SLOs

- **AS revocation SLO:** AS stops returning `active:true` for revoked tokens.
- **RS enforcement SLO:** RS actually stops authorizing when a token is revoked; affected by caching/replication.
- **Certificate cutover SLO:** BFF/AS/RS instances properly pick up M2 and stop accepting M1 after the approved deadline.
- **Binding enforcement invariant:** No request missing proof or having a mismatched fingerprint receives **ALLOW** on a route requiring mTLS-bound tokens.

## 31. Implementation Checklist for mTLS-Bound Opaque Access Tokens

- [ ] Distinguished **mTLS client authentication** from **certificate-bound access tokens**.
- [ ] AS and client support RFC 8705/corresponding profile; client registration is properly configured.
- [ ] Token endpoint/mTLS alias is trusted, and TLS server certificate is verified.
- [ ] AS obtains the client cert from the TLS handshake/authenticated ingress context, not trusting self-declared headers.
- [ ] AS attaches the **SHA-256 thumbprint of the full DER certificate** to token metadata.
- [ ] Opaque token has `cnf.x5t#S256` binding metadata reliably accessed by the RS via introspection.
- [ ] RS calls the right AS/introspection endpoint using the RS's own credentials/permissions.
- [ ] RS requires TLS client certificate proof on every route needing sender constraints.
- [ ] RS obtains the certificate from **client→RS** or a trusted gateway context, not from RS→AS.
- [ ] Gateway blocks header spoofing and direct-backend bypass.
- [ ] RS validates `cnf.x5t#S256` schema/encoding/length, hashes the DER cert, and compares safely.
- [ ] Routes requiring mTLS-bound tokens do not fall back to plain bearer when `cnf` is missing.
- [ ] `active:false` is always rejected even if the certificate matches.
- [ ] RS checks issuer, tenant, audience, scope, expiry, nbf if present, and ACL.
- [ ] Token `exp`/cert NotAfter/session/refresh token lifetimes are managed separately.
- [ ] Positive introspection cache retains `cnf`, with bounded TTL not exceeding `exp`.
- [ ] RS checks the current certificate **on every request**, not only on cache miss.
- [ ] Do not use stale cache or bypass binding when the AS/gateway fails.
- [ ] Certificate M1→M2 rotation is tested with corresponding token pairs, including same-key reissues.
- [ ] Private key compromise has a playbook to revoke tokens/grants and replace the **private key**.
- [ ] When using JWT access tokens, verify signatures/claims before trusting `cnf`.
- [ ] When using DPoP, distinguish `cnf.jkt` from mTLS `cnf.x5t#S256`.
- [ ] Tests cover TLS resumption, proxy failover, multi-region metadata, and route bypass.
- [ ] Token binding mismatch, missing cert, invalid_token, insufficient_scope, and AS outage are properly classified.
- [ ] Raw tokens, client secrets, private keys, and unnecessary certificate contexts are not leaked in logs/telemetry.
- [ ] End-to-end tests prove a copied token **cannot be used without the private key**.

## 32. Self-Check Questions

**1. The AS authenticates the client with mTLS. Does that guarantee issued access tokens are bound to that certificate?**

No. mTLS client authentication and certificate-bound access tokens are two distinct capabilities. You must enable/verify bound-token issuance policy and check `cnf.x5t#S256` binding metadata.

**2. An opaque access token has `active:true`, and valid scope and audience. Can the RS allow it immediately?**

No, if the endpoint requires an mTLS-bound token. The RS must also verify the actual certificate from the TLS request, compare it with `cnf.x5t#S256`, and then check data/tenant permissions.

**3. What is `x5t#S256` the SHA-256 of?**

It is the **DER encoding of the entire X.509 client certificate**, Base64url-encoded without padding. Not the SHA-256 of PEM text, `client_id`, or only the public key.

**4. T1 is bound to M1. The client renews certificate M2 while keeping the same public key. Can T1 be used with M2?**

Not by default. M2's DER certificate differs from M1's, so the fingerprint differs. The client needs a new token bound to M2 or an explicitly designed AS/RS transition mechanism, without bypassing fingerprint matching.

**5. An attacker has a copy of token T1 and the public PEM file of M1, but not the private key. Is that enough to call the API?**

No, if the RS properly enforces mTLS binding. A public PEM does not prove possession of the private key. An HTTP header containing a PEM self-sent by an attacker is not TLS client authentication.

**6. A gateway terminates TLS and the backend only sees the gateway's cert. Should the backend compare the gateway cert with `cnf`?**

No. The backend needs the verified peer cert of the **client connecting to the gateway** over a trusted internal channel, or the gateway must enforce binding itself. The cert on the gateway→backend path is a different identity.

**7. RFC 7662 returns `active:false`, yet the cert matches. Can the token still be used?**

No. A matching binding does not revive a token that the AS has concluded is inactive.

**8. The RS has cached `active:true` containing `cnf=M1`. A new request uses M2. Can the cache allow it because the token is still active?**

No. Every request must compare the presented certificate against the binding metadata, even on a cache hit.

**9. The AS times out and the RS has no valid introspection cache. Should the token be accepted because the client passed mTLS?**

No. mTLS only proves possession of the certificate; it does not prove the token is active or has the right scope/audience. The RS fails closed.

**10. If an attacker obtains both token T1 and private key M1, does an mTLS-bound token still prevent replay?**

Not sufficiently. The attacker can produce valid proofs; you must isolate the workload, revoke tokens/credentials/grants, replace the private key, and run incident response.

**11. Do mTLS-bound tokens and DPoP tokens use the same `cnf` field?**

No. mTLS certificate binding typically uses `cnf.x5t#S256`. DPoP uses `cnf.jkt` per the DPoP profile. The proofs and verification methods differ.

**12. Does a valid mTLS certificate allow using a Billing API token at the Orders API?**

No. The token must still have the Orders API audience, appropriate scope, and resource permissions. Binding does not expand permissions.

## Key Takeaways

An **mTLS-bound access token** reduces replay risk when an attacker **only obtains the access token string**, by binding the token to an **X.509 client certificate** and requiring the presenter to prove private key possession over TLS. Per **RFC 8705**, the binding is represented by `cnf.x5t#S256 = BASE64URL(SHA256(DER(certificate)))`. With **opaque tokens**, the Resource Server typically receives this metadata via **RFC 7662 introspection** and must compare it against the **client certificate of the actual API connection**, not the gateway/introspection certificate or a self-declared header.

**mTLS client authentication at the AS does not replace token binding at the RS.** On every request, the RS must combine **mTLS proof, binding match, active token state, issuer, audience, scope, expiration, and business authorization**. A valid certificate does not extend an access token or override revocation; caching, certificate rotation, gateway TLS termination, and AS outages all require **fail-closed** designs. When a private key is leaked, binding alone is insufficient against an attacker; token/credential revocation and key replacement must be coordinated.

**References:** [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414); [RFC 7800 — Proof-of-Possession Key Semantics for JWTs](https://www.rfc-editor.org/rfc/rfc7800); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
