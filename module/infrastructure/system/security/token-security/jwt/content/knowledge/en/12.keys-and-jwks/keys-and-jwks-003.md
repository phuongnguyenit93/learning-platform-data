# Public, Private, and Symmetric Key Parameters in JWK

JSON Web Key (JWK) is a standardized JSON format for representing cryptographic key material and related metadata. In **Security - JSON Web Token (JWT)** systems, JWK enables issuers and verifiers to exchange keys independently of programming language, platform, or framework. To use JWKs safely, you must understand which parameters belong to each key type, which may be published, which must remain secret, and how binary values are encoded.

This lesson belongs to the **Keys and JWKS** chapter of the **SECURITY_TOKEN_SECURITY_JWT** module. It focuses on JWK key material structures—including RSA, EC, OKP, and symmetric `oct` keys—and clarifies the differences among public JWKs, private JWKs, and keys distributed via JWKS. Its scope covers JWT security in general, independent of Java or Spring.

## 1. How Does JWK Represent Key Material?

A JWK is a JSON object. The `kty` field identifies the key family; remaining fields depend on that family.

| Key Family (`kty`) | Key Form | Typical Public Parameters | Typical Secret Parameters |
| --- | --- | --- | --- |
| `RSA` | RSA key pair | `n`, `e` | `d`, `p`, `q`, `dp`, `dq`, `qi`, `oth` |
| `EC` | Elliptic curve key pair | `crv`, `x`, `y` | `d` |
| `OKP` | Octet key pair | `crv`, `x` | `d` |
| `oct` | Symmetric key | No separate public part | `k` |

Members such as `kty`, `n`, `e`, `crv`, `x`, `y`, `d`, and `k` describe **key material**. Members such as `kid`, `use`, `key_ops`, and `alg` describe identifiers or intended usage. These two groups are related but do not substitute for each other: declaring `use: "sig"` does not turn an encryption key into a signing key, and `alg: "RS256"` cannot fix invalid RSA parameters.

A single JWK can hold both the public and private parts of the same key pair. For instance, an RSA private JWK usually contains `n` and `e` alongside `d` and optionally CRT parameters. When publishing a public JWK, retain only the required public components.

## 2. Value Encoding Rules in JWK

Key values in a JWK are not placed in JSON as arbitrary decimal numbers or plain text strings. JOSE uses **Base64url** to represent octets (bytes).

Base64url uses a URL-safe alphabet:

- Letters `A-Z`, `a-z`, and digits `0-9`.
- Two replacement characters: `-` and `_`.
- In standard JWK representation, no trailing `=` padding is added.

For example, `AQAB` is the Base64url encoding of the byte sequence `01 00 01`, commonly used to represent the RSA exponent 65537. This illustrates how a value is encoded, not a complete RSA key.

### 2.1. Unsigned Integers vs. Byte Strings

Not all JWK parameters follow the same encoding rule:

| Data Form | Rule to Remember | Applicable Examples |
| --- | --- | --- |
| `Base64urlUInt` | Unsigned integer converted to big-endian octets, stripping leading `00` octets for minimal representation, then Base64url-encoded. | RSA integer components such as `n`, `e`, `d`, `p`, `q`, `dp`, `dq`, `qi` and `r`, `d`, `t` inside `oth`. |
| Fixed-length octet string | Exact byte sequence encoded in the defined order; length is significant and leading `00` bytes may need to be preserved. | EC coordinates `x`, `y`; OKP public key `x`; symmetric key `k`. |

Therefore, do not strip leading `00` bytes from every field. For EC coordinates, the byte length must match the full coordinate size of the curve. For symmetric keys, every byte is part of the secret and must never be truncated.

### 2.2. Avoiding Double Encoding

Suppose a system generates 32 random bytes as an HMAC secret. JWK `k` must be the Base64url encoding of **those 32 bytes**. If a system takes an already Base64url-encoded string representing 32 bytes and encodes that string a second time, the result is a different key than intended.

Similarly, never take a password or guessable configuration string and treat its UTF-8 bytes as a strong cryptographic key. Key material must be generated or derived via cryptographic mechanisms suitable for the algorithm and policy.

