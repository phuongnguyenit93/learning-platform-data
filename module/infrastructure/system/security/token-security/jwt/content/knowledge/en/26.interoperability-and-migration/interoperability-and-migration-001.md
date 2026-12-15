# Algorithm and Key Type Matrix Across Systems

## 1. Why Is an Algorithm and Key Type Matrix Needed?

A JSON Web Token (JWT) can be issued in one system and verified or decrypted in another. The two parties may use different programming languages, cryptographic libraries, operating systems, key management services, and key storage formats.

Having both sides claim JWT support is not enough to guarantee interoperability. One side may sign with ECDSA and output signatures in ASN.1 DER format, whereas JWS requires a fixed-length concatenation of R followed by S bytes. One side may configure RSA-PSS with the library's default salt length, whereas JOSE requires the salt length to equal the hash output length. Another system may read PEM keys while the other exchanges keys as JWK.

These differences can cause a token that is valid at the issuer to be rejected at the resource server. More dangerously, automatically downgrading algorithms, using the wrong key type, or sharing the same key material for multiple purposes can introduce security vulnerabilities.

An interoperability matrix must answer:

- What is the exact JOSE algorithm name, and is it used in the `alg` or `enc` position?
- Which key family, curve, and key size does that algorithm require?
- Does the issuer need a private key or a shared secret; does the recipient need a public key or the same secret?
- Which parameters must a JWK contain, and which parameters must never be published?
- In what format is the signature or ciphertext serialized?
- Do the libraries on both systems support the same algorithm and the same parameters?
- When migrating algorithms or keys, for what time window do both sides maintain verification capability?

## 2. Distinguishing JWS and JWE Algorithms Before Building the Matrix

The name `alg` appears in both JWS and JWE, but its meaning is not the same.

| Token type | Header | Meaning |
| --- | --- | --- |
| JWS (signed/MAC JWT) | alg | Algorithm for creating or verifying the digital signature/MAC |
| JWE (encrypted JWT) | alg | Key management algorithm: encrypts, wraps, or agrees on the Content Encryption Key (CEK) |
| JWE | enc | Content encryption algorithm that also protects ciphertext integrity |

Example JWS protected header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT"
}
~~~

This is a JWS using an RSA PKCS#1 v1.5 signature with SHA-256.

Meanwhile:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "cty": "JWT"
}
~~~

This is a JWE header: `RSA-OAEP-256` protects the CEK using RSA-OAEP with SHA-256; `A256GCM` encrypts the content using AES-GCM with a 256-bit key.

Do not use the JWS signing algorithm matrix to infer how JWE keys are used. For example, `RS256` and `RSA-OAEP-256` both involve RSA, but they perform two different operations with different parameters and purposes.

## 3. Key Families in JWK

JSON Web Key (JWK) is a JSON format for representing cryptographic keys. The `kty` field indicates the key family; `crv` specifies the curve or subtype for the corresponding key families.

| kty | Key family | Common public parameters | Private parameters |
| --- | --- | --- | --- |
| oct | Octet symmetric key | No equivalent public field | `k` holds the secret key |
| RSA | RSA | `n` (modulus), `e` (public exponent) | `d`, often with `p`, `q`, `dp`, `dq`, `qi` |
| EC | Elliptic Curve | `crv`, `x`, `y` | `d` |
| OKP | Octet Key Pair, used for EdDSA and XDH | `crv`, `x` | `d` |

Meaningful fields:

- `kty`: key family; case-sensitive value.
- `crv`: curve or key subtype.
- `x`, `y`: coordinates or public key material as defined by the key family.
- `n`, `e`: RSA modulus and public exponent.
- `d`: private key material.
- `k`: symmetric secret key.
- `use`: public key usage, typically `sig` or `enc`.
- `key_ops`: permitted operations, such as `sign`, `verify`, `encrypt`, `decrypt`, `wrapKey`, `unwrapKey`, `deriveKey`, or `deriveBits`.
- `alg`: intended algorithm for use with the key.
- `kid`: key identifier for locating the corresponding key in a JWK Set.

`use`, `key_ops`, and `alg` are metadata that help constrain how a key is used. They do not replace the verifier's allowlist and trust policy. RFC 7517 recommends not using `use` and `key_ops` together; if both appear, they must be consistent. JWK `alg` is optional, but if present it must match the algorithm configured for the key.

### Public JWK Examples

An RSA public JWK:

~~~json
{
  "kty": "RSA",
  "kid": "signing-rsa-2026-01",
  "use": "sig",
  "alg": "RS256",
  "key_ops": ["verify"],
  "n": "base64url-modulus",
  "e": "AQAB"
}
~~~

An EC public JWK:

~~~json
{
  "kty": "EC",
  "crv": "P-256",
  "kid": "signing-ec-2026-01",
  "use": "sig",
  "alg": "ES256",
  "key_ops": ["verify"],
  "x": "base64url-x-coordinate",
  "y": "base64url-y-coordinate"
}
~~~

