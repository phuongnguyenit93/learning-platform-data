# Verifying Algorithms, Representations, and Profiles Supported by a Library

## 1. Why Evaluate Support Capabilities Before Integration?

A library that advertises JWT support will not necessarily meet every system requirement. JWT is a claims format; cryptographic operations and representations are defined in the JOSE ecosystem, while OAuth 2.0 and OpenID Connect (OIDC) add profiles specifying the contexts in which tokens are used and what must be validated.

A library might:

- Parse and create JWT Compact tokens without supporting JSON Serialization.
- Verify JWS with RSA without supporting ECDSA or EdDSA.
- Support JWE algorithms without supporting multiple recipients.
- Read JWKs without fetching and refreshing JWKS safely.
- Verify signatures without checking issuer, audience, expiration, or access token profile rules.
- Create DPoP proof JWTs without fully implementing proof verification at the resource server.
- Include a feature in a newer version while the deployed version lacks it or has a bug.

Therefore, do not choose a library solely based on product name, the number of listed algorithms, or a simple decode/verify example. Identify your actual profiles and protocol flows, build a capability matrix, check documentation for the exact version, and then verify with test vectors and interoperability testing.

This lesson belongs to the **Library Integration** chapter of the **Security - JSON Web Token (JWT)** (`SECURITY_TOKEN_SECURITY_JWT`) module. The content applies to JWT/JOSE libraries in any language or platform, independent of Java or Spring Security.

## 2. Distinguishing Standard Layers Required from a Library

JWT, JOSE, OAuth, and OIDC should not be treated as interchangeable names.

| Layer | Scope | Example Standards |
| --- | --- | --- |
| JWT | Claims format represented via JWS, JWE, or nested structures | RFC 7519 |
| JWS | Digital signature or MAC protecting content | RFC 7515 |
| JWE | Authenticated content encryption | RFC 7516 |
| JWK / JWKS | JSON representation of a key or key set | RFC 7517 |
| JWA | Algorithm names, parameters, and key usage rules | RFC 7518 |
| JOSE extensions | Representation or proof extensions | RFC 7797, RFC 8037 |
| OAuth token profile | Rules for using JWT as an access token or assertion | RFC 9068, RFC 7523 |
| OpenID Connect | Rules for issuing and verifying ID Tokens | OpenID Connect Core |
| DPoP | Proof of possession bound to an OAuth request | RFC 9449 |

A library may fully support JWS Compact without knowing what `typ` and claims a JWT access token under RFC 9068 must carry. Likewise, a library may create signed JWTs without automatically implementing OIDC checks such as `nonce`, `azp`, or `at_hash` when required.

Evaluate separately:

1. **JOSE primitives:** signing, MAC, key management, and content encryption algorithms.
2. **Serialization:** Compact, Flattened JSON, General JSON, and any extensions used.
3. **Key management:** JWK/JWKS, import/export, key selection, rotation, and HSM/KMS.
4. **JWT claims:** parsing, type handling, time checks, and claim validation.
5. **Protocol profile:** OAuth access token, OIDC ID Token, client assertion, DPoP, or other profiles.
6. **Operational behavior:** resource limits, error handling, logging, version updates, and interoperability.

## 3. Verifying JWS Algorithm Support

JWS uses the `alg` parameter to indicate the signature or MAC algorithm. Algorithm names must be mapped accurately to key types and issuer policy.

### 3.1. Common Algorithm Families

| Family | Common JOSE Names | Key Type | Points to Verify |
| --- | --- | --- | --- |
| HMAC | HS256, HS384, HS512 | Symmetric secret | Secret length and entropy; every party holding the secret can sign |
| RSA PKCS#1 v1.5 | RS256, RS384, RS512 | RSA private/public key | Key size, compatibility, and current policy |
| RSA-PSS | PS256, PS384, PS512 | RSA private/public key | Salt length, hash, and PSS parameters per JWA |
| ECDSA | ES256, ES384, ES512 | EC key on the corresponding curve | Curve and JOSE signature format |
| Edwards-curve | EdDSA | OKP, typically Ed25519 or Ed448 | Curve support, crypto library, and JWK format |

