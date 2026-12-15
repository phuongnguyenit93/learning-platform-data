# Restricting Allowed Encryption Algorithms and Interoperability

## 1. Why Is an Explicit Algorithm Policy Necessary?

JSON Web Encryption (JWE) supports many key management and content encryption algorithms. This flexibility enables systems using diverse key types and platforms to interoperate, yet also creates a critical requirement: **the recipient must actively restrict which algorithms are accepted**.

A JWE typically carries parameters:

- `alg`: key management algorithm, used to deliver, protect, or derive the CEK.
- `enc`: content encryption algorithm, using the CEK to encrypt and authenticate the payload.
- `kid`: key selection identifier/hint.
- Other parameters such as `epk`, `apu`, `apv`, `zip`, `cty`, or `crit` depending on the algorithm and format.

Header values originate from an external token. They describe how the token creator configured the JWE, yet **are not the recipient's trust policy**. If an application accepts any `alg` or `enc` value self-declared by a token, an attacker can force the system to process an unapproved algorithm, misuse a key type, or downgrade to a weaker configuration.

A secure policy must answer:

1. Which key management algorithms does the system allow?
2. Which content encryption algorithms does the system allow?
3. Which **`alg` + `enc` pairs** are permitted together?
4. Which key types, key sizes, and usage purposes are compatible with each algorithm?
5. Have both systems agreed on serialization, headers, key formats, and token validation rules?

This lesson belongs to the **JWE Encryption** section of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The principles apply to JWT/JOSE generally, independent of Java, Spring Security, or a specific framework.

## 2. The Allowlist Must Be Configured by the Application

### 2.1. Do not treat the token header as a source of authorization

Example token with a protected header:

```json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "recipient-key-2026"
}
```

The recipient may process the token only if the application policy allows:

- `RSA-OAEP-256` for the recipient context and key type in use.
- `A256GCM` for content.
- The `RSA-OAEP-256 + A256GCM` pair per the integration profile.
- The key corresponding to `kid` belongs to a trusted key store, with the right purpose and status.

Never operate in the style of "read `alg` from the token and automatically enable that algorithm." The header is strictly input to check against a preconfigured policy.

### 2.2. Allowlists should bind algorithm pairs

Configuring two separate lists is sometimes insufficient. Suppose the system allows these values:

- `alg`: `RSA-OAEP-256` and `ECDH-ES+A256KW`.
- `enc`: `A128GCM` and `A256GCM`.

If each field is checked independently, the system may inadvertently accept all four combinations, even though the integration contract only tested two. It is better to explicitly define **algorithm pair profiles**:

| Profile | `alg` | `enc` | Purpose |
| --- | --- | --- | --- |
| Profile A | `RSA-OAEP-256` | `A256GCM` | Encrypt CEK for recipient with an RSA public key |
| Profile B | `ECDH-ES+A256KW` | `A256GCM` | Derive KEK via ECDH then wrap CEK |
| Profile C | `A256KW` | `A128GCM` | Wrap CEK with 256-bit AES KEK, content uses 128-bit AES-GCM |
| Profile D | `dir` | `A256GCM` | Direct shared key as CEK within a narrow trust scope |

These are example profiles, not a mandatory list for all systems. Include only combinations that the parties genuinely support, have tested, and are approved by cryptographic policy.

### 2.3. Validate before decrypting

The recipient-side validation workflow should follow a controlled order:

1. Validate the JWE structure and serialization.
2. Parse the protected header and recipient header per JWE rules.
3. Determine the profile based on the known integration context and recipient.
4. Verify `alg` and `enc` belong to an allowed profile.
5. Verify key type, key size, curve, usage purpose, and key status.
6. Select the key from a trusted store; never fetch keys arbitrarily based on untrusted hints in the token.
7. Execute key management, tag authentication, and decryption via a JOSE library.
8. Validate JWT content, issuer, audience, expiration, and permissions; verify JWS signature if issuer origin authentication is required.

If any step fails, reject the token. Never automatically attempt weaker algorithms or switch to another key type to "try to decrypt."

## 3. Selecting Compatible Algorithms and Keys

`alg` and `enc` serve different roles, so their key requirements also differ.

### 3.1. Selected key management algorithms and key requirements

