# Sender Constraining to Prevent Replay

## 1. Why Is Validating the Token Alone Not Enough?

In OAuth 2.0 and OpenID Connect (OIDC), an **access token** represents the access rights granted by the authorization server to a client. The resource server validates the token and decides whether to allow the API call. A **refresh token** lets the client request new access tokens when an access token expires. Both are sensitive assets: if they are **bearer tokens**, any party holding the token string can try to use it without proving it is the party that originally received the token.

For example: a legitimate application obtains an access token AT and calls an API. An attacker reads AT from logs, memory, or a compromised channel and sends requests with AT themselves. Whether AT is a **JWT** with a valid signature or an **opaque token** introspected by the resource server, if the server only asks "Is AT still valid and authorized?" it may still accept the attacker's call.

**Sender-constrained tokens** partially solve this problem: the server issues the token to a specific key or certificate, and the token presenter must **prove possession** of the corresponding key/certificate at request time. Holding the token alone is not enough.

This lesson focuses on two important OAuth mechanisms:

- **DPoP (Demonstrating Proof of Possession, RFC 9449):** the application signs a JWT proof with a private key for each request; the server matches the public key in the proof against the key bound to the token.
- **mTLS certificate-bound token (RFC 8705):** the token is bound to a TLS client certificate; the server checks the certificate the sender used in the mutual TLS connection.

Both serve to **prevent a token from being reused by another party**. They complement other essential checks such as issuer, audience, lifetime, scope, client/session, revocation policies, and access-control boundaries.

## 2. How Do Bearer Tokens, Sender-Constrained Tokens, and Replay Differ?

| Concept | Condition to Use | What Happens If the Token String Leaks? |
|---|---|---|
| Bearer access token | Present a valid token | The thief can call APIs within the token's permissions and lifetime |
| DPoP-bound access token | Hold the token **and** sign a proof with the right private key | Exposing the token alone is usually not enough to call APIs |
| Certificate-bound access token (mTLS) | Hold the token **and** perform TLS client authentication/binding with the matching certificate | Exposing the token alone is usually not enough; the corresponding private key/certificate is needed |
| Bearer refresh token | Send a valid refresh token to the token endpoint and pass related client checks | Can be exchanged for new tokens unless detected/blocked |
| Sender-constrained refresh token | Hold the refresh token and prove possession of the bound key/certificate | Exposing the refresh token string alone is usually not enough to refresh |

**Replay** has multiple layers that must be distinguished:

1. **Access token replay:** an attacker resends an observed access token. Sender-constraining makes the token string alone insufficient.
2. **DPoP proof replay:** an attacker resends the exact signed JWT proof. The server must check proof freshness via time, `jti`, and, when used, a server nonce.
3. **Refresh token replay:** an old refresh token is reused. Sender-constraining can block a party without the key/certificate; **refresh token rotation** also helps detect when an already-used token is presented again while rotation is enforced.

> Core point: sender constraining proves that a request comes from a **party capable of using the key**, not that the party is always the legitimate user or that the request was intentionally initiated by the user. If the private key is compromised or the device is remotely controlled, an attacker can still produce valid proofs.

## 3. Trust Model: How Must a Token Be Bound to a Key?

The binding model has three participants:

1. **Authorization server (AS)** verifies proof of key/certificate possession when issuing the token and records the binding metadata.
2. **Client** holds the private key or certificate/private key and uses it to prove possession when exchanging tokens and/or accessing resources.
3. **Resource server (RS)** validates the token per OAuth policy and verifies that the sender's proof matches the token's binding.

Binding metadata is commonly expressed via the **confirmation claim (`cnf`)**:

| Mechanism | Common Binding Value | Meaning |
|---|---|---|
| DPoP | `cnf.jkt` | JWK SHA-256 thumbprint of the client's **public key** |
| mTLS | `cnf["x5t#S256"]` | SHA-256 thumbprint of the client's X.509 certificate |

If the access token is a JWT, **`cnf`** can reside inside the AS-signed claims. If it is an opaque token, the RS can obtain the binding metadata via **introspection** or an equivalent trusted shared-state mechanism. For refresh tokens, the AS typically stores the binding in server-side state regardless of token format.

**Never trust a `cnf` field self-asserted by the client.** The binding must originate from the token or state controlled and verified by the authorization server. Having `cnf` in a token also does not stop replay by itself: the resource server must actively enforce the proof-of-possession comparison.

