# Validating Algorithm, Key Type, and Key Source

## 1. Three Questions That Must Be Answered Before Using a Key

When verifying a JSON Web Token (JWT), finding a key whose identifier matches the **kid** field is not sufficient to use that key. The recipient must determine simultaneously:

1. **Which algorithm is allowed?** Is the algorithm in the JOSE header permitted by the policy for the endpoint, issuer, and token profile?
2. **Is the key the right type and strong enough?** Are the key type, size, curve, usage, and metadata compatible with the algorithm?
3. **Is the key source trustworthy?** Does the key come from managed configuration, a JWKS bound to the issuer, a secret store, or a certificate chain verified against a known trust anchor?

These three questions form a chain of control. A valid algorithm with an incompatible key must still be rejected. A well-formed key from a token-specified source must not be trusted. A trusted key source with an out-of-allowlist algorithm cannot be used either.

The starting point is always **the validation policy configured from trusted context**. Headers and metadata carried by the token only help match and select candidates within that boundary. They must never generate algorithm lists, expand key sources, or alter key usage.

This material belongs to the Token Verification chapter of the Security - JSON Web Token (JWT) module and applies to JWT/JOSE security generally, independent of programming language or framework.

## 2. Constraining Algorithms with an Allowlist

The **alg** field in a JWS header indicates the signature algorithm declared by the token. In JWE, **alg** indicates the key management or content key establishment algorithm, while **enc** indicates the content encryption algorithm. The recipient must interpret semantics accurately according to the JOSE type being processed.

Do not let the token choose permitted algorithms. An endpoint should have a small, explicit allowlist bound to the issuer/token profile. For example:

~~~yaml
signedJwtPolicy:
  issuer: https://identity.example.org/
  tokenProfile: access-token
  allowedAlgorithms:
    - RS256
  requiredKeyType: RSA
  minimumRsaBits: 2048
~~~

This is an illustrative configuration, not a standard syntax. A system may use other algorithms if required by its profile and key model, but must explicitly define which algorithms are accepted and their corresponding key types.

### 2.1. Rejecting Out-of-Policy Algorithms

If the policy permits only RS256:

- Header has **alg = RS256**: proceed to check a compatible RSA key and verify the signature.
- Header has **alg = HS256**: reject; do not reinterpret an RSA public key as an HMAC secret.
- Header has **alg = none**: reject in profiles requiring signatures.
- Header is missing alg, has the wrong type, or names an unsupported algorithm: reject.

Do not try multiple algorithms sequentially until one verification succeeds. That widens the attack surface and can cause algorithm confusion or downgrade flaws. If an algorithm or library encounters an error, never automatically switch to a weaker algorithm.

### 2.2. Distinguishing Algorithm Name from Execution Configuration

The algorithm name is part of the JOSE contract, but the right name alone does not guarantee right execution. The verifier must use a standards-compliant implementation, including mandatory parameters such as:

- RSA-PSS (PS256, PS384, PS512): hash, MGF1, and salt length must conform to JWA requirements.
- ECDSA (ES256, ES384, ES512): curve and signature format must match the corresponding algorithm.
- EdDSA: Edwards curve type and key format must be supported by the profile.
- HMAC (HS256, HS384, HS512): secret length must suffice for the algorithm; do not use user passwords or predictable strings as keys.

Do not implement cryptographic primitives from examples. Use a vetted JOSE/crypto library and configure the allowlist and parameters accurately.

## 3. Separating JWS and JWE Policies

JWS and JWE both use JOSE headers, but their cryptographic goals differ. Do not apply the same interpretation of alg to both.

| Component | JWS | JWE |
| --- | --- | --- |
| Goal | Protect integrity and authenticate signing source by key | Protect confidentiality and content integrity via authenticated encryption |
| alg | Signature/MAC algorithm | Key management or key establishment algorithm |
| enc | Unused | Content encryption algorithm |
| Typical key | Public key for asymmetric verification or shared secret for HMAC | Private key/secret for decryption or key agreement per algorithm |
| Proof | Signature or MAC | Authentication tag and authenticated decryption result |
| Trust question | Who is authorized to sign with this key? | Who can produce/decrypt the content, and does the contract independently prove the issuer? |

