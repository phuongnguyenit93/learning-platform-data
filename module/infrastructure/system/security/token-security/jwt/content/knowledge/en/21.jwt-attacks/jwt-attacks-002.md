# Algorithm Confusion Between HMAC and RSA

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** JWT Attacks  
> **Scope:** Analysis of algorithm confusion attacks in JWS/JWT, specifically confusion between RS256 and HS256; focuses on key models, verification flaws, and protocol-level defenses independent of Java, Spring, or any specific framework.

Algorithm confusion is a flaw that occurs when a verifier lets the self-declared algorithm in a token alter how keys are interpreted or how verification is performed outside the trust policy. The classic case is **RS256 → HS256**: a system intends to verify RSA signatures using a public key, yet accepts HS256 and treats the raw RSA public key data as an HMAC secret.

An RSA public key is intentionally published so any verifier can check signatures. If the verifier feeds those public key bytes into HMAC as the secret, an attacker who knows the public key can compute a valid MAC for a forged token. RSA cryptography is not broken; the bug lies in the application's verification branch.

The most important defensive rule: **the verifier must select the algorithm from trusted configuration bound to the issuer, endpoint, and token profile, and strictly bind the algorithm to the matching key type.** The `alg` value in the protected header is sender-controlled input and untrusted prior to verification.

## 1. How Do RS256 and HS256 Differ?

### 1.1. RS256: Private Key Signs, Public Key Verifies

RS256 is JWS using RSASSA-PKCS1-v1_5 with SHA-256:

- The issuer holds the RSA private key and uses it to sign.
- The resource server holds the RSA public key and uses it to verify.
- The public key may be distributed via JWKS.
- Anyone possessing only the public key cannot produce a valid RSA signature when the algorithm and key are used properly.

Example header of a token signed by the issuer with RS256:

~~~json
{
  "alg": "RS256",
  "kid": "rsa-signing-2026-01",
  "typ": "JWT"
}
~~~

### 1.2. HS256: Same Secret to Sign and Verify

HS256 is HMAC with SHA-256:

- The issuer and verifier share the same secret.
- The issuer uses the secret to generate the MAC.
- The verifier uses the same secret to recompute the MAC and compare.
- Any party holding the secret can mint tokens with a valid MAC.

Example header:

~~~json
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

Under RFC 7518, an HMAC key used with HS256 must be at least 256 bits. The secret must be generated using a cryptographic random generator; a long yet predictable string does not become a strong secret.

### 1.3. Key Type Comparison

| Property | RS256 | HS256 |
|---|---|---|
| Mechanism | Asymmetric signature | Symmetric MAC |
| Signing/MAC key | RSA private key | HMAC secret |
| Verification key | RSA public key | Same HMAC secret |
| Can the verification key be public? | Yes | Not applicable; the secret must remain confidential |
| Can a verifier holding only the verification key issue tokens? | No | Yes, because the verifier must hold the secret |
| Corresponding JWK `kty` | RSA | oct |

Both are JWS algorithms, yet they cannot share the same kind of key material. An RSA public key is not an HMAC secret.

## 2. What Is Algorithm Confusion?

### 2.1. The Verifier Expects One Algorithm but Trusts the Header

A flawed implementation may follow this sequence:

1. Read the JWT header.
2. Extract the `alg` value from the header.
3. Choose the algorithm based on that value.
4. Pass the same key variable into a generic verification function.
5. Fail to check whether the key type is compatible with the algorithm.

If a system expects RSA yet also enables HMAC on the same verification path, the header can steer the verifier into the HMAC branch. If the key passed into that branch is the byte string of the RSA public key, the public key may be interpreted as an HMAC secret.

### 2.2. Necessary Conditions for Exploitation

An RS256 → HS256 attack typically requires several conditions together:

- The verifier accepts HS256 on an endpoint meant for RS256 tokens.
- The algorithm is chosen from the attacker-controlled header, or the header can alter algorithm selection.
- The key is passed to the verification library/API in a form that can be interpreted as an HMAC secret.
- The attacker knows or obtains the exact byte representation of the public key that the verifier passes as the HMAC input.
- The verifier does not bind key type and algorithm prior to verification.