| `alg` | Key Material Type | Conditions to Check |
| --- | --- | --- |
| `RSA-OAEP-256` | Recipient's RSA key pair | Public key protects CEK; matching private key decrypts; RSA modulus meets policy (typically at least 2048 bits) |
| `A128KW` / `A192KW` / `A256KW` | Symmetric KEK | KEK has lengths 128/192/256 bits respectively |
| `A128GCMKW` / `A192GCMKW` / `A256GCMKW` | Symmetric KEK using AES-GCM to wrap CEK | Key length, wrap IV, and tag must conform to JWA |
| `ECDH-ES` | Recipient's ECDH key and sender's ephemeral key | Curve and KDF supported by both sides; produces CEK matching `enc` |
| `ECDH-ES+A256KW` | ECDH keys to derive KEK, then AES Key Wrap | Curve, KDF, KEK, and CEK must match the profile |
| `dir` | Symmetric key used directly as CEK | Key length must match `enc`; key holders must be strictly controlled |

For RSA, do not only check `kty = RSA`. Verify the key has sufficient size, trusted origin, active status, and right intended use. For ECDH, agree on the curve, supported EC/OKP key types, and KDF parameters.

### 3.2. Selected content encryption algorithms

| `enc` | CEK | IV | Tag |
| --- | ---: | ---: | ---: |
| `A128GCM` | 128 bits | 96 bits | 128 bits |
| `A192GCM` | 192 bits | 96 bits | 128 bits |
| `A256GCM` | 256 bits | 96 bits | 128 bits |
| `A128CBC-HS256` | 256 bits total | 128 bits | 128 bits |
| `A192CBC-HS384` | 384 bits total | 128 bits | 192 bits |
| `A256CBC-HS512` | 512 bits total | 128 bits | 256 bits |

With AES-GCM, the CEK length equals the AES key size. With AES-CBC-HMAC, the CEK is split into a MAC key half and an encryption key half per JWA. You cannot reuse a key solely because total byte counts happen to match.

### 3.3. JWK must match the algorithm and purpose

If a key is represented as a JSON Web Key (JWK), check the fields:

- `kty`: key type, e.g. `RSA`, `EC`, or `oct`.
- `crv`: curve for EC/OKP keys.
- `use`: general purpose, typically `enc` for encryption keys.
- `key_ops`: permitted operations, e.g. `encrypt`, `decrypt`, `wrapKey`, `unwrapKey`, or `deriveKey` depending on usage.
- `alg`: intended algorithm for the key if declared.
- `kid`: key identifier in the key store.

Not every JWK has to contain all of the fields above, but when present, their values must be consistent with the profile. For instance, a key designated solely for signatures must not be used as a JWE decryption key. Never ignore conflicts among `use`, `key_ops`, `alg`, and the actual algorithm simply because the cryptographic primitive can run.

Separating JWS signing keys and JWE decryption/CEK-management keys by purpose helps reduce the risk of key misuse across protocols.

## 4. Avoiding Weak Algorithms and Configuration Downgrades

### 4.1. Do not accept out-of-policy algorithms

Legacy algorithms may still appear for compatibility with older systems. Key points to note:

- `RSA1_5` is a legacy key encryption method with historical **oracle** risks; it should not be enabled for new designs.
- `RSA-OAEP` uses a different OAEP configuration from `RSA-OAEP-256`. The two names are not interchangeable: the `RSA-OAEP` variant in JWA uses SHA-1, whereas `RSA-OAEP-256` uses SHA-256.
- AES-CBC-HMAC remains a standard JWA combination, yet requires exact MAC verification and padding-oracle prevention. For new systems, AES-GCM is usually simpler when nonces are properly managed.
- `dir` does not mean "unencrypted"; it uses a shared key directly as the CEK. The main risks are the scope of key holders and nonce management if the key is long-lived.

Do not place an algorithm into an allowlist merely because a library supports it. Consider current standards, organizational policy, key management capability, and compatibility requirements.

### 4.2. Do not fall back when decryption fails

Suppose a system is expected to accept only `RSA-OAEP-256 + A256GCM`. If a token uses `RSA-OAEP` or `A128CBC-HS256`, the system must reject it per policy.

Never implement fallback chains like:

```text
Try RSA-OAEP-256 + A256GCM
If error -> try RSA-OAEP + A256GCM
If error -> try RSA1_5 + A128CBC-HS256
```

