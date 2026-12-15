# Valid Tokens by Each Supported Algorithm and Profile

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Security Testing. This article focuses on JWT testing independent of programming language, platform, or framework.

## 1. Objective: Proving the Right Algorithm and Token Profile Combinations Are Accepted

A JWT is only considered valid when it simultaneously satisfies the conditions of the algorithm, key, issuer, token profile, and usage context. A valid signature is an important condition, yet it is insufficient on its own to conclude that the token can be accepted.

For example, a JWS with a valid RS256 signature must still be rejected if the issuer is not in the trusted list, the public key does not belong to the JWKS bound to that issuer, the audience is not intended for the current resource server, the token is expired, the typ or claims do not match the token type expected by the endpoint, or the algorithm is not in the endpoint's policy.

The test suite must answer two questions:

1. For each algorithm the system claims to support, is a token signed properly with the appropriate key verified successfully?
2. For each supported token profile, is a token with the exact algorithm, headers, claims, and context specified by that profile accepted?

The testing scope is the **intersection between enabled algorithms and the profiles that permit those algorithms**. Not every algorithm is appropriate for every type of JWT.

## 2. Distinguishing Algorithms, Formats, and Token Profiles

| Concept | Example | What to Test |
| --- | --- | --- |
| Serialization | JWS Compact, JWE Compact, JWS JSON Serialization | Number of parts, encoding, structure, and parsing behavior |
| JWS signing algorithm | HS256, RS256, PS256, ES256, EdDSA | Signature, key type, algorithm parameters |
| JWE key management algorithm | RSA-OAEP-256, ECDH-ES, A256KW, dir | How the CEK is derived or distributed |
| JWE content encryption | A128GCM, A256GCM, A128CBC-HS256 | Encryption, IV, authentication tag, and decryption |
| Token profile | OAuth JWT Access Token, OIDC ID Token, DPoP Proof, JWT Client Assertion | Headers, required claims, audience, issuer, and context |
| Trust configuration | Issuer allowlist, JWKS, certificate trust, key binding | Whether the key truly belongs to a trusted issuer |

Do not write a generic "JWT signature valid" test and treat it as proof for every profile. Each profile must be tested with its corresponding validator and policy.

A token may be valid as a JWS yet wrong for the profile. For instance, a DPoP proof with a valid signature is not an access token; a valid ID Token is not automatically an authorized credential to send to an API.

## 3. Inventorying Actually Supported Algorithms

Before writing tests, identify the active configuration at each issuer, endpoint, and profile. The list of algorithms in a standard does not imply the system must implement all of them.

### 3.1. JWS Signing Algorithms

Common JWS algorithm families:

| Group | Common Values | Key Type | Key Test Points |
| --- | --- | --- | --- |
| HMAC | HS256, HS384, HS512 | Symmetric key, JWK kty is oct | Key length, byte representation, and MAC verification |
| RSA PKCS#1 v1.5 | RS256, RS384, RS512 | RSA | Modulus size and matching hash |
| RSA-PSS | PS256, PS384, PS512 | RSA | PSS padding, MGF1, and salt length |
| ECDSA | ES256, ES384, ES512 | EC | Matching curve and JOSE R \|\| S signature format |
| Edwards-curve | EdDSA | OKP, e.g. Ed25519/Ed448 if supported by library and profile | Matching curve, key type, and algorithm |

Some implementations may support additional registered algorithms or specialized profiles. Only include them in the matrix if the product actually enables them and has an explicit key policy.

Do not include the none algorithm in the security allowlist for access tokens, ID Tokens, or assertions requiring source authentication. Tests must prove that unsigned tokens are rejected at endpoints requiring authenticated JWS.

### 3.2. Binding Algorithms to Key Types

| Algorithm | Common Key Type/JWK | Critical Constraints |
| --- | --- | --- |
| HS256/HS384/HS512 | kty=oct | Secret key has sufficient length per algorithm requirements |
| RS256/RS384/RS512 | kty=RSA | RSA modulus meets threshold; use public key only for verification |
| PS256/PS384/PS512 | kty=RSA | Valid RSA-PSS parameters per JWA |
| ES256 | kty=EC, crv=P-256 | Do not confuse with P-384/P-521 |
| ES384 | kty=EC, crv=P-384 | Matching curve and signature length |
| ES512 | kty=EC, crv=P-521 | Matching P-521 curve, do not confuse with P-512 |
| EdDSA | kty=OKP, profile-supported curve | Key curve and algorithm must be compatible |