A JWE can be created by anyone capable of encrypting with the recipient's public key. Therefore, successful JWE decryption does not necessarily prove the content was issued by a specific issuer. If issuer authentication is needed, the profile can require an inner JWS signature (nested JWT) or a separate source authentication mechanism.

### 3.1. JWE Policy Must Check Both alg and enc

For example, a JWE policy might permit only one algorithm pair:

~~~yaml
encryptedJwtPolicy:
  allowedKeyManagementAlgorithms:
    - RSA-OAEP-256
  allowedContentEncryptionAlgorithms:
    - A256GCM
  requiredRecipientKeyType: RSA
  requireAuthenticatedEncryption: true
~~~

Do not check enc while ignoring alg or vice versa. The algorithm pair must be compatible with the key type, key distribution method, and defined profile. If the header requests a key management or content encryption algorithm outside the allowlist, reject before performing cryptographic operations.

## 4. Selecting a Key Type Compatible with the Algorithm

Each JOSE algorithm requires a specific key type and parameters. The verifier must check the key after lookup, even when kid matches.

| Algorithm | Key type | Key constraints |
| --- | --- | --- |
| RS256, RS384, RS512 | RSA | Valid RSA public key, sufficiently large modulus, valid exponent |
| PS256, PS384, PS512 | RSA | Sufficiently strong RSA key and standard PSS parameters |
| ES256 | EC | P-256 curve |
| ES384 | EC | P-384 curve |
| ES512 | EC | P-521 curve |
| EdDSA | OKP | Edwards curve supported by algorithm/profile, e.g., Ed25519 or Ed448 |
| HS256, HS384, HS512 | oct (symmetric secret) | Secret with sufficient entropy and length; managed as a secret |

The table lists common groups, not a default permitted list. A system may support a subset appropriate to its environment and library.

### 4.1. RSA

An RSA JWK represents a public key via components such as **n** (modulus) and **e** (public exponent). The verifier must check:

- n and e are present, properly typed as Base64URLUInt, and decode to valid positive integers.
- Modulus meets the minimum size per algorithm and policy; for common JOSE RSA algorithms under RFC 7518, the minimum requirement is 2048 bits.
- Public exponent is valid and does not create a weak or incompatible configuration.
- Key contains only public components in a public JWKS source; no private exponent or private parameters exposed.
- Never use an RSA public key as an HMAC secret.

For RSA-PSS, the library must apply the exact JWA hash/MGF1/salt parameters. Do not substitute arbitrary PSS configurations merely because the algorithm name starts with PS.

### 4.2. Elliptic Curve (EC)

An EC JWK typically has **crv**, **x**, and **y**. The verifier must check:

- Curve is in the list supported by the algorithm/profile.
- Coordinates x/y have the right length and format.
- Public point lies on the curve and is not an invalid point per library/standard requirements.
- Curve matches the exact algorithm: e.g., ES256 requires P-256—do not use P-384 simply because it is also EC.
- Reject private parameter d in a public JWKS.

Never automatically convert or guess curves based on coordinate length. The crv attribute must be checked explicitly.

### 4.3. OKP and EdDSA

**OKP** JWKs can be used for Edwards curves. Fields typically include **crv** and **x** for the public key; **d** is private key material.

Accept only curves supported by the profile and library, such as Ed25519 or Ed448 per their respective specifications. Do not infer that every OKP uses EdDSA or that every EdDSA algorithm accepts every curve.

### 4.4. HMAC Symmetric Keys

**oct** JWKs store the secret in the **k** field. This is sensitive key material and must not be published in a public JWKS.

HMAC key length must be at least the hash output length required by JWA: HS256 needs at least 256 bits, HS384 at least 384 bits, and HS512 at least 512 bits. Keys must be generated using a suitable cryptographic random source, not password strings or predictable values.

