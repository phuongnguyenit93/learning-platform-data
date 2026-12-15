# Signing Keys and Key Endpoints in an Authorization Server

## 1. Why Does an Authorization Server Need Signing Keys and a Key Endpoint?

In OAuth 2.0/OpenID Connect (OIDC), the **Authorization Server (AS)** issues tokens to clients; the **Resource Server (RS)** validates access tokens before allowing API access, and the **OIDC client/Relying Party (RP)** validates ID Tokens to confirm login outcomes. For tokens formatted as **signed JWTs**, the AS needs a **signing key** to generate signatures, and verifiers need to know which **verification keys** are trusted.

The common model uses **asymmetric cryptography**:

- The AS holds the **private key** and uses it to sign JWS/JWTs.
- The AS publishes the corresponding **public key** through a **JSON Web Key Set (JWKS) endpoint**, also called a key endpoint on many platforms.
- The RS/RP accepts public keys only from trusted issuers, verifies signatures, and then proceeds to validate claims such as `iss`, `aud`, `exp`, `nbf`, and `scope`/permission entitlements.
- Private keys **must never appear** in public JWKS, nor be placed into logs, responses, frontend configurations, or public repositories.

Example: `https://auth.example.com` issues a JWT access token for `https://api.example.com/orders`. The Orders API fetches the public key set from the AS's JWKS endpoint, verifies the signature, and checks the audience. If an attacker tampers with `scope` from `orders:read` to `orders:write`, the signature will fail validation. However, if a valid bearer token **is stolen**, its signature remains valid; additional limits on lifetime, audience, permissions, and anti-replay defenses are needed.

**Lesson objective:** understand signing keys and verification keys, JWS/JWK/JWKS formats, secure endpoint configuration, issuer-key binding, zero-downtime key rotation, distinguishing JWT and opaque tokens, and testing scenarios where keys are compromised or rotated.

## 2. Distinguishing Signing Key, JWS, JWK, JWKS, and Key Endpoint

| Term | Nature | Security Responsibility |
| --- | --- | --- |
| **Signing key / private key** | Secret key used by the AS to create JWT signatures | Keep private, restrict who can request signing, rotate, and revoke |
| **Verification key / public key** | Public key matching the signing key, enabling signature verification | Must originate from a trusted issuer; never accept keys arbitrarily specified inside a token |
| **JWS** | JSON Web Signature structure; JWTs can be protected via JWS | Signatures guarantee integrity and issuer authenticity under trusted keys |
| **JWK** | JSON representation of a key, which can be a public or private JWK | Publish only **public components**; private JWKs contain secret fields that must be protected |
| **JWKS** | JSON object containing a `keys` array of JWKs | Publishes the active set of verification keys; never leaks private keys |
| **`jwks_uri` / JWKS endpoint** | HTTPS URL published by the AS for verifiers to fetch the JWKS | Stable, trusted, manages caching/rotation, and prevents exposing private data |
| **`kid`** | Key ID in JWS header/JWK used to select a key | Merely a key selector within a trusted set, **not proof of trust** |
| **`alg`** | JWS algorithm, e.g., `RS256`/`ES256` | Verifier enforces an **independently configured allowlist** |
| **`use` / `key_ops`** | Key usage purpose: signing/verification or encryption | Prevent keys from being used for unintended purposes |

**JWS is not JWE.** JWS signs a message to detect tampering; JWT payloads can usually be Base64URL-decoded and **are not kept confidential by a signature**. JWE provides the encryption layer when properly applied. Never place passwords or unnecessary sensitive data inside a JWT under the assumption that "a signed JWT is encrypted."

**`kid` is not a secret.** It can appear in the JWT header and public JWKS. It merely selects a key already bound to an issuer; a token bearing `kid=production` does not become trusted if its signature or issuer is invalid.

