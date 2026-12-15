# Token Binding: Binding Tokens to the Key Holder

## 1. Why Can a Valid Token Still Be Replayed?

In authentication and authorization systems using OAuth 2.0/OIDC, an application receives an **access token** to call APIs and sometimes a **refresh token** to obtain new access tokens. Tokens may be self-contained JWTs with claims or **opaque** strings that the Authorization Server (AS) must verify via introspection. Regardless of format, a **bearer** access token follows the rule *whoever holds the token can present it*: if stolen, it can be used from another device while still valid.

For example, the system issues a JWT with a valid signature and the right `iss`, `aud`, `exp`, and `scope`. An attacker obtains the JWT string from logs or a compromised application and replays it:

```http
GET /api/payments HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
```

The Resource Server (RS) verifies the JWT successfully, yet verifying the signature and claims **does not prove that the sender is the party to whom the token was issued**. This issue is known as the *bearer token replay* risk.

**Token binding**, broadly speaking, means tying a token to cryptographic evidence that the party presenting the token must prove at the time of the request. In modern OAuth specifications, the accurate term is **sender-constrained token** or **proof-of-possession (PoP) token**. If an attacker only possesses the token string **without the valid private key or certificate**, the RS rejects the request.

### Terminology Distinction

- **Sender-constrained access token**: the general approach, which can use mTLS or DPoP to bind a token to the sender's key or certificate.
- **TLS Token Binding Protocol** (RFC 8471 and RFC 8473): a specific protocol suite designed to bind tokens/cookies to keys within a TLS session. This is a historical concept; do not assume modern browsers support it or equate it with DPoP/mTLS.
- **Application-session token binding**, such as storing a session ID server-side or binding cookies to browser attributes or IP: can reduce risk in some contexts, but **does not itself create cryptographic proof of key possession**, and IP/User-Agent are not reliable identities.

The practical focus of this lesson is **mTLS-bound access tokens** and **DPoP-bound access tokens**.

## 2. Core Mental Model: Bearer vs. Proof of Possession

| Criterion | Bearer Access Token | Sender-Constrained Access Token |
| --- | --- | --- |
| Condition for use | Hold a valid token | Hold a valid token **and** prove possession of the key/certificate bound to the token |
| If only the token string leaks | Can be used from elsewhere before expiration/revocation | Not sufficient to call the API without valid proof |
| Checks at the RS | Signature or introspection, `iss`, `aud`, `exp`, permissions | All checks on the left **plus** PoP and bound-key verification |
| Protects against | Forged, expired, or wrong-audience tokens per enabled checks | Also protects against the scenario where the token is copied while the private key is not exposed |
| Does not guarantee | That the token cannot be stolen | That the device/key cannot be compromised, that business requests cannot be replayed, or that the token can never be abused |

These are two independent verification layers:

1. **Token validation** answers: was the token properly issued, is it still valid, and is it permitted at this API?
2. **Sender constraint** answers: has the current requester proven that it holds the key bound to the token?

A signed JWT only proves that its contents are vouched for by the AS; it **does not** automatically turn the JWT into a PoP token. Conversely, an opaque token can still be a PoP token if the AS stores the binding key information and provides it to the RS during introspection.

## 3. Token Binding Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Resource Server / API
    C->>C: Create/hold private key or mTLS certificate
    C->>A: Request token + prove key possession
    A->>A: Validate request and determine binding key
    A-->>C: Access token bound to key/certificate
    C->>R: Access token + proof of key usage
    R->>R: Verify token, aud, scope, lifetime
    R->>R: Match bound key + verify proof
    R-->>C: 200 if valid, otherwise reject
```

The binding is established **when the token is issued**; the RS must enforce it **on every request that requires protection**. If the RS only verifies the JWT/introspection and skips PoP verification, the mechanism is ineffective.

Depending on the protocol, the binding can be represented by the **`cnf`** (*confirmation*) claim in a JWT access token or an equivalent field from token introspection:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://api.example.com",
  "sub": "user-42",
  "exp": 1950000000,
  "scope": "payments:read",
  "cnf": {
    "jkt": "THUMBPRINT_CUA_KHOA_CONG_KHAI_DPOP"
  }
}
```