This fallback pattern blurs security boundaries, widens the attack surface, and can create differing oracles. If an algorithm transition is needed, execute it through a planned rollout and explicitly identified profiles.

### 4.3. Algorithms in the token must not override policy

Principles:

- Do not accept an `alg` or `enc` value merely because it appears in the protected header.
- Do not allow `kid` to select an algorithm outside the profile bound to the key.
- Do not treat a JWK or URL supplied by the token as a trusted key source without verification.
- Do not ignore mandatory parameters in `crit`. If an unsupported critical parameter is encountered, reject the token.
- Do not treat a token as a JWS merely because JWE decryption failed, or vice versa. Token type must be determined by the configured endpoint and profile.

## 5. Interoperability Across Libraries and Systems

Two systems claiming "JWE support" are not guaranteed to successfully exchange tokens. Interoperability requires agreeing on **the entire profile**, not just a single algorithm name.

### 5.1. Items that must be agreed upon

| Item | What Must Be Agreed Upon | Common Pitfall |
| --- | --- | --- |
| Serialization | Compact, Flattened JSON, or General JSON | One side only supports Compact, the other sends General JSON |
| `alg` | Exact algorithm name and CEK management method | Confusing `RSA-OAEP` with `RSA-OAEP-256` |
| `enc` | Content algorithm and CEK/IV/tag sizes | One side sends A256GCM, the other only enables A128GCM |
| Key type | RSA, EC, oct, and specific curve | Sending an EC key when profile requires RSA |
| Key size | RSA, AES, or CEK bit length | Wrong key size or fails policy minimum |
| Key identification | `kid`, key version, and key source | Both sides interpret `kid` under different namespaces |
| Header | Placement in protected, unprotected, and recipient headers | Putting `alg` or other parameters in the wrong region |
| ECDH parameters | `epk`, `apu`, `apv`, and KDF | Encoding mismatches or differences in constructing AlgorithmID |
| AAD | Protected header and additional AAD | Both sides construct different AAD strings |
| Base64url | Unpadded encoding and byte handling | Using standard Base64 with `+`, `/`, or padding |
| Plaintext | UTF-8, JSON, nested JWT, and content type | One side expects a nested JWT, the other sends plain JSON |
| Critical parameters | `crit` rules and extensions | Recipient ignores mandatory extensions |
| Error behavior | Reject token, no fallback | Differences cause systems to accidentally accept out-of-policy configs |

### 5.2. Algorithm name differences have cryptographic meaning

Examples:

- `RSA-OAEP` and `RSA-OAEP-256` use different hash configurations inside OAEP.
- `A256GCM` requires a 256-bit CEK, 96-bit IV, and 128-bit tag per JWA.
- `A128GCM` requires a 128-bit CEK; you cannot send a 256-bit CEK and expect the recipient to truncate it automatically.
- `ECDH-ES` directly derives the CEK, while `ECDH-ES+A256KW` derives a KEK to wrap a CEK. Both sides must agree on the exact variant and KDF parameters.
- For AES-CBC-HMAC, CEK split order, MAC input, tag length, and padding must conform to standard.

Do not merely compare algorithm names as strings in one spot while ignoring related key parameters or serialization details.

### 5.3. Base64url and JSON structure

JOSE uses Base64url per RFC 7515/7516 rules, typically without `=` padding characters. Base64url differs from standard Base64 in its character alphabet and padding handling.

Interoperability bugs include:

- Leaving padding characters where inappropriate.
- Using standard Base64 containing `+` or `/`.
- Converting JSON strings into encodings other than UTF-8.
- Altering key order or serialization formatting of the protected header after generating the tag.
- Parsing and re-serializing the header before authentication, causing AAD to differ from the original protected header string.

The recipient must authenticate over the exact Base64url-encoded string present in the JWE structure; never reconstruct AAD by parsing a JSON object and re-serializing it.

## 6. JWE Compact and JSON Serialization in Integration Contracts

### 6.1. Compact Serialization

Compact Serialization consists of exactly five parts, separated by dots:

```text
protected.encrypted_key.iv.ciphertext.tag
```

Characteristics:

- Compact, suitable for a single recipient.
- The protected header is the sole header region.
- The encrypted key may be empty for direct key management algorithms like `dir` or `ECDH-ES`.
- Does not represent multiple recipients within the same token.

### 6.2. Flattened JSON and General JSON

Flattened JSON represents a single recipient as a JSON object. General JSON uses a `recipients` array to represent multiple recipients.

In General JSON:

- `enc` applies to the shared encrypted content.
- Each recipient has its own key management information; `alg` may vary per recipient.
- Ciphertext, IV, and tag are shared.
- Which header fields reside in protected, shared unprotected, or recipient headers must obey RFC 7516 rules.

If one side supports only Compact, the other must not arbitrarily send General JSON just because its library supports it. Serialization must be agreed upon in the integration contract.

## 7. Building an Interoperability Profile

A profile is a concrete set of rules that two or more systems commit to following. Example:

```yaml
profile: partner-jwe-v1
serialization: compact
key_management_algorithm: RSA-OAEP-256
content_encryption_algorithm: A256GCM
recipient_key:
  type: RSA
  minimum_modulus_bits: 2048
  use: enc
plaintext:
  encoding: UTF-8
  format: nested-jwt
headers:
  protected:
    - alg
    - enc
    - kid
    - cty
  critical_parameters: []
key_source:
  configured_trust_store: partner-recipient-keys
validation:
  verify_jwe_authentication_tag: true
  verify_inner_jws_if_nested: true
  check_issuer_audience_expiry: true
failure:
  reject_unlisted_algorithm: true
  reject_unknown_critical_parameter: true
  no_algorithm_fallback: true
```

This is an illustrative internal profile example; it is not a standard RFC configuration schema. Both sides must agree on the meaning and implementation of each field.

### 7.1. A profile must clearly state

1. Which serialization is sent/received.
2. Permitted `alg` + `enc` pairs.
3. Key types, sizes, curves, and intended usage.
4. Key sources, verification methods, and `kid` mapping rules.
5. Mandatory protected headers, optional headers, and critical parameters.
6. Plaintext encoding, JSON, or nested JWT format.
7. Rules for verifying tags, nested signatures, and claims.
8. Maximum token size, timeouts, and processing limits.
9. Key rotation method, overlap window during rotation, and acceptance lifetime for old key versions.
10. Error codes and rejection behavior for invalid tokens.

## 8. Safe Algorithm Rollout and Migration

Algorithms may need to change due to policy, library capabilities, or key lifecycles. Do not switch abruptly without a compatibility phase.

A rollout plan typically includes:

1. **Inventory:** identify all issuers, recipients, libraries, key types, serializations, and algorithm pairs currently in use.
2. **Select target profile:** pick approved algorithms supported by all relevant parties.
3. **Add receive support:** deploy the new profile on the recipient side, enabling it only for the intended partner and authenticated keys.
4. **Interoperability testing:** run test vectors and bidirectional testing across actual libraries.
5. **Switch the issuer:** begin generating new JWEs under the new profile.
6. **Monitor:** measure success rates, algorithm errors, key selection errors, tag failures, and the ratio of tokens still using the old profile.
7. **Retire the old profile:** after the transition window, remove old algorithms from the allowlist and retire corresponding keys as planned.

During the transition window, two approved profiles may be permitted. However, profile selection must rely on partner/issuer configuration and rollout state, not "trying every algorithm sequentially until one works."

### Transition example

| Phase | Issuer | Recipient |
| --- | --- | --- |
| Initial | Sends Profile A | Accepts only Profile A |
| Preparation | Still sends A | Accepts approved A and B |
| Transition | Starts sending B to ready partners | Accepts B per partner config; continues A within grace period |
| Completion | Only sends B | Removes A from allowlist and retires old key versions |

Do not extend the old profile's acceptance window indefinitely. Every legacy profile must have a concrete retirement date and an accountable owner.

## 9. Interoperability Testing

Testing should not merely confirm "a token decrypts on the same library that created it." Independent cross-party testing is required.

### 9.1. Positive tests

- Token issued by library A and decrypted by library B.
- Tokens using each `alg` + `enc` pair in the profile.
- Testing Compact JWE, Flattened JSON, or General JSON per contract.
- Testing RSA/EC/oct JWKs and valid key versions.
- Testing ECDH with agreed curves and KDF parameters.
- Testing nested JWT if used by the profile.