The values `n`, `x`, and `y` in the examples are illustrative placeholders, not usable keys. Never copy a private JWK, the `k` of a symmetric key, or the `d` of an asymmetric key into a public JWKS.

## 4. JWS Signature Algorithm and Key Family Matrix

The algorithms below are defined in JOSE for JWS. Each algorithm must be bound to its exact key family and parameters.

| JOSE alg | Operation | JWK kty | Curve / key size | Signing party | Verifying party |
| --- | --- | --- | --- | --- | --- |
| HS256 | HMAC-SHA-256 | oct | Secret at least 256 bits | Shared secret | Same shared secret |
| HS384 | HMAC-SHA-384 | oct | Secret at least 384 bits | Shared secret | Same shared secret |
| HS512 | HMAC-SHA-512 | oct | Secret at least 512 bits | Shared secret | Same shared secret |
| RS256 | RSASSA-PKCS1-v1_5 + SHA-256 | RSA | RSA at least 2048 bits | RSA private key | RSA public key |
| RS384 | RSASSA-PKCS1-v1_5 + SHA-384 | RSA | RSA at least 2048 bits | RSA private key | RSA public key |
| RS512 | RSASSA-PKCS1-v1_5 + SHA-512 | RSA | RSA at least 2048 bits | RSA private key | RSA public key |
| PS256 | RSASSA-PSS + SHA-256, MGF1-SHA-256 | RSA | RSA at least 2048 bits; 32-byte salt | RSA private key | RSA public key |
| PS384 | RSASSA-PSS + SHA-384, MGF1-SHA-384 | RSA | RSA at least 2048 bits; 48-byte salt | RSA private key | RSA public key |
| PS512 | RSASSA-PSS + SHA-512, MGF1-SHA-512 | RSA | RSA at least 2048 bits; 64-byte salt | RSA private key | RSA public key |
| ES256 | ECDSA + SHA-256 | EC | P-256 | EC private key | EC public key |
| ES384 | ECDSA + SHA-384 | EC | P-384 | EC private key | EC public key |
| ES512 | ECDSA + SHA-512 | EC | P-521 | EC private key | EC public key |
| Ed25519 | EdDSA with Ed25519 parameters | OKP | crv: Ed25519 | OKP private key | OKP public key |
| Ed448 | EdDSA with Ed448 parameters | OKP | crv: Ed448 | OKP private key | OKP public key |

The RSA and HMAC key size requirements above come from JWA. Deployment policies may set higher requirements depending on cryptographic standards and operating environments.

### HMAC: The Same Secret on Both Sides

With `HS256`, the issuer and every verifier need the same secret. Any party possessing the secret can generate a valid signature, so sharing an HMAC key expands the number of systems capable of issuing tokens.

Do not use user passwords or memorable strings as secrets. Keys must be generated randomly using a cryptographic random number generator and have at least the minimum entropy required by the algorithm. If configuration stores the secret in Base64, all systems must agree on decoding the Base64 into the exact same byte sequence before passing it to HMAC. Using the Base64 string as a text key instead of decoding it produces a different key.

### RSA: Private Key Signs, Public Key Verifies

The issuer holds the RSA private key. Resource servers only need the RSA public key. This approach fits well when there are multiple independent verifiers and you do not want to grant token-signing capability to each verifier.

JWA requires an RSA key size of at least 2048 bits for `RS*` and `PS*`. A public JWK carries `n` and `e`; a private JWK additionally includes `d` along with private parameters. Public keys can be distributed via JWKS; private keys must remain inside a protected key boundary.

### ECDSA: The Curve Must Match `alg` Exactly

`ES256` means ECDSA over NIST `P-256` with SHA-256. It is not a generic name for every 256-bit curve. For example, `secp256k1` is not `P-256`; you cannot swap the curve while keeping `alg` as `ES256`.

### RSA-PSS: Same RSA Family, Different Parameters from `RS*`

`PS256` also uses RSA, but it uses RSASSA-PSS instead of PKCS#1 v1.5. JOSE specifies SHA-256 hash, MGF1-SHA-256, and a salt length equal to 32 bytes. A library using a different salt length can produce a signature that does not interoperate even when both sides support RSA-PSS.

### Ed25519 and Ed448: Algorithm Update Note

RFC 8037 originally registered the JOSE algorithm `EdDSA`, where the curve was identified via `crv`. RFC 9864, published in October 2025, added the fully-specified identifiers `Ed25519` and `Ed448`, and marked the legacy polymorphic identifier `EdDSA` as deprecated in the JOSE registry.