HMAC has the property that every party holding the shared secret can generate a valid MAC. Thus, if multiple resource servers share a secret, every server can sign tokens with that secret. Consider blast radius, secret distribution, and access privileges. In systems with multiple independent verifiers, asymmetric signatures generally separate the issuer's signing authority from the resource server's verification authority.

## 5. Checking JWK Metadata

A JWK may contain metadata fields that restrict key usage. These fields do not replace checking the key material itself, but must be checked when present and per profile.

| JWK field | Meaning | Verification rule |
| --- | --- | --- |
| **kty** | Key type | Must be compatible with algorithm and key material |
| **kid** | Key identifier | Match within the right issuer's key set; not proof of trust |
| **use** | General intended use, e.g., sig or enc | If present, must suit operation; never use sig key for enc against policy |
| **key_ops** | Permitted operations on the key | If present, must allow needed operation, e.g., verify or decrypt |
| **alg** | Intended algorithm for the key | If present, must match the algorithm in policy |
| **crv** | Curve for EC/OKP | Must be supported and match algorithm |
| **n**, **e** | RSA public components | Must be valid and meet size requirement |
| **x**, **y** | EC coordinates or OKP public coordinate | Must match format, length, and curve |
| **d**, **p**, **q**, **dp**, **dq**, **qi**, **k** | Private or secret components depending on key type | Must not appear in public JWKS; store only in appropriate secret storage |

### 5.1. use and key_ops Must Be Consistent

The **use** field is typically sig for signature or enc for encryption. **key_ops** describes allowed operations such as sign, verify, encrypt, decrypt, wrapKey, unwrapKey, deriveKey, or deriveBits.

If a JWK contains both use and key_ops, they must be consistent. For example:

- JWS verification requires a key capable of verify; if use is present, use must be consistent with sig.
- JWE decryption requires a key capable of decrypt or the corresponding key management operation; if use is present, use must be consistent with enc.
- A key marked only encrypt cannot be used for decrypt.
- A key marked only sign cannot be used for verify if metadata restricts operations and the profile requires checking it.

Metadata may be absent in a valid JWK; in that case, policy must still dictate how the key is used. Never infer that all operations are permitted simply because use or key_ops is absent.

### 5.2. Prevent Unintended Multi-Role Key Usage

A key might be configured for multiple operations in some systems, but sharing one piece of key material across multiple purposes increases confusion risks. Separate signing and encryption keys whenever possible; isolate keys by issuer, environment, and purpose; avoid sharing key material across different protocols.

If policy requires a key to be used for only one algorithm, the alg field in the JWK should be checked and enforced. Never use the same kid to represent multiple key materials or incompatible algorithms within the same key set.

## 6. Distinguishing Public Key, Private Key, and Secret

Key sources and participant roles must be clearly defined:

| Model | Issuer | Verifier/Recipient |
| --- | --- | --- |
| Asymmetric JWS signature | Holds private signing key | Holds public verification key |
| HMAC JWS | Holds shared secret | Must also hold the same shared secret |
| JWE with public-key encryption | Uses recipient's public key to encrypt/establish key | Holds private decryption key |
| JWE with shared secret | Uses secret per key management algorithm | Holds corresponding secret |
| Nested signed-and-encrypted JWT | May sign with private key then encrypt for recipient | Decrypts outer layer, then verifies inner signature |

With asymmetric signatures, the public key can be distributed widely, while the private key must be restricted to the issuer or authorized signing system. With HMAC, every verifier holds the ability to mint MACs, so verification authority and issuance authority are not cryptographically separated.

Never place private keys or HMAC secrets in public JWKS, logs, source code, public deployment images, or API responses. Private material must be stored in a secret manager, HSM, or key store with proper access control. Selecting a key of the right type does not automatically mean access to that key is secure; read permissions, usage, rotation, and revocation must be governed separately.

## 7. Verifying the Origin of the Key

