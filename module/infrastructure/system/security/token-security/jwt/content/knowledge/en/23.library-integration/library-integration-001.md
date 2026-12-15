# Criteria for Selecting a Maintained and Security-Tested JOSE Library

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Library Integration  
> **Scope:** Evaluating and selecting a JOSE/JWT library for production systems based on cryptographic, API, testing, maintenance, and supply-chain criteria; independent of Java, Spring, or any specific framework.

JWT and JOSE are directly tied to authentication and authorization boundaries. A flaw in header parsing, algorithm selection, key loading, or claims verification can cause a system to accept forged tokens, confuse tokens across issuers, or bypass a security constraint. Therefore, selecting a JOSE library should not be based solely on the number of supported algorithms, popularity, or benchmark performance.

A suitable library must have **secure-by-default APIs, verifiable standards-compliant behavior, purpose-bound key handling, a security test suite, and a reliable maintenance process**. The application still has to build its own validation policy for issuer, audience, token profile, and access control; a library cannot know the entire business contract on its own.

## 1. Defining the Exact Library Scope Needed

### 1.1. JOSE Is More Than Just JWT

JOSE (JSON Object Signing and Encryption) is a set of standards describing how to represent and protect JSON content using signatures, MACs, encryption, and keys. Common components include:

| Component | Role | Primary Standard |
|---|---|---|
| JWS | Digital signature or MAC over content | RFC 7515 |
| JWE | Content encryption and integrity protection following the JWE structure | RFC 7516 |
| JWK/JWKS | Representation of a single key or a key set | RFC 7517 |
| JWA | Registry of JOSE algorithms and parameters | RFC 7518 |
| JWT | Claims format typically carried inside JWS/JWE | RFC 7519 |
| JWK Thumbprint | Generating a fingerprint identifier from canonicalized JWK members | RFC 7638 |
| Unencoded Payload Option | JWS with a non-Base64url-encoded payload under specific profiles | RFC 7797 |

A library may support JWT without fully supporting JWE, JWK, or the required serialization forms. Conversely, a low-level JOSE library may handle JWS/JWE without providing JWT validation policy per application profile.

### 1.2. Listing Use Cases Before Comparing Libraries

Identify whether the system needs to:

- Issue signed or MAC-protected JWTs.
- Verify access tokens from one or multiple issuers.
- Handle JWE or nested JWTs.
- Read and refresh JWKS, and perform key rotation.
- Support DPoP, certificate-bound tokens, or JWK thumbprints.
- Handle detached payloads, critical headers, or special serializations.
- Issue tokens for OAuth/OIDC or internal business tokens.
- Run in environments requiring FIPS, HSM/KMS, or hardware-protected keys.

Do not enable a feature simply because the library supports it. Every enabled format and algorithm expands the surface area that must be configured, tested, and operated.

### 1.3. Distinguishing Three Layers of Responsibility

| Layer | Responsibility | Example |
|---|---|---|
| JOSE/crypto library | Parse/serialize JOSE, perform signatures, MACs, encryption, and handle JWKs | Verify JWS with an RSA public key |
| Token validation policy | Enforce algorithm, issuer, audience, typ, time, and required claims | Only accept access tokens from the configured issuer |
| Application authorization | Decide what a principal is allowed to do on a specific resource | Does the subject have permission to edit this order? |

A library may provide helpers across multiple layers, but you must know exactly which helper only checks the signature and which performs full validation. Do not infer that "verification succeeded" means the token has been authenticated and authorized for use.

## 2. Secure-by-Default API Criteria

### 2.1. Algorithms Must Be Explicitly Pinned by the Application

The verification API must allow the application to pass an algorithm allowlist from trusted configuration. There should be no default behavior that accepts every algorithm the library supports or selects an algorithm solely from the **alg** value in an unverified header.

Example requirements:

- An endpoint using RS256 accepts only RS256 per contract.
- Never silently switch to HS256 when RSA verification fails.
- Reject **alg: none** unless a special use case explicitly permitted by a standard/profile has a separate trust design; for standard access tokens, it must be rejected.
- No fallback across RSA, EC, HMAC, or EdDSA families.
- When an algorithm is disabled or deprecated, the API must not fall back to an older algorithm.

