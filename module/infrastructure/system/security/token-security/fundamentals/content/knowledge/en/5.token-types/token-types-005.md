# Proof-of-possession tokens

## 1. From bearer tokens to proof of key possession

In many OAuth 2.0 systems, applications call APIs using a **bearer access token**:

```http
GET /accounts/me HTTP/1.1
Host: accounts-api.example.com
Authorization: Bearer <access_token>
```

Bearer means **any party holding a valid token can present it** to a resource server. The API typically checks the token's signature or status, `iss` (issuer), `aud` (audience), `exp` (expiration), and access permissions. These steps are essential, yet if an attacker obtains the token string from logs, memory, a browser environment, or a device, they can try resending the token for as long as the token remains accepted.

**Proof-of-possession token (PoP token)** refers to a token used under a mechanism requiring the presenter **to prove possession of a secret or cryptographic key bound to the token**, rather than merely presenting the token string. In modern implementations, this mechanism is commonly called a **sender-constrained access token**. Two representative implementations are:

- **DPoP** (*Demonstrating Proof of Possession*, RFC 9449): the client signs a dedicated proof with an **asymmetric key** when sending a request; the access token is bound to that public key.
- **mTLS certificate-bound access token** (RFC 8705): the token is bound to a client certificate; the resource server requires the client to prove possession of the corresponding private key during a TLS session authenticated with the client certificate.

> **Core distinction:** A bearer token proves **"I have the token value."** A PoP-bound token additionally requires **"I have the token and can prove possession of the key attached to the token."** PoP reduces the ability to exploit a **stolen token alone**, though it does not make a token invulnerable.

This lesson belongs to the **Token types** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. To understand PoP properly, connect it to the access token issuance/verification lifecycle, JWT and opaque tokens, scope, audience, OAuth 2.0/OIDC, key storage, revocation, and preventing token theft or replay.

## 2. PoP is a protection property, not a token format

There are three independent classification axes:

| Axis | Examples | Question answered |
| --- | --- | --- |
| **Purpose** | Access token, refresh token, ID token | What is the token used for and who is allowed to receive it? |
| **Format** | Signed JWT, opaque token | Does the token contain structured data or only a reference value? |
| **Token presentation mechanism** | Bearer, PoP/sender-constrained | Besides holding the token, must the sender prove key possession? |

Therefore:

- A **JWT access token** can be a bearer token **or** bound via DPoP/mTLS.
- An **opaque access token** can also be bound to a key; the authorization server stores or returns binding metadata to the resource server over a trusted channel.
- A **refresh token** can be sender-constrained or protected via rotation and reuse detection, depending on the profile and client type.
- An **OIDC ID token** is meant to deliver authentication results to the client. Do not use an ID token as an access token just because it has a JWT structure or carries key info.

A PoP token does not necessarily embed an extra "signature section" inside the access token value itself. **Proof of key possession can be sent separately with each request** (DPoP) or established at the TLS connection layer (mTLS).

### 2.1. Comparing bearer and sender-constrained

| Criterion | Bearer access token | PoP-bound access token |
| --- | --- | --- |
| Condition to use token | Possessing a valid token | Possessing a valid token **and** valid proof of key possession |
| If only the access token string leaks | Can be reused until expired/revoked | Thieves typically lack the corresponding key and cannot present the token |
| Verification at API | Token, issuer, audience, timestamps, permissions | All checks on the left **plus** proof verification and key binding |
| Implementation cost | Simpler | Key management, time/nonce sync or mTLS, gateway integration |
| Remaining risks | Token leak, replay, wrong permissions | Key compromise too, XSS signing-on-behalf, device compromise, PoP misconfiguration, broken authorization |

**PoP does not replace** checking `aud`, `scope`, resource-level permissions, TLS, token lifetimes, or revocation mechanisms.

## 3. Trust model: three things must match

In an API using sender-constrained access tokens, there are three main participants:

1. **Authorization server (AS):** decides to issue the access token and **binds the token to trustworthy key-identifying metadata**.
2. **Client:** holds the private key, receives the token, and generates key-usage proof for requests.
3. **Resource server (RS/API):** verifies the token per standard rules, then verifies that the proof **matches the exact key bound to the token**.

```mermaid
sequenceDiagram
    participant C as Client holding private key
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Request token + prove key per PoP mechanism
    AS->>AS: Issue access token bound to public key/certificate
    AS-->>C: Key-bound access token
    C->>API: Access token + proof of key possession
    API->>API: Verify token, iss, aud, exp, scope
    API->>API: Verify proof and that key matches token
    API-->>C: Data or rejection
```

Let **K** be the public key bound by the AS to the token. The RS must have sufficient proof that:

- The access token was **genuinely** issued by a trusted AS, is still valid, and matches the expected type and audience.
- The proof for the request was created with the **private key** corresponding to K.
- K in the proof is indeed the K that the AS **bound to the token**, not a different key chosen by the caller.
- The proof is **intended for the current request/connection** and passes appropriate anti-replay checks.
- The token carries required permissions, and the principal is authorized to act on the **specific data**.

If an API only verifies "does the proof have a valid signature" without **matching the key against the access token**, an attacker can sign using their own key and render the PoP check meaningless.

## 4. Technical components: keys, key binding, and freshness

### 4.1. Public key and private key

With asymmetric PoP:

- The **private key** is kept secret by the client and used to create signatures or perform proofs in TLS.
- The **public key** is used by the AS and RS to identify the key and verify proofs.
- The token or trusted metadata holds a **key identifier fingerprint**: e.g., a JWK thumbprint or certificate thumbprint.

Exposing a public key inside a proof is not enough to trust that the AS authorized that key. **Cryptographic binding between the access token and the key** must be verified.

### 4.2. The `cnf` (confirmation) claim

RFC 7800 defines the **`cnf` confirmation claim** structure for expressing key info that the token presenter must prove possession of. Subsequent profiles define specific subfields. For example:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "exp": 1893459600,
  "scope": "orders:read",
  "cnf": {
    "jkt": "base64url_sha256_jwk_thumbprint"
  }
}
```

This is an **illustrative payload**, not a signed token. With DPoP, `cnf.jkt` holds the public JWK thumbprint. With mTLS, `cnf["x5t#S256"]` may hold the SHA-256 thumbprint of the client's X.509 certificate per the applicable profile.

**Do not assume** a token has PoP just because any `cnf` field is present; the server must interpret that field per the **exact profile**, verify it belongs to a valid token, and execute the corresponding proof mechanism.

### 4.3. Freshness: preventing proof replay

An attacker might capture an **old proof**, even without possessing the private key. Therefore the system must reduce the chance of replaying proofs using:

- Reasonable issuance timestamps and a **short validity window**.
- A unique proof identifier, such as `jti`, combined with **reuse detection** within the validation window.
- A server-provided **nonce** if supported/required by the profile.
- Binding to the **HTTP method and target URI**; for DPoP on API access requests, additionally binding the **access token itself**.

PoP does not guarantee every request executes "exactly once." Anti-replay at the authentication layer differs from **idempotency** and controlling side-effecting business operations.

## 5. DPoP: proving key possession per HTTP request

**DPoP** is specified in **RFC 9449**. The client generates an asymmetric key pair, uses the public key to establish token binding, and signs a JWT proof with the private key when communicating with the AS/RS.

### 5.1. DPoP token issuance

Conceptual workflow:

1. Client generates an asymmetric key pair and keeps the private key.
2. Client calls the token endpoint with a `DPoP` header containing a **JWT proof** signed with the private key. The proof targets the token endpoint, binding the request method and URI.
3. AS verifies the proof, applies token issuance policy, and issues a **DPoP-bound access token** linked to the public key. For JWT access tokens, binding is typically via `cnf.jkt`; for opaque tokens, binding metadata may be managed on the AS side.
4. When calling an API, the client creates a **new proof for each request**, alongside the access token.
5. RS verifies the proof against the public key inside the proof, then compares its thumbprint against the key bound in the access token.

```mermaid
flowchart LR
    A["Client generates key pair"] --> B["DPoP proof to token endpoint"]
    B --> C["AS issues access token bound to cnf.jkt"]
    C --> D["Client creates fresh proof for API"]
    D --> E["RS verifies token + proof + matches cnf.jkt"]
    E --> F{"Valid and authorized?"}
    F -- "Yes" --> G["Allow"]
    F -- "No" --> H["Deny"]