A key is trustworthy only if the recipient knows **why that key belongs to the issuer or role under verification**. Common sources:

| Key source | How trust is established | Risks to control |
| --- | --- | --- |
| Static public key configuration | Key provisioned via trusted administrative channel with fingerprint and replacement process | Stale config, wrong environment, unsynchronized key swap |
| Issuer JWKS | JWKS URI bound to registered issuer or verified discovery metadata | SSRF, issuer mix-up, cross-issuer cache, forged response |
| X.509 certificates | Certificate chain verified to configured trust anchor | Self-signed cert, wrong hostname, expired, wrong key usage/EKU |
| Secret manager | Secret generated and issued via secret governance workflow | Secret exposure, overly broad distribution, shared across environments |
| HSM or key management device | Key handle and operation rights granted per system identity | Misconfigured permissions, wrong key slot, operational dependency |

### 7.1. JWKS: Trust the Issuer First, Then Trust the Key Set

A JWKS is a set of published JWKs for recipients to retrieve keys. That a URL returns JSON with JWKS structure does not make the keys inside automatically trustworthy.

Process for establishing a JWKS source:

1. Start from an issuer already registered and approved in trusted configuration.
2. If using discovery, fetch metadata from the registered issuer over HTTPS and verify the issuer field exactly matches the expected value.
3. Obtain jwks_uri from verified metadata or direct configuration; never take URLs from unverified jku/x5u in the JWT.
4. Control TLS, DNS, redirects, egress, timeouts, and response size.
5. Parse JWKS strictly; validate key count, kid, kty, use, key_ops, alg, and key material.
6. Bind the key set to the verified issuer and source; never share caches solely by kid.

If multiple issuers share the same kid, they remain distinct keys in distinct trust domains. Cache keys must include the issuer and JWKS source, not just kid.

### 7.2. X.509 Certificates and x5c

A header may contain an x5c certificate chain or certificate reference. The recipient must not treat an embedded certificate as a trust anchor. If the profile permits certificates:

- Verify the certificate chain up to a configured CA/trust anchor.
- Check validity period, revocation status per policy, and intended usage.
- Check key usage and extended key usage suitable for signing/verification roles.
- Check identity/issuer per contract; do not rely solely on CA signature presence.
- Match the public key inside the certificate against the key material used for verification.

Never automatically fetch x5u specified by a token. If certificates must be downloaded, the source must be restricted and independently verified.

### 7.3. Static Keys and Fingerprints

For small systems or fixed integrations, public keys may be provisioned directly. A trusted administrative channel is needed to distribute keys, record fingerprints, and specify issuer, purpose, and validity period. Fingerprint changes must be managed as trust configuration changes, not routine data updates.

Never take public keys from emails, requests, or uploaded files and automatically insert them into a trust store. New keys must be approved and bound to the right issuer/profile before use.

## 8. Preventing SSRF and Token-Controlled Key Sources

Headers such as **jku** and **x5u** contain URLs. If a verifier automatically fetches unverified URLs, a token can become a vehicle directing the server to access:

- Loopback addresses or internal networks.
- Cloud platform metadata endpoints.
- Admin services or systems reachable only from internal networks.
- Attacker-controlled servers returning the attacker's own public key.

This is an SSRF and trust substitution risk. Mitigations:

1. Never automatically fetch jku/x5u from unverified headers.
2. Use configured JWKS URIs or discovery from registered issuers.
3. Apply egress allowlists and block private, loopback, link-local IPs, and sensitive ranges.
4. Validate redirects step by step; preferably disallow redirects or allow only approved destinations.
5. Restrict DNS resolution, prevent DNS rebinding, and validate the final connected IP address.
6. Use HTTPS and verify server certificates.
7. Bound timeouts, retries, response sizes, and key counts.
8. Do not fall back to another key source when the trusted source fails.

If a profile requires external key references, design it as a separate trust establishment mechanism with an allowlist and audit trail. Never treat a URL inside a token as an authoritative source.