A good library makes algorithm pinning explicit, easy to review, and hard to omit accidentally.

### 2.2. Binding Algorithms to Key Types

The library must distinguish between key types and algorithms:

| Algorithm | Expected Key Type | Notes |
|---|---|---|
| HS256/384/512 | Symmetric secret (oct) | Secret must be sufficiently strong and kept confidential across all parties allowed to generate MACs |
| RS256/384/512 | RSA | Private key signs, public key verifies |
| PS256/384/512 | RSA | PSS parameters must conform to JWA |
| ES256/384/512 | EC | Curve and signature format must match the algorithm |
| EdDSA | OKP | Only use curves/algorithms supported by the JOSE profile |

The API must not silently treat an RSA public key as an HMAC secret or allow a key object to be used with an incompatible algorithm. Metadata such as **kty**, **alg**, **use**, **key_ops**, curve, and key parameters should also be checked when present.

### 2.3. No Weak or Ambiguous Defaults

Check behavior when the application omits:

- Algorithm list.
- Issuer/audience.
- Key source.
- Token type/profile.
- Parse size and depth limits.
- Critical header policy.

If required configuration is missing, the library or wrapper should require the application to declare it rather than broadening acceptance automatically. A "convenient" API that guesses algorithms or issuers can mask misconfiguration.

### 2.4. APIs Clearly Separate Parse, Verify, and Validate

Function names and return types should help integrators distinguish:

- Decoding/parsing a token without verifying it.
- Verifying a signature or MAC.
- Validating the entire token against a profile.
- Decrypting JWE.
- Checking claims and authorization.

A decoded payload prior to verification must be treated as untrusted data. The API should represent this state explicitly, avoiding returning the same "VerifiedToken" type for both unverified and verified tokens.

### 2.5. Failures Must Fail Closed

When a signature is invalid, a key is not found, an algorithm is disallowed, a required claim is missing, or the structure is malformed, the library must report a clear error and never return the payload as if it were authenticated.

Unacceptable behavior:

- Returning decoded claims after verification failure in a way callers can mistake for success.
- Automatically trying another algorithm after an error.
- Skipping signature checks because the JWKS endpoint is temporarily unavailable.
- Silently ignoring an unrecognized claim that the profile requires to be processed.
- Returning default values for missing security fields.

## 3. JOSE/JWT Standards Coverage

### 3.1. Checking Exact Versions and Profiles

Do not merely ask whether a library "supports JWT." List the actual standards and profiles needed:

- JWS Compact Serialization.
- JWS JSON Serialization if the use case requires it.
- JWE Compact/JSON Serialization if encryption is used.
- JWK/JWKS parsing and serialization.
- JWT claims and NumericDate.
- Nested JWT if required by the profile.
- OAuth JWT Access Token Profile (RFC 9068) if issuing/verifying access tokens under that profile.
- OpenID Connect ID Token if the system uses OIDC.

A library with partial standard support can still be appropriate, provided its limitations are well understood and you do not have to hand-roll the missing cryptography or serialization.

### 3.2. JOSE Header Behavior

The library must properly handle these fields:

| Header | What to Evaluate |
|---|---|
| alg | Must not dictate policy outside the allowlist |
| kid | Only a key selector within the chosen trust domain |
| typ | Supports application-level profile/token type validation |
| cty | Handles content type/nested JWT according to profile |
| crit | Rejects critical parameters that are unsupported or unhandled by the application |
| b64 | Supports unencoded payload only when needed and in compliance with RFC 7797 |
| jku, x5u | Must not automatically fetch keys/certificates from untrusted URLs |
| x5c | Must not treat an in-token certificate chain as a trust anchor automatically |

In particular, **crit** must never be silently ignored. If a token marks a header parameter as critical and the library or application does not understand or process it, the token must be rejected.

### 3.3. JWT Claims Behavior

The library may parse registered claims, but the application must enforce profile requirements. Verify:

- **iss**: exact issuer.
- **aud**: audience contains the current resource server per policy.
- **exp**: token has not expired.
- **nbf**: token has reached its valid start time.
- **iat**: issuance time is reasonable per policy.
- **jti**: token identifier if needed for audit/revocation/replay protection.
- **sub**: subject has the expected type and semantics.
- **typ** or token profile: access token, ID token, or business token.

Evaluate how the library handles NumericDate, wrong data types, duplicate claims, leeway, clock skew, and missing claims. Never assume every library checks all claims just because a function is named **verify**.

### 3.4. JWE and Encryption Algorithm Management

If the system uses JWE, evaluate separately:

- Key management algorithm (alg) and content encryption algorithm (enc).
- Checking the authentication tag before returning plaintext.
- Handling decryption errors without leaking sensitive information.
- Ciphertext and plaintext size limits.
- Behavior with compression (zip) and decompression bomb risks.
- Key wrapping, direct encryption, ECDH-ES, or other methods in use.
- Separation of signing keys and encryption keys.

Do not use JWE merely to "hide the payload" and then skip authorization. Encryption does not automatically authenticate the issuer across all profiles and does not prevent bearer token replay.

## 4. Cryptographic Implementation Quality

### 4.1. Built on a Trusted Crypto Backend

A JOSE library typically relies on one or more crypto providers/backends. You need to know:

- Which backend performs RSA, ECDSA, HMAC, AES-GCM, ChaCha20-Poly1305, or related algorithms.
- Whether the backend version is still supported and patched.
- Whether custom/hand-rolled implementations of cryptographic primitives are used.
- Whether it leverages OS/hardware crypto or HSM/KMS as needed.
- Whether the provider can be explicitly configured and audited.

Prefer implementations built on widely used, tested, and maintained cryptographic primitives. Custom cryptographic implementations inside an application or JOSE library are a serious red flag that requires close scrutiny.

### 4.2. Comparison Behavior and Secret Handling

For MACs, verify that the library uses constant-time comparison where required. For private keys, secrets, and sensitive plaintext:

- Do not include sensitive data in exception messages.
- Do not log key material or tokens.
- Minimize unnecessary copies in memory.
- Use clearing/zeroization mechanisms appropriate for the runtime and backend when possible.
- Do not promise complete memory erasure if the runtime or garbage collector cannot guarantee it.

### 4.3. Standards-Compliant Algorithms and Key Parameters

Evaluate:

- Minimum RSA key size per JWA and current cryptographic policy.
- HMAC secret entropy and minimum length per algorithm.
- EC curve matches ES256/ES384/ES512 exactly.
- ECDSA signature encoding follows JWS (R || S), not confused with ASN.1 DER.
- RSA-PSS parameters follow JWA, without guessing salt length.
- EdDSA key type/curve follows RFC 8037.
- Disallowed or deprecated algorithms are blocked in deployment policy.

The library must reject malformed or insufficient-quality key material rather than silently downgrading.

### 4.4. Randomness and Key Generation

If the library provides key or secret generation APIs:

- Use the platform's appropriate CSPRNG.
- Never use regular PRNGs or fixed seeds.
- Support KMS/HSM integration when private keys cannot be exported.
- Distinguish key generation from key import.
- Document formats, encodings, and how key material is protected.

Even if the library only consumes keys generated externally, evaluate how it imports and validates keys.

## 5. Key Management and JWKS Integration

### 5.1. Strongly Typed Key Objects

Prefer APIs that accept typed key objects (RSA public/private, EC public/private, symmetric secret, certificate) rather than accepting a generic string/byte array and guessing.

The library should:

- Verify key type compatibility with the algorithm.
- Distinguish public, private, and symmetric material.
- Respect **use** and **key_ops** when provided.
- Prevent private parameters from appearing when serializing public JWKS.
- Provide import/export APIs with explicit formats and error reporting.

### 5.2. JWKS Resolver

If a JWKS client/resolver is present, evaluate:

- The JWKS URI is configured from verified trust metadata, not taken arbitrarily from the token.
- Keys are namespaced by issuer/trust domain; never look up globally by kid alone.
- Support for multiple keys during rotation windows.
- Reasonable cache TTL, refresh, and key-not-found handling.
- Timeouts, retries, backoff, and response size limits.
- SSRF protection against malicious URLs/redirects and disallowing unauthorized schemes/hosts.
- Preventing stale keys that have been emergency-blocked from being used.
- Handling duplicate kids, missing kids, and JWKS entries containing incompatible keys.

If the library lacks a resolver, the application can manage JWKS itself. What matters is that the trust boundary and cache behavior are properly designed, not that every JOSE library must fetch JWKS itself.

### 5.3. Key Rotation and Revocation

The library or integration layer must support:

- Selecting a key by kid within the correct issuer.
- Loading the new public key before the issuer starts signing with the new private key.
- Retaining the old key during an overlap period only for normal rotation and when allowed by policy.
- Removing the old key after the transition period.
- Blocking a compromised key even while it remains cached.
- Purging cache and refreshing the key set on operational command.

Do not treat removing a public key from JWKS as instantaneous revocation across all verifiers; active caches and in-memory key objects may still hold the old key.

### 5.4. No Automatic Header-Driven Key Fetching

Fields such as **jku**, **x5u**, or URL information inside a token can be abused by an attacker to make the verifier contact untrusted hosts or fetch attacker-controlled keys.

The library must disable remote key fetching by default or restrict it through explicit policy. The application must select the issuer and JWKS source from trusted configuration/metadata; headers may only assist in selecting a key within that trusted source.

## 6. Parser Hardening and Untrusted Input Handling

### 6.1. Parsing Resource Limits

Incoming tokens from requests are untrusted input. The library needs mechanisms to limit:

- Total token size.
- Individual segment sizes.
- JSON nesting depth and member count.
- Header/payload/JWK size.
- Number of keys in a JWKS.
- Ciphertext/plaintext size and decompression limits.
- Parse/verify execution time.

An oversized JWT or deeply nested JSON must not cause unbounded CPU or memory consumption.

### 6.2. JSON Ambiguity and Duplicate Members

Evaluate how the parser handles JSON with duplicate member names, such as two **alg**, **iss**, or **aud** fields. Different parsers may pick the first value, the last value, or throw an error; this creates parser differential risk between the issuer, gateway, and resource server.

Prefer rejecting JSON with duplicate members in sensitive positions or using a parser with deterministic semantics consistent across the profile and participating components. Never let one parsing layer observe a different **alg** than the verification layer.

### 6.3. Encoding and Structure

Verify:

- Standards-compliant Base64url decoding, not confused with standard Base64.
- Padding and invalid characters are handled per specification.
- UTF-8 and JSON syntax are strictly validated.
- Compact serialization has the exact expected number of segments.
- JWS/JWE JSON serialization has valid structure and required fields.
- NumericDate has a valid data type.
- No trailing data or out-of-profile parser ambiguity is accepted.

### 6.4. Unknown Header Parameters

The library must:

- Reject unsupported critical headers.
- Never silently ignore **crit**.
- Provide an API for the application to register handlers if extensions are genuinely required.
- Never process extensions before trust policy is established.
- Never allow non-essential headers to alter the trust source or algorithm.

## 7. Testability and Security Evidence

### 7.1. Standard Test Vectors

A quality library should have tests based on:

- JWS examples in RFC 7515.
- JWE examples in RFC 7516.
- JWK/JWKS and algorithms in RFC 7517/7518.
- JOSE Cookbook (RFC 7520).
- Relevant profiles such as RFC 9068 or RFC 9449 if the library claims support.

Test vectors prove certain baseline standards behaviors; they do not replace negative tests and integration testing.

### 7.2. Positive Tests

Verify valid tokens for each enabled algorithm/profile:

- Valid signature and intact payload.
- Well-formed JWK/JWKS.
- Key rotation during the overlap period.
- Valid JWE decryption and authentication tag.
- Claims have the right types and fall within permitted time windows.
- Interoperability with independent implementations.

### 7.3. Mandatory Negative Tests

