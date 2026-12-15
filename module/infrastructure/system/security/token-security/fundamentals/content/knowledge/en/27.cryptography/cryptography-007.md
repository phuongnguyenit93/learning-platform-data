# Signature verification

A resource server receives a string that looks like a JWT, consisting of three dot-separated segments. After Base64URL decoding, the payload has `sub=user-123`, `role=ADMIN`, and an unexpired `exp`. The application immediately trusts that data to allow administrative actions. This is a critical vulnerability: **being able to decode a JWT does not mean its signature has been verified**, and even a **valid signature is not enough to grant access** if the issuer, audience, token type, scope, or permissions on the resource are wrong.

**Signature verification** is the process of verifying the integrity and origin of signed content using a trusted key under an allowed algorithm. In the OAuth 2.0/OpenID Connect (OIDC) ecosystem, this operation is especially important when an **access token or ID token is represented as a JWS-signed JWT**. A signature only guarantees that the signed content has not been modified and was created by a party holding the matching signing key; **it does not by itself determine that the token is authorized for use at the current API**.

This lesson belongs to the **Cryptography** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It covers the foundations of digital signatures/MACs, JWS/JWT structure and the algorithms HS256/RS256/PS256/ES256/EdDSA, trust anchor setup, JWKS, key rotation, protection against algorithm/key confusion, claim and token-type verification, Java/Spring Security implementation, JWT/opaque token boundaries, and security test cases.

## 1. Which question does signature verification answer?

Suppose the Orders API receives an access token as a JWT:

```text
Authorization: Bearer BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

There are three different questions:

| Question | Mechanism that answers it |
|---|---|
| **Has the content been modified since it was signed?** | JWS/MAC signature verification over the exact signing input. |
| **Was the token issued by a trusted party?** | Trust anchor, configured public key or shared secret per issuer, plus checking the `iss` claim. |
| **Can this token be used for the current request?** | Checking `aud`, `exp`, `nbf`, token type, `scope`/authority, client, tenant, owner, and revocation state. |

For example, an attacker modifies the payload from `"scope":"orders.read"` to `"scope":"orders.approve"` while keeping the signature intact. If the RS verifies properly, the signature **no longer matches**, and the request must be rejected.

Conversely, an access JWT **with a valid signature from the issuer** but `aud=payments-api` is still **invalid for the Orders API**. This is why **cryptographic validity** must be distinguished from **authorization validity**.

## 2. Digital signatures, MACs, and encryption: do not conflate them

| Mechanism | Keys | Properties achieved | Not provided automatically |
|---|---|---|---|
| **Asymmetric signature** | Issuer signs with private key; verifier checks with public key. | Integrity and confirmation that the holder of the corresponding private key signed it. | Confidentiality, authorization, automatic replay protection. |
| **MAC/HMAC** | Issuer and verifier use the same shared secret. | Integrity and authentication among parties sharing the secret. | Proof of which party in the secret-holding group created the MAC; confidentiality. |
| **Authenticated encryption** | Encryption/authentication keys per algorithm. | Ciphertext confidentiality and integrity under the security model. | A public signature verifiable with a public key. |
| **Plain hash** | Keyless. | Detects changes when compared against a trusted digest. | Protection against an attacker modifying the payload **and recomputing the hash**. |

A JWT signature **does not encrypt the payload**. Anyone holding a standard JWS Compact string can Base64URL decode the header and payload, even without the verification key. **Do not place passwords, refresh tokens, private keys, or unnecessary personal data in claims**.

### Comparison example

```text
SHA-256(payload):
  Anyone can compute a new hash if they modify the payload.

HS256(payload, secret):
  Only a party holding the secret can produce a valid MAC.

RS256(payload, privateKey):
  The private-key holder signs; the RS uses the public key to verify.

JWE encryption:
  Conceals content under the key set/algorithm; does not replace the full
  signature and claims verification policy when a profile requires JWS.
```

In OAuth/OIDC, choose the right mechanism according to the **agreed token format and profile**, rather than seeing three segments and assuming it is an "encrypted token".

## 3. How do JWS, JWT, JWE, and opaque tokens differ?

- **JWT (RFC 7519)** describes a representation of a set of claims, which can be protected by **JWS** or **JWE** depending on the profile.
- **JWS (RFC 7515)** represents signed or MACed content; **JWS Compact Serialization** typically has **3 segments**.
- **JWE (RFC 7516)** represents encrypted content; **JWE Compact Serialization** typically has **5 segments**. For nested JWTs, both encryption and signature must be handled according to the profile and order.
- **Opaque access token** is an identifier string whose claims the RS cannot parse directly; its state/metadata usually must be checked via **introspection** or a trusted source on the AS side.
- **ID token** is a JWT in OIDC checked by the RP for identity; an **access token** is intended for the RS. A token with a valid signature can still be used for the wrong purpose.

| Input data | What should be done? |
|---|---|
| JWS-signed JWT access token | Verify signature and validate all claims/type according to the API profile. |
| JWT ID token | Perform OIDC ID Token Validation at the RP, including signature/issuer/audience/time/nonce when present. |
| Opaque access token | Use introspection or a trusted status service; do not split and guess claims. |
| JWE/nested JWT | Decrypt with a valid key/algorithm, verify the inner signature when required by the profile, then validate claims. |
| Refresh token | Use only with the refresh grant at the AS; never accept at a business API. |

**Do not send an ID token to a resource API** just because it was issued by the same OP/AS. The RS needs a token intended for it with full authorization.

## 4. JWS Compact structure and signed bytes

A typical JWS Compact looks like:

```text
BASE64URL(UTF8(protected header))
.
BASE64URL(payload bytes)
.
BASE64URL(signature bytes)
```

JWS Signing Input per RFC 7515:

```text
ASCII(
  BASE64URL(UTF8(protected header))
  + "."
  + BASE64URL(payload bytes)
)
```

The dot between the two segments is **a literal ASCII character byte**. The verifier must use **the exact two encoded segments sent over the wire**, rather than re-serializing JSON and verifying.

### Example of readable header and payload

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "rsa-2026-11"
}
```

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

These two objects are **illustrative data**, not a real token. When signing, the issuer Base64URL-encodes **the exact JSON byte sequence**. Property ordering, whitespace, and character escaping can produce different bytes; the verifier **must not run JSON.stringify again** to compute the signature.

### Base64URL is not encryption

Base64URL uses a URL-safe alphabet, typically **without `=` padding** in standard JWT Compact format. Any decoder can read the content easily, yet **cannot forge a valid signature** without the signing key.

## 5. Step-by-step JWS verification with clear boundaries

```mermaid
flowchart TD
    T[Receive token at API] --> SHAPE{Valid token structure per profile?}
    SHAPE -- No --> DENY[Reject / 401]
    SHAPE -- Yes --> CONF[Select trust config by allowed API/issuer]
    CONF --> HEADER[Read protected header as UNTRUSTED data]
    HEADER --> ALG{alg/kty/key permitted by policy?}
    ALG -- No --> DENY
    ALG -- Yes --> KEY[Select key from trusted JWKS/secret]
    KEY --> SIG{Verify signature over encoded header.payload?}
    SIG -- No --> DENY
    SIG -- Yes --> CLAIM{iss/aud/exp/nbf/type valid?}
    CLAIM -- No --> DENY
    CLAIM -- Yes --> AUTH{scope, tenant, owner, revoke state valid?}
    AUTH -- No --> FORBID[Reject / 403 or 401 by error]
    AUTH -- Yes --> ALLOW[Allow operation]
```

