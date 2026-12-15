# JWKS metadata

## Learning objectives

In the **OpenID Connect** chapter of **Token Security Fundamentals**, **JWKS metadata** bridges the **Authorization Server/OpenID Provider (OP) publishing public keys** and the **Client/Relying Party (RP) or Resource Server verifying signed tokens**. JWKS lets recipients pick the right key when an issuer holds multiple keys or is rotating keys, yet successfully downloading a JSON document named `jwks` **does not by itself prove any token is trustworthy**.

This lesson places JWKS within the full token security model: JWT/opaque tokens, ID tokens and access tokens, issuer, audience, scope, signature verification, key storage, rotation, and responding when keys leak. The focus is **finding the right JWKS through trusted metadata, using keys strictly for their intended purpose, and never letting JWT headers dictate trust boundaries**.

After this lesson, you will be able to:

1. Distinguish **OIDC Discovery metadata**, the **`jwks_uri`** field, a **JSON Web Key Set (JWKS)** document, and individual **JSON Web Keys (JWK)**.
2. Read `kty`, `kid`, `use`, `key_ops`, `alg`, `n`/`e`, `crv`/`x`/`y`, `x5c` and know which fields are merely metadata hints.
3. Follow the **OIDC ID token** verification sequence across `iss`, `kid`, algorithm, public key, signature, `aud`, `exp`, and `nonce` where applicable.
4. Distinguish **ID tokens**, **JWT access tokens**, **opaque access tokens**, **refresh tokens**, and private keys used for signing or decryption.
5. Design **JWKS caching, key rollover/rotation, unknown `kid` handling**, outages, and key-compromise response without skipping token verification.
6. Identify **algorithm confusion**, `alg=none`, `jku`/`x5u` leading to SSRF, issuer mix-up, cross-tenant key misuse, and wrong-audience acceptance.
7. Configure Java/Spring Security examples, negative tests, and establish the boundary between signature validation and data authorization.

## 1. What is JWKS metadata?

Three related yet **non-synonymous** layers of information:

| Layer | Example | Function |
|---|---|---|
| **OIDC Provider Configuration / Discovery metadata** | `https://auth.example.test/.well-known/openid-configuration` | Tells the Client the OP's `issuer`, endpoints, supported capabilities, and **`jwks_uri`**. |
| **`jwks_uri`** | `https://auth.example.test/oauth2/jwks` | Address published by the OP to download its **JWK Set**. |
| **JWKS / JSON Web Key Set** | JSON containing `"keys": [...]` | List of **JWK keys**, usually public keys published by the OP for parties to verify JWT signatures. |
| **JWK / JSON Web Key** | Object with `kty`, `kid`, public key parameters | Represents **one cryptographic key** plus key-selection metadata. |

When an OP uses asymmetric signing algorithms like **RS256** or **ES256**, it signs ID tokens with a **private key**; the RP uses the matching **public key** from a trusted JWKS to verify the signature. In a system issuing **JWT access tokens**, a Resource Server can use the same or a contractually published public key set from the AS to verify the AS's JWTs.

~~~text
Authorization Server / OpenID Provider:
  private signing key      -> signs JWTs, NEVER published
  corresponding public key -> published via JWKS

Client / Resource Server:
  configured trusted issuer
  verified provider metadata
  trusted jwks_uri + public key set
  signature verification + token-specific claim validation
~~~

**JWKS is usually publicly fetchable**, because public keys are not secrets. This does **not** make private keys publishable; private keys must remain inside signing services, KMS/HSMs, or protected keystores.

### What problem does JWKS solve?

If an OP used only a single statically configured key everywhere, every key rotation would force manual updates across all Clients. With JWKS:

- An OP can publish **multiple public keys** during a transition window.
- JWT headers can include `kid` so verifiers pick the matching key.
- Clients can **cache** the key set and refresh cleanly when the issuer rotates.
- Verifiers fetch public keys from a standard source **bound to the issuer**, rather than asking Clients to supply arbitrary keys.

**Never think of JWKS as an "API permission service".** It supplies keys; whether a token is accepted still depends on **issuer, algorithm, signature, token type, audience, lifetime, nonce, scope, and resource permissions**.

## 2. Relationship between OIDC Discovery and `jwks_uri`

OIDC Discovery lets Clients inspect OpenID Provider configuration. An illustrative metadata document:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: auth.example.test
Accept: application/json
~~~

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "userinfo_endpoint": "https://auth.example.test/oidc/userinfo",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256", "ES256"],
  "scopes_supported": ["openid", "profile", "orders:read"],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ]
}
~~~

**This is illustrative metadata**, not a live server. In OIDC Discovery, `jwks_uri` points to the OP's key set. Other example fields help Clients choose compatible flows, endpoints, and algorithms; **they do not register Clients or grant permissions**.

### Trust chain must follow the right order

1. The application knows its **trusted issuer** from configuration or a trusted onboarding process.
2. The application queries metadata **for that issuer** over HTTPS; never extract an arbitrary `issuer` from a JWT and immediately trust it.
3. Verify `issuer` in metadata **matches the expected issuer exactly** per protocol rules.
4. Read `jwks_uri` from the **accepted metadata**, then fetch JWKS over a secure connection.
5. Verify JWTs from that issuer using the **key set bound to that issuer** and allowed algorithms.
6. Validate **claims and token purpose** (ID token for RP, access token for RS).

~~~mermaid
flowchart TD
    A["Pre-configured trusted issuer"] --> B["Fetch OIDC Discovery over HTTPS"]
    B --> C{"Metadata issuer matches expected issuer?"}
    C -- No --> X["Reject provider/token"]
    C -- Yes --> D["Read jwks_uri from trusted metadata"]
    D --> E["Fetch/cache JWKS with bounds"]
    E --> F["Select valid public key for issuer/alg/kid"]
    F --> G{"Signature valid?"}
    G -- No --> X
    G -- Yes --> H["Validate iss/aud/exp/nonce/type and policy"]
    H --> I{"All conditions valid?"}
    I -- No --> X
    I -- Yes --> J["Accept result per token purpose"]
~~~

**Critical mistake:** seeing `iss=https://attacker.example` in an unverified token, automatically downloading that host's JWKS, and accepting the attacker's token for login. The `iss` value is an **untrusted claim** until checked against the configured issuer.

## 3. Structure of a JWKS document

A JWKS response typically looks like:

~~~http
GET /oauth2/jwks HTTP/1.1
Host: auth.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"