Test both matching and mismatched key types. For example, HS256 must not be verified using the raw bytes of an RSA public key, nor should an arbitrary EC key be accepted for ES256.

### 3.3. Cryptographic Constraints Required in Tests

- For HS256/384/512, the key must meet the minimum length per RFC 7518, at least equal to the hash output length: 256, 384, or 512 bits respectively. Test both keys at the threshold and shorter keys.
- For RS256/384/512 and PS256/384/512, RFC 7518 requires an RSA key with at least a 2048-bit modulus. Do not use weak keys in positive acceptance fixtures.
- For PS256/384/512, verify exact RSA-PSS, hash, and MGF1 pairing; salt length per JWA must equal the hash output length.
- For ES256/384/512, verify the matching P-256/P-384/P-521 curve. JWS represents ECDSA signatures as the concatenation of two fixed-length integers R || S; do not confuse with the ASN.1 DER signature common in some cryptographic APIs.
- For EdDSA, verify the exact OKP curve and library support. Do not infer that all EdDSA variants are supported solely because the algorithm is named EdDSA.
- For all groups, verify signatures with the corresponding public key and ensure private keys never appear in public JWKS or logs.

## 4. Algorithm × Profile Matrix

The matrix is the centerpiece of the test suite. Populate it from the actual configuration rather than inferring solely from library capabilities.

Illustrative example:

| Token profile | HS256 | RS256 | PS256 | ES256 | EdDSA |
| --- | --- | --- | --- | --- | --- |
| OAuth JWT Access Token | Policy/client dependent | Enabled | Enabled if configured | Enabled if configured | Enabled if configured |
| OIDC ID Token | Per OP/client rules | Enabled per config | Per config | Per config | Per config |
| DPoP Proof | Do not use HMAC | Per profile asymmetric allowlist | Per asymmetric allowlist | May be supported | May be supported |
| JWT Client Assertion | Per client type and policy | May be supported | May be supported | May be supported | May be supported |
| JWT Bearer Assertion | Per trust agreement | May be supported | May be supported | May be supported | May be supported |

The cells in this example do not claim that every profile must support those algorithms. DPoP requires proofs to be signed with an asymmetric algorithm per the profile; never use HS256 to create DPoP proofs. OAuth JWT Access Tokens may use multiple algorithms depending on issuer/resource server configuration, but the verifier must enforce an agreed allowlist.

Each cell should be explicitly classified:

- SUPPORTED: the endpoint and profile accept this algorithm;
- NOT_CONFIGURED: the system does not enable this algorithm;
- FORBIDDEN_BY_PROFILE: the library may understand the algorithm, but the profile forbids it;
- LEGACY_MIGRATION: accepted only during a time-bounded transition period with a dedicated policy.

Never let an algorithm supported by the library automatically become an algorithm accepted by the endpoint.

## 5. Identifying Token Profiles to Test

### 5.1. OAuth JWT Access Token

If the system implements the JWT Access Token Profile per RFC 9068, tests must verify the profile's requirements, including:

- Appropriate JOSE header typ, typically at+jwt per the profile;
- iss matching the authorization server;
- aud containing the intended resource server;
- valid exp;
- valid iat;
- sub matching the profile's semantics;
- client_id identifying the client;
- jti identifying the token;
- scope/authorization claims processed according to policy.

RFC 9068 requires core profile claims such as iss, exp, aud, sub, client_id, iat, and jti. Tests must use the exact profile version and policy the system claims to implement. Do not apply access token rules to ID Tokens.

### 5.2. OpenID Connect ID Token

For ID Tokens, test according to OIDC Core and the corresponding Authentication Request:

- iss must match the trusted OpenID Provider;
- sub must have a valid value;
- aud must contain the expected Client ID;
- exp and iat must be valid;
- verify azp per the rules when multiple audiences are present or when the claim appears;
- if the request sent nonce, the ID Token must contain and match nonce;
- if the request sent max_age, validate auth_time;
- verify at_hash or c_hash when required by the flow;
- verify the signature using an algorithm published by the OP and permitted by the client.

