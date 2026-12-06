# Client Compatibility

> **Chapter:** Token Binding
> **Lesson:** Client Compatibility
> **Scope:** OAuth 2.0 using opaque access tokens; Authorization Server (AS), Resource Server (RS), and Token Introspection per RFC 7662. This lesson focuses on how different types of OAuth clients can safely interact with sender-constrained tokens using DPoP or mTLS.
> **Objectives:** Evaluate support capabilities of SPA, mobile, CLI, BFF, and backend clients; distinguish DPoP/mTLS, client authentication, and bearer tokens; handle proofs, nonces, certificates, HTTP proxies, refresh tokens, migrations, and compatibility errors without creating security downgrade paths.

## 1. Why does token binding create a client compatibility problem?

In OAuth 2.0, applications typically receive an opaque access token and send it to the RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

The RS queries the AS via introspection, checking `active`, `aud`, `scope`, `exp`, and object permissions. However, if an attacker obtains a valid raw bearer token, they can attempt to replay that token. **Token binding** reduces the usability of copied credentials by requiring the presenter to prove **possession of a key/certificate to which the token is bound**.

A client that supports sender-constrained tokens must do more than rename an HTTP header:

- Generate or have access to an appropriate private key/certificate.
- Obtain an access token bound by the AS to the right public key/cert.
- Generate a signed proof for each request if using DPoP, or establish TLS client authentication if using mTLS.
- Keep the key/cert stable across the lifetime of the token, refresh token, and session.
- Handle nonces, proof replay, redirects, proxies, browser CORS, and certificate rotation.
- Ensure the server enforces binding for **every request using a bound token**.

**Client compatibility is only achieved when the AS issues the right token, the client presents the right proof, and the RS verifies the right proof.** An SDK claiming DPoP support while the RS skips binding verification still fails the security objective.

## 2. Four concepts that must not be confused

| Concept | Meaning | Consequence when credential is exposed |
| --- | --- | --- |
| **Bearer token** | Anyone holding a valid token can present it to request access | A copy can be replayed while the token remains valid |
| **Opaque token** | A string that does not self-publish claims for the RS to read; usually queried at the AS to verify | Can be bearer **or** sender-constrained |
| **Sender-constrained token** | A token bound to a key/certificate of which the presenter must prove possession | A mere copy of the token string is usually insufficient |
| **Client authentication** | Proving the OAuth client's identity to the AS when required | Does not on its own prove the presenter of each access token at the RS |

Example:

```text
Opaque bearer T:
  AS lưu HMAC(T) -> active, audience=Orders, scope=orders:read.
  RS chỉ yêu cầu Bearer T và kiểm metadata.

Opaque DPoP-bound T:
  AS lưu HMAC(T) -> active, audience=Orders, cnf.jkt=thumbprint(K).
  RS yêu cầu T + DPoP proof ký bằng K; kiểm proof cùng metadata.

Opaque mTLS-bound T:
  AS lưu HMAC(T) -> active, cnf.x5t#S256=thumbprint(CertA).
  RS yêu cầu T + chứng cứ client đang dùng CertA trên kết nối tin cậy.
```

JWT access tokens can likewise be bearer or sender-constrained. **Token format (opaque/JWT) and sender proof mechanism are two independent axes.**

## 3. Standards and terminology to cross-reference

Key standards:

- [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html) describes components, grants, access tokens, and client authentication.
- [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) describes Bearer tokens in HTTP.
- [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) allows the RS to obtain opaque token status/metadata via introspection.
- [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html) describes OAuth mTLS client authentication and certificate-bound access tokens.
- [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html) describes DPoP, proof JWTs, `cnf.jkt`, `ath`, `jti`, and nonces.
- [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) compiles modern OAuth 2.0 security best current practices.
- [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) helps specify the protected resource/audience.

**Note on terminology:** there exists a historical **TLS Token Binding** family of RFCs (such as RFC 8471–8473). That is a distinct specific protocol; a browser or TLS stack supporting a feature named Token Binding **does not mean** the client supports DPoP or OAuth mTLS-bound tokens. This lesson uses token binding in the broader sense of **sender constraints in OAuth**.

## 4. Three boundaries that must be compatible together

```mermaid
flowchart LR
    C[Client có khóa K] -->|Token request + DPoP proof| AS[Authorization Server]
    AS -->|Opaque T bound to K| C
    C -->|T + proof cho resource request| G[Gateway]
    G --> RS[Orders Resource Server]
    RS -->|Introspection opaque T| AS
    AS -->|active, aud, scope, cnf.jkt| RS
    RS --> V{Verify proof + token + quyền}
    V -->|Pass| OK[Cho phép]
    V -->|Fail| NO[Từ chối]
```

Three boundaries:

1. **Client–AS:** Does the token endpoint accept the appropriate proof/mTLS certificate, and does the AS issue tokens bound to the right key?
2. **Client–RS:** Does the client SDK send the token along with the required proof or mTLS connection?
3. **RS–AS:** Does introspection provide confirmation metadata that the RS trusts and interprets correctly?

**Enabling only one side is not enough.** If the AS issues `cnf.jkt` while the RS does not verify it, binding is ignored. If the RS requires DPoP while the client does not know how to sign proofs, requests fail. TLS termination can prevent the RS from observing the real client certificate.

## 5. Compatibility matrix by client type

| Client type | DPoP | mTLS-bound token | Practical issues |
| --- | --- | --- | --- |
| **SPA in browser** | Feasible with Web Crypto + JOSE | Usually inconvenient for managing client certificates | XSS, CORS, nonce, and key persistence |
| **Mobile native** | Feasible via keystore/keychain | Possible, depending on platform/SDK | Key lost when changing devices, app sessions |
| **Desktop/CLI** | Feasible if managing keys per profile | Feasible on managed devices | File permissions, OS credential store, proxy |
| **Backend/BFF** | Feasible, easy to control SDK/key | Feasible with client TLS stack | Sessions, multi-replica, and certificate rotation |
| **Microservice/daemon** | Feasible | Often advantageous when PKI/workload identity exists | Service mesh, cert forwarding, and key rotation |
| **Partner API** | Depends on SDK and JOSE algorithms | Depends on cross-organization PKI/trust | Registration, onboarding, and contracts |
| **Legacy SDK/device** | May lack up-to-date libraries | May be unable to manage mTLS client certs | Migration or restricting legacy permissions |