{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-11",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "signing-ec-next",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<BASE64URL_EC_X_COORDINATE>",
      "y": "<BASE64URL_EC_Y_COORDINATE>"
    }
  ]
}
~~~

Bracketed strings are **placeholders**, not real keys; this JSON explains structure and **cannot verify real JWTs verbatim**. Publishing both RS256 and ES256 does not mean Clients/RSs must allow both: permitted algorithms must be configured and matched against issuer/profile policy.

### Points to remember

- The **`keys`** property is an array of JWKs; it can hold multiple keys during rotation windows.
- A JWK can represent **RSA**, **EC**, **OKP**, or other key types depending on algorithms/support.
- A JWKS used for signature verification **typically needs only public parameters**.
- Metadata like `kid`, `alg`, and `use` may be **omitted per the JWK spec**; software must handle them per profile and policy without assuming they always exist.
- **A JWK Set is not a signed JWT**: it is a JSON document fetched by the verifier from a trusted channel/issuer. HTTP TLS, issuer configuration, and cache management form part of the trust chain.

### Public keys are public data; private keys are not

An RSA private JWK may include **`d`, `p`, `q`, `dp`, `dq`, `qi`**; an EC private JWK may include **`d`**. **Never publish those private key fields on a public JWKS endpoint.**

A JWKS endpoint exposing private keys is a severe incident: attackers can forge JWTs for that algorithm/issuer. You must revoke/rotate signing keys and investigate issued tokens, not merely take down the URL.

## 4. Reading each JWK field

| Field | Meaning | Security note |
|---|---|---|
| **`kty`** | **Key type**: RSA, EC, OKP, oct... | Algorithm and key type must match; never treat an RSA public key as an HMAC secret. |
| **`kid`** | **Key ID**, helps select a key within a set. | Only a **selection hint**, not a signature, permission, or secret. |
| **`use`** | Intended public key use, usually `sig` or `enc`. | Never use an `enc` key to verify `sig` unless policy permits. |
| **`key_ops`** | Intended operations like `verify`, `encrypt`. | If present, must align with the operation; avoid off-policy key use. |
| **`alg`** | Intended algorithm for the key, e.g. `RS256`. | Metadata must not widen the verifier's own algorithm allowlist. |
| **`n`, `e`** | RSA modulus and public exponent (Base64URLUInt). | Public parameters of an RSA key. |
| **`crv`, `x`, `y`** | Curve and public point of an EC key. | Verify key type/curve match algorithm, e.g., ES256 with P-256. |
| **`x`** on OKP | Public key on declared curve. | Support only when algorithm, library, and profile allow. |
| **`x5c`** | X.509 certificate chain attached to key. | Never skip issuer/trusted-target checks just because a certificate appears. |
| **`x5t`, `x5t#S256`** | X.509 certificate thumbprints. | Do not replace key, issuer, and policy verification. |
| **`x5u`** | URL of related X.509 certificate. | Never blindly fetch arbitrary URLs from untrusted tokens/JWKs. |
| **`d`, `p`, `q`...** | Private key material. | Must never appear in public JWKS distributing verification keys. |

### Does `kid` matter?

Yes. When an OP rotates keys and the JWKS holds both **old** and **new** keys, `kid` in the JWT header guides the verifier to the candidate key. However:

1. `kid` is a **token-header-declared string**, untrusted before verification.
2. It acts solely as a **filter within the trusted issuer's key set**.
3. `kid` **has no global scope**; two issuers may reuse the same `kid` name.
4. An issuer must not publish two distinct signing keys with the same `kid` causing ambiguity; systems may need to reject ambiguous selections.
5. Missing or unmatched `kid` must follow **safe selection rules**, never fetching keys from an attacker-supplied URL.

### `use` and `key_ops`

Example:

~~~json
{
  "kty": "RSA",
  "kid": "encryption-2026",
  "use": "enc",
  "key_ops": ["encrypt"],
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

The JWK above depicts an illustrative **encryption key**. Never select it to verify an `RS256` ID token signature just because `kty=RSA`. If both `use` and `key_ops` are published, they must agree consistently with the operation and profile.

## 5. How is an ID token verified via JWKS?

In **OpenID Connect**, the Client/Relying Party typically receives an **ID token** after completing a valid OIDC flow. For an RS256-signed JWS ID token:

~~~text
BASE64URL(JWS protected header)
.
BASE64URL(ID token payload)
.
BASE64URL(signature)
~~~

This is **JWS Compact Serialization** for a signed JWT. **Splitting on dots and decoding the payload is not signature verification.**

### Illustrative protected header

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "signing-2026-11"
}
~~~

### Illustrative ID token payload

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "exp": 1893456600,
  "iat": 1893456000,
  "nonce": "<NONCE_FROM_ORIGINAL_OIDC_REQUEST>"
}
~~~

Payload is illustrative only, not a real ID token. NumericDate values are Unix seconds. In OIDC, the ID token must be checked by the Client per flow and profile, not signature alone.

### Verification sequence

~~~mermaid
sequenceDiagram
    participant Browser
    participant RP as OIDC Relying Party
    participant OP as OpenID Provider
    participant JWKS as Trusted JWKS endpoint
    Browser->>RP: Callback authorization code + state
    RP->>RP: Verify state, issuer/context, PKCE transaction
    RP->>OP: Exchange code at token endpoint with PKCE and client auth if needed
    OP-->>RP: ID token (and access token per grant)
    RP->>RP: Read header alg/kid as untrusted input
    RP->>JWKS: Fetch/cache public keys from verified jwks_uri
    JWKS-->>RP: JWK Set belonging to trusted issuer
    RP->>RP: Select matching key, verify JWS signature
    RP->>RP: Validate iss, aud, azp/nonce if applicable, exp/iat, OIDC policy
    RP-->>Browser: Create session for verified user
~~~

Steps are abbreviated, omitting full token endpoint/consent details. **The RP must never create a session from unverified claims.**

### What the Client/RP must do beyond finding the key

1. **`iss`:** token must be issued by the OP **matching the exact issuer selected for the transaction**.
2. **`aud`:** ID token audience must contain the **RP's `client_id`**; if multiple audiences exist, handle **`azp`** per OIDC rules.
3. **`exp`, `iat`:** timestamps must fit lifetime and profile; apply small bounded clock skew per policy.
4. **`nonce`:** if the Client sent a nonce or profile requires it, match the transaction's nonce.
5. **`auth_time`:** verify if the request/profile (e.g., `max_age`) requires authentication timestamp.
6. **`at_hash`/`c_hash`:** verify when required by flow/profile (e.g., token/code returned alongside front-channel response); never demand them unconditionally on every Code flow.
7. **Algorithm/token type:** enforce signing algorithm policy and token semantics, never accepting every JWT signed by the same key.