Do not accept an ID Token solely because its signature is valid. An ID Token issued for another client or another Authentication Request must be rejected.

### 5.3. DPoP Proof JWT

DPoP proofs have a dedicated profile. Valid-token tests must check:

- JOSE typ matches dpop+jwt;
- asymmetric algorithm is in the DPoP allowlist;
- jwk header contains a valid public key and no private material;
- proof signature verifies with that public JWK;
- htm claim matches the HTTP method;
- htu claim matches the target URI per RFC 9449 normalization rules;
- iat claim falls within the allowed age window;
- jti claim is unique and processed per replay policy;
- ath matches the access token when required by DPoP rules;
- nonce matches the server challenge if the server required one;
- DPoP-bound access token has cnf.jkt matching the thumbprint of the public key in the proof.

The embedded JWK in a DPoP proof is an intentional exception. Do not reuse this exception to accept embedded JWKs as a trust anchor for regular access tokens or ID Tokens.

### 5.4. JWT Client Assertion and JWT Bearer Assertion

If RFC 7523 is supported, distinguish two ways JWTs are used:

- Client Authentication using JWT Bearer Client Assertion;
- JWT Bearer Authorization Grant.

Tests must verify iss, sub, aud, exp, and other constraints according to the exact assertion type. For a client assertion, iss and sub are typically bound to the client per the profile; audience must target the authorization server/token endpoint. Used assertions should be handled per replay policy, usually using jti and a time window.

Do not share the same validator for client assertions, access tokens, and ID Tokens merely because all of them are JWTs. The same signature may be cryptographically valid yet belong to the wrong credential type.

### 5.5. Internal or Custom Profiles

If the system uses internal JWTs, document:

- issuer and key source;
- audience/resource;
- typ or token purpose;
- allowed algorithms and key types;
- required claims and optional claims;
- lifetime and clock skew;
- semantics of subject, client, tenant, and scope;
- replay, revocation, and key rotation rules;
- which endpoints are allowed to accept the profile.

Tests must treat custom profiles as explicit contracts rather than relying on "generic JWT" handling or implicit assumptions.

## 6. Creating Valid Fixtures for Each Algorithm

### 6.1. Using Dedicated Test Keys

Create a dedicated set of test keys for the test suite:

- random HMAC keys of sufficient length;
- RSA keys meeting minimum policy size;
- EC keys with the exact curve for ES256/384/512;
- OKP keys with the exact curve if EdDSA is enabled;
- private keys kept only inside test signers/fixtures;
- public keys placed in the corresponding test JWKS;
- each test issuer fixture given its own namespace and kid.

Never use production private signing keys in unit tests, CI, documentation examples, or repositories. Test keys must be generated and managed independently of production environments.

### 6.2. Fixtures Should Include Metadata

A fixture can be described as:

~~~yaml
fixture_id: access-token-rs256-valid
profile: oauth-jwt-access-token
issuer: https://issuer.test.example
audience:
  - https://orders.test.example
algorithm: RS256
key_id: test-rsa-2026-a
key_type: RSA
claims:
  iss: https://issuer.test.example
  sub: user-123
  aud: https://orders.test.example
  client_id: portal-test
  iat: 1900000000
  exp: 1900000300
  jti: test-jti-001
expected_result: ACCEPT
~~~

This metadata is an illustrative fixture description, not a real token. Timestamps in fixtures must be evaluated against a fixed test clock or generated relative to the test clock; avoid fixed timestamps that expire when the suite runs in the future.

### 6.3. Fixtures Should Not Depend on a Single Library

If the same library both signs and verifies tokens, a shared bug in serialization or encoding may allow tests to pass anyway.

Combine:

- known-answer test vectors from RFCs or trusted conformance suites;
- tokens generated by an independent implementation;
- tokens generated by the test signer and checked by the system's verifier;
- tokens issued by the system and checked by an independent verifier;
- fixtures stored with algorithm/profile/key ID metadata;
- interoperability tests between implementations supporting the same profile.