Not every JWT library is vulnerable. Libraries with strongly typed keys, validators pinned to a fixed algorithm, and key/alg compatibility checks will reject mismatched combinations. Exploitability depends on the API, library version, key loading logic, and application configuration.

### 2.3. The Public Key Need Not Be Stolen

RSA public keys are commonly published via JWKS or configuration documents. An attacker can obtain the public key from public endpoints or from the key-distribution system itself.

If the verifier uses those exact public key bytes as an HMAC secret, the public nature of the key gives the attacker everything needed to compute the MAC. This is not a matter of guessing an RSA private key.

## 3. The RS256 → HS256 Attack Chain

### 3.1. Normal State

Suppose a system operates as follows:

- The authorization server signs access tokens using RS256.
- JWKS publishes the corresponding RSA public key.
- The Orders API uses the public key to verify signatures.
- The payload contains issuer, audience, subject, expiration, and scope.

Correct flow:

~~~mermaid
flowchart LR
    A[Issuer holds RSA private key] -->|Sign RS256| B[Valid JWT]
    B --> C[Orders API]
    D[Trusted JWKS containing RSA public key] --> C
    C --> E[Verify RS256]
    E --> F[Validate claims and permissions]
~~~

### 3.2. Forging a Token via the HMAC Branch

In a vulnerable configuration:

1. The attacker obtains a sample token or builds a header/payload matching the structure accepted by the endpoint.
2. The attacker changes `alg` in the protected header from RS256 to HS256.
3. The attacker recomputes the signing input from the modified header and payload.
4. The attacker computes HMAC-SHA-256 using the byte representation of the RSA public key that the verifier mistakenly uses as a secret.
5. The attacker sends the new JWT to the API.
6. The verifier reads HS256, enters the HMAC branch, and uses the same public key bytes as the secret.
7. If all other checks pass, the verifier may accept the forged MAC.

When altering the header, the attacker must recompute the MAC over the new signing input. You cannot merely change the `alg` string and keep the old RS256 signature.

### 3.3. Confusion Diagram

~~~mermaid
flowchart TD
    A[Verifier designed for RS256] --> B[Load RSA public key from trusted source]
    C[Attacker knows RSA public key] --> D[Craft forged JWT with alg = HS256]
    D --> E[Compute HMAC using RSA public key bytes]
    E --> F[Send forged JWT]
    B --> G{Does verifier bind alg to key type?}
    F --> G
    G -->|No| H[Interpret RSA public key as HMAC secret]
    H --> I[MAC may verify successfully]
    G -->|Yes| J[Reject HS256 or key type mismatch]
~~~

This is a conceptual failure model. The public key representation used by the attacker must match the exact bytes the verifier passes into HMAC. A library might parse PEM into a typed key object, normalize DER, or enforce type checking; therefore, one should not assume every way of storing a public key yields the same exploitability.

### 3.4. Which Claims Can Be Forged?

If the attacker produces a valid MAC along the wrong verification branch, the attacker can choose arbitrary payload claims, for example:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "administrator",
  "aud": "https://api.orders.example.com",
  "iat": 1794800000,
  "exp": 1794803600,
  "scope": "orders:read orders:write"
}
~~~

This is an illustrative payload, not a real token. Whether the forged token is accepted also depends on how the verifier checks issuer, audience, timestamps, token type, scope, and other conditions. Properly enforced claim checks may restrict certain requests, but they do not fix broken signature/MAC verification.

## 4. Why Is This Not Breaking RSA?

### 4.1. The RSA Key Remains Secure

The attacker does not:

- Derive the RSA private key from the public key.
- Break RSASSA-PKCS1-v1_5.
- Find a SHA-256 collision to forge an RS256 signature.
- Produce a valid RSA signature under RS256.

Instead, the attacker exploits the verifier switching to a different algorithm and treating the public key as an HMAC secret. The HMAC is validly computed according to HS256; the mistake is that the system treated a public value as a secret.

