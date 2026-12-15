# Public Key Distribution and Key Provenance Verification in Java 15+ Digital Signature Integration

## Objectives

When integrating digital signatures, a critical design flaw is **accepting a public key directly from an unauthenticated message** and using that public key to call `Signature.verify(...)`. An attacker can generate their own key pair, sign forged data, and send both the signature and the key. The signature math will still check out — yet **there is no proof that the key belongs to the signer the system intends to trust**.

This lesson focuses on two distinct stages:

1. **Public key distribution:** the receiver obtains key material via a representation such as SPKI/Base64, an X.509 certificate, or a key repository.
2. **Key provenance verification:** the receiver binds the key to an **issuer/identity/purpose** through a trust anchor or trusted channel before accepting the signature result.

You will learn how to use `KeyFactory`, `X509EncodedKeySpec`, `MessageDigest`, `Signature`, SHA-256 fingerprints, and PKIX/keyset models. The examples compile with **JDK 17+** using **Ed25519**, officially supported since Java 15. All API usage and concepts remain applicable in modern JDKs without relying on obsolete/legacy cryptography.

## 1. Signature Verification Is Different from Public Key Authentication

Suppose a server receives JSON:

```json
{
  "message": "order:42:approved",
  "publicKeySpki": "BASE64...",
  "signature": "BASE64..."
}
```

If the code simply decodes `publicKeySpki` and executes:

```java
// Illustrative snippet: candidate, bytes, and sig are already populated.
Signature verifier = Signature.getInstance("Ed25519");
verifier.initVerify(candidate);
verifier.update(bytes);
boolean valid = verifier.verify(sig);
```

then `valid=true` only confirms that **sig matches bytes and candidate**. It does not establish that `candidate` belongs to issuer A, partner B, or the right tenant.

An attacker can:

1. Generate a completely valid Ed25519 key pair.
2. Craft a forged `"order:42:approved"` payload or other content.
3. Sign with the **attacker's private key**.
4. Send the **attacker's public key** alongside the data and signature.

If the receiver uses the attacker-supplied key without a trust step, `verify` can return `true`. This is a **key-substitution attack** / missing identity binding, not a flaw in the Ed25519 algorithm.

A secure workflow must be:

```text
Receive message, signature, and key ID / certificate / SPKI
            |
            v
Validate encoding, size, format, and algorithm allowlist
            |
            v
Determine expected issuer, tenant, and purpose from business context
            |
            v
Look up candidate key in registry / certificate
            |
            v
VERIFY KEY PROVENANCE against an independent trust anchor
        |                           |
      FAIL                         PASS
        |                           |
        v                           v
     REJECT            initVerify(publicKey)
                                  |
                                  v
                            update(bytes)
                                  |
                                  v
                            verify(sig)
                              |        |
                          false/err   true
                              |        |
                              v        v
                           REJECT   Check freshness,
                                    replay, and permissions before accepting
```

Only treat verification as **successful** when trust policy, signature verification, and business requirements all pass.

## 2. Common Public Key Representations

### 2.1. SPKI/DER

`PublicKey.getEncoded()` on an exportable key typically returns an X.509 **SubjectPublicKeyInfo (SPKI)** structure, ASN.1 DER encoded. SPKI contains the algorithm identifier and public key data; it is **not an X.509 certificate**.

Example for transmitting an Ed25519 key as Base64:

```java
String encoded = java.util.Base64.getEncoder()
        .encodeToString(publicKey.getEncoded());
```

The receiver decodes and constructs a `PublicKey` object:

```java
byte[] spki = java.util.Base64.getDecoder().decode(encoded);
PublicKey key = java.security.KeyFactory.getInstance("Ed25519")
        .generatePublic(new java.security.spec.X509EncodedKeySpec(spki));
```

These snippets are **illustrative in-method code**, assuming `publicKey`, `encoded`, and appropriate `PublicKey` imports exist. They **only decode and parse the key**; they do not prove the key is trustworthy.

