# Key Identifiers, Format Versioning, and Key Rotation in Digital Signature Integration (Java 15+)

## 1. The Real-World Problem When Signatures Enter Production

When an application signs a byte sequence, calling `Signature.getInstance("Ed25519")`, `initSign(...)`, `update(...)`, and `sign()` solves only **half** the problem. The receiving system also needs to know:

1. **Which public key** is authorized to verify the signature? How do you locate the right key when the application manages dozens or hundreds of keys?
2. **Which signed data format version** is being used? How does the receiver interpret message bytes and headers?
3. **Which signature algorithm and variant** apply? Is the receiver allowed to trust an `alg` value self-declared by the sender?
4. During **key rotation / rollover**, how are signatures issued under the old key verified, and when should acceptance stop?
5. When a key is **compromised or revoked**, what policy governs old versus new signatures?

This lesson focuses on **signature integration**, not solely EdDSA theory. Java 15 added Ed25519/Ed448 and EdEC types via JEP 339; these JCA APIs remain current in modern Java. The concepts of key identification, signed format versioning, and key lifecycle apply to other digital signature systems as well.

**Core principle:** the receiver must use only **a public key already present in a trusted key set**, matched by `kid` and algorithm policy; never accept an arbitrary public key bundled by the sender and conclude that a passing signature check authenticates the sender.

## 2. Three Axes to Keep Separate: `kid`, `version`, and `alg`

A signed message can conceptually look like:

~~~text
{
  "format": "SIG1",
  "kid": "...",
  "alg": "Ed25519",
  "payload": "<base64url bytes>",
  "signature": "<base64url bytes>"
}
~~~

This is an **illustrative model**; it is not a complete JSON Web Signature (JWS) and not a production-ready wire format. If implementing formal JSON/JWS/COSE, adhere to the full standard.

| Field | Purpose | Changes on key rotation? | Rule |
| --- | --- | --- | --- |
| `kid` — Key ID | Selects the public key record from a trusted key store | **Usually yes** | Not a private key; does not grant trust by itself |
| `format` / `version` | Specifies how to parse and construct the **signed** byte sequence | **Not necessarily** | Changes only when format/canonicalization/protocol actually changes |
| `alg` | Identifies the signing algorithm or profile, e.g., Ed25519/Ed448 | Possibly | Must match policy and the trusted public key |
| `payload` | Content to authenticate | Per message | Must preserve exact bytes; do not sign "visually similar content" |
| `signature` | Signature over the specified byte sequence | Per signing operation/message | Verified with an authorized key and correct algorithm |

**Do not conflate the three axes:**

- **Key rotation**: key A (Ed25519) → key B (Ed25519 or Ed448). `kid` changes; `format=SIG1` can remain unchanged.
- **Format upgrade**: `SIG1` → `SIG2` due to changes in byte encoding, canonicalization, or fields. The same key may still be used, but versioning and compatibility must be managed.
- **Algorithm migration**: Ed25519 → Ed448. This is a cryptographic profile change; it may accompany rotation, yet **does not automatically require changing the wire format** if the format supports multiple algorithms.

Keeping these separate is vital when multiple application versions run concurrently during deployments.

## 3. `kid`: A Key Identifier, Not Proof of Key Trustworthiness

`kid` is an identifier string that helps the verifier **locate the right key**. RFC 7517 (JSON Web Key, Section 4.5) allows using `kid` to select keys in a JWK Set during rollover; **the structure of `kid` is not mandated**, though distinct keys should have distinct identifiers within the same usage scope.

Two common approaches exist:

### 3.1. Management-system-assigned IDs

~~~text
tenant-west:signing:2026-11
tenant-west:signing:2027-02
~~~

Values are business labels allocated **uniquely within a trust domain**, such as an issuer/tenant/application. Maintain a durable mapping:

~~~text
(issuer, kid) → publicKey, allowedAlgorithm, lifecycleStatus,
                validFrom, validUntil, policyVersion
~~~

A `kid` is **not globally unique** if every tenant has `"key-1"`. The verifier must establish **an authenticated issuer/trust domain or one selected via a trusted channel** before querying the key store.

### 3.2. IDs derived from a public key fingerprint

The example in this lesson uses:

~~~java
String kid = Base64.getUrlEncoder().withoutPadding()
    .encodeToString(
        MessageDigest.getInstance("SHA-256")
            .digest(publicKey.getEncoded()));
~~~

For Ed25519/Ed448 public keys from software providers that allow export, `getEncoded()` typically returns `SubjectPublicKeyInfo` (SPKI) DER, **not** the raw 32/57-byte public key defined in RFC 8032. SHA-256 outputs 32 bytes, so unpadded base64url is **43 characters** long.

**Conditions to understand:**

- The fingerprint must be computed over a **standardized or predefined byte representation**, without mixing raw Ed25519 and SPKI DER.
- Two mathematically equivalent key objects can have **different byte encodings**; fingerprints over different encodings will differ. The protocol must standardize the encoding.
- Using the **full SHA-256** minimizes ID collision risk; if truncating fingerprints, evaluate collision probability and enforce collision detection.
- If the provider/HSM does not permit exporting the public key in this form, use an ID assigned by the key management system, a certificate ID, or an **authenticated** alternative rather than guessing from missing values.
- **`kid`—even when hashed from a public key—never proves trustworthiness on its own**. An attacker can also generate a key pair, compute its `kid`, and sign with it. Accept a key only after it has been enrolled into a **trusted registry** through an authorized process.