```

DPoP does not replace **Authorization Code + PKCE** on public clients. PKCE protects the authorization code exchange; DPoP binds the token to a key during usage. If supported by the authorization server and flow, the `dpop_jkt` parameter can bind the key starting from the authorization request, provided protocol rules are followed accurately.

### 5.2. What does a DPoP proof contain?

A DPoP proof is a **signed JWT**. Example header structure (key values are placeholders):

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x-base64url>",
    "y": "<public-y-base64url>"
  }
}
```

- `typ` indicates this is a **DPoP proof**.
- `alg` is an accepted **asymmetric** signature algorithm; do not allow `none` or symmetric algorithms like `HS256` for DPoP proofs.
- `jwk` carries the **public key**, containing no private key or secret.

Example proof payload for a `GET /orders/42` request:

```json
{
  "jti": "unique-random-proof-id-7c2e",
  "htm": "GET",
  "htu": "https://orders-api.example.com/orders/42",
  "iat": 1893456000,
  "ath": "base64url_sha256_of_access_token"
}
```

| Field | Meaning | Verification at RS |
| --- | --- | --- |
| `jti` | Unique proof identifier | Prevents proof reuse within validity window; per nonce/replay policy |
| `htm` | HTTP method | Must match the actual request method, e.g., `GET` |
| `htu` | Target URI | Must match the normalized request URI per RFC 9449 rules; **excludes query and fragment** |
| `iat` | Proof creation time | Must fall within an acceptable window, accounting for reasonable clock skew |
| `ath` | Access token hash | Must match the hash of the **exact access token being presented** |
| `nonce` (when required) | Server-issued nonce | Must match the nonce currently required/accepted by the server |

`ath` is the **unpadded Base64url encoding of the SHA-256** hash computed over the ASCII string of the presented access token. Never use `ath` as a password or session identifier. When a client only requests a token at the token endpoint, the proof normally **omits `ath`** because no access token is being presented yet; when presenting a DPoP-bound access token at a resource server, `ath` must be verified.

**Note:** `htu` excludes query and fragment, so DPoP **does not inherently protect query string or body contents**. TLS, input validation, tamper protection, and business-layer idempotency remain necessary.

### 5.3. A request carrying a DPoP access token

Example client call to Orders API:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.com
Authorization: DPoP <access_token>
DPoP: <signed_dpop_proof_jwt>
```

Two **different** values:

- `Authorization: DPoP <access_token>`: carries the key-bound access token.
- `DPoP: <signed_dpop_proof_jwt>`: carries the proof freshly signed with the private key.

In an RFC 9449 DPoP flow, the client uses the `DPoP` scheme when presenting a DPoP-bound access token at a resource server. Do not assume it can arbitrarily switch to `Authorization: Bearer` while maintaining sender-constraining.

At the token endpoint, an illustrative request form:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
DPoP: <signed_proof_for_post_token_endpoint>

grant_type=authorization_code&code=<authorization_code>&redirect_uri=<registered_redirect_uri>&code_verifier=<pkce_verifier>
```

The AS responds per its contract, for instance:

```json
{
  "access_token": "<dpop_bound_access_token>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Strings in `<...>` are placeholders, **not usable tokens or keys**. Every actual request must include a valid proof signed with the client's key.

### 5.4. How to verify DPoP at the resource server

The RS must verify both the **access token** and the **proof**, never substituting one for the other:

1. Verify the access token is the right type, valid, from a trusted issuer, for the right audience, and meets authorization policy. For JWTs, verify signature with **trusted AS keys**; for opaque tokens, introspect/lookup via a trusted channel.
2. Extract **trusted** key-binding metadata from the access token, e.g., `cnf.jkt`. Never take the expected value from a client-supplied parameter.
3. Verify the proof JWT: `typ = dpop+jwt`, accepted asymmetric algorithm, valid `jwk` containing only public key parameters, and proof signature verified against that key.
4. Match `htm` against the actual HTTP method and `htu` against the actual target URI per RFC 9449.
5. Check `iat` is valid per time and policy; verify `jti` has not been reused within the anti-replay window; handle `nonce` when required by the server.
6. Verify `ath` matches the **access token** sent in the `Authorization` header.
7. Compute the **JWK thumbprint** per RFC 7638 from the proof's public key; compare against `cnf.jkt` of the access token.
8. Proceed to verify `scope`/roles and permissions on the **data object**.

Conceptual pseudocode:

```text
function authenticateDpopRequest(request):
    accessToken = parseDpopAuthorizationHeader(request)
    proof = parseSingleDpopProofHeader(request)

    tokenResult = validateAccessToken(
        accessToken,
        expectedIssuer = TRUSTED_AS,
        expectedAudience = ORDERS_API,
        expectedType = ACCESS_TOKEN
    )
    if tokenResult.invalid:
        rejectAuthentication()

    binding = getTrustedConfirmationBinding(tokenResult)
    if binding.kind != "jkt":
        rejectAuthentication()

    proofResult = verifyDpopProofSignatureAndProfile(proof)
    if proofResult.invalid:
        rejectAuthentication()

    if proofResult.htm != actualHttpMethod(request):
        rejectAuthentication()
    if proofResult.htu != canonicalHtuAccordingToRfc9449(request):
        rejectAuthentication()
    if not acceptableIssuedAt(proofResult.iat):
        rejectAuthentication()
    if requiredNonceMissingOrInvalid(proofResult):
        rejectAuthentication()
    if not markProofIdAsFreshAtomically(proofResult.key, proofResult.jti):
        rejectAuthentication()

    if proofResult.ath != base64urlSha256Ascii(accessToken):
        rejectAuthentication()
    if jwkThumbprint(proofResult.publicJwk) != binding.jkt:
        rejectAuthentication()

    return authenticatedTokenContext(tokenResult)
```

This is **conceptual pseudocode for learning**; it is insufficient for secure production implementation. Real verifiers must enforce full JWT/JWK rules, algorithm checks, hashing, clocks, nonces, anti-replay, duplicate inputs, required fields, cryptographic errors, keys, and trust policies. The `jti` tracking store must work safely across multiple API instances and concurrent requests; replay detection must not be an inconsistent local in-memory check across nodes.

### 5.5. Nonces and clock issues

When an RS or AS requires a DPoP nonce, the server issues the value via the mechanism specified by RFC 9449, typically with the `DPoP-Nonce` header and `use_dpop_nonce` error signal. The client creates a **new proof** containing the valid nonce and retries the request within allowed retry limits.

Nonces help the server control proof freshness and reduce reliance on client clocks. Yet nonces **do not replace** verifying `jti`, `htm`, `htu`, `ath`, signature, and key binding per profile. Never let clients choose their own nonce and treat it as server-issued proof.

If a write request may have already been processed before a network error occurred, the client must consider idempotency when retrying; never assume the nonce mechanism makes resending every transaction harmless.

## 6. mTLS certificate-bound access tokens

**Mutual TLS (mTLS)** allows both client and server to use certificate proofs during TLS connection establishment. RFC 8705 describes OAuth 2.0 mTLS client authentication and **certificate-bound access tokens**.

These two capabilities are related but **not identical**:

- **mTLS client authentication:** the authorization server authenticates the **client** via certificate when issuing/exchanging tokens.
- **Certificate-bound access token:** the access token is bound to the **client certificate**; the resource server requires proof of possession of that certificate's private key when the token is used.

A system may use another client authentication mechanism yet still issue certificate-bound access tokens per supported profiles. Do not assume "HTTPS is enabled" or "the client once logged in with mTLS" means every access token is certificate-bound.

### 6.1. How certificate binding works

The AS identifies the client certificate used in an accepted mechanism and issues a token linked to the certificate's fingerprint. Example JWT access token payload:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://payments-api.example.com",
  "exp": 1893459600,
  "scope": "payments:read",
  "cnf": {
    "x5t#S256": "<base64url_sha256_der_client_certificate>"
  }
}
```