Do not claim DPoP/mTLS is “best” for every client type. **Compatibility depends on crypto capabilities, runtime environment, how the network transmits requests, and AS/RS policies.**

A **public** client—even if running on mobile or desktop—cannot be considered confidential merely because it holds a DPoP signing key. DPoP does not replace `client_secret`, `private_key_jwt`, or PKCE where those mechanisms are still required.

## 6. Browser SPA: DPoP and Web Crypto

An SPA can use the **Web Crypto API** to generate an asymmetric key pair and sign DPoP proofs when the browser/SDK supports the AS's algorithms.

Requirements:

- Generate the private/public key using secure cryptographic APIs.
- Do not place raw private keys into the source bundle, local logs, or API responses.
- The public JWK in the proof must not contain the private portion.
- Sign proofs containing `htm`, `htu`, `iat`, `jti`, and `ath` when using an access token.
- Manage nonces per AS/RS; do not share a single nonce across them.
- Choose the right `Authorization: DPoP` scheme for DPoP tokens.
- Protect sessions and refresh tokens according to the browser OAuth model.

A `CryptoKey` with `extractable=false` helps prevent exporting the raw key via supported APIs. **However, it does not prevent XSS running in the same origin from calling the proof-signing function or sending requests on the user's behalf.** CSP, dependency hygiene, output encoding, Trusted Types where appropriate, and protection of sensitive APIs are required.

### Key persistence is an architectural decision

If the key is regenerated on every reload, an opaque token T bound to key K1 will be rejected when the client signs with K2. The lifetime must be explicitly designed: per tab, per browser session, per login, or per device? If the key is gone, a new token must be obtained via a valid grant or re-authorization—**never disable binding verification**.

## 7. Browser SPA: CORS and the nonce header

DPoP uses the `DPoP` HTTP header and typically also `Authorization` at the RS. Across origins, browsers may send a **CORS preflight**.

Example preflight response from the Orders API:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, DPoP, Content-Type
Vary: Origin
```

If the AS/RS issues a nonce challenge, JavaScript needs to read the `DPoP-Nonce` header:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <nonce-generated-by-RS>
Access-Control-Allow-Origin: https://shop.example.com
Access-Control-Expose-Headers: DPoP-Nonce, WWW-Authenticate
Cache-Control: no-store
Vary: Origin
```

These headers are illustrative only and must align with the origin allowlist, credentials/cookie policy, and how the server responds to `OPTIONS`. **Do not open CORS indiscriminately to fix proof errors.** CORS is not proof of client authentication.

Two common errors:

1. `DPoP` is missing from `Access-Control-Allow-Headers` → the browser blocks the request before the RS checks the proof.
2. `DPoP-Nonce` is not exposed → the browser cannot read the server-returned nonce, causing SDK retries to fail.

## 8. BFF: letting the backend perform DPoP/mTLS on behalf of the browser

A **Backend for Frontend** can hold access/refresh tokens and keys/certs on the server side; the browser only uses a protected session cookie.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF
    participant S as Token + Key Store
    participant RS as Orders API
    participant AS as Authorization Server
    B->>F: GET /my/orders + session cookie
    F->>S: Lấy token T và key K của phiên
    F->>RS: Authorization: DPoP T + proof ký bằng K
    RS->>AS: Introspect opaque T
    AS-->>RS: active=true, cnf.jkt, aud, scope
    RS->>RS: Verify binding, expiry, owner/tenant
    RS-->>F: Orders response
    F-->>B: Dữ liệu theo session
```

Compatibility benefit: the browser does not need its own DPoP SDK if all requests are proxied by the BFF. The backend can use a secret manager/KMS or centrally managed mTLS certificates.

Trade-offs:

- The BFF becomes the component authorized to sign proofs and use bearer credentials; its runtime must be protected.
- The browser session cookie needs `HttpOnly`, `Secure`, `SameSite`, and appropriate CSRF defenses.
- When the BFF has multiple replicas, key references and session tokens must be managed consistently.
- A token T bound to K1 cannot be signed by a replica using K2 and still be accepted by the RS.
- Refresh token rotation requires locking/single-flight and atomic updates of both token and key reference.

If the browser calls APIs outside the BFF directly, the browser must present proofs itself; do not assume the BFF can sign on behalf of a request that does not pass through it.

## 9. Mobile native: OS keystore, app restore, and device changes

Android/iOS apps can use the OS keystore/keychain or hardware-backed key protection when suitable APIs and algorithms are available.

Checks:

- Does the key persist across app restarts/updates?
- Can the app sign with a DPoP algorithm accepted by the AS?
- Is the token still usable after the user restores a backup to a new device?
- Is the key invalidated when screen lock/biometrics change?
- If the key is non-exportable, must switching devices use a new authorization?
- Can a refresh token bound to an old key be presented incorrectly after losing the key?
- Could root/jailbreak allow an attacker to control the runtime and sign proofs?

**Do not transfer binding to a new key just because `client_id` and `sub` are unchanged.** Binding identifies the key/certificate, not merely the application or user ID.

DPoP does not replace the **authorization code + PKCE** flow when a public mobile client needs to protect the authorization code. Those are two different layers of protection.

## 10. Desktop/CLI: multiple profiles and parallel processes

A CLI can run under a regular user account with multiple profiles and multiple processes.

Example:

```text
Profile work:
  issuer = https://auth.example.com
  token T-work bound to key K-work

Profile personal:
  issuer = https://auth.example.org
  token T-personal bound to key K-personal