For new deployments, prefer the specific identifier `Ed25519` or `Ed448` when systems and libraries on both sides support them. The JOSE registry currently lists these identifiers as `Optional` for implementation requirements, so do not assume every library already supports them. When migrating from a system currently issuing `EdDSA`, explicitly confirm the current libraries, registry status, and profile actually supported by partners; do not change the `alg` string on your own without updating or verifying the algorithm contract.

JWKs for these keys use `kty` `OKP`, the corresponding `crv`, and `x` for the public key. `d` is the private key material. `X25519` and `X448` are subtypes used for key agreement, not curves for EdDSA signing.

### `none` Is Not a Safe Signing Choice

`none` is an Unsecured JWS with no signature or MAC. Do not put `none` in the allowlist for ordinary access tokens or ID Tokens. It may only be used in special profiles that explicitly specify that integrity is guaranteed by another mechanism and that are isolated from ordinary authentication flows.

## 5. JWK Matrix by Key Family

| Key family | Public JWK | Private JWK | Used with |
| --- | --- | --- | --- |
| oct | No standalone public key | `k` | HMAC JWS; AES key wrap; direct JWE; corresponding symmetric algorithms |
| RSA | `n`, `e` | `n`, `e`, `d`; may add `p`, `q`, `dp`, `dq`, `qi` | JWS `RS*`/`PS*`; JWE RSA key management |
| EC | `crv`, `x`, `y` | Public fields and `d` | JWS ECDSA; JWE ECDH-ES on supported curves |
| OKP | `crv`, `x` | Public fields and `d` | Ed25519/Ed448 signatures; X25519/X448 key agreement |

Not every combination of key family and algorithm is valid. For example:

- Do not use an RSA JWK for `ES256`.
- Do not use EC `P-384` for `ES256`.
- Do not use OKP `X25519` as an `Ed25519` signing key.
- Do not publish an `oct` JWK publicly; `k` is a secret.
- Do not use a private JWK for verification when a public key suffices.

## 6. JWE Key Management Algorithm Matrix

In JWE, `alg` specifies how the CEK is generated, encrypted, wrapped, or agreed upon. It is not the content encryption algorithm.

| JWE alg | Mechanism | Key family / material | Sending side | Receiving side |
| --- | --- | --- | --- | --- |
| RSA-OAEP | RSAES-OAEP with JOSE default parameters | RSA | Recipient's RSA public key | Corresponding RSA private key |
| RSA-OAEP-256 | RSAES-OAEP with SHA-256 and MGF1-SHA-256 | RSA | Recipient's RSA public key | Corresponding RSA private key |
| A128KW / A192KW / A256KW | AES Key Wrap | `oct`, 128/192/256 bits respectively | Shared wrapping key | Same wrapping key |
| dir | Directly uses shared key as CEK | `oct`, size must match `enc` | Shared CEK | Same CEK |
| ECDH-ES | ECDH-ES + Concat KDF, derives CEK directly | Suitable EC or OKP key agreement | Recipient public key and ephemeral private key | Recipient private key |
| ECDH-ES+A128KW / A192KW / A256KW | ECDH-ES, then uses derived key to wrap CEK | Suitable EC or OKP key agreement | Recipient public key and ephemeral private key | Recipient private key |
| PBES2-HS256+A128KW | PBKDF2-HMAC-SHA-256 then AES Key Wrap | Password/passphrase with salt and iteration count | Passphrase | Same passphrase and parameters |

With `ECDH-ES`, JWE typically carries the ephemeral public key in the `epk` header; the recipient uses the corresponding private key to compute the same shared secret. You must validate `kty`, `crv`, and the validity of the public key point before performing key agreement.

`X25519`/`X448` can be used for `ECDH-ES` per RFC 8037. They serve key agreement and must not be used in place of `Ed25519`/`Ed448` signing keys. RFC 9864 did not deprecate polymorphic encryption algorithms because it did not yet define replacements for them; therefore, when using `ECDH-ES`, both sides must still agree on a specific curve, validate `crv` on both the static key and `epk`, and restrict allowed curves in the profile.

### `enc` Determines the Required CEK Size

| JWE enc | Content algorithm | CEK size |
| --- | --- | --- |
| A128GCM | AES-GCM | 128 bits (16 bytes) |
| A192GCM | AES-GCM | 192 bits (24 bytes) |
| A256GCM | AES-GCM | 256 bits (32 bytes) |

For example, with `alg` `dir` and `enc` `A256GCM`, the shared key is the CEK itself and must be exactly 32 bytes. With `alg` `A256KW`, the wrapping key is 32 bytes, while the wrapped CEK has the size dictated by `enc`. These two keys have different roles and must not be confused.

`RSA1_5` is a JWE key management algorithm based on RSAES-PKCS1-v1_5. RFC 8725 recommends avoiding RSA PKCS#1 v1.5 encryption algorithms and preferring `RSA-OAEP`. This does not mean `RS256` (a JWS signature algorithm) is `RSA1_5`; the two algorithms belong to two different cryptographic operations.