## 3. RSA Keys — `n`, `e`, and Private Parameters

With `kty: "RSA"`, a JWK represents an RSA key. The public key requires the modulus and public exponent; the private key adds the private exponent and optionally CRT components.

### 3.1. RSA Parameters

| Member | Name | Meaning | Public or Secret? |
| --- | --- | --- | --- |
| `n` | Modulus | Product of the RSA prime factors; primary component of the public key. | Public |
| `e` | Public exponent | Public exponent paired with `n`. A common value is 65537. | Public |
| `d` | Private exponent | Private exponent corresponding to `n` and `e`; required for signing or decryption operations. | Secret |
| `p` | Prime factor 1 | First prime factor of `n`. | Secret |
| `q` | Prime factor 2 | Second prime factor in two-prime RSA. | Secret |
| `dp` | First factor CRT exponent | Exponent component used in CRT optimization. | Secret |
| `dq` | Second factor CRT exponent | Exponent component used in CRT optimization. | Secret |
| `qi` | First CRT coefficient | CRT coefficient relating `q` and `p`. | Secret |
| `oth` | Other primes info | Information for additional prime factors in multi-prime RSA (>2 primes). | Secret |

`n` and `e` suffice to represent an RSA public key. Knowing `d`, `p`, or `q` is not required to verify an RSA signature. Conversely, possessing `n` and `e` does not enable a recipient to sign without the private key.

When a JWK represents an **RSA private key**, `d` must be present. CRT parameters such as `p`, `q`, `dp`, `dq`, and `qi` may be included to optimize computation; if present, they must be consistent with the same RSA key. Never treat a few isolated CRT fields alone as a complete private key.

### 3.2. Example RSA Public JWK

~~~json
{
  "kty": "RSA",
  "kid": "issuer-rsa-public-01",
  "use": "sig",
  "alg": "RS256",
  "n": "<BASE64URL_RSA_MODULUS>",
  "e": "AQAB"
}
~~~

This is a structural example. `n` is a placeholder, not a real modulus. This JWK represents only the public key and may be distributed in a JWKS so parties can verify tokens signed with the corresponding private key.

### 3.3. Example RSA Private JWK

~~~json
{
  "kty": "RSA",
  "kid": "issuer-rsa-private-01",
  "use": "sig",
  "alg": "RS256",
  "n": "<BASE64URL_RSA_MODULUS>",
  "e": "AQAB",
  "d": "<BASE64URL_PRIVATE_EXPONENT>",
  "p": "<BASE64URL_PRIME_P>",
  "q": "<BASE64URL_PRIME_Q>",
  "dp": "<BASE64URL_CRT_EXPONENT_P>",
  "dq": "<BASE64URL_CRT_EXPONENT_Q>",
  "qi": "<BASE64URL_CRT_COEFFICIENT>"
}
~~~

This example illustrates the private fields and **contains no usable key**. Depending on RSA key form and representation, CRT parameters may be provided to optimize math operations. For multi-prime RSA (>2 primes), `oth` holds an array of objects with additional prime info; each object uses `r`, `d`, and `t` as defined by JWA. Most standard deployments use two-prime RSA and omit `oth`.

**Security rule:** an RSA private JWK must be protected like a private key. Removing `d` while still exposing `p`, `q`, `dp`, `dq`, or `qi` leaks private information and can compromise the key. When deriving a public JWK, retain only `kty`, `n`, `e`, and appropriate public metadata.

### 3.4. Validating an RSA Key

When importing or consuming an RSA JWK, verify:

1. `kty` equals `RSA`; required public fields `n` and `e` are present.
2. `n` and `e` Base64url-decode into valid integer representations; no empty or malformed values.
3. Modulus size complies with cryptographic policy. For modern JWA RSA signatures, avoid weak moduli; a minimum of 2048 bits is commonly required.
4. `e` is valid under library and policy requirements; do not assume all values are safe.
5. If private material is present, parameters are mathematically consistent. Never combine `d` from one key with `n`/`e` from another.
6. The permitted algorithm is compatible with the key and verifier policy. Being RSA does not imply all RSA algorithms are automatically accepted.