### 4.2. Signatures and MACs Have Different Semantics

With an RSA signature, only the private key holder can sign; the public key holder can only verify. With HMAC, any party possessing the secret can generate a MAC.

When a verifier confuses the two models, it inadvertently grants token-issuing capability to anyone who knows the public key. This is a severe trust-boundary violation.

### 4.3. Distinguishing Algorithm Confusion from Algorithm Downgrade

| Concept | Essence |
|---|---|
| Algorithm confusion | A key or key representation is interpreted under a different algorithm/key type—for example, an RSA public key used as an HMAC secret |
| Algorithm downgrade | The verifier is induced to accept a weaker or disallowed algorithm in violation of policy |
| Unsecured JWT acceptance | The verifier accepts a token without a signature/MAC, typically involving `alg` `none` |

These flaws can co-occur, yet they should be distinguished to design proper tests and defenses.

## 5. Vulnerable Variants and Configuration Pitfalls

### 5.1. Allowing Both HS256 and RS256 on the Same Validator

If an endpoint has no clear reason to accept both HMAC and RSA, a mixed allowlist increases confusion risk. A generic validator shared across all tokens may inadvertently accept an algorithm outside the endpoint's profile.

### 5.2. Passing Keys as Generic Strings or Byte Arrays

A verification API may accept a key parameter as a string/byte array and decide how to use it based on `alg`. If the application passes a PEM public key into that API without key-type checks, the same data can be interpreted via the HMAC branch.

Prefer strongly typed key objects and verification APIs bound to configured algorithms. Even so, typed key objects alone are insufficient if the validator still permits the wrong algorithm or the library exhibits unsafe behavior.

### 5.3. Taking the Algorithm from the Token Instead of the Contract

The `alg` header is protected by the signature once verified, but before verification it is attacker-controlled data. An unverified signature cannot be used as grounds to trust the declared algorithm.

The verifier must know in advance which profile, issuer, and algorithm(s) an endpoint accepts. The header may only be compared against policy.

### 5.4. Sharing One Key Set Across Multiple Issuers or Profiles

Never look up keys solely by `kid` in a global key store. Two issuers can share the same `kid`. An endpoint also should not share the same key set/validator for ID tokens, access tokens, and business tokens if their profiles have different semantics.

### 5.5. Fallback When Verification Fails

Some flawed implementations sequentially try multiple algorithms or key types until one verification succeeds. This is dangerous behavior:

- Never try HMAC after RSA fails.
- Never try RSA after HMAC fails.
- Never switch to another `alg` simply because a key resolver returned an error.
- Never accept unsigned tokens as a fallback.

A token that does not match the contract must be rejected.

## 6. Verifier-Side Defenses

### 6.1. Fixed Algorithm Allowlist Configuration

If a contract specifies RS256, the verifier should allow only RS256 for that contract. If it specifies PS256, allow only PS256. Never accept HS256 merely because the library supports HMAC.

Conceptual configuration example:

~~~yaml
contract:
  id: orders-access-v1
  issuer: "https://id.example.com"
  audience: "https://api.orders.example.com"
  token_profile: oauth2-jwt-access
  allowed_jws_algorithms:
    - RS256
  key_source:
    type: trusted_jwks
    issuer_bound: true
  expected_key:
    kty: RSA
    use: sig
    operation: verify
~~~

This is an illustrative configuration, not a standard schema. Algorithm values must match the profile and your system's cryptographic policy.

### 6.2. Bind Key Type to Algorithm

| Algorithm | Expected JWK `kty` | Verification key role |
|---|---|---|
| HS256 | oct | Symmetric secret |
| RS256 | RSA | RSA public key |
| PS256 | RSA | RSA public key |
| ES256 | EC | EC public key on the corresponding curve |
| EdDSA | OKP | Public key/curve supported by JWA |

For an RS256 contract:

- Reject JWK keys with `kty` equal to `oct`.
- Reject tokens declaring HS256.
- Never convert an RSA public key into secret bytes.
- Use only public keys from the configured issuer's JWKS.