## 3. Token Issuance and Verification Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server / OP
    participant K as Key Store / HSM / KMS
    participant R as Resource Server
    C->>A: Request access token
    A->>A: Validate grant, client, scope/resource
    A->>K: Select active signing key and request signature
    K-->>A: JWS signature
    A-->>C: JWT access token with kid/alg header
    C->>R: Authorization: Bearer JWT
    R->>R: Select configured trusted issuer
    R->>A: GET jwks_uri (initial / cache refresh)
    A-->>R: JWKS containing public keys only
    R->>R: Pick key matching kid and algorithm for issuer
    R->>R: Verify signature, iss, aud, exp, scope...
    R-->>C: Allow or deny
```

In practice, the AS may sign directly inside the application using keys from a keystore or invoke a signing service inside an HSM/KMS. The RS usually **caches the JWKS** rather than downloading it on every request.

A compact JWS JWT typically has three parts:

```text
base64url(protected-header).base64url(payload).base64url(signature)
```

Example header of a JWT access token under an eligible profile:

```json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-prod-rsa-2026-01"
}
```

Illustrative payload:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "web-client",
  "scope": "orders:read",
  "iat": 1893455400,
  "exp": 1893456000
}
```

Timestamps are illustrative values only, not the current time. An actual JWT also requires a signature generated with the private key. The RS must validate **both the signature and claims according to intended usage**, rather than decoding the payload and blindly trusting the data.

### Distinguishing Access Token and ID Token Verification Paths

- **JWT access tokens** can be validated by the RS using the AS's keys; `aud` targets the API/resource per contract, while `scope`/permissions govern actions. If applying RFC 9068, also enforce the access-token-specific profile, including the `typ` requirement.
- **ID Tokens** are OIDC tokens for **clients/RPs** to verify identity. `aud` typically contains the client ID; the RP must check `iss`, `aud`, signature, expiration, and `nonce` when required. APIs must not accept an ID Token in place of an access token.
- **Opaque access tokens** do not require JWKS for the RS to self-verify contents; the RS can call a protected introspection endpoint. The AS may still use signing keys for ID Tokens or other tokens.
- **Refresh tokens** may be opaque strings or another format depending on the AS; do not assume refresh tokens must be publicly verifiable at a Resource Server. The AS manages refresh token lifecycles, rotation, reuse detection, and revocation.

## 4. Signing Keys: Algorithms and Trust Model

### 4.1. Asymmetric or Symmetric?

| Option | Who Must Hold the Secret? | Characteristics |
| --- | --- | --- |
| **RSA `RS256` / `PS256`** | Only AS holds the RSA private key | RS/RP uses the RSA public key from a trusted JWKS |
| **ECDSA `ES256`** | Only AS holds the P-256 curve private key | Signatures and keys are typically smaller than RSA; libraries must implement JWS properly |
| **EdDSA** | Only AS holds the corresponding private key | Verify algorithm, JWK type, and profile support across AS/RS |
| **HMAC `HS256`** | AS and every verifier must know the same secret | Any verifier holding the secret can technically forge signatures; unsuitable for publishing via JWKS |
| **Opaque token + introspection** | No need to share token signing keys with RS | RS receives status/permissions from an authenticated AS; must manage introspection latency and caching |

With APIs across multiple teams/services, **asymmetric signatures** are typically advantageous: the RS only needs the public key and cannot mint JWTs trusted by the AS. If using HMAC, **never** expose the secret through a JWKS endpoint; any party possessing the secret can forge signatures, making privilege boundaries harder to enforce.

Choosing RSA, ECDSA, or EdDSA must follow protocol profiles, library capabilities, cryptographic policies, and key management infrastructure. Never let a token dictate which algorithm the RS must trust.

### 4.2. Can One Key Sign Every Token Type?

Technically one key can sign multiple JWT types, but **cross-JWT confusion** must be assessed. An RS might accidentally accept an ID Token or another internal JWT if it only checks the signature under the same issuer.

Reduce risk by:

- Explicit **token type** policies; if using RFC 9068, access token JWTs carry `typ=at+jwt` (or equivalent media type) and profile claims.
- Dedicated audiences for APIs; ID Tokens target OIDC clients and must not substitute for access tokens.
- Setting `iss`/`aud`/scopes properly, separating authentication and authorization flows.
- Separating signing keys across token families/tenants if required by the threat model; claim validation rules must still be enforced.

## 5. JSON Web Keys and the JWKS Endpoint