There is no need to enable all algorithms. Select the smallest allowlist that satisfies the issuer, client, resource server, and interoperability requirements.

### 3.2. HMAC: Simple but Widens the Trust Boundary

With HMAC, the same secret is used to sign and verify. Any service that holds the secret to verify can also forge valid tokens.

When evaluating the library and architecture, check:

- Is the secret randomly generated with sufficient entropy?
- Does the secret length meet the algorithm's requirements?
- Is the secret hardcoded, committed to source, or distributed to too many services?
- Is retrieving the secret from KMS/HSM or a secret manager supported?
- Can the secret be rotated with transition windows across key versions?

Never use user passwords or predictable strings as HMAC keys. Do not pick HS256 merely for API simplicity when multiple resource servers only need to verify and should not hold signing authority.

### 3.3. RSA and RSA-PSS

With RSA, the issuer signs with the private key; resource servers verify with the public key. This is usually the right model when many services need to verify tokens while only one issuer is permitted to mint them.

Verify:

- Whether the library properly supports both RS256 and PS256 per policy or only certain variants.
- Minimum RSA key size and accepted key formats.
- RSA-PSS uses the exact hash and salt length required by JWA.
- Whether the private key can be used via HSM/KMS without exporting it.
- Whether key metadata such as `kty`, `use`, `key_ops`, and `alg` are validated appropriately.

Do not assume that because a library supports RSA signing, it also supports RSA-PSS. These are distinct algorithms even though they use the same RSA key type.

### 3.4. ECDSA and JOSE Signature Format

A common interoperability bug is confusing ASN.1 DER ECDSA signatures with the JWS format.

In JWS, an ECDSA signature is represented as the concatenation of two fixed-length integers `R || S` per JOSE rules. Many low-level crypto APIs return DER-encoded signatures instead. The JWT library must convert properly between the two formats.

When testing ES256, ES384, and ES512, verify:

- Curves correspond to P-256, P-384, or P-521.
- JOSE signature lengths match the curve.
- DER-to-JOSE and JOSE-to-DER conversions are accurate for both signing and verification.
- `R` and `S` values are padded to the exact fixed length.
- Interoperability test vectors against other implementations pass.

Having a valid EC key pair does not mean any signature emitted by any ECDSA API can be placed directly into a JWS.

### 3.5. EdDSA

EdDSA in JOSE is defined for standard-supported Edwards curves, including Ed25519 and Ed448. Check the exact curves supported by the library, runtime, and key store.

Do not see "EdDSA" listed in a library and assume every EdDSA variant works. Check:

- JWK has `kty` as `OKP` and the appropriate `crv` value.
- Supported public/private key formats.
- Signing and verification behavior across deployment environments.
- Behavior when key metadata mismatches the algorithm.

### 3.6. Algorithms Not to Enable Just Because the Library Supports Them

Some libraries still support `none` or legacy options for compatibility. Being present in source code does not mean an algorithm is suitable for production.

- Reject `alg: none` in standard authentication flows.
- Never fall back automatically to a weaker algorithm when verification fails.
- Avoid algorithms with known advisories or outside current policy.
- Never let the token choose an algorithm outside the allowlist.
- Never reuse the same key material arbitrarily across multiple purposes or algorithms.

## 4. Verifying JWE Algorithm Support

JWE separates the key management algorithm (`alg`) from the content encryption algorithm (`enc`). These are two independent choices and must be evaluated separately.

### 4.1. Key Management Algorithms (`alg`)

| Family | Examples | Role | What to Check |
| --- | --- | --- | --- |
| Direct | `dir` | Use a pre-shared CEK directly | CEK management and symmetric key distribution |
| RSA-OAEP | `RSA-OAEP`, `RSA-OAEP-256` | Encrypt the CEK using the recipient's public key | Hash/MGF parameters and key size |
| AES Key Wrap | `A128KW`, `A192KW`, `A256KW` | Wrap the CEK using a symmetric KEK | KEK length and rotation process |
| ECDH-ES | `ECDH-ES` and Key Wrap combinations | Key agreement via ECDH | Curve, ephemeral public key, and Concat KDF |
| PBES2 | `PBES2-HS256+A128KW` and variants | Derive a KEK from a password | Salt, iteration count, and weak password risk |