For HMAC, secrets must be managed separately and never published in a public JWKS. Never use a public key as input to derive a secret.

### 6.3. Validate JWK Metadata

When the key source is JWKS, check:

- **`kty`:** correct key family.
- **`alg`:** if present, must be compatible with the allowlist and contract.
- **`use`:** must be `sig` for signature verification keys.
- **`key_ops`:** must permit `verify` for the intended operation.
- **`kid`:** used solely to select a key within the issuer-bound JWKS.
- **`crv`:** must match the algorithm when using EC/OKP.
- Key parameters must be valid and meet strength requirements.

The `alg` field in a JWK may be absent; its absence does not permit the verifier to infer that the key is valid for arbitrary algorithms. The trust policy still comes from the contract.

### 6.4. Select Issuer and Key Source from Trusted Configuration

Secure workflow:

1. The endpoint identifies the permitted contract.
2. The contract specifies the exact issuer and trusted JWKS URI.
3. Parse the untrusted header and check `alg` against the allowlist.
4. Use `kid` to find a candidate within that issuer's JWKS.
5. Verify key type, algorithm binding, and key purpose.
6. Verify using the exact configured algorithm.
7. Only after the signature is valid, trust the claims and continue validating issuer, audience, type, timestamps, and permissions.

Do not fetch keys from token-supplied `jku`/`x5u` unless the contract has an explicit trust mechanism. Do not use `kid` to choose the issuer or key-fetch URL.

### 6.5. Separate Validators by Profile

If a system accepts multiple JWT types:

- Use separate validators for access tokens, ID tokens, and business tokens.
- Each validator enforces its own issuer, audience, `typ`, algorithm(s), and required claims.
- Do not allow ID tokens to be used in place of access tokens.
- Do not let one token profile inherit an overly broad algorithm allowlist from another profile.
- Enforce token type and audience to prevent cross-JWT confusion.

Profile separation reduces the risk that a token valid in one context is accepted in another.

## 7. Secure Verification Pseudocode

### 7.1. Unsafe Approach

~~~text
header = decodeHeaderWithoutVerification(token)
algorithm = header.alg
key = loadGenericKey()

verify(token, key, algorithm)
~~~

Problems:

- The token dictates the algorithm.
- The key is not bound to issuer/profile/algorithm.
- The `verify` function may interpret the same key under multiple mechanisms.
- No key type or purpose checks are performed.

### 7.2. Safe Approach

~~~text
verifyAccessToken(endpoint, token):
    contract = trustedContracts.forEndpoint(endpoint)
    reject if contract does not exist

    header = parseProtectedHeaderAsUntrusted(token)
    reject if header.alg is not in contract.allowedAlgorithms
    reject if header.typ/profile is unsuitable

    key = trustedJwks(contract.issuer).findCandidate(header.kid)
    reject if key does not exist
    reject if key.kty is incompatible with contract algorithm
    reject if key.use/key_ops/curve/parameters are invalid

    verifyUsingExactly(contract.algorithm, key)
    reject if signature is invalid

    claims = parseVerifiedClaims(token)
    validateExactIssuer(claims.iss, contract.issuer)
    validateAudience(claims.aud, contract.audience)
    validateTokenType(claims, header, contract)
    validateTimeAndRequiredClaims(claims, contract)
    authorizeScopeAndResource(claims, endpoint)
    ACCEPT
~~~

This pseudocode illustrates ordering and trust boundaries, not a specific library API. In practice, use a maintained JOSE/JWT library and explicitly configure algorithm verification.

## 8. Testing Example in an Isolated Environment

The goal of testing is to prove that the validator rejects tokens declaring HS256 when the contract allows only RS256, even when the test harness possesses the valid RSA public key.

### 8.1. Preparing Test Fixtures

Generate a dedicated mock RSA key pair for tests:

- Use the private key solely to mint valid RS256 test tokens.
- Use the public key in the test verifier configuration.
- Never use production keys or real secrets.
- Use mock issuer, audience, subject, and scope values.

### 8.2. Positive Test Case

