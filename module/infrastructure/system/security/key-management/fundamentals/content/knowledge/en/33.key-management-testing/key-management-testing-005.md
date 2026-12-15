# Test signature verification

**Test signature verification** is the activity of testing digital signature verification to ensure the system accepts only valid signatures created by the corresponding private key, over the exact data, using the right algorithm, format, and trust context. Testing must cover cryptographic math, preparation of signed data, public key provenance, digital certificates, key states, error handling, and application behavior when signatures are invalid.

In cryptographic key management, signature verification is a critical control point: a service may use a public key to verify tokens, artifacts, transactions, documents, or messages signed by another system. A mathematically successful verification is not enough to conclude data may be processed. The application must also determine whether the public key belongs to the right issuer, whether the certificate is trusted and valid, whether the algorithm is permitted by policy, and whether the message matches the expected audience/tenant and time window.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects digital signatures, asymmetric key pairs, KMS/HSM, certificates/PKI, key rotation, access control, auditing, and testing. The goal is to build a test suite that detects verification bugs, misconfigurations, and integration issues before they lead to faulty security decisions in production.

## 1. Objectives of signature verification testing

A signature verification system must prove that:

- Data has not been altered since it was signed.
- The signature was created by the private key corresponding to the public key used for verification.
- The algorithm, parameters, encoding, and signature format comply with policy.
- The public key comes from a trusted source and binds to the right issuer/key identity.
- Certificates and trust chains meet timing, purpose, and revocation requirements.
- The application rejects data with invalid signatures, wrong context, wrong audience, or expired validity.
- Errors from KMS/HSM, certificate services, or key registries do not cause the system to auto-accept requests.
- Rotation does not break verification of valid signatures created previously.
- Audits capture sufficient evidence without disclosing private keys, tokens, or sensitive data.

Testing must not run only a single test with a valid signature. It must prove invalid cases are rejected and no fallback path weakens policy.

## 2. Digital signing and verification flow

With asymmetric signatures, the signer uses a private key to create a signature over a message or digest using a specified algorithm. The verifier uses the corresponding public key to verify. The private key must be protected; the public key can be distributed, though its provenance and binding must still be authenticated.

```mermaid
flowchart TD
    A[Message / document] --> B[Canonicalize or define exact bytes]
    B --> C[Signing algorithm + private key]
    C --> D[Digital signature]
    E[Message + signature + key reference] --> F[Verifier]
    G[Trusted public key / certificate] --> F
    F --> H[Check format, algorithm and context]
    H --> I[Cryptographic verification]
    I --> J{Valid?}
    J -->|Yes| K[Apply issuer, time, audience and business policy]
    J -->|No| L[Reject and audit]
    K --> M[Accept only if all policy checks pass]
```

A verification pipeline typically includes parsing the envelope, selecting the key reference, authenticating public key provenance, checking algorithm/format, reconstructing the exact signed bytes, performing cryptographic verification, and applying business policy. Exact ordering depends on the protocol, but key provenance or context checks must never be skipped simply because the signature math returns `true`.

## 3. What do digital signatures guarantee and not guarantee?

Digital signatures can provide evidence of data integrity and that the signature was produced by the private key corresponding to a public key. When a key is reliably bound to an identity, signatures also support origin authentication and non-repudiation under an appropriate legal/operational model.

Digital signatures by themselves do not guarantee:

- That data is business-valid or the signer is authorized for that action.
- That the public key belongs to the right person/issuer if key binding has not been verified.
- That the message is fresh or has not been replayed.
- That the certificate has not been revoked or the private key has not been compromised.
- That contents are confidential; signing is not encryption.
- That the system checked audience, tenant, expiry, nonce, or transaction state.
- That the private key is securely protected merely because verification succeeded.

Therefore, the test suite must separate **cryptographic verification** from **certificate/path validation** and **application authorization**. Each layer has its own results and errors.

## 4. Distinguishing verification layers