| API | What it does | What it does NOT do automatically |
| --- | --- | --- |
| `Base64.Decoder.decode` | Converts a Base64 string to bytes | Authenticate the sender |
| `X509EncodedKeySpec` | Wraps SPKI bytes for `KeyFactory` | Validate a certificate chain |
| `KeyFactory.generatePublic` | Accepts a key matching format/algorithm | Bind the key to an issuer |
| `PublicKey.getEncoded` | Exports supported encoding | Guarantee all HSM/KMS keys are exportable |
| `Signature.verify` | Mathematically checks signature against message/key | Verify public key provenance |

Some keys managed by specialized hardware/systems may not support exporting encoded key material. The program below uses JDK-generated keys, which provide exportable SPKI.

### 2.2. Public Keys Differ from Private Keys and Certificates

A **private key** is used for signing and must be protected; a **public key** may be public, yet **the record of who owns it or is authorized to use it** must be protected from tampering.

`X509EncodedKeySpec` has `X509` in its name, yet it only represents an **SPKI public key**—it has no issuer, subject, validity period, or CA signature. Only an **X.509 certificate** contains those fields, extensions, and an issuer signature that can be validated along a PKIX trust path.

Merely parsing a certificate with `CertificateFactory.getInstance("X.509")` or calling `cert.getPublicKey()` **does not mean key provenance has been verified**.

## 3. Three Modern Key Provenance Verification Mechanisms

### 3.1. Independently provisioned public key or SHA-256 fingerprint

In a system with a small, fixed set of signers, the application can store **approved public keys** or fingerprints obtained through an *out-of-band* secure configuration process. For example, operations verifies issuer A's key over a trusted channel and adds it to a write-restricted registry.

From then on, each new request is accepted only if the candidate public key **matches the trusted key source**; an attacker sending another key is rejected even if the attacker's signature is mathematically valid.

Pros: straightforward, no per-request CA chain validation when pinning is used. Cons: requires planning for **key rotation**, recovery from lost keys, pin updates, and emergency revocation.

**Forbidden trust loop:** never compute `expectedPin` from `receivedKey` of an unauthenticated request and treat the comparison as proof. Comparing a key to itself always succeeds.

### 3.2. X.509 certificates and PKIX

In PKI, a signing key can reside in a certificate issued through a certificate chain. The receiver must:

- Maintain a **pre-managed trust anchor** (root CA or policy-trusted issuing authority).
- Validate the cert path via **PKIX** for issuer signatures, constraints, validity window, and policies.
- Bind the subject/SAN or application identity to the **expected issuer**; do not trust a certificate merely because Java can instantiate it.
- Verify key usage/extended key usage, key purpose, revocation status per policy, and allowed algorithms.
- After validating the certificate, use its public key to verify the message signature.

Corresponding Java APIs: `X509Certificate`, `CertPathValidator.getInstance("PKIX")`, `PKIXParameters`, `TrustAnchor`, `PKIXRevocationChecker`. For TLS connections, JSSE and trust managers handle the trust path; you still need to verify endpoint identity such as hostname.

**Do not equate a website TLS certificate with authority to sign arbitrary business documents.** A CA trusted to issue server certificates does not automatically authorize every certificate it issues to sign orders. Identity and purpose require explicit policy.

### 3.3. Authenticated keyset/JWKS or signed manifest

Multi-key systems often publish a registry containing `key ID (kid)`, algorithm, issuer, status, and public key material. The keyset can be fetched from an **authenticated HTTPS endpoint pinned to a trusted issuer**, or delivered as a **signed manifest** signed by a trusted root key.

To prevent unauthorized key replacement or replay of stale lists, metadata should include a version, expiration, revocation status, signature, and rollback protection.

Common mistakes:

- Treating `kid` as proof of signing authority. In reality, `kid` is only a **key lookup label** in a trusted registry, not a signature.
- Letting the payload choose the `alg` algorithm arbitrarily; enforce an **allowlist per issuer/message type**.
- Fetching public keys from an arbitrary `jku`/`x5u` URL supplied by the request. This opens the door to key-source spoofing and SSRF; use only preconfigured/allowlisted and authenticated endpoints.
- Using a key listed inside the manifest itself to self-sign the manifest without an **independent trust anchor**. That fails to establish where trust originates.

## 4. SHA-256 Fingerprint of SPKI