The `jkt` value is a **JWK Thumbprint** (RFC 7638), computed from canonicalized fields of the public JWK using SHA-256 and Base64URL encoding. It is **not** the entire public key and not an arbitrary JSON hash. For mTLS, `cnf` typically contains `"x5t#S256"`: the SHA-256 thumbprint of the DER-encoded X.509 certificate. The examples above only illustrate structure; applications must use values authenticated/issued by the AS.

## 4. DPoP: Proving Key Possession on Every HTTP Request

**DPoP (Demonstrating Proof of Possession, RFC 9449)** suits OAuth clients that need to bind tokens with an asymmetric key at the application layer. The client holds a **private key**; the AS and RS verify a short-lived JWT signed by that key, called a **DPoP proof**. The AS binds the access token to the corresponding public key (typically via `cnf.jkt`).

### 4.1. Steps

1. The client generates an asymmetric key pair using an algorithm supported by the AS (such as P-256/ES256) and keeps the private key secure.
2. When calling the token endpoint, the client creates a DPoP proof for the token endpoint's HTTP method and URL; the AS verifies the proof and binds the issued token to the public key.
3. When calling the RS, the client sends `Authorization: DPoP <access_token>` **and** a fresh `DPoP: <proof_JWT>` header signed by the bound private key.
4. The RS validates the access token, extracts the bound key, verifies the proof, and compares the proof's actual public key against the key bound to the token.
5. The RS checks that the proof is fresh, matches the method/URI, has not been replayed, and is bound to the exact access token; access is granted only when all conditions pass.

Example API request (JWT and token strings shortened):

```http
GET /v1/accounts/42?detail=brief HTTP/1.1
Host: api.example.com
Authorization: DPoP eyJhbGciOi...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIs...
```

A decoded DPoP proof JWT has the following shape:

```json
{
  "header": {
    "typ": "dpop+jwt",
    "alg": "ES256",
    "jwk": {
      "kty": "EC",
      "crv": "P-256",
      "x": "PUBLIC_KEY_X",
      "y": "PUBLIC_KEY_Y"
    }
  },
  "payload": {
    "jti": "uuid-ngau-nhien-rieng-cho-proof",
    "htm": "GET",
    "htu": "https://api.example.com/v1/accounts/42",
    "iat": 1950000000,
    "ath": "BASE64URL_SHA256_CUA_ACCESS_TOKEN"
  }
}
```

This is an illustration for learning; an actual JWT must have a valid signature. `jwk` in the header is the **public key**—never place private key components in the header. `iat` is only an example value, not the current time.

| Component | What the RS Must Check |
| --- | --- |
| `typ`, `alg`, `jwk`, signature | Exact type `dpop+jwt`, allowed asymmetric algorithm, valid public key, valid signature; reject `none` or unsuitable algorithms |
| `htm` | Matches the HTTP method of the incoming request |
| `htu` | Matches the target URI per DPoP canonicalization rules; **excludes query and fragment** in `htu` |
| `iat` | Within the server's valid time window (with reasonable clock-skew tolerance) |
| `jti` | Not previously used with the corresponding key within the anti-replay window; recording must be atomic |
| `ath` when calling the RS | Equals Base64URL(SHA-256(ASCII(actual access token in the request))) |
| `nonce` when required by server | Equals a valid DPoP nonce issued by the AS/RS; **distinct** from an OIDC ID Token nonce |
| Proof key vs. token | JWK Thumbprint of the proof's public key matches the `cnf.jkt` vouched for by the AS |

**Common pitfall:** `jti` here is the ID of the *DPoP proof*, not the `jti` of the access token. Merely having `jti` in a token without usage-state checking does not prevent replay.

### 4.2. Token Endpoint, API Endpoint, and Nonce

At the token endpoint, the proof typically has `htm=POST` and `htu` equal to the token endpoint URL; this proof **does not include `ath`** because the access token does not exist yet. At the RS, the proof must include `ath` matching the token presented in the same request.