| Layer | Question to answer | Representative tests |
|---|---|---|
| Signature verification | Does the signature match the bytes and public key? | Valid signature, altered data, wrong public key, malformed signature |
| Key provenance | Did the public key come from a trusted issuer/registry? | Wrong issuer, spoofed key ID, altered key registry |
| Certificate path validation | Does the certificate chain to a trust anchor and satisfy constraints? | Broken chain, expired certificate, wrong key usage |
| Revocation/time validation | Is the certificate/key revoked or invalid at evaluation time? | CRL/OCSP revoked/unknown/stale, wrong time |
| Protocol validation | Are the envelope, algorithm identifier, and encoding standard-compliant? | Invalid header, algorithm downgrade, invalid encoding |
| Application authorization | Is the signer permitted to perform this action in the current context? | Wrong tenant, audience, scope, expiry, replay |

Do not collapse everything into a boolean without a reason code. Internally, code may return a composite result, but telemetry and tests need to know which layer failed.

## 5. Distinguishing signatures from MACs and encryption

| Mechanism | Keys | Who can verify? | Primary purpose |
|---|---|---|---|
| Digital signature | Private key signs, public key verifies | Any party with the trusted public key | Integrity and origin authentication |
| MAC/HMAC | Shared secret key | Parties holding the secret key | Integrity and authentication among secret-sharing parties |
| Encryption | Public/private or secret key depending on scheme | Parties authorized to decrypt | Confidentiality |

Do not use HMAC tests as a substitute for asymmetric signature tests. HMAC verification does not prove which party holding the secret generated the MAC. Successful encryption also does not prove data carries a valid signature.

## 6. Choosing policy-compliant algorithms and parameters

Verifiers need an explicit allowlist of algorithms and parameters. Do not let a client-sent `alg` field arbitrarily dictate which algorithm the system accepts.

| Algorithm | What to test |
|---|---|
| Ed25519 | Exact key type, signature length/encoding, provider support, and test vectors |
| ECDSA | Permitted curve, accurate hash, DER vs. raw signature format per protocol, out-of-range scalar handling |
| RSA-PSS | Hash, MGF1 hash, salt length, trailer field, and appropriate modulus/key size |
| RSA PKCS#1 v1.5 signature | Only when still permitted by policy/protocol; verify DigestInfo/algorithm identifier and downgrade protection |
| DSA | Test only for legacy systems if still permitted; never choose as default for new designs |

Weak or deprecated algorithms such as MD5/SHA-1 for new signatures must be rejected by configuration. If the system must verify historical signatures created when an algorithm was still accepted, maintain a separate historical validation policy with appropriate cutoffs and evidence; never reopen weak algorithms for new requests.

For RSA-PSS, both sides must agree on hash, MGF1, and salt length. For ECDSA, the same signature may use DER encoding in crypto APIs but fixed-width `R || S` encoding in some protocols. Do not treat the two encodings as directly interchangeable without converting and checking lengths/ranges properly.

## 7. Message bytes and canonicalization

The data being verified must match the signed data byte-for-byte. Many bugs lie not in the algorithm itself, but in two parties serializing the same object into different bytes.

Points to test:

- UTF-8 and Unicode normalization; visually identical characters can have different code points.
- CRLF vs. LF, whitespace, trailing newlines, and BOM.
- Field ordering, escaping, decimal numbers, exponents, and nulls in JSON.
- Header/payload order and base64url padding in protocols like JWS.
- URL normalization, query parameter ordering, and percent encoding.
- XML canonicalization, namespaces, and transforms if using XML Signature.
- Detached signature contents and how the signature binds to the right file/message.

Do not parse JSON into an object and re-serialize it with an arbitrary serializer before verifying. If the protocol defines canonical JSON, use that exact canonicalization algorithm and corresponding test vectors. If the protocol signs raw bytes, the verifier must use the exact bytes received without "cleaning" or normalizing contents.

