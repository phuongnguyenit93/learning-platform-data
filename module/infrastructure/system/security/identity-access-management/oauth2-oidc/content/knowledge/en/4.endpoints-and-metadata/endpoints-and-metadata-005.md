# JWKS URI and verification keys

In OAuth 2.0 and OpenID Connect (OIDC), an Authorization Server or OpenID Provider (OP) can sign tokens using cryptographic keys. Applications receiving tokens must verify signatures to confirm that a token was issued by a trusted party and that its contents have not been tampered with. The **JWKS URI** is the address where the server publishes its key set in JSON Web Key Set (JWKS) format; applications use appropriate public keys from this set to verify signatures.

JWKS is part of a trust chain: an application configures a trusted issuer, fetches OIDC/OAuth metadata from a confirmed source, reads `jwks_uri` from metadata, downloads public keys from that address, and selects the key matching the token. Merely fetching a key or decoding a JWT is not enough to accept a token. The application must still verify the signature, algorithm, issuer, audience, expiration, and intended token purpose.

This topic falls within cross-platform identity and access security. The principles apply to web servers, SPAs, native apps, APIs, and workloads, independent of any specific programming language, framework, or platform.

## 1. What are JWKS and JWKS URI?

A **JWK (JSON Web Key)** is a JSON representation of a cryptographic key. A **JWKS (JSON Web Key Set)** is a collection of JWKs, typically structured with a `keys` property containing an array of keys. A **JWKS URI** is an HTTPS endpoint published by an OP or token issuer where clients, RPs, or Resource Servers retrieve the key set.

In OIDC Discovery, an OP publishes metadata at a well-known address bound to the issuer. Metadata includes the `jwks_uri` field pointing to the OP's public key set. Illustrative example:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "jwks_uri": "https://identity.example.com/keys"
}
```

The values above are examples only. Applications must retrieve `jwks_uri` from the metadata of a configured and trusted issuer after confirming that the metadata's issuer matches the expected issuer exactly. Never construct URLs from token data or accept an arbitrary JWKS address supplied by an untrusted party.

A public JWKS typically contains public keys for signature verification and no private keys. Private keys on the OP side must remain secret within a key management system. If a private key is placed in a public JWKS, anyone who downloads the key set can forge signatures.

## 2. JWK structure and common properties

A JWKS can hold multiple keys simultaneously—for example, a key currently used to sign tokens and a new key published during a rotation window. Each JWK describes the key type and parameters needed by cryptographic libraries.

| Property | Meaning |
| --- | --- |
| `kty` | Key type, such as `RSA`, `EC`, `OKP`, or `oct`. |
| `kid` | Key ID, identifying a key within the key set; typically included in the JWT header so recipients can locate the matching key. |
| `use` | Intended usage, typically `sig` for signing/verification or `enc` for encryption/decryption. |
| `key_ops` | Permitted key operations, such as `verify` for a public key used in verification. |
| `alg` | Algorithm bound to the key, if advertised, such as `RS256` or `ES256`. |
| `n`, `e` | Modulus and public exponent parameters of an RSA key. |
| `crv`, `x`, `y` | Curve and public coordinates of an EC key. |
| `crv`, `x` | Curve and public parameter of an OKP key, depending on the algorithm. |
| `x5c` | X.509 certificate chain containing the public key, if used by the issuer. |
| `x5t`, `x5t#S256` | Thumbprint of the X.509 certificate, if provided. |