If encrypting for a single recipient, the profile can specify a single key management algorithm. If multiple recipients are needed, verify JWE JSON General Serialization support and how the library handles the shared CEK.

Specifically:

- Reject algorithms outside the allowlist.
- Never use weak passwords as a JWE key source.
- Avoid `RSA1_5` in new profiles; follow current security guidance to prevent padding oracle risks.
- For ECDH-ES, verify curve, `epk`, `apu`, `apv`, and KDF per specification.
- Never allow untrusted headers to trigger key retrieval from arbitrary URLs.

### 4.2. Content Encryption Algorithms (`enc`)

| Family | Examples | Characteristics | Points to Verify |
| --- | --- | --- | --- |
| AES-GCM | `A128GCM`, `A192GCM`, `A256GCM` | AEAD providing confidentiality and integrity | Nonce/IV, tag length, authentication before returning plaintext |
| AES-CBC-HMAC | `A128CBC-HS256`, `A192CBC-HS384`, `A256CBC-HS512` | Combines CBC encryption and MAC | MAC verified in the proper order before using plaintext |

AES-GCM is generally preferred for new profiles when supported by all parties. CBC-HMAC variants may be needed for interoperability or legacy systems; verify how the library performs MAC verification and error handling.

Distinguish clearly:

- `alg` protects or establishes the CEK.
- `enc` encrypts the plaintext using the CEK.
- The authentication tag authenticates the ciphertext and AAD per algorithm.
- JWE decryption success does not by itself prove the issuer's identity.

Never select `alg` or `enc` solely from the token. The verifier must enforce an allowlist and policy by issuer, recipient, endpoint, or profile.

### 4.3. Compression and Extension Parameters

If the library supports `zip`, determine:

- Whether compression is genuinely needed.
- Whether only profile-permitted compression algorithms are accepted.
- Whether decompressed size and processing time are bounded.
- Whether compressing secrets alongside attacker-controlled data is avoided to mitigate side channels.
- Whether integrity protection requirements for the `zip` header are followed.

Do not enable compression just to shrink tokens. For large payloads, reconsider the claims design and data transmission approach.

## 5. Verifying Serialization Support

JOSE defines multiple representations. A library that supports Compact does not automatically support all forms of JSON Serialization.

### 5.1. JWS Compact Serialization

JWS Compact has three parts:

```text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
```

This suits most standard JWT access tokens and is easy to carry in HTTP headers. Verify that the library:

- Produces and parses exactly three segments.
- Handles unpadded Base64url per specification.
- Verifies the exact signing input.
- Rejects malformed segments or oversized tokens.
- Never treats the decoded payload as trusted prior to verification.

### 5.2. JWS JSON Serialization

JWS JSON Serialization has two forms:

- **Flattened:** single signature with a compact JSON structure.
- **General:** can hold multiple signature entries.

Some systems require multiple signatures or exchanging JOSE objects as JSON. If a library only supports Compact, it will not cover these use cases.

When testing, verify how the library handles:

- `protected`, `unprotected`, `header`, `signature`.
- Multiple signatures and processing order.
- Unprotected headers.
- Detached or unencoded payloads if used by the profile.
- Critical header parameters.

Never use an unprotected header as the basis for validating algorithms, issuers, or permissions.

### 5.3. JWE Compact Serialization

JWE Compact has five parts:

```text
BASE64URL(protected-header)
.
BASE64URL(encrypted-key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication-tag)
```

Verify that the library properly supports both key management and content encryption. Having a `decrypt` function is insufficient if the library ignores or fails to verify the authentication tag before returning plaintext.

### 5.4. JWE JSON Serialization

JWE JSON Serialization has:

- **Flattened:** a single recipient.
- **General:** one or more recipient entries.

General JSON Serialization enables multiple recipients to receive the same plaintext via a CEK protected separately for each recipient. If your use case requires multiple recipients, check:

- Are creating and parsing General JSON supported?
- Is the number of recipients bounded?
- Are the correct recipient key and encrypted key verified?
- Are `protected`, shared `unprotected`, and per-recipient headers handled properly?
- Is invalid or inconsistent metadata rejected?