One way to bind key provenance is to store a fingerprint:

```text
SPKI pin = SHA-256( DER-encoded SubjectPublicKeyInfo )
```

In Java:

```java
byte[] digest = java.security.MessageDigest.getInstance("SHA-256")
        .digest(publicKey.getEncoded());
```

This produces **32 bytes**, which can be represented as hex or Base64 for configuration storage. The encoding representation does not alter the hash contents. On the receiver, compute the digest over the canonical SPKI and compare it with the provisioned digest:

```java
byte[] receivedDigest = MessageDigest.getInstance("SHA-256")
        .digest(receivedKey.getEncoded());
boolean trusted = MessageDigest.isEqual(expectedPin, receivedDigest);
```

Both snippets are meaningful only when `expectedPin` **comes from an independent trusted source**. `MessageDigest.isEqual` compares byte arrays, but it does not create trust on its own.

**Distinction:** an SPKI fingerprint is the SHA-256 of the **public key encoding**; a certificate fingerprint is the SHA-256 of the **entire DER certificate**. They differ. If an issuer renews a certificate while **keeping the same public key**, the certificate fingerprint changes while the SPKI pin may remain unchanged. Both parties must agree on what is being pinned.

Pinning creates a strong binding to an approved key, but carries **operational risk** when keys expire, providers change, or keys are compromised or lost. For standard HTTPS applications, prefer proper TLS/PKIX validation; use pinning only when justified by requirements with a rotation and recovery plan.

## 5. Complete Java Program: Demonstrating Key Substitution

The file `PublicKeyTrustDemo.java` below uses Ed25519, SPKI, Base64, and SHA-256 fingerprints. Publisher and verifier run in the same process so the example is self-contained; deriving `trustedPin` from the publisher's public key **simulates** the verifier having been securely provisioned beforehand.

**Warning:** in production, **never** compute the expected fingerprint from a key arriving in a request, and do not allow an attacker to alter pin configuration. A real application must obtain trust anchors from an authenticated channel, protected configuration, PKI, or a verified signed key manifest.

The program simulates an attacker generating a key and signing a forged message. The output `attackerMathValid=PASS` demonstrates the threat: the forged signature verifies mathematically with the attacker's key, yet **is rejected because it fails to match the publisher's trust anchor**.

### 5.1. Complete source code

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.InvalidKeySpecException;
import java.security.spec.X509EncodedKeySpec;
import java.util.Arrays;
import java.util.Base64;

public final class PublicKeyTrustDemo {
    private static void check(String label, boolean success) {
        if (!success) {
            throw new AssertionError(label + " FAILED");
        }
        System.out.println(label + "=PASS");
    }

