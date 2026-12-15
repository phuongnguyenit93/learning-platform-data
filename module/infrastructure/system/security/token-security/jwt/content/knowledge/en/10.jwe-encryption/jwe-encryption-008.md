# Rejecting Weak or Out-of-Profile Encryption Mechanisms

## 1. Why Does JWE Need an Explicit Rejection Policy?

JSON Web Encryption (JWE) supports numerous key management and content encryption algorithms. Some algorithms are designed for modern systems; others exist primarily for compatibility with legacy implementations. The fact that an algorithm appears in a standard or is supported by a library **does not mean a system should enable it**.

The recipient must validate tokens against an approved security policy. That policy should define:

- Permitted key management algorithms `alg` and content encryption algorithms `enc`.
- Which algorithm pairs are accepted within each integration profile.
- Key type, length, curve, purpose, and key status.
- Mandatory parameters, resource limits, and supported serializations.
- Algorithms or configurations that are banned, allowed only temporarily, or retained solely for decrypting legacy data.

A JWE protected header may declare `alg` and `enc`, yet that is data provided by the token creator. The recipient must check against local policy and never let a token choose the security level the system will accept.

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content focuses on eliminating weak algorithms, outdated configurations, and unsuitable combinations in the JOSE standard generally, independent of Java or any framework.

## 2. Distinguishing Weak Algorithms, Weak Configurations, and Incompatible Configurations

Not every failure shares the same root cause:

| Issue Type | Example | Handling |
| --- | --- | --- |
| Deprecated algorithm or known risk | `RSA1_5` in JWE | Do not use for new designs; plan removal |
| Standard-defined algorithm disallowed by profile | Partner is only allowed `RSA-OAEP-256` yet sends `RSA-OAEP` | Reject per profile |
| Insufficient key strength | RSA modulus too short, wrong KEK length | Reject key before use |
| Wrong key purpose | Signing-only key used to decrypt JWE | Reject due to invalid key usage |
| Invalid or out-of-bounds parameter | PBES2 with excessively high `p2c`, header with unsupported critical parameter | Reject cleanly |
| Valid algorithm yet insecure implementation | AES-GCM reusing nonce with same CEK | Fix nonce design and key lifecycle |
| Interoperability mismatch | Parties differ on serialization, key type, or AAD construction | Align profile and cross-test |

Distinguish **insecure** from **not permitted under a specific contract**. For example, `A128GCM` remains a standard JWE algorithm and can satisfy security requirements; an organization may choose to allow only `A256GCM` per internal policy. In that case `A128GCM` is rejected because the profile disallows it, not because AES-128 is inherently broken.

## 3. Algorithms and Configurations Requiring Special Caution

### 3.1. RSA1_5: legacy key management algorithm

`RSA1_5` uses RSAES-PKCS1-v1_5 to encrypt the CEK. This mechanism has a history of exploitation via **padding oracle** attacks: an attacker submits many modified ciphertexts and observes responses to gather information about the decryption process.

Risk increases when a system:

- Externally distinguishes padding errors, key errors, tag errors, or decryption states.
- Exhibits different responses or processing times across error types.
- Allows sending large numbers of arbitrary ciphertexts to the decryption endpoint.
- Reuses the same RSA key across multiple protocols or contexts.

RFC 7518 marks `RSA1_5` as deprecated and instructs implementations not to use it unless newer algorithms cannot be used. For new designs, choose a modern, policy-approved key management method, typically `RSA-OAEP-256` if the architecture uses RSA.

**Do not enable `RSA1_5` merely to keep a legacy partner working.** If compatibility in a legacy system is unavoidable, require a governed exception, scope it to specific partners, and set a concrete sunset date; never allow it as a global default.

### 3.2. RSA-OAEP and RSA-OAEP-256 are not the same

JWA defines distinct variants:

- `RSA-OAEP` uses OAEP with SHA-1 per the RFC 7518 profile.
- `RSA-OAEP-256` uses OAEP with SHA-256.

Do not substitute these two names for each other during integration. SHA-1 inside OAEP is not the same as using SHA-1 for digital signatures, yet it remains the older option. For new systems, generally prefer `RSA-OAEP-256` when supported by both sides.

Upgrading is more than changing the `alg` string. Sender and receiver must re-align their profile, verify library support, test with realistic keys in staging environments, and plan key version transitions.

### 3.3. AES-CBC-HMAC is not automatically a weak algorithm

The algorithms `A128CBC-HS256`, `A192CBC-HS384`, and `A256CBC-HS512` are standard content encryption combinations defined by JWA. They combine AES-CBC with HMAC to deliver encryption and authentication.

Risks typically stem from flawed implementations:

- Decrypting CBC before verifying the MAC.
- Revealing padding errors differently from authentication failures.
- Manually truncating tags or changing the CEK split order.
- Using insecure MAC comparison functions.
- Implementing custom algorithms instead of using a vetted JOSE library.

There is no need to declare all CBC-HMAC JWEs weak. However, if a new profile can use AES-GCM and both sides support it well, AES-GCM is usually simpler to implement safely. For systems still using CBC-HMAC, verify the JWA-compliant authentication flow and padding-oracle protections.

### 3.4. PBES2 and offline password-guessing risk

The `PBES2` algorithm family uses a password to derive a KEK, then wraps the CEK with that KEK. Parameters such as `p2s` (salt input) and `p2c` (iteration count) directly affect key derivation cost.

Human-chosen passwords typically have low entropy. If an attacker obtains the JWE, they can perform offline password guessing depending on the configuration and token contents. Therefore:

- Only use PBES2 when the integration model genuinely requires password-based protection.
- Use high-entropy passwords unique to the proper scope.
- Validate the salt and constrain `p2c` per profile.
- Enforce an **upper bound** on the iteration count to prevent tokens from forcing excessive computation and causing DoS.
- Do not use a low `p2c` value merely for speed.
- Do not let an unvalidated header freely dictate computational cost without policy checks.

If random keys managed by KMS/HSM or a more suitable key distribution mechanism can be used, consider that approach instead.

### 3.5. Compression in JWE

JWE has a `zip` parameter indicating the content was compressed prior to encryption; RFC 7518 defines the value `DEF` for DEFLATE. However, compressing data that contains secrets alongside attacker-controllable data can create an information leakage channel via ciphertext size or response length.

RFC 8725 recommends avoiding compressing input before encrypting a JWT. For tokens containing sensitive claims, the safe default is **not using `zip`** unless a specific risk analysis and mitigations have been established.

The recipient should also bound decompressed data size, compression ratio, and processing resources to guard against abnormal or oversized compressed payloads.

## 4. Standard Algorithms Can Still Be Unsuitable for a Profile

An algorithm defined by an RFC does not automatically suit every system. Policy, key capabilities, and operational model must also be evaluated.

### 4.1. Examples of choices requiring restriction

| Configuration | Assessment | Handling |
| --- | --- | --- |
| `RSA1_5` | Legacy, known oracle risk | Exclude from new profiles; controlled exception only if immediate replacement is impossible |
| `RSA-OAEP` | Standard JWA yet uses SHA-1 in OAEP | Keep only if profile/partner requires; prefer SHA-256 variant for new designs |
| `RSA-OAEP-256` | RSA-OAEP option using SHA-256 | Check RSA size, key source, and intended usage |
| `A128GCM` | Standard AEAD, 128-bit AES key | Suitable if policy permits and nonces are properly managed |
| `A256GCM` | Standard AEAD, 256-bit AES key | Common choice; must still ensure nonce uniqueness |
| AES-CBC-HMAC | Standard JWA yet requires exact combination workflow | Use only with vetted libraries and proper MAC handling |
| `dir` | Direct shared key as CEK | Use only when sharing scope and nonces are controlled |
| PBES2 | May fit password-based integration | Constrain password strength, salt, `p2c`, and resources |
| `zip = DEF` | Can create length side-channel when compressing secrets | Disable by default for sensitive JWT payloads |

### 4.2. Do not confuse key length with overall security

A larger number does not automatically make the entire system more secure. For example:

- AES-256 does not compensate for reusing a GCM nonce.
- Long RSA keys do not compensate for a leaked private key or an unauthenticated public key.
- Long HMAC tags do not compensate for an application accepting plaintext before checking the tag.
- Strong KEKs do not help if CEKs or plaintexts are written to logs.
- Modern algorithms do not fix missing issuer, audience, expiration, or permission checks.

Choose key sizes per standards, policy, and data retention lifecycles. Avoid inventing custom key sizes based merely on "bigger is better."

## 5. Checking Key Strength and Key Usage

The algorithm must match the supplied key.

### 5.1. Checking key type and size

Example checks:

- RSA: modulus sufficiently large per current policy; many profiles currently require a minimum of 2048 bits, though exact requirements depend on organizational standards and data protection lifetimes.
- AES Key Wrap: KEK must have the exact length required by the algorithm.
- AES-GCM: CEK must be 128, 192, or 256 bits matching `enc`.
- AES-CBC-HMAC: CEK must have the total length and MAC/ENC split required by JWA.
- ECDH: curve and key type must be within the set supported by the profile; private keys must be valid and protected.
- Direct encryption: the key used as CEK must have the exact length and controlled sharing scope.

Do not fix a wrong-sized key by truncating, appending bytes, or arbitrarily converting formats.