For structured messages, include domain separation and context binding. For example, a signature for `payment-approval` should not be reusable as a signature for `user-login`. Protocol name, message type, version, tenant, or audience can be included in the signed payload per a defined schema.

## 8. Key ID and public key provenance

A `kid` or key ID field is usually only a lookup hint for locating a public key; by itself, it does not prove the key belongs to the issuer. The verifier must retrieve keys from a configured, trusted trust store, JWKS endpoint, certificate registry, or key management system.

Testing must cover:

- Key ID exists and maps to the right public key.
- Non-existent or revoked key ID.
- Duplicate key IDs or ambiguous multi-result registry responses.
- Attacker changing `kid` to point to an attacker-controlled key.
- JWKS/certificate registry returning keys from an unauthorized issuer or endpoint.
- Stale key caching after rotation and cache poisoning.
- Key metadata having appropriate purpose, algorithm, tenant, and status.

Do not fetch public keys from arbitrary URLs supplied inside a token/message. For JWKS, source URLs must be configured or validated against issuer policy; control redirects, TLS, hostnames, caching, and key-set versions. If `kid` is not found, never iterate through every key across all tenants until one makes the signature valid.

## 9. Certificate path validation

If public keys are distributed via X.509 certificates, the verifier generally needs to validate the certificate path up to a configured trust anchor. A certificate with a mathematically valid signature may still be untrusted if the chain is broken or the certificate is not intended for that purpose.

Attributes to verify:

- Chain from leaf through intermediate(s) to the trust anchor.
- Issuer/subject and signature of every certificate in the chain.
- `notBefore` and `notAfter` at validation time.
- Basic Constraints and path length of CA certificates.
- Key Usage and Extended Key Usage matching the signing purpose.
- Name constraints, certificate policies, and algorithm constraints if applicable.
- Public key algorithm, curve/modulus, and key strength.
- Trust anchors configured independently, never taken from untrusted messages.

A leaf certificate issued for TLS server authentication is not automatically suitable for code signing or document signing. Tests must prove unsuitable EKU/Key Usage values are rejected.

## 10. Revocation and validation time

Certificates can be revoked before their expiration date. Depending on policy, verifiers may use CRL, OCSP, or another revocation source. Test `revoked`, `good`, and `unknown` states, as well as freshness and network errors.

Cases to test:

- Revoked certificate with relevant reason codes.
- Expired CRL, wrong issuer, invalid CRL signature, or CRL missing required status.
- OCSP response with wrong signature, wrong responder, wrong certificate ID, or past `thisUpdate`/`nextUpdate`.
- OCSP responder timeout or unreachability.
- Cache retaining `good` status after certificate revocation.
- Soft-fail or hard-fail policy when the revocation service is unavailable.
- Historical signatures evaluated against a trusted timestamp at signing time, if supported.

Do not choose soft-fail or hard-fail uniformly across all systems. The decision depends on threat model, transaction type, and operational requirements. For high-risk operations, do not silently skip revocation checks when status is indeterminate.

## 11. Time checks and replay protection

A valid signature can be replayed multiple times. Signatures do not inherently provide freshness or replay protection.

If the protocol requires it, the payload must contain and the verifier must check:

- `issuedAt` or timestamp with explicit timezone.
- `expiresAt`/`exp` and allowed clock skew.
- Unused `nonce`, `jti`, sequence number, or transaction ID.
- `audience` matching the receiving service.
- `issuer` matching the configured identity.
- `tenant`, subject, and scope matching the current request.
- Message type/version matching the endpoint and business operation.

Replay tests should resend an exact previously accepted message/signature and verify the second request is rejected when the protocol requires one-time use. Do not confuse this test with signature math validation: the same signature may be cryptographically valid yet no longer permitted for reuse.

## 12. KMS/HSM integration for signing and verification