    private static byte[] sha256(byte[] bytes) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    }

    private static byte[] sign(PrivateKey key, byte[] data) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(key);
        signer.update(data);
        return signer.sign();
    }

    private static boolean verify(
            PublicKey key, byte[] data, byte[] signature) throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(key);
        verifier.update(data);
        return verifier.verify(signature);
    }

    private static boolean verifyIfTrusted(
            byte[] expectedPin,
            PublicKey candidate,
            byte[] data,
            byte[] signature) throws Exception {
        // In production, expectedPin must come from an authenticated channel.
        byte[] actualPin = sha256(candidate.getEncoded());
        if (!MessageDigest.isEqual(expectedPin, actualPin)) {
            return false;
        }
        return verify(candidate, data, signature);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair publisher = generator.generateKeyPair();
        byte[] message = "catalog:v1:42".getBytes(StandardCharsets.UTF_8);
        byte[] signature = sign(publisher.getPrivate(), message);

        // Simulation: a pin has ALREADY been received securely and trusted.
        byte[] trustedPin = sha256(publisher.getPublic().getEncoded());

        // In-band data may carry a SPKI public key and the signature.
        String spkiBase64 = Base64.getEncoder()
                .encodeToString(publisher.getPublic().getEncoded());
        byte[] decodedSpki = Base64.getDecoder().decode(spkiBase64);
        PublicKey received = KeyFactory.getInstance("Ed25519")
                .generatePublic(new X509EncodedKeySpec(decodedSpki));

        check("spkiRoundTrip",
                Arrays.equals(received.getEncoded(),
                        publisher.getPublic().getEncoded()));
        check("pinMatches",
                MessageDigest.isEqual(trustedPin,
                        sha256(received.getEncoded())));
        check("trustedSignature",
                verifyIfTrusted(trustedPin, received, message, signature));

        byte[] changedMessage = "catalog:v1:43"
                .getBytes(StandardCharsets.UTF_8);
        check("tamperRejected",
                !verifyIfTrusted(trustedPin, received,
                        changedMessage, signature));

        KeyPair attacker = generator.generateKeyPair();
        byte[] fakeMessage = "catalog:v1:999"
                .getBytes(StandardCharsets.UTF_8);
        byte[] fakeSignature = sign(attacker.getPrivate(), fakeMessage);

        // Math works with attacker-supplied key; identity is NOT proved.
        check("attackerMathValid",
                verify(attacker.getPublic(), fakeMessage, fakeSignature));
        check("attackerPinMismatch",
                !MessageDigest.isEqual(trustedPin,
                        sha256(attacker.getPublic().getEncoded())));
        check("attackerNotTrusted",
                !verifyIfTrusted(trustedPin, attacker.getPublic(),
                        fakeMessage, fakeSignature));

        check("wrongPublicKeyRejected",
                !verify(attacker.getPublic(), message, signature));
        check("signatureLength", signature.length == 64);

        boolean invalidSpkiRejected = false;
        try {
            KeyFactory.getInstance("Ed25519")
                    .generatePublic(new X509EncodedKeySpec(new byte[]{1, 2, 3}));
        } catch (InvalidKeySpecException expected) {
            invalidSpkiRejected = true;
        }
        check("invalidSpkiRejected", invalidSpkiRejected);

        boolean invalidBase64Rejected = false;
        try {
            Base64.getDecoder().decode("not base64!!!");
        } catch (IllegalArgumentException expected) {
            invalidBase64Rejected = true;
        }
        check("invalidBase64Rejected", invalidBase64Rejected);
    }
}
```

### 5.2. Compilation, execution, and stdout

In the directory containing the file, using JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 PublicKeyTrustDemo.java
java PublicKeyTrustDemo
```

**Exact stdout:**

```text
spkiRoundTrip=PASS
pinMatches=PASS
trustedSignature=PASS
tamperRejected=PASS
attackerMathValid=PASS
attackerPinMismatch=PASS
attackerNotTrusted=PASS
wrongPublicKeyRejected=PASS
signatureLength=PASS
invalidSpkiRejected=PASS
invalidBase64Rejected=PASS
```

### 5.3. Explanation of key cases

- `spkiRoundTrip=PASS`: the Ed25519 public key SPKI is Base64-encoded, decoded, and reconstructed via `KeyFactory` without losing key material.
- `pinMatches=PASS`: the SHA-256 SPKI of the received key matches the expected pin simulated from a trusted enrollment phase.
- `trustedSignature=PASS`: `verify` is called only after the pin matches, and the publisher's signature is accepted.
- `tamperRejected=PASS`: the publisher signed `"catalog:v1:42"`, so the signature is no longer valid for `"catalog:v1:43"`.
- `attackerMathValid=PASS`: the attacker signs forged data with their own private key, and the signature **is mathematically valid** when verified with the attacker's public key.
- `attackerPinMismatch=PASS`: the attacker's key differs from the provisioned publisher key.
- `attackerNotTrusted=PASS`: the workflow that integrates trust prior to verification **rejects the attacker**, even though the attacker's signature matches the attacker's key.
- `wrongPublicKeyRejected=PASS`: the legitimate publisher signature does not match the attacker's public key.
- `signatureLength=PASS`: Ed25519 signatures are always 64 bytes.
- `invalidSpkiRejected=PASS`: malformed DER/SPKI is rejected by `KeyFactory` with `InvalidKeySpecException`.
- `invalidBase64Rejected=PASS`: syntactically invalid Base64 is rejected prior to key parsing.