The AS or RS may require a server-issued **DPoP nonce** to strengthen replay protection and control freshness. Upon receiving a `use_dpop_nonce` challenge, the client sends a new request with a fresh DPoP proof containing the `nonce` claim as instructed by the server. Avoid infinite retry loops if the challenge or nonce is invalid.

In the Authorization Code Flow, PKCE is still required. If the AS supports `dpop_jkt` in the authorization request, the client can bind the authorization code to the DPoP key from the start; this is an additional defense layer, not a reason to skip `state`, PKCE, or issuer comparison.

### 4.3. Preventing Replay with a Proof Cache

The RS can store `(key thumbprint, jti)` markers with a lifetime matching the `iat`/nonce validation window. What matters is **atomic check-and-insert**, even across multi-instance deployments:

```text
RECEIVE request:
  1. Verify access token: signature/introspection, iss, aud, exp, scope...
  2. Verify DPoP proof: signature, typ, alg, htm, htu, iat, ath, nonce...
  3. Compute JWK thumbprint; compare with token's cnf.jkt
  4. ATOMIC SET-IF-ABSENT("dpop:" + jkt + ":" + jti, TTL):
       if key already exists -> reject replayed proof
       if created successfully -> continue to authorization policy
  5. Only after that, execute the business request
```

The TTL must cover the system's proof-acceptance policy; you cannot use a cache stored on a single instance when requests may be routed across multiple instances, unless an equivalent consistency mechanism is in place. Bound the cache capacity and do not use the full JWT proof as a logged key.

## 5. mTLS: Binding Tokens to a Client Certificate

**OAuth 2.0 mTLS (RFC 8705)** uses two-way TLS authentication: the server presents a server certificate as in normal HTTPS, and the client presents an X.509 certificate and proves possession of the corresponding private key during the TLS handshake.

With a **certificate-bound access token**, the AS records the client certificate thumbprint when issuing the token. When the client calls the RS over mTLS, the RS compares the actual client certificate on the connection against the thumbprint bound in the token:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com",
  "exp": 1950000000,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_CUA_CHUNG_CHI_DER"
  }
}
```

One way to represent the verification flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Backend Client
    participant A as Authorization Server
    participant R as Resource Server
    C->>A: mTLS + access token request
    A->>A: Determine certificate thumbprint
    A-->>C: Token with cnf.x5t#S256
    C->>R: mTLS + access token
    R->>R: Verify access token and scope/aud
    R->>R: Hash actual client certificate
    R->>R: Compare with cnf.x5t#S256
    R-->>C: Allow or reject
```

**mTLS client authentication** and **certificate-bound access tokens** are related capabilities, not identical ones: a token is only truly bound when the AS records the certificate–token relationship and the RS enforces it. If an API gateway or TLS terminator sits on the path, the RS must receive certificate details from a **trusted** infrastructure component; never trust certificate headers supplied directly by an external client.

Operational considerations for mTLS include certificate issuance and rotation, private key protection, certificate expiration, trust stores, multi-service/multi-instance deployment, and certificate revocation per organizational policy.

## 6. Comparing DPoP, mTLS, and TLS Token Binding

| Aspect | DPoP (RFC 9449) | mTLS-bound token (RFC 8705) | TLS Token Binding (RFC 8471/8473) |
| --- | --- | --- | --- |
| Proof of possession | Signed JWT proof at the HTTP layer | Private-key possession proof via TLS client certificate | Token Binding key and TLS-related proof |
| Binding in token | Usually `cnf.jkt` | Usually `cnf["x5t#S256"]` | Protocol-specific Token Binding mechanism |
| What must the RS do? | Verify proof on each request and match key with token | Confirm connection's client certificate and match thumbprint | Requires infrastructure supporting the Token Binding protocol |
| Suitable for | Web/mobile/native or clients able to hold signing keys per threat model | Backend-to-backend, services within certificate-managed infrastructure | Primarily historical/conceptual understanding; verify real-world support before use |
| Challenges | Private key safety, XSS protection, proof cache, nonce, URL alignment behind proxies | PKI, certificate provisioning/rotation, TLS termination, trust boundaries | Depends on TLS/browser/server support; not a common current OAuth choice |