`x5t#S256` is the **unpadded Base64url encoding of the SHA-256 over the DER certificate** per profile, not a certificate serial number or an arbitrary hex fingerprint. With opaque tokens, binding info can be supplied by the AS to the RS via trusted introspection.

When the client sends the token over an mTLS connection, the RS must verify the connection/client certificate per trust configuration, extract the actual connection certificate, and compare its thumbprint against `cnf["x5t#S256"]` of the valid access token.

```mermaid
sequenceDiagram
    participant C as Client with cert private key
    participant AS as Authorization Server
    participant API as Payments API
    C->>AS: Request token in appropriate mTLS flow
    AS-->>C: Access token bound to certificate thumbprint
    C->>API: Establish mTLS + present access token
    API->>API: Verify actual mTLS certificate
    API->>API: Verify token and cnf.x5t#S256
    API-->>C: Return result if authorized
```

### 6.2. mTLS at gateways and reverse proxies

If TLS terminates at a gateway, the backend no longer directly sees the mTLS handshake. In that case, clearly define **which component enforces the token-to-certificate binding check** and how the backend receives trustworthy results:

- The gateway verifies the certificate and access token, then forwards an **authenticated context** over a protected internal channel.
- Or the backend relies on certificate info provided by a **trusted proxy** through an internal-only mechanism, with sender controls and stripping of spoofed external headers.
- Never trust a header like `X-Client-Cert` sent directly by an Internet client and treat it as equivalent to a certificate verified during a TLS handshake.
- Across multiple gateways, routes, or meshes, certificate/audience/permission contracts must stay consistent at the exact security boundary.

mTLS suits many **service-to-service** systems and backends with centralized certificate management. DPoP is often more flexible when clients do not run TLS client certificates, such as mobile apps or certain browser clients; the choice also depends on capabilities and the threat model.

## 7. Tokens must still match issuer, audience, scope, and type

PoP only binds a token to the **presenter**. It does not prove the token was issued for the **current API** or permits **every action**.