| Category | Test Cases |
|---|---|
| Algorithm | none, out-of-allowlist algorithm, RS256/HS256 confusion, downgrade/fallback |
| Key | Wrong kty, too-weak key, wrong curve, private/public mismatch, inappropriate key_ops/use |
| Signature/MAC | Invalid signature, invalid MAC, modified signing input, invalid encoding |
| Claims | Wrong issuer/audience/type, invalid exp/nbf, missing required claim |
| Header | Unsupported crit, unknown kid, arbitrary jku/x5u, duplicate members |
| Serialization | Wrong segment count, invalid Base64url, malformed JSON, oversized segment |
| JWE | Invalid tag, wrong key management, corrupted ciphertext, zip/decompression abuse |
| JWKS | Duplicate kid keys, endpoint timeout, redirects, oversized response, stale cache |

The library must reject malformed or invalid tokens consistently and never allow unverified payloads to be treated as trusted data.

### 7.4. Fuzzing and Property-Based Testing

Fuzz the parser/serializer with:

- Malformed header and payload JSON.
- Empty, oversized, or wrongly encoded segments.
- Duplicate JSON members and Unicode edge cases.
- JWKs with missing, extra, or mistyped parameters.
- Random JWE ciphertexts/tags.
- Nested or detached payloads under supported profiles.

Property-based tests can check serialize/parse round-trips, cross-implementation consistency, and invariants such as "when verify fails, never return claims in a trusted state."

### 7.5. Differential and Interoperability Testing

Cross-check against at least one independent implementation and standard test vectors. Do not test only two versions of the same codebase, as they may share the same bug.

Differences to check:

- ECDSA signature encoding.
- Base64url handling.
- JSON duplicate members.
- NumericDate and leeway.
- JWK thumbprint.
- Critical headers.
- JWE key management/content encryption.

## 8. Maintenance Level and Vulnerability Response

### 8.1. Signs an Actively Maintained Project

Evaluate based on concrete evidence:

- Regular stable releases and changelogs.
- Active bug fixes, code reviews, and dependency updates.
- Clear maintainer or responsible organization.
- Version support policy and end-of-life schedule.
- Private security reporting channel.
- Verifiable security advisories or vulnerability response history.
- Migration guides when APIs or security behaviors change.

Download counts, stars, or rankings alone are insufficient proof of maintainability.

### 8.2. Vulnerability Handling Process

The library should publish:

- A security vulnerability reporting channel.
- A coordinated disclosure policy.
- Security advisories detailing impact scope and affected versions.
- Clear patches and upgrade instructions.
- Workaround information when a patch is not yet available.
- Support policy for older versions.

Do not demand that a project have "zero CVEs." A project with a history of vulnerabilities that are found, disclosed, and patched quickly can be more trustworthy than a project with no advisories simply because it lacks an intake process.

### 8.3. Bus Factor and Ownership

Check whether the project depends entirely on a single irreplaceable maintainer, has organizational backing, or has an independent review community. A low bus factor does not automatically disqualify a library, but requires a plan:

- Pin versions and manage dependencies.
- Monitor advisories.
- Maintain the capability to fork/patch internally if needed.
- Have a replacement roadmap if the project stops being maintained.

### 8.4. Versioning and Compatibility

Do not choose a library merely because it has the newest release. Verify:

- Supported versions for your system's runtime/platform.
- Compatible crypto backends and providers.
- Support for algorithms still permitted by policy.
- Patch schedule and support lifecycle.
- Breaking changes in APIs or default behaviors.
- Controlled upgrade and rollback capability.

Do not stay on an outdated version indefinitely just to avoid migration; weigh the risks of both upgrading and not upgrading.

## 9. Supply Chain and Package Trustworthiness

### 9.1. Release Source

Verify:

- The package is published from the official registry/repository.
- Namespace and package name are not vulnerable to lookalike/typosquatting confusion.
- Release artifacts have signatures/provenance when supported by the ecosystem.
- Checksums or signatures can be independently verified.
- Publishing permissions are protected and not reliant on a single easily compromised account.
- Repository, release tags, and artifacts have clear provenance links.

### 9.2. Dependency Tree

Evaluate transitive dependencies as well:

- Are there unnecessary or unmaintained dependencies?
- Are there outdated crypto backend libraries?
- Do any packages have unnecessary install/build-time script execution privileges?
- Are there known vulnerabilities in dependencies?
- Can you generate an SBOM and track advisories?
- Can a dependency be updated without altering JOSE semantics?

A solid JOSE library that depends on an outdated crypto backend still introduces risk to the application.

### 9.3. Secure Integration Practices

- Pin versions or use appropriate dependency locking mechanisms.
- Monitor security advisories for the package and its dependencies.
- Scan dependencies in CI/CD.
- Verify checksums/signatures/provenance where available.
- Restrict publishing permissions and dependency modification rights.
- Re-run positive/negative vectors after every upgrade.
- Record running library and crypto backend versions to aid incident investigation.

## 10. Integration and Operational Capabilities

### 10.1. Key Management Integration

If the system requires HSM/KMS, the library must support at least one of:

- Official provider/adapter support.
- Accepting key handles or external signing/decryption interfaces.
- Allowing the application to provide signer/verifier abstractions.
- Not requiring private keys to be exported to files or application memory.

If the library lacks direct KMS support, assess the cost of writing an adapter and whether the API allows signing/verifying without exposing private keys.

### 10.2. JWKS and Caching

Evaluate:

- Timeouts, retries, backoff, and circuit breakers in the resolver.
- Caching keys scoped by trusted issuer and JWKS URI.
- Configurable cache TTL.
- Refresh on unknown kid, subject to rate limiting.
- Preventing unbounded refreshes for every token carrying a random kid.
- Allowing emergency key blocks to override the cache.
- Metrics for cache hits/misses, refresh errors, and key rotation.

### 10.3. Observability Without Leaking Credentials

The library should provide useful errors and telemetry:

- Error codes distinguishing malformed token, invalid signature, unsupported algorithm, key not found, and claim validation failure.
- Never log raw JWTs, private keys, HMAC secrets, or sensitive plaintext.
- Ability to attach normalized request IDs/contract IDs/key IDs.
- Never include tokens in exception messages or default debug dumps.

### 10.4. Performance and Scalability

Benchmarks should measure realistic algorithms, key sizes, payloads, and workloads:

- Verify/sign throughput and latency.
- Per-request memory allocation.
- JWKS refresh/cache overhead.
- JWE encryption/decryption cost.
- Behavior under high concurrency.
- Latency when the crypto backend uses a remote HSM/KMS.

Performance is evaluated only after security and compatibility requirements are satisfied. Never accept weak verification settings just to increase throughput.

## 11. Questions to Ask When Evaluating a Library

| Topic | Question Requiring Evidence |
|---|---|
| Algorithms | Can an allowlist be pinned and out-of-policy alg headers rejected? |
| Key type | Does it prevent an RSA public key from being used as an HMAC secret? |
| Claims | Does verify check issuer/audience/exp/type, or only the signature? |
| Parser | Are there size limits, duplicate JSON handling, and malformed encoding checks? |
| Headers | How are unknown crit and URL key references handled? |
| JWK/JWKS | Are kty/use/key_ops checked and issuers namespaced? |
| JWE | Is the authentication tag verified and decompression bounded? |
| Crypto backend | Which backend implements primitives, and at what version? |
| Testing | Are there RFC test vectors, negative tests, fuzzing, and interop tests? |
| Maintenance | What are the release cadence, advisories, support policy, and maintainer ownership? |
| Supply chain | Are artifacts, dependency trees, provenance, and SBOMs controlled? |
| Operations | How are rotation, cache purge, error handling, and key compromise supported? |

## 12. Library Selection Scorecard

The scorecard below can be used to compare candidates. Scores support the decision; mandatory disqualifiers cannot be offset by high scores in other areas.

| Criterion | Suggested Weight | Evidence |
|---|---:|---|
| Secure-by-default API | 20% | Algorithm pinning, key type enforcement, fail-closed |
| Standards compliance and interoperability | 15% | RFC vectors, profile support, interop |
| Key/JWKS management | 15% | Typed keys, issuer namespace, rotation/cache |
| Parser hardening | 10% | Size limits, duplicate member behavior, malformed input tests |
| Security testing | 15% | Negative tests, fuzzing, regression suite |
| Maintenance/vulnerability response | 10% | Release cadence, advisories, maintainers |
| Supply chain | 5% | Provenance, dependency health, SBOM |
| Operations/integration | 5% | KMS/HSM, telemetry, diagnostics |
| Performance | 5% | Benchmarks on realistic workloads |