1. The test issuer signs a JWT using the RSA private key and `alg` RS256.
2. The verifier is configured to accept only RS256.
3. The corresponding RSA public key is loaded from a trusted test JWKS.
4. The token has valid issuer, audience, expiration, and scope.
5. Expected outcome: signature verification succeeds, followed by authorization.

### 8.3. Negative Test Case RS256 → HS256

1. Obtain the published test public key.
2. Craft a new test token whose header declares HS256.
3. Compute a test MAC over the modified signing input using a public-key representation value to simulate the confusion branch.
4. Send the token to the verifier that allows only RS256.
5. Mandatory outcome: reject immediately because HS256 is outside the allowlist; never interpret the RSA public key as an HMAC secret.

Run only in an organization-controlled test environment. The objective is to confirm the validator has no unsafe verification branch, never to test against third-party systems.

### 8.4. Testing Beyond the Final HTTP Response

In addition to HTTP status, observe:

- Did the validator reject at the allowlist step?
- Was any HMAC code path invoked when the contract was RS256?
- Did the key resolver return a typed RSA key object or a generic byte string?
- Did any fallback algorithm run after a failure?
- Did logs record raw tokens, signatures, or private keys?

A test observing only HTTP 401 does not prove the bug is properly fixed if the code still executed the HMAC branch and happened to reject later at another check.

## 9. Anti-Algorithm-Confusion Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| J01 | RS256 with valid issuer, RSA public key, and audience | Accept after remaining checks |
| J02 | HS256 sent to an endpoint permitting only RS256 | Reject at algorithm allowlist |
| J03 | HS256 using RSA public key bytes as secret | Reject; no key-misinterpretation branch |
| J04 | Token declaring PS256 under an RS256-only contract | Reject |
| J05 | Token using `alg` `none` | Reject |
| J06 | RSA key passed into an HMAC validator | Reject due to wrong key type |
| J07 | JWK `kty=oct` under an RSA contract | Reject |
| J08 | JWK `kty=RSA` under an HMAC contract | Reject |
| J09 | JWK `alg` mismatches contract | Reject |
| J10 | JWK `use=enc` used for signature verification | Reject |
| J11 | `key_ops` does not permit `verify` | Reject |
| J12 | Identical `kid` across two issuers | Look up only within the configured issuer's JWKS |
| J13 | Non-existent `kid` | Reject after rate-limited JWKS refresh |
| J14 | Token declaring `jku`/`x5u` pointing to an arbitrary key source | Do not fetch or trust sources outside the contract |
| J15 | Signature failure | Reject; no fallback to another algorithm |
| J16 | ID token sent to a resource API | Reject due to wrong token profile/audience |
| J17 | Valid signature but wrong issuer | Reject |
| J18 | Valid signature but wrong audience | Reject |

## 10. Detection and Response to Signs of Exploitation

### 10.1. Indicators Worth Investigating

- Tokens carrying an `alg` different from the expected contract algorithm.
- An RS256 endpoint suddenly receiving a surge of HS256 tokens.
- Unusual spikes in key-type mismatch or disallowed-algorithm errors.
- Tokens with unusually high-privilege claims lacking corresponding issuance records.
- Tokens from the same issuer/key with mismatched profiles, audiences, or subjects.
- Signs that the verifier validated using a mistyped key representation.

These indicators do not by themselves prove successful exploitation; correlate issuer logs, verifier logs, key resolver telemetry, and accepted requests.

### 10.2. Incident Response

If it is confirmed or suspected that an attacker forged tokens via a confusion bug:

1. Immediately disable disallowed algorithms on the verifier and deploy a fixed configuration.
2. Isolate or upgrade verification libraries/APIs exhibiting unsafe key interpretation.
3. Identify all issuers, endpoints, key sets, and profiles using the flawed validator.
4. Search for anomalous tokens/requests and accepted actions.
5. If there is any possibility the attacker accessed a real private key or secret, also handle it as a key-compromise incident.
6. Revoke sessions/grants/tokens and rotate keys where evidence shows it is necessary.
7. Re-run the entire negative test matrix before reopening traffic.

