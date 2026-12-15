# Disallowed Algorithms, Wrong Key Types, and Invalid Signatures

## 1. Testing Objective

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, signature verification is only secure when the verifier controls both the algorithm and the key used. A JWT may be syntactically well-formed yet must still be rejected if:

- The header requests an algorithm outside the allowlist.
- The algorithm is incompatible with the key type or key parameters.
- The key does not belong to the configured issuer or trust domain.
- The signature/MAC is invalid, modified, or not created by the corresponding key.
- The token uses a JOSE structure or mode not supported by the profile.

This lesson focuses on designing security tests for three condition groups: **disallowed algorithms, wrong key types, and invalid signatures**. The goal is to prove that the verifier fails closed safely, does not silently downgrade algorithms, does not pick the wrong key, and does not accept a token merely because its structure is valid.

Examples primarily use JWS-signed JWTs. For JWE or Nested JWT formats, also test key management algorithms, content encryption algorithms, authentication tags, and inner signatures according to the respective profile.

## 2. Conditions That Must Hold Before Accepting a JWT

A verifier should rely on a policy configured independently of the token. At minimum, it must bind:

1. Permitted issuer.
2. Supported token type and format.
3. Algorithm permitted for the issuer, token type, and intended usage.
4. Trusted key source bound to the issuer.
5. Key type and key parameters compatible with the algorithm.
6. Key having an appropriate verification purpose.
7. Signature/MAC verified successfully over the exact JWS Signing Input.
8. Claims such as `iss`, `aud`, `exp`, `nbf`, and required claims satisfying the profile.

The JWT header is sender-supplied data. The `alg` field may be read to see which algorithm the token declares, but it must never independently dictate which algorithm the verifier uses. The verifier must check it against a configured allowlist.

```mermaid
flowchart TD
    A["Receive JWT"] --> B["Bounded parse"]
    B --> C["Load policy from trust configuration"]
    C --> D{"Is alg in allowlist?"}
    D -->|No| X["Reject"]
    D -->|Yes| E["Select key from trusted source"]
    E --> F{"kty and key params compatible?"}
    F -->|No| X
    F -->|Yes| G["Verify signature/MAC"]
    G --> H{"Signature valid?"}
    H -->|No| X
    H -->|Yes| I["Validate issuer, audience, lifetime, and claims"]
    I --> J{"Profile valid?"}
    J -->|No| X
    J -->|Yes| K["Accept per authorization policy"]
```

Never let a valid signature bypass issuer, audience, or expiration checks. The signature is only one condition in the overall verification pipeline.

## 3. Algorithm Allowlist

An **algorithm allowlist** is the list of algorithms a verifier accepts in a specific context. The allowlist should be configured per issuer, token type, and usage; avoid a single broad list shared across all sources.

Example policy logic:

```yaml
issuerPolicies:
  - issuer: https://issuer.example
    tokenType: access
    allowedJwsAlgorithms:
      - RS256
    allowedKeyTypes:
      - RSA
    minimumRsaModulusBits: 2048
```

This is an illustrative configuration. Actual algorithms must align with issuer capabilities, verifier support, protocol standards, and organizational cryptographic policies.

### 3.1. The Allowlist Must Be Independent of the JWT Header

An unsafe design is:

```text
algorithm = token.header.alg
verify(token, key, algorithm)
```

This pseudocode lets the token choose the algorithm. A safe verifier needs:

```text
policy = trustedIssuerPolicy(expectedIssuer)
require token.header.alg in policy.allowedAlgorithms
require selectedKey is eligible under policy and algorithm
verify(token, selectedKey, policy-approved algorithm)
```

JOSE libraries should be configured with an explicit allowlist or a verification API whose algorithm parameter is controlled by the application. Never rely on library defaults without confirming they match the profile.

### 3.2. No Automatic Fallback

If a signature fails verification with the configured algorithm, the verifier must never cycle through other algorithms or key types until one succeeds.