If the system only uses a single recipient, prefer Compact or Flattened per profile to reduce complexity.

## 6. Checking JOSE Extensions and Special Cases

### 6.1. Critical Header Parameters (`crit`)

The `crit` header indicates extension parameters that the recipient must understand and process. If a library encounters an unsupported critical parameter, the token must be rejected.

Verify:

- Does the library enforce `crit` or merely parse the header?
- Does it reject unsupported critical parameters?
- Does it let the application safely register handlers?
- Does it prevent an extension from altering semantics that the verifier does not understand?

Never ignore `crit` for compatibility.

### 6.2. Unencoded Payload (`b64: false`)

RFC 7797 allows JWS to carry a non-Base64url-encoded payload in specific scenarios. This is not the default for standard JWT Compact and requires special handling with `crit`.

If the system does not need this feature, reject it. If needed, verify that the library properly implements signing input, character restrictions, and detached payload handling.

### 6.3. Detached Payload

Some JWS tokens do not carry the payload directly inside the token; the recipient obtains the payload through another channel. This requires a clear contract covering:

- Payload source and request binding.
- Exact encoding and byte representation.
- How the signature is verified over the externally supplied payload.
- Preventing payload substitution or cross-request payload confusion.

Do not treat a valid signature over a detached payload as proof that the payload came from the right resource unless the application validates the binding.

## 7. Checking JWK, JWKS, and Key Management

### 7.1. Reading and Writing JWKs

JWK represents keys in JSON. Verify that the library supports the key types required by the profile:

| Key Type | Common Purpose | Metadata to Check |
| --- | --- | --- |
| `oct` | Symmetric/HMAC secret or certain symmetric keys | `k`, `alg`, `use`, `key_ops` |
| `RSA` | RSA signing, verification, or key management | `n`, `e`, private parameters if needed, `alg`, `use` |
| `EC` | ECDSA or ECDH on supported curves | `crv`, `x`, `y`, `d` if private key |
| `OKP` | EdDSA or supported OKP curves | `crv`, `x`, `d` if private key |

JWK/JWKS is a JSON key representation, whereas PEM, DER, PKCS#8, PKCS#1, SubjectPublicKeyInfo, and X.509 certificates are other key/certificate encodings. Check whether the library can import the exact formats provided by your system, distinguishes private keys from public keys, and can use keys from external providers. JWK support does not automatically imply full PEM/DER support, and PEM support does not mean the library understands JWKS.

Never export private keys into a public JWK. When serializing a JWKS for verifiers, emit only the required public parameters.

### 7.2. Key Metadata and Algorithms Must Be Consistent

Common fields to inspect:

- `kty`: key type.
- `crv`: curve for EC/OKP.
- `use`: purpose such as `sig` or `enc`.
- `key_ops`: permitted operations.
- `alg`: associated algorithm if specified.
- `kid`: key identifier.

Never select a key by `kid` alone. The verifier must validate key type, algorithm, purpose, and issuer. `kid` is not a secret and is not proof of a trusted key.

### 7.3. JWKS Retrieval and Rotation

If the library can fetch JWKS remotely, check:

- The JWKS URI comes from trusted configuration or verified metadata.
- Never use `jku`/`x5u` from an untrusted token to fetch arbitrary URLs.
- Timeouts, TLS validation, caching, and refresh limits are in place.
- Missing `kid` values are handled without causing a request storm.
- Rotation with key overlap is supported: the issuer signs with the new key while verifiers still need to verify tokens signed with the old key.
- Revoked or compromised keys are handled per policy.

Never refresh JWKS unconditionally every time an unknown `kid` is seen. The library or integration layer needs negative caching, single-flight coalescing, and appropriate rate limiting.

### 7.4. HSM, KMS, and Non-Exportable Keys

A library might only support key material in memory or files. Production systems may require:

- HSM or cloud KMS.
- PKCS#11 or equivalent provider.
- Remote signing APIs.
- Non-exportable private keys.
- Per-workload or per-issuer signing permissions.

Check whether the library provides an abstraction for external signers/verifiers. If not, an adapter may be needed, ensuring it neither exposes private keys nor alters the signing input.

## 8. Verifying JWT and Protocol Profile Support