A pipeline can reorder internal checks for optimization, but **must never grant authorization from an unverified payload**. Failures in signature/issuer/audience/time/token type typically result in `401 invalid_token`; missing scope or business authorization violations typically return `403` per RFC 6750 and the API contract.

## 6. Algorithm `alg`: who gets to decide?

The protected header contains the `alg` field. For example:

```json
{"alg":"RS256","kid":"rsa-2026-11","typ":"JWT"}
```

**`alg` lives inside a caller-supplied token**, so it must not be treated as unconstrained permission to choose the verification algorithm.

Proper design:

1. The system configures an **algorithm allowlist** per issuer/token profile.
2. Read `alg` from the header only to **verify it complies with policy**.
3. Select a verification key of the **right type** registered/trusted for that algorithm.
4. Do not allow tokens to downgrade to weak algorithms or `none`.
5. Never reinterpret a public key as an HMAC secret just because the header claims HS256.

**Do not accept an algorithm simply because the cryptographic library "supports" it.** A library supporting `none`, HS256, and RS256 does not mean this API is allowed to accept all three.

## 7. HS256: HMAC-SHA-256 and shared-secret limitations

**HS256** is JWS using **HMAC-SHA-256**. Both the issuer and the verifier use **the same secret key**.

```text
mac = HMAC-SHA-256(sharedSecret, signingInput)
verify = constantTimeCompare(mac, receivedSignature)
```

Per RFC 7518, the HMAC key must be sufficiently strong (for HS256, at least a size matching the 256-bit output of SHA-256). **Do not use short passwords, emails, client IDs, or predictable strings as an HS256 secret**.

### Architectural risk across multiple resource servers

If Orders API, Payments API, and Reports API all hold the AS's **HS256 signing secret** to verify JWTs, **any RS whose secret leaks can also mint valid MACs**. When multiple verifiers need to verify without being allowed to sign, asymmetric signatures provide a cleaner trust boundary: **the AS holds the private key, and RSs only hold the public key**.

HS256 is not inherently "insecure"; risks typically stem from **shared-secret management, secret distribution, entropy, and unintended token-minting capability**.

### Never use a public key as an HMAC secret

A dangerous form of **algorithm confusion**: an RS expects to verify RS256 using an RSA public key, but a forged token declares `alg=HS256`, and a buggy verifier passes the public key bytes as the HMAC secret. Since the public key is public, an attacker can compute the matching MAC.

Defense: **bind keys and algorithms in configuration**, rather than using a single multipurpose string key variable for HS/RS.

## 8. RS256: RSA asymmetric signature

**RS256** uses the RSA signature scheme **RSASSA-PKCS1-v1_5** with SHA-256 per JWA (RFC 7518).

- The Authorization Server signs with an **RSA private key**.
- The Resource Server verifies with an **RSA public key** obtained from a trusted source.
- The public key can be distributed via JWKS; the RS **does not need to hold the private key**.
- The key modulus must meet applicable standards/sizes; RFC 7518 requires an RSA key size of at least **2048 bits** for JWA RSA algorithms.

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS Endpoint
    participant RS as Resource Server
    AS->>AS: Build JWT header + claims
    AS->>AS: Sign RS256 with RSA private key
    AS-->>RS: Access JWT via client request
    RS->>JWKS: Fetch/refresh public JWKS for pinned issuer
    JWKS-->>RS: RSA public key with registered kid
    RS->>RS: Verify RS256 signing input
    RS->>RS: Check iss/aud/exp/scope/tenant
```

**A valid RSA signature only proves the token was signed by the private key corresponding to the selected public key**. Proving that **it belongs to the trusted issuer** is the job of trust configuration/JWKS, and cannot be derived from the signature alone.

## 9. PS256: RSA-PSS differs from RS256

**PS256** uses **RSASSA-PSS** with SHA-256, MGF1 SHA-256, and salt parameters compliant with JWA.

| Property | RS256 | PS256 |
|---|---|---|
| RSA scheme | RSASSA-PKCS1-v1_5 | RSASSA-PSS |
| Hash | SHA-256 | SHA-256 |
| Signature encoding | RSA signature octets | RSA signature octets |
| Verifier configuration | PKCS#1 v1.5 | Must configure PSS with exact parameters |
| Interchangeable at will? | **No** | **No** |

Do not treat PS256 and RS256 as "both RSA/SHA256 so they can be verified with the same JCA call". For instance, `Signature.getInstance("SHA256withRSA")` in JCA corresponds to RS256, **not** PS256. For PSS, use a reputable JOSE library or configure `RSASSA-PSS` and `PSSParameterSpec` accurately.

Choose algorithms based on **issuer contract, security policy, and client/RS support**, not on guessing from the incoming token.

## 10. ES256: ECDSA and DER/JWS encoding differences

**ES256** uses ECDSA with **P-256** and SHA-256.

In JWS, an ES256 signature is encoded as a **fixed concatenation `R || S`**, each component 32 bytes (64 bytes total), **not the ASN.1 DER sequence** commonly produced/expected by some cryptographic APIs.

```text
JWS ES256 signature:
  R (32 bytes) || S (32 bytes) = 64 bytes

Some Java JCA ECDSA APIs:
  Signature.getInstance("SHA256withECDSA")
  produces/accepts ECDSA signatures in ASN.1 DER format