~~~mermaid
flowchart LR
    C[Client with private key K] -->|Proof of possession| AS[Authorization Server]
    AS -->|Token bound to key K| C
    C -->|Token and proof of using K| RS[Resource Server]
    RS -->|Check token, cnf, proof, and replay| D{Allow?}
    D -->|Valid| OK[Access resource]
    D -->|Invalid or missing| NO[Reject]
~~~

## 4. DPoP: Proving Key Possession on Each HTTP Request

### 4.1. Issuing a DPoP-Bound Token

The client generates an asymmetric key pair **Kpriv/Kpub**, keeps **Kpriv** secret, and places **Kpub** in the header of a DPoP proof JWT. When calling the token endpoint, the client sends a proof signed with `Kpriv`. The AS verifies the signature, HTTP request, and proof conditions, and can then issue an access token bound to the **JWK thumbprint** of `Kpub`.

Example authorization code grant flow (other OAuth parameters omitted to focus on DPoP):

~~~http
POST /oauth2/token HTTP/1.1
Host: as.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <JWT_PROOF_SIGNED_BY_CLIENT_PRIVATE_KEY>

grant_type=authorization_code&code=<CODE>&redirect_uri=<REDIRECT_URI>
~~~

~~~json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "DPoP",
  "expires_in": 300,
  "refresh_token": "<REFRESH_TOKEN_IF_ISSUED>"
}
~~~

The value **`token_type = DPoP`** indicates that the access token must be used according to DPoP rules rather than Bearer syntax. To prevent **authorization code injection**, standard measures such as PKCE are still needed; in implementations supporting that feature, the DPoP key can be bound to the authorization code from the beginning. A proof at the token endpoint alone does not replace authorization code flow validations.

### 4.2. Inside a DPoP Proof

A DPoP proof is a JWT **signed with the client's private key**. The example below shows the header and payload **before signing**, not a complete usable token:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<PUBLIC_X>",
    "y": "<PUBLIC_Y>"
  }
}
~~~

~~~json
{
  "jti": "proof-unique-id-123",
  "htm": "GET",
  "htu": "https://api.example.test/v1/orders",
  "iat": 1795400000,
  "ath": "<BASE64URL_SHA256_ACCESS_TOKEN>"
}
~~~

| Component | Role | Validation Notes |
|---|---|---|
| `typ = dpop+jwt` | Distinguishes from other JWT types | Do not accept arbitrary JWTs as a DPoP proof |
| `alg + jwk` | Algorithm and **public key** used to verify signature | Accept only allowed asymmetric algorithms; disallow private JWK or `alg=none` |
| `htm` | HTTP method | Must match the actual request method |
| `htu` | Target HTTP URI | Match target URI per RFC 9449; exclude query and fragment |
| `iat` | Proof issuance timestamp | Must fall within a bounded acceptance window |
| `jti` | Unique identifier for the **proof** | Used for anti-replay; duplicate `jti` within validation scope must be rejected |
| `ath` | Base64url of SHA-256 over the **access token** | Required when using a DPoP-bound access token at the RS; binds proof to exact token |
| `nonce` | Server-issued challenge value, when required | Verify nonce was issued by the relevant server and is still valid |

**Distinguish two kinds of "identifiers":** `jti` in a DPoP proof is a dedicated ID for **each proof generation**; it is not the `jti` of the access token, refresh token, or session. Sending a new request requires a new proof with a new `jti`, even when reusing the same access token.

**Important limitation:** `htu` excludes query strings and fragments, and a DPoP proof does not automatically protect the entire request body. Thus DPoP does not replace HTTPS/TLS and is not an integrity signature over every byte of an HTTP request.

### 4.3. Resource Server Checks on Incoming Requests

Example of a client calling an API with a DPoP-bound access token:

~~~http
GET /v1/orders?limit=10 HTTP/1.1
Host: api.example.test
Authorization: DPoP <ACCESS_TOKEN>
DPoP: <NEW_JWT_PROOF_SIGNED_BY_CLIENT_PRIVATE_KEY>
~~~

The resource server must perform **two validation branches together**:

- **Token branch:** validate the JWT access token or introspect the opaque token; verify issuer, audience for this API, expiration/`nbf`, scopes/permissions, revocation status if required by the architecture, and token type/binding.
- **Proof branch:** verify the DPoP proof structure and signature using the public key in the header, `htm`/`htu`, `iat`, `jti`, `nonce` when required, and `ath`; then compute the JWK thumbprint and compare it with the access token's trusted **`cnf.jkt`**.