## 7. Common Key Formats Across Systems

JWK is JOSE's key exchange format, whereas cryptographic libraries may use PEM, DER, PKCS#8, or SubjectPublicKeyInfo (SPKI) formats.

| Format | Content | Key points to note |
| --- | --- | --- |
| JWK/JWKS | JSON representing one or more keys | Numeric fields are Base64URL-encoded per JWK rules; not PEM |
| PEM | Text armor containing DER data | Only a presentation layer; read the label to identify the inner structure |
| DER | Binary ASN.1 data | The same key can have multiple different DER structures |
| PKCS#1 RSA | RSA public/private key structure | Specific to RSA; not synonymous with PKCS#8 |
| PKCS#8 | General private key structure | Can wrap many types of private keys |
| SPKI / X.509 SubjectPublicKeyInfo | General public key structure | Commonly used to exchange public keys in PEM |
| X.509 certificate | Certificate containing public key and identity/CA signature info | A certificate is not a private key; chain and trust policy must be verified |

PEM labels such as `BEGIN PRIVATE KEY`, `BEGIN RSA PRIVATE KEY`, `BEGIN PUBLIC KEY`, or `BEGIN CERTIFICATE` cannot replace validating the key type and structure. A system must know precisely which format the library's import/export APIs accept.

### Important Conversion Rules

- RSA JWK uses `n` and `e` as `Base64urlUInt`; strip any extra leading zero octet on the modulus if the library returns one.
- EC JWK uses `crv`, `x`, `y` with full octet length matching the curve.
- OKP JWK uses `crv` and `x` according to the encoding defined for the subtype.
- Private JWK requires `d`; never send private parameters to a public JWKS.
- Symmetric JWK uses `k`; never publish `k` in a public JWKS.
- Do not Base64URL-encode an entire PEM string to populate `x`, `n`, or `k`. Each field represents key material according to a specific structure.

## 8. ECDSA Signature Differences: DER vs. JOSE Raw Signature

This is a common interoperability failure when one side uses OpenSSL or a cryptographic API that returns ECDSA signatures in ASN.1 DER format, while the other expects JWS format.

In JWS, an ECDSA signature is the concatenation of two fixed-length unsigned integers:

~~~text
signature = I2OSP(R, coordinate_length) || I2OSP(S, coordinate_length)
~~~

| Algorithm | R length | S length | Total JWS signature |
| --- | --- | --- | --- |
| ES256 / P-256 | 32 bytes | 32 bytes | 64 bytes |
| ES384 / P-384 | 48 bytes | 48 bytes | 96 bytes |
| ES512 / P-521 | 66 bytes | 66 bytes | 132 bytes |

P-521 has 521 bits, so each number is represented in 66 bytes to hold all bits. Do not strip leading zero bytes from R or S when converting to JWS.

DER typically contains a `SEQUENCE` of two variable-length `INTEGER`s, which may have a leading zero byte to represent a positive number. Therefore:

- Do not place a DER signature directly into the JWS signature segment.
- When signing, convert DER `(r, s)` into two fixed-length octet strings and concatenate `R || S`.
- When verifying, if the library only accepts DER, split the JWS signature into R/S and encode them into a compliant DER `INTEGER`/`SEQUENCE` before calling the API.
- Test cases where R or S begins with a zero byte, and test P-521.

Some JOSE libraries already perform this conversion automatically. Do not convert a second time if the library already returns the signature in JWS format.

## 9. RSA-PSS Parameter Differences

The name `PS256` does not merely mean RSA and SHA-256. JOSE specifies:

- RSASSA-PSS.
- Hash SHA-256.
- Mask Generation Function MGF1 with SHA-256.
- Salt length equal to the hash output size, i.e., 32 bytes.
- Other parameters per defaults specified in JWA.

Similarly, `PS384` uses SHA-384/MGF1-SHA-384 with a 48-byte salt; `PS512` uses SHA-512/MGF1-SHA-512 with a 64-byte salt.

Some RSA-PSS APIs allow salt length `auto`, `digest`, `max`, or a specific byte count. Do not rely on a library's default without confirming it matches JOSE. A PSS signature generated with a different salt length may fail verification on a JOSE-compliant verifier.

## 10. Distinguishing `RS256`, `RSA-OAEP`, and Easily Confused Names

| Name | Position | Purpose | Keys |
| --- | --- | --- | --- |
| RS256 | JWS `alg` | Sign/verify with RSASSA-PKCS1-v1_5 + SHA-256 | Private signs, public verifies |
| PS256 | JWS `alg` | Sign/verify with RSASSA-PSS + SHA-256 | Private signs, public verifies |
| RSA-OAEP-256 | JWE `alg` | Encrypt/decrypt CEK with RSA-OAEP | Public encrypts, private decrypts |
| RSA1_5 | JWE `alg` | Encrypt/decrypt CEK with RSAES-PKCS1-v1_5 | Public encrypts, private decrypts |