```

Therefore, **do not pass the raw 64-byte JWS ES256 signature directly into a JCA verifier expecting DER** or apply ad-hoc manual conversions without proper normalization. Use Nimbus JOSE + JWT or a JOSE library that handles encoding, curve/key validation, and signature errors properly.

**Do not mix EC key curves:** `ES256` uses P-256; `ES384` uses P-384; `ES512` uses P-521. The algorithm, key type, and curve must all conform to policy.

## 11. EdDSA/Ed25519 and library support

In JOSE, `EdDSA` (RFC 8037) describes signatures using supported EdDSA curves, commonly **Ed25519**.

- The issuer signs with an Ed25519 private key.
- The RS verifies with a pinned/trusted public key per issuer.
- JWK key types for OKP use fields such as `kty=OKP`, `crv=Ed25519`, and `x`.
- Do not assume every runtime/JDK/JOSE library supports `EdDSA` with identical configuration.

Example header:

```json
{"alg":"EdDSA","kid":"ed25519-2026-11","typ":"at+jwt"}
```

**Note:** `typ=at+jwt` is a token-type identifier for the JWT access token profile, not a field proving the token is already authorized. Cryptographic key/alg and claims still must be verified.

When selecting EdDSA, check runtime support, organizational/FIPS rules where applicable, and key rotation readiness—do not add an algorithm to the allowlist simply because a public key appears in JWKS.

## 12. `alg=none`: why must it be rejected in access-token/API contexts?

The JWS/JWT specifications once described **Unsecured JWT/JWS** with `alg=none` for narrowly defined cases. However, **an API using access tokens for authorization must not accept a token lacking trusted cryptographic proof just because the header states `none`**.

Forgery example:

```text
header:  {"alg":"none","typ":"JWT"}
payload: {"sub":"admin","aud":"orders-api","scope":"orders.approve"}
signature: <empty>
```

If an RS merely Base64URL-decodes and trusts the claims, an attacker can promote themselves to admin.

**Clear policy:** in this system, access/ID JWTs must be signed with a registered algorithm or protected under another explicit profile; `alg=none` is rejected. Never "fall back to unsigned" when the JWKS endpoint is unreachable.

## 13. `kid` is only a key-lookup hint, not a source of trust

The protected header often includes `kid`:

```json
{"alg":"RS256","kid":"rsa-2026-11","typ":"JWT"}
```

`kid` is a key identifier **carried inside the token**. It helps the verifier locate the right key within the **already trusted** key set.

**Do not**:

- Use `kid` directly as a file path, e.g., reading `/keys/<kid>` without strict validation.
- Interpolate `kid` into a URL to fetch a public key from the Internet.
- Use `kid` in an unparameterized SQL/query statement.
- Use issuer A's `kid` to look up issuer B's key in a global map.
- Fall back to a caller-supplied public key when `kid` is missing or not found.

**Do**:

- Bound the length and allowed charset of `kid` per implementation.
- Search for keys only inside the configured **trusted issuer JWKS/key ring**.
- Match key type, algorithm, usage/operations, and key status.
- Verify the signature and all claims after selecting the key.
- If no matching key is found, **fail closed**, optionally performing a controlled JWKS refresh.

**`kid` is not a globally unique identifier.** Two issuers can both use `kid=rsa-1`; key lookup must be scoped to the issuer/trust domain.

## 14. JWKS: where do public keys come from and how are they trusted?

A **JSON Web Key Set (JWKS)** is a collection of JWKs holding public metadata/key material for verifiers. Example of an RSA public JWK:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "rsa-2026-11",
      "alg": "RS256",
      "n": "RSA_MODULUS_BASE64URL_PLACEHOLDER",
      "e": "AQAB"
    }
  ]
}
```

This is a **structural placeholder**, not a real key sufficient for verification. A real modulus `n` must be generated/issued by the signing system and meet safe size requirements.

### The trust chain must start from configuration, not from the token

An RS knows in advance:

```text
Trusted issuer:
    https://id.example.test

Trusted metadata/JWKS:
    Fetched from OIDC/OAuth AS discovery of the configured issuer
    or a pinned, vetted JWKS URI.

Allowed alg:
    RS256

Expected audience:
    orders-api
```

Trusted flow: configured issuer → metadata/JWKS URI of that issuer → HTTPS + hostname verification → JWK matching `kid`/`kty`/`alg` → signature → claims.

**Do not invert the chain:** receiving a JWT → trusting an unverified `iss` → calling an arbitrary URL from the payload/header → trusting the returned key → treating the token as valid. In multi-issuer systems, an unverified issuer may be read **only as a selection hint against a fixed allowlist**, after which `iss` must still match the key's exact trusted issuer along with audience/policy.

## 15. Defending against `jku`, `x5u`, and embedded-key injection

Some JWS headers support parameters such as `jku` (JWK Set URL), `x5u` (X.509 URL), `x5c` (certificate chain), or `jwk` (embedded key).

An attacker can sign a token with **their own private key** and set `jku=https://attacker.example.test/jwks.json`. If the RS fetches that URL and trusts the returned public key, the signature will verify **using the attacker's key**, even though it is **not the trusted issuer**.

```mermaid
flowchart TD
    ATT[Attacker self-signs token] --> H[Header jku points to attacker JWKS]
    H --> BAD{Verifier trusts URL in header?}
    BAD -- Yes --> LOAD[Fetch attacker public key]
    LOAD --> FAILSEC[Signature verifies but trust is wrong]
    BAD -- No --> TRUST[Use pinned issuer JWKS only]
    TRUST --> CHECK{Trusted matching key exists?}
    CHECK -- No --> DENY[Reject]
    CHECK -- Yes --> VERIFY[Verify + claim validation]
```

**Rule:** do not treat key-location or key-embedding headers as authoritative unless governed by a strict authentication profile and allowlist. Only trust a certificate/JWK after **key trust validation and issuer binding**—never treat a mathematical match against an arbitrary key as sufficient.

### Defending against SSRF when fetching JWKS

- Pin the issuer/metadata origin and require HTTPS.
- Do not follow arbitrary cross-origin redirects.
- Never fetch user-controlled URLs, private/link-local IPs, or arbitrary hostnames.
- Verify TLS certificates and hostnames properly.
- Bound response size, timeouts, content type/schema, and key count.
- Cache and rate-limit refreshes so unknown `kid` values cannot trigger DoS.

## 16. Key rotation and token lifetimes

The AS can rotate signing keys periodically or after an incident. During a transition window, the JWKS may publish **multiple public keys**:

```text
K1: old signing key, stopped issuing new tokens
K2: current signing key, issuing new tokens

Unexpired JWT signed with K1 → RS may still need K1 to verify.
New JWT signed with K2 → RS must refresh JWKS to obtain K2.
```

**Safe rotation:**

1. Generate the new key in the key manager/HSM per policy.
2. Publish public key K2 before or alongside activating K2 per the rollout plan.
3. Sign new tokens with K2; retain public K1 for still-valid older tokens if there is no compromise.
4. Allow RSs to perform controlled JWKS refreshes and monitor the unknown-`kid` rate.
5. Remove K1 after tokens signed by K1 expire plus an appropriate clock skew/caching window, unless revocation is required.
6. Audit key IDs/algorithms and rollout errors without logging tokens.

**If private signing key K1 is compromised**, do not follow the rule "keep K1 until all tokens expire". That is a **key compromise**; coordinate removing K1 from trusted keys, assess the blast radius, block forged tokens, arrange reauthentication/re-issuance, and ensure RSs update their trust state.

### How should unknown `kid` be handled?

- Trigger a **rate/budget-limited JWKS refresh** to avoid rejecting newly rotated tokens.
- If no matching key is present after refresh, **reject**.
- Do not try every issuer's JWKS or every URL in the header.
- Do not "temporarily skip verification" because a new key has not propagated yet.

## 17. Checking `crit` and header extensions

JWS defines the `crit` header parameter to indicate extensions that **must be understood and processed** by the verifier. If a token carries a critical extension that the verifier does not support, it **must be rejected**, not ignored while still accepting the signature.

Illustrative example requiring caution:

```json
{
  "alg": "RS256",
  "crit": ["custom-policy"],
  "custom-policy": "special-meaning"
}
```

If the application cannot understand/enforce `custom-policy` according to the profile, **reject**.