This step is frequently overlooked. JWS/JWE support does not imply full protocol profile support.

### 8.1. JWT Access Token Profile — RFC 9068

If the system uses JWT as an OAuth access token under RFC 9068, check whether the library or integration layer can:

- Verify signature and algorithm per issuer configuration.
- Check issuer and audience.
- Check expiration and profile-required claims.
- Handle token type properly, typically `typ` set to `at+jwt` per profile.
- Check profile-required claims including `iss`, `exp`, `aud`, `sub`, `client_id`, `iat`, and `jti`.
- Distinguish access tokens from ID Tokens or other JWT assertions.
- Check scopes and authorization per resource server policy.

A library may only support generic JWTs. In that case, the application must implement an RFC 9068 validator or use a dedicated component.

### 8.2. OpenID Connect ID Token

ID Tokens have specific rules in OIDC Core. Beyond verifying the signature, the client must check flow- and request-specific conditions, such as:

- `iss` matches the configured issuer.
- `aud` contains the appropriate client ID.
- `azp` is checked when required by OIDC rules.
- `exp` and `iat` are valid per policy.
- `nonce` matches the value sent by the client when the request included a nonce.
- `at_hash` or `c_hash` is verified when required by the flow and response.
- `sub` is handled per issuer and subject identifier rules.

A generic `verifyJwt` API has no knowledge of the original OIDC request or client ID. Therefore, never assume a generic JWT library fully validates an ID Token on its own.

### 8.3. JWT Assertions and Client Authentication — RFC 7523

OAuth can use JWTs as authorization grants or client authentication assertions. These two uses have different requirements and must be configured for the proper endpoints.

Check claims and conditions such as:

- `iss` and `sub` per assertion type.
- `aud` points to the right authorization server/token endpoint per profile.
- `exp` is short-lived.
- `jti` can be used to detect assertion reuse per policy.
- Signature is verified using the registered client/issuer key.

Never use a regular access token as a client assertion unless the authorization server explicitly specifies so.

### 8.4. DPoP Proof — RFC 9449

DPoP uses a JWT as proof bound to an HTTP request. Simply supporting JWT signing is not enough to claim DPoP support.

Verify full support for:

- Creating proofs with `typ` set to `dpop+jwt`.
- Embedding the appropriate public JWK in the protected header.
- Generating `jti`, `htm`, `htu`, `iat`, and `ath` accurately for the context.
- Handling server-provided `nonce` when required.
- Verifying proof signature, HTTP method, URI, access token hash, and token binding.
- Preventing proof replay per policy.
- Distinguishing proof errors from access token errors.

If the library only provides JOSE primitives, DPoP protocol validation must still be implemented at the application layer or via a dedicated OAuth library.

### 8.5. Building a Practical Profile Matrix

| Profile | Required Primitives | Specific Validation Required |
| --- | --- | --- |
| Generic JWS JWT | JWS signing/verify | Issuer, audience, expiration, application token type |
| Generic JWE JWT | JWE encrypt/decrypt | Recipient, key policy, and claims after decryption |
| RFC 9068 OAuth JWT Access Token | JWS signing/verify | RFC 9068, issuer, audience, typ, required claims, and scopes |
| OIDC ID Token | JWS verify, optionally JWE per config | OIDC Core, nonce, audience, azp, hash claims when applicable |
| JWT Client Assertion | JWS verify/sign | RFC 7523, issuer/subject/audience/expiry/replay |
| DPoP Proof | JWS signing/verify, JWK | RFC 9449, method/URI/ath/nonce/replay |
| Nested JWT | JWS and JWE | Processing order, cty, inner profile, and nesting depth limits |

## 9. Reading Library Documentation Properly

When evaluating a library, consult documentation matching the exact version and module/package being deployed.

Sources to check:

1. API documentation and reference for the specific version.
2. Supported algorithm list and runtime/provider conditions.
3. Key import/export and JWKS guides.
4. Serialization and JOSE extension guides.
5. Security notes, advisories, and changelogs.
6. Project test suites or test vectors.
7. Interoperability guides with your issuer, identity provider, or target system.

Do not rely on:

- An old blog post.
- An example that only decodes a token.
- An algorithm table with no version stated.
- Commercial edition features when the project uses the free edition.
- An API named `verify` without reading exactly what it checks.
- A README stating "JWT support" without detailing JWE, JWK, serialization, or profiles.

### 9.1. Checking Versions and Dependencies

A feature may only exist starting from a specific version. Record:

- Exact library version.
- Underlying cryptographic dependency version.
- Supported runtime/OS/provider.
- Whether extra modules must be installed separately.
- License and distribution terms.
- Security update schedule and upgrade path.
- CVEs or advisories applicable to the version in use.

Do not upgrade production solely because a new version claims algorithm support; verify compatibility and security regressions first.

## 10. Library Evaluation Matrix

Create a matrix based on actual use cases instead of writing a single line saying "JWT supported."

Example template:

| Category | Feature to Check | Mandatory? | Library Result | Evidence |
| --- | --- | --- | --- | --- |
| JWS | ES256 signing/verify | Per issuer | Not evaluated | API docs + test vector |
| JWS | PS256 signing/verify | Per issuer | Not evaluated | PSS parameter test |
| JWS | EdDSA | Per issuer | Not evaluated | Curve/format test |
| JWE | RSA-OAEP-256 | Per recipient | Not evaluated | Round-trip + interop |
| JWE | A256GCM | Per profile | Not evaluated | Tamper/tag test |
| Serialization | JWS Compact | Per profile | Not evaluated | RFC test vector |
| Serialization | JWS JSON General | If used | Not evaluated | Multi-signature test |
| Serialization | JWE JSON General | If used | Not evaluated | Multi-recipient test |
| Keys | JWK/JWKS + rotation | Per architecture | Not evaluated | Unknown/rotated kid test |
| Profiles | RFC 9068 / OIDC / DPoP | Per protocol | Not evaluated | Profile conformance tests |
| Operations | HSM/KMS, timeouts, limits | Per environment | Not evaluated | Integration/load tests |

Populate results using explicit statuses:

- **Supported:** official API exists and tests confirm it.
- **Supported with constraints:** supported with algorithm, key type, serialization, or runtime limitations.
- **Requires application code:** library provides primitives; the application must implement profile validation.
- **Not supported:** missing required capability.
- **Not verified:** insufficient trustworthy evidence yet.

Never mark **Supported** merely because the library can parse a sample token.

## 11. Interoperability and Negative Case Testing

### 11.1. Round-Trip Tests Are Not Enough

Round-trip tests typically work as follows:

1. Use the library to create a JWT.
2. Use the same library to verify or decrypt it.
3. Check that the claims match the original.

This test is useful but can miss bugs because the signer and verifier share the same flawed implementation. For example, both may use an incorrect ECDSA format or omit the same parameter.

Standard test vectors and cross-testing between at least two independent implementations must be added whenever interoperability is required.

### 11.2. Standard Test Vectors

Use test vectors from RFCs or official test suites to verify:

- JWS signing input and signature.
- JWE CEK, encrypted key, IV, ciphertext, and tag.
- JWK parsing and key metadata.
- Base64url and JSON serialization.
- Error cases that must be rejected.

Do not treat self-crafted examples as standard test vectors.

### 11.3. Mandatory Negative Tests

| Scenario | Expected Result |
| --- | --- |
| Modified payload keeping old signature | Verification fails |
| Signature created by an untrusted key | Rejected |
| `alg` outside allowlist or `none` | Rejected |
| Key type mismatches algorithm | Rejected |
| Non-existent `kid` | Cleanly rejected, no arbitrary URL fetching |
| DER ECDSA passed directly where JOSE raw signature is expected | Rejected or converted properly per API |
| Modified JWE authentication tag | Decryption fails, no plaintext returned |
| Wrong JWE recipient key | Decryption fails |
| Unsupported critical header | Rejected |
| Invalid JSON Serialization structure | Rejected |
| Duplicate claim names | Deterministic handling, preferring rejection per profile |
| Token with wrong `iss`, `aud`, `exp`, or `nbf` | Claims validation rejects |
| ID Token missing or wrong `nonce` when required | OIDC validation rejects |
| DPoP proof with wrong `htm`, `htu`, or `ath` | DPoP validation rejects |
| Token exceeds permitted size/depth | Rejected before consuming excessive resources |