### 5.1. RSA Public JWK

An RSA public JWK can be represented as follows (`n`/`e` values are illustrative only, **not a usable RSA key**):

```json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "as-prod-rsa-2026-01",
  "n": "BASE64URL_RSA_MODULUS",
  "e": "AQAB"
}
```

- `kty=RSA`: key type.
- `n`, `e`: Base64URL-encoded modulus and public exponent per JWK.
- `use=sig`: key intended for signing/verification.
- `alg`: algorithm advertised as appropriate for the key; the RS still enforces an independent allowlist.
- `kid`: key selection label.

**Never include** private key fields such as `d`, `p`, `q`, `dp`, `dq`, or `qi` in a public JWKS. For EC JWKs, public fields typically include `kty=EC`, `crv`, `x`, `y`; the `d` field is private material and must never be published.

### 5.2. Public JWKS and Key Endpoint

Example endpoint:

```http
GET /oauth2/jwks HTTP/1.1
Host: auth.example.com
Accept: application/jwk-set+json
```

Illustrative response containing two public keys to support rotation:

```http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-v12"

{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "as-prod-rsa-2025-10",
      "n": "OLD_PUBLIC_MODULUS",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "as-prod-rsa-2026-01",
      "n": "NEW_PUBLIC_MODULUS",
      "e": "AQAB"
    }
  ]
}
```

Values in the response are examples and cannot verify real signatures. The `/oauth2/jwks` path is just one common configuration; **the actual path must come from trusted AS metadata**, not guessed from the issuer via homemade conventions.

`keys` can contain multiple keys simultaneously so previously signed JWTs continue to verify at the RS during transition periods. A general JWKS might contain keys for multiple uses; the RS must select the right type, algorithm, and `use`/`key_ops` per policy. Publish only the public keys actually needed.

### 5.3. Does the JWKS Endpoint Require Caller Authentication?

Public keys used to verify signatures **are permitted to be public**. Many systems allow fetching JWKS without a bearer token so RS/RPs can load keys before a session exists; the secret lies in the **private key**, not the public key.

Even though the endpoint is public, still enforce:

1. HTTPS, valid server certificate, and domain belonging to the trusted issuer.
2. Standard JSON/JWKS responses containing no private keys or tokens.
3. Caching policies, `ETag`/`Last-Modified` where appropriate, and reliable availability as the AS issues tokens and RS instances refresh caches.
4. Access controls on **publishing/rotating keys**, administrative audit logs, and reasonable rate limits.
5. Never take an arbitrary `kid` from the URL to return a private key or read files on the server.
6. Separate the **public** key endpoint from the key/HSM/KMS management console and signing APIs.

An unavailable JWKS endpoint can prevent an RS from verifying tokens bearing a new `kid`. Combine caching, staged key rollouts, redundancy, and fail-closed rejection policies; never skip signature checks when key retrieval fails.

## 6. Discovering `jwks_uri` From a Trusted Issuer

OIDC Discovery and OAuth Authorization Server metadata can provide `issuer` and `jwks_uri`. Example discovery document for an issuer:

```http
GET /.well-known/openid-configuration HTTP/1.1
Host: auth.example.com
Accept: application/json
```

```json
{
  "issuer": "https://auth.example.com",
  "authorization_endpoint": "https://auth.example.com/oauth2/authorize",
  "token_endpoint": "https://auth.example.com/oauth2/token",
  "jwks_uri": "https://auth.example.com/oauth2/jwks",
  "id_token_signing_alg_values_supported": ["RS256", "PS256"]
}
```

Actual fields and paths depend on configuration/profile; OAuth metadata follows slightly different `.well-known` conventions than OIDC in certain cases, especially when the issuer contains a path. Use a **standards-compliant discovery library** and a pre-configured issuer URI.

Security rules at the RS/RP:

1. Start from an **allowed issuer** (allowlist or vetted tenant configuration).
2. Fetch metadata over HTTPS from the location corresponding to that issuer.
3. Verify that `issuer` inside the metadata matches the **expected issuer identifier**.
4. Extract `jwks_uri` from the valid metadata, enforcing network/redirect limits and trusted endpoint policies.
5. Fetch the JWKS, cache it, and select the public key, while still **verifying the `iss` claim inside the token itself after signature verification**.