In many systems, private keys reside in KMS/HSM and applications only receive a key handle or call a `Sign` API. Public keys are retrieved from metadata/certificates and verified in the application, or the verifier calls a dedicated service.

Integration tests must verify:

- Private keys are not exported from KMS/HSM when disallowed.
- Signing principals only have `Sign` permission on the right key/purpose.
- Verifiers only fetch public keys from trusted sources and the right version.
- Algorithms/parameters in requests match key metadata and policy.
- Providers return signatures in the format consumers expect.
- Timeouts after the provider has signed do not create ambiguous business states or duplicate transactions.
- Permission denials, throttling, provider outages, and disabled keys fail-closed.
- Audits link request ID, key ID/version, principal, algorithm, and outcome.

Do not mock KMS/HSM at every testing level. Unit tests may use fake adapters, but integration tests with a sandbox or test device are required to catch differences in encoding, parameters, provider behavior, and key policies.

## 13. Key lifecycle, rotation, and historical signatures

Rotation can introduce a new public key while older signatures still need verification. The verifier needs to know which key version signed the message and whether historical public keys/certificates remain retained for the required period.

A key registry should store metadata such as:

| Attribute | Meaning |
|---|---|
| `keyId` / `kid` | Stable identifier for lookup |
| `keyVersion` | Specific version used for signing |
| `algorithm` / `parameters` | Allowed algorithm and parameters |
| `purpose` | Code signing, document signing, token signing, or other purpose |
| `issuer` / `owner` | Accountable entity and issuing source |
| `status` | Active, verify-only, revoked, retired, or internal equivalent |
| `validFrom` / `validUntil` | Permitted validity window per policy |
| `certificateRef` | Certificate/chain reference if applicable |

During rotation, there is usually an overlap period: the new key is used for signing; the old key transitions to verify-only to verify historical signatures. Verify-only is an application/registry policy; providers may use different states. If a key is compromised, signatures created during the exposure window require separate assessment rather than being assumed valid merely because the public key remains in the registry.

## 14. Result categories and fail-closed behavior

The verifier should distinguish at least these outcomes:

| Outcome | Meaning | Behavior |
|---|---|---|
| `VALID` | Signature math passes and all mandatory policy checks pass | May proceed to business logic |
| `INVALID_SIGNATURE` | Signature does not match message/public key | Reject |
| `MALFORMED_INPUT` | Signature, envelope, or message format is invalid | Reject and log reason code |
| `UNTRUSTED_KEY` | Public key provenance cannot be authenticated | Reject |
| `CERTIFICATE_INVALID` | Chain, validity, usage, or constraints fail | Reject |
| `REVOKED` | Certificate/key is revoked per policy | Reject or apply separate historical validation |
| `UNKNOWN_KEY` | Matching key version not found | Reject; do not try arbitrary sources |
| `UNSUPPORTED_ALGORITHM` | Algorithm/parameters outside allowlist | Reject |
| `POLICY_REJECTED` | Signature math valid, but wrong tenant, audience, purpose, or freshness | Reject |
| `DEPENDENCY_UNAVAILABLE` | KMS, registry, OCSP, or CRL service unavailable | Do not auto-permit; apply approved fallback if any |

Never turn an exception, timeout, or `UNKNOWN` status into `VALID`. If an offline fallback exists, strictly scope key sources, cache age, operation types, and duration; all fallback decisions must be audited.

## 15. Java: creating and verifying Ed25519 signatures

The example below uses JCA to generate a test-only Ed25519 key pair, sign a message, and verify valid, tampered-message, and wrong-public-key cases. The private key exists only in memory for the example; do not use this key generation method to replace KMS/HSM in production.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.util.Arrays;
import java.util.Objects;

public final class SignatureVerificationTestDemo {
    private SignatureVerificationTestDemo() {}

    static byte[] sign(byte[] message, java.security.PrivateKey privateKey)
            throws GeneralSecurityException {
        Objects.requireNonNull(message, "message");
        Objects.requireNonNull(privateKey, "privateKey");

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(message);
        return signer.sign();
    }