For example, never:

- Try RS256, fail, and automatically switch to HS256.
- Try an RSA key and then try the same bytes as an HMAC secret.
- When `alg` is disallowed, pick another algorithm based on the available key type.
- When a key is incompatible, skip the `kty` check to proceed.

Fallbacks blur policy boundaries and can reopen classes of algorithm confusion attacks.

## 4. Algorithm Families and Corresponding Key Types

The following table describes common JWS groups. This is general compatibility guidance; the profile must specify exact accepted algorithms, parameters, and key lengths.

| Algorithm Group | Example `alg` | Compatible Key Type | Critical Checks |
| --- | --- | --- | --- |
| RSA signature | RS256, RS384, RS512 | JWK `kty: RSA` | Sufficient modulus, valid public exponent, verify with public key only |
| RSA-PSS signature | PS256, PS384, PS512 | JWK `kty: RSA` | Exact hash, MGF1, and salt length per JOSE |
| ECDSA signature | ES256, ES384, ES512 | JWK `kty: EC` | Curve must match algorithm, valid EC point |
| EdDSA | EdDSA | JWK `kty: OKP` with profile-supported curve | Exact curve/algorithm and public key format |
| HMAC signature | HS256, HS384, HS512 | JWK `kty: oct` or securely managed symmetric secret | Sufficient secret entropy/length, never use public key bytes as secret |

Common constraints:

- RS256 and PS256 use RSA with minimum modulus size per profile; RFC 7518 requires at least 2048 bits for the corresponding RSA algorithms.
- ES256 requires curve P-256; ES384 requires P-384; ES512 requires P-521.
- EdDSA requires the exact key type and curve supported by the library/profile, such as Ed25519 or Ed448 as configured.
- HS256 requires a secret with at least 256 bits of entropy/key length per algorithm requirements; HS384/HS512 require corresponding sizes.
- Do not treat `kty` as sufficient: also validate curve, modulus, exponent, key operations, and policy.

Do not accept a key merely because the library can parse it. Parseability does not prove the key is suitable or permitted for use.

## 5. JWK Metadata and Key Selection Conditions

When keys come from a JWKS, the verifier must check relevant attributes:

| JWK Parameter | Testing Significance |
| --- | --- |
| `kty` | Key type must be compatible with the algorithm |
| `kid` | Key identifier; if required by profile, must match exactly |
| `alg` | If present, must be compatible with policy-permitted algorithms |
| `use` | If present, must allow signature usage, typically `sig` |
| `key_ops` | If present, must allow the `verify` operation |
| `crv` | For EC/OKP, curve must be in the allowed list |
| `n`, `e` | For RSA, modulus and exponent must be valid and meet requirements |
| `x`, `y` | For EC, coordinates must form a valid point on the specified curve |
| `d` | Private key material; must never appear in public JWKS used for verification |

`alg`, `use`, and `key_ops` are optional attributes in a JWK. If present, they must align with policy. If absent, the verifier must still enforce policy independently; never assume a key is valid for every algorithm.

### 5.1. Selecting Exactly One Key

If the profile uses `kid`, the verifier looks up the key in the JWKS belonging to the trusted issuer. Results must be checked:

- Key not found: reject or refresh JWKS from the configured source per policy.
- Exactly one eligible key found: may proceed to verification.
- Multiple keys match and cannot be distinguished per profile: reject the ambiguous case.
- Key has matching `kid` but wrong `kty`, `alg`, `use`, `key_ops`, or curve: reject that key.

Never select a key solely because `kid` matches. `kid` is an identifier, not proof of key type, purpose, or signing authority.

### 5.2. Never Mix Keys Across Issuers

Caches and key selection must be namespaced by issuer/trust domain. Two issuers might reuse the same `kid` string; never allow issuer A's key to verify issuer B's token.