**Never reverse the order:** never read `iss` from an unverified JWT, **automatically trust** whatever issuer URL it claims, and fetch its JWKS. An attacker could host their own AS/JWKS and sign a JWT with the API's `aud`. A token is only trusted if the key is bound to an **issuer in the RS's allowlist**.

Similarly, `jku` or `x5u` may appear in JOSE headers, but **must not be fetched automatically from token-specified URLs**. Doing so opens key substitution or SSRF attacks. Select keys strictly from the JWKS established for a trusted issuer.

## 7. Storing Private Signing Keys Safely

**The private key is one of the most critical secrets of the Authorization Server.** If an attacker obtains the private key while systems still trust the corresponding public key, they can forge JWTs with arbitrary `iss`, `aud`, `scope`, `sub`, and `exp` (subject to RS validation).

Key storage model:

```mermaid
flowchart LR
    A[Authorization Server] -->|Signing request per policy| H[Trusted HSM/KMS/Keystore]
    H -->|Signature or signed output| A
    A -->|Signed JWT| C[OAuth Client]
    A -->|Public JWK only| J[JWKS endpoint]
    R[Resource Server] -->|Fetch JWKS via HTTPS| J
    R -->|Verify JWT + claims| V[Allow decision]
```

Common storage options:

| Storage Option | Benefit | Caution |
| --- | --- | --- |
| HSM/KMS with non-exportable keys | Restricts private key extraction and audits signing operations | Callers authorized to invoke the signing API can still **abuse signing privileges** if compromised |
| Protected keystore, e.g., PKCS#12 or PKCS#11 provider | Integrates with Java and existing key-management infrastructure | Passwords, file permissions, backups, process privileges, and rotation |
| Secret manager supplying private keys to the process | Centralized read/rotation policy | Private key may reside in application memory; restrict access and logs |
| Key file bundled in source repo/container image | Easy initial setup | High risk: exposed via Git, image registries, CI artifacts, backups; avoid |

Governance practices:

- Separate permissions for **signing**, **reading public keys**, **administering/rotating**, and **exporting/backing up private keys**. Apply least privilege and auditing.
- Never generate a new key in RAM on every production restart: RS instances caching JWKS/old tokens will immediately fail verification.
- Use a cryptographically secure random source and key sizes, algorithms, and lifetimes aligned with organizational cryptography policy.
- Separate keys across **dev/staging/prod**, issuers/tenants, and trust domains where appropriate. Never use demo keys in production.
- Keep signing keys in a system with controlled backup/recovery; test failover and instance scaling without generating duplicate `kid` values or mismatched keys.
- Never log private JWKs, PEMs, passwords, access tokens, refresh tokens, or sensitive signed payloads.

Note: a non-exportable HSM key does not mean the AS is immune to all forgery. If an attacker gains permission to **ask the HSM to sign arbitrary payloads**, they can still mint unauthorized tokens. The signing system must control **who may invoke signing and what claims may be issued**.

## 8. Selecting Signing Keys and Assigning `kid`

The AS typically designates one key as the **active signing key** per JWT type/algorithm/issuer. Older keys can transition to **verification-only** so the RS can continue verifying unexpired tokens.

Example lifecycle management:

| Key ID | Status | Does AS Sign New Tokens? | Is Public Key Published? |
| --- | --- | --- | --- |
| `as-prod-2025-10` | Verify-only | No | Yes, while valid tokens using that key remain |
| `as-prod-2026-01` | Active | Yes | Yes |
| `as-prod-2026-04` | Prepared | Not yet | May be pre-published before signing so caches propagate |
| `as-prod-2024-01` | Retired | No | No, once all related tokens have expired or been handled |

Key selection rules:

1. `kid` must uniquely identify each key version within **one issuer's** keyset, and never be reused for different key material during any overlapping validity period.
2. The JWT header declares the exact `kid` the AS used to sign; `alg` must be compatible with the key and policy.
3. The RS selects `kid` **only from the JWKS of a trusted issuer**, never looking up keys globally by `kid` and inferring issuer afterward.
4. Unknown `kid`: the RS may refresh JWKS from the **trusted `jwks_uri`** subject to throttling/cache policy; if still not found, reject the token.
5. Missing `kid`: behavior must be governed by profile and RS configuration; avoid trying every key indiscriminately or allowing ambiguity when the JWKS holds multiple keys.

## 9. Rotation: Changing Signing Keys Without API Downtime

**Key rotation** is the process of replacing an old signing key with a new key on a schedule or during an incident. Rotation differs from **token refresh**: rotating signing keys changes JWT signing material; a refresh token is a credential used to obtain new access tokens.

### 9.1. Planned Rotation

```mermaid
flowchart TD
    A[Prepare key B securely, assign new kid] --> B[Publish public key B on JWKS]
    B --> C[Wait for RS/RP caches to refresh]
    C --> D[AS begins signing new tokens with private key B]
    D --> E[Keep public keys A and B while tokens signed by A remain valid]
    E --> F[Wait for token A lifetime + skew/cache window]
    F --> G[Unpublish key A, destroy/archive per policy]
```

Practical steps:

1. **Generate a new key** in secure storage; publish only the new key's public JWK.
2. **Pre-publish** the new public key via JWKS before the AS signs tokens with the new `kid`, giving RS/RPs time to update caches.
3. **Switch the active signing key** for new tokens; the AS sets the `kid` header to the new key.
4. **Retain the old public key** in the JWKS while old tokens remain valid: account at least for maximum relevant token lifetime, clock skew, and verifier cache behavior.
5. **Retire the old public key** once guaranteed that no valid tokens require it, or after an explicit revocation policy. Destroy/freeze the private key per governance procedure.

**The old-key retention window** must be calculated from when the last token was signed with the old key, not merely when the new key was created. If multiple JWT types have different TTLs, account for the longest-lived type or separate key families.

### 9.2. JWKS Caching and Safe Cutover

Resource servers typically cache JWKS according to HTTP headers, library defaults, or custom logic. If the AS immediately signs with key B before the RS sees B, the RS may reject new tokens with an unknown `kid`.

Design requirements:

- Ensure the JWKS endpoint is highly available and scalable; `Cache-Control`/`ETag` must reflect actual rotation policy.
- Equip the RS to refresh on encountering a new `kid` from a **trusted** issuer, with rate limiting to prevent DoS via forged tokens carrying random `kid` values.
- Do not remove key A before key A's tokens expire, unless an emergency revocation requires it.
- Synchronize clocks between AS/RS to prevent unexpected `iat`/`nbf`/`exp` errors.
- Test multi-instance setups, restarts, rolling deployments, and multi-cluster setups sharing **one authoritative key state**.

Never rewrite an old token's `kid` to point to the new key; the old token's signature was created with private key A and only public key A can verify it.

## 10. Emergency Rotation When a Private Key Is Suspected Compromised

**A compromised signing key** is more severe than a stolen bearer access token: an attacker can forge arbitrary tokens until the corresponding public key is no longer trusted by RS/RPs or other blocking controls take effect.

Unlike planned rotation, emergency response prioritizes **cutting trust in the compromised key**:

1. Identify the issuer, `kid`, token types, algorithms, affected RS/RPs, timeframe, scope, and indicators of unauthorized signing.
2. Block the attacker's ability to continue using signing APIs, related keys/permissions, and the leak source. Preserve evidence securely; never paste private keys into tickets/chat.
3. Generate a replacement key from a clean environment, publish the new public key, and start signing new tokens per emergency runbook.
4. **Remove the compromised key from trust** at RS/RPs as quickly as possible. Understand that an RS holding an old JWKS cache may continue accepting forged tokens until caches invalidate/expire; active push invalidation or supplementary blocking may be needed.
5. Revoke affected sessions/grants/refresh tokens or force re-authentication based on impact; if the key also signed ID Tokens, include OIDC clients.
6. Audit anomalous API access, impersonated claims, and token substitution; update rotation procedures, signing permissions, and monitoring.