**Never reuse a `kid` for a different public key** within the same trust domain, even after the old key is revoked. Registry ingestion should detect duplicate IDs with mismatched bytes and reject them to prevent silent key substitution.

## 4. Trust Registry: What Data Must Reside on the Verifier?

The verifier needs an **explicit list of authorized keys**, loaded from a trusted source (signed configuration, KMS, authenticated/issuer-pinned JWKS, or validated certificates).

A record typically includes:

| Attribute | Meaning |
| --- | --- |
| `issuer` or `tenant` | Trust partition and namespace for `kid` |
| `kid` | Key identifier within that namespace |
| `publicKey` | Trusted public key for verification; may be SPKI DER or a verified handle/certificate |
| `allowedAlgorithm` | e.g., **Ed25519** or **Ed448**; never taken blindly from a header |
| `status` | `ACTIVE`, `VERIFY_ONLY`, `REVOKED`, `EXPIRED`, etc., per policy |
| `notBefore` / `notAfter` | Validity bounds and acceptance windows per application rules |
| `source` / `policyVersion` | Authorization source, audit trail, and applied policy |

Example verification flow:

~~~text
Receive envelope
     │
     ▼
Check schema / size / format version
     │
     ▼
Select authenticated trust domain → look up kid
     │
     ▼
Fetch publicKey, algorithm, and status from trusted registry
     │
     ▼
Compare header alg against allowed algorithm
     │
     ▼
Reconstruct exact signed bytes per format version
     │
     ▼
Signature.initVerify(trustedPublicKey)
Signature.update(signedBytes)
Signature.verify(signature)
     │
     ▼
Apply time/policy/replay checks → accept or reject
~~~

**Reject unknown `kid` values**; never issue uncontrolled HTTP requests to a URL specified in the message to fetch new keys. Adding new keys must be an **authenticated administrative action** or an automated update from a **pinned, protected source**, never dictated by the message sender.

In multi-tenant environments, select keys within the **correct namespace** so a valid signature from tenant B is never accepted for tenant A simply because both share a `kid` string.

## 5. Versioning: Which Exact Bytes Are Signed and Why Do Headers Matter?

### 5.1. Do not sign only the payload and leave `format/kid/alg` unsigned

A common design flaw:

~~~text
signature = Sign(privateKey, payload)
envelope  = {format, kid, alg, payload, signature}
~~~

When `format`, `kid`, or `alg` is **outside** the signed region, an attacker can modify metadata, potentially causing misinterpretation of the algorithm, key, or policy. Even if other checks catch some tampering, it is far better to ensure **critical metadata is explicitly authenticated**.

Illustrative design:

~~~text
signedBytes = CanonicalEncode(
    DOMAIN, formatVersion, kid, alg, payloadBytesOrCanonicalPayload
)
signature = Sign(privateKey, signedBytes)
~~~

`DOMAIN` is a constant identifying the application/protocol context (e.g., `demo.example/signature-envelope`). It mitigates the risk of a signature being mistakenly accepted in **another application context** sharing the same key or bytes.

**Java has no universal `CanonicalEncode` function for every format.** Both sides must follow the published encoding rules: field order, data types, byte order, length prefixes, UTF-8 encoding, base64url formatting, and how missing versus empty fields are distinguished.

### 5.2. Pitfalls of naive string concatenation

~~~text
("ab", "c") → "abc"
("a", "bc") → "abc"
~~~

Signing `kid + payload` without length prefixes or safe delimiters allows two distinct field pairs to yield the **same byte sequence**. Section 9 uses `DataOutputStream.writeInt(length)` followed by each field's UTF-8 bytes, eliminating this ambiguity.

With JSON, never assume two serializations produce identical bytes. `{"a":1,"b":2}` and `{"b":2,"a":1}` carry the same application meaning yet differ in bytes. Choose one of two strategies:

1. **Sign the exact wire bytes of the payload**; the verifier must receive the unmodified original bytes without parsing and re-serializing before verification.
2. **Define/follow a standard canonicalization** for that data type so both sides produce identical output.

Never use `Map`/`object.toString()` as canonicalization. For JSON signatures/JWS, use a **compliant JWS/JOSE/COSE library** instead of inventing a custom protocol with a standard-sounding name.

### 5.3. Separating format version from key version

| Event | `kid` | `format` | Action |
| --- | --- | --- | --- |
| Generate new key with same algorithm | Changes | Can remain | Register new public key in trusted registry |
| Switch Ed25519 to Ed448 | Changes | Can remain if format supports it | Update allowlist policy and verify receiver provider support |
| Change canonicalization | Can remain | **Should change** | Document new rules for building signed bytes |
| Change payload schema affecting signing | Can remain | Per protocol design | Verify compatibility and signed data scope |
| Revoke compromised private key | Do not reuse ID | No forced change | Stop signing with old key, enforce verify/revocation policy |