**Choosing by context:**

- Backend services capable of managing certificates and two-way TLS channels: consider mTLS for clear connection-level binding.
- OAuth public clients needing HTTP-layer proof: consider DPoP, but evaluate how private keys are protected. A browser compromised by XSS can still use the key through running code, even if the private key is non-exportable.
- Systems already using bearer tokens: migrating to PoP requires support across **the AS, client, and RS**; changing only the `Authorization` header is not enough.

## 7. Java: Computing Hashes Used in Token Binding

The following JDK example computes `ath` for a DPoP proof at the RS, or `x5t#S256` for mTLS. The two formulas take **different inputs**, even though both use SHA-256 + Base64URL:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.cert.CertificateEncodingException;
import java.security.cert.X509Certificate;
import java.util.Base64;

public final class TokenBindingHashes {
    private TokenBindingHashes() {}

    private static String sha256Base64Url(byte[] source) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(source);
            return Base64.getUrlEncoder().withoutPadding().encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }

    // ath value: hash of the exact access token string presented in the API request.
    public static String accessTokenHash(String accessToken) {
        return sha256Base64Url(accessToken.getBytes(StandardCharsets.US_ASCII));
    }

    // x5t#S256 value: hash of the DER encoding of the mTLS client certificate.
    public static String certificateThumbprint(X509Certificate clientCertificate)
            throws CertificateEncodingException {
        return sha256Base64Url(clientCertificate.getEncoded());
    }
}
```

**Do not use this method to manually compute `cnf.jkt` from an arbitrary JWK JSON string**. RFC 7638 specifies a strict subset of fields and canonical ordering; use a reputable JWT/JWK library to compute thumbprints, verify signatures, and enforce allowed algorithms.

Practical example of verifying DPoP at an API (Java pseudocode, not a built-in library):

```java
VerifiedAccessToken token = tokenValidator.verifyOrIntrospect(
    authorizationHeader, expectedIssuer, expectedAudience);
checkScope(token.scopes(), "payments:read");

VerifiedDpopProof proof = dpopValidator.verifySignatureAndClaims(
    dpopHeader, request.getMethod(), canonicalDpopUri(request));