If the proof is validly signed but from a **different key pair** than the key bound to the token, the request is still **rejected**. If the token is valid but no proof is provided, the request is also **rejected**. Avoid accidentally allowing fallback to `Bearer` for a token for which the AS required DPoP.

~~~mermaid
sequenceDiagram
    participant C as Client holding Kpriv
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Token request + DPoP proof signed by Kpriv
    AS->>AS: Verify proof, extract Kpub thumbprint
    AS-->>C: Access token with jkt binding
    C->>RS: Authorization: DPoP AT + new proof
    RS->>RS: Verify claims, signature, htm/htu/iat/ath
    RS->>RS: Compare cnf.jkt with Kpub; prevent jti replay
    RS-->>C: API response if valid
~~~

### 4.4. Replay Checking of the DPoP Proof Itself

Because an attacker can copy **both the access token and the signed proof** from a request, checking the signature and `cnf.jkt` is **not enough**. The server must prevent an old proof from being reused while it remains acceptable:

1. Bound proof age via **`iat`**; synchronize clocks and apply a reasonable clock-skew tolerance.
2. Track the **`jti`** of accepted proofs, scoped appropriately to the key/proof context—for example, key thumbprint + `jti`—for a sufficiently long duration.
3. Use an **atomic** mark-as-used operation (set-if-absent or unique constraint) so two instances cannot accept the same proof.
4. If the server requires a **DPoP nonce**, verify the proof contains a valid server-issued nonce. A nonce alone does not replace checking `jti`.
5. Accept the proof only when all other conditions (signature, method, URI, token binding) pass; define a clear policy when the anti-replay store is unavailable.

For example: the same DPoP proof `P1` for `GET /v1/orders` is sent to two API instances simultaneously. If each instance uses its own local cache and both see `jti` as unseen, both may let it through. A distributed system must store replay state with **sufficiently strong consistency** across all instances that accept the proof, or design nonce/anti-replay mechanisms equivalent to the verified standard and policy.

~~~text
replayKey = (issuer/resource-context, JWK-thumbprint, proof.jti)

if proof.iat is outside the valid time window:
    reject
if required nonce cannot be verified:
    reject
if !replayStore.putIfAbsent(replayKey, appropriate_TTL):
    reject  // proof jti was already accepted previously

accept proof after token, signature, and binding checks have PASSED
~~~

The pseudocode illustrates only the anti-replay part; in real implementations, the order of checks must be managed to prevent invalid requests from exhausting cache memory or pre-claiming a legitimate request's `jti`. **The `jti` retention TTL must cover the entire window during which the proof could still be accepted**, including clock skew; if the TTL is too short, a proof can be replayed after the `jti` record disappears while `iat` is still valid.

### 4.5. What Is a DPoP Nonce Used For?

A server can require the client to use a server-issued nonce to limit how early proofs can be pre-generated, reduce the impact of clock skew, or enforce proof freshness. When the server responds with a challenge requiring a nonce, the client must **generate a new proof** containing the received nonce and resend the request per retry policy. The authorization server and resource server may have **separate nonces**; do not assume an AS nonce works at an RS.

A nonce is not a private key. A party holding both the token and the ability to sign proofs can still answer a nonce challenge; the server must not treat a nonce as authentication replacing signatures and token binding.

## 5. mTLS Certificate-Bound Tokens: Binding to the TLS Connection

With **mutual TLS**, both client and server participate in TLS authentication; the client presents a certificate and proves control of the corresponding private key during the handshake. The authorization server can issue an access token containing **`cnf.x5t#S256`** matching the client certificate's thumbprint. When the client brings the token to the RS over mTLS, the RS compares the certificate used on the connection with the bound value.

~~~mermaid
sequenceDiagram
    participant C as Client with certificate and private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: mTLS connection + token request
    AS->>AS: Verify certificate and binding info
    AS-->>C: Access token with cnf.x5t#S256
    C->>RS: mTLS connection + access token
    RS->>RS: Verify token and certificate at TLS
    RS->>RS: Compare TLS certificate thumbprint with cnf
    RS-->>C: Allow if all checks pass
~~~

Distinguish clearly:

- **mTLS client authentication:** how the client authenticates to the authorization server using a certificate, depending on configuration and client type.
- **Certificate-bound access token:** ensuring an access token can only be used when presented alongside the appropriate certificate/key at the resource server.