## 4. EC Keys — `crv`, `x`, `y`, and `d`

With `kty: "EC"`, a JWK represents a key on a supported elliptic curve. The public key is a point on the curve; the private key is the corresponding scalar value.

| Member | Meaning | Public or Secret? |
| --- | --- | --- |
| `crv` | Curve name, e.g., `P-256`, `P-384`, `P-521`. | Public |
| `x` | X coordinate of the public point. | Public |
| `y` | Y coordinate of the public point. | Public |
| `d` | Private scalar value of the EC key. | Secret |

For a private EC JWK, `d` is the required private component; `x` and `y` still represent the corresponding public point. Coordinate bytes must retain their full curve-defined length, while the private scalar follows SEC1/JWA octet encoding rules.

### 4.1. Example EC Public JWK

~~~json
{
  "kty": "EC",
  "kid": "issuer-ec-p256-public-01",
  "use": "sig",
  "alg": "ES256",
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>"
}
~~~

`crv` identifies the curve. `x` and `y` together specify the public point. For `ES256`, keys typically use `P-256`; for `ES384`, `P-384`; and for `ES512`, `P-521`, per JOSE algorithm definitions.

Coordinates are encoded as octet strings of the curve's full byte length. For instance, `P-256` coordinates are 32 bytes; `P-384` are 48 bytes; and `P-521` are 66 bytes. Never strip leading `00` bytes from coordinates just to shorten the string.

### 4.2. Example EC Private JWK

~~~json
{
  "kty": "EC",
  "kid": "issuer-ec-p256-private-01",
  "use": "sig",
  "alg": "ES256",
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>",
  "d": "<BASE64URL_EC_PRIVATE_SCALAR>"
}
~~~

The private JWK contains `d` alongside public point `x`, `y`. These components must belong to the same key pair: the public point must correspond to the private scalar on the specified curve. When publishing only a public JWK, omit `d`.

### 4.3. Validating an EC Key

- Accept only curves in the supported and policy-permitted list.
- `x` and `y` must have the exact expected length, decode cleanly, and form a valid point on the declared curve.
- Reject invalid points or the point at infinity; do not merely check that the JSON contains two strings `x` and `y`.
- `d` must be a valid private scalar within the curve's domain; the public point computed from `d` must match `x`, `y`.
- Validate the `(crv, alg)` pairing. For example, `P-384` cannot be used as an `ES256` key simply because both belong to `EC`.

EC keys may be used for signatures such as ECDSA or key agreement such as ECDH depending on curve, algorithm, and profile. Never infer purpose from `kty: "EC"` alone.

## 5. OKP Keys — `crv`, `x`, and `d`

`OKP` (*Octet Key Pair*) represents certain curve key types whose key material takes octet form. Despite involving curves, this JWK format differs from `EC`: the public key is represented by a single `x` field, without an `x`/`y` coordinate pair.

| Member | Meaning | Public or Secret? |
| --- | --- | --- |
| `crv` | Curve/group subtype, e.g., `Ed25519`, `Ed448`, `X25519`, `X448`. | Public |
| `x` | Byte sequence of the public key. | Public |
| `d` | Byte sequence of the private key. | Secret |

For a private OKP JWK, `d` contains the private key in the curve's specified octet format; `x` is the corresponding public key. Do not apply EC `x`/`y` interpretation to OKP.

### 5.1. Example Ed25519 Public JWK

~~~json
{
  "kty": "OKP",
  "kid": "issuer-ed25519-public-01",
  "use": "sig",
  "alg": "EdDSA",
  "crv": "Ed25519",
  "x": "<BASE64URL_ED25519_PUBLIC_KEY>"
}
~~~

`Ed25519` is a signing key; in JOSE, the `EdDSA` algorithm is used for supported Edwards curves. `X25519` and `X448` serve key agreement and are not drop-in substitutes for Ed25519 signing keys.

### 5.2. Example OKP Private JWK