**Do not treat calling the token revocation endpoint as sufficient to invalidate all JWTs signed with a compromised key.** Offline-verified JWTs may still be accepted if an RS retains the old key and performs no status/denylist checks. Revoking a key may also cause legitimate user tokens to be rejected; prepare operational recovery plans for that impact.

## 11. Java: Building a Public JWKS Without Exposing Private Keys

Java example using **Nimbus JOSE + JWT** to construct a **public JWK representation** from a trusted `RSAPublicKey`. This illustrates public key publication principles; do not generate keys on startup and do not replace Spring Authorization Server configuration.

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.jwk.JWK;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.KeyUse;
import com.nimbusds.jose.jwk.RSAKey;

import java.security.interfaces.RSAPublicKey;
import java.util.List;

public final class PublicJwksBuilder {
    private PublicJwksBuilder() {}

    // PublicKeyRecord is an application-managed DTO: kid + public key.
    public record PublicKeyRecord(String kid, RSAPublicKey publicKey) {}

    public static JWKSet buildPublicJwks(List<PublicKeyRecord> records) {
        List<JWK> publicKeys = records.stream()
            .map(record -> new RSAKey.Builder(record.publicKey())
                .keyID(record.kid())
                .keyUse(KeyUse.SIGNATURE)
                .algorithm(JWSAlgorithm.RS256)
                .build())
            .map(key -> (JWK) key)
            .toList();

        return new JWKSet(publicKeys);
    }
}
```

A controller publishing JWKS **manually** could return `buildPublicJwks(records).toJSONObject()`, adding `Content-Type: application/jwk-set+json`, HTTPS, and cache headers. However, when using Spring Authorization Server's built-in JWKS endpoint, configure the signing key source and let the framework serve the standard endpoint, avoiding **two endpoints serving different key sets**.

Points to verify in the example:

- Input is strictly `RSAPublicKey`, not `RSAPrivateKey`; the JWKS is built solely from public components.
- `kid` matches the key the AS actually signs with and aligns with `alg=RS256`.
- Never build a public JWKS by directly serializing the full contents of a private keystore object or config variable.
- Retired keys are excluded, while verify-only keys remain present as long as older tokens are valid.
- Real endpoints must have tests asserting `keys` contains no private JWK members.

### 11.1. Token Signing Flow in the AS (Pseudocode)

```text
When the AS issues a JWT access token:
  1. Validate client, grant, and permission/resource request
  2. Compute exact iss, sub, aud, scope, exp, token type/profile
  3. Select active signing key for issuer + token type
  4. Set matching alg/kid headers
  5. Sign JWS using private key from keystore/HSM/KMS
  6. Return token to client; never return private key
  7. Ensure corresponding public key is published via JWKS

At the RS:
  1. Configure trusted issuer and audience
  2. Fetch JWKS from that issuer's jwks_uri
  3. Select public key by kid/alg and verify signature
  4. Check iss, aud, exp, scope, token type, and PoP if applicable
  5. Apply business authorization; reject if any step fails