**Never use an ID token to call Orders API** just because the OP signed it with a public key listed in JWKS. The ID token's audience is the **RP/Client**, not the Orders Resource Server.

## 6. JWKS verifies JWT access tokens yet does not replace API permissions

OAuth 2.0 **does not require** access tokens to be JWTs; many ASs issue **opaque tokens**. When an AS issues **JWT access tokens** that Resource Servers accept by contract, an RS can verify signatures using the issuer's JWKS.

### Example JWT access token for Orders

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "shop-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600
}
~~~

Under **RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens)**, the Resource Server must verify the token type in the JWS header per profile (e.g., `typ=at+jwt` or equivalent media type), **issuer, audience, timestamps, signature**, and remaining profile requirements.

| Token | Valid recipient | Role of JWKS | Must not be confused with |
|---|---|---|---|
| **OIDC ID token** | Relying Party/Client, `aud` typically contains `client_id`. | Verifies OP signature on ID token. | Not permission to call an RS. |
| **JWT access token** | Resource Server listed in `aud`. | Verifies signature when JWS per AS/RS contract. | Valid signature alone is insufficient; must check type, scope/permission/object. |
| **Opaque access token** | Resource Server per contract. | **Do not decode JWT/JWKS to verify opaque tokens.** | Use configured introspection/trusted token lookup. |
| **Refresh token** | Authorization Server token endpoint. | Not inherently a publicly verifiable JWT for APIs. | Never present refresh tokens to RSs. |
| **Client assertion JWT** | AS token endpoint to authenticate Client under `private_key_jwt`. | AS uses **registered client keys** to verify assertion. | Never blindly use the OP's JWKS to verify Client keys. |

### A valid signature is not enough to read data

~~~text
Valid JWT signature
issuer = https://auth.example.test
audience = orders-api
scope = orders:read

Yet:
  Token sub = user-123 belongs to tenant-a
  Order #999 belongs to user-999 and tenant-b

=> Orders API must deny absent explicit override authority.
~~~

JWKS handles **cryptography and key lifecycles** only. It knows nothing about order ownership, tenant policies, endpoint scope requirements, or whether the current bearer-token holder was the original Client.

## 7. Bootstrap trust: never let JWT headers choose where to fetch keys

A JWS protected header can contain parameters like:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-11",
  "jku": "https://untrusted.example.org/attacker-jwks"
}
~~~

**The header arrives inside caller-supplied tokens**, so it is **untrusted before verification**. If a verifier follows `jku` to download arbitrary JWKS documents, an attacker can generate a key pair, sign a JWT, point to their own public key, or force unwanted outbound HTTP requests.

### Rules against `jku`/`x5u` injection and SSRF

- **Trust JWKS endpoints from verified issuer/metadata configuration**, never arbitrary URLs inside JWTs.
- By default, **ignore or reject `jku`/`x5u` outside trusted profiles/allowlists**.
- If an environment strictly requires key/certificate URLs, enforce host/scheme/path allowlists, DNS/IP restrictions, TLS, and redirect/response-size/time caps to block SSRF to metadata services/private networks.
- Never let `kid` steer filesystem paths, SQL fragments, or URLs via unchecked string concatenation.
- Never let a token alter the **trusted issuer** solely via its `iss` claim.

### Trust source must bind to the issuer

~~~text
Trusted issuer A -> Discovery A -> JWKS A -> token A
Trusted issuer B -> Discovery B -> JWKS B -> token B

WRONG:
  token carries iss=B yet is accepted using A's keys;
  unverified token arbitrarily points to JWKS of B.
~~~

Two issuers sharing `kid=key1` do not become one trust domain. **Caching and key selection must be namespaced by issuer/trust domain.**

## 8. Signing algorithms must be pinned by policy

JWT headers normally contain `alg`. The verifier **reads `alg` to choose the right verification procedure**, yet **must never let an attacker dictate which algorithms the system trusts**.

### Dangerous errors

| Error | What can happen | Prevention |
|---|---|---|
| Accepting `alg=none` for tokens that must be signed | Self-crafted unsigned tokens get accepted. | Allow only AS/profile-permitted algorithms; reject unsigned tokens where signing is required. |
| **RS256 ↔ HS256 confusion** | RSA public key misused as HMAC secret. | Bind alg, key type, key usage; never treat RSA public keys as symmetric secrets. |
| Trusting JWK `alg` to widen allowlist | Endpoint/key metadata could loosen verifier algorithms. | Enforce algorithm allowlist from trusted config and profile contract. |
| Trusting `kid` and picking any key | Token verified with wrong-source or wrong-purpose key. | Keys from issuer's JWKS only; filter by `use`/`key_ops`/`kty`. |
| Accepting unknown `crit` headers | Bypasses critical extension protections. | JWS processor must understand/enforce critical headers; otherwise reject. |
| Ignoring `typ` when ID/AT share keys | **Cross-JWT confusion**, ID token accepted as access token. | Enforce token type/profile and recipient-specific claims. |

### Illustrative compatibility matrix

| JWT `alg` | Typical public key type | Example JWK | Conditions |
|---|---|---|---|
| **RS256** | RSA | `kty=RSA`, `n`, `e`. | RS256 is in issuer/profile allowlist. |
| **PS256** | RSA | RSA public key. | RSASSA-PSS allowed and properly implemented. |
| **ES256** | EC P-256 | `kty=EC`, `crv=P-256`, `x`, `y`. | ES256 accepted and ECDSA verified per JOSE standard. |
| **EdDSA** | OKP, matching curve | `kty=OKP`, `crv=Ed25519`, `x`. | Library and profile support it; never accept unfamiliar algs blindly. |
| **HS256** | Symmetric secret | `kty=oct`. | **Never use RSA public keys** as HMAC secrets; OIDC HS* ID tokens have separate secret rules, never public JWKS endpoints. |

In OIDC, HMAC algorithms can appear in certain Client/ID token setups per spec; **never infer that public JWKS distributes secrets to verify HS256**. Follow the exact profile and key source established between Client and OP.