~~~json
{
  "kty": "OKP",
  "kid": "issuer-ed25519-private-01",
  "use": "sig",
  "alg": "EdDSA",
  "crv": "Ed25519",
  "x": "<BASE64URL_ED25519_PUBLIC_KEY>",
  "d": "<BASE64URL_ED25519_PRIVATE_KEY>"
}
~~~

The values for `x` and `d` are placeholders. Never take an arbitrary text seed or private key string and assign it to `d`; you must follow the algorithm's octet format and conversion rules.

### 5.3. Validating an OKP Key

1. `kty` must be `OKP` and `crv` must belong to the supported curve set.
2. `x` must match the curve's exact byte size and structure.
3. If `d` is present, verify the private material is valid and its derived public key matches `x`.
4. Never substitute `Ed25519` for `X25519`, or vice versa, merely because their names look similar and share the 25519 family.
5. Validate the algorithm: `EdDSA` serves signatures; XDH curves serve key agreement via appropriate mechanisms.

## 6. Symmetric Keys — `kty: "oct"` and Member `k`

Unlike RSA, EC, and OKP, a symmetric key has only **a single shared secret**. In JWK, this key type uses `kty: "oct"` with member `k` holding the Base64url-encoded key bytes.

~~~json
{
  "kty": "oct",
  "kid": "internal-hmac-01",
  "use": "sig",
  "alg": "HS256",
  "k": "<BASE64URL_RANDOM_SECRET>"
}
~~~

`k` is not a public key. Anyone who obtains this value can both generate valid MACs and verify MACs. Therefore:

- Never expose an `oct` JWK containing `k` on a public JWKS endpoint.
- Never place `k` in source code, logs, telemetry, tickets, shared configuration files, or build artifacts.
- Distribute secrets via an access-controlled secrets management system over a secure channel.
- Generate secrets using a CSPRNG; never use passwords, application names, memorable strings, or predictable data.
- Minimize the number of parties provisioned with the secret. Every verifier holding the secret can also sign, so sharing an HMAC secret broadly widens the trust boundary.

### 6.1. HMAC Key Sizes

JWA requires the minimum HMAC key size to match the output size of the corresponding hash function:

| Algorithm | Hash Function | Minimum Key Size |
| --- | --- | --- |
| `HS256` | SHA-256 | 256 bits (32 bytes) |
| `HS384` | SHA-384 | 384 bits (48 bytes) |
| `HS512` | SHA-512 | 512 bits (64 bytes) |

The visible length of the Base64url string is not the key's bit length. You must decode `k` to verify the actual byte count. Never use a long but low-entropy character string as a secret.

### 6.2. Symmetric Keys for Encryption

An `oct` JWK can also represent keys for encryption or key-management algorithms, such as certain AES algorithms. Key size must match the algorithm strictly: for example, AES-128, AES-192, and AES-256 require 128-, 192-, and 256-bit keys respectively. Do not apply HMAC length rules to AES or vice versa.

## 7. Comparison of Public Material and Private Material

| `kty` | Public Portion Needed to Verify/Identify Key | Private Portion to Protect | Publishable in Public JWKS? |
| --- | --- | --- | --- |
| `RSA` | `n`, `e` | `d`, `p`, `q`, `dp`, `dq`, `qi`, `oth` | Yes, public material only |
| `EC` | `crv`, `x`, `y` | `d` | Yes, public material only |
| `OKP` | `crv`, `x` | `d` | Yes, public material only |
| `oct` | No public counterpart | `k` | Never publish secrets |

### 7.1. Why Can Public Keys Be Distributed Widely?

With asymmetric signatures, the private key creates signatures and the public key verifies them. A verifier can know the public key without being computationally able to derive the private key when the algorithm and key size are chosen properly. This enables many APIs to verify tokens without holding secrets capable of minting tokens.

### 7.2. Why Do Symmetric Keys Require Tighter Trust Boundaries?

With HMAC, the same secret both computes and verifies the MAC. Every system that must verify needs that secret and thus also gains signing capability. If a single verifier is compromised, an attacker can extract the secret to forge tokens across that issuer and algorithm scope. This is a critical architectural distinction between HMAC and asymmetric signatures.