In particular, JWS also defines **`b64=false`** (RFC 7797) for unencoded payloads, which is a conditional extension with a different signing input calculation. Standard OAuth/OIDC JWTs must adhere to their valid profile; **do not write a custom "split on dot, decode three parts" parser that blindly accepts arbitrary JWS variants**.

**For standard access JWTs, prefer a JOSE library locked to the target profile**, rather than enabling generic JWS extensions unconditionally.

## 18. Valid signature with wrong `iss` must still be rejected

Suppose an RS trusts two internally issued public keys, but Orders API only accepts issuer `https://id.example.test`.

Token:

```json
{
  "iss": "https://other-id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1795410600
}
```

Even when the signature verifies against a valid public key from another key store, **the issuer does not match the trust policy**. It must be rejected.

**Issuer is both a namespace and a trust boundary.** `sub=user-123` from issuer A is not automatically the same user as `sub=user-123` from issuer B. An RS must not merge identities merely because `sub` or `kid` collides.

### Note on issuer read order

To select the right JWKS in a multi-issuer system, some implementations read the unverified `iss` as a **routing hint**. Selection must be restricted to the configured trusted-issuer allowlist; after verification, `iss` must still be checked for an exact match. **Never turn an issuer hint into permission to fetch arbitrary URLs**.

## 19. Valid signature with wrong `aud` must still be rejected

An access token contains:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "payments-api",
  "scope": "payments.read",
  "exp": 1795410600
}
```

Orders API must reject this token, even though the same trusted AS issued it and the signature is completely valid.

| Claim | What is it checked for? |
|---|---|
| `iss` | Issuing authority and trust domain. |
| `aud` | Intended resource server or client receiving the token. |
| `sub` | Subject within the issuer namespace. |
| `client_id` / `azp` | OAuth client/authorized party per the token profile. |
| `scope` / `scp` | Granted permission set per the AS contract. |
| `exp`, `nbf`, `iat` | Validity window and issuance timestamp. |
| `jti` | JWT identifier useful for denylist/replay detection per policy. |

**`aud` in an OIDC ID token is usually the RP client ID**, whereas `aud` in an access token targets the RS. An RS must not accept an ID token and treat `aud=orders-web` as proof of API authorization.

## 20. Time claims: `exp`, `nbf`, `iat`, and clock skew

**A signature has no concept of "expiration".** A digital signature can verify cleanly for a JWT that expired long ago.

| Claim | What must be checked |
|---|---|
| `exp` | Reject once past token expiration, accounting for small policy-defined clock skew. |
| `nbf` | Do not accept before the not-before time. |
| `iat` | Reasonable issuance time; combine with max-token-age policy when needed. |
| `auth_time` | OIDC user authentication freshness when `max_age`/reauthentication is required. |
| `jti` | Used for revocation/replay status if designed by the system. |

JWT NumericDate represents **seconds since the Unix epoch**, not Java `System.currentTimeMillis()` milliseconds.

### Example

```text
issued_at     = 1795410000
expires_at    = 1795410600
ttl           = 600 seconds
allowed_skew  = 30 seconds per specific policy
```

Do not configure excessive skew to "work around clock drift" because it widens the token acceptance window. Use time synchronization (NTP) and monitor drift.

**An access JWT with a valid signature whose `exp` has passed must still be rejected** unless covered by an explicit, safe exception profile; never use a recent `iat` to override `exp`.

## 21. Token type confusion: access JWT vs ID token

An OP may sign both **ID token JWTs** and **JWT access tokens** using **the same signing key**. Consequently, **verifying against the same public key does not prove the token has the right purpose**.

| Property | OIDC ID token | OAuth JWT access token |
|---|---|---|
| Intended recipient | **Relying Party/client**. | **Resource Server/API**. |
| Audience | RP's Client ID. | Resource/API identifier. |
| Purpose | Confirm authentication. | Authorize resource access with scope/authorization. |
| Claims to check | OIDC `iss`, `aud`, `azp` if applicable, `nonce` if requested, time and hash claims per flow. | Access-token profile, `iss`, `aud`, `exp`, token type, scope, and RS policy. |
| Allowed to call business APIs? | **No.** | Yes, if valid for the RS/operation. |

### `typ` and explicit typing

RFC 8725 recommends **explicit typing** to mitigate cross-JWT confusion. RFC 9068 defines the JWT access token profile with protected header `typ` set to `at+jwt` or `application/at+jwt` per profile.

```json
{
  "alg": "RS256",
  "kid": "rsa-access-2026-11",
  "typ": "at+jwt"
}
```

**`typ` is signed header data, but it only matters if the verifier actually enforces it against the token profile.** When enabling `at+jwt` validation, ensure the library handles type values properly for its version/config; avoid letting a default `JWT` type check inadvertently block compliant tokens or bypass profile requirements.

If the AS uses a custom claim like `token_use=access`, validate it against the **issuer's contract** rather than assuming every OAuth server sets that claim. **Token type and audience must be validated alongside the signature**, not just one of the three.

## 22. OIDC ID Token verification has its own requirements

In an OIDC Authorization Code flow, the RP receives an ID token from the OP. In addition to verifying the JWS signature (unless validation is specifically defined otherwise by the profile/flow), the RP must check per **OpenID Connect Core**:

- **`iss`** matches the configured OP issuer.
- **`aud`** contains the RP's client ID.
- **`azp`** when required based on audience count/specification.
- **`exp`, `iat`**, and timing constraints.
- **`nonce`** matches the Authentication Request **if the RP sent a nonce**.
- **`auth_time`** when `max_age`/reauthentication is required.
- **`at_hash`/`c_hash`** per flow/profile when mandatory.
- Key/algorithm aligned with the client–OP registration, never picked arbitrarily from the token header.

**An ID token with a valid signature but the wrong nonce must be rejected when a nonce was used**, as it may originate from another login transaction.

Likewise, an ID token can contain personal information, so never log raw payloads or send it to an RS as a Bearer access token.

## 23. Signature verification does not stop Bearer token replay

A valid Bearer access token can be **copied verbatim** without altering a single byte. Its signature remains valid.

```text
T0: AS issues token T, signed with RS256.
T1: Client uses T at Orders API.
T2: Attacker steals T from logs/device.
T3: Attacker calls Orders API with the exact same T.
T4: RS verifies signature succeeds -> must still enforce other layers.
```

Mitigations:

- Short access-token TTL.
- Minimal `aud`/`scope`; object/tenant authorization.
- Secure token storage, TLS, protection against XSS/log leaks.
- Revocation/denylist/grant state or RFC 7662 introspection when needed.
- **Sender-constrained tokens**: DPoP (RFC 9449) or mTLS-bound (RFC 8705), if client/RS support and properly verify proof-of-possession.
- Replay detection on `jti`/proofs/nonces according to the **applicable profile**, without treating a JWS `jti` as a one-time token for every request.

**Signature verification proves the token was not altered; it does not prove the bearer is the original party to whom the token was issued.**

## 24. Revocation and signing key rotation are separate concerns

A properly signed JWT access token using K1 continues to verify throughout its lifetime. If a user logs out or the token is suspected compromised:

- **Token revocation**: the AS marks the token/grant/family invalid; RSs must learn and enforce this via denylist, introspection, or status checks.
- **Signing key rotation**: the AS switches to a new key for future tokens; retaining K1 to verify older tokens **does not automatically revoke K1-signed tokens**.
- **Signing key compromise**: an attacker can mint valid tokens with the leaked private key; this is a severe trust-anchor incident that may require removing the key from JWKS/trusted key sets.

| Action | Old K1 tokens | New K2 tokens |
|---|---|---|
| K1 only stops signing, remains trusted for verification | May remain valid until `exp`. | Verified with K2. |
| Grant/token revoked, but RS ignores status | May still be accepted by RS. | Depends on grant/issuance policy. |
| K1 removed from trust due to compromise | K1 tokens rejected by updated RSs. | K2 tokens can continue if trust is clean. |

**Do not use key rotation as a default substitute for per-token logout/revocation**, and never keep a compromised key just to avoid disruption.

## 25. Java 17: RS256 verification demo with JCA

To see the exact bytes being signed, you can write a **cryptographic verification demo** using an RSA public key obtained from a secure trust store.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Signature;
import java.security.interfaces.RSAPublicKey;
import java.util.Base64;

public final class Rs256SignatureDemo {
    private Rs256SignatureDemo() {}

    /**
     * Illustrates only the crypto step for RS256 JWS Compact.
     * trustedPublicKey was already resolved from a trusted issuer.
     *
     * NOT a complete JWT validator:
     * does not parse/check alg, typ, kid, iss, aud, exp, scope, ...
     */
    public static boolean verify(
            String compactJws,
            RSAPublicKey trustedPublicKey)
            throws GeneralSecurityException {

        if (compactJws == null || trustedPublicKey == null) {
            return false;
        }

        String[] parts = compactJws.split("\\.", -1);
        if (parts.length != 3
                || parts[0].isEmpty()
                || parts[1].isEmpty()
                || parts[2].isEmpty()) {
            return false;
        }

        final byte[] signatureBytes;
        try {
            signatureBytes = Base64.getUrlDecoder()
                .decode(parts[2]);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // Verify the EXACT 2 encoded segments received,
        // without decoding + JSON re-serializing before verification.
        byte[] signingInput =
            (parts[0] + "." + parts[1])
                .getBytes(StandardCharsets.US_ASCII);

        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(trustedPublicKey);
        verifier.update(signingInput);

        return verifier.verify(signatureBytes);
    }
}
```