**Use a vetted JOSE/JWT library.** Never hand-roll RSA/ECDSA/HMAC verification, and never merely base64-decode and trust `sub`/`scope`.

## 9. Safe key selection with multiple `kid`s or collisions

Suppose the current JWKS contains:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "old-signing-key",
      "use": "sig",
      "alg": "RS256",
      "n": "<OLD_PUBLIC_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "new-signing-key",
      "use": "sig",
      "alg": "RS256",
      "n": "<NEW_PUBLIC_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

A token signed by the new private key carries header:

~~~json
{
  "alg": "RS256",
  "kid": "new-signing-key",
  "typ": "JWT"
}
~~~

The verifier performs:

1. Identify the **trusted issuer** from app context and validate `iss` after verification.
2. Load that **issuer's key set**.
3. Use `kid` as a hint to pick the JWK **inside that key set**.
4. Filter by allowed `alg`, matching `kty`, `use`/`key_ops`, and profile.
5. If a valid key matches, **verify the signature**.
6. **Never try another issuer's keys** if verification fails.
7. After signature verification, check **audience, token type, exp/nbf/nonce/scope** per recipient.

### What if the token lacks `kid`?

JWS/JWK does not mandate `kid` on every token, though many production systems require it to operate multiple keys. If `kid` is missing:

- Follow the issuer/verifier **profile and policy**; rejection may be appropriate.
- If the profile allows selection when only one key fits, ensure selection is **unique and unambiguous**, never arbitrary.
- Never adopt a strategy of "trying every key on the Internet until one signature succeeds".

### What if two JWKs share the same `kid`?

A JWKS containing duplicate `kid`s across distinct signing keys causes ambiguity. Systems should treat this as a **configuration anomaly** and reject ambiguous key selection, especially when `kty`/`alg` both match. Never pick "the first element" in JSON order and hope it is safe.

### What if a token carries an unknown `kid`?

This commonly happens when the AS **just rotated keys while the Client holds a stale JWKS cache**. Trigger **at most one bounded, rate-limited JWKS refresh** per policy; if no matching key appears, **reject the token**. Never fall back to unsigned verification or fetch URLs declared in token headers.

## 10. Key rotation / rollover: JWKS lifecycle

Every signing key needs a clear lifecycle:

~~~mermaid
flowchart LR
    A["Generate new key pair in KMS/HSM/keystore"] --> B["Publish new public key in JWKS"]
    B --> C["Wait for caches/verifiers to pick up new key"]
    C --> D["OP begins signing JWTs with new private key and new kid"]
    D --> E["Keep old public key while old tokens remain valid"]
    E --> F["Stop issuing with old key; pass suitable TTL/grace window"]
    F --> G["Remove old public key from JWKS and retire old private key"]
~~~

### Key overlap window

Example timeline:

| Milestone | Published JWKS | Key OP signs with | Impact |
|---|---|---|---|
| **T0** | `key-A`. | `key-A`. | Initial state. |
| **T1** | `key-A` and `key-B`. | Still `key-A`. | Verifiers can cache B before B-signed tokens appear. |
| **T2** | `key-A` and `key-B`. | Switch to `key-B`. | New tokens have `kid=B`; old A-signed tokens still verify. |
| **T3** | `key-A` and `key-B`. | `key-B`. | Wait for A-signed tokens to expire or be revoked per policy. |
| **T4** | Only `key-B`. | `key-B`. | Remove A once transition conditions finish. |

**Never remove A the instant you start signing with B**, if unexpired tokens signed by A are still expected to work. Conversely, **never keep old private keys indefinitely** just out of reluctance to refresh caches.

### Deployment principles

1. Generate new private keys in secure storage; never expose private material in JWKS.
2. Assign a **unique `kid` within the issuer's scope** to each new key; avoid reusing old IDs on new keys.
3. Publish the new public key **before** signing with it whenever possible.
4. Factor in **JWKS cache TTL, token TTL, clock skew, propagation delay, and verifier count** when scheduling.
5. After cutover, keep publishing the old public key long enough for valid old tokens **unless responding to a security incident**.
6. Once finished, remove the old public key, delete/retire the old private key per policy, and confirm no issuer signing node still uses it.
7. Audit via **key ID/version and issuer**, never logging private keys.

### When one issuer serves multiple token types

ID tokens and JWT access tokens may be signed using **the same key pair** or **separate keys** depending on the AS. Even when sharing keys, RPs and RSs **must never share the same token validation policy**: ID tokens need Client audience and OIDC checks, while access tokens need resource audience, type, scope, and data permissions.

## 11. JWKS caching: balancing performance and security

Do not fetch JWKS **on every API request**. That introduces network latency, loads the OP, and creates DoS exposure. Yet caching forever is equally dangerous when **keys are revoked**.

### Useful HTTP mechanisms

~~~http
GET /oauth2/jwks HTTP/1.1
Host: auth.example.test
If-None-Match: "jwks-version-42"
Accept: application/json
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "jwks-version-42"
Cache-Control: public, max-age=300
~~~

`Cache-Control`, `ETag`, and `304 Not Modified` assist caching/revalidation **if implemented by the OP**. Do not assume every OP uses identical `max-age` or `ETag` behavior. JWKS libraries often impose their own caching rules; understand how your library behaves.

### Operational cases

| Case | Safe handling |
|---|---|
| `kid` is cached, signature and conditions pass | Use cached key per TTL/policy; avoid hitting OP continuously. |
| Unknown new `kid` arrives | Perform **bounded** JWKS refresh and retry key lookup once. |
| Invalid signature despite familiar `kid` | **Reject**; never treat signature failures as reason to trust another endpoint. |
| JWKS endpoint returns 404, 5xx, or invalid JSON | **Never fail-open**; handle availability separately and use only policy-permitted still-valid cache. |
| Cache expired and OP unreachable | Reject tokens lacking valid trust basis; optionally apply risk-reviewed grace policies for previously trusted keys, never unbounded. |
| JWKS mutates unexpectedly with huge key count | Cap response size/key count, validate structure, and alert. |
| Burst of requests with unknown `kid`s | Rate-limit refreshes, use **single-flight** or negative caching to block request storms. |
| Key compromise notice received | Purge/invalidate caches urgently and push updated trust policy to verifiers. |

### Defending against `kid`-spam and JWKS refresh storms

An attacker can send thousands of JWTs carrying `kid=random-1`, `kid=random-2`, etc. If every unknown `kid` triggers an immediate JWKS fetch from the OP, the attacker causes an **amplified DoS**.