### 7.3. A Public JWK Is Not Automatically "Safe to Trust"

A public key is not secret, yet its origin still requires authentication. An attacker can generate their own key pair and publish their public key. If a verifier fetches that public key from an untrusted source, forged tokens will pass cryptographic verification.

Accordingly, verifiers must fetch JWKs from the JWKS/metadata of a configured trusted issuer, validate HTTPS, and enforce issuer policy. `kid`, `alg`, `x5c`, or an in-token URL cannot establish trust on their own.

## 8. Public JWK, Private JWK, and JWKS

### 8.1. Public JWK

A public JWK contains only the public parameters required by the recipient's operations. Example:

~~~json
{
  "kty": "EC",
  "kid": "signing-p256-2026-04",
  "use": "sig",
  "alg": "ES256",
  "crv": "P-256",
  "x": "<BASE64URL_X_COORDINATE>",
  "y": "<BASE64URL_Y_COORDINATE>"
}
~~~

This form is suitable for inclusion in a JWKS for signature verification. `d` is absent.

### 8.2. Private JWK

A private JWK holds both the public and private portions of an asymmetric key, or the secret `k` of a symmetric key. JWK JSON **does not encrypt or protect** secret members by itself. Transmitting private JWKs over a network, writing them to files, or storing them in a database requires external protection.

If a system uses an HSM/KMS or key management service, the private key may be non-exportable as a JWK. The application is granted permission solely to invoke signing operations; the public JWK can be exported for external verification. Do not force private key export merely to satisfy an interchange format.

### 8.3. Public JWKS

A JWKS is a JSON object containing a `keys` array. Example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "sign-rsa-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "kid": "sign-ec-2026-02",
      "use": "sig",
      "alg": "ES256",
      "crv": "P-256",
      "x": "<BASE64URL_X_COORDINATE>",
      "y": "<BASE64URL_Y_COORDINATE>"
    }
  ]
}
~~~

A public JWKS may contain multiple public keys to support rotation, multiple algorithms, or multiple token classes. When distributing a JWKS:

- Include only public material of asymmetric keys.
- Never include `d`, `p`, `q`, `dp`, `dq`, `qi`, `oth`, or secret `k`.
- Never publish `oct` JWKs containing secrets.
- Distribute over HTTPS and bind the endpoint to a configured issuer.
- Old public keys may be retained during transition periods to verify valid tokens, but untrust timestamps must be actively managed.
- Use appropriate caching/TTL and refresh mechanisms; when a key is compromised, ensure an emergency revocation path exists for verifiers.

## 9. Relationship Between Key Material Parameters and Algorithms

One key type may support several algorithms, but not every algorithm is compatible with every set of parameters.

| Algorithm | Key Type | Parameters to Check |
| --- | --- | --- |
| `HS256`, `HS384`, `HS512` | `oct` | `k` meets required length and entropy. |
| `RS256`, `RS384`, `RS512` | `RSA` | `n`, `e`; corresponding private key for signing. |
| `PS256`, `PS384`, `PS512` | `RSA` | `n`, `e`; verify policy for RSA-PSS. |
| `ES256` | `EC` | `crv: "P-256"`, `x`, `y`. |
| `ES384` | `EC` | `crv: "P-384"`, `x`, `y`. |
| `ES512` | `EC` | `crv: "P-521"`, `x`, `y`. |
| `EdDSA` | `OKP` | Supported Edwards curve, e.g., `Ed25519` or `Ed448`. |

JWE algorithms may use keys for different roles such as key wrapping, key agreement, or content encryption. Do not use the JWS table above to infer JWE configurations.

The verifier must maintain an algorithm allowlist from trusted configuration. Never let `alg` inside a JWT dictate how the same key byte string is interpreted. An RSA public key must never be turned into an HMAC secret simply because a token declares `HS256`; an EC key on `P-384` does not become valid for `ES256`.

## 10. Key Origins and Conversion from Other Formats