You cannot substitute `RSA-OAEP-256` for `RS256` simply because both use an RSA key pair. They are incompatible at the cryptographic operation and token format levels.

## 11. Support Matrix Between Systems

Before deployment, build a concrete matrix for each issuer/verifier pair. Example:

| Component | Issuer A | Gateway B | API C |
| --- | --- | --- | --- |
| JWS algorithm | RS256 | Verify RS256 | Verify RS256 |
| Key family | RSA | RSA public JWK | RSA public JWK |
| Key size | 3072 bit | 3072 bit | 3072 bit |
| Key format | Private key in KMS | Public JWKS | Public JWKS |
| JWK kid | rsa-2026-01 | Cache by kid | Cache by kid |
| Token profile | Fixed issuer, audience, type | Same profile | Same profile |
| Signature encoding | JWS RSA signature | JOSE compact | JOSE compact |

The matrix above is an example of how to record the contract, not a mandatory recommendation to use 3072-bit RSA. Fill in the actual values confirmed by both sides.

### Questions That Must Be Confirmed with Partners

1. Is the exact JOSE algorithm identifier supported, or only a cryptographic primitive with a similar name?
2. Are JWK `kty`, `crv`, `alg`, `use`, and `key_ops` supported properly?
3. Are JWKS endpoint, cache TTL, refresh on a new `kid`, and key rollover handling supported?
4. Does the system accept public keys as JWK, PEM, DER, or certificate?
5. Are ECDSA signatures converted to JWS raw `R || S` format?
6. Can RSA-PSS be configured with MGF1 hash and salt length per JOSE?
7. Is the HMAC secret read as raw bytes or text; is Base64 decoded first?
8. Are the new `Ed25519`/`Ed448` algorithms supported; if only `EdDSA` is supported, which legacy profile is in use?
9. Are there limits on key size, curve, token size, or number of keys in JWKS?
10. Are the same token profile, issuer, audience, and token type supported?

## 12. Rules for Binding Algorithms to Keys

RFC 8725 requires libraries to allow the caller to specify the set of supported algorithms and reject algorithms outside that set. Every key must be used with exactly one algorithm, and this must be checked when performing the cryptographic operation.

A secure verifier should check all of the following simultaneously:

- `alg` is in the allowlist configured for the issuer and token type.
- `kty` matches the key family required by the algorithm.
- `crv` matches the curve/subtype of the algorithm.
- JWK `alg`, if present, matches the permitted algorithm.
- `use` or `key_ops`, if present, permits the exact operation (`verify`/`decrypt`/`unwrap`/`derive`).
- `kid` is used only to select a key from a trusted source; it never alters the allowlist.
- The key is not reused for another algorithm or purpose.
- Key size and cryptographic parameters meet the algorithm's requirements.

Do not infer the algorithm solely from the key type. An RSA key may be usable by a library for multiple RSA operations, but the token profile must pin the exact permitted algorithm. Do not use the same key material for both JWS signing and JWE key management just because both belong to the RSA family.

### Avoiding Algorithm Confusion Between HMAC and RSA

Never use an RSA public key as an HMAC secret. If a verifier accepts both `HS256` and `RS256` without strict key-type binding, an attacker can exploit the difference between a shared secret and a public key to forge signatures in some flawed implementations.

Mitigation:

- Strictly separate key sets and allowlists by algorithm.
- Never convert an RSA public key into an HMAC secret.
- Never automatically try multiple algorithms sequentially for the same token.
- Give each JWK its own metadata and usage policy.
- When migrating algorithms, never reuse old key bytes as the key for the new algorithm.

## 13. JWKS and Public Key Distribution

JWKS is a JSON Web Key Set containing one or more JWKs. The issuer can publish public keys at an endpoint configured in trusted metadata.

Example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "rsa-2026-01",
      "use": "sig",
      "alg": "RS256",
      "key_ops": ["verify"],
      "n": "base64url-modulus",
      "e": "AQAB"
    },
    {
      "kty": "EC",
      "crv": "P-256",
      "kid": "ec-2026-01",
      "use": "sig",
      "alg": "ES256",
      "key_ops": ["verify"],
      "x": "base64url-x",
      "y": "base64url-y"
    }
  ]
}
~~~

In a real deployment, `n`, `x`, and `y` must be valid key material. Never put private parameters or symmetric secrets in a public JWKS.

### Role of `kid`

`kid` helps the verifier locate the right key within a trusted key set. It is neither proof that a key is trustworthy nor an algorithm specification. The verifier must:

- Restrict the JWKS URI according to trusted issuer/metadata.
- Never fetch arbitrary URLs from `jku` or `x5u` in a token.
- Never use `kid` to perform arbitrary lookups without input validation.
- Handle a missing `kid` via a rate-limited JWKS refresh process to avoid request storms.
- Reject if multiple keys match and a unique one cannot be selected according to policy.
- Cache public keys with a defined TTL and update mechanism.

