# JWK and Its Properties: `kty`, `kid`, `use`, `key_ops`, `alg`

In the **Security - JSON Web Token (JWT)** ecosystem, a token issuer needs a key to generate signatures and the recipient needs to know **which key is permitted for verification**. The **JSON Web Key (JWK)** standard describes cryptographic keys in JSON, enabling systems across different languages and platforms to exchange key metadata uniformly. When multiple JWKs are grouped into a set, they form a **JSON Web Key Set (JWKS)**.

This lesson belongs to the **Keys and JWKS** chapter of the `SECURITY_TOKEN_SECURITY_JWT` module. It focuses on understanding, using, and validating the **`kty`, `kid`, `use`, `key_ops`, and `alg`** properties in JWT/JOSE, applicable to security systems in general, independent of framework or programming language.

## 1. Learning Outcomes

After this lesson, the reader will be able to:

1. Distinguish between **JWK**, **JWKS**, **JWT header**, and the **actual key used in cryptographic operations**.
2. Explain the five core properties, distinguishing which fields describe key type, identifier, purpose, operations, and algorithm.
3. Read a public JWK and determine which parameters may be published and which are secret.
4. Detect inconsistent configurations, such as `use=enc` combined with `key_ops=["verify"]`, or a JWT requesting `HS256` when the provisioned key is RSA.
5. Design secure key selection from a JWKS, binding key selection to a **trusted issuer** and verification policy.

## 2. Where Does JWK Fit in the JWT Flow?

A JWT signed via JWS typically consists of three Base64url-encoded parts separated by dots:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

A JWT header might contain:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "issuer-a-rsa-2026-02"
}
~~~

Here, `alg` and `kid` are **header values supplied by the token sender** and must initially be treated as **untrusted**. The verifier uses them to locate a candidate key from an already-trusted key set and check the allowed algorithm. Only after verifying both the signature and claim conditions is the token accepted.

A **public JWK** describing the corresponding candidate key looks like:

~~~json
{
  "kty": "RSA",
  "kid": "issuer-a-rsa-2026-02",
  "use": "sig",
  "alg": "RS256",
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

This is a **structural illustration**, not a valid RSA public key for deployment. `n` is the RSA public modulus, and `e` is the public exponent. This JWK **omits** `d` and other RSA private parameters.

A JWKS is an object wrapping an array of JWKs:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "issuer-a-rsa-2026-02",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "issuer-a-ec-2026-03",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<BASE64URL_X_COORDINATE>",
      "y": "<BASE64URL_Y_COORDINATE>"
    }
  ]
}
~~~

A JWKS can publish multiple keys to support multiple algorithms, token classes, or key rotation phases. Values inside `<...>` are placeholders only and contain no usable key material. A JWKS **does not self-prove** that its keys are trustworthy; the verifier must still confirm that the JWKS provider belongs to a configured issuer.

### JWK Is Not Synonymous with Public Key

JWK is a **key representation format** capable of representing:

- RSA/EC/OKP keys with **only the public portion**: suitable for distribution to multiple signature verifiers.
- RSA/EC/OKP keys with the **private portion**: intended strictly for secure environments and never published via a public JWKS endpoint.
- Symmetric `oct` keys containing a **shared secret**: transmitted only through a protected secrets management channel, never exposed on a public JWKS.

Confusing "JWK" with "public key" leads to one of the most severe mistakes: publishing JWKs containing private keys or HMAC secrets.

## 3. Positioning Table for the Five Core Properties

| Property | Question Answered | Example | Required in JWK? | Role |
| --- | --- | --- | --- | --- |
| **`kty`** | What type of key is this? | `RSA`, `EC`, `OKP`, `oct` | **Yes** | Identifies the key family, parameter shape, and available cryptographic operations. |
| **`kid`** | Which key is this in the key set? | `issuer-a-rsa-2026-02` | No | Aids key lookup/selection, especially when a JWKS contains multiple keys. |
| **`use`** | What high-level purpose is this key intended for? | `sig`, `enc` | No | Broad classification: digital signature/MAC or encryption. |
| **`key_ops`** | Which specific operations is this key intended for? | `["verify"]` | No | Enumerates specific operations such as signing, verifying, decrypting, or key derivation. |
| **`alg`** | Which algorithm is intended for this key? | `RS256`, `ES256` | No | Indicates the specific algorithm intended for the key. |