If a signature verifies successfully under another issuer's key while `iss` in the token declares the current issuer, the token must still be rejected because the issuer-key relationship is invalid.

## 6. Algorithm Confusion Cases to Test

Algorithm confusion occurs when a verifier interprets the algorithm declared by a token differently from policy, or uses the same key material in an improper role.

### 6.1. `none` or Unsecured JWT

In JWS, `alg: none` indicates an unsecured JWS without a signature. Standard access-token authentication profiles must reject this token.

Tests must confirm:

- `alg: none` is rejected.
- Tokens without a signature segment are not accepted as signed tokens.
- The verifier does not drop into unsecured mode on missing keys or JWKS fetch errors.
- Only a dedicated profile explicitly designed for data not needing cryptographic authentication can consider unsecured JWTs; never reuse it for access tokens.

### 6.2. RSA and HMAC Confusion

A classic vulnerability occurs when a verifier expecting an RSA public key to verify RS256 allows a token to request HS256 and uses the public key bytes as an HMAC secret.

Since attackers can know the public key, they can forge valid HMACs if the verifier has this flaw.

Tests must prove:

- When issuer policy allows only RS256, HS256 tokens are rejected before verification.
- An RSA public key is never converted into an HMAC secret.
- RSA key types are never accepted for HS256.
- HMAC secrets are never used as RSA/EC/OKP public keys.
- No fallback exists between symmetric and asymmetric algorithms.

### 6.3. Disallowed Algorithms in the Same Family

If policy permits only RS256, tokens using RS384 or PS256 must still be rejected even if the library and key support them. Likewise, permitting ES256 does not automatically permit ES384 or EdDSA.

An allowlist is an exact list, not a prefix match or broad algorithm family check.

### 6.4. Header Parameters That Alter Verification

Also test headers:

- `crit` containing extensions unsupported by the verifier: reject.
- `b64` or detached payload modes unsupported by the profile: reject.
- Duplicate header names or ambiguous JSON structures: handle per strict parser/profile; prevent components from differing.
- Untrusted `jwk`, `jku`, `x5u`, or `x5c` per profile: never use as alternate key sources.

The verifier must reject unknown critical parameters rather than silently ignoring them.

## 7. Testing Wrong Key Types

The objective is to prove the verifier only selects keys of the right type, right parameters, and right purpose.

### 7.1. Wrong `kty`

With an RS256/RSA policy, test supplying:

- JWK `kty: EC`.
- JWK `kty: OKP`.
- JWK `kty: oct`.
- JWK missing `kty`.
- JWK with an unsupported `kty`.

Expected result: no key is selected and the token is rejected. Never attempt to coerce keys across types.

### 7.2. Wrong Curve

With ES256, test these cases:

- EC key using P-384 or P-521.
- EC key using a curve outside the profile.
- `crv` mismatching coordinate size/format.
- Invalid EC point coordinates or points not on the curve.

Expected result: reject the key before signature verification. Never infer the curve solely from byte lengths or `kid`.

### 7.3. Non-Compliant RSA Keys

Test:

- Modulus smaller than minimum key size.
- Malformed modulus or exponent.
- Public key missing required components.
- Private key material `d` appearing in public JWKS.
- RSA key marked `use: enc` or `key_ops` disallowing `verify`.

Expected result: reject the key. Never lower the minimum key size when encountering an unverifiable token.

### 7.4. Wrong Key Operation or Purpose

If the JWK contains `use` or `key_ops`:

- `use: enc` must not be used for signature verification.
- `key_ops: ["encrypt"]` must not be used for verify.
- `key_ops` not containing `verify` must be rejected.
- If `use` and `key_ops` conflict, reject the key.

If these optional fields are absent, verifier policy must still determine whether the key is permitted for verify.

### 7.5. Wrong Secret Type for HMAC

With HS256/HS384/HS512, test:

- Secret too short or low entropy.
- Empty secret.
- Public key PEM/DER used as secret.
- JWK `kty` not equal to `oct`.
- Secret exposed in logs or test fixtures reused in production.