**Clear boundary:** this is only an RSA PKCS#1 v1.5 SHA-256 signature example. **Never use this function alone to authenticate JWTs**. A production validator must also verify protected header `alg=RS256` against an allowlist, canonical/valid Base64URL structure, key matching, `typ`, critical extensions, and all claims. This function does not resolve JWKS or issuers and does not handle JWE, ES256, PS256, or `b64=false`.

**Never use `SHA256withRSA` to verify HS256 or PS256**, and never load a public key from a token-provided `jku`.

## 26. Java/Spring Security 6.x: verifying JWTs at the Resource Server

Spring Security OAuth 2.0 Resource Server can use `NimbusJwtDecoder` to fetch trusted issuer metadata/JWKS, verify signatures, and run validators.

Example configuring a pinned issuer and RS256:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersJwtSecurity {
    private static final String ISSUER =
        "https://id.example.test";
    private static final String AUDIENCE =
        "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            boolean matches = jwt.getAudience() != null
                && jwt.getAudience().contains(AUDIENCE);

            return matches
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error("invalid_token",
                        "Audience mismatch", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audience));

        return decoder;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll());

        http.oauth2ResourceServer(rs ->
            rs.jwt(jwt -> {}));

        return http.build();
    }
}
```

### Reading the example accurately

- **`ISSUER` is a fixed trust anchor**, never read from caller query parameters or an unverified JWT.
- The decoder restricts allowed JWS algorithms to **RS256**.
- `JwtValidators.createDefaultWithIssuer` checks default issuer and timestamp conditions; **audience validation is added explicitly**, rather than assuming it is enforced automatically for the API.
- `SCOPE_orders.read` only authorizes the read action; **owner/tenant authorization** is still needed in the service layer.
- For RFC 9068 `at+jwt`, add **token type/profile validation** compatible with your Spring Security version; this snippet does not cover every RFC 9068 requirement.
- If production configures a JWK Set URI directly instead of issuer discovery, configure the URI of a **trusted issuer** and validate `iss` independently.
- Omitted concerns: architectural CSRF/CORS/session policy, error handling, provider/algorithm configuration, timeouts, JWKS cache, key rotation, revocation, DPoP/mTLS, and tests.

**Never fix verification errors by disabling signature validation.** If an issuer key rotation causes a temporary unknown `kid`, handle JWKS refresh/rollout according to trust policy.

## 27. Spring Boot configuration via properties and claim mapping

A basic configuration for a JWT resource server:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

Configuring `issuer-uri` alone **does not mean the API automatically validates `aud=orders-api`** or all token-type requirements. Audience/type policy, route authorization, and revocation (if required) are still necessary.

### `scope` and authorities

In a JWT access token, the AS might include:

```json
{
  "aud": "orders-api",
  "scope": "orders.read orders.export"
}
```

Spring Security typically maps scopes to `GrantedAuthority` with the `SCOPE_` prefix when supported by the token profile. However, **custom claims** such as `permissions`, `roles`, or `scp` may require a converter matching the issuer contract.

**Never blindly trust any `role=ADMIN` claim** in a token with wrong audience/type/client/issuer, and never check `scope` with `rawString.contains("orders.read")`. The `scope` field must be parsed and matched as discrete permissions to avoid falsely matching `orders.read-all`.

## 28. Java/Nimbus JOSE: verifying with a trusted key

A JOSE library handles signature encoding and algorithm validation far better than custom JCA plumbing. The pattern below illustrates the **RS256 signature step** with Nimbus:

```java
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.crypto.RSASSAVerifier;
import com.nimbusds.jwt.SignedJWT;
import java.security.interfaces.RSAPublicKey;

public final class NimbusSignatureExample {