    static boolean verify(byte[] message, byte[] signatureBytes,
                          java.security.PublicKey publicKey)
            throws GeneralSecurityException {
        Objects.requireNonNull(message, "message");
        Objects.requireNonNull(signatureBytes, "signatureBytes");
        Objects.requireNonNull(publicKey, "publicKey");

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(publicKey);
        verifier.update(message);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair trustedPair = generator.generateKeyPair();
        KeyPair unrelatedPair = generator.generateKeyPair();

        byte[] message = "payment-approval:v1:transaction-42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] signatureBytes = sign(message, trustedPair.getPrivate());

        boolean valid = verify(message, signatureBytes, trustedPair.getPublic());

        byte[] modifiedMessage = Arrays.copyOf(message, message.length);
        modifiedMessage[0] ^= 0x01;
        boolean modifiedMessageAccepted = verify(
                modifiedMessage, signatureBytes, trustedPair.getPublic());

        boolean wrongKeyAccepted = verify(
                message, signatureBytes, unrelatedPair.getPublic());

        if (!valid || modifiedMessageAccepted || wrongKeyAccepted) {
            throw new AssertionError("Signature verification test failed");
        }

        System.out.println("Valid signature accepted; tampered message and wrong key rejected.");
    }
}
```

This example requires Java 15 or later to use Ed25519 via JCA. It demonstrates signature math and does not yet check certificate chain, revocation, key provenance, audience, expiry, or replay. `verify` may throw `SignatureException` when signature bytes are malformed; callers must map that error to a rejection outcome with a reason code, never treating an exception as success.

In production, `sign` should be replaced by an adapter calling KMS/HSM with a key reference. Public keys must be retrieved from a validated trust store or registry. Do not log private keys, sensitive signature payloads, or entire tokens.

## 16. Testing RSA-PSS and parameters

RSA-PSS is a classic example where two sides use the same named algorithm but different parameters. The verifier must use the exact hash, MGF1 digest, and salt length per the agreed profile.

Example profile to fix:

```text
Signature algorithm : RSASSA-PSS
Message digest      : SHA-256
Mask generation     : MGF1
MGF1 digest         : SHA-256
Salt length         : 32 bytes
Trailer field       : 1
```

The test suite should generate a signature with the exact profile and verify it succeeds. Then generate signatures with a different MGF1 digest, different salt length, or different algorithm and confirm the verifier rejects them. Do not infer parameters from signature bytes when the protocol requires a fixed configuration.

## 17. Testing signature formats and parsers

Signatures may be transmitted as raw bytes, Base64, Base64URL, DER, JWS compact serialization, or custom application formats. Parser bugs can cause mis-verification or inconsistent handling across components.

Cases to include:

- Valid Base64/Base64URL, with required padding or unpadded per standard.
- Characters outside the alphabet, unexpected whitespace, and excess padding.
- Empty byte arrays, overly short, overly long, or truncated inputs.
- DER with invalid length encodings, trailing bytes, or non-canonical integers.
- ECDSA `r`/`s` equal to 0, negative, or greater than the curve order.
- JWS with missing segments, extra dots, empty headers/payloads, or duplicate JSON fields.
- Algorithm identifiers mismatching key type or policy.
- Signatures confused between DER and fixed-width raw encoding.
- Parsers receiving duplicate `kid`, `alg`, `crit`, or ambiguously interpretable fields.

Parsers must enforce input size and structural depth limits to prevent resource exhaustion. Reject malformed input early rather than trying multiple fallback parsers or algorithms arbitrarily.

## 18. Positive and negative test matrix

A minimum test suite should cover these cases:

| Category | Test case | Expected outcome |
|---|---|---|
| Positive | Right message, right signature, trusted public key | Accept |
| Integrity | Flip one byte in message | Reject |
| Signature | Flip one bit in signature | Reject |
| Key | Use different public key | Reject |
| Key lookup | Non-existent `kid` | Reject with `UNKNOWN_KEY` |
| Provenance | Key from untrusted issuer | Reject |
| Algorithm | Algorithm outside allowlist | Reject |
| Parameter | RSA-PSS salt/MGF1 mismatches profile | Reject |
| Format | Malformed/truncated signature | Controlled rejection |
| Certificate | Broken chain or expired certificate | Reject |
| Key usage | EKU/Key Usage not for signing purpose | Reject |
| Revocation | Revoked certificate | Reject per policy |
| Freshness | Expired token or future `issuedAt` beyond clock skew | Reject |
| Replay | Reused `nonce`/`jti` | Reject if protocol requires one-time use |
| Context | Wrong tenant, audience, or message type | Reject |
| Rotation | New signatures use new key; historical signatures use allowed old key version | Accept per policy |
| Retirement | Key retired from signing but still verify-only | Historical verify permitted; new signing blocked |
| Compromise | Key marked compromised | Reject per incident policy or separate historical assessment |
| Dependency | Registry/OCSP/KMS timeout | Do not permit by default |
| Audit | Invalid signature or policy rejection | Event and reason code logged, no secrets exposed |

Tests must verify HTTP/API responses, business side effects, and audits. For example, a rejected request must not create a payment, issue a token, or update transaction state.

## 19. Boundaries, edge cases, and test vectors

Beyond standard tests, test data and algorithm boundaries:

- Empty messages, one-byte messages, very large messages, and exact maximum size limits.
- Signatures at minimum/maximum valid lengths for the algorithm.
- Public keys missing parameters, wrong key types, or key objects unsupported by the provider.
- Composed/decomposed Unicode and varied newlines/whitespace.
- Timestamps at exact boundaries of `notBefore`, `notAfter`, `exp`, and clock skew.
- Long certificate chains, missing intermediates, or cross-signing.
- Multiple certificates/keys sharing a name but having different fingerprints.
- Valid signatures applied to a different message type or tenant.
- Rotation occurring mid-verification while the key registry is being updated.

Prefer standard test vectors from the specifications of algorithms and protocols in use. Store vectors alongside metadata on algorithm, parameters, input bytes, public key, and expected result. Do not generate all vectors using the implementation under test, as the same bug may exist in both signer and verifier.

## 20. Testing interoperability across providers

A system may sign with HSM vendor A, verify with Java provider B, and be consumed by another service via a JWT/XML/COSE library. Cross-test to detect format and parameter discrepancies.

Interoperability matrix should include:

| Signer | Verifier | Goal |
|---|---|---|
| JCA software provider | Another JCA provider | Confirm compatible algorithms/parameters and formats |
| KMS sandbox | Java verifier | Confirm signature encoding returned by KMS |
| HSM/PKCS#11 | Application verifier | Confirm key handle, mechanism, and output format |
| Service A | Service B | Confirm identical canonicalization and protocol envelope |
| Current version | Historical verifier | Verify old signatures per key registry and retention policy |

Do not strictly compare signature bytes across two signing runs for randomized algorithms such as ECDSA or RSA-PSS if the profile does not guarantee deterministic output. Verify each signature against the public key and test interoperability semantically rather than demanding two distinct signing runs produce byte-for-byte identical outputs.

## 21. Testing certificate validation in Java

Signature verification via `Signature` only uses the provided public key. If the public key comes from an X.509 certificate, path validation must be performed separately via PKIX. A valid test certificate must chain to a trust anchor configured in the test; broken chains, expired certificates, wrong usages, or revocations must be rejected.

Example path validation skeleton:

```java
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.CertificateFactory;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Set;