In a classic RS256 → HS256 attack, the attacker may need only the public key. That does not automatically mean the RSA private key was leaked; do not rotate keys based solely on that false assumption. However, if the issuer signing service or private key shows signs of unauthorized access, initiate a dedicated key-compromise response workflow.

## 11. Common Defensive Mistakes

| Mistake | Why it is insufficient | Right approach |
|---|---|---|
| Checking only whether the signature is valid | A flawed HMAC branch can still return valid | Pin algorithm and key type before verification |
| Trusting `alg` from the header | Header is attacker-controlled prior to verification | Check against the contract's allowlist |
| Allowing HS256 and RS256 on the same validator "for convenience" | Opens unnecessary key-interpretation branches | Separate validators/profiles and key sets |
| Using an RSA public key as an HMAC secret | Public keys are not secrets | Use the proper key type and algorithm |
| Checking `kty` only from the token header | The JWS header is not a JWK trust source | Validate keys from trusted JWKS and the contract |
| Trusting `alg` inside JWK if present | Metadata does not replace trust policy | The contract still dictates the allowlist |
| Rejecting only `none` | Does not prevent HS256/RS256 confusion | Enforce full algorithm/key binding |
| Trying another algorithm when verification fails | Creates a fallback attack surface | Use only the configured algorithm |
| Relying solely on HTTP 401 in tests | Does not reveal which branch the validator took | Inspect decision paths and instrumentation |
| Sharing a single key resolver across all profiles | Easy to mix up issuers, audiences, and token purposes | Namespace by issuer/profile/endpoint |

## 12. Algorithm Confusion Prevention Checklist

**Algorithm policy**

- [ ] Every endpoint/profile has an explicit algorithm allowlist.
- [ ] An RS256 contract does not accept HS256.
- [ ] `none` and algorithms outside the allowlist are rejected.
- [ ] Algorithms are never selected solely from an unverified header.
- [ ] No fallback across algorithm families.

**Keys and key sources**

- [ ] RS256 uses an RSA public key; HS256 uses a sufficiently strong symmetric secret.
- [ ] RSA public keys are never used as HMAC secrets.
- [ ] JWK `kty`, `alg`, `use`, `key_ops`, and curve/parameters match policy.
- [ ] `kid` lookups are restricted to the configured issuer's JWKS.
- [ ] Arbitrary `jku`/`x5u` values in tokens are not trusted.
- [ ] Private keys and HMAC secrets are managed strictly according to purpose.

**Validator and profiles**

- [ ] Use a maintained JOSE/JWT library and a verification API that enforces algorithm binding.
- [ ] Separate validators for access tokens, ID tokens, and business tokens.
- [ ] Validate issuer, audience, `typ`, expiration, and claims after cryptographic verification.
- [ ] Never use unverified claim data to select a trust domain.

**Testing and operations**

- [ ] Tests cover valid RS256 and forged HS256 using public-key bytes.
- [ ] Tests cover wrong `kty`, `alg`, `use`, `key_ops`, `kid`, and issuer.
- [ ] Tests confirm verification failures do not fall back to other algorithms.
- [ ] Logs capture error codes/decision paths without recording raw tokens or secrets.
- [ ] An incident playbook exists for cases where forged tokens were accepted.

**Key takeaway:** Algorithm confusion between HMAC and RSA happens when a verifier lets the token change the verification algorithm and misuses a key representation. In RS256 → HS256, an RSA public key can be misused as an HMAC secret if the validator accepts both algorithms and fails to enforce key types. The defense is to pin algorithms per contract, strictly bind algorithms to key types, resolve keys from trusted issuers, and reject any fallback.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): Signing input, protected headers, and JWS algorithms.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK parameters such as `kty`, `alg`, `use`, `key_ops`, and `kid`.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HS256 and RS256; key and algorithm requirements.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Algorithm verification, issuer/audience validation, and preventing cross-JWT confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): Example access token profile and verification requirements.
- [PortSwigger Web Security Academy — JWT attacks](https://portswigger.net/web-security/jwt): Overview of JWT attack classes, including algorithm confusion.