Solutions:

- Refresh only when **cache policy permits**, enforcing rate limits and request coalescing.
- Cap header sizes, `kid` length, and key counts.
- Apply short negative caching for known missing `kid`s, paired with rate limits.
- Never use a failed JWKS fetch as an excuse to accept unverified tokens.
- Alert on spikes in `unknown_kid`, signature failures, and cache misses.

### Cache keys are more than `kid`

~~~text
SAFE conceptual cache key:
  (trusted_issuer, jwks_uri_or_source_version, key_id, permitted_key_use)

UNSAFE:
  globalMap[kid] -> key, regardless of issuer/tenant
~~~

This is a **conceptual** structure; in practice, rely on library-managed per-provider/trust-domain caches. The goal is preventing **cross-issuer key confusion** and multi-tenant boundary leaks.

## 12. When a signing key is compromised: you cannot rotate slowly

**Planned rotation** and **emergency key revocation** are two different procedures.

### Planned rotation

With no evidence of private key compromise, the OP publishes the new public key first, switches signing to the new key, and keeps the old public key in JWKS until old tokens expire per policy.

### Emergency compromise

If a signing private key leaks, an attacker **can mint validly signed tokens with that key**. In this scenario:

1. **Stop signing with the compromised private key immediately** and block unauthorized signing access.
2. Switch to a secure key pair and revoke/quarantine the old key's state.
3. **Remove the compromised key from JWKS/trust policy** and actively **invalidate JWKS caches** on verifiers; do not wait for every cache TTL to expire naturally during an emergency.
4. Assess **tokens already issued with the old key**: they may need revocation or reissuance, even if unexpired before `exp`.
5. Check whether the fleet spans **multiple RS/RP/cache nodes**; a single stale node keeping the old key could still accept forged tokens.
6. Audit key access/KMS signing logs, token issuance, affected clients/tenants, and data exposure.
7. Restore valid token issuance/verification under the new key, monitoring retries/failures and audits.

~~~mermaid
flowchart TD
    A["Signing private key compromise detected"] --> B["Disable old key; generate and activate new key"]
    B --> C["Update JWKS/trust policy"]
    C --> D["Purge caches at RP/RS/verifiers"]
    D --> E["Evaluate revoking/reissuing tokens signed by old key"]
    E --> F["Assess issuer/aud/tenant/incident scope"]
    F --> G["Verify no verifier still accepts revoked key"]
~~~

**Removing a key from JWKS does not instantly wipe every verifier's cache.** If tokens are verified offline with cached public keys, urgent controls like cache invalidation, denylists, or policy updates are needed.

## 13. `x5c`, `x5u`, JWS, and JWE: layers not to confuse

### `x5c` is a certificate chain, not an authorization grant

A JWK can include an **X.509 certificate chain** in `x5c`. It can bind a public key to a certificate, yet **requires proper provenance and chain/policy validation if the design uses it**. Never assume "valid certificate present" means the token carries an authorized issuer/audience/subject.

### `x5u` and `jku` are URLs — risky if fetched automatically

- `x5u` can point to a certificate resource.
- `jku` in a JWS header can point to a JWKS URI.
- **Neither may automatically override the trusted `jwks_uri` from OIDC Discovery**, absent an explicit, secure profile/allowlist.
- Fetching attacker-controlled URLs risks **SSRF** and **key substitution**.

### Signing and encryption serve two different goals

| Format | Cryptographic component | How does JWKS relate? |
|---|---|---|
| **JWS (Signed JWT)** | Signature/MAC protects integrity and signer origin. | Verifier uses OP/AS public signing key for asymmetric algs. |
| **JWE (Encrypted JWT)** | Encryption protects confidentiality for recipient. | Recipient uses **private decryption key**; public encryption key may be published in an appropriate JWKS. |
| **Nested JWT** | Can combine JWE and JWS. | Must verify **every layer** per profile; never decrypt and blindly trust claims. |
| **Opaque token** | Reference string/state managed by AS. | Not verified by looking up `kid` in JWKS. |

When a token is **encrypted**, successful decryption **does not automatically** verify signature/issuer/audience. When a token is **signed**, the signature protects integrity **yet does not encrypt the payload**: anyone holding an unencrypted JWS can read its payload.

### Never publish private decryption keys

Just like private signing keys, a **recipient's private decryption key** must never appear in a public JWKS. When an OP needs a **Client's public encryption key** to send encrypted ID tokens/JWT responses, that Client JWKS relationship is separate and must never be conflated with the OP's signing-key JWKS.

## 14. Multi-issuer, multi-tenant, and federation

An enterprise app may trust multiple OPs or tenants:

~~~text
Tenant A:
  expected issuer = https://login-a.example.test
  trusted jwks_uri = https://login-a.example.test/keys

Tenant B:
  expected issuer = https://login-b.example.test
  trusted jwks_uri = https://login-b.example.test/keys
~~~

### Design principles

1. **Govern trusted issuer registrations**: allow only authorized OPs/tenants. Never turn arbitrary user-entered URLs into trusted issuers.
2. Keep **separate** metadata, JWKS caches, signing algorithm policies, and issuer validation per issuer.
3. **`kid` is not a global identifier**; matching `kid=key-1` across two tenants never permits cross-using keys.
4. A JWT with `iss=A` carrying Client B's `aud` is invalid; audience must match the receiving RP/RS.
5. When multiple OPs return OAuth/OIDC callbacks, the Client needs **authorization server mix-up defenses**, binding issuer across request/response (such as **RFC 9207** where supported).
6. If an OP updates metadata pointing `jwks_uri` to a new host, enforce **source validation/monitoring** and trust-change policies; never allow free redirects to arbitrary domains.
7. After authentication, app access still requires **tenant mapping** and object authorization; a valid signature for tenant A never grants access to tenant B's data.

### Exact issuer matching

~~~text
Expected issuer:
  https://auth.example.test/tenant-a

Token issuer:
  https://auth.example.test/tenant-b

=> REJECT if tenant-a and tenant-b are separate trust domains.
~~~

Never check `iss` with `startsWith("https://auth.example.test")` or lookalike hostnames. **Issuer must match exactly** per provider/profile rules and accepted configuration.

## 15. Spring Security: Resource Server using JWKS and validating audience

In Spring Security, a **JWT Resource Server** can be configured with an issuer so the framework discovers metadata and the JWK Set URI, or configured with an admin-pinned trusted JWKS URI. What matters is **anchoring trust properly** and **validating audience**.