Never use production tokens or real user data as fixtures.

## 7. Positive Testing for Each JWS Algorithm

Each enabled algorithm needs at least one valid test token with the proper key type and an authorizing profile.

| Test ID | Token Generated With | Success Check |
| --- | --- | --- |
| JWS-HS256 | HMAC SHA-256 with sufficient-length secret | MAC valid and profile accepts HS256 |
| JWS-HS384 | HMAC SHA-384 with sufficient-length secret | MAC valid and profile accepts HS384 |
| JWS-HS512 | HMAC SHA-512 with sufficient-length secret | MAC valid and profile accepts HS512 |
| JWS-RS256 | RSA PKCS#1 v1.5 + SHA-256 | Signature valid with trusted RSA public key |
| JWS-RS384 | RSA PKCS#1 v1.5 + SHA-384 | Signature valid with trusted RSA public key |
| JWS-RS512 | RSA PKCS#1 v1.5 + SHA-512 | Signature valid with trusted RSA public key |
| JWS-PS256 | RSA-PSS + SHA-256 | PSS parameters and signature valid |
| JWS-PS384 | RSA-PSS + SHA-384 | PSS parameters and signature valid |
| JWS-PS512 | RSA-PSS + SHA-512 | PSS parameters and signature valid |
| JWS-ES256 | ECDSA P-256 + SHA-256 | Curve matches and JOSE R\|\|S signature valid |
| JWS-ES384 | ECDSA P-384 + SHA-384 | Curve matches and JOSE R\|\|S signature valid |
| JWS-ES512 | ECDSA P-521 + SHA-512 | Curve matches and JOSE R\|\|S signature valid |
| JWS-EdDSA | EdDSA with supported OKP curve | Signature and key curve valid |

Run only the rows configured as supported. For unsupported rows, write explicit rejection tests rather than skipping silently without results.

For each positive test, verify not only the ACCEPT result, but also the exact issuer/key source, selected algorithm, key ID, token profile, claim types, audience, and timestamps. Confirm there are no unexpected warnings or fallbacks and no outbound fetches to URLs supplied by the token.

## 8. Testing JWE if Encrypted Tokens Are Supported

JWE has two algorithm axes:

- alg: algorithm for managing or distributing the Content Encryption Key (CEK);
- enc: algorithm for encrypting the content.

Do not conflate JWE alg with JWS signing alg. A valid JWE requires both a key management algorithm and a content encryption algorithm permitted by the profile.

| Axis | Example | What to Test |
| --- | --- | --- |
| Key management | dir | Direct CEK has exact required size and meets key policy |
| Key management | RSA-OAEP-256 | RSA key and OAEP hash/parameters match |
| Key management | ECDH-ES | Curve, ephemeral key, and derivation context |
| Key management | A256KW | AES key wrap with exact key size |
| Content encryption | A128GCM, A256GCM | Key, IV, authentication tag, and decryption |
| Content encryption | A128CBC-HS256 | Key size, MAC, and padding per JWA |

Positive JWE tests should:

1. Construct a JWE using an enabled alg/enc combination.
2. Use a key of the right type, size, and trusted source.
3. Decrypt successfully.
4. Verify the authentication tag and integrity.
5. Parse the plaintext according to the inner token profile.
6. If it is a nested JWT, verify the inner JWT layer per its dedicated policy.
7. Never treat successful decryption as proof of issuer authentication if the inner payload lacks a signature or equivalent source authentication mechanism.

If JWE is not supported, state clearly that the test scope covers JWS only; do not assume every JWT must be encrypted.

## 9. Testing Valid Tokens by Profile

Alongside algorithms, each profile needs its own positive fixtures.

| Profile | Valid Fixture Must Prove |
| --- | --- |
| OAuth JWT Access Token | typ, issuer, audience, claims per RFC 9068, and scope/resource policy |
| OIDC ID Token | OIDC claims, client audience, nonce if sent, and flow constraints |
| DPoP Proof | typ, asymmetric key, htm, htu, iat, jti, nonce/ath when applicable, and key binding |
| JWT Client Assertion | Client identity, token endpoint audience, lifetime, and replay policy |
| JWT Bearer Assertion | Issuer/subject/audience and authorization grant policy |
| Internal JWT | Internal profile contract, token purpose, key source, and specified claims |