Expected result: reject non-compliant key configurations; never accept a token with a weak secret merely because the MAC matches.

## 8. Testing Invalid Signatures

Invalid signatures must result in consistent rejection. The test suite should first build a valid token, then alter exactly one component to confirm cryptographic checks detect tampering.

### 8.1. Modifying the Payload

1. Create a valid JWS with a test key.
2. Keep the protected header and signature unchanged.
3. Modify one byte in the payload or a claim.
4. Send the modified token to the verifier.

Expected result: signature invalid and token rejected.

### 8.2. Modifying the Protected Header

Change `alg`, `kid`, or a protected header parameter after signing while keeping the old signature. Because the protected header is part of the JWS Signing Input, the signature must fail or the token must be rejected early due to header policy violation.

Never check only the payload while ignoring the protected header.

### 8.3. Modifying the Signature

Test:

- Flipping one bit in the signature.
- Removing part of the signature.
- Empty signature.
- Invalid Base64url encoding.
- Signature length wrong for the algorithm.
- Signature created with a different private key.

Expected result: reject; no fallback to other algorithms or keys outside configured key selection rules.

### 8.4. Using a Different Key with the Same Algorithm

Create two key pairs of the same type and algorithm:

- Token is signed with private key A.
- Verifier has only public key B.

Expected result: signature fails. This proves the verifier checks not just `alg` and `kty`, but also verifies the exact key material.

### 8.5. Verifying the Exact JWS Signing Input

For Compact JWS, the signing input is:

```text
BASE64URL(UTF8(protected header))
    + "."
    + BASE64URL(payload)
```

The verifier must verify the exact bytes from the received serialization. Never decode JSON and re-serialize with different field order, normalize whitespace, or alter encoding prior to verification.

Use vetted JOSE libraries to handle serialization, base64url, and signature algorithms. Never roll your own cryptographic algorithms or Compact JWS parser for production.

## 9. Testing HMAC and MAC Comparison

For HMAC, the verifier must use the right secret, right algorithm, and safe MAC comparison.

Required tests:

- Valid MAC with right secret is accepted if all other policies pass.
- MAC off by one bit is rejected.
- MAC generated with a different secret is rejected.
- Secret failing length/entropy requirements is rejected during configuration or key loading.
- Token declaring HS256 when policy allows only HS384 is rejected.
- Bytes of an asymmetric public key are never used as an HMAC secret.

MAC comparison should use a constant-time primitive provided by the crypto library. Never write standard string comparison loops that short-circuit at the first differing byte.

## 10. Testing Signatures and Issuer Binding

A valid signature under a public key is insufficient to conclude the token belongs to the issuer being processed.

Create tests:

1. Issuer A has key set A; token A signed with private key A and `iss=A`: valid if other claims pass.
2. Token declaring `iss=A` yet signed with issuer B's private key B: reject.
3. Token with colliding `kid` between issuers A and B: use only the key set belonging to the selected issuer.
4. Token validly signed by key A but `aud` does not include the current verifier: reject at claims validation.
5. Token validly signed but `typ` or token profile is wrong: reject per profile.
6. JWKS contains a key with matching `kid` but wrong type or purpose: do not select that key.

These tests separate signature errors from trust/claim errors for accurate failure reporting.

## 11. Testing JWE and Nested JWT

If the module/profile supports JWE, do not conflate encryption algorithms with JWS signature algorithms.

In JWE:

- `alg` specifies the algorithm for managing or establishing the CEK.
- `enc` specifies the content encryption algorithm.
- Verifiers/decrypters must maintain separate allowlists for `alg` and `enc`.
- Key types and parameters must be compatible with each algorithm.
- The Authentication Tag must be valid; modifying ciphertext, protected header, or tag must be rejected.