### 12.1. Disqualifying Criteria

Reject a library if any of the following cannot be mitigated:

- Unable to pin algorithms per contract.
- Uncontrolled algorithm fallback.
- Key-type confusion possible between HMAC and asymmetric signatures.
- Ignores unknown critical headers.
- Fails to verify the authentication tag when using JWE.
- No vulnerability handling process or unidentifiable release source.
- Unpatched critical security vulnerability with no viable mitigation.

### 12.2. Evidence to Record in the Selection Decision

Document:

- Exact package name, publisher, repository, and version.
- Crypto backend and version.
- RFCs/profiles in use.
- Tested algorithm/key-type configurations.
- Test vector and negative test results.
- Reviewed advisories/CVEs and remediation status.
- Dependencies/SBOM and provenance if available.
- Known limitations, workarounds, and upgrade plan.
- Owner responsible for monitoring the library post-integration.

Never record secrets, private keys, or real tokens in the evaluation record.

## 13. Proof of Concept Process Before Selection

A small POC should verify actual behavior, not just prove "it can sign and verify."

1. Parse valid JWS/JWE from standard test vectors.
2. Sign and verify using the algorithms/key types the system intends to use.
3. Send a token with an alg outside the allowlist and confirm rejection.
4. Test RS256/HS256 confusion using a test fixture and confirm no out-of-policy HMAC branch executes.
5. Verify issuer, audience, typ, exp, nbf, and required claims.
6. Test unknown kid, colliding kids across issuers, JWKS timeout, and rotation.
7. Test unsupported crit, duplicate JSON members, and oversized tokens.
8. If using JWE, test invalid tags, wrong keys, and decompression limits.
9. Run interoperability tests with an independent implementation.
10. Verify logging, exceptions, and telemetry do not leak tokens/keys.
11. Assess the dependency tree, release provenance, and advisory process.
12. Run benchmarks on realistic workloads after security checks pass.

### 13.1. Integration Pseudocode with Trust Boundaries

~~~text
validateIncomingToken(endpoint, compactToken):
    contract = trustedContracts.forEndpoint(endpoint)
    reject if contract does not exist

    parsedHeader = joseLibrary.parseHeader(compactToken)
    treat parsedHeader as untrusted

    reject if parsedHeader.alg not in contract.allowedAlgorithms
    reject if header contains unsupported critical parameter

    key = trustedKeyResolver.forIssuer(contract.issuer)
                         .find(parsedHeader.kid)
    reject if key does not exist or key type/purpose mismatches

    verified = joseLibrary.verifyUsingExactly(
        compactToken,
        contract.algorithm,
        key
    )
    reject if signature/MAC is invalid

    validate issuer, audience, token type, time, and required claims
    validate central status if contract requires it
    authorize principal against requested resource/action
    ACCEPT
~~~

This is conceptual pseudocode. Header parsing only returns untrusted data; never use that parsed output to grant permissions or pick an arbitrary trust source.