Profile tests must prove that the right token type is accepted at the right endpoint. The same token should be rejected at an endpoint expecting a different profile if the profiles are incompatible.

For example:

- A valid ID Token at an OIDC client must not be automatically accepted as an access token at the Orders API.
- A valid access token must not be accepted as an ID Token to establish a login session.
- A valid DPoP proof must not be accepted in place of an access token.
- A valid client assertion for the token endpoint must not be usable as a bearer credential to call a resource server.

## 10. Testing Profile Headers and Claims

### 10.1. Protected Header

For each fixture, verify the required header fields:

- alg belongs to the profile/endpoint allowlist;
- kid selects the right key in the issuer's JWKS;
- typ matches when required by the profile;
- crit contains only extensions understood and supported by the verifier;
- cty matches if nested JWTs are used;
- jwk, jku, x5u, x5c are handled according to profile policy;
- no unexpected algorithm or key type substitution occurs.

Not every profile requires kid if the profile allows another key selection method. However, when multiple keys or key rotation exist, tests must prove that key selection is unambiguous.

### 10.2. Claims and Data Types

Claim tests must go beyond presence/absence checks. Verify data types, semantics, and relationships between claims.

| Claim | What to Test |
| --- | --- |
| iss | Exact string matching trusted issuer |
| sub | Type and semantics matching profile |
| aud | String or array per JWT containing expected recipient |
| exp | Valid NumericDate and still within validity period |
| iat | Valid NumericDate, within policy bounds |
| nbf | If present, token is not used before allowed time |
| jti | Present when profile requires; uniqueness/replay policy |
| scope / roles | Format and permissions within policy scope |
| client_id | Matches client per profile |
| nonce | Matches transaction if sent in request |
| auth_time | Present and satisfies max_age when required |
| acr / amr | Semantics and allowlist per issuer/policy |
| cnf | Key binding matches sender-constrained token |

Do not perform arbitrary type coercion, such as accepting exp as a numeric string if the profile requires NumericDate as a number. Never turn a missing claim into a default value to let a token pass validation.

## 11. Testing Key Sources and Key Rotation

A valid test token must be verified with a key from a trusted source. Tests should cover:

- the public key corresponding to the private key that signed the fixture;
- exact unique kid match in the issuer's JWKS;
- compatible JWK kty, use, key_ops, alg, crv, and key size;
- JWKS cache namespaced by issuer;
- new key published before the issuer starts signing with it;
- during the overlap window, both old and new keys are accepted per policy;
- after the old key is removed and the transition period ends, tokens using the old key are rejected;
- unknown kid can trigger a rate-limited refresh from the configured JWKS URI;
- no fallback to embedded JWK or arbitrary jku.

A valid fixture signed with test key A must be rejected when the verifier is configured to trust only issuer/key set B, even though the algorithm and signature are valid for key A.

## 12. Testing Time and Validity Boundaries

Use a controllable clock in tests to avoid depending on real wall time. Different profiles may define different TTLs and leeway values.

Positive cases:

- exp in the future within the profile TTL limit;
- valid iat not exceeding the age limit;
- nbf reached or omitted if not required by the profile;
- timestamps within allowed clock skew;
- auth_time satisfies max_age for OIDC;
- DPoP proof has iat within the allowed window.

Boundary cases to test for rejection:

- token expired immediately before verification time;
- iat in the future beyond leeway;
- nbf in the future;
- TTL exceeding profile limit;
- wrong-type or invalid exp;
- auth_time too old;
- proof too old or expired nonce.

Do not use one wide leeway for every profile simply to reduce test failures. Leeway must be an explicit policy consistent across verifiers.

## 13. Interoperability Testing and Known-Answer Vectors

A good test suite proves more than self-compatibility within a single implementation.

### 13.1. Known-Answer Tests

Use published vectors or trusted test vector suites for each algorithm. Verify exact signing input bytes, protected header and payload bytes, public key/secret fixture, expected signature, verification result, and failure when flipping a single byte in the signing input or signature.