For Nested JWTs with outer JWE and inner JWS, both layers must be checked in the order required by the profile. Successful JWE decryption does not itself prove the issuer signed the claims; the inner JWS signature still requires verification if the profile demands signed origin proof.

Minimum tests:

- JWE `alg` outside allowlist: reject.
- JWE `enc` outside allowlist: reject.
- Wrong key type for key management: reject.
- Modified ciphertext or authentication tag: reject.
- Nested JWS using disallowed algorithm: reject even if outer JWE decrypts.
- Nested JWS invalid signature: reject after decryption.

## 12. Negative Test Matrix

This table can serve as the mandatory verifier test suite:

| ID | Input/Modification | Expected Result | Check Layer |
| --- | --- | --- | --- |
| ALG-01 | `alg` not in allowlist | Reject | Algorithm policy |
| ALG-02 | `alg: none` | Reject | Unsecured token policy |
| ALG-03 | RS256 policy but token declares HS256 | Reject | Algorithm confusion |
| ALG-04 | RS256 policy but token declares PS256 | Reject if PS256 is not allowlisted | Exact allowlist |
| ALG-05 | `alg` missing or wrong type | Reject | Header validation |
| ALG-06 | Unsupported `crit` parameter | Reject | JOSE critical headers |
| KEY-01 | RSA algorithm with `kty: EC` | Reject | Key type |
| KEY-02 | RSA algorithm with `kty: oct` | Reject | Key type |
| KEY-03 | ES256 with curve other than P-256 | Reject | Curve compatibility |
| KEY-04 | RSA modulus below policy minimum | Reject | Key strength |
| KEY-05 | JWK contains disallowed private key material | Reject snapshot/key | Key material exposure |
| KEY-06 | `use: enc` for verify | Reject | Key purpose |
| KEY-07 | `key_ops` missing `verify` | Reject | Key operation |
| KEY-08 | JWK `alg` conflicts with token/policy | Reject key | JWK metadata |
| KEY-09 | Missing key or multiple ambiguous keys | Reject | Key selection |
| KEY-10 | `kid` belongs to another issuer | Reject | Issuer namespace |
| SIG-01 | Payload modified after signing | Reject | Signature integrity |
| SIG-02 | Protected header modified after signing | Reject | Signature integrity |
| SIG-03 | Bit flipped in signature | Reject | Signature verification |
| SIG-04 | Truncated/empty signature | Reject | Serialization/signature |
| SIG-05 | Token signed with different private key | Reject | Key correspondence |
| SIG-06 | Wrong HMAC secret | Reject | MAC verification |
| SIG-07 | Issuer A yet signed with key B | Reject | Issuer-key binding |
| SIG-08 | MAC/signature wrong length or encoding | Reject | Signature format |
| JWE-01 | JWE `alg` outside allowlist | Reject | Key management policy |
| JWE-02 | JWE `enc` outside allowlist | Reject | Content encryption policy |
| JWE-03 | Authentication Tag modified | Reject | AEAD integrity |
| FLOW-01 | JWKS fetch fails, no trusted cache | Reject | Fail-closed verification |
| FLOW-02 | Invalid signature triggers algorithm fallback | Must not fall back | No downgrade |

## 13. Positive Test Matrix

Negative tests are only meaningful when the verifier still accepts valid tokens. Corresponding positive tests are required:

| ID | Input | Expected Result |
| --- | --- | --- |
| POS-01 | RS256 with valid RSA public key and right issuer | Accept if claims pass |
| POS-02 | Explicitly configured PS256 with matching RSA key | Accept if profile permits |
| POS-03 | ES256 with valid EC P-256 key | Accept if policy permits |
| POS-04 | EdDSA with profile-supported curve/key | Accept if policy permits |
| POS-05 | HS256 with strong, properly managed secret | Accept if profile permits |
| POS-06 | JWK with `use: sig`, `key_ops: verify`, and compatible metadata | Accept |
| POS-07 | JWK omitting `alg` while external policy explicitly defines algorithm and key type | May accept per profile |
| POS-08 | Multiple keys in JWKS with only one eligible key | Select exact key |
| POS-09 | Key rotation: new token uses newly published trusted key | Accept after cache updates |
| POS-10 | Valid signature, issuer, audience, and lifetime | Accept |