```

A proper SDK must:

- Store keys/tokens by **issuer + profile + registration**.
- Not reuse an old proof JWT across two requests.
- Give each request its own `jti`; manage nonces per receiver.
- Not write raw keys to world-readable files or unprotected backups.
- Not print tokens/proofs in verbose/error debug mode.
- When switching profiles, not send a token bound to K-work with K-personal.
- When clearing credentials, know which tokens/grants to revoke per policy.

mTLS can be used if the TLS client library loads the appropriate cert/private key, but OS-specific proxies or trust stores can create significant differences. Test on real platforms rather than running only a single Linux build in CI.

## 11. Service-to-service: DPoP or mTLS?

Backends and daemons are better able to safeguard keys/certs than public clients, yet the choice also depends on network architecture.

**DPoP:**

- Proofs are signed at the HTTP layer, with `htm`/`htu` and `ath`.
- Gateways must forward the `DPoP` header and preserve the proper canonical URI.
- Supported in languages with suitable JOSE/crypto libraries.
- Requires managing proof replay, nonces, and clock skew.

**mTLS:**

- The client proves possession of the private key during the TLS handshake.
- Requires certificate provisioning/renewal, trust chains, and the right client TLS stack.
- The RS must have trusted evidence of the **real client's peer certificate**.
- Service meshes/gateways can help, but can also swap certs across hops.

Environments that already have workload PKI and controlled TLS paths can use mTLS effectively. Environments with diverse SDKs/complex HTTP gateways may find DPoP a better fit. Do not decide merely because “HTTPS is already enabled”.

## 12. DPoP and mTLS: what changes on the client?

| Characteristic | DPoP (RFC 9449) | mTLS certificate-bound (RFC 8705) |
| --- | --- | --- |
| Proof | Signed JWT proof in HTTP | Private key possession in TLS handshake |
| What client must integrate | JOSE/JWS, nonce, request hook | TLS client cert/key and certificate lifecycle |
| Access token at RS | `Authorization: DPoP <T>` | Typically `Authorization: Bearer <T>` **with mTLS binding** |
| Confirmation metadata | `cnf.jkt` | `cnf.x5t#S256` |
| What RS must verify | Signature, URI/method, `ath`, proof freshness, key binding | Peer client cert and thumbprint binding |
| Browser SPA | Easier to integrate if Web Crypto/CORS are configured properly | Difficult to control client certificates in standard browsers |
| Gateway risk | Header rewrite, `htu` mismatch | TLS termination, client cert propagation |
| Key/certificate rotation | Token bound to old key does not auto-migrate | Token bound to old cert does not auto-migrate |
| Can separate client authentication be used? | **Yes**, DPoP does not automatically replace confidential client auth | **Yes**, mTLS can be used for client auth and/or binding access tokens |

**Important pitfall:** An mTLS-bound token can still use the HTTP Bearer scheme. That does **not** allow the RS to skip checking the certificate. Conversely, a DPoP-bound token uses the `DPoP` scheme and must not be silently turned into bearer when an SDK does not understand proofs.

## 13. Support capabilities at the Authorization Server

Before writing a client, check:

1. Does the AS issue DPoP-bound access tokens?
2. Which JWS signing algorithms does the AS accept?
3. Does the AS require server-provided nonces?
4. Does the AS return `token_type=DPoP` when issuing DPoP-bound tokens?
5. Does the AS support mTLS client authentication and/or certificate-bound tokens?
6. Does client registration enforce a sender-constraint method for specific grants?
7. How are refresh tokens bound?
8. Does the AS expose `cnf` metadata via introspection to the right RS?
9. Does the AS support the necessary resource/audience/scope?
10. If a client requests DPoP but the request lacks a proof, does the AS reject or silently issue a bearer token? This rule must be explicit and must not allow unauthorized downgrades.

### DPoP discovery metadata

RFC 9449 defines the AS metadata field `dpop_signing_alg_values_supported`. Illustrative example:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth/token",
  "dpop_signing_alg_values_supported": ["ES256", "PS256"]
}
```

Do not assume every AS supports these two algorithms; this is an example. The client must use an algorithm **supported by both the AS and the crypto runtime**, never `alg=none` or automatically falling back to weak algorithms.

**Advertised capability metadata does not replace registration policy.** An AS supporting DPoP in general does not mean every client/RS is allowed to choose between bound and bearer tokens at will.

## 14. Client registration: separating client auth and sender constraint

Example policy logic:

```text
storefront-spa:
  client type = public
  grant = authorization_code
  PKCE = required
  access token = DPoP required

orders-bff:
  client type = confidential
  client authentication = private_key_jwt
  access token = DPoP required

payment-worker:
  client type = confidential
  client authentication = mTLS
  access token = mTLS certificate-bound required

legacy-reporting-client:
  temporary bearer under approved scope/audience/TTL
  migration deadline = configured
```

This is not standard registration syntax for every AS. Distinguish:

- **Client auth:** the client proves its identity to the AS per registration.
- **Sender constraint:** proving the party presenting the access token to the RS possesses the key/cert.
- **PKCE:** protects the authorization code exchange.
- **Audience/scope:** specifies the resource authorized to receive the token and permitted actions.

A confidential client may use `private_key_jwt` to authenticate to the token endpoint and **a different DPoP key** to bind the access token. Do not share the same private key for both purposes by default without clear policy, key management, and threat model.

## 15. DPoP token request

To request a DPoP-bound access token, the client creates a **signed DPoP proof JWT** for the token endpoint and sends it in the `DPoP` header:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-DPoP-proof-JWT>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

The payload before signing might look like:

```json
{
  "jti": "unique-proof-identifier",
  "htm": "POST",
  "htu": "https://auth.example.com/oauth/token",
  "iat": 1893492000
}
```

The JOSE protected header must include fields per RFC 9449, for example:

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

**These are illustrative components, not a complete proof JWT.** The client must sign and serialize properly using a JOSE library. The public JWK **must not contain private key material**.

The AS must also authenticate the client when required by the grant, verify authorization to issue the scope/resource, and store the public key thumbprint bound to the token. **A DPoP proof does not grant permissions to the client on its own.**

## 16. Token response and `token_type`: the Bearer-only SDK trap

When the AS issues a DPoP-bound token:

```json
{
  "access_token": "<opaque-DPoP-bound-token>",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders:read"
}
```

The client must recognize `token_type=DPoP` and send resource requests in the form:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-DPoP-bound-token>
DPoP: <fresh-signed-proof-JWT>
```