## 14. Library Acceptance Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| LIB01 | Valid JWS per RFC vector | Parses and verifies properly |
| LIB02 | Valid JWE per RFC vector | Decrypts and verifies tag properly |
| LIB03 | Algorithm outside allowlist | Rejected before verification |
| LIB04 | RS256 token switched to HS256 using public-key bytes as secret | Rejected; no key-type confusion |
| LIB05 | alg none | Rejected per profile |
| LIB06 | RSA key used for HMAC or vice versa | Rejected |
| LIB07 | JWK with wrong kty/use/key_ops/curve | Rejected |
| LIB08 | Unknown critical header | Rejected |
| LIB09 | jku/x5u pointing to URL outside trust configuration | Does not fetch arbitrary keys |
| LIB10 | Duplicate alg/iss/aud in JSON | Deterministic behavior, preferring rejection of ambiguity |
| LIB11 | Token exceeds size limit | Rejected cleanly |
| LIB12 | Malformed Base64url/UTF-8/JSON | Rejected |
| LIB13 | Wrong issuer or audience | Rejected |
| LIB14 | Invalid exp/nbf or missing required claim | Rejected per policy |
| LIB15 | Duplicate kid across two issuers | Resolver does not select the wrong issuer/key |
| LIB16 | JWKS timeout or unexpected redirect | Does not fall back to untrusted source |
| LIB17 | Normal key rotation | New and old tokens handled per overlap policy |
| LIB18 | Emergency key block | Cache does not resurrect blocked key |
| LIB19 | Invalid JWE authentication tag | Does not return plaintext |
| LIB20 | Oversized JWE compressed payload | Resource-limited |
| LIB21 | DER ECDSA signature instead of JOSE R\|\|S | Handled per profile format; rejects invalid encoding |
| LIB22 | Verification fails | Does not return claims in a trusted state |
| LIB23 | Logs/exceptions on invalid token | Does not leak raw token or key material |
| LIB24 | Interop with independent implementation | Results conform to standards/test vectors |
| LIB25 | Dependency has critical advisory | Evaluation process and patch/mitigation available |

## 15. Final Decision Checklist

**Use Case Fit**

- [ ] Accurately listed required JWS/JWE/JWK/JWT and profiles.
- [ ] Unnecessary algorithms or serializations are not enabled.
- [ ] Clearly defined what the library handles versus what the application validates.

**Cryptographic and API Security**

- [ ] Algorithms are pinned per contract; unverified alg is not trusted.
- [ ] Key type, key purpose, and algorithm are bound together.
- [ ] No fallback or algorithm confusion paths exist.
- [ ] Critical headers, key URLs, and token parsing are handled securely.
- [ ] JWE verifies authentication tags and enforces resource limits.
- [ ] APIs distinguish parse, verify, validate, and authorize.

**Testing**

- [ ] RFC test vectors and negative tests are present.
- [ ] Fuzzing/property tests or equivalent parser test evidence exists.
- [ ] Independent interoperability testing was performed.
- [ ] Regression tests cover known security flaws.
- [ ] POC tests JWKS rotation, caching, and failure behavior.

**Maintenance and Supply Chain**

- [ ] Responsible maintainer/organization exists.
- [ ] Releases, changelogs, and support policy exist.
- [ ] Security contact and advisory process exist.
- [ ] Crypto backend/dependencies are actively maintained.
- [ ] Package source and artifacts are verified.
- [ ] Monitoring, upgrade, and replacement plans exist.

**Operations**

- [ ] Integrates with key store/KMS/HSM as required.
- [ ] Appropriate cache/refresh/emergency key block support exists.
- [ ] Logs and telemetry do not leak tokens or keys.
- [ ] Assigned owner monitors advisories and upgrades.

**Key takeaway:** Selecting a JOSE library is a decision about trust boundaries and long-term maintainability. Demand evidence of secure-by-default APIs, algorithm/key binding, parser hardening, negative tests, interoperability, vulnerability handling, and package provenance. After selection, the application must still pin policies by issuer/profile, validate claims, and enforce resource permissions; never delegate the entire security decision to a single "verify JWT" call.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signature/MAC processing.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure and encryption.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key requirements.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT and registered claims.
- [RFC 7520 — Examples of Protecting Content Using JSON Object Signing and Encryption (JOSE)](https://www.rfc-editor.org/rfc/rfc7520): JOSE example set useful for interoperability testing.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): JWK thumbprint.
- [RFC 7797 — JSON Web Signature (JWS) Unencoded Payload Option](https://www.rfc-editor.org/rfc/rfc7797): Header b64 and unencoded payload.
- [RFC 8037 — CFRG Elliptic Curve Algorithms for JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Security best practices for handling JWTs.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): Application security verification requirements.
- [OpenSSF Scorecard](https://scorecard.dev/): Signals for evaluating software supply-chain security practices.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): Cryptographic key lifecycle management.