Suppose a client holds key K and a DPoP access token:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "exp": 1893459600,
  "cnf": {
    "jkt": "<thumbprint-of-K>"
  }
}
```

Scenarios:

| Request | Valid PoP proof? | API decision |
| --- | --- | --- |
| `GET /orders/42` at Orders API, user permitted to view order | Yes | Allow if claims, scope, and record permissions are all valid |
| `PATCH /orders/42` at Orders API | Yes | **Deny** due to missing `orders:write` |
| `GET /payments` at Payments API | Yes | **Deny** because `aud` is only for Orders API |
| `GET /orders/99` belonging to another tenant | Yes | **Deny** due to lacking permission on the data |
| Client presents a validly signed OIDC ID token | May sign its own proof | **Deny** because an ID token is not an API access token |
| Token expired or revoked per checking mechanism | Yes | **Deny** because the token is no longer valid |

Even a completely valid DPoP proof cannot "upgrade" `scope`, `aud`, or `exp`. The authorization server issues tokens; the RS must validate them against its contract. An access token for a **client credentials grant** may also represent a workload rather than a user; authorization policy must accurately distinguish principal types.

## 8. Which risks does PoP reduce and which remain?

### 8.1. Four attack scenarios

**Scenario A — Access token leaked alone:** An attacker grabs the token from logs but lacks the key. With a bearer token, the attacker can present it. With properly verified DPoP/mTLS, the bound token **alone is not enough** to use from the attacker's machine.

**Scenario B — Token and an old DPoP proof leaked:** An attacker tries replaying the request. Checking `jti`, `iat`, nonce, `htm`, `htu`, and `ath` reduces replay viability. If the RS fails to track used proofs or synchronize replay caches across multiple instances, an attacker may exploit the proof's remaining validity window.

**Scenario C — Both token and private key leaked:** The attacker can generate fresh proofs, greatly diminishing the benefit of sender-constraining. Key protection, anomaly detection, credential/session locking or revocation, and bounded token lifetimes remain essential.

**Scenario D — XSS or malware controlling a legitimate client:** On browser clients, even a non-exportable private key can be **asked to sign on behalf** of malicious script/XSS while the client runs. PoP reduces the risk of **copying tokens elsewhere**, but does not prevent execution hijacking inside the client.

### 8.2. What PoP does not protect for you

- **Transport channel and confidentiality:** TLS is still required to protect data/tokens from eavesdropping and on-path attacks.
- **Authorization:** PoP does not replace `scope`, `aud`, tenant checks, record permissions, and least privilege.
- **Expiration and revocation:** key-bound tokens still need reasonable expiry, revocation/key-rotation workflows, and logout handling.
- **Business payload integrity:** DPoP signs proof over method/URI and token, not the entire JSON body; content validation and tamper protection remain necessary per context.
- **CSRF/XSS defense:** PoP does not replace browser protections. Session cookies, SameSite, CSRF tokens, CSP, and script controls retain their roles.
- **Abuse from a legitimate device:** A compromised device can present valid proofs; behavioral monitoring, rate limiting, and step-up authentication are needed if policy requires.

## 9. Choosing DPoP, mTLS, or bearer by design

| Context | Commonly considered option | Rationale |
| --- | --- | --- |
| Web app calling APIs via BFF | Backend holds tokens, browser uses session cookie; consider mTLS/DPoP between backend and API | Reduces direct exposure of OAuth tokens to JavaScript, manages keys on backend |
| Mobile/native app | DPoP with keys stored in OS keystore if supported | Enables request signing without needing TLS client certificates |
| Service-to-service, managed PKI | mTLS certificate-bound tokens | Combines connection authentication with binding access tokens to certificates |
| Browser-based public client calling API directly | DPoP may be considered alongside OAuth Authorization Code + PKCE | Limits utility of copied tokens, though XSS remains dangerous |
| API/AS lacks sender-constraining support | Short-lived bearer tokens, tight audience/scope, secure storage and TLS | Properly implemented bearer can be safer than half-baked PoP |

These are **risk-based architectural directions**, not a claim that one token type is universally safer for every system. Confirm that **AS, client, resource server, gateway, and libraries** all support the exact same profile. Never invent custom request signing and call it DPoP if the protocol or libraries do not guarantee full verification.

### 9.1. Key storage and key lifecycle

- **Backend:** use an appropriate secret/key management system; restrict read, sign, and rotation permissions. Keep private keys out of source code, build images, and logs.
- **Mobile:** prefer keystore/keychain or hardware-backed key protection when supported by the platform; non-exportable keys reduce certain theft vectors, though they do not eliminate device compromise.
- **Browser:** WebCrypto can generate keys with `extractable: false`, restricting private key export via normal APIs. However, malicious scripts in the origin can still invoke signing operations if they can access the key handle.
- **Key loss/key rotation:** access tokens bound to an old key typically cannot be used with a new key. The client must obtain new tokens via a valid flow; the AS needs policies for refresh tokens, sessions, and revocation.
- **Refresh tokens:** sender-constraining can complement rotation/reuse detection. Do not assume that because an access token uses PoP, refresh tokens are automatically protected equally.

## 10. Common implementation mistakes

| Mistake | Why is it dangerous? | Required control |
| --- | --- | --- |
| Verifying DPoP proof signature but ignoring `cnf.jkt` | Anyone can sign a proof with a self-generated key | Match thumbprint against the binding in the verified access token |
| Not matching `htu` or `htm` | Proofs can be moved to another endpoint/method | Match method/URI strictly per RFC |
| Not checking `ath` at the RS | Proofs can be paired with another access token | Hash the presented access token and compare with the proof |
| Accepting reused `jti` or overly wide timestamps | Old proofs can be replayed | Short proof window, nonce when needed, consistent replay cache |
| Trusting client-sent `jwk` as the sole binding key | Client picks any arbitrary key | Require proof signature **and** key matching token binding |
| Allowing weak algorithms or `alg=none` | Signature verification can be bypassed | Allow only asymmetric algorithms defined in the profile |
| Deriving verification URI from untrusted proxy headers | Attackers alter `Host`/forwarded headers to match a fake `htu` | Construct target URI only from trusted config and trusted proxy metadata |
| Checking mTLS only at AS, skipping certificate check at RS | Access token is not actually bound during use | RS/gateway must verify the active certificate and matching fingerprint |
| Trusting `X-Client-Cert` from the Internet | Callers spoof certificate evidence | Trust metadata only from trusted TLS termination over protected internal channels |
| Treating PoP as enough to skip `aud` or `scope` | Tokens can still be used on wrong APIs or exceed permissions | Simultaneously check issuer, audience, expiry, scope, and data policies |
| Deleting local tokens and assuming they are revoked | Copies of tokens and keys may already exist | Maintain revocation lifecycle, short lifetimes, and abuse detection |

## 11. Error handling and retry limits

If a proof has an invalid signature, missing required fields, uses a key mismatched to the token, is replayed, or lacks a policy-required nonce, **never bypass PoP and downgrade to bearer** just to "help the client work." Error handling must adhere to the active scheme.

DPoP scenarios in RFC 9449 may include:

- `invalid_dpop_proof`: invalid proof; the authorization server or resource server returns an error per the corresponding location and protocol mechanism.
- `use_dpop_nonce`: server requires the client to use a fresh nonce; client extracts the nonce from the server response, builds a new proof, and retries under control.
- Invalid/unauthorized access token: adhere to access token validation and appropriate HTTP authentication/authorization rules (e.g., `401` for invalid credentials, `403` for insufficient permissions).

Illustrative response at a resource server when a nonce is required:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server_issued_nonce>
Cache-Control: no-store
```