### Spring Boot issuer-based configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

When using issuer-based configuration in supporting Spring Security versions, the framework fetches the JWKS URI via supported metadata endpoints. Versions differ on fetch timing (startup vs first request) and caching behavior; **never assume configuring `issuer-uri` alone checks Orders API's audience**.

### Illustrative Java setting a trusted JWKS URI and audience validator

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class OrdersJwtValidationConfig {
    private static final String TRUSTED_ISSUER =
            "https://auth.example.test";
    private static final String TRUSTED_JWKS =
            "https://auth.example.test/oauth2/jwks";
    private static final String EXPECTED_AUDIENCE = "orders-api";

    @Bean
    JwtDecoder ordersJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(TRUSTED_JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            if (jwt.getAudience().contains(EXPECTED_AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                            "JWT audience is not orders-api", null));
        };

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER),
                audienceValidator));
        return decoder;
    }
}
~~~

**Important limitations of this example:**

- `TRUSTED_JWKS` must come from **trusted config/metadata** bound to `TRUSTED_ISSUER`; never from token headers or user requests.
- The example accepts only **RS256**; if the OP uses ES256 or another profile, manage configuration explicitly rather than accepting all algorithms.
- `JwtValidators.createDefaultWithIssuer` checks issuer and default conditions.
- The example does not yet show full checks for **JWT access token type (RFC 9068 `typ`)**, scope, tenant, sender proof, and object authorization. Add those validators/policies when using that JWT profile.
- If you choose **opaque tokens**, configure resource server opaque introspection instead of a JWT decoder.
- Code is **Spring Security 6-style illustration**, needing matching project dependencies/config; never assume one bean suffices for a complete API.

### Scope and per-order permissions

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderReadService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto readAuthorizedOrder(String orderId) {
        // Inspect verified token principal and check owner/tenant
        // from trusted DB/policy before returning data.
        return loadOrderAfterOwnerAndTenantChecks(orderId);
    }
}
~~~

If using `@PreAuthorize`, the app must enable **method security** (`@EnableMethodSecurity`) and configure contract-accurate JWT-to-authority mapping. `SCOPE_` is a common Spring Security convention, **not a claim issued by JWKS**. **Object authorization can never be replaced by a valid JWT signature.**

## 16. Spring Security: OIDC Client/Relying Party using issuer metadata