Private keys are generated ephemerally on each run. **Never** use in-process pin derivation as security proof for network requests. Security depends on **the provenance of `expectedPin`**, not on the strength of `SHA-256` when comparing against an untrusted value.

## 6. Real-World System Integration Workflow

A message verification service can follow this sequence:

1. **Determine the expected issuer/tenant** from the endpoint, access policy, or authenticated context; never blindly trust an issuer field inside the payload.
2. **Select the algorithm by policy**, such as `Ed25519` for the corresponding issuer. Do not let a header request an algorithm outside the allowlist, including `none`.
3. **Look up the authorized public key** by issuer + `kid` in an authenticated registry. `kid` is only a lookup hint, not proof of identity.
4. If the key arrives in a certificate, **validate the certificate path and key usage permissions** before calling `getPublicKey()`. If the key arrives as SPKI, compare its fingerprint against a securely provisioned pin or validate via an equivalent trust policy.
5. Check key status: `active`, not revoked, matching purpose, within allowed signing validity window, matching tenant.
6. Validate payload bytes: format, size limits, charset/serialization/canonicalization, and schema version.
7. Run `Signature.initVerify → update → verify`; accept `true` only once trust conditions are met.
8. Check anti-replay/freshness (nonce, sequence, expiration, audience) bound within the signed data.
9. **Fail closed**: any parse error, decode error, key mismatch, `SignatureException`, PKIX failure, or `verify=false` must prevent the transaction from being processed as authenticated.

Merely checking a mathematical signature against a syntactically valid key **does not guarantee** the key is authorized to approve orders, transfer funds, issue artifacts, or assert identity.

### Illustrative registry metadata (for demonstration only)

```json
{
  "issuer": "vendor-A",
  "kid": "ed25519-2026-01",
  "algorithm": "Ed25519",
  "spkiSha256": "BASE64_OF_TRUSTED_DIGEST",
  "status": "ACTIVE",
  "purpose": "order-approval",
  "notBefore": "2026-01-01T00:00:00Z",
  "notAfter": "2027-01-01T00:00:00Z"
}
```

This is a **hypothetical data model**, not a universal schema for every protocol. A registry is trustworthy only when **its creation and update processes are authenticated, access-controlled, and audited**. If an attacker can modify the `issuer → pin` mapping itself, every subsequent comparison risks accepting forged keys.

## 7. Is Distribution Over HTTPS Enough?

HTTPS provides integrity and authentication of the **TLS endpoint** according to trust policy and hostname verification. It can be a useful channel for retrieving an issuer's public keys, with clear caveats:

- The endpoint URL/domain must **be configured or discovered via a trusted source** matching the issuer; never let an untrusted payload pick the key URL.
- Enforce TLS certificate validation and hostname verification; **never install an accept-all TrustManager** or disable hostname checks.
- Authenticating the distribution endpoint **does not automatically mean** every key in the response is authorized to sign every document type. Identity/purpose mapping is required.
- Enforce redirect limits, payload size limits, timeouts, caching rules, keyset versioning, and anti-rollback controls.
- If the workflow requires high assurance, add a signature from a trust anchor over the key manifest itself.

Java provides `java.net.http.HttpClient` for HTTPS; exact usage depends on the product's trust store and endpoint authentication mechanism. The standalone example above makes no HTTP requests to avoid implying that an arbitrary URL grants trust by itself.

**Operational note:** SPKI pinning in TLS differs from pinning the fingerprint of an **application signing key**. They may be related, yet belong to different policies. Do not treat a valid TLS certificate as a blanket license to sign arbitrary business payloads.

## 8. Key Rotation, Revocation, and Rollback Protection

A system with sound key provenance must plan for key expiration, loss, compromise, or algorithm migration.

### 8.1. Controlled key rotation

1. Generate a new key pair, protecting the private key in an appropriate key-management solution (keystore/KMS/HSM per policy).
2. Register the new public key in the trusted registry with a new `kid`, issuer, purpose, and validity timestamps.
3. Distribute the new key metadata **over an authenticated channel**. When using pinning, support a bounded transition window or predefined recovery procedure.
4. Once verifiers know the new key, switch the signer over to it.
5. Stop accepting the old key per policy, unless separate rules govern **historical signature verification**.
6. Upon suspected private key compromise, perform **emergency revocation** and stop accepting new requests signed with that key.