### 5.2. Checking intended usage

If the key is represented as a JWK, check its attributes when present:

| Attribute | Meaning | What to Verify |
| --- | --- | --- |
| `kty` | Key type | Matches the key management algorithm |
| `use` | General purpose | Do not use a signature-only key to decrypt |
| `key_ops` | Allowed operations | Matches encrypt/decrypt/wrap/unwrap/derive as appropriate |
| `alg` | Algorithm bound to key | Does not conflict with profile and policy |
| `kid` | Key identifier | Maps to a trusted keystore; does not by itself prove origin |
| `crv` | Curve of EC/OKP key | Within supported and approved curve list |

Separate JWS signing keys, JWE decryption keys, KEKs, and CEKs by purpose. Never reuse a single key across multiple protocols simply because the key format permits it.

## 6. Preventing Algorithm Confusion and Downgrades

### 6.1. Do not trust headers before checking against policy

The protected header will be authenticated during JWE authenticated decryption, yet prior to successful authentication, header contents remain untrusted input. The recipient must validate syntax and check algorithms against policy before invoking cryptographic operations.

Principles:

- The allowlist is configured by the application, never derived from submitted token values.
- Bind `alg` + `enc` pairs and the issuer/recipient context.
- Tie key type and key usage to the approved profile.
- Do not allow `kid` to select an algorithm outside the key's policy.
- Reject unsupported critical parameters.
- Do not automatically switch between JWE and JWS upon processing failure.

### 6.2. Do not fall back to weaker algorithms

Suppose the system only allows `RSA-OAEP-256 + A256GCM`. When receiving a token using `RSA1_5` or `RSA-OAEP`, it must reject per profile.

Never implement logic like:

```text
try RSA-OAEP-256 + A256GCM
if failed:
    try RSA-OAEP + A256GCM
if failed:
    try RSA1_5 + A128CBC-HS256
```

This fallback can turn the endpoint into an oracle, blur policy, and allow attackers to force the system down to legacy configurations. If legacy profiles must be supported during a transition window, the profile must be predetermined per partner and deadline, not by trying multiple algorithms at decryption time.

### 6.3. Error responses must not leak decryption details

Externally, return a generic error when a JWE is invalid. Do not disclose differences between:

- Invalid RSA padding.
- Key not found.
- Failed to decrypt encrypted key.
- Invalid tag.
- Invalid CBC padding.
- Unsupported algorithm.

Differences in response body or processing time can create oracles. Internal logs may record sanitized error codes for operations, yet must never record keys, CEKs, plaintexts, or sensitive tokens.

## 7. Workflow for Rejecting Non-Compliant JWEs

The recipient should enforce a consistent workflow:

```mermaid
flowchart TD
    A[Receive JWE] --> B[Validate structure and serialization]
    B -->|Invalid| X[Reject]
    B --> C[Read protected / recipient headers]
    C --> D[Check against profile and allowlist]
    D -->|Out of policy| X
    D --> E[Verify key type, size, and purpose]
    E -->|Incompatible| X
    E --> F[Select key from trust store]
    F -->|Untrusted or revoked| X
    F --> G[Manage CEK and authenticated decryption]
    G -->|Tag or decryption error| X
    G --> H[Validate plaintext and claims]
    H -->|Wrong issuer, audience, expiry, or permissions| X
    H --> I[Accept per policy]
```

Syntax, profile, and key metadata checks should occur before expensive cryptographic operations. After decryption, content and claims must still be checked. Passing one layer does not mean the token is fully accepted.

## 8. Migrating Off Legacy Algorithms or Profiles

Removing weak algorithms from a live system requires planning to avoid breaking partners.

### 8.1. Inventory

Record:

- Issuers and recipients exchanging JWEs.
- Actual `alg`, `enc`, serializations, and headers in use.
- Key types, sizes, sources, and key versions.
- Volume of tokens still issued or accepted per profile.
- Libraries and library versions in use.

Never store sensitive tokens or plaintext in inventory reports. Record sanitized metadata such as profile name, algorithms, timestamps, and status.

### 8.2. Define the target profile

Select a new algorithm combination aligned with:

- Current cryptographic policy.
- Sender and recipient support capabilities.
- Key type, key size, and KMS/HSM support.
- Compatibility requirements and data protection lifetimes.
- Testing and monitoring capabilities.

For example, a new profile might use `RSA-OAEP-256 + A256GCM`, yet that is merely one example. Do not copy this profile if ECDH or symmetric KEKs fit the system better.

### 8.3. Phased migration