For HMAC, the secret must not be published in a public JWKS. If verifiers need the same secret, it must be distributed through a separate secret management channel with per-recipient access control.

## 14. Migrating from `HS256` to `RS256`

A common scenario is migrating from shared-secret HMAC to asymmetric signatures so that only the issuer retains signing authority while resource servers only need the public key.

### Before Migration

~~~text
Issuer A:
  HS256 secret = shared-secret

Gateway B:
  HS256 secret = shared-secret

API C:
  HS256 secret = shared-secret
~~~

Every component holding the secret can sign tokens. If one resource server is compromised, the secret can be extracted and used to forge tokens for the entire system.

### After Migration

~~~text
Issuer A:
  RSA private key -> signs RS256
  Public JWK -> publishes JWKS

Gateway B:
  RSA public key -> verifies RS256

API C:
  RSA public key -> verifies RS256
~~~

Resource servers no longer need a private signing key. Compromising a verifier no longer automatically grants the ability to issue forged tokens.

### Transition Phases

1. **Inventory:** identify issuers, verifiers, token profiles, secrets in use, access token TTL, refresh tokens, and systems capable of signing.
2. **Choose target:** agree on `RS256` or another asymmetric algorithm supported by both sides; define key size, JWK fields, `kid`, and profile.
3. **Generate new key pair:** generate the RSA private key in KMS/HSM or a controlled key store; do not convert the old shared secret into a private key.
4. **Distribute public key:** publish the public JWK via trusted JWKS and deploy verifiers supporting `RS256` before the issuer starts issuing new tokens.
5. **Open compatibility window:** verifiers temporarily accept both old `HS256` tokens and new `RS256` tokens, but each algorithm must be bound to its own key and explicit allowlist.
6. **Switch issuer:** issue new tokens only with `RS256`; stop issuing `HS256` tokens in the final stage.
7. **Wait for old tokens to expire:** retain `HS256` verification capability for at most the old token TTL plus clock skew and defined deployment/cache propagation delays.
8. **Retire `HS256`:** remove the old secret from verifiers, flush related caches, and revoke the secret per key management procedures.
9. **Monitor:** measure token counts by `alg`/`kid`, verification errors, and systems still issuing old tokens.

Do not enable an overly broad shared allowlist just to get through migration. If a token has `alg` `RS256`, the verifier selects only the RSA public key bound to `RS256`; never fall back to HMAC if RSA verification fails.

## 15. Migrating Between `RS256` and `PS256` or ECDSA

Switching `RS256` to `PS256` is not just changing the `alg` string. Both use RSA, but the primitive, parameters, and library support can differ.

Switching RSA to ECDSA requires:

- Generating a new EC key pair on the exact curve for `ES256`, `ES384`, or `ES512`.
- Distributing a JWK with `kty` `EC`, `crv`, `x`, `y`.
- Verifying ECDSA signature encoding `R || S`.
- Confirming library support for the corresponding curve and signature size.
- Configuring a separate allowlist for the new algorithm.

During the transition period, the verifier may verify both old and new algorithms if the profile permits, but must keep key bindings separate. Never reuse a single key pair for two algorithms just to reduce the number of keys.

## 16. Key Rotation Procedure

Rotating signing keys typically requires an overlap period between the old and new public keys:

1. Generate a new key pair with the agreed algorithm.
2. Publish the new public key in JWKS with a new `kid`.
3. Wait for verifiers to fetch and cache the new public key.
4. Switch the issuer to sign with the new private key.
5. Keep the old public key long enough to verify unexpired old tokens, plus clock skew and distribution delay.
6. Confirm no valid tokens signed with the old key remain.
7. Remove the old public key from JWKS and retire the old private key per procedure.

If the old key is compromised, do not mechanically apply a normal overlap window. Follow incident response policy, revoke tokens, and perform emergency verifier updates according to the blast radius.

### How Should the Overlap Window Be Calculated?

~~~text
old_key_retention =
    maximum_old_token_lifetime
  + maximum_clock_skew
  + JWKS_cache_and_propagation_margin
~~~

This is a planning formula, not a default value. If refresh tokens or tokens stored longer than access tokens exist, calculate for those token types separately. Do not keep old public keys indefinitely once verification is no longer needed.

## 17. Common Interoperability Errors