    public static boolean verifyCryptographicSignature(
            String compactJwt,
            RSAPublicKey trustedPublicKey) throws Exception {

        SignedJWT jwt = SignedJWT.parse(compactJwt);

        if (!JWSAlgorithm.RS256.equals(
                jwt.getHeader().getAlgorithm())) {
            return false;
        }

        // trustedPublicKey is supplied by the system from trusted issuer/JWKS,
        // NEVER from jku/jwk/x5u inside the token.
        return jwt.verify(new RSASSAVerifier(trustedPublicKey));
    }
}
```

**This is still not full JWT acceptance**: you still need to check token profile, header `typ`, critical extensions, issuer, audience, timestamps, scope, key ID mapping, revocation, and resource authorization. A production RS should use a framework decoder configured with full validators rather than pairing raw `verify()` with `getJWTClaimsSet()` and granting access.

Specifically, **never treat claims from `SignedJWT.parse()` as already verified**. Parsing only turns bytes into objects.

## 29. Fail closed: how should verification failures be handled?

| Error | Safe outcome |
|---|---|
| JWS has wrong segment count/encoding. | Reject. |
| Header `alg=none`, or HS256 when policy allows only RS256. | Reject. |
| `kid` not found in trusted JWKS. | Perform controlled refresh; if still missing, reject. |
| Identical `kid` across two issuers. | Lookup only within the matching issuer/trust domain; no global fallback. |
| Invalid signature. | Reject; do not trust claims. |
| JWKS endpoint timeout with no cached trusted key. | Fail closed; do not skip verification. |
| Public key mismatch/compromised. | Reject or transition key state per incident policy. |
| `iss` differs from configured issuer. | Reject. |
| `aud` does not include current API. | Reject. |
| Expired JWT or before `nbf`. | Reject. |
| ID token presented as an access token. | Reject token purpose. |
| Valid access token missing required scope. | Deny operation, typically `403 insufficient_scope`. |
| Valid token with wrong owner/tenant. | Deny per object authorization. |

**Signature failures must never turn into "allow to keep the system available".** Availability should be achieved through caching verified trusted keys, JWKS prefetching, and circuit/rollout policies—not by bypassing cryptography.

## 30. Malformed inputs and parser limits

An attacker can send arbitrary strings directly to the API. Therefore, you need to:

- **Bound Authorization header/token length** per contract and gateway/RS limits.
- Reject excessive dots, empty segments, and invalid Base64URL/JSON.
- Limit header/payload sizes, JSON nesting depth, and key counts.
- Reject duplicate JSON member names where parser/profile behavior is ambiguous, especially for `alg`, `kid`, and security-critical claims.
- Never allow tokens to trigger arbitrary URL fetches or file access.
- Reject unsupported critical headers and unexpected token serializations.
- Never brute-force across hundreds of algorithms/keys per request.
- Record categorized metrics without logging raw tokens.

**The attack surface goes beyond RSA math.** A verifier with sound signature math can still be exploited through buggy parsing, key resolution, or issuer routing.

## 31. Multi-issuer and multi-tenant: keys are not interchangeable across boundaries

An Orders API might accept tokens from two authorized ASs:

```text
Issuer A:
  https://id-a.example.test
  JWKS A
  Allowed alg A
  Audiences A

Issuer B:
  https://id-b.example.test
  JWKS B
  Allowed alg B
  Audiences B
```

**Trust configs must be isolated**:

- Issuer A must never use B's public key unless explicit trust federation is designed.
- `kid=rsa-1` in A is not the same key as `kid=rsa-1` in B.
- Key caches must be keyed by issuer/trust domain as well as key identifier.
- The `sub` claim must be interpreted within the `iss` namespace.
- A token for tenant A must not access tenant B's data solely by having `scope=orders.read`.
- If the API cannot tell which issuer to select, **do not send the raw token to an arbitrary caller-suggested endpoint**.

**Multi-tenant authorization happens after cryptographic verification**, yet it must be designed alongside trust boundaries; a valid key from one issuer does not turn tenant claims into global privileges.

## 32. Signature verification and RFC 7662 introspection

An **opaque token** carries no JWS signature for the RS to verify structurally. The RS can call the AS via **RFC 7662 Token Introspection**:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic RS_INTROSPECTION_AUTH_PLACEHOLDER

token=OPAQUE_ACCESS_TOKEN_PLACEHOLDER&token_type_hint=access_token
```

The AS checks the token and returns metadata:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "sub": "user-123",
  "exp": 1795410600
}
```

**The RS does not verify a JWS signature on an opaque string**; instead, it trusts the **AS introspection endpoint authenticated via TLS and caller authentication/authorization** per the contract. The RS must still verify `active`, audience, scopes, token type, and resource permissions.

Conversely, a JWT access token supports local signature verification **yet still needs revocation enforcement** if stolen. A validly signed JWT can have its grant revoked or terminated at the AS while its mathematical signature stays valid.

## 33. Logging, auditing, and privacy during signature verification

The JWT access token itself is a bearer credential; both signature and claims can be sensitive. Never log raw tokens merely to debug verification failures.

| Event | Should log | Should not log |
|---|---|---|
| `JWT_SIGNATURE_INVALID` | Issuer config ID, categorized expected/observed alg, correlation ID. | Raw JWT, full payload, or signing input. |
| `JWT_UNKNOWN_KID` | Issuer ID, sanitized/length-bounded kid, JWKS cache state. | Unsanitized raw header. |
| `JWT_ALG_REJECTED` | Allowed/actual algorithm category, policy version. | Signing key/secret. |
| `JWT_ISSUER_DENIED` | Configured issuer reference, reason code. | PII or full token claims. |
| `JWT_AUDIENCE_DENIED` | Expected audience, route, reason. | Raw access token. |
| `JWKS_REFRESH_FAILED` | Trusted endpoint ID, TLS/network reason, cache status. | Full URL query containing credentials. |
| `TOKEN_REVOKED` | Token/grant HMAC reference, issuer, timestamp. | Raw token value, private key. |

**Never log** HS256 secrets, private signing keys, refresh/access tokens, Authorization headers, or raw ID tokens. You can compute HMAC(token) with a dedicated audit key for correlation without leaking tokens; strict log retention and access control are still required.

## 34. Threat modeling: classes of JWT signature attacks

| Attack vector | Failure mode | Primary defense |
|---|---|---|
| **Decode-only** | Treating unverified payload as identity. | Mandatory cryptographic signature/MAC verification. |
| **`alg=none` downgrade** | Accepting unsigned tokens on an API requiring signed ones. | Algorithm allowlist, reject `none`. |
| **RS256 → HS256 confusion** | Treating a public key as an HMAC secret. | Bind key type/alg, separate HS/RS key paths. |
| **Attacker `jku`/`jwk`** | Self-signing and forcing RS to use attacker key. | Trusted JWKS only; ignore/restrict header key sources. |
| **`kid` path/SQL injection** | Header drives unsafe file/DB lookups. | Safe lookup, bounds, parameterized queries. |
| **Cross-issuer key confusion** | Using issuer B's key to accept issuer A's claims. | Issuer-specific trust/key mapping. |
| **ECDSA DER/JOSE mismatch** | Custom signature encoding bugs. | JOSE library, algorithm tests. |
| **Unknown critical header** | Ignoring mandatory extension. | Reject unsupported `crit`. |
| **Type confusion** | ID token accepted for API access. | `typ`/token type + audience validation. |
| **Audience bypass** | Validly signed JWT intended for another API. | Expected `aud` validator. |
| **Expired-token acceptance** | Signature stays valid after expiration. | `exp`/`nbf`/time policy. |
| **JWT replay** | Replaying a copied Bearer token with valid signature. | TTL, storage, revocation, sender constraints. |
| **JWKS cache DoS** | Every unknown `kid` forces network refresh. | Rate-limited JWKS refresh / negative caching. |
| **Signing key compromise** | Attacker can mint valid tokens. | Key incident response, trust removal, coordinated rotation. |

## 35. Signature verification test matrix

Assume Orders API only accepts **RS256-signed JWT access tokens** from `https://id.example.test`, audience `orders-api`, with GET routes requiring `orders.read`; the issuer publishes a trusted JWKS. Some test cases expand to HS256, PS256, ES256, and EdDSA in separate environments/profiles, which does not mean Orders API must accept all of them.