**Do not use a format version number in place of `kid`**: `"v2"` cannot distinguish keys when multiple issuers/tenants or overlapping rollover keys coexist. **Do not bump `format` just because a key rotated**, as that unnecessarily forces all consumers to update their parsers.

### 5.4. Fail closed on unknown versions

If the verifier only supports `SIG1`, an envelope declaring `SIG2` must be rejected with a controlled protocol error. Do not attempt to parse `SIG2` as `SIG1` on a "best-effort" basis and guess how to verify it.

When multiple versions are simultaneously supported, **keep decoding and signed-byte construction isolated per version** during a planned transition period. Never rely on implicit normalization that could silently shift across library or JVM upgrades without testing.

## 6. Zero-Downtime Key Rotation Workflow

Consider key A currently signing, preparing to rotate to key B.

### 6.1. Lifecycle states

| State | Allowed to create **new** signatures? | Can verify old signatures? | Interpretation |
| --- | --- | --- | --- |
| `STAGED` | No | Per staging policy | Public key distributed, signing not yet enabled |
| `ACTIVE` | Yes | Yes | Key currently authorized for signing |
| `VERIFY_ONLY` | **No** | **Yes** within policy window | Preserves compatibility for in-flight/older messages |
| `REVOKED` | No | **No** under strict blocking policy | Key is no longer trusted for acceptance |
| `RETIRED/DELETED` | No | Depends on retained public record/retention | Private material and metadata cleaned up per policy |

**This is an application state model**, not mandatory enums built into Java JCA. An organization may also define `COMPROMISED`, `SUSPENDED`, time-bounded validity, or partitioning by tenant/purpose.

**`REVOKED` is distinct from merely "old"**: a retired key can be completely uncompromised and simply no longer used for new signatures (`VERIFY_ONLY`). A key revoked due to compromise or invalidation requires stricter handling.

### 6.2. Safe rollout order

1. **Generate key B** using an appropriate CSPRNG/provider/KMS; never reuse private seed A.
2. **Assign a unique `kidB`**, registering public key B, its algorithm, policy, and authorization source. Announce/distribute the public key over a **trusted channel** with auditing and a rollback plan.
3. **Distribute public key B to all verifiers first**, while A continues signing. Verify every deployment cluster has loaded B and supports B's algorithm.
4. **Switch the signer to B** via controlled configuration; emit `kidB` on new messages. Transition A to `VERIFY_ONLY`.
5. **Keep A for verification** during an overlap window covering maximum message lifetime, caches, queues, retries, and processing lag.
6. After the window closes or upon a security event, **stop accepting A** per policy; clean up private material and retain public registry/tombstone records per retention/audit rules while preventing `kidA` reuse.

~~~text
Time ───────────────────────────────────────────────────────────►

Signer:      [ sign with A ]────┐
                                └─[ sign with B ]───────────────►

Verifier:    [ accept A ]───────────────────────┐
                          [ accept B ]──────────┴───────────────►

                          ↑
                Key B must reach verifiers
                BEFORE the signer switches to B.
~~~

If the signer switches before older verifiers receive B, new signatures will be rejected due to **unknown kid** even though the cryptographic algorithm works properly.

### 6.3. Distributed systems and rotation races

- Maintain **a clearly governed active-signing-key directive**; avoid having each instance pick keys based on unsynchronized local clocks.
- When distributing the registry via caches, consumers may briefly lack B. Design TTLs, refresh mechanisms, source authentication, canary checks, and `unknown kid` rate monitoring.
- Separate **signer** privileges (private key) from **verifier** privileges (public key). Verifiers never need copies of the private seed.
- Maintain audit logs recording who activated/revoked keys, registry versions, and change timestamps; never log private material.
- Do not automatically try "every key in the registry" when a `kid` is missing: it is expensive, masks configuration errors, and increases cross-trust confusion risk.

### 6.4. Compromise revocation differs from routine rotation

If private key A is compromised, do not merely move it to `VERIFY_ONLY` as in routine rotation. Anyone holding the leaked private key can forge new signatures cryptographically indistinguishable from valid ones. **A signature alone does not prove it was created before the compromise.**

Depending on policy, you may need to:
- Immediately stop signing with A and push **revocation** to all verifiers.
- Reject A even on purportedly old data, or apply archival rules backed by **trusted timestamps/time evidence**.
- Re-evaluate previously accepted transactions, issue new key B, notify incident response, and audit.
- Keep `kidA` in a revoked/tombstone state so the ID is never reassigned.

**Do not treat a signature "bundled with a timestamp" as trusted proof of signing date**: a self-declared timestamp can be backdated by anyone possessing the compromised private key. Long-term archival signatures require proper time-evidence records and corresponding verification policies.

## 7. Defending Against Metadata and Algorithm Confusion Attacks

### 7.1. Never trust `alg` solely because it appears in the envelope

If a message claims `alg=Ed25519` or `alg=Ed448`, the verifier must:

1. Extract `kid` within the **established trust domain**.
2. Look up the **authorized public key** and `allowedAlgorithm` from that record.
3. **Reject** if `alg` does not match the allowed algorithm, or if the algorithm is not in the system allowlist.
4. Instantiate `Signature` using the **trusted algorithm from the registry record**, never executing an unvalidated sender-supplied algorithm name.
5. Verify **signed metadata** alongside the payload, rejecting header edits that alter interpretation.