Beware of stale keysets whose manifest signatures are still valid: an attacker can replay an expired keyset and **resurrect a revoked key**. Metadata needs a version/sequence or monotonic epoch, expiry, and rollback rejection; these fields must be protected inside the signed portion of the manifest.

### 8.2. Historical document signatures vs. new requests

Verifying signatures on documents archived for years may require retaining old public keys/certificates and signing-time evidence. That is distinct from **allowing a revoked key to sign new transactions**. Separate "historical verification" policy from "current authorization" policy.

**Do not rely on `Signature.verify == true` alone for time-based authorization**: the signature API has no knowledge of active/revoked status or application rules.

## 9. Binding Signatures to Context and Replay Protection

Even when a public key is **correct and trusted**, an attacker can replay a previously valid request verbatim along with its signature. A signature alone does not prove freshness.

Depending on the protocol, the following fields should be inside the **signed data**:

- Issuer/tenant, audience, and intended purpose.
- Business payload and schema version.
- Timestamp, expiry window, nonce/request ID, or sequence number.
- Sensitive parameters such as amount, recipient, and permission scope.
- Context information needed to prevent cross-protocol signature reuse (domain separation).

The server must store/check nonces or sequences per policy to **prevent replay**. If expiry or nonce is passed outside the signed data without other protection, an attacker can modify it freely.

With JSON, two documents having the same structure but different field order or whitespace can have **different bytes**. Java `Signature` verifies the **exact bytes passed to `update`**, without canonicalizing JSON. Agree explicitly on raw bytes or a canonicalization standard, charset, and newline convention.

## 10. Testing Mandatory Rejection Cases

| Case | Expected result |
| --- | --- |
| Valid issuer, verified key, and valid signature | Accept if policy/freshness checks also pass |
| Message modified after signing | Reject due to invalid signature |
| Attacker self-signs with own private key and supplies matching public key | `verify` with attacker key **may return true**, but **trust check must reject** |
| Syntactically invalid public key Base64 | `IllegalArgumentException` from decoder, reject |
| Corrupted SPKI or wrong algorithm | `InvalidKeySpecException`/parse error, reject |
| Key ID absent from registry | Reject, do not fetch from untrusted endpoint |
| Issuer or tenant mismatches key authorization | Reject even if signature math passes |
| Expired or revoked key | Reject new requests |
| Signed keyset that is a rolled-back older version | Reject per anti-rollback policy |
| Header requests algorithm outside policy | Reject, no algorithm downgrade |
| Previously processed request replayed verbatim | Reject per nonce/sequence/time window |
| Parseable X.509 certificate whose chain lacks a valid trust anchor | Reject, parsing is not PKIX validation |

### Do not forget error paths

In Java, handle:

- `IllegalArgumentException` when Base64 is invalid or request data has invalid offset/length.
- `InvalidKeySpecException` when SPKI cannot construct a key for the requested algorithm.
- `InvalidKeyException` when the signature algorithm rejects the key.
- `SignatureException` when engine state or signature cannot be processed normally.
- `NoSuchAlgorithmException` if the algorithm/provider is unavailable.
- `CertPathValidatorException` or PKIX/JSSE errors when chain/trust validation fails.