An older SDK might always use:

```javascript
headers: {
  Authorization: "Bearer " + accessToken
}
```

For a DPoP token, this behavior is a **protocol error**. Do not work around it on the RS by letting DPoP tokens pass through a Bearer fallback path; upgrade the SDK or use an OAuth client library with proper DPoP support.

**Do not guess the token type from length, prefix, or characters of an opaque token.** The AS issues the token type, while the RS gets policy/binding metadata from a trusted source.

## 17. DPoP proof for resource requests and `ath`

A proof for a resource request must satisfy independent conditions:

```json
{
  "jti": "new-id-for-this-request",
  "htm": "GET",
  "htu": "https://api.example.com/orders/123",
  "iat": 1893492060,
  "ath": "<base64url-sha256-of-raw-opaque-access-token>",
  "nonce": "<RS-issued-nonce-if-required>"
}
```

The RS verifies:

1. The JWT/JWS signature is valid and the headers `typ`, `alg`, and `jwk` are appropriate.
2. `htm` matches the method and `htu` matches the public target URI per RFC 9449.
3. `iat` and nonce are sufficiently fresh per policy.
4. `jti` is uniquely generated for the proof and protected against replay per server-supported mechanisms.
5. `ath` equals the SHA-256 of the presented **raw access token T**, Base64URL without padding.
6. The proof's public-key thumbprint matches `cnf.jkt` bound to the token.
7. The opaque token is active, issuer/audience/scope/expiry are valid, and business permissions are sufficient.

A valid proof **does not mean the token is valid**, and an active token **does not mean the proof is valid**. Both sets of conditions must hold simultaneously.

## 18. Opaque token introspection: AS–RS must agree on binding metadata

For an opaque DPoP-bound token T, an illustrative response:

```json
{
  "active": true,
  "client_id": "storefront-bff",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900,
  "cnf": {
    "jkt": "<JWK-SHA-256-thumbprint>"
  }
}
```

For an mTLS-bound token:

```json
{
  "active": true,
  "client_id": "payment-worker",
  "scope": "payments:create",
  "aud": ["https://api.example.com/payments"],
  "exp": 1893492900,
  "cnf": {
    "x5t#S256": "<SHA-256-certificate-thumbprint>"
  }
}
```

`cnf.jkt` and `cnf.x5t#S256` are metadata from token binding profiles; **not every RFC 7662 response is required to contain them**.

If the RS requires binding while the AS omits the needed metadata or returns the wrong type:

- **Do not** treat the token as bearer.
- **Do not** trust `cnf` sent by the HTTP client itself.
- Classify it as an AS–RS contract error or reject the token per policy.
- Log the audit/mismatch safely without logging the raw token.

Beyond binding, the RS must still verify audience, scope, timestamps, sender proof, and owner/tenant/ACL permissions. `active:true` is necessary but not sufficient.

## 19. mTLS-bound tokens: verify the peer certificate from the right source

An mTLS-bound access token is typically used at the RS like this:

```http
POST /payments HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-mTLS-bound-token>
Content-Type: application/json

{"order_id":"order-123"}
```

Proof that the client possesses the private key resides in the **TLS handshake**, not the JSON body.

The RS needs to:

1. Have an mTLS connection that authenticated the client cert, or a gateway with proper trust delegation.
2. Obtain the certificate identity/thumbprint from a source **that cannot be forged by the HTTP client**.
3. Introspect the token or read trusted binding metadata.
4. Compare the certificate thumbprint with `cnf.x5t#S256`.
5. Check token active status, audience, scope, expiry, and business permissions.

**Do not assume a client being able to call HTTPS proves mTLS**. Standard HTTPS only authenticates the server to the client, not client authentication.

### Two distinct features

RFC 8705 describes both **OAuth client authentication with mTLS** and **certificate-bound access tokens**. One feature can be used without the other depending on the AS. Do not infer that an access token is bound simply because the client used mTLS at the token endpoint.

## 20. TLS termination, gateways, and service meshes

A common topology:

```mermaid
flowchart LR
    C[Client có cert A] -->|mTLS cert A| G[Ingress Gateway]
    G -->|mTLS cert B| RS[Resource Server]
    RS -->|Introspect| AS[Authorization Server]
```

The RS only sees the gateway's peer cert B if TLS is terminated and re-established at the gateway. The token may be bound to cert A, so the RS **cannot simply compare against B** to confirm the client holds A.

Valid designs can be:

- **TLS passthrough** so the RS authenticates the client cert directly.
- **Gateway verifies binding** using cert A and token metadata, then passes the decision/principal over an authenticated internal channel.
- **Trusted proxy delegation** with a clear contract: the RS only trusts certificate metadata provided by a trusted proxy over a protected network path.

Do not trust `X-Client-Cert` or `X-Forwarded-Client-Cert` headers that an Internet client can set directly. The gateway must strip/overwrite untrusted input headers.

**Service mesh mTLS between pods is not automatically end-to-end proof that the Internet client used cert A.** This is a combined compatibility and security bug that is easily overlooked when a system “has mTLS enabled” yet still allows copied tokens to be used.

## 21. DPoP `htu` across reverse proxies and redirects

A DPoP proof is bound to the request's method and target URI:

```text
Client ký:
  GET https://api.example.com/orders/123

Backend nhìn thấy sau rewrite:
  GET http://orders-svc.default.svc:8080/orders/123
```

If the backend only compares `htu` against the internal URI, legitimate requests fail. However, **skipping the `htu` check to improve compatibility is a security downgrade**.

Solutions:

- Configure the public-facing target URI properly per RFC 9449.
- Trust an explicit list of proxies; strip/overwrite client-sent `Forwarded`/`X-Forwarded-*`.
- Compute the URI canonically rather than comparing prefixes/substrings.
- With path rewriting, use metadata provided by an authenticated gateway.
- On redirects to a different host, do not automatically forward the access token/proof.
- Each new request needs a new proof for the right method/URI.

RFC 9449 `htu` excludes query and fragment per processing rules. Thus DPoP does not replace query/body validation, CSRF controls, or business idempotency.

## 22. Nonce challenges: clients must handle AS and RS separately

The AS may require a nonce at the token endpoint:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: <AS-nonce>

{"error":"use_dpop_nonce"}
```

The RS may require a nonce for a protected resource:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <RS-nonce>
```

The client needs to:

1. Know whether the response came from the **AS or which RS**.
2. Store nonces per issuer/receiver instead of overwriting a single global variable.
3. Create a **new proof JWT** with the newly received nonce and a new `jti`.
4. Retry the request with bounded attempts.
5. Not reuse an old proof JWT or edit its payload without re-signing.
6. Not switch to `Authorization: Bearer` when encountering a nonce challenge.

**A server-issued DPoP nonce may be used multiple times within a window** per RFC 9449. A new `jti` identifies each proof, helping detect replayed proofs according to the server's replay-detection capability.

Multi-tab/multi-replica clients must prevent late-arriving nonce responses from overwriting newer values. In practice, nonce versions, queues, or per-receiver retry logic may be needed.

## 23. HTTP retries differ from refresh-token rotation retries

Some SDKs have retry middleware that treats every `401` or timeout as retryable. This is especially dangerous with OAuth.

| Situation | Can retry? | Conditions |
| --- | --- | --- |
| Explicit `use_dpop_nonce` from AS/RS | Usually yes per protocol | **New** proof, right nonce, bounded retries |
| `GET` challenged before processing | Usually yes | Right signature/method/URI |
| `POST /orders` or `POST /payments` | Must be cautious | Business idempotency, avoid executing the action twice |
| Refresh token R1 consumed by AS and response lost | **Do not blindly retry R1** | Can trigger reuse detection |
| Auth code already consumed but response lost | Do not auto-replay code | Respect single-use code |
| RS introspection outage | Do not “retry as bearer” | Fail closed or use unexpired cache per policy |

A server-issued nonce challenge can be handled by signing a new proof. A timeout with an **unknown** outcome is a different problem: you cannot know whether the AS already committed refresh rotation or whether the payment request succeeded.

**DPoP `jti` is not an idempotency key.** Two different proofs can still represent the exact same payment. Business idempotency must be implemented separately using transactions/unique constraints.

## 24. Key/certificate lifecycle across client upgrades or restarts

An access token T bound to key K1:

```text
T:
  cnf.jkt = thumbprint(public K1)

Client restart và tạo key K2.
Client dùng T + proof từ K2.
RS kiểm thumbprint(K2) != cnf.jkt(T).
=> Từ chối (đúng).
```

When designing for compatibility, define:

- Does the key live per session, grant, OAuth client installation, or workload?
- After an app restart, is the key still retrievable?
- Is the private key exportable; could backups expose the key?
- If the key is lost, can the client reauthorize to obtain a token bound to a new key?
- If the refresh token is also bound to the old key, how will a refresh request from the new key be handled?
- When key compromise is suspected, are the entire family/grant revoked and a new key provisioned?

With mTLS, a token bound to certificate thumbprint A likewise **does not automatically transfer** to certificate B after renewal. The client must request a new token per policy and coordinate certificate rollover within an appropriate window.

Do not fix a key mismatch by **disabling binding on the RS**.

## 25. Refresh token rotation and sender constraints

A refresh token is a separate credential for the client to request a new access token at the AS, not a token presented to the RS.

Per [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), public clients issued refresh tokens need appropriate anti-replay mechanisms, such as **refresh token rotation** or **sender-constrained refresh tokens**.

| Mechanism | Benefit | Compatibility issues |
| --- | --- | --- |
| Refresh token rotation | R1 used once to obtain R2; detects reuse of R1 | Client must store R2 atomically, avoiding 2 requests with the same R1 |
| DPoP-bound refresh token | AS verifies the presenter's key on refresh | Key must remain available, new proof for the token endpoint |
| mTLS-bound refresh token when supported by AS | Credential bound to TLS cert/identity | Certificate renewal and client TLS stack |
| Rotation + sender binding | Two layers of protection | Increased key/session/version management |

**A bound access token does not automatically mean the refresh token is bound to the same key**; both policies must be explicitly published by the AS.

If a BFF has multiple replicas, locking/single-flight is required **before** sending R1 to the AS. Updating the database with CAS after two replicas have already used R1 will not prevent the AS from detecting token reuse.

When a client loses its key and the refresh token is bound to the old key, it must not automatically switch the request to Bearer or omit the proof to “recover the session”; a new authorization flow per policy is required.

## 26. Client SDKs should use a typed credential structure

An SDK that only stores `accessToken: string` easily ends up hardcoding bearer. Retain sufficient metadata per contract:

```javascript
const credential = {
  accessToken: "<opaque-access-token>",
  tokenType: "DPoP",
  issuer: "https://auth.example.com",
  audience: "https://api.example.com/orders",
  expiresAt: 1893492900,
  keyReference: "orders-client-key-7"
};
```

`keyReference` is an internal ID, not the private key. This is an **application model**, not a required JSON structure from the OAuth token endpoint.

Pseudocode for sending a request:

```javascript
async function authorizedFetch(request, credential, deps) {
  const target = deps.resolveTrustedResourceTarget(request);

  if (credential.tokenType === "DPoP") {
    const proof = await deps.signFreshDpopProof({
      keyReference: credential.keyReference,
      method: request.method,
      url: target,
      accessToken: credential.accessToken,
      nonce: await deps.nonceForReceiver(target)
    });

    return deps.sendHttp(request, {
      Authorization: "DPoP " + credential.accessToken,
      DPoP: proof
    });
  }

  if (credential.tokenType === "Bearer") {
    // mTLS-bound tokens vẫn có thể dùng scheme Bearer:
    // policy phải kiểm sender constraint RIÊNG trước khi gửi.
    const senderPolicy = deps.senderConstraintForResource(target);

    if (senderPolicy === "dpop") {
      throw new Error("DPoP-bound credential required");
    }

    if (senderPolicy === "mtls") {
      await deps.ensureTrustedMtlsClientCertificate(request, credential);
    }

    return deps.sendHttp(request, {
      Authorization: "Bearer " + credential.accessToken
    });
  }

  throw new Error("Unsupported token type");
}
```

**This is pseudocode**, not a production SDK. A real application also needs to hold certificate/key references for mTLS, ensure the HTTP/TLS library is configured before sending requests, validate issuer/audience/endpoint, handle redirects, nonces, timeouts, and log redaction. Do not treat `ensureTrustedMtlsClientCertificate` as a mere boolean; it must guarantee the TLS stack actually uses the registered certificate.

## 27. Pseudocode for creating a DPoP proof: checks the SDK must perform

Example separating proof logic from the HTTP client:

```javascript
async function createDpopProof({
  method,
  targetUrl,
  accessToken,
  nonce,
  keyHandle,
  joseAdapter
}) {
  const payload = {
    jti: joseAdapter.newUniqueId(),
    htm: method.toUpperCase(),
    htu: joseAdapter.canonicalHtu(targetUrl),
    iat: joseAdapter.nowSeconds()
  };

  if (nonce !== undefined) payload.nonce = nonce;

  // Với proof của resource request, ath ràng buộc raw access token.
  // Với token endpoint proof chưa có access token, thường bỏ ath.
  if (accessToken !== undefined) {
    payload.ath = await joseAdapter.base64urlSha256Utf8(accessToken);
  }

  const publicJwk = await joseAdapter.publicJwkForKey(keyHandle);

  return joseAdapter.signCompactJws(payload, {
    keyHandle,
    protectedHeader: {
      typ: "dpop+jwt",
      alg: "ES256",
      jwk: publicJwk
    }
  });
}
```

`joseAdapter` is a hypothetical component, **not a specific library**. The chosen JOSE library must implement correctly:

- Asymmetric algorithms accepted by the AS; never use `none`.
- `typ=dpop+jwt` and a public JWK without private material.
- `htm` matching the method; `htu` canonicalized per RFC 9449.
- `iat` and a unique `jti` per proof; receiver-specific nonce if required.
- `ath` as the SHA-256 hash of the exact raw access token string presented at the RS, Base64URL without padding.
- Valid signature, and proofs are not reused.
- Redirects and untrusted URLs do not cause the client to sign/leak tokens to another host.

A JWT that is successfully **decoded** is not yet a proof that has been successfully **verified**. Do not use an unverified payload to authorize requests at the RS.

## 28. Error handling without downgrading security

| Symptom | Possible cause | Proper resolution |
| --- | --- | --- |
| AS rejects proof algorithm | Client uses an unsupported algorithm | Read metadata/registration, upgrade JOSE |
| AS requires nonce | Proof lacks nonce or nonce is stale | Handle `use_dpop_nonce`, sign a new proof |
| RS only sees Bearer for a DPoP token | SDK hardcodes scheme | Fix the client, do not open a bearer fallback |
| RS does not receive `DPoP` header | CORS/proxy strips header | Configure header forwarding, do not skip verification |
| Incorrect `ath` | Wrong token/encoding hashed | Hash the exact raw access token bytes |
| Wrong `htu` | Proxy rewrites URL or SDK signs a different URL | Use trusted canonical URL, do not skip check |
| `jti` already seen | Proof reuse/SDK bug/replay | Generate a new proof, enforce anti-replay |
| `cnf.jkt` differs from proof key | Key rotated while token is old | Issue a new token bound to the appropriate key |
| mTLS thumbprint mismatch | Cert renewal/TLS termination | Use right cert/rotate token, fix trust path |
| Introspection missing `cnf` | AS–RS contract mismatch | Fail closed, fix integration |
| Introspection timeout | No trusted metadata available | Do not bypass; infrastructure error or valid cache |
| Refresh `invalid_grant` after deploy | Race/response lost/replay | Do not blindly retry R1; handle token family |
| Browser CORS fails on nonce | Header not exposed | Fix CORS, do not drop nonce |
| Request has valid proof but lacks scope | Token lacks permissions | `403 insufficient_scope` if appropriate |

**Do not use every binding error as an opportunity to request a fallback Bearer token.** If a resource requires a sender-constrained token, failing fast with a clear error is safer than “temporarily letting it through” and forgetting to turn off compatibility mode.

## 29. Mixed migration: legacy bearer clients and new DPoP/mTLS clients

A rollout may need to support multiple client classes for a period. However, **you must not accept a DPoP token as Bearer merely because the same API still has a legacy mode**.

| Token/client | Request to RS | Expected result |
| --- | --- | --- |
| Bearer token issued by AS for legacy resource | Bearer + valid audience/scope | Accept **only if policy still permits bearer** |
| DPoP-bound token | Proof signed with right key/nonce/`ath` | Continue authorization checks |
| DPoP-bound token | Bearer, no proof | **Deny** |
| mTLS-bound token | Bearer + client cert with matching thumbprint | Continue authorization checks |
| mTLS-bound token | Bearer without matching cert | **Deny** |
| Token missing binding metadata | Resource requires binding | **Deny/fail closed** |
| Legacy bearer token | Bound-only API | **Deny or issue new token per policy** |

Migration measures:

- **Separate registration/client policies** so clients cannot choose to bypass on their own.
- Restrict audience, scope, and TTL of legacy tokens within an approved window.
- Enforce sender constraints early on sensitive APIs.
- Set an end-of-life date for legacy support, with telemetry and SDK testing tools for partners.
- When a client is incompatible, require an upgrade or architectural change (such as a BFF) rather than reducing security on bound tokens.
- Avoid storing binding flags in a cache that does not distinguish issuer/audience; the RS must use metadata from a trusted source.