Never include a branch like "unknown algorithm skips signature check". Never equate `"none"`, aliases, or other algorithms with a valid signature. Specifically, `"Ed25519"` and `"Ed448"` in the demo are standard JCA names; do not assume these identifiers match JOSE `alg` values across all specifications/protocols.

### 7.2. Never accept an in-message public key as an implicit trust root

~~~text
{ kid, alg, publicKeyFromSender, payload, signature }
~~~

If the verifier takes `publicKeyFromSender` and calls `verify`, an attacker can generate their own key pair, sign a forged payload, and supply their public key. `verify=true` then provides **no** authentication of the intended identity.

If a protocol legitimately embeds keys in messages, it must enforce a **separate attestation step** (pinned certificate chain/issuer, trust anchor, authorization channel, and matching policy). `kid` is a selector, **not a root of trust**.

### 7.3. Never pass `kid` directly into URLs or file paths

A `kid` string coming from a partner or user may contain special characters; **never concatenate it into file paths, SQL queries, fetched URLs, or unescaped log keys**. Use registered records and validated/parameterized lookups. When using JWK/JWKS, fetch keys solely from **preconfigured trusted sources**, never following arbitrary URLs supplied inside tokens.

### 7.4. Size limits and canonical representation checks

Incoming messages can be oversized or malformed. Enforce:
- Byte limits on the envelope, payload, signature, and individual fields.
- Schema/version allowlists and bounds on `kid` and `alg`.
- **Canonical** base64url validation if required by the format, rejecting multiple equivalent encodings when disallowed.
- Parsers that reject duplicate JSON keys, duplicate headers, varied numeric encodings, or out-of-contract Unicode normalization.
- Rate limiting and resource controls under high signature verification load.

Input validation and cryptographic verification are **two separate stages**. Prevent missing/malformed inputs from causing unhandled verifier exceptions or resource exhaustion.

## 8. How Java 15+ Connects to Ed25519/Ed448

Java 15 added EdDSA support in JCA via JEP 339. Current APIs:

| API | Role | Example |
| --- | --- | --- |
| `KeyPairGenerator` | Generates EdDSA asymmetric keys | `getInstance("Ed25519")` or `getInstance("Ed448")` |
| `Signature` | Signs or verifies bytes | `getInstance("Ed25519")` / `getInstance("Ed448")` |
| `KeyFactory` | Imports encoded public keys / `KeySpec` | `getInstance("Ed25519")` |
| `MessageDigest` | Computes fingerprints if using hash-based IDs | `getInstance("SHA-256")` |
| `PublicKey.getEncoded()` | Usually returns SPKI DER on exportable providers | Used per identification/format contract |
| `Base64.getUrlEncoder()` | Encodes bytes as URL-safe text | `withoutPadding()` per chosen format |

For applications using `EdDSAParameterSpec` (Ed25519ctx, Ed25519ph, Ed448ph), **mode, prehash, and context** must also match between signer and verifier; these form part of the **signature profile** documented in the protocol and key policy. The code below uses **pure mode** Ed25519 and Ed448 to focus on identification and rotation.

**A performance/correctness note:** `Signature` is a mutable, stateful object (`initSign/verify → update → sign/verify`). Create a **separate instance per operation** rather than sharing a mutable `Signature` across concurrent requests. The trusted public key store can be centrally managed; each signing/verification session must be isolated per request.

### Signing the exact bytes defined by the format

The signer must pass the **exact normalized byte sequence** to `Signature.update(...)`. The receiver reconstructs those exact bytes. Never call `String.getBytes()` without an explicit charset; use UTF-8 or the specified encoding, and do not modify newlines or whitespace between signing and verification.

If a message carries only `payloadB64`, specify explicitly whether both sides sign over the **canonical base64url string** or the **raw decoded payload**, and enforce canonical encoding. The demo signs over the `payloadB64` string alongside metadata because the envelope stores that string; another format may equally choose raw bytes as long as both sides agree.

## 9. Complete Java Program: `kid`, Format Version, and Key Rollover

This is an **offline** demo using no third-party frameworks or libraries. It implements an **educational envelope** and **does not claim JWS/JWT/COSE compatibility**, nor does it replace security-audited protocol/validation libraries. Keys are generated at runtime by the JDK provider to avoid hardcoded private keys.

The program demonstrates:

1. Generating Ed25519 key A; deriving its ID from the SHA-256 of SPKI DER; registering it in the trusted registry.
2. Signing and verifying payload A under format `SIG1`, `kidA`, `alg=Ed25519`.
3. Proving that altering payload, algorithm, version, or `kid` fails verification.
4. Generating Ed448 key B, registering it; transitioning A to `VERIFY_ONLY` and B to `ACTIVE`.
5. During overlap, old signature A **still verifies**, while A **is no longer allowed to create new signatures** per policy.
6. New signatures from B use Ed448 with a different `kidB`, while **keeping `SIG1` unchanged**.
7. Revoking A; thereafter the program rejects old signature A per the **demo policy**, while B remains valid.

### 9.1. Canonicalization in this example

`bytesToSign` constructs bytes in a fixed order:

~~~text
length(DOMAIN) || UTF8(DOMAIN)
length(format) || UTF8(format)
length(kid)    || UTF8(kid)
length(alg)    || UTF8(alg)
length(payloadB64) || UTF8(payloadB64)
~~~

Here `length` is the byte count written via `DataOutputStream.writeInt` (4 bytes, big-endian) and `||` denotes byte concatenation. Because of length prefixes, shifting boundaries between two fields **cannot** yield the same input sequence. `DOMAIN` separates this example's signature usage from other applications.

**Warning:** this demo does not implement a network parser or comprehensive schema validation; fields are already Java objects. Production requires strict parsers, structural/length bounds, null handling, duplicate rejection, issuer/tenant metadata, and key provenance checks. Where a standard format exists, prefer **standards-compliant libraries** instead of deploying this format in production.

### 9.2. Complete code

Save as **`SignatureKeyRotationDemo.java`** (UTF-8):

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;

public class SignatureKeyRotationDemo {
    static final String FORMAT = "SIG1";
    static final String DOMAIN = "demo.example/signature-envelope";
    static final Base64.Encoder B64 = Base64.getUrlEncoder().withoutPadding();
    static final Base64.Decoder DECODER = Base64.getUrlDecoder();

    enum Status { ACTIVE, VERIFY_ONLY, REVOKED }

    static final class TrustedKey {
        final String kid;
        final String algorithm;
        final PublicKey publicKey;
        Status status;

        TrustedKey(String algorithm, PublicKey publicKey, Status status)
                throws GeneralSecurityException {
            this.kid = fingerprint(publicKey);
            this.algorithm = algorithm;
            this.publicKey = publicKey;
            this.status = status;
        }
    }

    static final class Envelope {
        final String format, kid, algorithm, payloadB64, signatureB64;

        Envelope(String format, String kid, String algorithm,
                 String payloadB64, String signatureB64) {
            this.format = format;
            this.kid = kid;
            this.algorithm = algorithm;
            this.payloadB64 = payloadB64;
            this.signatureB64 = signatureB64;
        }
    }