Positive tests must verify both policy and verification outcome; do not check only that the library returns `true` for the signature.

## 14. Designing Test Fixtures and Key Material

Each test should use dedicated test keys generated for the test suite or public test fixtures. Never use production private keys, real access tokens, or real user data.

A fixture set may include:

- Valid RSA key pair meeting the policy minimum size.
- Weak RSA key pair to confirm key-size rejection.
- Two distinct RSA key pairs for the same algorithm to test wrong-key behavior.
- EC P-256, P-384, and disallowed curves.
- OKP keys for profile-supported curves.
- Strong HMAC secret and weak secret for configuration testing.
- JWKS with valid `kid`, wrong `kty`, wrong `use`, wrong `key_ops`, duplicate `kid`, and private key material.
- Valid tokens, payload/header/signature-mutated tokens, and tokens declaring out-of-allowlist `alg`.

Test fixtures should have clear names and metadata describing their purpose. Never reuse a key fixture across unrelated tests if doing so masks issuer-binding or key-purpose errors.

### 14.1. Generating Invalid Tokens via Controlled Mutation

An effective method:

1. Generate a valid token from the test issuer.
2. Save the header, payload, signing input, and signature in test memory.
3. Modify exactly one component per test case.
4. Do not re-sign the token after mutation, except in tests verifying algorithm or key-source policy.
5. Send the token to the verifier and assert rejection.
6. Confirm zero business side effects.

Single-component mutation pinpoints exactly which verification layer caught the error.

## 15. Pseudocode for the Test Harness

The following pseudocode shows how to organize tests independently of language and library:

```text
function assertRejected(testName, token, verifierPolicy):
    result = verifier.verify(token, verifierPolicy)
    assert result.accepted == false
    assert result.authorizationExecuted == false
    recordSecurityTestResult(testName, result.reasonCategory)

function assertAccepted(testName, token, verifierPolicy):
    result = verifier.verify(token, verifierPolicy)
    assert result.accepted == true
    assert result.claimsMatchExpectedFixture

function runAlgorithmTests(fixtures, policy):
    assertAccepted("allowed-rs256", fixtures.validRs256, policy.rs256)
    assertRejected("disallowed-hs256", fixtures.hs256, policy.rs256)
    assertRejected("unsecured-none", fixtures.noneToken, policy.rs256)
    assertRejected("unsupported-alg", fixtures.unknownAlg, policy.rs256)

function runKeyTests(fixtures, policy):
    assertRejected("wrong-kty", fixtures.rsaAlgWithEcKey, policy.rs256)
    assertRejected("weak-rsa", fixtures.weakRsaKeyToken, policy.rs256)
    assertRejected("wrong-curve", fixtures.es256WithP384, policy.es256)
    assertRejected("wrong-purpose", fixtures.encryptionKeyForVerify, policy.rs256)

function runSignatureTests(fixtures, policy):
    assertRejected("payload-mutated", fixtures.mutatedPayload, policy.rs256)
    assertRejected("header-mutated", fixtures.mutatedHeader, policy.rs256)
    assertRejected("signature-mutated", fixtures.mutatedSignature, policy.rs256)
    assertRejected("wrong-private-key", fixtures.signedByOtherKey, policy.rs256)

function runAll():
    runAlgorithmTests(fixtures, configuredPolicy)
    runKeyTests(fixtures, configuredPolicy)
    runSignatureTests(fixtures, configuredPolicy)
```

Property names in this pseudocode are examples only. Actual test harnesses should distinguish parse, policy, key selection, signature, and claim failures, while confirming requests never reach business handlers when verification fails.