A token issued with valid binding must always be treated as bound on **every token-receiving path**.

## 30. Phased compatibility rollout process

### Phase 1 — Inventory

- List client IDs, public/confidential client types, grants, SDKs, and versions.
- Document browser, mobile, CLI, BFF, server, batch, and partner environments.
- Audit where access/refresh tokens are currently used and how long they live.
- Identify audiences, scopes, sensitive APIs, and traffic paths through proxies/meshes.

### Phase 2 — AS and RS capabilities

- AS supports binding issuance, token types, introspection `cnf`, and key/cert policies.
- RS verifies proofs/certs strictly per binding, not only `active:true`.
- Test nonces, replay, time skew, and proxy URI/cert propagation.
- Test fail closed when AS, replay store, or KMS fails.
- Prepare metrics and audits that do not expose tokens.

### Phase 3 — Client SDK

- Handle `token_type` and configure key/cert persistence.
- Generate a fresh proof per request, managing nonces per receiver.
- Configure browser CORS/headers, mobile key store, CLI profiles, and TLS certificates.
- Handle refresh token rotation and multi-tab/multi-replica setups.
- Do not automatically follow redirects to other hosts with the same token/proof.

### Phase 4 — Canary

- Issue bound tokens to a group of clients with verified capabilities.
- Monitor proof failures, nonce challenges, CORS, mTLS handshakes, and latency.
- Test multiple APIs/resources, token copying, and mismatched keys/certs.
- Maintain rollout/rollback plans that **preserve binding requirements for already-issued tokens**.

### Phase 5 — Enforce

- Mandate binding for selected audiences/endpoints.
- Stop issuing bearer tokens to clients already migrated to bound-only.
- Notify partners and set a deadline to deprecate legacy support.
- Review gateway/mesh/secondary API paths to prevent bypasses.
- Add negative binding tests into regression CI.

## 31. Integration test matrix

| Test case | Expected result |
| --- | --- |
| SPA creates Web Crypto key and signs proof | AS/RS verifies successfully |
| SPA CORS missing `DPoP` header | Detected as CORS failure, proof not bypassed |
| SPA cannot read `DPoP-Nonce` | Fix exposed header, re-sign proof |
| Mobile restarts and retains key K1 | Token bound to K1 still works if unexpired |
| Mobile loses key, creates K2 | Cannot use token bound to K1 |
| BFF browser only holds session cookie | BFF access/refresh tokens are not exposed |
| Multiple BFF replicas share session | Do not mix up keys/tokens and refresh token versions |
| CLI switches profiles | Does not mistakenly use a token with another profile's key |
| AS supports only ES256 algorithm | Client does not attempt `alg=none` |
| Token request with valid DPoP proof | AS issues token bound to the right key |
| Token request missing nonce when AS requires one | `400 use_dpop_nonce` |
| AS requires DPoP per registration | Does not issue a Bearer downgrade |
| RS receives `Authorization: DPoP` + valid proof | Passes proof layer, continues ACL checks |
| RS receives DPoP token with `Authorization: Bearer` | Deny |
| Proof `ath` hashes another token | Deny |
| Proof `cnf.jkt` differs from signing key | Deny |
| Proof `htm`/`htu` wrong | Deny |
| Proof `jti` reused | Deny under strict replay defense |
| AS nonce used at RS | Deny/challenge per the right RS |
| New nonce used in a newly signed proof | Accepted if other conditions pass |
| RS introspection `active:true` but missing `cnf` when required | Fail closed |
| Active token but wrong audience | Deny |
| Active token but missing scope | Deny access |
| mTLS peer cert matches `cnf.x5t#S256` | Passes binding step |
| mTLS cert has different thumbprint | Deny |
| Gateway passes proxy cert as untrusted client cert | Deny/prevent header spoofing |
| Trusted proxy reconstructs `htu` | DPoP verifies against the right public URI |
| AS/RS introspection timeout | Do not fail open |
| Replay store outage | Do not accept proofs by default |
| Refresh token bound to K1, client sends proof K2 | Do not refresh |
| Two BFF replicas refresh the same R1 | Only one valid use of R1 |
| Timeout after refresh token already consumed | Client does not blindly retry R1 |
| Legacy bearer request to bound-only resource | Deny |
| DPoP-bound token sent to legacy-compatible resource without proof | Still deny |
| Attacker copies T without private key | Cannot use properly bound token |
| Attacker compromises both T and key/runtime | Test records threat model boundary |
| Inspect logs/metrics | No raw tokens, proofs, client secrets, or private keys |

**Testing must go through real OAuth client SDKs, a real AS in a test environment, RS introspection, proxies/gateways, and the TLS stack.** A mocked unit test where `verifyDpopProof()` returns true does not prove client/RS compatibility in production.

## 32. Operations and troubleshooting without leaking tokens

An audit record should retain enough information to diagnose integration errors without storing credentials:

```json
{
  "event": "oauth_sender_binding_validation_failed",
  "request_id": "req-a54c",
  "client_ref": "storefront-bff",
  "resource_ref": "orders-api",
  "token_type": "DPoP",
  "binding_method": "dpop",
  "reason_code": "key_thumbprint_mismatch",
  "occurred_at": "2030-01-01T10:00:00Z"
}
```

Do not log raw `Authorization`, `DPoP` proof JWT, access/refresh tokens, client secrets, private keys, or introspection bodies.

Metrics to monitor:

- Proof rejections by reason code.
- Nonce challenges and retry loops.
- CORS/preflight failures for browser clients.
- mTLS certificate mismatches/handshake failures.
- Missing `cnf`/contract mismatches at the RS.
- Bearer attempts on bound-only resources.
- Replay rejections, clock skew, and proxy URI mismatches.
- Token/refresh errors after SDK/client deployments.
- Key/cert rotation failures and sessions losing token usability.
- p95/p99 latency/errors at AS/RS with proof verification enabled.