| ID | Scenario | Expected outcome |
|---|---|---|
| SV01 | RS256 JWT signed with right key, valid issuer/aud/exp/scope. | Verification + authorization pass. |
| SV02 | Base64URL payload decoded only without verification. | No authenticated principal created. |
| SV03 | One byte of payload modified while keeping signature. | Signature rejected. |
| SV04 | Protected header modified while keeping signature. | Signature rejected. |
| SV05 | Header `alg=none`, empty signature. | Rejected. |
| SV06 | Header `alg=HS256` when policy allows only RS256. | Algorithm rejected. |
| SV07 | Attacker crafts HS256 MAC using RSA public key bytes. | Algorithm/key confusion rejected. |
| SV08 | RS256 token verified against wrong key. | Rejected. |
| SV09 | Token signed with attacker private key, `jku` points to attacker JWKS. | Untrusted key source rejected. |
| SV10 | Token embeds attacker-generated `jwk`. | Embedded key not trusted to authenticate issuer. |
| SV11 | `kid` contains `../` or control characters. | Safe lookup/reject, no file traversal. |
| SV12 | `kid` contains SQL/escape payload. | No injection; safe query/validation. |
| SV13 | Non-existent `kid`. | Rate-limited refresh if applicable, then reject. |
| SV14 | Thousands of distinct unknown `kid` values per second. | Does not cause unbounded JWKS fetches. |
| SV15 | Key K2 validly rotated in, JWKS updated. | K2 tokens verify after trust refresh. |
| SV16 | Unexpired K1 token when K1 merely stopped signing. | Verifies while K1 remains in trusted key set. |
| SV17 | K1 marked compromised and removed from trust. | K1 tokens rejected by updated RSs. |
| SV18 | Two issuers share `kid=rsa-1`. | No cross-issuer key reuse. |
| SV19 | Token from issuer B when only issuer A is allowed. | Issuer rejected. |
| SV20 | Unverified `iss` points to attacker metadata URL. | No SSRF or key substitution. |
| SV21 | JWKS returns HTTP redirect to another host. | Does not follow blindly with trust/tokens; enforces policy. |
| SV22 | Invalid JWKS TLS cert/hostname. | Key fetch rejected; never skips verification. |
| SV23 | Oversized JWKS response / too many keys. | Bounded parser / DoS protection triggers. |
| SV24 | JWKS key `kty=oct` in an RS256-only issuer. | Key type mismatch rejected. |
| SV25 | RSA public key shorter than policy minimum. | Weak key rejected. |
| SV26 | ES256 token with valid raw JWS `R||S` under ES256 profile. | JOSE verifier passes without DER confusion. |
| SV27 | ES256 signature fed into RS256 verifier. | Algorithm rejected. |
| SV28 | PS256 token processed as RS256. | Mismatch rejected. |
| SV29 | EdDSA token where issuer/RS does not support algorithm. | Rejected, no fallback. |
| SV30 | `crit` contains unsupported extension. | Rejected. |
| SV31 | Unsupported `b64=false` used under this JWT profile. | Rejected if disallowed by profile. |
| SV32 | Token has duplicate `alg` header parameter. | Strict parser/profile rejects or handles unambiguously. |
| SV33 | JWT does not have 3 segments or has extra dots. | Malformed compact JWS rejected. |
| SV34 | Invalid Base64URL characters/padding/schema. | Rejected by strict parser. |
| SV35 | JSON payload has conflicting duplicate `aud`/`iss`. | Ambiguous claims rejected; no parser confusion. |
| SV36 | Validly signed JWT with wrong `iss`. | Rejected. |
| SV37 | Validly signed JWT with `aud=payments-api`. | Orders API rejects. |
| SV38 | Validly signed JWT with past `exp`. | Rejected. |
| SV39 | Validly signed JWT with future `nbf`. | Rejected. |
| SV40 | NumericDate encoded in milliseconds violating profile. | Rejected / lifetime not misread. |
| SV41 | Validly signed JWT with `scope=orders.read-all`, route needs `orders.read`. | No substring match; rejected. |
| SV42 | JWT has read scope, route requires approve. | Denied `403`. |
| SV43 | JWT has right scope/aud, order belongs to another tenant. | Denied by object-level authorization. |
| SV44 | Validly signed OIDC ID token with `aud=orders-web` sent to Orders API. | Token type/audience rejected. |
| SV45 | OIDC ID token nonce mismatch at RP. | OIDC login rejected. |
| SV46 | RFC 9068 access JWT missing/wrong `typ` per policy. | Token type rejected. |
| SV47 | Revoked JWT with valid signature. | RS denylist/status rejects per policy. |
| SV48 | Copied and replayed Bearer token. | Signature still valid; other replay protections/authorization checked. |
| SV49 | DPoP token missing valid proof. | RS rejects despite valid JWT signature. |
| SV50 | AS JWKS temporarily offline while trusted key is cached. | Verified per cache/trust policy without skipping claims. |
| SV51 | JWKS network error with no valid key cached. | Fail closed; JWT not accepted. |
| SV52 | 10 MB JWT header or abnormal JSON nesting. | Rejected on size/depth; no parser DoS. |
| SV53 | Resource Server configures only `issuer-uri` without audience check. | Integration test catches the gap. |
| SV54 | Spring Test `jwt()` mocks principal and route passes. | Not treated as evidence of real signature verification. |
| SV55 | Introspection `active=false` for opaque token. | RS rejects; does not attempt JWS verification. |
| SV56 | JWT access token sent to token/refresh grant endpoint as refresh token. | AS rejects wrong token purpose. |
| SV57 | Weak/predictable HS256 shared secret. | Caught by secret-policy test; not deployed. |
| SV58 | Valid HS256 MAC but untrusted issuer / RS lacks matching secret. | Rejected; never trusts an arbitrary matching MAC. |
| SV59 | Private signing key leaked in CI. | Incident response: rotation/trust removal and token audit. |
| SV60 | Debug log prints raw JWT or private key. | Redaction/security test fails. |

### Designing test layers

- **Unit tests:** Base64URL/parser errors, allowed algorithm checks, exact `aud`/`iss`, clock skew, scope matching.
- **Cryptographic tests:** sign real JWTs with test private keys; mutate one byte of header/payload/signature; wrong key/alg/curve, ECDSA JWS encoding.
- **JWKS integration tests:** trusted discovery, unknown `kid`, key overlap/rotation, TLS/malicious redirects, cache refresh/rate limiting.
- **Resource-server tests:** real `JwtDecoder` verifying cryptographic signatures, `typ`/claims, authorities, object authorization; test unauthorized/forbidden outcomes.
- **OIDC client tests:** ID token signature, issuer/audience/azp, nonce/at_hash/c_hash per flow.
- **Security/resilience tests:** SSRF, alg confusion, key injection, replay, signing-key incidents, JWKS outages, and logs.
- **Opaque-token tests:** introspection caller authentication, `active`, audience/scope, and revocation latency.