## 16. Testing Failure Behavior and No-Downgrade Guarantees

When a token fails conditions, the verifier must reject. Tests should verify:

- Business handlers are not called.
- No session or authenticated principal is created.
- No new tokens are issued based on invalid tokens.
- Weaker or out-of-allowlist algorithms are not tried.
- Keys are not fetched from alternate URLs/headers when key lookup fails.
- Keys from other issuers are not used.
- Raw tokens, signatures, or secrets are not logged.
- Internal details such as public key bytes, secret identifiers, or stack traces are not returned to clients.

A generic error like `invalid_token` may be returned to the client. Internal logs should use standardized reason categories, for example:

| Reason Category | Meaning |
| --- | --- |
| `ALG_NOT_ALLOWED` | Algorithm not in allowlist |
| `KEY_TYPE_MISMATCH` | Incompatible key type |
| `KEY_PARAMETERS_INVALID` | Invalid curve, modulus, or key parameters |
| `KEY_NOT_TRUSTED` | Key does not belong to trusted source |
| `KEY_SELECTION_AMBIGUOUS` | Multiple keys cannot be safely distinguished |
| `SIGNATURE_INVALID` | Invalid signature/MAC |
| `TOKEN_FORMAT_INVALID` | Invalid serialization or encoding |
| `CLAIMS_INVALID` | Issuer, audience, lifetime, or claim check failed |

Avoid returning overly granular error distinctions to untrusted senders if that information aids probing configurations or keys.

## 17. Fuzzing and Robustness Testing

After structured tests, fuzz the parser and verifier with synthetic data to uncover input-handling defects.

Areas to fuzz:

- JSON headers and Claims Sets.
- Base64url segments.
- Signature length and encoding.
- `alg`, `kid`, `crit`, `b64`, and header parameters.
- JWK fields such as `kty`, `crv`, `n`, `e`, `x`, `y`, `use`, `key_ops`.
- JWK Sets with large key counts or repeated fields.
- Very long strings, wrong data types, and deeply nested JSON.

Criteria:

- No crashes or unbounded resource consumption.
- No panics/exceptions exposing sensitive data.
- Never accept a token when parser and verifier interpret it differently.
- No out-of-policy fallback.
- Every invalid input results in a controlled rejection.

Fuzzing must run under CPU, memory, and time limits; never use production private keys or tokens in the corpus.

## 18. Common Testing Mistakes

### 18.1. Testing Only Valid Tokens

Passing positive tests does not prove the verifier rejects disallowed algorithms or wrong keys.

**Fix:** build a negative test matrix for every policy layer.

### 18.2. Testing Invalid Signatures Without Testing Key Selection

A verifier might reject invalid signatures yet still pick the wrong key or accept untrusted key sources in other scenarios.

**Fix:** separately test `alg`, `kty`, curve, key purpose, issuer namespace, and `kid`.

### 18.3. Testing Out-of-Allowlist `alg` Only with Random Strings

That fails to test algorithm confusion between syntactically valid algorithms like RS256 and HS256.

**Fix:** add adversarial tests between symmetric and asymmetric algorithms, as well as cross-family algorithms.

### 18.4. Testing Wrong Keys Only with Wrong Key Types

If an EC key is supplied for RS256, the verifier may reject immediately at the `kty` check; that test does not prove signature failure when the key type matches but the key material differs.

**Fix:** include dedicated tests using two distinct RSA key pairs for the same algorithm.

### 18.5. Using Production Fixtures

Private keys or real tokens can end up copied into logs, CI artifacts, or repositories.

**Fix:** use dedicated test keys, synthetic claims, and controlled artifacts only.

### 18.6. Failing to Assert Side Effects

The verifier may return an error while the request still proceeds through another business branch.

**Fix:** assert that business handlers, session creation, and downstream calls never execute when a token is rejected.

## 19. Testing Checklist