CertificateFactory factory = CertificateFactory.getInstance("X.509");
List<X509Certificate> chain = List.of(leafCertificate, intermediateCertificate);
CertPath path = factory.generateCertPath(chain);

PKIXParameters parameters = new PKIXParameters(
        Set.of(new TrustAnchor(trustedRootCertificate, null)));
parameters.setRevocationEnabled(true);

CertPathValidator validator = CertPathValidator.getInstance("PKIX");
validator.validate(path, parameters);
```

This is an illustrative skeleton. In actual tests, provide certificate fixtures, dedicated trust anchors, CRL/OCSP configuration, and an appropriate validation clock. `setRevocationEnabled(true)` alone does not guarantee uniform revocation behavior across all deployments; configure and test `PKIXRevocationChecker` or the application's revocation mechanism for your target provider/JDK.

Do not place production root CAs into test fixtures or shared trust stores across all tests. Tests must use dedicated test CAs and ensure test certificates cannot be used outside the testing environment.

## 22. Testing key rotation and verify-only overlap

Rotation tests must verify behavior per version:

1. Create a new key version and publish the new public key/certificate to the registry.
2. Sign new messages with the new private key version.
3. Verify new messages with the new public key version.
4. Verify historical signatures with the old public key version within the policy window.
5. Confirm the old key is no longer used to sign new messages after cutover.
6. Test caches, JWKS refresh, replicas, and slow-updating consumers.
7. Revoke or retire the old key per policy and verify historical validation behavior.
8. Verify rollback does not accidentally revert the signer to the old version.

If the old key is compromised, historical signatures are not automatically trustworthy just because signature bytes validate. Assess signing timestamps, trusted timestamps, compromise scope, and historical validation policy. For signing keys lacking trusted timestamps, it may be impossible to establish with certainty whether a signature was created before or after compromise.

## 23. Testing failures and availability

Verifiers often depend on key registries, JWKS, certificate services, OCSP/CRL, KMS/HSM, or caches. Perform controlled fault injection:

- Registry timeout or incomplete responses.
- JWKS endpoint returning HTTP errors, malformed JSON, disallowed redirects, or empty key sets.
- Certificate chain fetch failing to retrieve intermediates.
- OCSP responder timing out, returning `unknown`, or returning invalid signatures.
- Stale caches, cache stampedes, or cache poisoning.
- HSM/KMS throttling or key version disabled mid-request.
- Provider restarts, network partitions, or expired provider TLS certificates.
- Audit sink disconnecting while the verifier rejects a signature.

The system must have appropriate timeouts, retry limits, and circuit breakers. When key provenance or mandatory status cannot be verified, do not default to accepting. If an offline trust cache exists, enforce strict limits on TTL, versions, and update sources; alert when serving from stale cache.

## 24. Parser security testing and fuzzing

Parsers for JWS, COSE, XML Signature, or custom formats can be attack surfaces. Fuzzing should focus on invalid inputs and parser differentials.

Useful techniques:

- Mutation fuzzing on headers, payloads, signatures, certificates, and key IDs.
- Property-based tests for canonicalization: the same logical message must produce consistent canonical bytes per spec.
- Differential testing across two independent parser/verification libraries.
- Testing duplicate JSON fields, unknown critical headers, and algorithm confusion.
- Limiting input size, certificate chain length, JSON/XML depth, and key fetch count.
- XML Signature wrapping tests if using XMLDSig: ensure the application processes the exact node that was verified.
- Checking that timing/error messages do not leak sensitive info about the key registry or internal configuration.

Fuzz tests must run in a sandbox with dummy keys/certificates. Save failing seeds and convert them into regression tests after fixing.

## 25. Auditing and observability for signature verification

Audit events should suffice to reconstruct decisions without storing secrets:

- Request/correlation ID and timestamp.
- Principal or service performing verification.
- Key ID/version, issuer, and certificate fingerprint where appropriate.
- Algorithm, parameter profile, and signature format.
- Result of each layer: signature, provenance, certificate, revocation, and application policy.
- Reason code for reject/indeterminate outcomes.
- Source key registry/JWKS version and cache age.
- Provider/crypto library version if needed for investigations.

Do not log private keys, full bearer tokens, sensitive plaintexts, or raw signature payloads without clear purpose and controls. For sensitive messages, log hashes/correlation references per design instead of contents.

Metrics should track valid/invalid rates, malformed inputs, unknown keys, certificate expiries/revocations, algorithm rejections, registry/OCSP timeouts, cache age, provider latency, and historical key usage counts. A sudden spike in invalid signatures may indicate a deployment bug or an attack; break down by issuer, tenant, endpoint, and reason code.

## 26. Common mistakes when testing signature verification

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only valid signatures | Fails to detect verifier accepting invalid inputs | Add negative tests and tamper tests |
| Trusting `kid` without verifying key provenance | Attacker can supply their own public key | Look up keys only from trusted registries/issuers |
| Accepting arbitrary algorithms from headers | Algorithm confusion or downgrade | Allowlist by key metadata and protocol policy |
| Parsing and re-serializing to different bytes | False rejections or verifying wrong content | Exact canonicalization or verify raw bytes |
| Checking only signature, skipping certificate path | Accepts untrusted keys | Separate signature and PKIX validation tests |
| Ignoring revocation when responder errors | Revoked certificates still accepted | Explicit soft/hard fail policy and test failure paths |
| Treating a valid signature as replay protection | Old messages get replayed | Nonce, jti, sequence, audience, and expiry |
| Deleting old public keys immediately on rotation | Historical signatures become unverifiable | Verify-only overlap and retention policy |
| Mocking at every level | Misses provider/encoding differences | Integration tests against KMS/HSM sandbox |
| Comparing signature bytes across randomized signing runs | Flaky tests or wrong conclusions | Verify each signature rather than comparing byte outputs |
| Catching all exceptions and returning true/default | Severe fail-open flaw | Fail-closed with explicit reason codes |
| Logging full tokens/messages | Leaks data and credentials | Data minimization and correlation references |

## 27. Signature verification testing checklist

Before releasing a verifier, confirm:

- [ ] Protocol, message bytes, and canonicalization rules are defined.
- [ ] Algorithms and parameters are allowlisted by key purpose/type.
- [ ] Standard test vectors and signer/verifier interoperability tests exist.
- [ ] Valid signatures are accepted; modified messages, invalid signatures, and wrong public keys are rejected.
- [ ] Parsers reject malformed, truncated, oversized, and mis-encoded signatures.
- [ ] `kid` is only used for lookups in trusted key sources; no arbitrary URL fetching.
- [ ] Certificate path, validity, Key Usage/EKU, and trust anchor are tested separately.
- [ ] CRL/OCSP freshness, revoked, unknown, timeout, and stale cache are tested.
- [ ] Audience, issuer, tenant, expiry, nonce/jti, and replay policy are verified.
- [ ] Rotation overlap allows historical verification while blocking new signing with old keys after cutover.
- [ ] Compromised/revoked keys have clear behavior for current and historical signatures.
- [ ] KMS/HSM private keys are not exported; IAM grants permissions strictly per purpose/action.
- [ ] Integration tests exist with a provider sandbox or HSM test device.
- [ ] Fault injection covers registry, OCSP/CRL, KMS/HSM, and audit sink.
- [ ] Fuzz/property/differential tests cover parsers and canonicalization.
- [ ] Business side effects do not occur when verification or policy fails.
- [ ] Audits/metrics include reason codes and contain no secrets or sensitive plaintext.

Test signature verification must prove both mathematical correctness and the trustworthiness of the entire verification pipeline. By testing message bytes, algorithms, key provenance, certificate paths, revocation, freshness, rotation, and provider failures as distinct layers, systems can consistently reject invalid signatures while still verifying legitimate signatures across the key lifecycle. This is the foundation for safely using digital signatures for tokens, artifacts, documents, and transactions in Java systems.