For randomized algorithms like RSA-PSS or non-deterministic ECDSA implementations, generated signatures do not necessarily match the vector byte-for-byte. Instead, verify using the fixed known-answer signature and test standard signer/verifier compatibility.

### 13.2. Testing Two Independent Implementations

Whenever possible, generate fixtures with implementation A and verify with implementation B. Then generate tokens with implementation B and verify with implementation A.

This uncovers signature encoding bugs, confusion between ECDSA DER and JOSE R||S, wrong PSS salt length, Base64URL or NumericDate parsing issues, differences in typ, aud, or claim semantics, and acceptance of incompatible extensions.

### 13.3. Versioned Test Vectors

Each fixture should include ID and version, profile, algorithm, kid and key type, creation timestamp, vector source, expected result, rationale for the expected result, and a hash of the fixture file if integrity assurance is needed.

When standards or policies change, create a new fixture version and keep history so it is clear why a test began passing or failing.

## 14. Pseudocode for Running the Test Matrix

~~~text
for each profile in configuredProfiles:
    policy = loadValidationPolicy(profile)

    for each algorithm in policy.allowedAlgorithms:
        fixture = fixtureCatalog.find(
            profile = profile.name,
            algorithm = algorithm,
            status = "valid"
        )

        require fixture exists
        require fixture.keyType matches algorithm
        require fixture.issuer is trusted for profile
        require fixture.audience matches test endpoint

        result = verifier.verify(
            token = fixture.token,
            profile = profile,
            clock = fixedTestClock
        )

        assert result.accepted
        assert result.algorithm == algorithm
        assert result.keyId == fixture.keyId
        assert result.profile == profile.name
        assert result.issuer == fixture.issuer
        assert result.audience contains fixture.expectedAudience
~~~

This pseudocode illustrates how to structure the test suite. configuredProfiles and allowedAlgorithms must come from actual policy or independent test configuration; never derive the list of accepted algorithms from the token's header alg.

A result matrix can store:

~~~json
{
  "profile": "oauth-jwt-access-token",
  "algorithm": "PS256",
  "fixture": "access-ps256-valid-v1",
  "key_id": "test-pss-2026-a",
  "expected": "ACCEPT",
  "actual": "ACCEPT",
  "signature": "PASS",
  "claims": "PASS",
  "issuer": "PASS",
  "audience": "PASS",
  "time": "PASS"
}
~~~

Never include raw tokens, secrets, or private keys in test reports. Fixture IDs and metadata are sufficient for traceability.

## 15. Rejection Tests to Confirm Support Boundaries

Alongside positive tests, negative tests are required to prove that endpoints accept only the declared set:

| Case | Expected Result |
| --- | --- |
| Algorithm not in allowlist | Reject |
| alg=none at an endpoint requiring a signature | Reject |
| HS token verified with an RSA public key or vice versa | Reject |
| ECDSA curve does not match algorithm | Reject |
| RSA key below policy threshold | Reject |
| HMAC secret shorter than required | Reject |
| PS256 using wrong PSS parameters | Reject |
| ECDSA signature using wrong encoding | Reject |
| Signature modified by a single byte | Reject |
| Non-existent or ambiguous kid | Reject |
| Key belonging to a different issuer | Reject |
| Wrong iss or aud | Reject |
| Valid signature but wrong typ/profile | Reject |
| Required claim missing or wrong type | Reject |
| Token expired or nbf not yet reached | Reject |
| ID Token nonce mismatch | Reject |
| DPoP proof using HMAC or wrong key binding | Reject |
| Access token used in place of ID Token or assertion | Reject |
| JWE using unsupported alg/enc combination | Reject |

Negative tests do not replace positive tests. A validator that rejects every token passes all negative tests yet fails to function. Both sides must be verified: valid tokens are accepted, out-of-policy tokens are rejected.

## 16. Testing Configuration and Policy Changes

Supported algorithms may change by environment or key transition phases. Tests must detect unexpected configurations:

- production enables only approved algorithms;
- test/staging may use separate fixtures without widening production policy;
- no silent fallback to weaker algorithms;
- profile configuration cannot be overridden by token headers;
- allowlist changes undergo test review and regression checks;
- key rotation does not cause the validator to try every algorithm or every issuer;
- upgrading libraries does not automatically enable new algorithms;
- algorithm configurations of issuer and resource server do not drift apart.