if (!proof.publicJwkThumbprint().equals(token.confirmationJkt())) {
    throw new SecurityException("Proof key does not match access token");
}
if (!TokenBindingHashes.accessTokenHash(token.rawValue()).equals(proof.ath())) {
    throw new SecurityException("DPoP ath mismatch");
}
if (!replayCache.insertIfAbsentAtomically(
        proof.publicJwkThumbprint(), proof.jti(), proof.validityTtl())) {
    throw new SecurityException("Replayed DPoP proof");
}
authorizeRequest(token.subject(), token.scopes(), request);
```

In this example, `verifySignatureAndClaims` **must include** checking `typ`, algorithm/public key, signature, `htm`, `htu`, `iat`, DPoP nonce when required, and corresponding structural conditions. Token extraction must also enforce the `Authorization: DPoP` scheme so it does not accidentally accept `Bearer` for a token requiring a sender constraint. For opaque tokens, binding information must come from protected introspection, not be inferred from the opaque string.

## 8. Limitations and Interactions with Other Security Layers

| Scenario | How Does Token Binding Help? | What Else Is Still Needed? |
| --- | --- | --- |
| Attacker obtains only the bearer string/token copy | PoP token requires proof from the bound key/certificate | Limit lifetime, protect token in memory/storage, do not log tokens |
| Attacker obtains **both the token and the private key** | Cannot distinguish the thief who possesses the same cryptographic proof | Protect keys via keystore/HSM where appropriate, isolate hosts, and detect intrusion |
| Frontend XSS calls APIs through the legitimate client | If malicious script can drive signing operations, DPoP does not stop that request by itself | Prevent XSS, apply CSP, reduce frontend privileges, consider a BFF |
| Access token has wrong audience or scope | Does not fix authorization mistakes | RS always validates `aud`, `iss`, `exp`, `scope`/permission, and business policies |
| Replaying the same DPoP proof within a short window | `jti` cache and nonce assist detection | Consistent cache, proper TTL, timestamp and nonce checks |
| Attacker alters query/body of a signed request | `htu` excludes query parameters and DPoP does not sign the body; PoP does not ensure full business-intent integrity | TLS, input validation, per-operation authorization, idempotency keys/business signatures if needed |
| Refresh token is stolen | Refresh tokens can be bound to a key or certificate depending on the AS | Rotation/reuse detection or sender constraint per client model, revoke on anomalies |
| Token is revoked | Token binding does not automatically invalidate a token | Revocation, introspection/cache policy, or short lifetime depending on architecture |

Token binding **does not replace** HTTPS/TLS, PKCE, `state`, OIDC `nonce`, JWT signature/claims verification, authorization, or refresh token lifecycle management. `state` and OIDC `nonce` bind the **login transaction**; DPoP/mTLS bind the **token presenter**. These are complementary control layers.

In particular, PoP mechanisms do not automatically stop **the same business operation** from executing multiple times from a legitimate client. For example, sending two new money-transfer requests with two valid DPoP proofs can still create two transactions. Sensitive APIs must check idempotency keys, transaction IDs, permissions, and server-side business state.

## 9. Testing and Operations

Essential test scenarios:

1. **Happy path:** AS issues a token with the proper `cnf`; RS accepts the token and matching proof.
2. **Copied token:** a token copied to a client using a different key/certificate must be rejected.
3. **Proof replay:** resending the exact same DPoP proof with the same `jti` within the acceptance window must be rejected even if the token has not expired.
4. **Tampering:** proofs with a bad signature, disallowed `alg`, or wrong `htm`, `htu`, `ath`, `nonce`, or `iat` are all rejected.
5. **Token validation:** JWT or introspection with wrong `iss`, `aud`, expired lifetime, missing permissions, or revoked status is rejected regardless of a valid proof.
6. **Multi-instance:** two concurrent requests using the same `jti` arriving at two instances must not both bypass anti-replay.
7. **Gateway mTLS:** attempting a forged header containing a certificate without passing through a valid connection/trust boundary must be rejected.
8. **Key lifecycle:** rotating keys/certificates does not automatically make old tokens valid with the new key; a new token must be requested or a controlled rotation workflow executed.
9. **Refresh token:** bound or rotated tokens must obey token-endpoint policies when requesting new access tokens.

In monitoring, record error categories such as *invalid token*, *invalid proof*, *key mismatch*, *proof replay*, and *scope denied* at a minimal informational level. Never log raw tokens, DPoP proofs, private keys, refresh tokens, or identifying secrets.

## 10. Key Takeaways

- Both JWT and opaque access tokens can be **bearer** or **sender-constrained**. Token format does not determine token binding.
- `cnf.jkt` typically binds a token to a **DPoP key**; `cnf["x5t#S256"]` typically binds a token to an **mTLS client certificate**.
- DPoP requires a fresh proof matching the method/URI, access token, key, timestamp, and not previously replayed. mTLS requires the actual client certificate to match the token.
- Replay protection is effective only if the **Authorization Server issues the binding properly, the client keeps the key secure, and the Resource Server verifies the binding on every request**.
- When an attacker controls the client or possesses the private key as well, token binding is no longer a sufficient barrier; end-to-end security and business-level controls are required.

**Reference standards:** OAuth 2.0 (RFC 6749); OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (RFC 8705); Demonstrating Proof of Possession at the Application Layer (DPoP, RFC 9449); JSON Web Key Thumbprint (RFC 7638); OAuth 2.0 Token Introspection (RFC 7662); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); OAuth 2.0 Security Best Current Practice (RFC 9700); The Token Binding Protocol Version 1.0 (RFC 8471); Token Binding over HTTP (RFC 8473).