For web apps logging in via OIDC, Spring Security OAuth2 Login can configure the issuer:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company-op
            client-id: shop-web
            client-secret: ${OIDC_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          company-op:
            issuer-uri: https://auth.example.test
~~~

**`${OIDC_CLIENT_SECRET}` is a configuration variable placeholder**, not a secret to commit to Git. Properly configured, Spring uses discovery metadata to locate endpoints/JWKS and verify ID tokens per OIDC.

### Never mix ID-token validation with API access-token validation

| Application | Token to verify | Right audience | Next decision |
|---|---|---|---|
| **Shop RP** | OP-signed OIDC ID token. | `shop-web`, handle `azp` if needed. | Create/maintain user session per OIDC. |
| **Orders Resource Server** | Access token intended for Orders. | `orders-api`. | Scope `orders:read` and owner/tenant authorization. |
| **Billing Resource Server** | Access token intended for Billing. | `billing-api`. | Corresponding scope/payment permissions. |

An ID token with `sub=user-123`, `aud=shop-web`, and a valid signature **must not be accepted by Orders**, even if the OP uses the **exact same `kid`/JWKS** to sign both ID tokens and access tokens.

### PKCE, client authentication, nonce, and JWKS at distinct steps

- **PKCE** binds the authorization code to the transaction's verifier during code exchange.
- **Client authentication** proves the confidential Client at the token endpoint.
- **`state` / issuer binding** correlates the callback with the initiated transaction.
- **OIDC nonce** binds the ID token to the request when needed.
- **JWKS** verifies the signature on ID tokens/JWT access tokens.
- **Scope/audience/RS policy** determines where the token may be used and which permissions actually apply.

Never skip one layer just because another layer passed.

## 17. Designing the JWKS endpoint on the Authorization Server side

Not only token recipients must get this right. The OP/AS must also publish JWKS with a controlled key lifecycle.

### Publishing requirements

1. **Publish public key material only** for permitted profiles; never expose private keys/JWK `d`, RSA primes, or HMAC secrets on public endpoints.
2. Provide **clear, consistent `kid`s** for active key versions, avoiding duplicate `kid`s across signing keys that create ambiguity.
3. When setting `use`, `key_ops`, `alg`, ensure they match the key type and actual usage.
4. Enforce **HTTPS**, valid server certificates, transport/cache/CDN controls, rate limiting, and payload size caps.
5. Set **`Cache-Control`/`ETag`** matching key rotation schedules so verifiers refresh in time.
6. Register the exact **`jwks_uri`** in metadata and ensure issuer/discovery create no unexpected redirects.
7. Account for **JWKS consistency across distributed AS nodes**: all nodes must publish/serve the updated key set before signing with the new key.
8. Design **emergency key revocation** including notifying/invalidating verifier caches, not merely editing JSON on one instance.

### Pre-release endpoint checks

~~~text
CHECK:
  GET discovery -> right issuer, right jwks_uri, and HTTPS
  GET JWKS -> valid JSON object with keys array
  signing keys -> public-only; no private parameters
  each kid -> scoped to issuer, unambiguous
  advertised algorithms -> aligned with AS policy
  old/new keys -> sufficient overlap for planned rotation
  Cache-Control/ETag -> behaves as designed
  key compromise -> revocation and cache-purge runbook ready
~~~

### Prevent key leaks via auxiliary systems

Private keys must live inside **controlled KMS/HSM/keystores** where appropriate. Never log private material, bake it into container images, or export secrets to CDNs to serve JWKS. **A JWKS generator only needs public parameters**, or KMS public-key export, never pulling private keys into web processes just to serialize JSON.

## 18. Common operational failures and diagnosis

| Symptom | Possible cause | How to diagnose without weakening security |
|---|---|---|
| New tokens get 401 right after rotation | Token has new `kid` yet RS caches old JWKS. | Compare issuer/JWKS metadata, inspect TTL and planned overlap. |
| Some nodes accept, others reject | Inconsistent caches/key sets or system clocks. | Compare key IDs, cache age, issuer config, clock skew. |
| All tokens fail invalid signature | Wrong JWKS URI, algorithm, key type, or wrong signing private key. | Check issuer and public fingerprint/`kid` from trusted source; never log full tokens. |
| Valid ID token yet API returns 401 | API expects access token with different audience/typ. | Inspect **token type and audience**; never disable signature checks. |
| JWT `aud` differs from RS config | Token was issued for another Resource Server. | Fix AS resource indicator/client registration; never loosen audience blindly. |
| Thousands of repeated unknown `kid`s | Attacker or buggy client causing unknown-kid storm. | Rate-limit JWKS refreshes and classify traffic. |
| OIDC login works yet API tokens fail | RP and RS use different policies. | Compare ID vs access tokens, issuer, audience, scope. |
| JWKS endpoint timeouts | AS/CDN/network failure, misconfigured cache policy. | Check reachability/TLS; use policy-valid cached keys or fail closed. |
| Metadata `issuer` differs from expected | Wrong tenant/path/issuer or bad config/redirect. | Reject provider; fix registration/metadata. |
| AS removed compromised key yet RS accepts tokens | Stale cache still holds old key or missing revocation. | Purge caches, update trust policy, check token state. |
| Token with rogue `jku` triggers internal host hit | Verifier fetched URL from untrusted header. | Block external key URLs, remediate SSRF, audit logs. |
| JWK exposes `d` on public endpoint | Private key compromise. | Trigger incident, revoke/rotate signing keys and affected tokens. |

### Logging without leaking tokens

You may log **trusted issuer, key ID, checked algorithm, verification failure category, cache version, and JWKS fetch HTTP status**. Never log **full ID/access/refresh tokens**, private keys, client secrets, or Authorization headers into logs/traces. Claims like `sub`/tenant in audits must follow privacy policy.

## 19. JWKS metadata security test matrix

Assume trusted OP `https://auth.example.test`, discovery publishing `jwks_uri=https://auth.example.test/oauth2/jwks`, OIDC Client `client_id=shop-web`, and Orders API audience `orders-api`.

| Scenario | Expected | What it proves |
|---|---|---|
| Discovery returns right `issuer` and configured JWKS URI | Key set fetched per policy. | Proper trust bootstrap. |
| Discovery `issuer` differs from expected issuer | **Reject**. | Issuer mix-up defense. |
| Token has attacker `iss` and `jku` pointing to attacker domain | **Reject**, never trust self-declared key. | Key substitution defense. |
| JWT `alg=none` where RS256 is required | **Reject**. | Algorithm allowlist. |
| JWT `alg=HS256` using RSA public key as HMAC secret | **Reject**. | RSA/HMAC confusion defense. |
| JWT `alg=RS256`, right issuer/`kid`, genuine signature | Proceed to check claims/profile. | Signature is only one layer. |
| JWT right `kid` yet bad signature | **Reject**. | Never trust `kid` over signature. |
| JWT carries missing `kid` with stale cache | Bounded refresh; reject if still missing. | Rotation and fail closed. |
| Attacker sends thousands of distinct `kid`s | Refreshes rate-limited/coalesced; no AS DDoS. | JWKS request-storm defense. |
| JWK `use=enc` used as signing verification key | **Rejected** unless profile/policy permits. | Key usage separation. |
| JWKS exposes private RSA `d`, `p`, `q` publicly | **Alert incident and rotate**. | Private key confidentiality. |
| JWKS has two signing keys sharing `kid` | Never pick randomly. | Deterministic safe key selection. |
| JWKS publishes public key B before OP signs with B | Verifiers prepare/refresh key smoothly. | Proper planned rotation. |
| OP signs with B while JWKS lists only A | B tokens rejected; rollout alert fires. | Never drop verification for availability. |
| OP removes A while valid A-signed tokens remain unexpired | A tokens fail; flags misconfigured overlap window. | Token TTL and key lifecycle alignment. |
| OP removes compromised key while RS caches it | Urgent cache purge/invalidation. | Key-compromise response. |
| JWKS endpoint returns 503 while valid cache remains per policy | Verify cached keys per policy; never trust other keys. | Availability vs trust balance. |
| JWKS endpoint 503, unknown key, no trusted cache | **Reject token**. | Fail closed. |
| ID token `aud=shop-web` with valid signature | RP proceeds to validate OIDC claims. | Correct recipient. |
| ID token `aud=shop-web` presented to Orders API | **Orders rejects**. | Cross-token confusion defense. |
| JWT access token `aud=billing-api` presented to Orders | **Orders rejects**. | Audience validation. |
| Access token valid issuer/audience yet missing `orders:read` | **Orders rejects**, usually 403 when token valid. | Scope authorization. |
| Token valid issuer/audience/scope yet order in another tenant | **Orders rejects**. | Object/tenant authorization. |
| Multi-issuer sharing `kid=key-1` | Each token uses only its trusted issuer's key. | Cache namespacing. |
| Token header has `x5u` pointing to internal metadata IP | Never fetch arbitrary URL; no SSRF. | Key source restrictions. |
| JWS header carries unrecognized `crit` | **Reject**. | JOSE critical header handling. |
| Opaque token passed to JWT decoder | Never decode/verify as JWS; use introspection. | Token format separation. |
| RP receives ID token with wrong transaction `nonce` | **Reject** despite valid signature. | OIDC transaction binding. |
| Validly signed token past `exp` | **Reject**. | Time validation. |
| JWKS returns oversized JSON or excessive keys | Enforce fetch/parse limits and policy. | DoS resistance. |
| JWK `alg` differs from system algorithm allowlist | **Reject key/unsupported algorithm**. | Metadata never overrides policy. |

Run this matrix **across OP/AS, OIDC Client, and Resource Server**. Unit tests confirming only "decoded JWT payload" or "downloaded JWKS" **do not prove signature, issuer, audience, and object authorization work**.

## 20. Practice scenarios

**Scenario A — Client fetches keys from header.** A JWT carries `jku=https://attacker.example/jwks`. Seeing a valid HTTPS URL, the developer fetches keys from it to verify. Is this safe?

**Explanation:** No. Token headers are caller-supplied; an attacker can supply their own keys to sign tokens or force requests to dangerous URLs. Use JWKS from the **trusted issuer's** metadata/config only.

**Scenario B — Same `kid`, different tenants.** Issuer A and Issuer B both name a key `k1`. Can the RS cache `global[k1]` and share it?

**Explanation:** No. `kid` is not globally unique. Select keys within the specific issuer's trust domain and verify exact `iss`.

**Scenario C — JWT looks valid.** A JWT decodes cleanly, shows `sub=user-123`, `scope=admin`, and matching `kid`. Should access be granted?

**Explanation:** No. Verify signature with a trusted key, check issuer, audience, expiry, token type, and object permissions. Unverified headers/claims confer zero authority.

**Scenario D — Rotation causes 401s.** The OP began signing with B before publishing B in JWKS. Clients reject new tokens. What is the fix?

**Explanation:** Planned rotation should publish public key B **before** signing with private key B; allow verifier caches to update while keeping A so old tokens still verify. Never disable JWT verification to clear 401s.

**Scenario E — Compromised private key.** The OP detects signing key A was exfiltrated. Should A remain in JWKS until tokens reach TTL?

**Explanation:** Not under normal planned rotation rules. This is a **compromise**: revoke A, invalidate caches/verification policy, assess revoking/reissuing tokens, and run emergency investigation.

**Scenario F — ID token calling Orders.** A client holds an ID token `aud=shop-web`, validly signed by the OP. Orders API trusts the same issuer/JWKS. Will Orders accept it?

**Explanation:** No. ID tokens are for the RP. Orders requires an **access token** with matching audience/orders scope/type and data permissions.

**Scenario G — JWKS endpoint temporarily returns 503.** The RS holds a valid cached key yet receives a new unknown `kid`. Can it pick another key to avoid an outage?

**Explanation:** No. Cached trusted keys may verify tokens signed by those keys per policy, yet an unknown key has no verification basis and must be rejected while retrying JWKS within bounds.

**Scenario H — RS256 and HS256.** A JWT header switches to HS256, and the code passes the RSA public key as the HMAC secret, reporting a valid signature. What went wrong?

**Explanation:** **Algorithm confusion**: key type and algorithm were not enforced together. Permit only configured algorithms and never use an RSA public key as a symmetric key.

**Scenario I — Key with `use=enc`.** JWKS lists an RSA public encryption key and a separate signing key. An RS256 JWT specifies the encryption key's `kid`. What should the system do?

**Explanation:** Reject for mismatched key usage; never accept any RSA key merely because `kty` matches.

**Scenario J — Right scope, wrong object.** An access token has valid signature, `aud=orders-api`, and `scope=orders:read`, yet user-123 requests tenant B's order. Outcome?

**Explanation:** Deny for missing cross-tenant authorization. JWKS proves a trusted key signed the token, **not** that the user has rights to every order.

**Scenario K — Does seeing `x5c` establish trust?** A JWK from an unverified source includes `x5c` with a valid-looking certificate chain. Can that establish trust in the issuer?

**Explanation:** No. You must establish **source trust** for the key, issuer, and profile, plus chain/key binding checks if used. Certificates do not let you skip trust anchors and audiences.

**Scenario L — Opaque access token.** Orders API receives a random dot-free string and tries verifying it via JWKS. Does that fit?

**Explanation:** No. For opaque tokens, the RS uses configured introspection/state lookup and checks returned metadata. JWKS does not turn opaque tokens into JWTs.

## JWKS metadata deployment checklist

1. **Lock down trust anchors:** allowlist permitted issuers with exact issuer matching; never trust self-asserted `iss`/`jku` from unverified tokens.
2. **Fetch right metadata:** retrieve OIDC Discovery/provider config from trusted issuers, verifying `jwks_uri` and TLS.
3. **Separate token profiles:** distinguish OIDC ID tokens, RFC 9068 JWT access tokens, and opaque tokens; never share one validation policy.
4. **Select keys from right source:** bind JWKS to issuer, treat `kid` as a hint, filter `kty`/`use`/`key_ops`/`alg` per policy.
5. **Pin algorithms deliberately:** RS256/ES256/... per profile; reject `alg=none` and RS/HS confusion.
6. **Protect key material:** keep JWKS public-only; store private signing/decryption keys in KMS/HSM/keystores; never expose secrets.
7. **Verify signatures with JOSE/JWT libraries:** never hand-roll crypto or decode payloads alone.
8. **Validate ID tokens per OIDC:** issuer, Client audience, exp/iat, azp, nonce/auth_time/hashes where applicable.
9. **Validate JWT access tokens per RS:** issuer, API audience, type, exp/nbf, scope, sender proof if needed, and object/tenant authorization.
10. **Manage key rotation:** publish-new-before-sign, retain old public key through planned overlap, stop old signing, and retire keys safely.
11. **Build safe caching:** TTL/ETag where supported, rate-limited unknown `kid` refreshes, never fetch JWKS per request, fail closed.
12. **Prepare for compromise:** revoke signing keys, purge caches, assess/revoke/reissue tokens, monitor verifiers still trusting old keys.
13. **Block URL/key injection:** disallow off-policy `jku`/`x5u`, enforce SSRF defenses, cap redirects/size/time.
14. **Isolate multi-issuer/multi-tenant:** partition caches and policies per issuer, blocking AS mix-up and cross-tenant acceptance.
15. **Test failure paths:** invalid signatures, expired tokens, wrong issuer/audience, none/HS confusion, duplicate/unknown `kid`, rotation, JWKS outages, private key exposure, token substitution, and BOLA.

## Key takeaways

**JWKS metadata is not an authorization mechanism: it is how OpenID Providers/Authorization Servers publish and clients locate public keys to verify token signatures.** Applications start from a **trusted issuer**, fetch **OIDC Discovery metadata**, bind **`jwks_uri`** to that issuer, and select the right JWK by `kid`, algorithm, key type, and key usage before verifying the JWS signature. **`kid` is neither a secret nor a global identifier, and `jku`/`x5u` inside tokens must never choose trusted key sources.** Key rotation demands overlap caches/TTLs and emergency runbooks for compromised private keys. Even when an ID token/JWT access token signature passes, recipients must still verify **issuer, audience, token type, expiration, matching nonce/claims, and per-resource permissions**. For **opaque tokens**, use introspection instead of JWKS. Protecting private keys, failing closed during JWKS outages, and separating OP/RP/Resource Server boundaries form the bedrock of secure token verification.

### References

- [OpenID Connect Discovery 1.0 — Provider Configuration and jwks_uri](https://openid.net/specs/openid-connect-discovery-1_0.html)
- [OpenID Connect Core 1.0 — ID Token and validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — OpenID Connect / OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html)