1. Deploy support for **receiving** the new profile on the recipient side.
2. Run interoperability tests and rejection test cases.
3. Update issuers to produce new JWEs using the target profile.
4. Retain the legacy profile only for approved partners within a transition deadline.
5. Monitor token ratios by profile and decryption errors.
6. Stop issuing under the legacy profile.
7. Once legacy tokens no longer require processing, remove the legacy profile from the allowlist and retire corresponding key versions per policy.

Never keep exceptions open-ended. Every exception needs an accountable owner, partner scope, compensating controls, and an expiration date.

### 8.4. An old token cannot be "upgraded" by editing its header

Changing `alg` or `enc` in the protected header does not turn an old JWE into a secure new JWE. The header participates in the AAD and authentication tag; altering it causes authentication to fail. To change algorithms, decrypt under the permitted old profile, validate the content's validity, and issue a new JWE under the target profile. If the plaintext is a nested JWS, verify the JWS signature per policy before re-encrypting.

## 9. Testing Rejected Algorithms

Security testing must prove that the system properly rejects bad tokens, not merely that valid tokens decrypt.

| Test Case | Expected Result |
| --- | --- |
| `alg` is `RSA1_5` | Reject if disallowed by profile |
| `alg` is `RSA-OAEP` in a SHA-256-only profile | Reject |
| `enc` not in allowlist | Reject |
| `alg` + `enc` pair not approved | Reject |
| RSA modulus below policy minimum | Reject |
| JWK has conflicting `use` or `key_ops` | Reject |
| `kid` absent from trust store | Reject |
| Key revoked or expired | Reject per policy |
| PBES2 `p2c` exceeds limit | Reject before running KDF |
| `zip` appears in a profile banning compression | Reject |
| Unsupported critical parameter | Reject |
| Authentication tag modified | Reject |
| Token only decryptable via legacy fallback | Reject |
| Nested JWS has invalid signature | Reject |
| Invalid issuer, audience, or expiration | Reject |

Test across multiple independent JOSE libraries and use known test vectors. Never use production keys or sensitive data in test suites.

## 10. Example JWE Policy

This is an illustrative configuration for an integration profile; it is not a standard JOSE schema:

```yaml
profile: partner-jwe-v2
serialization:
  accepted:
    - compact
key_management:
  allowed_algorithms:
    - RSA-OAEP-256
content_encryption:
  allowed_algorithms:
    - A256GCM
allowed_pairs:
  - alg: RSA-OAEP-256
    enc: A256GCM
recipient_key:
  type: RSA
  minimum_modulus_bits: 2048
  allowed_use: enc
compression:
  allowed: false
critical_parameters:
  reject_unknown: true
key_source:
  trust_store: configured-recipient-keys
failure:
  reject_unlisted_algorithms: true
  no_algorithm_fallback: true
  generic_external_error: true
migration:
  legacy_profiles:
    - id: partner-jwe-v1
      allowed_until: "2027-03-31"
      exception_owner: security-team
```

A production policy needs versioning and exception expiration mechanisms. The example date above is illustrative, not a universal transition timeline recommendation.

## 11. Checklist for Rejecting Weak Algorithms and Unsuitable Configurations

- [ ] `alg`, `enc`, and algorithm pair allowlists are controlled by the application.
- [ ] `RSA1_5` is disabled for new profiles.
- [ ] `RSA-OAEP` and `RSA-OAEP-256` are clearly distinguished; never silently substituted.
- [ ] AES-GCM has proper CEK lengths and nonce uniqueness.
- [ ] CBC-HMAC is used only when authentication is implemented per JWA with padding-oracle prevention.
- [ ] PBES2 enforces clear password, salt, and `p2c` limits.
- [ ] Compression `zip` is disabled for JWTs unless backed by specific risk analysis and approval.
- [ ] Key type, size, curve, and intended purpose are verified.
- [ ] No automatic fallback to weaker algorithms.
- [ ] External errors do not disclose decryption or padding details.
- [ ] Migration profiles, time-bound exceptions, and legacy algorithm sunset schedules exist.
- [ ] Negative tests cover invalid algorithms, keys, tags, compression, and critical parameters.
- [ ] After JWE decryption, JWS signatures (if origin authentication is required) and claims are still verified.

**Conclusion:** A secure JWE system must actively reject outdated algorithms, weak keys, and out-of-profile configurations. `RSA1_5` should be excluded from new designs; `RSA-OAEP` must be distinguished from its SHA-256 variant; CBC-HMAC and PBES2 require constrained deployment; compression requires careful consideration due to leakage risks. Never fall back when decryption fails. Algorithm transitions must follow versioned profiles, interoperability testing, and explicit deprecation deadlines.

### Standard References

- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 8017 — PKCS #1: RSA Cryptography Specifications Version 2.2](https://www.rfc-editor.org/rfc/rfc8017)
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