| Error | Symptom | Mitigation |
| --- | --- | --- |
| Wrong `alg` for JWS/JWE | Token rejected or decrypted incorrectly | Identify the exact `alg` position and JOSE object type |
| Using `RS256` instead of `RSA-OAEP-256` | Confusing signing with CEK encryption | Select algorithm matching the intended operation |
| Using RSA public key as HMAC secret | Can lead to algorithm confusion | Separate key families and allowlists |
| HMAC secret byte mismatch from Base64/text handling | HMAC verification fails | Standardize decoding and byte sequences |
| Weak HMAC secret | Susceptible to offline brute-force if token leaks | Generate random secret with sufficient entropy |
| Undersized RSA key | Rejected by some libraries or fails policy | Use at least 2048-bit RSA per JWA |
| Incorrect `PS256` salt length | Signature fails verification | Pin SHA-256, MGF1-SHA-256, and 32-byte salt |
| ECDSA signature in DER instead of raw `R \|\| S` | Wrong signature length or verification fails | Convert according to JWS serialization |
| `ES256` used with `secp256k1` | Curve mismatch | Use exact `P-256` or a separately registered algorithm |
| Polymorphic `EdDSA` used in new systems | Negotiation/curve support differences | Evaluate RFC 9864 and specific `Ed25519`/`Ed448` support |
| Publishing private JWK or `oct` secret | Exposes signing/decryption capability | Publish only public keys |
| `kid` mismatch between token and JWKS | Key not found | Manage unique `kid`s, update JWKS before signing |
| JWKS cached too long | Tokens with new key rejected | Configure TTL, refresh, and rollover window |
| Same key material used for multiple algorithms | Increases confusion risk and violates key separation | One key per algorithm/purpose |
| Trying every algorithm when verification fails | Creates fallback and algorithm confusion | Select exact algorithm from profile allowlist |
| Reusing same token profile across all audiences | Cross-JWT confusion | Bind issuer, audience, `typ`, and profile |

## 18. Interoperability Test Suite Between Two Systems

Testing must be performed in both directions whenever both sides have issuing and verifying responsibilities:

| Test case | System A | System B | Expected outcome |
| --- | --- | --- | --- |
| JWS sign and verify | Signs token | Verifies token | B accepts valid token |
| Reverse sign and verify | Signs token | Verifies token | A/B agree if both are trusted issuers |
| Public JWK import | Exports JWK | Imports JWK | Same public key fingerprint |
| JWKS rollover | Publishes new key | Refreshes JWKS | B verifies token with new `kid` |
| RSA PKCS#1 v1.5 | `RS256` | `RS256` | Valid signature |
| RSA-PSS | `PS256` | `PS256` | Salt/MGF1/hash match JOSE |
| ECDSA P-256 | `ES256` | `ES256` | 64-byte signature, verifies successfully |
| ECDSA P-384/P-521 | `ES384`/`ES512` | Same algorithm | Exact signature length and verifies successfully |
| Ed25519/Ed448 | Specific algorithm | Same algorithm | Accepted only if both support the same identifier and key subtype |
| HMAC | `HS256` | `HS256` | Both sides use the exact same byte secret |
| Key mismatch | Token signed with key A | Verified with key B | Reject |
| Algorithm mismatch | `RS256` token | Only `ES256` allowed | Reject |
| Curve mismatch | `ES256` token with `P-384` key | Verify | Reject |
| Key operation mismatch | JWK has only `key_ops` `verify` | Attempt sign | Signing disallowed |
| Public/private separation | Public JWKS | Inspect contents | No private parameters or secrets |

### Mandatory Negative Tests

- Token using an `alg` outside the allowlist.
- Token with a nonexistent `kid`.
- JWKS containing two keys with duplicate `kid` where a unique key cannot be selected.
- JWK with `kty` or `crv` not matching `alg`.
- JWK `alg`, `use`, or `key_ops` conflicting with policy.
- Token signed with a private key different from the published public key.
- ECDSA signature using DER when the verifier requires raw JWS.
- RSA-PSS using the wrong salt length.
- `HS256` token sent to a verifier allowing only `RS256`.
- `RS256` token sent to a verifier allowing only `HS256`.
- JWE using an unsupported `enc` or wrong CEK size.
- `ECDH-ES` receiving an invalid curve or ephemeral public key.
- JWKS endpoint failure, uncached new key, or stale cache.

## 19. Using Standard Test Vectors and Behavioral Testing

Do not test solely with tokens created and verified by the same library. Doing so can hide serialization bugs because both sides share the same assumptions.

You should:

1. Use test vectors from the relevant RFCs for JWS, JWE, JWA, and JWK.
2. Sign a token with implementation A and verify it with implementation B.
3. Sign with B and verify with A if both are permitted to issue.
4. Compare public keys using JWK thumbprint or normalized fingerprint, not raw PEM strings.
5. Test boundary values such as leading zero bytes in an RSA modulus, R/S with leading zero bytes, and RSA-PSS salt length.
6. Test rollover under caching, clock skew, and multi-node conditions.
7. Retain immutable test vectors for regression testing after library upgrades.

A test vector should specify:

- JOSE object type: JWS, JWE, or nested JWT.
- `alg`, `enc`, `typ`, and relevant headers.
- JWK public key and key fingerprint.
- Key family, curve, key size, and encoding.
- Input signing input or ciphertext.
- Expected signature/tag.
- Accept/reject outcome.