## 9. Selecting a Key Within a JWKS

Once a trusted JWKS bound to the issuer is obtained, the verifier filters candidates:

1. Read the protected header within bounds; check alg belongs to the allowlist.
2. If policy requires kid, find keys whose kid matches exactly within that issuer's JWKS.
3. Check kty matches the algorithm.
4. Check use/key_ops if present; they must permit the needed operation.
5. Check alg in the JWK if present; it must not conflict with policy/header.
6. Check key material parameters, size, and curve.
7. Exclude disabled keys or keys no longer within accepted policy windows.
8. Ensure the result is unambiguous and candidate count stays within limits.
9. Use the selected key for cryptographic verification; if it fails, reject the token.

If kid is absent from the JWKS cache, refresh JWKS once per rate-limit policy. If no matching key exists after refresh, reject. Do not try all keys in the system, look up kid under another issuer, or fetch header URLs.

### 9.1. Cases Without kid

Not every profile requires kid, but when kid is absent, the recipient needs explicit rules:

- If policy requires kid, reject immediately.
- If policy permits missing kid, search only a very small set of keys bound to the right issuer that can be uniquely resolved by algorithm/metadata.
- If multiple keys match, reject due to ambiguity or use a standardized, tested selection rule.
- Limit cryptographic attempts; never let a token force the system to try hundreds of keys.

Do not treat a missing kid as a reason to relax the algorithm allowlist or switch key sources.

## 10. Caching, Rotation, and Key Revocation

A JWKS source can change as an issuer rotates keys. The verifier must support transition periods while still controlling use of old keys.

### 10.1. Safe Caching

Caches should be bound to:

- Verified issuer.
- Registered JWKS URI or key source identifier.
- Fetch timestamp, TTL, and stale policy.
- Key set version/fingerprint if used by the system.
- Key status and verified metadata.

Do not cache indefinitely. Do not share caches across different issuers simply because kid collides. When a key source is unreachable, serve stale cache only under defined duration and conditions; never skip verification.

### 10.2. Routine Key Rotation

A typical rotation workflow includes:

1. Issuer creates a new key and publishes the new public key in JWKS.
2. Resource servers have time to fetch and cache the new key.
3. Issuer starts signing tokens with the new key and corresponding kid.
4. JWKS retains the old key while old tokens remain valid.
5. After old tokens expire plus needed leeway/cache time, issuer removes the old key.
6. Resource servers update caches and stop accepting the old key.

Overlap time should account for TTL, token lifetime, clock skew, and distribution lag. Do not remove old keys too early (breaking valid tokens) or retain compromised keys longer than necessary.

### 10.3. Key Compromise or Emergency Invalidation

If a private key or shared secret is compromised, routine rotation is insufficient. You must:

- Mark the key no longer accepted in policy.
- Remove the key from the trusted key set or apply a denylist by identifier/fingerprint.
- Flush caches across all instances without waiting for normal TTL.
- Stop issuing tokens with that key and issue a replacement key.
- Evaluate tokens/sessions issued during the affected window.
- Inspect logs and investigate potentially compromised access scope.

For HMAC secrets, rotate secrets across all sharing parties and account for the fact that every holder of the secret could forge MACs.

## 11. Risks of Incomplete Algorithm and Key Validation

| Error | Potential consequence | Required control |
| --- | --- | --- |
| Trusting token-declared alg | Algorithm confusion, downgrade, or accepting none | Policy allowlist, no fallback algorithm probing |
| Not checking kty | Using wrong key type or wrong algorithm | Bind alg, kty, and key material |
| Not checking size/curve | Weak keys, wrong format, or library errors | Check parameters per JWA and policy |
| Using RSA public key as HMAC secret | MAC forgery under algorithm confusion | Separate key types and algorithms |
| Treating kid as global identifier | Selecting wrong key across issuers | Partition JWKS/cache by issuer |
| Trusting arbitrary jku/x5u | SSRF or attacker-controlled keys | Configured key sources and egress control |
| Trusting embedded jwk/x5c | Self-verifying tokens with sender-created keys | Independent trust anchor and certificate verification |
| Ignoring use/key_ops | Using keys for unintended purposes | Verify metadata and policy |
| JWKS containing private material | Exposing signing/decryption capabilities | Reject public JWKs containing secret members |
| Unbounded refresh on unknown kid | Network/JWKS DoS | Rate limiting, single-flight, bounded cache |
| Serving stale keys indefinitely | Continuing to trust revoked keys | TTL, emergency invalidation, and rotation policy |