Clients must not resend an old proof when the server demands a nonce; they must generate a **new** proof using the issued nonce and cap retry attempts. For side-effecting operations, consider idempotency if a request might have already executed prior to a network failure.

Do not log raw access tokens, private keys, full DPoP proofs, certificates containing sensitive info, or authorization headers. Operational logs should contain `requestId`, target API, standardized reason categories (e.g., `proof_replay`, `binding_mismatch`, `invalid_audience`), and accurate timestamps for investigation without exposing secrets.

## 12. System scenario: Orders API calling Payments API

Suppose a client is issued a **DPoP-bound access token**:

```json
{
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "cnf": {"jkt": "<client-key-thumbprint>"}
}
```

The client builds a valid DPoP proof and calls Orders API. Next, Orders API needs to call Payments API to check payment status.

**Orders API must not blindly forward that token to Payments API**, even if it could forward the proof too. The token has `aud` set to Orders API, so Payments API must reject it for **wrong audience**. Furthermore, Orders API normally **does not possess the client's private key** to generate a valid new proof.

Appropriate design options depending on permissions and AS capabilities:

1. Orders API uses a **separate token dedicated to Payments API** under its service/workload identity.
2. Use **OAuth 2.0 Token Exchange** if supported by the AS to obtain a downstream token with the proper audience, scope, and key binding for the downstream caller.
3. Explicitly design **on-behalf-of** delegation when user authorization context must be preserved, verifying subject/actor and anti-escalation policies.

Any solution must preserve **issuer, audience, permission, subject, and key-possession proof boundaries**. PoP does not grant arbitrary key transfer or impersonation rights.

## 13. PoP token test matrix

