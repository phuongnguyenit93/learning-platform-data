# DPoP and Proofs Bound to Client Keys

**Demonstrating Proof of Possession (DPoP)** is an OAuth 2.0 mechanism that binds an access token to a key pair held by the client. When calling the token endpoint or a resource server, the client generates a fresh DPoP proof for the request and signs it with its private key. The recipient verifies the signature, public key, HTTP method, URI, timestamp, and bindings to the access token. Consequently, stealing an access token alone is insufficient to use it from another client lacking the corresponding private key.

DPoP is an application-layer **sender-constrained token** mechanism. It adds proof of key possession for each HTTP request, whereas standard bearer tokens only require the sender to hold the token string. DPoP does not replace TLS, PKCE, access token validation, audience, scope, or API authorization. If an attacker compromises the client runtime or can use the private key to sign proofs, DPoP can no longer prevent client impersonation.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, DPoP helps reduce token theft and replay risks across web, mobile, and service applications. This lesson explains how proofs are constructed, how the Authorization Server (AS) binds tokens to keys, how the Resource Server verifies proofs, and what limitations to understand during deployment. The content is general and does not depend on Java, Spring, or Spring Security.

## 1. Bearer Tokens vs. Sender-Constrained Tokens

With a bearer access token, any party possessing the token string can attempt to use it while it remains valid. If the token leaks through logs, browser storage, crash reports, proxies, or a compromised device, an attacker can send it to the API.

Sender-constrained tokens require the caller to additionally prove possession of a key or credential bound to the token. DPoP uses a public/private key pair at the HTTP layer; mTLS uses a client certificate within the TLS connection.

| Characteristic | Bearer Token | DPoP-Bound Token | mTLS-Bound Token |
|---|---|---|---|
| Proof When Calling API | Holds token | Holds token and proof signed with private key | Holds token and client certificate in TLS |
| Binding | Token holder | Public key thumbprint | Client certificate |
| Per-Request Proof | No | Fresh DPoP proof | Client authentication at TLS connection layer |
| Best Suited For | Environments where bearer risk is acceptable | Browsers, mobile, native apps, and services able to hold keys | Systems with PKI/certificates and TLS control |
| Remaining Risk | Stolen token can be reused | Key/runtime compromise; proof abuse if replay checks are weak | Private key/certificate compromise or misconfigured TLS termination |

DPoP is particularly useful when binding tokens to keys without requiring client certificates at the TLS layer. It does not encrypt the token itself and does not render the token useless if an attacker controls the proof-signing environment.

## 2. Components of DPoP

A DPoP implementation has the following core components:

- **DPoP key pair:** the client generates a private key and a public key. The private key stays on the client; the public key is included in the DPoP proof.
- **DPoP proof:** a JWT signed with the private key for a specific HTTP request.
- **Key thumbprint:** an identifier computed from the public JWK, typically per RFC 7638.
- **DPoP-bound access token:** an access token carrying a `cnf.jkt` claim pointing to the public key's thumbprint.
- **Nonce (if applicable):** a value issued by the AS or resource server so the proof must be bound to a recent challenge.
- **Replay detection:** a mechanism to detect previously used `jti` values or proofs.

The client creates a key pair per session/application or according to key management policies. The AS binds the token to the corresponding public key. When the client calls an API, the resource server verifies the proof and compares its thumbprint against `cnf.jkt` in the access token.

## 3. Structure of a DPoP Proof JWT

A DPoP proof is a JWT signed using an asymmetric algorithm. The protected header typically contains:

| Header | Meaning |
|---|---|
| `typ` | Must be `dpop+jwt` |
| `alg` | Asymmetric signature algorithm allowed by the profile; `none` or HMAC must not be accepted for DPoP proofs |
| `jwk` | Client's public JWK used to verify the signature; must not contain private key material |

The payload typically contains these claims:

| Claim | Meaning |
|---|---|
| `jti` | Unique ID of the proof, supporting replay detection |
| `htm` | HTTP method of the request, e.g., `GET`, `POST` |
| `htu` | Target HTTP URI of the request, excluding query and fragment |
| `iat` | Timestamp when the proof was created |
| `nonce` | Nonce issued by the AS/resource server if required by the endpoint |
| `ath` | Hash of the access token when the proof is sent with an access token to a resource server |

Illustrative header and payload example:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_COORDINATE",
    "y": "PUBLIC_Y_COORDINATE"
  }
}
```

```json
{
  "jti": "proof-unique-id-7f93a1",
  "htm": "GET",
  "htu": "https://api.example.org/orders/123",
  "iat": 1796374800,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
```

This is a structural example, not a signed proof. The public JWK contains only the public portion of the key. The client must keep the private key out of the payload/header. A fresh proof must be generated for each request; do not cache a proof and reuse it across multiple requests.

### Meaning of `htu`

`htu` represents the target URI of the request according to DPoP rules, stripping the query string and fragment. For example:

```text
Request URL: https://api.example.org/orders/123?expand=items#section
DPoP htu:    https://api.example.org/orders/123
```

The resource server must compare `htu` with the actual request URI using the normalization rules in RFC 9449. Do not rely on an arbitrary client-supplied URL string to determine the resource. Because queries are excluded from `htu`, DPoP does not protect the integrity of query parameters or request bodies; TLS and business validation remain necessary.

### Meaning of `ath`

When a DPoP proof is sent to a resource server alongside an access token, `ath` binds the proof to that specific access token. The value is computed as the unpadded Base64URL encoding of the SHA-256 hash of the ASCII representation of the access token:

```text
ath = BASE64URL(SHA-256(ASCII(access_token)))
```

If the proof is sent to the token endpoint in a token request, the `ath` claim is not used in the same way as in a resource server request because no access token is being presented in that manner. The client must follow each endpoint's rules.

## 4. General Workflow: Key Generation and Obtaining a DPoP-Bound Access Token

The client generates a key pair before requesting a token. With the Authorization Code Flow, the client can send `dpop_jkt` in the authorization request to bind the authorization code to the public key's thumbprint. When exchanging the code at the token endpoint, the client sends a DPoP proof signed with the corresponding private key. The AS verifies the proof and binding, then issues an access token containing `cnf.jkt`.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>C: Generate DPoP key pair and compute JWK thumbprint
    C->>AS: Authorization request + dpop_jkt + PKCE
    AS->>AS: Bind authorization code to client/key per policy
    AS-->>C: Authorization code via redirect
    C->>C: Generate DPoP proof for token endpoint
    C->>AS: Token request + code_verifier + DPoP proof
    AS->>AS: Verify proof and key binding
    AS-->>C: Access token token_type=DPoP, cnf.jkt
    C->>C: Store token and keep private key secure
    C->>C: Generate fresh proof for API request
    C->>API: Authorization: DPoP + DPoP proof
    API->>API: Verify token, proof, ath, htm, htu, nonce
    API-->>C: API response if policy allows
```

`dpop_jkt` lets the AS know in advance which public key the client will use to prove possession at the token endpoint. If the AS supports this binding, the key thumbprint in the authorization request must match the key in the DPoP proof during code exchange. PKCE must still be used independently to protect against authorization code interception.

## 5. Generating a DPoP Key Pair and Thumbprint

The client generates an asymmetric key pair matching a DPoP algorithm supported by the AS/resource server. The private key is used to sign proofs; the public key is represented as a JWK and placed in the protected header.

### Key Protection Requirements

- The private key must never be sent to the AS, resource server, analytics, or logs.
- Do not embed shared private keys in source code or binaries.
- On mobile, prefer Keychain/Keystore or hardware-backed keys when supported by the platform.
- On servers, consider KMS/HSM or a secret/key vault with restricted signing permissions.
- In browsers, evaluate XSS risks and the ability of same-origin scripts to use the key even if it is non-extractable.
- Do not share the same private key across unrelated clients.
- Define procedures for key rotation, session revocation, and handling lost devices.

A JWK thumbprint per RFC 7638 is computed from a canonicalized subset of JWK members according to the thumbprint rules. For DPoP, the public key's thumbprint value is placed in the `cnf.jkt` claim of the access token. Do not hash the raw JWK JSON with arbitrary field ordering yourself; use a JOSE library that supports standard JWK thumbprints.

### How Long Should a Key Live?

A key must remain valid long enough to use the tokens bound to it. If the client loses the private key, bound tokens cannot be validly used with a different new key. The client generally needs to perform a new authorization/token issuance flow to receive a token bound to the new key. Do not silently swap keys and continue sending the old token.

## 6. DPoP in the Authorization Code Flow

With the OIDC Authorization Code Flow, the client generates a DPoP key prior to redirecting. If the AS supports the `dpop_jkt` parameter, the client sends the public key's thumbprint in the authorization request. The AS can bind the authorization code to that key.

Abbreviated authorization request example:

```http
GET /authorize?
  response_type=code&
  client_id=mobile-client&
  redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=PKCE_CHALLENGE&
  code_challenge_method=S256&
  dpop_jkt=PUBLIC_JWK_THUMBPRINT HTTP/1.1
Host: id.example.org
```

Here:

- `code_challenge` binds the authorization code to the PKCE verifier.
- `dpop_jkt` declares the public key the client intends to use for DPoP proofs.
- `state` links the callback to the login transaction.
- `nonce` binds the ID token to the OIDC authentication request.

These parameters address distinct risks. Do not omit PKCE just because DPoP is present, and do not omit `state`/`nonce` just because the token is key-bound.

## 7. Sending a DPoP Proof to the Token Endpoint

When exchanging an authorization code for a token, the client sends a DPoP proof in the `DPoP` header. The proof sets `htm` to `POST` and `htu` to the token endpoint. The AS verifies the signature using the public JWK inside the proof, checks that the thumbprint matches `dpop_jkt` if bound during the flow, and applies nonce/replay policies.

Illustrative request example:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
DPoP: SIGNED_DPOP_PROOF_JWT

grant_type=authorization_code&
client_id=mobile-client&
code=AUTHORIZATION_CODE&
redirect_uri=com.example.app%3A%2F%2Foauth2redirect&
code_verifier=ORIGINAL_PKCE_VERIFIER
```

The token response may look like:

```json
{
  "access_token": "REDACTED_DPOP_BOUND_ACCESS_TOKEN",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "REDACTED_REFRESH_TOKEN"
}
```

This response format is illustrative. When the AS issues a DPoP-bound access token, it must bind the token to the public key thumbprint, usually via the `cnf.jkt` claim if the access token is a JWT. The client must inspect `token_type` per the AS contract and use the `DPoP` scheme when presenting the token to a resource server.

## 8. The `cnf.jkt` Claim in the Access Token

A DPoP-bound JWT access token can include the `cnf` confirmation claim with a `jkt` member:

```json
{
  "iss": "https://id.example.org",
  "sub": "user-123",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read",
  "exp": 1796375700,
  "cnf": {
    "jkt": "THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

`cnf.jkt` identifies the public key for which the client must prove possession. The resource server computes the thumbprint from the public JWK in the DPoP proof and compares it with the value in the token. If they do not match, it rejects the request.

For opaque access tokens, the resource server can obtain binding information through an introspection response depending on AS capabilities. Whether the token is a JWT or opaque, the resource server must verify the binding according to the deployed profile.

## 9. Calling the Resource Server with a DPoP-Bound Access Token

Every API request requires a fresh DPoP proof. The client sends the access token using the `DPoP` authorization scheme and the proof in the `DPoP` header.

Example:

```http
GET /orders/123 HTTP/1.1
Host: api.example.org
Authorization: DPoP DPOP_BOUND_ACCESS_TOKEN
DPoP: SIGNED_DPOP_PROOF_FOR_THIS_REQUEST
```

The proof must bind to the current request:

- `htm` matches the HTTP method, e.g., `GET`.
- `htu` matches the target URI per DPoP rules.
- `iat` falls within the accepted time window.
- `jti` is a unique value for this proof.
- `ath` is the hash of the access token being sent.
- `nonce` matches the latest nonce if required by the resource server.
- The public key thumbprint matches `cnf.jkt` in the access token.

A new proof must be generated for each request, including retries. Do not reuse the same proof across two different requests or for the same request retried after the proof was already consumed.

## 10. Verification Flow at the Resource Server

The resource server must verify the access token and the DPoP proof as two related but independent layers.

### Access Token Verification Steps

1. Verify the signature or introspection against a trusted issuer.
2. Validate `iss`, `aud`, `exp`, `nbf`, token type, and required claims.
3. Confirm it is a DPoP-bound token per the token profile and carries a confirmation key binding.
4. Extract `cnf.jkt` or binding metadata from introspection.

### DPoP Proof Verification Steps

1. Require the `DPoP` header and a JWT proof.
2. Check `typ=dpop+jwt`.
3. Check that `alg` is in the asymmetric algorithm allowlist; reject `none` and unsuitable algorithms.
4. Parse the public JWK from the header, validate key structure/type, and verify the proof signature.
5. Compute the JWK thumbprint and compare it with `cnf.jkt`.
6. Check that `htm` matches the actual method.
7. Check that `htu` matches the actual request URI under RFC 9449 normalization.
8. Check that `iat` is within the allowed window.
9. Check that `jti` has not already been used in the replay cache.
10. Check that `ath` matches the sent access token.
11. Check `nonce` if the server has issued or requires a nonce.
12. Only after these checks pass, proceed to enforce scope and resource authorization.

```mermaid
flowchart TD
    A[Receive request with DPoP token and proof] --> B[Verify access token]
    B --> C{Token valid with cnf.jkt?}
    C -- No --> X[401 invalid_token]
    C -- Yes --> D[Parse proof, check typ and alg]
    D --> E[Verify signature with public JWK]
    E --> F[Compute thumbprint and compare with cnf.jkt]
    F --> G[Check htm, htu, iat, and ath]
    G --> H[Check nonce and jti/replay cache]
    H --> I{Proof valid?}
    I -- No --> Y[401 invalid_dpop_proof]
    I -- Yes --> J[Check scope and object policy]
    J --> K{Authorized?}
    K -- No --> Z[403 Forbidden]
    K -- Yes --> L[Execute API]
```

Do not verify the proof while skipping the access token, and do not verify the access token while skipping the proof. A DPoP-bound token may only be used with proper key binding.

## 11. Nonces and the `use_dpop_nonce` Challenge

The AS or resource server can require clients to use a server-issued nonce. A nonce ties the proof to a recent server-generated challenge, reducing an attacker's ability to pre-generate proofs or replay old proofs over an extended period.

A typical flow:

1. The client sends a request with a DPoP proof lacking a nonce.
2. The server returns a `use_dpop_nonce` error and a `DPoP-Nonce` header containing the required nonce.
3. The client generates a new proof, inserting the nonce into the `nonce` claim.
4. The client resends the request with the new proof.
5. The server verifies the nonce and processes the request if all other checks pass.

Challenge response example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_GENERATED_NONCE
```

The client must not reuse the old proof by merely changing a header. It must sign a brand-new DPoP proof with a new `jti` and the issued nonce. Nonces may be issued at the token endpoint or resource server; the client must manage nonces per server/endpoint and avoid mistakenly using a nonce from another origin.

### Nonce Management

- Nonces must be unpredictable and have an appropriate lifetime.
- The server must verify that the nonce belongs to the right server/realm and is still valid.
- The client stores nonces scoped to the appropriate endpoint/issuer/resource.
- Upon receiving a new nonce, the client updates its state and generates a fresh proof.
- Do not share nonces globally across all ASes/APIs.
- If a nonce expires or becomes invalid, the client handles the new challenge within a bounded retry limit.

A nonce is one layer of replay defense; the server must still validate `jti`, `iat`, method, URI, and token binding per the profile.

## 12. Replay Protection for DPoP Proofs

A DPoP proof is a signed JWT, but a valid signature does not automatically make a proof one-time use. An attacker can copy a proof from a request and attempt to resend it within the accepted `iat` window. Resource servers or ASes need replay detection per policy.

### `jti` and the Replay Cache

Each proof needs a unique `jti`. The server can construct a replay key from the thumbprint, issuer/endpoint, and `jti`:

```text
replay_key = dpop_jkt || endpoint_context || jti
```

The server uses an atomic operation to record a used proof. If the key already exists, it rejects the proof. The TTL must cover the entire time window during which a proof could be accepted, including clock skew.

In multi-instance environments, the replay cache must be shared or maintain consistency. Per-node local caches can allow the same proof to be accepted by another node. Cache size and request rates must be bounded to prevent DoS.

### DPoP Nonce and `jti` Complement Each Other

A nonce proves the proof was created after the client received a server challenge. `jti` detects the same proof being resent. `iat` limits the age of the proof. `htm`, `htu`, and `ath` bind the proof to the request/token. Combined, these checks provide much stronger replay resistance than signature verification alone.

## 13. Actual URI, Reverse Proxies, and `htu`

A system may sit behind a CDN, load balancer, or reverse proxy. The client calls the public URL `https://api.example.org/orders`, while the backend sees an internal connection such as `http://service-12:8080/orders`. If the resource server compares `htu` against the internal URL without knowing the external URL, valid proofs will be rejected. Conversely, trusting client-supplied `X-Forwarded-Host` headers creates a vulnerability.

Best practices:

- Determine the external scheme/host/port from trusted proxy configuration.
- Trust forwarded headers only from authenticated and normalized proxies.
- The outermost proxy must strip client-supplied forwarded headers before adding its own values.
- Compare `htu` using RFC 9449 URI rules rather than writing loose prefix matching rules.
- Exclude query strings and fragments from `htu`; DPoP strips them by standard.
- Do not normalize paths in a way that merges two distinct URIs if the profile forbids it.
- Test edge cases involving default ports, percent-encoding, paths, and proxy rewrites.

DPoP does not bind the query string or request body. TLS still protects the entire HTTP request in transit; the API must still validate queries/bodies against schemas and business authorization rules.

## 14. DPoP with Refresh Tokens

If the AS issues a refresh token alongside a DPoP-bound access token, the refresh token must also be protected per AS policy. RFC 9449 recommends that the AS bind refresh tokens to the DPoP key used to obtain them. When refreshing, the client sends a new DPoP proof to the token endpoint using the same bound key.

This reduces the chance that an attacker who steals only the refresh token can use it from another client. However, refresh token rotation and reuse detection still serve distinct roles. DPoP key binding does not replace rotation, expiration, revocation, or token storage protection.

If a client loses its key, it cannot prove possession for the bound refresh token. Do not try to migrate a refresh token to a new key by swapping proofs. The client requires a new authorization flow or a recovery flow published by the AS.

## 15. DPoP Across Grants and Client Types

DPoP can be used across multiple OAuth flows if supported by the AS:

| Context | Usage |
|---|---|
| Authorization Code + PKCE | Client sends `dpop_jkt` in the authorization request if the AS supports binding; uses proof at the token endpoint |
| Refresh Token Grant | Sends a fresh DPoP proof; AS validates refresh token key binding per policy |
| Client Credentials | Confidential clients can use a DPoP key to bind access tokens to a workload |
| Mobile/Native App | Store private key in OS secure storage; use system browser for login |
| SPA/Browser | Use Web Crypto if appropriate, though same-origin XSS can invoke signing operations even if keys are non-extractable |
| Backend Service | Keep keys in KMS/HSM or secret store; scope signing permissions per workload |

DPoP does not turn a public client into a confidential client. Mobile apps/SPAs still cannot protect shared client secrets. DPoP proves possession of a key; it does not grant the ability to hold a secret in the confidential-client sense.

## 16. DPoP Compared to mTLS

Both DPoP and mTLS bind tokens to key material, but they operate at different layers.

| Criterion | DPoP | mTLS |
|---|---|---|
| Operating Layer | HTTP/application layer | TLS layer |
| Proof | JWT proof signed per request | Client certificate in TLS handshake |
| Access Token Binding | JWK thumbprint in `cnf.jkt` | Certificate thumbprint/confirmation per mTLS profile |
| Client Environment | Suitable for browsers/native/services capable of signing proofs | Requires client certificate management and TLS stack control |
| Reverse Proxy | Must preserve external URI/method context to verify proofs | Must preserve/delegate certificate identity across TLS termination |
| Operations | Nonces, proof signing, replay cache, and key lifecycle | PKI, certificate issuance, renewal, and revocation |
| Limitations | Query/body not covered by proof; key/runtime compromise remains a risk | Certificate/private key compromise; TLS termination can strip binding |

Choose based on architecture and key management capabilities. DPoP is not a total replacement for mTLS; a system can support both for different client types.

## 17. Limitations and Residual Risks

DPoP reduces the risk of an isolated stolen token, but it does not solve everything:

- **Private key exposure:** an attacker with both the token and matching key can forge valid proofs.
- **Runtime compromise:** an attacker can force the application to sign proofs or invoke non-extractable keys via signing APIs.
- **XSS in SPAs:** same-origin scripts can invoke Web Crypto to sign proofs and send requests using the user's session.
- **Proof replay race:** if a proof is intercepted before reaching the server and the replay cache is weak, an attacker might submit it ahead of the legitimate client.
- **Query/body not bound:** `htu` strips queries/fragments and DPoP does not hash the request body; TLS and API validation remain mandatory.
- **URI/proxy mismatch:** misconfigured `htu` handling can reject valid requests or validate against the wrong target.
- **Nonce/replay cache outage:** if the server skips checks when the cache fails, replay protection degrades.
- **Tokens still need authorization:** key possession does not prove the subject has permission to read/modify a specific object.
- **Runtime token exfiltration:** DPoP does not stop malware from using the application as a signing oracle.

Therefore, TLS, XSS/CSRF protections, short access token lifetimes, audience restrictions, least-privilege scopes, token revocation, and object-level authorization remain essential.

## 18. Common Pitfalls When Implementing DPoP

| Mistake | Consequence | Mitigation |
|---|---|---|
| Sending a DPoP-bound token with the `Bearer` scheme | The resource server does not receive the proof binding per the profile | Use `Authorization: DPoP` and the proof header |
| Reusing the same proof across requests | Replays may be accepted if the server fails to detect them | Generate a fresh proof and fresh `jti` for every request |
| Omitting `ath` when calling APIs | The proof is not bound to the specific access token | Compute `ath` from the access token on resource requests |
| Not checking `cnf.jkt` | The token can be used with a different key | Compare the proof thumbprint against the confirmation claim |
| Trusting the public JWK without verifying the signature | Tampered headers can forge proofs | Verify signature using the public JWK and an algorithm allowlist |
| Accepting `alg=none` or unsuitable HMAC algorithms | Forged proofs bypass verification | Permit only configured asymmetric algorithms |
| Comparing `htu` by prefix | Different URIs could be treated as the same target | Compare strictly per RFC 9449 URI rules |
| Trusting client-supplied `X-Forwarded-Host` | Attackers can manipulate the URI used for comparison | Trust only configured proxies and normalize headers |
| Skipping `iat` checks | Old proofs remain acceptable for too long | Bound proof age and synchronize clocks |
| Lacking a distributed replay cache | Proofs can be replayed across different nodes | Use a shared replay store or consistent routing |
| Using a nonce from API A for API B | Nonce sent to wrong server/context | Partition nonces by AS/resource server |
| Storing private keys in source/binaries | Keys can be extracted and used for impersonation | Use OS secure storage, KMS/HSM, and minimal signing permissions |
| Assuming DPoP replaces TLS | Request data/bodies can be eavesdropped or altered | Require HTTPS/TLS and verify server certificates |
| Assuming DPoP replaces authorization | A client with a key can still request unauthorized objects | Enforce scope, tenant, ACL, and business policies |
| Rotating keys while keeping old tokens | Tokens no longer match `cnf.jkt` | Perform new authorization/token issuance with the new key |

## 19. DPoP Test Matrix

| Scenario | Expected Result |
|---|---|
| Valid proof, key thumbprint matches `cnf.jkt` | Proceed to scope and authorization checks |
| Stolen access token without private key | Cannot generate a valid proof |
| Proof signed with a different key | Reject due to thumbprint mismatch |
| `typ` is not `dpop+jwt` | Reject proof |
| Algorithm not in allowlist | Reject proof |
| `htm` has wrong method | Reject proof |
| `htu` has wrong URI | Reject proof |
| `ath` does not match access token | Reject proof |
| `iat` too old or in the future beyond skew | Reject proof |
| `jti` already seen | Reject replay |
| Missing nonce when required by server | Return `use_dpop_nonce` challenge |
| Wrong or expired nonce | Reject/challenge with new nonce per policy |
| Old proof reused on a second request | Reject replay |
| Valid DPoP proof but insufficient scope | Reject authorization, typically 403 |
| API behind proxy with external URI | `htu` accurately compared against trusted external URI per spec |
| Replay cache unavailable | Do not silently skip mandatory checks |

Testing must cover multi-instance resource servers, reverse proxies, opaque tokens/introspection if supported, refresh token binding, key rotation, and device key-loss scenarios.

## 20. Implementation Checklist

- Does the client generate its own key pair and protect the private key appropriately for the platform?
- Does the DPoP proof have `typ=dpop+jwt`, an allowlisted asymmetric algorithm, and a valid public JWK?
- Is the private key excluded from the JWK/headers/logs?
- Does the client send `dpop_jkt` in the authorization request when the AS supports code binding?
- Does the token endpoint verify the proof and key binding before issuing tokens?
- Is the access token issued with `token_type=DPoP` and confirmation `cnf.jkt`?
- Do resource requests use `Authorization: DPoP` along with a fresh proof?
- Does the proof contain valid `htm`, `htu`, `iat`, `jti`, and `ath` claims?
- Does the resource server verify the signature, key thumbprint, and `cnf.jkt`?
- Is `htu` compared against the actual URI using trusted reverse proxy configuration?
- Are nonce challenges handled with a fresh proof and bounded retries?
- Does replay detection use `jti`, atomic inserts, and a shared store across instances?
- Are refresh tokens bound to the DPoP key per AS policy?
- Does the client handle key loss/rotation via new authorization rather than reusing old tokens with a new key?
- Are TLS, audience, scope, object-level authorization, and token lifetime still independently enforced?
- Do browser/mobile threat models address XSS, malware, root/jailbreak, and signing oracles?
- Do logs avoid capturing tokens, full proofs, private keys, and sensitive nonces?
- Have replay, wrong key, wrong `ath`, wrong `htu`, nonce, proxy, and cache outage cases been tested?

## 21. Recommended Reference Standards

- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** DPoP proof format, token binding, nonces, `ath`, `cnf.jkt`, and verification procedures.
- **OAuth 2.0 – RFC 6749:** authorization framework, token endpoint, access tokens, and refresh tokens.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** authorization code protection; complements DPoP for native/public clients.
- **JSON Web Key (JWK) – RFC 7517:** public key representation in DPoP proofs.
- **JSON Web Key Thumbprint – RFC 7638:** how to compute a public JWK thumbprint.
- **JSON Web Signature (JWS) – RFC 7515:** signed JWT structure and verification rules.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting access tokens and public clients.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** alternative sender-constrained option based on TLS certificates.

DPoP binds an access token to a client's public key and requires the client to sign a proof for each HTTP request. The resource server verifies the proof, `ath`, method, URI, timestamps, nonce/replay, and thumbprint match against `cnf.jkt` before evaluating API permissions. This mechanism makes isolated stolen tokens much harder to abuse, though it still requires protecting private keys and runtimes, using TLS, restricting audience/scope, and enforcing per-resource authorization.