    static String fingerprint(PublicKey publicKey)
            throws GeneralSecurityException {
        byte[] spki = publicKey.getEncoded();
        if (spki == null) {
            throw new InvalidKeyException("This demo needs an encoded public key");
        }
        return B64.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(spki));
    }

    static void putTrusted(Map<String, TrustedKey> registry, TrustedKey key) {
        TrustedKey previous = registry.putIfAbsent(key.kid, key);
        if (previous != null && !Arrays.equals(
                previous.publicKey.getEncoded(), key.publicKey.getEncoded())) {
            throw new IllegalStateException("kid collision");
        }
    }

    static void field(DataOutputStream out, String value) throws Exception {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] bytesToSign(Envelope e) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        field(out, DOMAIN);
        field(out, e.format);
        field(out, e.kid);
        field(out, e.algorithm);
        field(out, e.payloadB64);
        out.flush();
        return buffer.toByteArray();
    }

    static Envelope sign(TrustedKey trusted, PrivateKey privateKey,
                         String text) throws Exception {
        if (trusted.status != Status.ACTIVE) {
            throw new IllegalStateException("key not active for signing");
        }
        String payloadB64 = B64.encodeToString(
                text.getBytes(StandardCharsets.UTF_8));
        Envelope unsigned = new Envelope(
                FORMAT, trusted.kid, trusted.algorithm, payloadB64, "");
        Signature signer = Signature.getInstance(trusted.algorithm);
        signer.initSign(privateKey);
        signer.update(bytesToSign(unsigned));
        return new Envelope(unsigned.format, unsigned.kid,
                unsigned.algorithm, unsigned.payloadB64,
                B64.encodeToString(signer.sign()));
    }

    static boolean canonicalBase64Url(String value) {
        try {
            return B64.encodeToString(DECODER.decode(value)).equals(value);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }
    }

    static boolean verify(Envelope e, Map<String, TrustedKey> registry)
            throws Exception {
        if (!FORMAT.equals(e.format)) return false;
        if (e.payloadB64.length() > 4096
                || e.signatureB64.length() > 1024) return false;
        if (!canonicalBase64Url(e.payloadB64)
                || !canonicalBase64Url(e.signatureB64)) return false;

        TrustedKey trusted = registry.get(e.kid);
        if (trusted == null || trusted.status == Status.REVOKED) return false;
        if (!trusted.algorithm.equals(e.algorithm)) return false;

        Signature verifier = Signature.getInstance(trusted.algorithm);
        verifier.initVerify(trusted.publicKey);
        verifier.update(bytesToSign(e));
        return verifier.verify(DECODER.decode(e.signatureB64));
    }

    public static void main(String[] args) throws Exception {
        Map<String, TrustedKey> trusted = new HashMap<>();
        KeyPair pairA = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        TrustedKey keyA = new TrustedKey(
                "Ed25519", pairA.getPublic(), Status.ACTIVE);
        putTrusted(trusted, keyA);

        Envelope old = sign(keyA, pairA.getPrivate(), "Hóa đơn 42 🌿");
        boolean initialValid = verify(old, trusted);
        System.out.println("format=" + old.format);
        System.out.println("initialAlgorithm=" + old.algorithm);
        System.out.println("initialValid=" + initialValid);
        System.out.println("kidLength43=" + (old.kid.length() == 43));

        Envelope editedPayload = new Envelope(old.format, old.kid,
                old.algorithm, B64.encodeToString(
                "Hóa đơn 43 🌿".getBytes(StandardCharsets.UTF_8)),
                old.signatureB64);
        boolean payloadEditedValid = verify(editedPayload, trusted);
        System.out.println("payloadEditedValid=" + payloadEditedValid);

        Envelope editedAlgorithm = new Envelope(old.format, old.kid,
                "Ed448", old.payloadB64, old.signatureB64);
        System.out.println("algorithmEditedValid=" +
                verify(editedAlgorithm, trusted));

        Envelope editedFormat = new Envelope("SIG2", old.kid,
                old.algorithm, old.payloadB64, old.signatureB64);
        System.out.println("versionEditedValid=" + verify(editedFormat, trusted));

        Envelope unknownKid = new Envelope(old.format, "unknown-kid",
                old.algorithm, old.payloadB64, old.signatureB64);
        System.out.println("unknownKidValid=" + verify(unknownKid, trusted));

        KeyPair pairB = KeyPairGenerator.getInstance("Ed448").generateKeyPair();
        TrustedKey keyB = new TrustedKey(
                "Ed448", pairB.getPublic(), Status.ACTIVE);
        putTrusted(trusted, keyB);
        keyA.status = Status.VERIFY_ONLY;

        Envelope rotated = sign(keyB, pairB.getPrivate(), "Hóa đơn 44 🌿");
        boolean oldValidDuringOverlap = verify(old, trusted);
        boolean newValid = verify(rotated, trusted);
        System.out.println("differentKid=" + !old.kid.equals(rotated.kid));
        System.out.println("oldValidDuringOverlap=" + oldValidDuringOverlap);
        System.out.println("oldStillActiveForSigning=" +
                (keyA.status == Status.ACTIVE));
        System.out.println("newAlgorithm=" + rotated.algorithm);
        System.out.println("newFormatUnchanged=" + rotated.format.equals(old.format));
        System.out.println("newSignatureBytes=" +
                DECODER.decode(rotated.signatureB64).length);
        System.out.println("newValid=" + newValid);

        Envelope editedKid = new Envelope(old.format, keyB.kid,
                old.algorithm, old.payloadB64, old.signatureB64);
        System.out.println("kidEditedValid=" + verify(editedKid, trusted));

        keyA.status = Status.REVOKED;
        boolean oldValidAfterRevoke = verify(old, trusted);
        boolean newValidAfterRevoke = verify(rotated, trusted);
        System.out.println("oldValidAfterRevoke=" + oldValidAfterRevoke);
        System.out.println("newValidAfterRevoke=" + newValidAfterRevoke);
        System.out.println("checks=" +
                (initialValid && old.kid.length() == 43
                 && !payloadEditedValid
                 && !verify(editedAlgorithm, trusted)
                 && !verify(editedFormat, trusted)
                 && !verify(unknownKid, trusted)
                 && !old.kid.equals(rotated.kid)
                 && oldValidDuringOverlap && newValid
                 && keyA.status == Status.REVOKED
                 && "Ed448".equals(rotated.algorithm)
                 && rotated.format.equals(old.format)
                 && DECODER.decode(rotated.signatureB64).length == 114
                 && !verify(editedKid, trusted)
                 && !oldValidAfterRevoke && newValidAfterRevoke));
    }
}
~~~

### 9.3. Compile and run

~~~bash
javac --release 17 -encoding UTF-8 SignatureKeyRotationDemo.java
java SignatureKeyRotationDemo
~~~

The code also compiles cleanly when replacing `--release 17` with `--release 15`, because Ed25519/Ed448 have been included since Java 15 and all other Java SE classes used are available. Verification on **JDK 24** produces the exact stdout:

~~~text
format=SIG1
initialAlgorithm=Ed25519
initialValid=true
kidLength43=true
payloadEditedValid=false
algorithmEditedValid=false
versionEditedValid=false
unknownKidValid=false
differentKid=true
oldValidDuringOverlap=true
oldStillActiveForSigning=false
newAlgorithm=Ed448
newFormatUnchanged=true
newSignatureBytes=114
newValid=true
kidEditedValid=false
oldValidAfterRevoke=false
newValidAfterRevoke=true
checks=true
~~~

### 9.4. Interpreting the results correctly