### 11.4. Testing Key Rotation

Test these phases:

1. Verifier accepts tokens signed by the current key.
2. Issuer publishes the new key and begins signing with it.
3. Verifier accepts both tokens signed by the new key and still-valid old tokens.
4. Old key is removed once the valid token window expires per policy.
5. Unknown `kid` does not cause continuous JWKS refreshes.
6. Compromised key is handled per revocation procedure.

## 12. Example Library Selection Process

A workflow applicable to any language or platform:

```text
1. Identify protocol profiles:
   - JWT access token, OIDC ID Token, JWE, DPoP, or assertion?

2. Identify cryptographic requirements:
   - JWS alg, JWE alg/enc, key types, and curves?

3. Identify serialization:
   - Compact, Flattened JSON, General JSON, detached payload?

4. Identify key integration:
   - JWK/JWKS, rotation, KMS/HSM, non-exportable keys?

5. Read documentation for exact version:
   - API, defaults, limitations, security advisories?

6. Fill capability matrix:
   - Supported, constrained, application code, unsupported, unverified.

7. Run test vectors and negative tests:
   - Test both primitives and profiles.

8. Run interoperability/load tests:
   - Cross-library, key rotation, malformed input, and resource limits.

9. Lock down production policy:
   - Algorithm allowlist, issuer/audience, key source, and error handling.

10. Document evidence and upgrade plan:
   - Version, dependencies, test results, and owner.
```

Never deploy a library to production solely because happy-path tests pass. Key trust, profile validation, negative cases, and update paths must also be verified.

## 13. Questions to Answer Before Approving a Library

- Which exact JWS/JWE features and serializations does the library support?
- Does it support the exact algorithms required by issuers and recipients?
- Are key type, curve, key size, and metadata validated?
- Are JWK/JWKS and safe rotation supported?
- Can HSM/KMS or non-exportable private keys be used?
- Are `crit`, `b64`, detached payload, and nested JWT handled if required by the profile?
- Which claims does the verify API check, and which must the application check itself?
- Does it support RFC 9068, OIDC Core, RFC 7523, or RFC 9449 at the protocol level, or only JOSE primitives?
- Are size, depth, recipient count, signature count, and processing time bounded?
- Is there evidence of standard test vectors, negative tests, and interoperability?
- Is the version in use still maintained with a security update path?
- Can unnecessary algorithms or serializations be disabled to narrow the attack surface?

## 14. JWT/JOSE Library Integration Checklist

- [ ] Specific use cases and protocol profiles identified.
- [ ] Allowlist of JWS algorithms and key types established.
- [ ] JWE key management `alg` and content encryption `enc` evaluated separately.
- [ ] Curves, key sizes, signature formats, and algorithm parameters verified.
- [ ] Required Compact, Flattened JSON, and General JSON Serializations identified.
- [ ] `crit`, `b64`, detached payload, and nested JWT evaluated if applicable.
- [ ] JWK/JWKS key metadata, trust source, and rotation verified.
- [ ] Keys are never fetched from URLs supplied by untrusted tokens.
- [ ] KMS/HSM or external signer support verified if required by architecture.
- [ ] Distinguished JOSE primitive support from RFC 9068, OIDC, RFC 7523, and DPoP profile validation.
- [ ] Documentation, changelogs, and security advisories read for the exact version.
- [ ] RFC test vectors and cross-implementation tests executed.
- [ ] Negative tests cover signatures, tags, keys, claims, headers, and malformed serializations.
- [ ] Key rotation and non-existent `kid` handling tested.
- [ ] Resource limits, timeouts, logging, and error handling verified.
- [ ] Capability matrix and evidence recorded for every mandatory feature.
- [ ] Upgrade plan in place for the library and cryptographic dependencies.

**Conclusion:** Evaluating a JWT library must be grounded in the algorithms, key types, serializations, key management, and protocol profiles your system actually requires. JWS/JWE primitive support does not mean the library implements full OAuth or OIDC validation. Consult version-specific documentation, build a capability matrix, verify using RFC test vectors, negative tests, and interoperability tests, and enable only the minimal allowlist in production.

### Standard References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797)
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