Never put production private keys or shared secrets into test suites. Use dedicated test keys with no access to real data.

## 20. Pre-Integration Checklist Between Two Systems

- [ ] Both sides agree on token type: JWS, JWE, or nested JWT.
- [ ] Both sides agree on the position and meaning of `alg`/`enc`.
- [ ] An algorithm allowlist exists per issuer, audience, and token profile.
- [ ] Each key is bound to exactly one algorithm and purpose.
- [ ] `kty`, `crv`, key size, and key operations match the algorithm.
- [ ] Key exchange format is agreed: JWK/JWKS, PEM, DER, PKCS#8, or certificate.
- [ ] Public JWKS contains no private keys or symmetric secrets.
- [ ] HMAC secrets are generated with sufficient entropy and distributed via a secret manager.
- [ ] ECDSA uses exact JWS raw `R || S` signatures.
- [ ] RSA-PSS uses exact MGF1 hash and salt length.
- [ ] `Ed25519`/`Ed448` are agreed under current identifiers; a compatibility plan exists if legacy `EdDSA` remains.
- [ ] `kid`, JWKS cache, refresh, and key rollover have been tested.
- [ ] Issuer, audience, token type, and claims profile are verified independently of the algorithm.
- [ ] Positive tests, negative tests, and cross-implementation interoperability test vectors exist.
- [ ] A migration plan and retirement timeline exist for old algorithms/keys.

## 21. Integration and Migration Flow Diagram

~~~mermaid
flowchart TD
    A[Inventory issuers, verifiers, and token profiles] --> B[Select JOSE algorithm and key family]
    B --> C[Verify kty, crv, key size, and encoding]
    C --> D{Both sides support the same profile?}
    D -- No --> E[Choose compatibility option or upgrade]
    E --> B
    D -- Yes --> F[Generate new key and publish public JWK/JWKS]
    F --> G[Deploy verifiers and cache new key]
    G --> H[Run bidirectional test vectors]
    H --> I{All tests pass?}
    I -- No --> J[Analyze alg/key/encoding/parameter mismatch]
    J --> C
    I -- Yes --> K[Issuer switches to signing with new key]
    K --> L[Retain old key for bounded compatibility window]
    L --> M[Monitor kid, alg, and verification errors]
    M --> N[Old tokens expire or are revoked]
    N --> O[Retire old algorithm/key and complete migration]
~~~

## 22. Principles to Remember

1. JWS `alg` is the signature/MAC algorithm; JWE `alg` is the CEK management algorithm; JWE `enc` is the content encryption algorithm.
2. Select the algorithm together with the key family, curve, key size, and signature format.
3. `HS*` uses an `oct` shared secret; `RS*`/`PS*` use RSA; `ES*` uses EC `P-256`/`P-384`/`P-521`; `Ed25519`/`Ed448` use the corresponding `OKP`.
4. `X25519`/`X448` are for key agreement, not EdDSA signing keys.
5. RFC 9864 deprecated the polymorphic JOSE identifier `EdDSA`; for new deployments, evaluate the specific identifiers `Ed25519`/`Ed448` and peer support.
6. ECDSA JWS uses fixed-length raw `R || S`, not a DER `SEQUENCE`.
7. RSA-PSS must match the hash, MGF1, and salt length specified by JOSE.
8. JWK `use`, `key_ops`, `alg`, and `kid` must be consistent with the allowlist; metadata does not replace cryptographic checks.
9. Never publish private JWKs or symmetric secrets in a public JWKS.
10. A key should be used for only one algorithm and purpose; never reuse key material across migrations.
11. Never automatically try multiple algorithms or fall back when verification fails.
12. Migrations require a bounded compatibility window, interoperability test vectors, and a key retirement date.

### Standard References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signatures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure, `alg`, `enc`, and CEK.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK, JWKS, `kty`, `use`, `key_ops`, `alg`, and `kid`.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms and algorithm-to-key-type mappings.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): creating thumbprints to identify canonicalized public keys.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): `OKP`, `Ed25519`/`Ed448`, and `X25519`/`X448` in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, key binding, algorithm confusion, and deployment practices.
- [RFC 9864 — Fully-Specified Algorithms for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9864): fully-specified `Ed25519`/`Ed448` identifiers and deprecated status of polymorphic identifiers.
- [IANA JOSE Algorithms Registry](https://www.iana.org/assignments/jose): current status and implementation requirements of JOSE algorithms.

**Conclusion:** JWT interoperability depends on two systems agreeing simultaneously on the JOSE algorithm, key family, curve, cryptographic parameters, serialization format, and token contract. Build the matrix before integrating, bind each key to a single algorithm, test with independent test vectors, and migrate through a bounded compatibility window.