## 12. Pseudocode for Algorithm, Key, and Key Source Validation

The pseudocode illustrates JWS verification logic. Parsing and cryptographic functions must be performed by an evaluated JOSE/crypto library:

~~~text
function validateSignedJwt(rawToken, trustedPolicy):
    compact = strictParseJwsCompactWithinLimits(rawToken)
    header = strictParseProtectedHeader(compact.protectedHeader)

    require header.alg is a string
    require header.alg in trustedPolicy.allowedSignatureAlgorithms
    require header.alg != "none"
    require criticalHeadersAreSupported(header, trustedPolicy)

    keySet = loadTrustedKeySet(
        issuer = trustedPolicy.issuer,
        source = trustedPolicy.configuredJwksSource
    )
    require keySet.source is bound to trustedPolicy.issuer

    candidates = selectByKidIfRequired(keySet.keys, header.kid, trustedPolicy)
    candidates = filterByAlgorithmAndKeyType(candidates, header.alg)
    candidates = filterByUseAndKeyOps(candidates, requiredOperation = "verify")
    candidates = filterByJwkAlgIfPresent(candidates, header.alg)
    candidates = filterByKeyStrengthAndParameters(candidates, trustedPolicy)

    require candidates.count == 1
    key = candidates[0]
    require key contains public verification material only
    require verifyJwsOriginalSigningInput(rawToken, key, header.alg)

    claims = parseVerifiedClaims(compact.payload)
    require claims.iss exactly equals trustedPolicy.issuer
    require claims.aud contains trustedPolicy.expectedAudience
    require validateTimeClaims(claims, trustedPolicy.timePolicy)
    require validateTokenProfile(claims, header, trustedPolicy)

    return ValidatedTokenContext(claims, trustedPolicy.id)
~~~

For JWE, replace signature verification with checking the **alg/enc** pair, selecting the appropriate decryption or key management key, authenticating the tag, and decrypting per specification. Then continue checking nested JWTs/inner signatures if required by the profile. Never use JWS pseudocode as a JWE verification flow.

## 13. Example Acceptance and Rejection Decisions

Suppose the invoices endpoint accepts only JWS access tokens issued by **https://identity.example.org/**, audience **https://api.example.org/invoices**, algorithm RS256, and RSA keys of at least 2048 bits from the registered JWKS.

| Input | Decision | Reason |
| --- | --- | --- |
| alg=RS256, valid kid, 3072-bit RSA key, use=sig, key_ops includes verify, right issuer JWKS | Proceed to signature verification | Algorithm, key, and source all match |
| alg=RS256, but kid points to an EC key | Reject | Incompatible key type |
| alg=HS256 while policy allows only RS256 | Reject | Algorithm outside allowlist |
| RSA key is only 1024 bits | Reject | Below minimum required by policy/JWA |
| EC key uses P-384, but header declares ES256 | Reject | Curve does not match algorithm |
| JWK has use=enc, used to verify JWS | Reject | Wrong intended usage |
| JWK has key_ops containing only sign | Reject | verify operation not permitted |
| Valid kid, but JWKS fetched from token-supplied jku URL | Reject | Untrusted key source |
| Right issuer JWKS, but public JWK contains private exponent d | Reject and alert key source | Public key set exposes private material |
| Valid signature, but iss/aud do not match policy | Reject token | Right key does not make token valid for this target |

These examples show that a result is acceptable only when **algorithm, key, key source, and claims** all align.