```

This pseudocode does not encourage hand-rolling JOSE/JWT. Use maintained libraries and middleware to handle Base64URL, signatures, algorithms, key selection, timestamps, and token profiles.

## 12. Testing the Key Endpoint and Signature Verification

A test suite should verify **JWKS contents, trust rules, and rotation behavior**, beyond a single happy-path token verification.

| Test Case | Expectation |
| --- | --- |
| `GET jwks_uri` over HTTPS | Returns valid JSON Web Key Set schema/format and public keys |
| Public JWKS contains `d`/`p`/`q` or private EC `d` | **FAIL**: private material must never be published |
| JWT signed by AS with active key and valid `kid` | RS/RP verifies signature and matching claims |
| JWT with `aud`/`scope` altered without re-signing | RS rejects due to invalid signature |
| JWT with valid signature but wrong `iss` | RS rejects even with the same algorithm |
| Valid JWT whose `aud` is not for this API | RS rejects |
| Expired JWT or invalid `nbf` | RS rejects |
| JWT declaring `alg=none` or non-allowlisted algorithm | RS rejects |
| JWT declaring unknown `kid` | RS may refresh JWKS **from trusted issuer**, then reject if key absent |
| JWT declaring `jku` pointing to attacker host | RS does not fetch keys outside trust domain |
| JWT carrying ID Token `typ` sent to RS expecting access token | RS rejects per token type/profile |
| AS begins signing with B after public B is in JWKS | RS accepts both new JWT B and valid older JWT A |
| AS retires key A while valid JWT A remains (simulated) | Test detects outage; adjust rotation schedule |
| Key A compromised and removed from trust | After cache invalidation, JWT signed by A is rejected; verify cache window |
| Two AS instances have inconsistent key sets | Deployment test catches `kid`/signature mismatches across instances |
| JWKS endpoint temporarily unavailable | RS uses cached trusted keys per policy; fails closed for unverifiable keys |
| Opaque access token | RS uses introspection with trusted AS; does not try decoding as JWT |
| Sender-constrained Access JWT | Beyond signature/claims, verify DPoP/mTLS proof matching `cnf` |

### 12.1. Verifying No Private Keys Leak in JSON Data

Conceptual test example:

```java
// After calling the JWKS endpoint via HTTP client in an integration test:
Map<String, Object> jwks = /* parse JSON response */;
List<Map<String, Object>> keys = /* extract keys array */;

for (Map<String, Object> key : keys) {
    assertFalse(key.containsKey("d"));
    assertFalse(key.containsKey("p"));
    assertFalse(key.containsKey("q"));
    assertFalse(key.containsKey("dp"));
    assertFalse(key.containsKey("dq"));
    assertFalse(key.containsKey("qi"));
}