### 9.2. Negative tests

| Test Case | Expected Result |
| --- | --- |
| `alg` not in allowlist | Rejected before executing algorithm |
| `enc` not in allowlist | Rejected |
| `alg` + `enc` pair not allowed by profile | Rejected |
| Incompatible key type or key size | Rejected |
| `kid` does not map to a trusted key | Rejected |
| Authentication tag modified | Rejected |
| Unknown critical parameter in `crit` | Rejected |
| Serialization unsupported by profile | Rejected |
| Expired or revoked key | Rejected per policy |
| JWE decrypts yet nested JWS has invalid signature | Rejected |
| Token using old profile after retirement date | Rejected |

### 9.3. Using test vectors and cross-library testing

Use test vectors from RFCs and JOSE library test suites. Sender and receiver should exchange known-answer samples to verify:

- Exact headers and exact AAD.
- Base64url and byte encoding.
- CEK, encrypted key, IV, ciphertext, and tag.
- ECDH, key wrapping, and multi-recipient cases.
- Error behavior when tag is wrong, key is wrong, or algorithm is disallowed.

Never put production keys or sensitive plaintext into public test vectors. Use test keys and synthetic data.

## 10. Conceptual Profile Check Example

The pseudocode below illustrates checking policy before decryption. Function names are not the API of a specific library.

```text
policy = {
    "partner-A": {
        "serialization": ["compact"],
        "allowedPairs": [
            ["RSA-OAEP-256", "A256GCM"]
        ],
        "trustedKeyIds": ["partner-A-recipient-v4"]
    }
}

function decryptForPartner(token, partnerId) {
    partnerPolicy = policy[partnerId]
    if partnerPolicy is missing:
        reject()

    jwe = parseJWE(token)

    if jwe.serialization not in partnerPolicy.serialization:
        reject()

    alg = jwe.protectedHeader.alg
    enc = jwe.protectedHeader.enc
    kid = jwe.protectedHeader.kid

    if [alg, enc] not in partnerPolicy.allowedPairs:
        reject()

    if kid not in partnerPolicy.trustedKeyIds:
        reject()

    key = trustedKeyStore.get(partnerId, kid)
    validateKeyTypeSizeUseAndStatus(key, alg)

    plaintext = JOSE.decryptAndAuthenticate(
        jwe,
        key,
        allowedAlgs = [alg],
        allowedEncs = [enc]
    )

    return validatePlaintextAndClaims(plaintext)
}
```

In real implementations, separately handle cases where `alg` sits inside a recipient header of JSON Serialization, validate the protected header, apply the profile to the right recipient, and use a JOSE library. Never parse Compact and General JSON assuming identical header locations.

## 11. Allowlist and Interoperability Checklist

- [ ] Allowlist is configured in the application or trusted profile, never taken from the token.
- [ ] Policy binds `alg` + `enc` pairs rather than checking separate lists alone.
- [ ] Key type, size, curve, `use`, `key_ops`, and intended purpose are checked.
- [ ] `kid` is used solely to select a key within a preconfigured trusted store.
- [ ] Weak or legacy algorithms are never enabled merely for compatibility without formal approval.
- [ ] No fallback to another algorithm when decryption fails.
- [ ] Serialization and header placement are agreed upon between parties.
- [ ] Base64url, UTF-8, AAD, IV, tag, and ECDH parameters are interoperability-tested.
- [ ] Unsupported critical parameters cause token rejection.
- [ ] Profile versioning, transition windows, and retirement schedules for old profiles exist.
- [ ] Known-answer test vectors and cross-testing across independent libraries exist.
- [ ] Negative tests exist for disallowed algorithms, wrong keys, invalid tags, and expired profiles.
- [ ] After decryption, claims and JWS signature (if origin authentication is needed) are still checked.

**Conclusion:** JWE interoperability is more than two libraries supporting the same algorithm. Parties must agree on a complete profile covering the `alg` + `enc` pair, key type and usage, serialization, headers, encoding, key sources, and validation rules. The recipient always enforces an application-controlled allowlist, rejects out-of-policy configurations, and never falls back to weaker algorithms. A clear profile paired with test vectors and controlled rollouts ensures secure and reliable JWE exchange.

### Standard References

- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