Example JWKS containing one RSA public key (parameter values truncated for illustration):

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026-02",
      "use": "sig",
      "key_ops": ["verify"],
      "alg": "RS256",
      "n": "0vx7agoebGcQSuu...",
      "e": "AQAB"
    }
  ]
}
```

This example is not a usable production key. Notes when reading a JWK:

- Select a key with the right type, usage, and algorithm. A key with `use=enc` is not a signature verification key.
- If `key_ops` is present, the `verify` operation must match the operation being performed.
- `kid` helps locate a key but does not prove the key is trustworthy. Trust comes from fetching keys via the JWKS URI belonging to a confirmed issuer.
- `alg` inside a JWK can help constrain key usage; applications still need an allowlist of permitted algorithms defined by configuration policy.
- Never place a symmetric JWK containing a secret (`kty=oct` with secret key parameter `k`) in a public JWKS. A shared symmetric key cannot be published to everyone while remaining secret.

## 3. Where is JWKS used in OAuth/OIDC?

A common case is an RP verifying the signature of an ID token issued by an OP. When a Resource Server receives a JWT access token, it may also need the Authorization Server's public keys to verify the token according to the contract and metadata published by that system.

Both cases share signature verification, but token acceptance policies differ:

| Token | Typical verifier | Purpose and additional checks |
| --- | --- | --- |
| ID token | OIDC RP/client | Confirms user authentication result; validates `iss`, `aud`, expiration, nonce, and OIDC rules. |
| JWT access token | Resource Server/API | Verifies API access authorization; checks issuer, API audience, expiration, scopes/permissions, and constraints of the access token profile in use. |

Never use an ID token in place of an access token when calling an API. Resource Servers should also not accept an ID token merely because its signature is valid. Conversely, an RP should not treat an access token as proof of user sign-in unless the protocol contract defines that purpose.

An access token can be a JWT or an opaque token. With opaque tokens, Resource Servers typically use introspection or a verification mechanism defined by the Authorization Server, rather than attempting to decode or verify them locally via JWKS. Having a JWKS URI does not mean every token in the system is a JWT.

## 4. Relationship between issuer, discovery, JWKS, and JWT

The trust chain can be illustrated as follows:

```mermaid
flowchart TD
    A[Configured and trusted issuer] --> B[Fetch OIDC/OAuth metadata over HTTPS]
    B --> C[Verify issuer in metadata]
    C --> D[Read jwks_uri]
    D --> E[Fetch JWKS and cache per policy]
    E --> F[Receive JWT from endpoint / client]
    F --> G[Read kid and alg as untrusted data]
    G --> H[Select matching key from issuer's JWKS]
    H --> I[Verify signature using permitted algorithm]
    I --> J[Check iss, aud, exp, and claims per token type]
    J --> K[Accept token if all conditions pass]
```

These steps must be bound to the same issuer. Never use a key retrieved from one OP's JWKS to verify a token from another OP simply because both happen to share the same `kid` or algorithm type. If an application supports multiple issuers, store configuration and key caches separately per issuer and perform exact matching on the `iss` claim.

Information in a JWT header, including `kid`, `alg`, `jku`, or `x5u`, is provided by the token sender and is untrusted prior to verification. Applications should fetch keys from the trusted JWKS URI in metadata. Do not automatically download keys from arbitrary `jku` or `x5u` URLs inside a token; doing so can lead to SSRF, fetching attacker-controlled keys, or trust-source confusion. If a deployment has a special requirement to use those URL fields, bind them tightly with an allowlist and verified key-source policies.

## 5. Selecting a verification key from JWKS

An asymmetrically signed JWT typically has a header containing `alg` and `kid`, for example:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026-02",
  "typ": "JWT"
}
```

The RP or Resource Server uses `kid` to locate the matching JWK in the trusted issuer's key set. The recipient then checks that the key has the correct type, purpose, and matches the configured algorithm, before using a vetted JWT/cryptographic library to verify the signature.

The selection process should follow these principles:

1. Use only the JWKS fetched from the `jwks_uri` bound to a configured and confirmed issuer.
2. Locate the key by `kid` within that key set. If the key is not found, handle it through the JWKS refresh process; do not pick another key arbitrarily.
3. Validate `kty`, `use`, `key_ops`, and `alg` if present; discard incompatible keys.
4. Enforce an application-configured algorithm allowlist. Do not allow the token to dictate which algorithm the library must accept.
5. Verify the signature with a vetted library; never roll your own cryptography or merely decode the payload and trust its contents.
6. Once the signature is valid, validate claims and context according to the exact token type.

`kid` may be absent in certain configurations or tokens. In that case, select a key only if policy and the library can uniquely identify a single compatible key; if multiple candidates exist or a key cannot be safely determined, reject the token. Do not use arbitrary fallbacks to avoid verification errors.

### 5.1. Public keys and secret keys

With asymmetric signatures, the OP holds the private key to sign; recipients use the public key to verify. Many RPs and Resource Servers can verify signatures without being given the private key. This is why public JWKS endpoints typically expose public keys.

With symmetric signatures such as HMAC, both signer and verifier share a secret. Publishing that secret via a public JWKS would break confidentiality. Consequently, HMAC keys cannot be treated as shareable public keys. The choice of algorithm and key model must align with the architecture, number of verifiers, and ability to protect secrets.

## 6. Verifying ID tokens with JWKS keys

For OIDC, the RP typically verifies the ID token received from the token endpoint. Before establishing a login session, the RP must perform at minimum:

| Check | How to perform |
| --- | --- |
| Signature | Verify using the matching public key fetched from the trusted OP's JWKS. |
| Algorithm | Accept only algorithms in the RP's allowlist; reject `none` when policy requires a signature. |
| `iss` | Match the configured issuer and confirmed metadata exactly. |
| `aud` | Must include the RP's `client_id`. |
| `azp` | Validate per OIDC rules, especially when the ID token has multiple audiences or this claim is present. |
| `exp` | Token has not expired; small clock skew may be permitted per policy. |
| `iat` | Issuance timestamp is reasonable per system time policy. |
| `nonce` | Matches the nonce stored by the RP for the pending authentication request. |
| `auth_time`, `acr`, `amr` | Check when the application requires a specific authentication time or authentication level/method. |

If the RP calls UserInfo using an access token, the RP must verify that `sub` in the UserInfo response matches `sub` in the ID token. A valid ID token signature alone does not prove that all claims satisfy business policy.

### 6.1. Example verification flow

```mermaid
sequenceDiagram
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant JWKS as JWKS endpoint

    RP->>OP: Fetch metadata from configured issuer
    OP-->>RP: Metadata containing issuer and jwks_uri
    RP->>RP: Confirm issuer matches configuration
    RP->>JWKS: GET jwks_uri over HTTPS
    JWKS-->>RP: JWKS containing public JWKs
    RP->>OP: Complete Authorization Code Flow
    OP-->>RP: Signed ID token
    RP->>RP: Read kid/alg and select key from JWKS
    RP->>RP: Verify signature and validate OIDC claims
    RP-->>RP: Accept sign-in if all checks pass
```

Pseudocode illustration, independent of any specific library or language:

```text
trustedIssuer = configuredIssuer
metadata = fetchMetadataFor(trustedIssuer)
require metadata.issuer == trustedIssuer
jwks = loadTrustedJwks(metadata.jwks_uri)

header = parseUntrustedJwtHeader(idToken)
require header.alg in configuredAllowedAlgorithms
key = selectCompatibleKey(jwks, header.kid, header.alg)
require key exists

claims = verifyJwtSignatureAndReturnClaims(idToken, key, header.alg)
require claims.iss == trustedIssuer
require clientId in claims.aud
require claims.exp is valid
require claims.nonce == nonceStoredForThisLogin
require otherOidcConditions(claims)

createApplicationSession(claims.iss, claims.sub)
```

This is a conceptual sequence. In production implementations, use a vetted OIDC/JWT library to handle cases such as array audiences, clock skew, `azp` checks, key formats, and mandatory protocol-version rules. Do not copy pseudocode into a custom-built verifier when a library already provides the functionality.

## 7. JWKS caching and handling key changes

Fetching JWKS on every verification increases latency and creates availability dependencies on the OP. Therefore, recipients usually cache the key set for a period of time. Servers can return HTTP headers such as `Cache-Control`, `ETag`, and `Last-Modified` to support caching and conditional updates.

Caching policies must balance performance with awareness of key changes:

- Respect `Cache-Control` and cache lifetimes advertised by the issuer, within the application's operational policy limits.
- Use `ETag`/`If-None-Match` or `Last-Modified`/`If-Modified-Since` if supported by the endpoint to avoid re-downloading unchanged data unnecessarily.
- Cache keys partitioned by confirmed issuer and endpoint; never mix caches across issuers or environments.
- Enforce cache duration and size limits; avoid unbounded JWKS fetching from external sources.
- When the endpoint is temporarily unreachable, use only cached keys that remain valid under policy. Never accept a new token using an unverified key or fall back to skipping signature checks.

### 7.1. Encountering an unknown `kid`

A common scenario is that the OP has just rotated keys and signed a new token with the new key while the RP still holds the old JWKS in cache. When encountering an unknown `kid`, the recipient can perform a single early JWKS refresh and then retry key lookup. If the key is still not found, the token must be rejected and an appropriate error recorded.

Do not refresh JWKS unconditionally every time an arbitrary `kid` arrives. An attacker could flood the application with forged JWTs containing random `kid` values to force continuous endpoint calls, creating load or exhausting resources. Use rate limiting, single-flight refresh (coalescing concurrent fetches), backoff, and a minimum interval between refreshes.

Never treat a missing `kid` as a reason to skip signature verification. If no trusted key can be found, the token cannot be verified and must be rejected.

## 8. Key rotation

An OP needs to rotate keys periodically, when keys approach expiration, when changing algorithms, or when key compromise is suspected. Proper rotation allows new tokens to use the new key while tokens previously issued with the old key remain verifiable for the required period.

A typical rotation process includes these stages:

1. **Generate a new key:** create a key pair in the key management system; protect the private key and assign the public key a distinct `kid`.
2. **Pre-publish:** add the new public key to the JWKS before signing tokens with it, giving recipients time to fetch and cache the key.
3. **Switch to signing with the new key:** the OP begins issuing tokens with the new `kid`. During the transition period, the JWKS may contain both the old and new keys.
4. **Retain the old key:** keep the old public key long enough to verify unexpired tokens signed before the cutover, accounting for cache duration and policy clock skew.
5. **Remove the old key:** once no valid tokens require the old key, remove it from the JWKS and retire the old key according to key management procedures.

```mermaid
flowchart LR
    A[Generate new key pair] --> B[Publish new public key in JWKS]
    B --> C[Recipients fetch/update cache]
    C --> D[OP starts signing with new kid]
    D --> E[Keep old public key during transition]
    E --> F[Old tokens expire and caches update]
    F --> G[Remove old public key from JWKS]
```

The pre-publication window must be long enough for recipients to update their caches before tokens with the new key appear. The retention period for the old key depends on maximum token lifetime, clock skew, cache lifetime, and distribution latency. Removing the old key too early can cause valid older tokens to be rejected; keeping it too long leaves the system trusting a key that is no longer needed.

### 8.1. When a key is compromised or suspected of exposure

If a token-signing private key is exposed, an attacker can forge tokens carrying signatures that validate against the corresponding public key. This is a far more severe incident than routine rotation. Operations teams must have an incident response procedure that includes:

- Stopping use of the affected key for signing tokens and generating a new key in a secure environment.
- Updating JWKS and cache policies so recipients drop the compromised key as quickly as possible.
- Assessing tokens issued during the window when the key may have been exposed; revoking sessions or tokens within system capabilities.
- Auditing logs, key-store access permissions, release pipelines, and components that may have read the private key.
- Notifying integrated RPs/Resource Servers and confirming they have loaded the new key set or applied emergency mitigations.

Removing a public key from JWKS does not guarantee every recipient immediately stops trusting that key, because they may hold stale caches. Emergency change propagation mechanisms, appropriate cache lifetimes, monitoring, and partner coordination procedures are required. Never assume that removing a key at one endpoint automatically invalidates all previously issued tokens.

## 9. Protecting JWKS sources and metadata endpoints

JWKS is useful only when the key source is trusted. The following controls help prevent key-source substitution or data leakage:

- Access metadata and JWKS exclusively over HTTPS; verify TLS certificates and hostnames using standard platform mechanisms.
- Configure issuers from trusted administrative sources; never take arbitrary issuers or JWKS URIs from user-controlled parameters.
- Verify that `issuer` in metadata matches the expected issuer exactly before using `jwks_uri`.
- Do not trust key URLs inside JWT headers (`jku`, `x5u`) unless backed by an independently controlled allowlist policy.
- Restrict HTTP redirects, response sizes, timeouts, and retry counts when fetching metadata/JWKS to reduce SSRF and DoS risks.
- Monitor unusual changes in key counts, key types, algorithms, `kid` values, and JWKS contents; alert if symmetric keys or private key material appear at a public endpoint.
- Separate issuers and JWKS across development, testing, and production environments; avoid sharing signing keys across environments.
- Protect private keys with KMS/HSM or appropriate key stores; enforce least privilege and log key usage activity.

A public JWKS does not require read secrecy, but its integrity and provenance are critical. If an attacker compromises the JWKS trusted by an RP, they can insert their own public key and sign matching forged tokens. Consequently, protecting the issuer, DNS, TLS, metadata configuration, and OP infrastructure all form part of the token verification security chain.

## 10. Common mistakes when using JWKS

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Merely decoding a JWT and trusting claims | Payloads can be altered or forged tokens created. | Verify the signature using a trusted key before using claims. |
| Trusting `kid` as proof of authenticity | Attackers can set arbitrary `kid` values in tokens. | Use `kid` to locate a key in a trusted JWKS; still verify the signature afterward. |
| Accepting an algorithm chosen by the token | Can lead to algorithm confusion or acceptance of weak/unwanted algorithms. | Configure an algorithm allowlist and check matching key types. |
| Fetching keys from arbitrary `jku`/`x5u` URLs | SSRF or using attacker-controlled keys. | Use the JWKS URI from trusted issuer metadata; enforce an allowlist for any exceptions. |
| Using keys from a different issuer | Tokens from another source could be accepted mistakenly. | Bind caches and key sets to the issuer; perform exact `iss` checks. |
| Selecting an `enc` key for signature verification | Incorrect key usage. | Verify `use`, `key_ops`, `kty`, and algorithm. |
| Removing the old key immediately upon rotation | Valid tokens signed with the old key may be rejected. | Retain the old public key until the required verification window ends. |
| Failing to refresh cache when a new `kid` arrives | Valid new tokens get rejected. | Perform bounded JWKS refreshes when encountering an unknown key. |
| Refreshing JWKS for every unknown `kid` without limits | Can be abused to cause DoS against the app or OP. | Coalesce requests, rate limit, backoff, and cap refreshes. |
| Publishing a private key in JWKS | External parties can forge tokens. | Publish only public keys; keep private keys in protected storage. |

## 11. Implementation checklist

**Key sources and configuration**

- [ ] Issuer is configured from a trusted source and matched exactly against metadata.
- [ ] `jwks_uri` is obtained from the issuer's metadata and accessed over HTTPS.
- [ ] JWKS is cached per issuer and cache policy, with size and time bounds.
- [ ] Public JWKS contains no private keys or symmetric secrets.

**Token verification**

- [ ] `kid` is used solely to locate a key within the trusted JWKS.
- [ ] `kty`, `use`, `key_ops`, and compatible algorithms are checked.
- [ ] Only allowlisted algorithms are accepted; vetted JWT/cryptographic libraries are used.
- [ ] Signature is verified before trusting claims; `iss`, `aud`, `exp`, and token-type claims are validated.
- [ ] For ID tokens, `nonce` and required OIDC conditions are verified.
- [ ] ID tokens are never used in place of access tokens; Resource Servers validate API audience and permissions.

**Key lifecycle and operations**

- [ ] Procedure exists to pre-publish new keys before signing with them.
- [ ] Old keys are retained during a transition period long enough to verify unexpired tokens.
- [ ] Bounded handling exists for unknown `kid` values without skipping signature verification.
- [ ] Emergency response procedures exist for private key compromise, including updating JWKS, caches, and affected sessions/tokens.
- [ ] JWKS changes, key-store access permissions, and token-signing activity are monitored.

When operating token verification, remember that JWKS answers the question: **which public keys can be used to verify signatures from this issuer?** It does not by itself answer whether a token is intended for the current application, unexpired, or authorized to access an API. Those conditions must be checked separately after the signature is validated.