**Key takeaway:** metadata in a JWK describes *intended usage* and compatibility. **It does not grant authorization**, establish a trust boundary, or replace the application's allowlist configuration. No single property in this table—not even `kid` or `alg`—guarantees that a signature will be valid.

## 4. `kty` — Key Type and Parameter Shape

`kty` (*Key Type*) is a **required** property. Its value determines the parameter structure of a JWK and helps systems avoid using a key with the wrong algorithm family.

| `kty` | Description | Typical Public Parameters | Secret Parameters to Protect | Related Algorithm Examples |
| --- | --- | --- | --- | --- |
| `RSA` | RSA key pair | `n`, `e` | `d` and optionally `p`, `q`, `dp`, `dq`, `qi` | `RS256`, `PS256` |
| `EC` | Elliptic curve key pair | `crv`, `x`, `y` | `d` | `ES256` with `P-256` |
| `OKP` | Octet key pair, e.g., Ed25519 | `crv`, `x` | `d` | `EdDSA` with Ed25519 (when supported by profile/library) |
| `oct` | Symmetric key containing random octets | No separate public part | `k` | `HS256`; appropriate symmetric encryption algorithms |

### 4.1. RSA

Example public RSA JWK:

~~~json
{
  "kty": "RSA",
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

`n` and `e` are unsigned integers encoded using JOSE Base64url rules. `RS256` or `PS256` signatures can be verified using the public part, whereas signing requires the corresponding private key. Never include `d` or private CRT factors in public data.

### 4.2. EC

Example public EC JWK:

~~~json
{
  "kty": "EC",
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>"
}
~~~

`crv` specifies the curve; `x` and `y` are the public point coordinates. For `ES256`, the common configuration is `P-256`. Looking at `kty=EC` alone is not enough to accept any curve and any algorithm: the verifier must enforce both `crv` and `alg` per policy.

### 4.3. OKP

Example public Ed25519 JWK:

~~~json
{
  "kty": "OKP",
  "crv": "Ed25519",
  "x": "<BASE64URL_PUBLIC_KEY>"
}
~~~

`OKP` is a key family with a different format from `EC`; `x` represents the public key, while `d` holds private material when present. When verifying EdDSA with Ed25519, the recipient must validate the exact curve and supported profile.

### 4.4. oct

Example **secret** JWK meant strictly for private storage:

~~~json
{
  "kty": "oct",
  "kid": "internal-hmac-07",
  "use": "sig",
  "alg": "HS256",
  "k": "<BASE64URL_RANDOM_SECRET>"
}
~~~

`k` is a **secret**. Unlike RSA `n`/`e`, this field must never be distributed publicly; anyone obtaining `k` can generate valid HMAC signatures across systems trusting that secret. This JSON snippet is illustrative only and contains no real secret.

### 4.5. Matching `kty` Alone Is Insufficient

To identify a valid key for an operation, verify **all** of the following together:

~~~text
trusted issuer
    + key type (kty)
    + valid key parameters (n/e or crv/x/y or x or k)
    + permitted purpose and operations (use/key_ops if present)
    + permitted algorithm (alg in policy)
    + key lifecycle / trust policy
~~~

For example, both `RS256` and `PS256` can use RSA, yet they are **two distinct signature algorithms**; checking `kty=RSA` alone is insufficient to accept both.

## 5. `kid` — Identifier for Key Selection

`kid` (*Key ID*) is an **optional** identifier string typically appearing in both the JWT protected header and the JWK within a published key set.

Example:

~~~text
JWT header:  {"alg":"RS256","kid":"sign-2026-q4"}
JWKS key A:  {"kty":"RSA","kid":"sign-2026-q3", ...}
JWKS key B:  {"kty":"RSA","kid":"sign-2026-q4", ...}

=> Select B as the candidate for verification, then continue validating.
~~~

`kid` avoids blindly trying multiple keys when several public keys exist. However:

1. **`kid` is not proof of identity or trust.** An attacker can set any `kid` in a forged token's header.
2. **Lookup scope must be bound to the trusted issuer.** Two issuers can easily both use `kid=key-1`; matching strings must never cause a key to be pulled from another issuer.
3. **Should be unique within each JWKS / issuer scope.** Avoid having two trusted keys share the same `kid`; colliding configurations easily cause wrong-key selection or inconsistent library behavior.
4. **Never reuse `kid` for different key material.** On rotation, generate a new key and a new `kid` to prevent confusion in caches, history, and logs.
5. **Match strictly and case-sensitively.** `sign-A` and `sign-a` are two distinct strings. Do not normalize case, add/strip prefixes, or interpret `kid` as a file path.
6. **Never use `kid` directly as input to queries, filenames, or URLs.** If internal key mapping is needed, use a lookup map/configuration and safe data handling; `kid` comes from an untrusted token.

**When `kid` is absent:** a JWK can still be valid. A system with only one permitted candidate key may define a policy for handling tokens without `kid`. However, if multiple keys qualify, trying all of them or picking the first one introduces unpredictable behavior. Define rejection/lookup behavior explicitly by policy.

**When encountering an unknown `kid`:** never reload the JWKS infinitely per token. If the system allows refreshing from the trusted source, it must enforce rate limits, caching, and DoS protections. Never use a token-supplied key or URL to "recover" from a missing `kid`.

### Are `kid` and JWK Thumbprint the Same?

**Not necessarily.** `kid` is an identifier string managed by the issuer; the specification does not mandate that it be a hash of the key. A **JWK Thumbprint** (RFC 7638) produces a deterministic digest from a key type's required members in canonical JSON form (for instance, `kty`, `n`, `e` for RSA); for symmetric keys, the thumbprint input includes the secret `k`, so the source input must not be shared carelessly. You may choose to derive `kid` from a thumbprint, but that is an **implementation choice**, not default behavior, and a thumbprint does not establish trust in an unauthenticated key source.

## 6. `use` — High-Level Intended Key Usage

`use` (*Public Key Use*) indicates the **intended purpose** of a key. Two common JOSE values are:

| Value | Meaning | Typical Case |
| --- | --- | --- |
| `sig` | Used for digital signatures or MACs | Signing/verifying JWS, including signed JWTs. |
| `enc` | Used for encryption | Certain key roles in JWE/encryption mechanisms. |

Example public key dedicated to JWS verification:

~~~json
{
  "kty": "RSA",
  "kid": "token-signing-key-01",
  "use": "sig",
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

If the goal is verifying a signed JWT and a JWK declares `use="enc"`, that configuration is **incompatible with the purpose**. The system should reject that key for signature verification and report a key configuration/distribution error.

Limitations of `use`:

- `use` is **optional**. Omitting `use` does not automatically make a JWK invalid, though system policy may require it.
- `use="sig"` **does not specify** whether the key is permitted to *sign*, *verify*, or both, nor does it identify a specific algorithm. To express operations more granularly, see `key_ops`.
- `use="enc"` does not specify a particular JWE/encryption algorithm or decryption rights. Do not infer those permissions from the string `enc` alone.
- Do not share a single key across incompatible purposes simply because metadata can be changed. Separate keys by trust domain, protocol, and purpose.

## 7. `key_ops` — Set of Intended Key Operations

`key_ops` (*Key Operations*) is an array of strings describing the **cryptographic operations** for which the key is intended to be used. It provides finer granularity than `use`.

Values registered in RFC 7517 include:

| Value | Operation | Example Role |
| --- | --- | --- |
| `sign` | Compute digital signature or MAC | Private key signing JWS; HMAC secret generating MAC. |
| `verify` | Verify digital signature or MAC | Public key verifying JWS; HMAC secret verifying MAC. |
| `encrypt` | Encrypt content | Key serving an appropriate encryption operation. |
| `decrypt` | Decrypt content | Key serving an appropriate decryption operation. |
| `wrapKey` | Encrypt (wrap) another key | Key management role. |
| `unwrapKey` | Decrypt (unwrap) another key | Key management role. |
| `deriveKey` | Derive key | Supported key-derivation mechanisms. |
| `deriveBits` | Derive bits | Supported bit-derivation mechanisms. |

Example using `key_ops` to separate roles:

~~~json
{
  "kty": "EC",
  "kid": "api-verification-04",
  "key_ops": ["verify"],
  "alg": "ES256",
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>"
}
~~~

The JWK above contains only the public key and is intended for **verification**. An internal JWK carrying private material might specify `key_ops=["sign"]`, but that private material must never be exported in a public JWKS.

### 7.1. Relationship Between `use` and `key_ops`

RFC 7517 recommends **not using `use` and `key_ops` together in the same JWK** (*SHOULD NOT*), as doing so can introduce redundant or contradictory metadata. If both are present, the information they convey **must be consistent** (*MUST*).

| `use` | `key_ops` | Remarks |
| --- | --- | --- |
| `sig` | `["verify"]` | Semantically consistent, though declaring both is still discouraged. |
| `sig` | `["sign"]` | Consistent in purpose category, suitable for signing-capable keys. |
| `enc` | `["decrypt"]` | Consistent for encryption/decryption purpose. |
| `enc` | `["wrapKey"]` | Consistent with encryption key management purpose. |
| `enc` | `["verify"]` | **Contradictory**: signature verification is incompatible with encryption purpose. |
| `sig` | `["encrypt"]` | **Contradictory**: encryption is not signing. |

When `key_ops` is present, values in the array **must not be duplicated** per RFC 7517. Key processors must also verify that the key type can actually perform the declared operation: an RSA public key can only **verify**, not **sign**, RSA signatures.

**Permission model note:** `key_ops=["verify"]` describes the intended usage of the key; it is neither a KMS/HSM ACL nor a cryptographic enforcement mechanism. Software must still enforce usage policy; for private keys, the key management system is responsible for restricting who may execute `sign`.

## 8. `alg` — Intended Algorithm for the Key

`alg` (*Algorithm*) in a JWK identifies the JOSE algorithm **intended** for use with that key. In a JWT header, `alg` instead declares the **algorithm used to create the token's signature/MAC**. The two fields share the same name but sit in different data locations with **different trust levels**.

~~~text
JWT header.alg  -> algorithm the token claims was used
JWK.alg         -> algorithm intended for use with the key
Verifier policy -> list of algorithms actually PERMITTED
~~~

The verifier must maintain an **independent trust policy** for algorithms. Only when the token header, key metadata (if present), key type, and verifier policy are all compatible should the verifier proceed with verification.

### 8.1. Selected Algorithm and Key Type Relationships

| JWS `alg` | Corresponding `kty` | Notable Constraints |
| --- | --- | --- |
| `HS256` | `oct` | Symmetric secret with sufficient entropy, never published. |
| `RS256` | `RSA` | Appropriate RSA key and policy permitting RSASSA-PKCS1-v1_5 + SHA-256. |
| `PS256` | `RSA` | RSA-PSS + SHA-256, requiring matching policy and support. |
| `ES256` | `EC` | `crv=P-256`, valid key/curve. |
| `ES384` | `EC` | `crv=P-384`, valid key/curve. |
| `EdDSA` | `OKP` | E.g., `crv=Ed25519` per applicable JOSE profile. |

Compatibility cannot be inferred from `kty` alone: `RSA` does not mean every `RS*`/`PS*` algorithm is permitted; `EC` does not mean a `P-384` key may be used with `ES256`. Furthermore, JWT/JWE also use **key management** and **content encryption** algorithms with distinct meanings; when analyzing a signed JWT (JWS), never conflate them with JWS `alg`.

### 8.2. Is `alg` Required in a JWK?

**No.** JWK `alg` is optional. Many JWKS providers publish public keys without `alg`; verifiers can still verify securely if the issuer/token policy explicitly specifies permitted algorithms and the key is validated accordingly.

If a JWK includes `alg`, the verifier should ensure it does not conflict with the configured algorithm and the token header. Still, **having `alg="RS256"` in a JWK is never enough by itself to trust the key**.

### 8.3. Algorithm Confusion and `alg=none`

A classic security vulnerability is treating a token's `alg` value as an "instruction" selecting the verification mechanism:

~~~text
System expects RS256 with an RSA public key
           |
Attacker modifies header to HS256
           |
Flawed verifier uses RSA public key bytes as HMAC secret
           |
Attacker knows the public key and can forge HMAC signatures
~~~

This is **algorithm/key confusion**. Prevent it by pinning algorithms or allowlists per issuer/token type, binding algorithms to matching key types, and forbidding tokens from switching algorithm families.

In flows requiring signed JWTs, never accept `alg="none"` to bypass verification. Unsecured JWTs may only be processed in a separate, explicitly designed mechanism and trust context; never treat `none` as a fallback when signature verification fails.

## 9. Coordinating All Five Properties During JWT Verification

A JWT-receiving system can follow this conceptual workflow:

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Read header/payload as untrusted data"]
    B --> C{"Issuer in trusted configuration?"}
    C -- No --> X["Reject"]
    C -- Yes --> D["Fetch JWKS for configured issuer"]
    D --> E{"Unique candidate found by kid?"}
    E -- No --> X
    E -- Yes --> F{"kty and key parameters valid?"}
    F -- No --> X
    F -- Yes --> G{"use / key_ops compatible if present?"}
    G -- No --> X
    G -- Yes --> H{"Token alg, key alg, and allowlist match?"}
    H -- No --> X
    H -- Yes --> I{"Signature/MAC valid?"}
    I -- No --> X
    I -- Yes --> J{"iss, aud, exp, nbf, and token policy valid?"}
    J -- No --> X
    J -- Yes --> K["Accept token"]
~~~

This diagram shows a **conservative policy that uses `kid`**. The JWK specification does not require every JWT to carry `kid`; if a system allows tokens without `kid`, it needs clear key-lookup rules and must reject ambiguous candidates.

### 9.1. Step-by-Step Verification Example

Suppose an API is configured with:

~~~text
Trusted issuer: https://issuer.example.test/
Trusted JWKS:  https://issuer.example.test/.well-known/jwks.json
Allowed JWS algorithms: RS256
Expected audience: payments-api
Token class: access token
~~~

The received JWT has header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "payments-rsa-17"
}
~~~

The issuer's JWKS provides:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "payments-rsa-17",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "payments-rsa-16",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_OLDER_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

Process:

1. Confirm the issuer is in the trusted set. The unverified `iss` claim may be used as a **lookup hint for known issuer configurations**, but never to trust a new issuer or JWKS.
2. Look up `kid="payments-rsa-17"` strictly within that issuer's JWKS. Select **one** key.
3. Verify `kty="RSA"` and valid RSA public parameters; ensure the key is not revoked or outside trust policy.
4. Check `use="sig"` (or compatible `key_ops` if published); verify `alg="RS256"` across JWK, header, and policy.
5. Verify the RSA-SHA256 signature over the original JWS signing input. Do not use a parsed/re-serialized payload in place of the canonical signing input.
6. **After the signature is valid**, check exact `iss`, `aud=payments-api`, `exp`/`nbf` timestamps, token type, and authorization conditions.

If the JWT replaces `alg` with `HS256`, it must be **rejected before** signature verification because the algorithm is outside the allowlist and incompatible with `kty=RSA`.

### 9.2. Platform-Independent Pseudocode

~~~text
function validateJwt(token, trustedConfiguration):
    header, untrustedClaims = parseWithoutTrust(token)
    issuerConfig = trustedConfiguration.lookupIssuer(untrustedClaims.iss)
    if issuerConfig is null:
        reject("untrusted issuer")

    if header.alg not in issuerConfig.allowedJwsAlgorithms:
        reject("disallowed algorithm")

    keys = loadTrustedJwks(issuerConfig.jwksUri)
    candidates = keys.matchKidWithinIssuer(header.kid)
    key = requireUniqueAndTrustedCandidate(candidates)

    if not isCompatibleKeyTypeAndParameters(key, header.alg):
        reject("incompatible key")
    if key.use exists and key.use != "sig":
        reject("wrong key purpose")
    if key.key_ops exists and "verify" not in key.key_ops:
        reject("verification not permitted")
    if key.alg exists and key.alg != header.alg:
        reject("algorithm mismatch")
    if not verifyCryptographicSignature(token, key, header.alg):
        reject("invalid signature")

    claims = parseVerifiedClaims(token)
    validateIssuerAudienceTimeTokenTypeAndPermissions(claims, issuerConfig)
    accept(claims)
~~~

This pseudocode is a **design illustration**. In production, use a maintained JOSE/JWT library with explicit configuration for algorithms, issuer, audience, and key resolver; avoid implementing cryptographic algorithms manually.

## 10. Confusing Valid/Invalid Examples

### Scenario A — Wrong `use`

~~~json
{
  "kty": "RSA",
  "kid": "verify-me",
  "use": "enc",
  "alg": "RS256",
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

The key has type RSA and lists `RS256`, yet `use="enc"` declares an encryption purpose. Do not accept this JWK for JWS verification; resolve the metadata discrepancy at key governance.

### Scenario B — Contradictory `use` and `key_ops`

~~~json
{
  "kty": "EC",
  "use": "enc",
  "key_ops": ["verify"],
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>"
}
~~~

`use=enc` and `key_ops=["verify"]` contradict each other. Per RFC 7517, when both appear they **must be consistent**. Do not select this key for signature verification.

### Scenario C — Wrong Algorithm Family

~~~text
JWT header.alg = "HS256"
JWK.kty        = "RSA"
Verifier policy = ["RS256"]
~~~

The JWT requests HMAC while the configured key is RSA and policy permits only RSA-SHA256. The outcome must be **rejection**; never use an RSA public key as an HMAC secret.

### Scenario D — Matching `kid` from a Different Issuer

~~~text
Issuer A JWKS: kid = "main-key" -> public key A
Issuer B JWKS: kid = "main-key" -> public key B
JWT claim iss = Issuer B
API trusts only Issuer A
~~~

Even with an identical `kid`, the API **must not** pull public key B for verification if Issuer B is not in its trusted configuration. `kid` is meaningful only when looked up **within the scope of a trusted key source**.

### Scenario E — `key_ops` Mismatching Role

~~~json
{
  "kty": "RSA",
  "kid": "key-with-wrong-operation",
  "key_ops": ["sign"],
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

This JWK contains only the RSA public portion yet declares `sign`, which requires a private key. The metadata does not match the available key material. A JWS verifier must not treat `["sign"]` as permission to `verify`.

### Scenario F — Omitted `alg`

~~~json
{
  "kty": "RSA",
  "kid": "rs-public-05",
  "use": "sig",
  "n": "<BASE64URL_MODULUS>",
  "e": "AQAB"
}
~~~

This JWK is **not non-compliant simply because `alg` is absent**. The field is optional. However, the verifier must still know in advance which algorithms the issuer is permitted to use—for example, `RS256` only—and must not assume all RSA algorithms are valid.

## 11. Relation to Rotation and JWKS Distribution

During signing key rotation, the issuer typically publishes multiple JWKs temporarily:

~~~text
K1: kid=jwt-sign-01   use=sig   alg=RS256  -> stopped signing, verify-only
K2: kid=jwt-sign-02   use=sig   alg=RS256  -> active signing key
~~~

With `kid`, the verifier knows older tokens require K1 and newer tokens require K2. Yet a key appearing in a JWKS **does not mean** it is still actively signing. States such as "active signing", "verify-only", and "revoked" must be governed through policy and key management systems; these five properties alone cannot express full lifecycle or revocation status.

If a private key is compromised, merely removing its public key from the JWKS may not immediately block verification at consumers holding cached copies. Emergency cache refresh/key-blocking mechanisms are required, rejecting all tokens signed by the compromised key when necessary regardless of `exp`.

## 12. Other Metadata to Know When Reading a JWK

Beyond the five primary properties, the following members are commonly encountered:

| Property | Role | Warning |
| --- | --- | --- |
| `n`, `e` | Public RSA modulus/exponent. | Must validate format and key size. |
| `crv`, `x`, `y` | Curve name and public point coordinates for EC. | Must be compatible with the algorithm. |
| `crv`, `x` | Public parameters for OKP. | Do not confuse with EC points. |
| `d` | Private component of RSA/EC/OKP. | Never publish in a public JWKS. |
| `k` | Symmetric secret of `oct`. | Never publish in a public JWKS. |
| `x5c` | X.509 certificate chain associated with the key. | Must verify chain, key binding, and trust anchor per policy; never trust merely because a certificate is attached. |
| `x5u` | URL where the X.509 certificate resides. | Never fetch arbitrary URLs from tokens or untrusted sources; guard against SSRF. |
| `x5t`, `x5t#S256` | SHA-1 or SHA-256 thumbprint of an X.509 certificate. | Does not self-prove a trustworthy issuer. |

Specifically:

- **`jku` and `jwk` are parameters that may appear in a JWS header**, not authorization to choose a trust source dynamically. `jku` may point to a JWKS; `jwk` may embed a key directly. Never trust keys or URLs supplied by an attacker solely because the JWT carries them.
- Receiving duplicate JSON field names such as two `kid` or two `alg` members can cause parser discrepancies. RFC 7517 specifies handling of duplicate member names; the safest and most controllable choice is to **reject input containing duplicate member names** at the parser boundary.
- A JWKS may contain JWKs of types or algorithms the consumer does not support. Ignore unsupported keys per policy; never add new algorithms to the allowlist automatically.
- Never take a bare `kid` from two different sources and treat them as equivalent; keys must be governed by **issuer + key source + purpose + algorithm**.

## 13. Operational and Security Rules

### For JWK/JWKS Publishers

- Generate keys using trusted cryptographic mechanisms; never use guessable secrets for `oct`.
- Keep private keys and `k` in a secrets management system; export only public keys when external verification is needed.
- Maintain unique, stable `kid` values per key material; update `kid` when rotating keys.
- Separate signing and encryption keys where policy permits; avoid conflicting `use`/`key_ops` metadata.
- Publish only parameters and algorithms that are genuinely usable; validate JWKS payloads before release.
- Pre-publish the new key before signing during rotation, and retire old keys per token lifetime and revocation policies.

### For JWT Verifiers

- Configure trusted issuers, JWKS endpoints, audiences, token types, and permitted algorithms from trusted sources.
- Verify `kty` and parameters against the algorithm; `use`/`key_ops`/`alg` (when present) must comply with policy.
- Scope `kid` lookups strictly to the correct issuer's JWKS; never fetch key URLs specified by the token itself.
- Verify the signature before trusting claims; afterward, validate `iss`, `aud`, `exp`, `nbf`, and business requirements.
- Enforce cache TTLs/limits and rate-limiting on JWKS refreshes; support emergency key removal.
- Log verification failures, `kid`, and issuer at appropriate levels, **without logging sensitive raw JWTs or private keys**.

## 14. Self-Check Exercises

### Exercise 1 — Key Identification

Given the JWK:

~~~json
{
  "kty": "oct",
  "kid": "shared-hs256-03",
  "alg": "HS256",
  "key_ops": ["sign", "verify"],
  "k": "<BASE64URL_SECRET>"
}
~~~

**Question:** May this JWK be published on a public JWKS endpoint for verifying APIs?

**Answer:** No. `kty=oct` and `k` represent a symmetric secret; any party knowing the secret can produce valid MACs. If independent APIs should only verify tokens, use asymmetric signatures and distribute public keys.

### Exercise 2 — Metadata vs. Policy

A JWT specifies `alg="ES256"`, the JWK specifies `kty="EC"` and `alg="ES256"`, while the API's policy permits only `RS256`.

**Answer:** Reject the JWT. Although the metadata appears consistent in key type and algorithm, **the verifier's policy** determines which algorithms are allowed.

### Exercise 3 — Optional Fields

A public JWK has `kty="RSA"`, `n`, `e`, and `kid`, but omits `use`, `key_ops`, and `alg`.

**Answer:** It is not non-compliant simply for omitting those fields. They are optional. The verifier still needs policy defining the allowed algorithm, issuer, and token purpose, and may enforce stricter metadata requirements under its own rules.

### Exercise 4 — `kid` Collision

A JWKS contains two different RSA public keys both having `kid="current"`. A JWT carries `kid="current"`.

**Answer:** Ambiguous configuration. A strictly controlled system should reject non-unique candidates, alert the publisher, and fix `kid` values to distinguish key material. Never blindly pick the first key or iterate through keys until verification succeeds.

## 15. Quick JWK Review Checklist

- [ ] **`kty`:** Present, supported, and suitable for the operation?
- [ ] **Key parameters:** Public/private material properly formatted, compliant with security strength, and respecting publication boundaries?
- [ ] **`kid`:** Resolves to a single key within the **correct trusted issuer/JWKS**?
- [ ] **`use`:** If present, accurately describes signature (`sig`) or encryption (`enc`) purpose?
- [ ] **`key_ops`:** If present, lists appropriate, non-duplicate operations?
- [ ] **`use` + `key_ops`:** If both are present, are they consistent?
- [ ] **`alg`:** If present, compatible with `kty`, parameters, JWT header, and allowlist?
- [ ] **Trusted source:** Did the key actually originate from the configured source and remain unrevoked?
- [ ] **JWT:** After signature verification, were issuer, audience, timestamps, and authorization checks enforced?

## 16. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): definitions of `kty`, `kid`, `use`, `key_ops`, `alg`, and JWKS structure.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and JWK parameter types.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected header, JWS signatures, and `alg`, `kid`, `jwk`, `jku` parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims requiring verification.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key risks, algorithm checks, and secure JWT verification rules.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing thumbprints for JWKs.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): `OKP` key type and EdDSA in JOSE.

**Remember:** `kty` identifies the **key type**; `kid` helps **select the key**; `use` states the **intended purpose**; `key_ops` describes **operations**; and `alg` indicates the **intended algorithm**. To verify JWTs safely, evaluate all five properties within the **context of trusted issuer, JWKS, and policy**, then verify both the signature **and** the relevant claims.