When migrating from an old algorithm to a new one, define start/end times for accepting each token type. Test both the overlap period and the state after retiring the old algorithm. Never leave legacy support enabled indefinitely.

## 17. Performance and Fault-Tolerance Testing

Algorithm-specific validity testing should also measure cost and behavior when external dependencies fail:

- throughput and latency per algorithm;
- maximum allowed key and token sizes;
- JWKS cache hit/miss behavior;
- initial burst of requests right after key rotation;
- unknown kid does not trigger a JWKS refresh storm;
- JWKS endpoint timeout or malformed response;
- verifier does not use stale keys beyond policy;
- memory/CPU when parsing many tokens or large payloads;
- behavior when the clock source or key store is unavailable.

Never log tokens in benchmark logs. Use synthetic fixtures, request IDs, and profile/algorithm labels. Avoid high-cardinality metric labels such as kid, jti, subject, or token fingerprints.

## 18. Common Testing Mistakes

- Testing only one default algorithm and assuming others also work.
- Testing only with the same library signing and verifying.
- Creating tokens with valid signatures but wrong claims/profiles and treating them as positive fixtures.
- Reusing one key across multiple incompatible algorithms.
- Not checking HMAC key length or RSA modulus size.
- Not checking the exact ECDSA curve.
- Not checking JOSE R||S encoding.
- Not checking PSS salt length and MGF1.
- Confusing JWS alg with JWE alg/enc.
- Using the same validator for ID Tokens, access tokens, DPoP proofs, and assertions.
- Not checking typ, issuer, audience, or key source.
- Testing only fresh tokens while ignoring key rotation and overlap.
- Using fixed timestamps that expire when fixtures run at a later date.
- Not checking clock skew at boundaries.
- Allowing newly supported algorithms to become enabled automatically after a library upgrade.
- Not storing fixture metadata, leaving it unclear what the test proved.

## 19. Suite Completion Checklist

**Scope and policy:**

- [ ] Inventory of actually enabled JWS/JWE algorithms exists.
- [ ] Inventory of token profiles and corresponding endpoints exists.
- [ ] Algorithm × profile matrix exists.
- [ ] Each supported combination has a positive fixture.
- [ ] Unsupported combinations have negative tests.

**Algorithms and keys:**

- [ ] HS keys have sufficient length.
- [ ] RSA keys meet size thresholds.
- [ ] PS parameters conform to JWA.
- [ ] ES curves and R||S encoding are verified.
- [ ] EdDSA curve/key type is verified.
- [ ] JWK kty, use, key_ops, alg, crv are validated.
- [ ] Keys are not misused across algorithms or issuers.

**Token profiles:**

- [ ] Access Token Profile tested per RFC 9068 if implemented.
- [ ] ID Token tested per OIDC Core.
- [ ] DPoP proof tested per RFC 9449.
- [ ] Client/bearer assertions tested per RFC 7523 if supported.
- [ ] Internal profiles have explicit header/claim contracts.
- [ ] Tokens with valid signatures but wrong profiles are rejected.

**Quality and operations:**

- [ ] Known-answer vectors and independent implementations are used.
- [ ] Fixed clock is used for time-based tests.
- [ ] Key rotation and unknown kid tests exist.
- [ ] Performance, JWKS outage, and refresh storm tests exist.
- [ ] Test reports contain no raw tokens or key material.
- [ ] Results record fixture, profile, algorithm, and reason code.

## 20. References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure and signatures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWE structure and encryption processing.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key attributes.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms, key sizes, and signature encoding.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): JWK identification by thumbprint.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA and OKP algorithms in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, issuer/audience validation, and token profile separation.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token and flow-specific verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof JWT and key binding.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertions for OAuth.

**Remember:** a complete test suite must prove that each enabled algorithm works with the right key type and each token profile is accepted with the exact headers, claims, issuer, audience, and timestamps. Test using an algorithm × profile matrix, use independent fixtures and known-answer vectors, verify key rotation and cryptographic boundaries, and explicitly reject any combination not permitted by policy.