- `format=SIG1`: both before and after rotation use **the same envelope specification**.
- `kidLength43=true`: the fingerprint is the SHA-256 of SPKI DER, unpadded base64url; character count is consistently 43, while **the exact value changes with each newly generated key**.
- `initialValid=true`: the verifier finds `kidA` properly in the registry and verifies the signed message.
- `payloadEditedValid=false`: exact bytes are signed; changing the message alone causes verification to fail.
- `algorithmEditedValid=false`: the header declares Ed448 while the registry records key A as Ed25519, so it is rejected.
- `versionEditedValid=false`: the demo verifier supports only `SIG1` and does not downgrade or guess `SIG2`.
- `unknownKidValid=false`: the verifier **never accepts an unregistered key**.
- `differentKid=true`: generating new key B yields a new key identifier.
- `oldValidDuringOverlap=true`: record A in `VERIFY_ONLY` still permits verifying older messages during the transition window.
- `oldStillActiveForSigning=false`: A has ceased to be the active signing key; in the demo `sign(...)` checks `status==ACTIVE`.
- `newAlgorithm=Ed448` and `newSignatureBytes=114`: key B uses Ed448 with a 114-byte raw signature; Ed25519 is typically 64 bytes.
- `newFormatUnchanged=true`: changing algorithm/key **does not require** bumping the format version.
- `kidEditedValid=false`: changing the target key ID on the envelope does not produce a valid signature under another key.
- `oldValidAfterRevoke=false`: after setting A to `REVOKED`, the demo verifier **actively rejects** A even though A's signature remains mathematically valid. This is an **illustrative policy**, not a universal rule mandated for all archival signature systems.
- `newValidAfterRevoke=true`: revoking A does not affect the authorized key B.
- `checks=true`: all main verification assertions in the program passed.

**Security scope of the demo:** the registry is just an in-memory `HashMap` without issuer/tenant partitioning, administrative authentication, concurrency control, durable persistence, time evidence, schema parser, expiration, or replay protection. It intentionally focuses on **kid + version + key rotation**. For production, those key management, parsing, and policy layers must be implemented and reviewed separately.

## 10. Distinguishing Cryptographic Verification from Business Verification

`Signature.verify(...) == true` only indicates that the signature is valid over the given bytes for the public key used; the system **must not allow the action** until it also verifies:

- The public key belongs to the **correct issuer/tenant** authorized for this transaction type.
- The `kid`, algorithm, and key status are permitted by policy.
- The message conforms to the **schema/format version** and does not violate data bounds.
- Validity time, signing purpose, account/user, audience, and authorization to execute the action.
- Timestamp, nonce, transaction ID, or replay protection that is **signed and checked server-side**.
- Alignment between the signed content format and the bytes actually processed (preventing verifying one byte string while executing a differently parsed object).

A valid signature **does not automatically prevent replay**, does not encrypt data, and does not establish trusted identity for a public key from an unauthenticated source.

For long-term archived data, distinguish:
- **Cryptographic validity at verification time**.
- **Key state at issuance time**.
- **Current key state**.
- **Historical acceptance policy** backed by trusted time evidence and business/legal requirements.

Never rely solely on a sender-declared `createdAt` field as proof that a signature existed before key compromise.

## 11. Pitfalls When Integrating with JWS/JWT, JWKS, and Other Formats

RFC 7517 defines `kid` in JSON Web Keys to identify and select keys within a key set, which is especially useful during rollover. RFC 7515 defines JSON Web Signature (JWS) and how to build the **JWS Signing Input**.

However:

- **`kid` is not by default a SHA-256 of SPKI** in JWK/JWS. This lesson's example chose that scheme **for its custom envelope**; JWK systems may use opaque issuer-assigned IDs.
- `"Ed25519"` / `"Ed448"` are **Java JCA algorithm names**; algorithm/profile names in **JOSE/COSE** must follow the corresponding ecosystem registry and specification version. Do not copy JCA names verbatim into JWS `alg` without checking the protocol standard.
- **Do not use the demo's `bytesToSign(...)` to create JWS.** JWS defines its own rules for encoding the protected header and payload to construct the signing input.
- If fetching JWKS over the network, obtain the **trusted issuer and endpoint** from configuration/authentication. Never follow a message-supplied URL and trust arbitrary public keys from it.
- Never select a public key solely by `kid` if a registry spans multiple tenants. Establish the namespace and trust policy from the right party first.
- JWKS key rotation must account for caching, propagation delay, and signer/verifier synchronization; do not delete key A immediately when B appears if A's messages remain valid under policy.
- If a format carries a certificate chain, certificate path/hostname/usage validation requirements **do not disappear** simply because EdDSA verification succeeds.

**Choose the right abstraction level:** use a maintained JWS/JOSE/COSE library if the application genuinely uses those protocols; the hand-built envelope in this lesson serves to teach architectural decisions, not as a default production choice.

## 12. Common Mistakes and How to Prevent Them

| Wrong approach | Right approach |
| --- | --- |
| Using `kid` from the message to blindly trust a sender-attached key | Look up in a trusted registry/authenticated issuer |
| Treating `kid` as a secret | `kid` is **public metadata**, never containing private key material |
| Reassigning an old `kid` to a new key | Assign unique IDs; retain tombstones as needed |
| Treating `kid` as a mandatory hash per RFC 7517 | `kid` can be application-assigned; format is not fixed |
| Mixing format version with key version | Manage `format`, `kid`, and `alg` separately |
| Signing only payload, leaving `alg/format/kid` unauthenticated | Authenticate critical metadata and payload bytes under explicit rules |
| Concatenating multiple fields without framing | Use standard length-prefixing / canonical encoding |
| Trusting `alg` in the header to pick any algorithm | Enforce allowlist and the trusted key's algorithm |
| Allowing `SIG2` because the parser resembles `SIG1` | Fail closed on unsupported versions |
| Switching signer to B before verifiers know B | Distribute B first, switch signer afterward |
| Deleting public key A as soon as B starts signing | Keep A verify-only for the overlap window if policy allows |
| Leaving a compromised key in `VERIFY_ONLY` like routine rotation | Assess/reject per revocation policy and incident response |
| Relying on self-declared timestamps to trust pre-compromise signatures | Use trusted time evidence when required |
| Fetching keys from URLs inside unauthenticated tokens/messages | Use only pinned/controlled sources per issuer |
| Assuming `Signature.verify=true` suffices for every action | Check issuer, permissions, schema, time, and replay protection |
| Using `String.getBytes()` inconsistently | Sign exact bytes with specified encoding/canonicalization |