- [ ] Algorithm allowlist is configured independently of the JOSE Header.
- [ ] Out-of-allowlist `alg` and `alg: none` are tested.
- [ ] RS/HS algorithm confusion is tested with no fallback.
- [ ] Disallowed same-family algorithms are tested.
- [ ] `crit` and unsupported header parameters are tested.
- [ ] Wrong `kty`, curve, RSA modulus/exponent, and key parameters are tested.
- [ ] Conflicting JWK `use`, `key_ops`, and `alg` are tested.
- [ ] Weak, empty, or public-key-derived HMAC secrets are tested.
- [ ] Non-existent, duplicate, and cross-issuer `kid` values are tested.
- [ ] Invalid signatures from modified payload/header/signature are tested.
- [ ] Wrong key of the same type and same algorithm is tested.
- [ ] Issuer-key binding and audience/token type are tested.
- [ ] JWE `alg`, `enc`, and authentication tag are tested if the profile supports JWE.
- [ ] Positive tests exist for each permitted algorithm.
- [ ] Test harness confirms zero business side effects when tokens are invalid.
- [ ] Errors are classified internally without leaking sensitive info to clients.
- [ ] Fuzzing is resource-bounded and uses only test fixtures.
- [ ] No production private keys, tokens, or user data are used in tests.

## 20. Self-Check Questions

**Question 1.** Why must `alg` inside a JWT never be allowed to determine the verification algorithm on its own?

**Answer:** Because the unverified header is untrusted data; the algorithm must be constrained by policy configured for the issuer and token type.

**Question 2.** How can algorithm confusion between RS256 and HS256 happen?

**Answer:** A verifier expecting to use an RSA public key mistakenly treats the public key bytes as an HMAC secret when the token requests HS256. An attacker who knows the public key can forge a MAC if the verifier has this bug.

**Question 3.** Why is a matching `kty` still insufficient to accept a JWK?

**Answer:** You must also verify curve, size/parameters, `alg`, `use`, `key_ops`, issuer, and intended usage.

**Question 4.** Must a JWK missing `alg` always be rejected?

**Answer:** Not necessarily. This field is optional; a verifier may accept it if external policy clearly specifies the algorithm and compatible key. If `alg` is present, it must align with policy.

**Question 5.** What must happen for a signature generated with another RSA key under the same RS256 algorithm?

**Answer:** Rejection, because the configured public key does not correspond to the signing private key.

**Question 6.** Does modifying the payload after signing leave the signature valid?

**Answer:** No. The payload is part of the JWS Signing Input, so modifying the payload causes signature verification to fail.

**Question 7.** If JWE decryption succeeds, can you conclude the issuer signed the JWT?

**Answer:** No. JWE provides encryption protection; if the profile requires proof of issuer signature, the inner JWS or an equivalent source authentication mechanism must be verified.

**Question 8.** Why do wrong-key tests require both wrong key types and wrong keys of the same type?

**Answer:** Wrong key types test key compatibility; wrong keys of the same type/algorithm test whether the verifier actually checks the exact key material.

## 21. Standard Reference Documents

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Signing Input, signatures, and JOSE Header.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key types, key parameters, and JWK Sets.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature/MAC algorithms, key requirements, and JOSE encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm control, issuer validation, key confusion, and secure JWT verification.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): OKP/EdDSA algorithms and key types in JOSE.
- [NIST FIPS 186-5 — Digital Signature Standard](https://csrc.nist.gov/pubs/fips/186-5/final): digital signature requirements and algorithms.
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/): application security verification requirements, including safe cryptographic verification and usage.

**Remember:** the verifier must use only allowlisted algorithms, keys must match the right type/parameters/purpose and come from the issuer's trusted source, and the signature/MAC must verify over the exact received data. Test both positive and negative cases; specifically cover algorithm confusion, `none`, wrong keys of the same type, wrong `kty`/curve, signature mutations, and verify that rejected requests produce zero side effects.