Assume Orders API only accepts valid JWT/opaque access tokens intended for `https://orders-api.example.com`, bound to public key K via DPoP, and carrying `orders:read`.

| Case | Expected outcome | Property verified |
| --- | --- | --- |
| Valid access token + fresh proof signed by K, matching method/URI/token + authorized | **Allow** | All PoP and authorization conditions satisfied |
| Access token sent alone without proof | **Deny** | Copied token alone is not accepted |
| Proof signed by key K2 different from K | **Deny** | PoP key matches token binding |
| Proof with invalid signature or disallowed algorithm | **Deny** | Signature and DPoP profile validation |
| Proof with `htm=POST` on a `GET` request | **Deny** | Method binding |
| Proof with `htu` for another API/path | **Deny** | Target URI binding |
| Proof `ath` hashes token A while request presents token B | **Deny** | Proof binding to specific access token |
| Reusing the same `jti` within anti-replay window | **Deny** | Proof anti-replay |
| Proof too old or missing/wrong nonce when required by server | **Deny** | Freshness, nonce |
| Token with wrong `iss`, wrong `aud`, or expired despite valid proof | **Deny** | PoP does not replace claims verification |
| Valid PoP token missing `orders:read` | **Deny** | Scope still mandatory |
| Valid token and proof, but subject not permitted to view order | **Deny** | Record-level permissions |
| Sending DPoP-bound token with Bearer scheme to bypass proof | **Deny** | Prevent mechanism downgrade |
| Request hitting another API node with proof `jti` already used on first node | **Deny** | System-wide anti-replay |
| mTLS-bound token presented over connection lacking matching certificate | **Deny** | Binding to actual certificate |

Tests must use **mock keys and tokens in test environments**. Never put production access tokens into unit tests, bug reports, or CI logs. For APIs behind gateways/reverse proxies, test both the user-facing URL and the URI that middleware uses to verify `htu`.

## 14. Pre-production checklist

1. **Identify the need:** At which boundary does the system need to reduce the risk of copied bearer tokens?
2. **Choose the profile:** DPoP (RFC 9449), mTLS certificate-bound tokens (RFC 8705), or a compatible solution fully supported by AS/RS.
3. **Issuance:** Does the AS guarantee access tokens are bound to the right key/certificate and return trustworthy `cnf` metadata?
4. **Presentation:** Does the client send proofs or mTLS connections accurately when accessing resource servers?
5. **Verification:** Does the RS check issuer, audience, lifetime, token type, binding, signature/proof, method/URI, freshness, scope, and data permissions?
6. **Anti-replay:** Are DPoP `jti`, `iat`, and nonces handled consistently across instances and behind proxies?
7. **Key protection:** Where does the private key live; who can sign; can it be exported or misused by malicious scripts?
8. **Lifecycle:** When a device is lost, key compromised, token expired, or refresh token reused, how does the system renew and revoke?
9. **No downgrade:** PoP tokens are never accepted as bearer merely because proof is missing or invalid.
10. **Operations:** Are sanitized reason logs, binding error monitoring, and end-to-end gateway path tests in place?

**Conclusion:** Proof-of-possession tokens add **proof of key possession** to token usage mechanics. This limits the impact of leaking **the access token string alone**. PoP success depends on the whole chain: **key-bound issuance, resource server verification, anti-replay, private key storage and protection, lifecycle management, and authorization**. DPoP and mTLS offer two standard mechanisms with distinct trade-offs; both must be paired with issuer/audience/scope validation, TLS, data access controls, and incident response capabilities.

## Standards for further reading

- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWTs, `htm`/`htu`/`iat`/`jti`/`ath`, nonces, sender-constrained access tokens.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and certificate binding.
- **RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs):** the `cnf` confirmation claim.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** standard rules for computing public key thumbprints.
- **RFC 7519 — JSON Web Token (JWT):** claims, signatures, and usage limitations of JWTs.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** structure and validation rules for JWT access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying tokens and trusted metadata when resource servers do not decode tokens locally.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** guidance on protecting access/refresh tokens and OAuth applications.