The two features can be used together but **are not automatically equivalent**. Using mTLS at the token endpoint **does not guarantee** that the resource server checks `cnf` during API calls.

Especially in architectures where an **API gateway or reverse proxy** terminates TLS, backend services often do not see the client certificate directly. The gateway must verify mTLS and forward the verified identity/certificate over a **trusted internal channel**; services must not trust headers like `X-Client-Cert` set directly by external callers. Without reliable forwarding and verification, token binding can be bypassed at the resource server.

Renewing or replacing a certificate can change its thumbprint. Old access tokens bound to the old certificate may not work with the new certificate. The system must plan for token re-issuance, certificate rollouts, and safe revocation rather than disabling thumbprint checks to avoid disruption.

## 6. DPoP vs. mTLS: Choosing the Right Mechanism

| Criterion | DPoP | mTLS Certificate-Bound |
|---|---|---|
| Proof of possession | JWT proof signed with private key, sent in HTTP header | Private-key possession proved during TLS handshake |
| Typical binding | JWK thumbprint `cnf.jkt` | Certificate thumbprint `cnf.x5t#S256` |
| Typical environments | Public clients, browser/native apps, or where end-to-end mTLS is hard to manage | Backend-to-backend, certificate-managed infrastructure |
| Additional anti-replay | `iat`, `jti`, `nonce`, and a used-proof store | Depends on mTLS checks per connection; no DPoP proof `jti` |
| Infrastructure to manage | Client keys, proof verifier, replay store, nonce if used | PKI/certificates, certificate lifecycle, TLS/gateway setup |
| Implementation risks | Skipping `ath` or `cnf`, unsynchronized `jti` cache, wrong `htu` | TLS termination losing proof, missing `cnf` check, cert rotation |

Neither mechanism solves every problem. Choose based on client type, where keys are managed, the network path to the RS, ability to enforce checks at every entry point, and operational requirements.

## 7. Refresh Token Binding and Relationship to Rotation

Refresh tokens are especially sensitive because they allow clients to keep obtaining new access tokens over a long period. Per **OAuth 2.0 Security Best Current Practice (RFC 9700)**, refresh tokens issued to **public clients** must be protected by **sender-constraining or refresh token rotation** to prevent or detect use of stolen tokens.

The two mechanisms have complementary goals:

- **Sender-constraining** blocks exchanging a refresh token when the caller cannot prove possession of the bound key/certificate.
- **Rotation** issues a new refresh token on each use and invalidates the old one; when an old token is presented again, the AS can detect reuse via token-family state.

Example:

~~~text
Session S: RT0 bound to key K
Client + Kpriv uses RT0 ---> RT1 bound to K

Attacker steals RT1 without Kpriv:
  sends RT1 + proof using key K2 ---> rejected due to binding mismatch

Attacker steals both RT0 and Kpriv:
  can create valid proof ---> sender-constraining alone is insufficient
  rotation + USED state/token family helps detect reuse
~~~

If a refresh token is bound via DPoP, the token endpoint must verify a proof signed by the **same key bound to the refresh token** when handling the refresh grant. The proof at the token endpoint has **`htm`/`htu`** matching the token endpoint; the **`ath`** field is required for access tokens when calling resource servers and should not have the access-token `ath` formula blindly applied to refresh tokens. If the refresh token is mTLS-bound, the AS checks that the active client certificate matches the stored binding.

The new token must maintain the appropriate binding to the policy-permitted key/certificate. Do not downgrade a bound refresh token to a bearer refresh token just because the client omitted proof of possession on the next refresh.

**When a client loses its private key**, e.g., the app is reinstalled or the key is deleted, a refresh token bound to that key can generally no longer be used. Valid recovery requires repeating authorization/login or a strongly authenticated rebind workflow per policy. Avoid letting a client self-assert "the old key was lost" to switch a token to another key without re-proving authorization.

## 8. Resource Server Verification Algorithm

The pseudocode below outlines the required pipeline when implementing **DPoP-bound access tokens** in a Java service. This is an instructional algorithm, not copy-pasteable production API code:

~~~text
authorizeHttpRequest(req):
    token = requireAuthorizationHeaderWithScheme("DPoP")
    claims = verifyJwtOrIntrospect(token)

    require claims.active
    require validIssuer(claims.iss)
    require validAudience(claims.aud, THIS_RESOURCE_SERVER)
    require validLifetime(claims.exp, claims.nbf)
    require sufficientScopesAndPermissions(claims, req)
    require claims.cnf.jkt exists

    proof = parseDpopHeader(req.header("DPoP"))
    require proof.header.typ == "dpop+jwt"
    require allowedAsymmetricAlgorithm(proof.header.alg)
    require isPublicJwk(proof.header.jwk)
    require verifySignature(proof, proof.header.jwk)

    require proof.htm == req.method
    require canonicalHtu(proof.htu) == canonicalTargetUriWithoutQuery(req)
    require proof.iat within acceptedTimeWindow
    require proof.ath == base64url(sha256(asciiBytes(token)))
    require proof.nonce valid if resource server issued a nonce challenge

    keyThumbprint = jwkSha256Thumbprint(proof.header.jwk)
    require constantTimeEqual(keyThumbprint, claims.cnf.jkt)

    require replayStore.markIfNew(
        key = (THIS_RESOURCE_SERVER, keyThumbprint, proof.jti),
        ttl = fullProofAcceptanceWindow
    )

    return ALLOW
~~~

Checks must run on the **actual request values arriving at the protection point**. If a gateway rewrites host/scheme/path, configure clear URI canonicalization and trust forwarding metadata only from trusted proxies; otherwise `htu` may be validated inaccurately or exploited.

In Java/Spring Security, standard JWT/OAuth scope validation capabilities **do not mean** the system enforces all DPoP proof, `cnf` binding, and replay checks. Verify the exact behavior of the library/extension in use; enforcement across the gateway, filter chain, and internal services must be consistent.

For **opaque access tokens**, `cnf` must come from a trusted introspection result. Never skip binding checks merely because the RS cannot parse the token itself.

## 9. Attack Scenarios and Protection Boundaries

| Scenario | Expected Outcome |
|---|---|
| Attacker holds only a DPoP-bound access token | Rejected because they cannot sign a proof with the bound key |
| Attacker holds the token and an already-used proof P1 | Rejected because `jti` of P1 is already recorded |
| Attacker holds the token and a proof P1 that has not reached the RS yet | A race to submit first can happen; DPoP does not prove "user intent" |
| Attacker holds both the token and the private key | Can generate new proofs; intrusion detection, revocation, key protection, and least privilege are required |
| XSS runs inside a web app with a non-exportable WebCrypto key | Can still abuse the app to sign proofs/send requests despite key non-exportability |
| Proof signed for `GET /v1/orders` is used for `POST /v1/orders` | Rejected due to `htm` mismatch |
| Proof signed for `api.example.test` is used for `api.other.test` | Rejected due to `htu` mismatch |
| Proof uses access token AT1 while `Authorization` contains AT2 | Rejected due to `ath` mismatch |
| Gateway drops mTLS certificate info or trusts caller-supplied headers | Risk of breaking binding; trust architecture must be fixed |
| AS/RS verifies JWT signature but ignores `cnf` | Token is treated as bearer, defeating binding |

DPoP protects well against **token leakage without private key exposure**. It does not make a request completely safe if the client host is compromised, the key is exposed, or a valid signed request is intercepted before reaching the RS. mTLS has similar limits if the certificate/private key is exposed or abused.

## 10. Key Protection and Operations

### 10.1. Client Key Management

- Generate keys using a cryptographic RNG and supported asymmetric algorithms; the private key **must never appear inside the DPoP proof JWT**.
- On mobile devices, prefer Android Keystore / iOS Keychain or hardware-backed key protection where appropriate. On the web, WebCrypto with non-exportable keys can be used, but XSS protection and guards against abused signing calls remain necessary.
- On backends, store private keys/certificates in a keystore, secret manager, KMS/HSM, or equivalent key-management system; restrict access and log operations.
- Define a key lifecycle: generation, token issuance, storage, key rotation, recovery, revocation, and device loss. Rotating keys may require **reissuing tokens with the new binding**.
- Do not log raw tokens, private JWKs, sensitive signed payloads, or full HTTP `Authorization`/`DPoP` headers. If forensics require correlation, store fingerprints/hashes and metadata per policy.

### 10.2. Anti-Replay State and Logging

Operational data to collect includes: `client_id`, issuer, resource identifier, token type, binding type, truncated or hashed key thumbprint, request ID, timestamp, rejection reason, nonce challenge rate, and replay-store health. Never store raw secrets.

Monitor:

- **`dpop_proof_replayed`**: `jti`/proof already used.
- **`dpop_binding_mismatch`**: proof signing key differs from `cnf.jkt`.
- **`dpop_ath_mismatch`** or **`dpop_htu_htm_mismatch`**: proof does not match token or request.
- **`mtls_certificate_binding_mismatch`**: certificate differs from the token's `cnf`.
- **`dpop_nonce_required/invalid`** and replay-store errors in multi-instance deployments.

Binding failures should return appropriate authentication/authorization errors per OAuth/DPoP; do not expose full thumbprints, token contents, or internal structures to callers. If proof, replay, or mTLS verification encounters an infrastructure failure, protected APIs must not silently fall back to Bearer authentication.

### 10.3. Essential Test Suite

1. **Valid:** token bound to key K1, proof signed by K1, accurate method/URI/`ath` → allowed if claims/scopes match.
2. **Wrong key:** proof signed by K2 while token is bound to K1 → rejected.
3. **Missing proof:** sending the token without a `DPoP` header → rejected.
4. **Reused proof:** resending the same `jti` within the acceptance window → rejected.
5. **Concurrent:** two instances receive the same proof/`jti` → accepted at most once.
6. **Wrong method/URI:** `htm` or `htu` differs from request → rejected.
7. **Wrong access token:** `ath` does not correspond to the presented token → rejected.
8. **Time and nonce:** `iat` too old or too far in the future, or wrong nonce when required by the server → rejected.
9. **JWT/opaque:** both token validation paths retrieve and enforce bindings properly.
10. **Refresh grant:** a refresh token sender-constrained to K1 cannot be exchanged with K2; if rotation is enabled, the binding carries over to the new token.
11. **mTLS:** the same access token with the right certificate is accepted; a different certificate or lost proof at a proxy is rejected.
12. **Baseline token checks:** a token with wrong issuer, audience, `exp`, scope, or revoked state does not pass merely because the proof/certificate is valid.

When testing, include replay cases across **multiple nodes** and **service restarts** to verify that the cache or datastore genuinely preserves blocking throughout the required time window.

## 11. Common Misconceptions

**"Once a DPoP proof is signed, validating the access token is unnecessary."** False. DPoP proves key possession; the token must still be valid, match the audience and scope, and satisfy authorization policy.

**"A signed JWT access token is enough to stop replay."** False. A JWT signature does not require the sender to hold a client private key and does not verify that a proof has not been reused.

**"Having `cnf` in a JWT means it is already secure."** False. The resource server must verify `cnf` against proof of possession at every point of use.

**"Having `iat` removes the need for `jti`/replay cache."** False. While `iat` remains within the acceptance window, a proof can be sent multiple times without proper reuse checks.

**"A nonce replaces all replay checks."** False. A nonce is just one freshness control; the server still must check proof conditions, token binding, and anti-reuse per the deployment model.

**"A non-exportable key means the application cannot be abused."** False. Malware or XSS can instruct the application to sign requests while it is running.

**"mTLS client authentication automatically makes every token certificate-bound."** False. The AS must issue the binding and the RS must verify the binding against the actual connection's certificate.

## 12. Self-Check

1. Why can a JWT access token with a valid signature still be replayed at a resource server?
2. What is the difference between **`cnf.jkt`** in an access token and **`jwk`** in a DPoP proof?
3. What role does the **`ath`** field play when an access token is sent to a resource server?
4. Why are **`jti`** and an anti-replay store needed if a DPoP proof already contains **`iat`**?
5. Why does terminating mTLS at a reverse proxy create a requirement to protect certificate metadata forwarded to backend services?
6. What does sender-constraining refresh tokens add to refresh token rotation?
7. If a client loses key K1 while still holding a token bound to K1, why can't it simply use key K2 to refresh?
8. When an access token is stolen together with its corresponding private key, what impact-limiting measures remain?

**Takeaway:** Preventing replay with sender constraining requires **a valid token**, **a trusted binding**, **proof of key/certificate possession at the time of use**, and **proof freshness/anti-replay checks when required by the mechanism**. DPoP, mTLS, and refresh token rotation have complementary goals and must be combined according to your system's trust model.

## References

- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proofs, `htm`/`htu`/`iat`/`jti`/`ath` claims, nonces, DPoP tokens, and replay checks.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and `cnf.x5t#S256`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting access/refresh tokens, sender-constraining, and rotation.
- **RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs):** confirmation claim (`cnf`) definition.
- **RFC 7662 — OAuth 2.0 Token Introspection:** obtaining trusted metadata for opaque tokens.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing public key thumbprints for binding verification.