## 14. Testing and Operational Observability

### 14.1. Test Matrix

| Category | Test cases |
| --- | --- |
| Allowlist | Permitted algorithms, out-of-allowlist, none, wrong type, wrong casing |
| Algorithm confusion | Changing RS256 to HS256; changing alg while keeping same key material |
| Key types | Incompatible RSA/EC/OKP/oct; wrong curve; small RSA modulus; overly short HMAC secret |
| JWK metadata | Wrong use, wrong key_ops, conflicting JWK alg, duplicate kid, missing kid, invalid key parameters |
| Key material | Public JWKS containing d/p/q/k; invalid EC coordinates; invalid RSA integers |
| Key source | Right-issuer JWKS, other-issuer JWKS, arbitrary jku/x5u, redirects, TLS errors, DNS rebinding |
| Cache/rotation | New key, old key, unknown kid, concurrent refreshes, stale cache, emergency-disabled key |
| JWE | Valid alg/enc, disallowed pair, wrong key type, wrong tag, wrong decryption key |
| Multi-issuer | Two issuers with same kid and alg; verify no cross-use of cache or JWKS |
| Operations | JWKS timeout, oversized response, excessive key count, network error, rate limiting, safe logging |

### 14.2. Metrics and Logs

Monitoring the following metrics helps detect misconfigurations or attacks:

- Tokens rejected for out-of-allowlist algorithms.
- Unfound kid, incompatible key, or ambiguous candidate counts.
- JWKS fetch/refresh counts, response latency, response size, and key count received.
- TLS errors, issuer mismatches, invalid key sources, and JWK parse errors.
- Active keys, keys nearing expiration, disabled keys, and rotation counts.
- Verification success/failure rates by policy ID and endpoint.

Never log JWTs, private keys, HMAC secrets, or sensitive full JWKs. Log policy ID, configured issuer ID, length-bounded kid, public key fingerprint, and error codes. Unverified data must be escaped/bounded before logging.

## 15. Deployment Checklist

1. [ ] Validation policy defines explicit algorithm allowlists per endpoint, issuer, and token profile.
2. [ ] JWS and JWE are handled via two semantically correct flows; JWE checks both alg and enc.
3. [ ] Key types match algorithms; RSA size, EC curve, OKP curve, and HMAC secret length are checked.
4. [ ] JWKs are checked for kty, kid, use, key_ops, alg, and key material.
5. [ ] Public JWKS contain no private key material or HMAC secrets.
6. [ ] Signing keys, encryption keys, and secrets are separated by purpose whenever possible.
7. [ ] JWKS source is bound to a registered issuer; never fetch arbitrary jku/x5u.
8. [ ] x5c certificates are verified to a trust anchor and for right usage if used by the profile.
9. [ ] Key caches are bound to issuer/source; refresh limits and rotation/emergency plans exist.
10. [ ] No algorithm or key source fallback occurs when verification fails.
11. [ ] Tests cover algorithm confusion, key confusion, SSRF, duplicate kid, and invalid key metadata.
12. [ ] Logs/metrics do not disclose tokens or secrets and trace the applied policy.

## 16. Relevant Standards

- **RFC 7515 — JSON Web Signature (JWS):** signatures, protected headers, and JWS verification.
- **RFC 7516 — JSON Web Encryption (JWE):** key management algorithms, content encryption, and authentication tags.
- **RFC 7517 — JSON Web Key (JWK):** key types, metadata, JWK Set, and key material representations.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms and parameter/key-length constraints.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and claims.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing key thumbprints from specified JWK components.
- **RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE:** OKP, EdDSA, and related algorithms.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm selection, binding keys and key sources, preventing algorithm confusion and issuer confusion.

**Core principle:** Use only algorithms in the allowlist; use only keys of the right type, right usage, and sufficient strength; trust only keys whose provenance is established independently of the token. Even after cryptographic verification, issuer, audience, time, and token profile must still be checked before accepting the JWT.