**Spring Security Test `jwt()` creates a mock principal to test route authorization; it does not prove the decoder verified a real signature.** End-to-end verification must use real JWTs signed by a trusted test issuer/JWKS rather than only mocking `JwtAuthenticationToken`.

## 36. Learning scenarios

### Scenario A — JSON shows ADMIN

A developer decodes a JWT, sees `{"role":"ADMIN"}`, and opens the administrative endpoint without verification.

**Question:** What is wrong?

> Base64URL decoding checks neither integrity nor origin. An attacker can fabricate any payload. Signed token verification with a trusted key/alg is mandatory, followed by issuer, audience, and real permission checks.

### Scenario B — Valid signature, wrong target API

Orders API receives a JWT with a valid RS256 signature, but `aud=payments-api`.

**Question:** Should it pass because both share the same AS?

> No. Signature validity does not substitute for audience. The RS must reject tokens not intended for Orders API.

### Scenario C — Header requests `HS256`

The RS should only accept RS256 and has a public RSA key. An attacker submits an HS256 token signed using bytes from that public key.

**Question:** Why not "flexibly" pick the verifier from the header?

> Doing so enables algorithm confusion: the verifier treats the public key as an HMAC secret. **Algorithm and key type** must be pinned by issuer policy.

### Scenario D — `jku` points to the attacker

A token is signed with an attacker's private key and sets `jku` to the attacker's JWKS. Verifying with that key can return true.

**Question:** Should it be accepted?

> No. That key sits outside the issuer's trust anchor. Valid signature math does not prove the token was signed by a trusted AS.

### Scenario E — Key rotation causes failures

The AS rotates signing key K1 → K2. The RS's JWKS cache lacks K2 and reports an unknown `kid`.

**Question:** May signature verification be disabled temporarily?

> No. Rotation rollouts require JWKS overlap, controlled refresh, and caching. If no trusted key is found, reject the token.

### Scenario F — OIDC ID token used to call an API

An RP receives a JWT ID token from the OP, verifies its signature, and forwards it to Orders API.

**Question:** Is this safe?

> No. An ID token is for the RP, not the RS; its audience/type/purpose differ. The API requires an access token with matching `aud` and `scope`.

### Scenario G — Old token still verifies after logout

A user logs out and their refresh token is revoked, yet the access JWT has not expired.

**Question:** Will the signature fail on its own?

> No. Signature verification runs over unchanged bytes. To block before `exp`, the RS needs a denylist/grant status/introspection or another revocation policy.

### Scenario H — ES256 passed to JCA as DER

A developer passes the 64-byte JWS ES256 signature directly into JCA's `SHA256withECDSA`, which expects DER encoding, and hits an error.

**Question:** Why?

> JOSE ES256 uses fixed `R||S`; many JCA providers expect ASN.1 DER. Use a JOSE library or a verified conversion rather than non-standard ad-hoc handling.

### Self-assessment questions

1. How does signature verification differ from Base64URL decoding?
2. Which exact bytes compose the JWS Signing Input?
3. Why must you not re-serialize JSON headers/payloads when verifying a signature?
4. How do HS256 and RS256 differ in key distribution model and signing authority?
5. Should the `alg` algorithm ever be chosen purely from the token header?
6. How can RS256/HS256 confusion turn a public key into a fake secret?
7. How does PS256 differ from RS256 in scheme and JCA configuration?
8. Why does an ES256 signature in JWS differ from a DER ECDSA signature?
9. Is `kid` a trusted directive to download keys from an arbitrary URL?
10. What steps belong in the issuer → metadata/JWKS → key → signature trust chain?
11. With multiple issuers all using `kid=rsa-1`, what must the key resolver do?
12. Why should an unknown `kid` trigger a rate-limited refresh and otherwise fail closed?
13. How do `crit` and `b64=false` affect generic JWS parsers?
14. Does a valid signature allow skipping `exp` or `aud`?
15. How does a JWT access token with `typ=at+jwt` differ from an ID token?
16. Why can a validly signed JWT still be replayed when used as a Bearer token?
17. Does key rotation automatically revoke all older tokens?
18. For opaque tokens, where does the RS obtain status instead of JWS verification?
19. Is Spring Security `issuer-uri` alone enough for audience/scope/object policies?
20. What integration tests prove real cryptographic verification is occurring?

## 37. Key takeaways

- **Signature verification guarantees integrity and signing-key authenticity**, not confidentiality, token lifetime, target audience, or business permissions.
- **Base64URL decoding is reading data, not verifying a signature.** A readable JWT payload can still be forged.
- **JWS Compact signs the exact encoded protected header + dot + encoded payload**; never re-serialize JSON before verifying.
- **Algorithm allowlists and key-type binding are mandatory.** Never accept `none` or let a token coerce RS256 into HS256.
- **HS256 uses a shared secret; RS256/PS256/ES256/EdDSA use asymmetric keys** with distinct schemes and encodings; do not swap verifiers.
- **`kid` only selects a key within a trusted key set**, never granting authority to load attacker-controlled `jku`/`x5u`/`jwk`.
- **Issuer is the trust anchor.** JWKS, key rotation, and multi-issuer lookups must be securely configured and bounded.
- **Even after signature pass, validate `iss`, `aud`, `exp`, `nbf`, token type, and policy**, then enforce `scope`, tenant/owner, and revocation state at the RS.
- **ID tokens belong to the RP; access tokens belong to the RS.** Sharing a public key does not make them interchangeable.
- **Self-contained JWTs still verify after logout or theft**; revocation and sender constraints are separate defense layers.
- **Opaque tokens rely on introspection/status checks, not JWS signatures on an opaque string**.
- **Prefer JOSE/OAuth2 libraries and tests with genuinely signed JWTs** over custom verifiers granting privileges straight from claims.
- **Fail closed when trusted keys are missing, signatures fail, or claims are invalid**; audit reasons by reference without logging raw tokens or secrets.

### Reference standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): compact serialization, signing input, protected header, and verification.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HS256, RS256, PS256, ES256, and key/algorithm requirements.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWKS, `kty`, `kid`, and key metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): registered claims and token representation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): how encrypted/nested tokens differ from signature verification.
- [RFC 7797 — JWS Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): `b64=false` and critical headers.
- [RFC 8037 — CFRG Elliptic Curve OKP/EdDSA for JOSE](https://www.rfc-editor.org/rfc/rfc8037): Ed25519/Ed448 and JOSE key representation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm confusion, explicit typing, issuer/audience, and key validation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt`, `iss`, `aud`, `scope`, and RS access token validation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles and access/refresh token purposes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque/status/revocation differences from local JWT signature verification.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): replay, token storage, refresh security, and sender constraints.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-bound tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token Validation and OIDC issuer/audience/nonce.
- [Spring Security — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html) and [Spring Security OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): JWT decoder, validation, and OIDC client.