Keep label cardinality low; do not use raw tokens or fingerprints that can link all user activity as public metric labels.

## 33. Production checklist

### OAuth client/SDK

- [ ] Classified clients and selected DPoP/mTLS based on actual capabilities.
- [ ] SDK understands token type and does not hardcode Bearer for DPoP.
- [ ] Key/cert provisioning, persistence, and rotation policies are in place.
- [ ] DPoP proofs have valid signature, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce.
- [ ] Private keys are not logged/exported contrary to policy.
- [ ] Nonce cache is scoped per AS/RS and retries are bounded.
- [ ] Browser CORS/headers, mobile key store, and CLI profiles have been tested.
- [ ] Tokens/proofs are not sent to another origin after redirects.
- [ ] Refresh token rotation is not turned into reuse by concurrency/retries.

### Authorization Server

- [ ] Issues bound tokens per client registration and resource policy.
- [ ] Publishes capability metadata and compatible algorithms.
- [ ] Separates client authentication from sender constraints.
- [ ] Attaches accurate `cnf.jkt` or `cnf.x5t#S256`.
- [ ] Introspection provides trusted binding metadata to the RS.
- [ ] Does not downgrade bound tokens to bearer when clients error.
- [ ] Has operational nonce/key/certificate and revocation policies.

### Resource Server, gateway, and operations

- [ ] RS enforces sender constraints for every bound token.
- [ ] DPoP proofs are verified with a JOSE library, not merely decoded.
- [ ] mTLS certs come from peer/trusted proxies, never trusting spoofed headers.
- [ ] Canonical public URI is available for checking `htm`/`htu`.
- [ ] RS does not omit `cnf` checks when introspection is active.
- [ ] Still checks issuer, audience, scope, expiry, revocation, and ACLs.
- [ ] Fails closed when metadata/proof/AS is untrusted.
- [ ] Caches and replay stores have appropriate TTL, invalidation, and consistency.
- [ ] Legacy migration has deadlines, restricted permissions, and downgrade tests.
- [ ] Audits/metrics do not retain raw bearer tokens, JWT proofs, or private keys.

## 34. Self-check questions

**1. Can an opaque access token be DPoP-bound?**  
Yes. The token remains opaque, while the AS stores the key thumbprint and the RS verifies the proof via introspection metadata.

**2. Does DPoP make an SPA a confidential client?**  
No. DPoP proves possession of a key; public clients still need appropriate grants/PKCE and policies.

**3. Why does an SPA need CORS to expose `DPoP-Nonce`?**  
So JavaScript can read the challenge and sign a new proof when the AS/RS requires a nonce.

**4. Can a BFF hold the DPoP key on the server instead of the browser?**  
Yes, if OAuth token requests and resource requests are actually sent by the BFF; the browser must be protected by session/CSRF policies.

**5. Is a DPoP-bound token using `Authorization: Bearer` valid?**  
No. For DPoP-bound tokens, the RS must require the scheme/proof per RFC 9449 and not accept a Bearer fallback.

**6. Does an mTLS-bound token using the Bearer scheme still require checking the certificate?**  
Yes. The scheme does not remove the certificate binding; the RS must match `cnf.x5t#S256`.

**7. After the AS receives a DPoP proof, is client authentication still needed?**  
Yes, when required by the grant/registration. DPoP does not replace all client authentication.

**8. Why is `active:true` in introspection not enough?**  
The RS must also verify proof/cert binding, issuer, audience, scope, expiry, and business permissions.

**9. If a client rotates key K1 to K2, can it keep using a token bound to K1?**  
No. A token issued for the new key or re-authorization per policy is required.

**10. Can an AS nonce and an RS nonce be stored in a single shared global variable?**  
No. Each nonce belongs to its issuer/receiver and must be used in the right context.

**11. Must a DPoP nonce be strictly single-use?**  
No. A server-issued nonce can be used in multiple fresh proofs within a window; `jti` distinguishes individual proofs.

**12. Does a gateway with internal mTLS guarantee that a token is bound to the Internet user's cert?**  
Not automatically. True client identity verification and accurate trust delegation are required.

**13. What is the risk if a client automatically retries a refresh token after a timeout?**  
The AS may have already consumed the old token; retrying triggers reuse detection and revokes the token family.

**14. Can legacy Bearer mode and DPoP be enabled at the same time?**  
Yes, with a clear policy; however, **bound tokens must never be accepted as Bearer** just to preserve compatibility.

**15. Does DPoP prevent double charging if a client sends two valid proofs for the same payment?**  
No. The API still requires idempotency keys and transaction consistency.

**16. Does a sender constraint protect if an attacker compromises both the key and the runtime?**  
Not completely. The attacker can sign new proofs; key/runtime protection, TTLs, revocation, and monitoring are still required.

## 35. References

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): DPoP tokens/proofs, `token_type=DPoP`, `cnf.jkt`, `ath`, nonces, and request binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): OAuth mTLS client authentication, certificate binding, and `cnf.x5t#S256`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): anti-replay and protecting access/refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): RS verifying opaque tokens via the AS.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grants, and OAuth token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer-token semantics and HTTP authentication.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): target resource/audience.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): protecting the authorization code flow.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking tokens and grants.
- [RFC 8471 — The Token Binding Protocol Version 1.0](https://www.rfc-editor.org/rfc/rfc8471.html): historical TLS Token Binding terminology.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protecting OAuth clients, redirects, PKCE, and token handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/certificate/token storage and rotation.

> **Remember:** **Client compatibility** in token binding requires the client to retain the right key/cert, the AS to issue opaque tokens with binding, and the RS to retrieve binding via introspection and strictly verify proof on incoming requests. DPoP suits many browser/native/backend clients when SDKs support proofs, nonces, and CORS; mTLS suits certificate-managed infrastructure but must address TLS termination. **Do not downgrade bound tokens to bearer** just because an older client lacks support; continue checking status, issuer, audience, scope, expiry, revocation, and business permissions on every request.