**Never** turn any exception into successful authentication. A system can return a uniform external error to avoid information disclosure while internal logs distinguish `UNTRUSTED_KEY`, `BAD_FORMAT`, `INVALID_SIGNATURE`, `EXPIRED_OR_REVOKED_KEY`, and `SYSTEM_ERROR`.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Immediately trusting a public key attached to a request | Attacker self-signs validly with own key | Authenticate key provenance independently of payload |
| Computing `expectedPin` from the received key itself | Comparison always passes | Store approved pins/keys from a secure source |
| Confusing SPKI with an X.509 certificate | Assuming `KeyFactory` verified a CA | Use PKIX or policy-driven pinning |
| Calling only `certificate.checkValidity()` | Fails to check chain, issuer, and purpose | Validate full cert path and identity |
| Allowing arbitrary `jku` fetching from requests | SSRF / key substitution | Allowlist sources and bind issuer |
| Trusting `kid` like a signature or secret | Attacker can supply any `kid` | Use `kid` only to look up in a trusted registry |
| Trusting attacker-selected `alg` | Algorithm confusion / downgrade risk | Fixed algorithm allowlist per issuer |
| Disabling hostname validation or using an accept-all TrustManager | Loss of TLS authentication | Use standard JSSE / trust store |
| Pinning a single key without backup/rotation | Key change breaks connectivity | Controlled pin rotation and recovery procedure |
| Not blocking keyset rollback | Revoked keys can reappear | Protect version/expiry/monotonic state |
| Skipping tenant/purpose checks | Party A's signature used for Party B | Bind issuer, scope, and purpose to the key |
| Skipping replay checks | Valid old signed requests reused repeatedly | Include nonce/sequence/expiry in signed message |
| Comparing SPKI pin with whole-certificate hash | Two fingerprints hash different objects | Standardize on SPKI DER or certificate DER |
| Printing private keys to logs | Signing authority exposed | Protect private keys, never log secrets |
| Thinking a SHA-256 pin creates trust by itself | Fingerprint merely hashes bytes | The source of the expected pin is the trust anchor |
| Looking only at `verify == true` to grant access | Misses identity, key status, and replay policy | Enforce full trust + signature + policy |

## 12. Exercises and Answers

**Exercise 1.** A server receives a public key, message, and signature from a request; `Signature.verify(...)` returns `true`. Has the server proved the message came from partner A?

**Answer:** No. The server only proved the signature matches the key **supplied by the request**. It must verify via a trusted source that the key belongs to A.

**Exercise 2.** Does using `X509EncodedKeySpec` successfully allow concluding that a key was CA-issued and validated?

**Answer:** No. SPKI only represents a public key. Certificate chains and trust anchors are separate concepts.

**Exercise 3.** Why is computing `expectedPin = SHA256(receivedKey.getEncoded())` upon receiving a request and comparing it to the received key wrong?

**Answer:** Because an attacker controls both the candidate and the "expected" value, making the comparison always match. The expected pin must come from an independent, trusted provisioning process.

**Exercise 4.** Does `kid` prove the signer's identity? If `kid` is not in the registry, should you fetch an arbitrary `jku` URL from the request?

**Answer:** `kid` is not proof of identity; it only selects a key from the registry. Never fetch arbitrary URLs due to fake key-source risks and SSRF.

**Exercise 5.** When an old private key is compromised but signatures made with it still verify `true`, should new requests be accepted?

**Answer:** No. The cryptographic math does not check revocation status; key revocation/validity policies must be enforced.

**Exercise 6.** A transaction was verified successfully yesterday. Today an attacker resends the exact same signature and bytes. What is missing?

**Answer:** Replay protection using a nonce/sequence, timestamp/expiry, audience, and signed context data verified on the server.

## Key Takeaways

**A public key is public, but its provenance must be authenticated.** SPKI/Base64 formats, X.509 certificates, or JWKS lists are merely distribution vehicles. A key is trustworthy only when bound to an issuer/tenant/purpose by an independent trust anchor—through secure provisioning, PKIX, or validly signed metadata. Only after that does Java run `Signature.initVerify → update → verify` on the bytes. A `true` signature result **never** replaces key provenance authentication, expiration checks, revocation status, and replay protection.

### Current Reference Documentation

- [Java SE 17 — PublicKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/PublicKey.html)
- [Java SE 17 — X509EncodedKeySpec / SubjectPublicKeyInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/X509EncodedKeySpec.html)
- [Java SE 17 — KeyFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyFactory.html)
- [Java SE 17 — Signature](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/Signature.html)
- [Java SE 17 — MessageDigest and isEqual](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)
- [Java SE 17 — CertPathValidator (PKIX)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/cert/CertPathValidator.html)
- [Oracle Java PKI Programmer's Guide](https://docs.oracle.com/en/java/javase/17/security/java-pki-programmers-guide.html)
- [OpenJDK JEP 339 — EdDSA since Java 15](https://openjdk.org/jeps/339)