## 13. Key Rotation Deployment and Testing Checklist

**Before enabling a new key:**

- Define trust domains/issuers and `kid` generation rules.
- Specify public key format, algorithm, EdDSA profile, and envelope version.
- Provision B via a trusted channel to verifiers; ensure signer still uses A during provisioning.
- Verify latency/cache/JWKS refresh behavior and every cluster's ability to verify B.
- Emit audit events on key creation, registration, activation, state changes, and destruction; never expose private seeds.

**During rollover:**

- Activate B as the current signing key, transitioning A to verify-only.
- Sign a test message with B and verify across all verifiers.
- Continue verifying old messages with A during the approved overlap window.
- Monitor `unknown kid` counts, algorithm mismatches, unsupported versions, verification failures, key registry lag, and HSM/provider errors.

**Before revoking/retiring A:**

- Confirm retention policy, message expiry, queues/retries, and audit/archival requirements.
- If a key is compromised, execute incident response rather than mechanically following routine rotation schedules.
- Push A's updated acceptance policy to all verifiers; ensure `kidA` cannot be accidentally reissued.

**Tests to run:**

1. Valid signature with key A/B → succeeds during allowed period.
2. Modified payload byte → fails.
3. Modified `alg`, `kid`, `format` → fails.
4. `kid` absent from registry → rejected.
5. B not yet provisioned → verifier rejects; after provisioning → verifier accepts.
6. A moved to `VERIFY_ONLY` → cannot create new signatures, yet verifies older messages per policy.
7. A moved to `REVOKED` → rejected under the chosen strict policy.
8. Two tenants with the same ID but different keys → no namespace mix-up.
9. Valid signature on expired/replayed/wrong-audience message → rejected at business layer.
10. Invalid base64url, oversized payload, unknown version, duplicate fields → safely rejected by parser.

## 14. Self-Check Questions

**Question 1.** Why is `kid` insufficient to identify the signer?  
**Answer:** `kid` is only a key lookup label. You must have a **trusted public key** bound to an issuer/tenant and valid permissions.

**Question 2.** Does migrating from Ed25519 A to Ed448 B force upgrading `SIG1` to `SIG2`?  
**Answer:** **No**, if `SIG1` is specified to allow both algorithms and verifiers have the necessary support/policy. `kid` and `alg` change; `format` changes only if the representation or protocol changes.

**Question 3.** Once A stops creating new signatures, must verification of all A signatures stop immediately?  
**Answer:** **Not necessarily**. Routine rotation can keep A in `VERIFY_ONLY` until the end of the acceptance window. However, if A was compromised, stricter revocation policy is needed.

**Question 4.** Why sign `format/kid/alg` as well?  
**Answer:** Because those fields affect **how the message is interpreted and verified**. They must be authenticated alongside the payload, or protected by an equivalent protocol-specified mechanism.

**Question 5.** Why does hashing SPKI DER into `kid` still not allow trusting a new public key immediately?  
**Answer:** A hash only identifies **a key's byte string**; anyone can generate a key and hash it. Trust comes exclusively from the **provisioning/authorization process**.

**Question 6.** Can a sender-placed timestamp inside a payload prove a message was "signed before key compromise"?  
**Answer:** **Not sufficient**. Once a private key is leaked, anyone holding it can forge signatures with backdated self-declared timestamps. Trusted time evidence appropriate to the policy is required.

## 15. Current Standards and APIs

- **Oracle Java SE 26 — `java.security.Signature`**: byte signing/verification and stateful lifecycle. https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/Signature.html
- **Oracle Java SE 26 — `java.security.KeyPairGenerator`**: algorithm-specific key pair generation. https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/KeyPairGenerator.html
- **Oracle Java SE 26 — `MessageDigest`**: SHA-256 and digest calculation for fingerprints. https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html
- **OpenJDK JEP 339 — Edwards-Curve Digital Signature Algorithm (EdDSA)**, Ed25519/Ed448 in Java 15: https://openjdk.org/jeps/339
- **RFC 8032 — EdDSA**: Ed25519 and Ed448. https://www.rfc-editor.org/rfc/rfc8032
- **RFC 7517 — JSON Web Key**, Section `4.5` on `kid` and key rollover: https://www.rfc-editor.org/rfc/rfc7517#section-4.5
- **RFC 7515 — JSON Web Signature**, protected header and signing input rules: https://www.rfc-editor.org/rfc/rfc7515
- **RFC 8410 — Algorithm Identifiers for Ed25519, Ed448, X25519, X448**, SPKI public key and ASN.1 private key formats: https://www.rfc-editor.org/rfc/rfc8410