In practice, keys may be generated in an HSM/KMS, imported from a key management system, or converted from PEM/DER formats. JWK is a **representation format**, not a key-generation algorithm and not a private-key protection mechanism.

When converting:

1. Accurately identify the source key type and algorithm.
2. Use a trusted cryptographic/JOSE library to parse PEM/DER or KMS interfaces.
3. Convert each component per the rules for `kty`; never slice PEM strings manually or convert bytes via ad-hoc string manipulation.
4. Verify the generated public parameters match the source public key; if private material is included, validate the key pair.
5. Delete or protect intermediate artifacts containing private material after conversion.
6. If only verification is needed, export solely the public JWK; never move private keys out of an HSM/KMS.

For non-exportable keys, the signing service can retain the key inside the HSM/KMS and expose only the public JWK. Verifiers do not need a private JWK to validate signatures.

## 11. Validating a JWK Before Use

Successful JSON parsing alone does not mean a key is valid. Validation should proceed in layers:

### Layer 1 — Structure and Data Types

- Valid JSON, with no duplicate member names causing parser discrepancies.
- `kty` exists and is a supported type.
- Required members for the key type are present with the correct data types.
- Base64url strings decode cleanly without invalid characters or unexpected empty data.

### Layer 2 — Key-Family Parameters

- **RSA:** `n` and `e` are valid; modulus size meets policy; private parameters are consistent if present.
- **EC:** `crv` is permitted; coordinates have the exact expected length and form a valid public point; private scalar corresponds to the public point.
- **OKP:** `crv` is valid; `x`/`d` have proper size and format; public/private pair matches.
- **oct:** `k` meets algorithm length and entropy requirements; handled strictly within a secret boundary.

### Layer 3 — Usage Policy

- `use`, `key_ops`, and `alg`, if present, are consistent and compatible.
- Algorithm is in the allowlist; key type and curve match.
- Key matches intended purpose: signing/verifying vs. encryption/key agreement.
- Do not use keys whose trust has expired, that are revoked, or that belong to a different environment/issuer.

### Layer 4 — Origin and Lifecycle

- The JWK originates from an issuer/JWKS configured as trusted.
- The endpoint is protected by HTTPS and free from unauthorized modification.
- `kid` is looked up strictly within the corresponding issuer's scope; no ambiguous duplicates.
- Caches update per rotation policy; emergency key blocking is supported.

A key with mathematically valid parameters may still be untrusted if its origin is untrusted. Conversely, a key from the right endpoint still requires format, algorithm, and state validation before use.

## 12. Storing and Protecting Private Material

Private keys and symmetric secrets must be protected throughout generation, storage, usage, backup, rotation, and destruction.

- Prefer an HSM/KMS or access-controlled secrets manager. Restrict exporting raw private material.
- Apply least privilege: asymmetric verifying services need only public keys; signing services get access only to required keys.
- Encrypt stored keys and backups; control who may restore or export keys.
- Never log private JWKs, `d`, `p`, `q`, `k`, or sensitive tokens.
- Audit key creation, export, rotation, signing-access grants, revocation, and destruction.
- Define how replicas, snapshots, backups, and standby environments are handled upon key destruction.
- When a private key is compromised, revoke signing capability and untrust the corresponding public key at verifiers; deleting a private key file from one host alone is insufficient.

**A private JWK is not an encrypted container.** If storing JSON containing secret members on disk or transmitting it over a network, protect it externally with encryption, access controls, and secure transport.

## 13. Common Mistakes