// Additional test: every published public key must match the private key
// currently/previously used by the AS for signing by kid, and signatures must verify.
```

The snippet above is **test pseudocode** (lacking parser, assertion variables/imports), not standalone runnable code. In implementation, use your library's JSON/JWK parser and run integration tests against the exact endpoint used in production.

## 13. Operations: Caching, Monitoring, and Incidents

### 13.1. Monitoring and Metrics

Monitor:

- JWKS endpoint availability, latency, HTTP errors, cache hit ratio, and unexpected request spikes.
- `kid` distribution of AS-issued JWTs (without logging raw JWTs), cutover start times for new keys, and retirement of old keys.
- RS verification failures: `unknown_kid`, `invalid_signature`, `invalid_issuer`, `invalid_audience`, `expired_token`, JWKS fetch errors.
- Discrepancies across AS instances/clusters in active signing keys and published JWKS.
- Rotation effective timestamps, metadata/JWKS propagation times, JWKS cache TTL, and legacy clients presenting tokens signed with retired keys.

`kid` is not a secret, yet it starts as **unverified token input**, so bound its length and sanitize/encode before logging to prevent log injection. Never log full tokens, private JWKs, private keystore contents, secrets, or key-export responses.

### 13.2. Responding to Key Endpoint Issues

| Incident | Possible Cause | Remediation |
| --- | --- | --- |
| New JWTs fail at RS with `unknown kid` | AS signed before RS refreshed JWKS, or JWKS lacks the new key | Pre-publish key, refresh trusted cache, inspect rollout |
| Some APIs accept tokens while others reject | Differing cache TTLs, issuer configs, or algorithm policies across RS instances | Compare trusted issuer, `jwks_uri`, `kid`, alg policy, caches, and clocks |
| After AS restart, old tokens fail verification | Key regenerated on startup or keystore lost | Use durable key store, backups/recovery, and rotation policy |
| JWKS exposes private key | Mistakenly serialized JWK containing `d`/secret | Shut down endpoint, handle compromise, emergency rotate, inspect copies/caches |
| JWKS endpoint hit by DoS | RS refreshes continuously upon seeing random `kid` values | Throttle refreshes, cache, rate-limit, add redundancy; RS still fails closed |
| JWT from unknown issuer accepted | RS auto-trusts unverified `iss`/`jku` | Pin issuer allowlist and trusted JWKS metadata |
| Valid signature yet API accepts wrong token | Missing `aud`/`typ`/scope checks or ID Token confusion | Add resource/token-profile validation and authorization checks |

Maintain playbooks for **key compromise**, **failed key rotation**, and **JWKS mismatches across clusters**. Distinguish temporary public-endpoint outages from private key exposure; incident response and revocation scope differ dramatically.

## 14. Common Misconceptions

1. **"JWKS holds secret keys for the RS to sign/verify."** False: public JWKS holds only **public verification keys**, no private signing material.
2. **"`kid` in the token suffices to pick a trusted key."** False: select `kid` only within the JWKS belonging to a **trusted issuer**.
3. **"A valid signature makes `aud`/`iss` unnecessary."** False: always check issuer, audience, expiration, scope, and token type in context.
4. **"JWT signatures encrypt the payload."** False: JWS protects integrity and issuer authenticity; the payload is readable.
5. **"Generating a new keypair on every AS restart is safer."** False: it breaks active valid tokens and causes outages; use governed rotation.
6. **"Replacing the private key immediately invalidates the old key."** False: RS instances may continue accepting signatures under cached old public keys.
7. **"If `kid` is missing from cache, fetch `jku` from the JWT."** False: the JWKS URL must come from trusted issuer/metadata to prevent key substitution and SSRF.
8. **"Opaque tokens must also be verified by the RS using JWKS."** False: opaque tokens are typically checked via introspection or an AS-designed mechanism.
9. **"With an HSM, attackers cannot forge tokens."** False: compromising permission to invoke signing can still lead to unauthorized issuance.
10. **"Rotating signing keys equals rotating refresh tokens."** False: these are two distinct lifecycles and protection mechanisms.

## 15. Self-Check Questions

**Question 1.** Why can an RS verify an AS's JWT without holding the private key? What happens if the `d` field of an RSA JWK is published at `jwks_uri`?

**Question 2.** A token has `kid=as-prod-rsa-2026-01`, `alg=RS256`, and a valid signature under a public key on the Internet. Why must the RS still check trusted issuer and API audience?

**Question 3.** The AS began signing with key B, yet JWKS still publishes only key A. What happens at an RS caching key A, and how must the rotation process change?

**Question 4.** JWKS removed key A while some tokens signed with A are still unexpired. Should signature verification be skipped to avoid 401 errors? What is the safe approach?

**Question 5.** When a private key is compromised, why does calling the token revocation endpoint or deleting the private key from the server not immediately invalidate forged JWTs?

**Question 6.** If an RS receives an opaque access token, why can it not simply look up `kid` in the token and fetch JWKS as with a JWT?

**Question 7.** Why does an ID Token signed by the exact right AS not automatically grant permission to call APIs, even when the public key and signature are valid?

## 16. Takeaways

- **The Authorization Server keeps private signing keys; the JWKS endpoint publishes public verification keys** so RS/RPs can validate JWTs.
- `kid` selects the right key within a **trusted issuer's keyset**; `alg` must conform to an independent allowlist, never dictated by the token.
- **Signing keys only protect the signature.** The RS must still verify `iss`, `aud`, `exp`, `scope`/permissions, token type/profile, and PoP if used.
- **JWKS and discovery** must be anchored to trusted issuers; never automatically trust `iss`, `jku`, or `x5u` from an unverified JWT.
- **Planned rotation**: publish the new public key first, switch AS signing to the new key, keep the old key until old tokens expire, then retire it.
- **Key compromise**: sever trust in the exposed key, manage caches/RS instances, revoke affected sessions/tokens, and investigate abnormal signing activity.
- JWTs and opaque tokens follow different verification paths. ID Tokens are for OIDC clients; access tokens are for Resource Servers; refresh tokens have their own lifecycle and protection policies.

**Reference Standards:** JSON Web Signature (RFC 7515); JSON Web Key (RFC 7517); JSON Web Algorithms (RFC 7518); JSON Web Token (RFC 7519); JWK Thumbprint (RFC 7638); OAuth 2.0 Authorization Server Metadata (RFC 8414); JSON Web Token Best Current Practices (RFC 8725); JWT Profile for OAuth 2.0 Access Tokens (RFC 9068); OAuth 2.0 Security Best Current Practice (RFC 9700); OpenID Connect Core 1.0 and OpenID Connect Discovery 1.0.