| Mistake | Why It Is Dangerous or Wrong | Remediation |
| --- | --- | --- |
| Putting RSA `d` or CRT parameters into a public JWKS | Leaks the private key, enabling unauthorized signing or decryption. | Export only `n`, `e`, and appropriate public metadata. |
| Putting EC `d` into a public JWK | Leaks the EC key pair's private scalar. | Remove `d` from public JWKs. |
| Putting OKP `d` into a JWKS | Leaks the EdDSA/XDH private key. | Publish only `crv`, `x`, and public metadata. |
| Exposing `oct.k` on a public endpoint | Recipients can forge valid MACs. | Distribute secrets via secrets manager / private secure channel. |
| Treating Base64url as encryption | Base64url is merely encoding; anyone can decode it. | Protect private material with encryption and access control. |
| Encoding a Base64url string a second time | Produces key material differing from the original bytes. | Base64url-encode raw octets exactly once. |
| Stripping leading `00` bytes from EC coordinates | Breaks expected byte length and alters point representation. | Preserve fixed curve-defined byte length. |
| Using OKP `x` as an EC coordinate | Conflates two distinct JWK structures. | Interpret strictly by `kty` and `crv`. |
| Using `Ed25519` instead of `X25519` | Confuses a signing key with a key-agreement key. | Verify exact curve and algorithm purpose. |
| Reusing one `kid` for old and new keys | Caches/consumers may select the wrong key or cause ambiguity. | Assign a new `kid` for new key material. |
| Trusting a public key just because it appears in a JWK | A JWK does not prove key origin. | Bind to trusted issuer and JWKS. |
| Using an RSA public key as an HMAC secret | Creates an algorithm/key confusion vulnerability. | Allowlist algorithms and bind `alg` to `kty`. |

## 14. Combined Example: JWT Issuance and Verification

Suppose an issuer issues `RS256` access tokens.

**Issuer side:**

1. Generate an RSA key pair per policy.
2. Store private material (`d` and related private parameters) in an HSM/KMS or protected keystore.
3. Use the private key to sign JWTs.
4. Publish a public JWK containing only `kty`, `n`, `e`, `kid`, and required metadata.

**Public JWKS:**

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "access-signing-2026-04",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

**Illustrative JWT header:**

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "access-signing-2026-04"
}
~~~

**Verifying API side:**

1. Select the issuer from trusted configuration and fetch the corresponding JWKS.
2. Locate the public JWK by `kid` within that issuer's key set.
3. Verify `kty=RSA`, parameters `n`/`e`, key purpose, and permitted algorithm.
4. Verify the signature using the public key.
5. Once the signature is valid, validate `iss`, `aud`, `exp`, `nbf`, token type, and access permissions.

The API never needs `d`, `p`, `q`, or any private parameter. If a public JWK inside a JWKS contains any of these fields, treat it as a secret material exposure incident.

## 15. Checklist When Designing or Reviewing a JWK

**Key structure**

- [ ] `kty` is supported and matches the key material type.
- [ ] Required members are present, correctly typed, and Base64url-decode cleanly.
- [ ] RSA has `n`/`e`; EC has `crv`/`x`/`y`; OKP has `crv`/`x`; `oct` has `k`.
- [ ] Private parameters correspond to the public material and belong to the same key pair.
- [ ] Key size, curve, and secret length comply with policy.

**Publication**

- [ ] Public JWKS contains only public material of asymmetric keys.
- [ ] No RSA private parameters, EC/OKP `d`, or `oct.k` appear in public JWKS.
- [ ] Private JWKs are externally protected because JSON does not encrypt contents.
- [ ] Symmetric secrets are distributed separately via a secrets management channel.

**Usage**

- [ ] `alg`, `use`, and `key_ops` are consistent with key type and policy.
- [ ] `kid` is unique within the issuer scope and used to look up the right JWKS.
- [ ] Key source is trusted; key has not been revoked.
- [ ] Plans exist for rotation, cache refresh, emergency revocation, and destruction.

## 16. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structures and common members.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): RSA, EC, and oct key parameters and JOSE algorithms.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): OKP keys and EdDSA/XDH algorithms in JOSE.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): key usage in JWS signatures.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure JWT verification practices and preventing algorithm confusion.

**Remember:** `RSA` publishes `n`/`e` and keeps private components secret; `EC` publishes `crv`/`x`/`y` and keeps `d`; `OKP` publishes `crv`/`x` and keeps `d`; `oct` keeps `k` secret because it has no public counterpart. Base64url only encodes bytes—it does not protect secrets. Distribute only public material through a trusted JWKS source and manage private material across the entire key lifecycle.
