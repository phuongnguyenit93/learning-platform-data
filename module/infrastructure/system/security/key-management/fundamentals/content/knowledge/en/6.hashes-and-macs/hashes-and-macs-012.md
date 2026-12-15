# Choosing hashes by purpose

In the **Hashes and MACs** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the key question is not simply "Is SHA-256 or SHA-512 stronger?", but rather **which property does the system need to protect, against which adversary, and how will the hash value be trusted?** A cryptographic hash function like SHA-256 transforms data into a *digest*, yet the digest itself neither keeps content secret nor authenticates the creator. When you need origin authentication, password storage, key derivation, or digital signing, you must pick the **right cryptographic construction**, not just swap hash algorithm names.

This lesson focuses on **selecting hash mechanisms by use case**, connecting symmetric/asymmetric cryptography, digital signatures, HMAC, password hashing, HKDF, KMS/HSM, envelope encryption, access control, and auditing. The goal is designing systems capable of safe key operations and rotation while avoiding risks caused by misusing hash functions.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish requirements for **error detection**, **integrity checking**, **origin authentication**, **tamper resistance**, **password storage**, **key derivation**, **anonymization**, and **data confidentiality**.
- Select appropriate algorithm families and primitives: SHA-2, SHA-3, SHAKE, HMAC, digital signatures, Argon2id/scrypt/PBKDF2, HKDF, or AEAD.
- Explain how **digest length**, *collision resistance*, *preimage resistance*, computational cost, and protocol standards influence selection.
- Recognize traps: digests from untrusted sources, MD5/SHA-1 for new signatures, homemade MACs, overly fast password hashes, arbitrary digest truncation, and hashing low-entropy data.
- Apply selections to Java, cryptographic key management, and KMS/HSM operations.

## 2. Step one: identify what needs protection

Suppose a service receives a file over a network. If you only want to detect **accidental bit errors** during transit, a checksum may suffice. If you want to verify the file matches **a digest received from a trusted source**, use a cryptographic hash such as SHA-256. However, if an adversary can replace **both the file and the digest file**, both sides need an independent authentication mechanism, such as a digital signature on a manifest.

| Primary goal | Adversary / problem | Primitive to consider | What NOT to conclude |
| --- | --- | --- | --- |
| Detect accidental transit/storage errors | Noise or unintentional technical faults | Protocol CRC/checksum | Checksums lack collision resistance against active adversaries. |
| Verify a file matches an authenticated digest | File altered after trusted anchor was published | SHA-256, SHA-384, or standard-supported modern hash | Plain hashes do not authenticate the digest anchor. |
| Authenticate webhooks between two secret-sharing parties | Outsiders forging/altering requests | **HMAC-SHA256** or protocol-standard MAC, plus replay protection | `SHA256(message)` is not a MAC. |
| Sign artifacts/documents for multi-party verification | Adversary impersonating publisher; verifiers hold no signing key | **Digital signatures** RSA-PSS/ECDSA/Ed25519 per protocol | A public digest does not equal a digital signature. |
| Store password verification data | Adversary with database dump guessing passwords offline | **Argon2id** or suitable salted/costed password hashing/KDF | Single-round SHA-256 is too fast for user passwords. |
| Derive multiple subkeys from high-entropy secret | Subkeys reused across purposes or colliding | **HKDF** (usually HMAC-based) with `info`/domain separation | Ad-hoc `SHA256(secret)` does not replace a KDF contract. |
| Lookup/match low-sensitivity content | Need deterministic ID by content bytes | Content hash like SHA-256, with canonical input formatting | Content hashes provide no access control or origin authentication. |
| Pseudonymize predictable fields like emails | Adversary probing candidate lists and linking records | Tokenization or **HMAC with dedicated key**, depending on risk model | Unsalted email hashing is not safe anonymization. |
| Keep stored records confidential and intact | Unauthorized reading/modifying stored data | **AEAD** such as AES-GCM with managed DEK/KEK | Hashes do not encrypt or conceal plaintext. |

**Rule:** choose the *category of cryptographic tool* first, then select the specific hash algorithm and output length.

### 2.1. Quick selection flowchart

```mermaid
flowchart TD
    A["What needs protection?"] --> B{"Need to hide contents?"}
    B -->|"Yes"| C["AEAD such as AES-GCM; DEK/KEK, KMS"]
    B -->|"No"| D{"Need to authenticate creator?"}
    D -->|"Yes"| E{"Do verifiers share a secret?"}
    E -->|"Yes, shared secret acceptable"| F["HMAC/MAC + key rotation + replay protection"]
    E -->|"No"| G["Digital signature + trusted public key"]
    D -->|"No"| H{"Is input a user password?"}
    H -->|"Yes"| I["Argon2id/scrypt/PBKDF2 + salt + cost"]
    H -->|"No"| J{"Need subkeys from high-entropy secret?"}
    J -->|"Yes"| K["Standard HKDF/KDF + domain separation"]
    J -->|"No"| L{"Only checking accidental errors?"}
    L -->|"Yes"| M["CRC/checksum sufficient per requirements"]
    L -->|"No"| N["SHA-256/SHA-3/content hash + trusted anchor if needed"]
```

This diagram is a directional aid, not a substitute for risk analysis. One scenario may require **multiple layers**: for example, an artifact hashed with SHA-256, a manifest signed with Ed25519, and download transport over TLS.

## 3. Technical criteria when selecting a cryptographic hash

### 3.1. Which attack class must be resisted?

Three common properties of cryptographic hash functions:

- **Preimage resistance:** given digest `h`, hard to find a message `M` such that `H(M)=h`.
- **Second-preimage resistance:** given known message `M1`, hard to find `M2 != M1` with the same digest.
- **Collision resistance:** hard to proactively find *any* pair of distinct messages `M1, M2` sharing a digest.

For an ideal `n`-bit output hash, preimage work is typically around `2^n` trials, whereas collision work is around `2^(n/2)` due to the birthday bound. These are **ideal estimates for classical attacks**, not guarantees that a specific algorithm has no flaws.

For example, SHA-256 produces a 256-bit digest with ~128-bit ideal collision resistance. Truncating the digest to 64 bits leaves only ~`2^32` trials for collisions—far too low for most scenarios with active adversaries.

**Context determines which property matters:**

- When two sides compare files against a reliably published digest, focus on resistance to data substitution and authenticity of the **digest anchor**.
- When an attacker can prepare two document versions and persuade a signer to sign one, **collision resistance** is paramount.
- When digests act as commitments with fixed input formats, analyze both attacker-chosen prefix/suffix capabilities and protocol assumptions.
- When data has low entropy, such as PINs or email addresses, even strong preimage resistance allows recovery **by testing all plausible inputs**.

### 3.2. Output length and truncation

| Digest / example | Output size | Ideal collision resistance | Selection notes |
| --- | --- | --- | --- |
| SHA-256 | 256 bits / 32 bytes | ~128 bits | Common default for integrity and many protocols. |
| SHA-384 | 384 bits / 48 bytes | ~192 bits | When profiles mandate longer hashes, e.g., certain signature/certificate suites. |
| SHA-512 | 512 bits / 64 bytes | ~256 bits | Does not automatically mean the entire system achieves 256-bit security. |
| SHA-512/256 | 256 bits / 32 bytes | ~128 bits | SHA-512 variant with distinct IV, **not** merely truncating SHA-512 to 256 bits. |
| SHA3-256 | 256 bits / 32 bytes | ~128 bits | Sponge construction differing from SHA-2; digests are incompatible with SHA-256. |
| SHAKE256 | Protocol-chosen | Depends on output length and attack goal | XOF: must specify output bytes, domain separation, and format. |

**Never truncate digests on intuition.** Protocols may permit truncation once security margins are analyzed and applied uniformly; for short data identifiers, evaluate collision odds at real scale and intentional collision risks. Truncating a MAC tag also lowers forgery resistance: if allowed by protocol, tag length, trial rate limits, and key rotation must be designed together.

### 3.3. Protocol compatibility and compliance

Sometimes you are not free to pick a hash arbitrarily:

- **JWS RS256 / ES256** prescribe exact signature and hash algorithms per profile; never swap SHA-256 for SHA-3 thinking it is "stronger."
- **Ed25519** performs hashing internally inside the algorithm; do not prepend SHA-256 before signing unless the protocol explicitly dictates the prehash variant.
- **TLS, PKI, KMS/HSM** support only specific suites/algorithms/curves and formats.
- Environments governed by standards, audits, or industry regulations must select from approved algorithms/implementations; a theoretically sound algorithm can still fail compatibility/compliance.

Never change the hash inside a live protocol without clarifying versioning, historical data verification, and migration flows.

### 3.4. Performance, memory, and data size

Plain hashes like SHA-256 are built for efficiency and **streaming**; suitable for large files and security checksums. SHA-512 can run faster on certain 64-bit architectures, though it is not universally faster than SHA-256. BLAKE2/BLAKE3 can benefit large-data hashing workloads, provided library support and standards compliance are checked first.

Conversely, **password hashing should deliberately consume resources**, especially memory for Argon2id/scrypt, to slow offline password guessing. Therefore **picking a fast hash for passwords is picking the wrong tool for the job**.

## 4. Choosing algorithms: SHA-2, SHA-3, SHAKE, and alternatives

| Family | When appropriate | Details to specify in design |
| --- | --- | --- |
| **SHA-2: SHA-256/384/512** | Integrity, input to certain signatures, HMAC/HKDF, fingerprints, widespread workflows. | Exact algorithm name; byte format; digest length; protocol standard. |
| **SHA-512/256** | Wanting a 256-bit digest where this variant is supported and compatibility requires it. | Differs from SHA-256 and also differs from `SHA-512` truncated to first 32 bytes. |
| **SHA-3: SHA3-256/512** | When required or wanting structural diversity vs. SHA-2; tested implementation available. | Hash name, length, output differences, and integration support. |
| **SHAKE128/SHAKE256** | Protocols using an *extendable-output function* with customizable output lengths. | Define byte count, version, domain separation, and protocol parameters. |
| **BLAKE2/BLAKE3** | High-throughput content hashing when ecosystem, threat model, and policy allow. | Avoid confusing variants/lengths/keyed modes; check Java/provider availability. |
| **MD5, SHA-1** | Found only in legacy systems or non-adversarial applications not needing collision resistance. | Practical collisions exist; **never choose for new signatures or adversarial integrity**. |

Some hash APIs support **keyed modes** (e.g., keyed BLAKE2/BLAKE3), but do not assume those automatically match HMAC-SHA256 across standards and protocols. Across system boundaries, **choose the exact specified MAC algorithm**, including key length, output length, encoding, and tag checking.

Crucially: **SHA-3 will not make encryption or signatures secure** if the system reuses AES-GCM nonces, leaks private keys, or grants overly broad KMS permissions. Execution and key lifecycles usually determine risk far more than minor differences between modern hashes.

## 5. Choosing hashes for file and software integrity

**Scenario A — comparing a file against a trusted anchor.** An application downloads a backup and checks SHA-256 against a digest stored in tamper-protected metadata. If the hash mismatches, the data is not the committed copy. If it matches, there is basis to believe *data bytes match the digest*, though trust still rests on the metadata source.

**Scenario B — artifacts distributed from an untrusted repository.** If an attacker modifies `app.jar` and `app.jar.sha256` simultaneously, recomputed digests will match. You need a **digital signature over a manifest** containing artifact name, version, hash, purpose, and attributes to authenticate.

```mermaid
sequenceDiagram
    participant Build as Build/Release
    participant KMS as KMS/HSM
    participant Repo as Artifact store
    participant Deploy as Deployment
    Build->>Build: SHA-256 of artifact bytes
    Build->>Build: Create canonical manifest
    Build->>KMS: Sign(manifest or digest per API)
    KMS-->>Build: Signature + keyId
    Build->>Repo: artifact, manifest, signature
    Deploy->>Repo: Download components
    Repo-->>Deploy: artifact, manifest, signature
    Deploy->>Deploy: Verify signature via trusted public key
    Deploy->>Deploy: Recompute artifact SHA-256, compare manifest hash
    Deploy->>Deploy: Validate issuer, version, and anti-rollback
```

The signature authenticates the manifest **only when** the public key binds to a trusted publisher and the private signing key is not abused. A compromised build pipeline can sign malicious artifacts with a valid key, so release policies, `Sign` access control, reviews, and audits are essential.

For large datasets, streaming works. To verify individual chunks independently, define a protocol such as a **Merkle tree with a trusted root** or per-chunk MACs/tags. Simply computing SHA-256 per chunk and storing hashes beside chunks in the same store fails against tampering.

## 6. Choosing HMAC/MAC for message authentication

When **sender and receiver share a secret**, HMAC is typically the clear choice—such as authenticating webhooks. HMAC-SHA256 delivers a cryptographic tag built from a hash and key; parties lacking the secret cannot easily forge valid tags.

```text
Sender:
  messageBytes = canonicalEncode(version, timestamp, requestId, body)
  tag = HMAC-SHA256(secretKey, messageBytes)
  send version, keyId, timestamp, requestId, body, tag

Receiver:
  identify partner/tenant from authenticated channel
  look up secret by (partnerId, keyId) in allowed registry
  reconstruct exact messageBytes
  verify tag using appropriate comparison
  verify timestamp, requestId/idempotency, business permissions
  process only when all checks succeed
```

**Never build homemade MACs** using `SHA256(secret \|\| message)` or `SHA256(message \|\| secret)`. With Merkle–Damgård hash families, prepending secrets risks **length-extension** and other format flaws. Use standard HMAC or protocol-supported MACs.

**HMAC differs from digital signatures:** both sides holding the same secret can create MACs, so the receiver cannot use HMAC to prove to a third party that *only* the sender generated the tag. If verifiers must not be able to sign, consider asymmetric signatures.

**Replay protection is a separate requirement:** an old message with a valid HMAC remains cryptographically valid; check timestamps/nonces, request IDs, time windows, or transaction states per threat model.

### 6.1. Choosing HMAC tag length and keys

HMAC-SHA256 outputs a 32-byte tag when using the full digest. Some protocols allow truncating tags, yet **never truncate arbitrarily** outside standard specifications. Where truncation applies, design tag length, attacker trial caps, and rejection/throttling policies together. Use random high-entropy keys, separate purposes and tenants, and avoid sharing keys between HMAC and AES.

KMS/HSM may support **GenerateMac/VerifyMac** with non-exportable keys, or workloads retrieve secrets from a secure vault. Permissions, key storage, rotation cadence, and compatibility depend on the specific API—never assume capabilities just because a service is labeled "KMS."

## 7. Choosing password hashing: low-entropy inputs require resource-intensive algorithms

Never store `SHA256(password)`, even salted once, because an attacker obtaining the digest database can test huge password volumes offline.

| Option | When appropriate | Operational notes |
| --- | --- | --- |
| **Argon2id** | Preferred modern choice in many systems when maintained libraries and policy allow. | Tune memory/time/parallelism to hardware and resistance goals; test resource load and DoS. |
| **scrypt** | Systems with reliable scrypt support or compatibility constraints. | Tune memory and CPU cost parameters; store metadata. |
| **bcrypt** | Existing systems or explicit compatibility requirements. | Watch input limits and encoding; plan cost and upgrade path. |
| **PBKDF2-HMAC-SHA256** | Compatibility or regulatory standards/certifications requiring PBKDF2-only platforms. | Choose iteration counts matching policy and performance; do not confuse with single-pass HMAC. |
| **Plain SHA-256** | **Unsuitable** for storing user-chosen passwords. | Far too fast against offline guessing attacks. |

Every record needs a **unique random salt**, storing algorithm ID, version, salt, and cost parameters for future verification. Salts **are not secrets**, though if adding a **pepper**, the pepper is a true secret requiring KMS/secrets manager, access control, backup/recovery, and rotation plans. Losing a pepper can render existing credentials unverifiable.

There is no single fixed cost valid everywhere. Benchmark on real hardware, balancing login latency against offline cracking resistance and DoS controls. When upgrading, rehash securely on user login or follow an evaluated migration plan.

## 8. Choosing KDFs: hashing does not replace key derivation workflows

Across the key lifecycle, systems often derive distinct subkeys from a root secret or ECDH shared secret. When the input secret has adequate entropy, **HKDF** is a common HMAC-based derivation method:

```text
IKM (shared secret / high-entropy root key)
   |
   v
HKDF-Extract(salt, IKM) -> PRK
   |
   +--> HKDF-Expand(PRK, info="app/v1/encryption", 32 bytes) -> K_enc
   |
   +--> HKDF-Expand(PRK, info="app/v1/authentication", 32 bytes) -> K_mac
```

The `info` labels illustrate **domain separation**: each purpose receives an isolated subkey. KDFs and input encodings must be specified uniformly. `HKDF-SHA256` does not mean "just take SHA-256 of the secret," nor does it replace password hashing designed for guessable passwords.

**With ECDH/X25519**, shared secrets must pass through a KDF bound to protocol context; peer public keys must still be authenticated against MITM. **With envelope encryption**, DEKs can be used directly for AES-GCM or derived per design; KEKs wrapping DEKs must reside in KMS/HSM. Rotating a KEK can often rewrap DEKs, whereas a compromised DEK may require re-encrypting data with a new DEK.

## 9. Choosing hashes for fingerprints, identifiers, and privacy data

### 9.1. Key and certificate fingerprints

Hashes like SHA-256 are often used to compute fingerprints of **public keys**, certificates, or artifacts. When matching, know **which exact bytes are hashed**: full DER certificates, SubjectPublicKeyInfo, or canonicalized JWKs yield different digests.

Fingerprints help confirm identity only when expected values arrive over a **trusted channel**. A SHA-256 fingerprint served alongside a public key by an unauthenticated server **does not prove** the key belongs to the desired publisher. With PKI, still verify certificates, trust paths, hostnames/issuers, key usages, and revocation status.

### 9.2. Content-addressed storage and deduplication

A data store can use SHA-256 as a content-based identifier: identical file bytes map to identical digests. Yet **absolute uniqueness is never guaranteed**, and sensitive APIs must handle collisions by design. Never assume hashes replace authorization: if content IDs are guessable, knowing a hash must not grant read access.

When deduplication involves sensitive data, guessing files via hashes or probing "already exists" behavior can leak information. Tenant partitioning, access control, and avoiding metadata/existence leaks to unauthorized parties may be necessary.

### 9.3. Pseudonymizing guessable values

For example, `SHA256(email)` is easily matched against common email lists; it also lets independent systems link the same email when using identical hashing. Per-record salts curb direct matching without solving all data-guessing risks.

If deterministic IDs are strictly necessary for guessable inputs, consider **HMAC(key, canonicalValue)** with a purpose/domain-specific key, access control, and planned rotation impacts (IDs change if keys change). When reversible identity masking under separate access control is needed, **tokenization** or encryption may fit better. Never label any of these techniques "fully anonymous" merely because original values aren't stored in one specific table.

## 10. Java 17: contrasting SHA-256 with HMAC-SHA256

The example below illustrates two different needs: **SHA-256** compares messages against known digests, whereas **HMAC-SHA256** uses a random secret to generate/verify tags. This is a standalone short-data example; production requires secret protection, protocol framing, key IDs, replay protection, and proper logging.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.util.Arrays;

public final class HashPurposeDemo {
    static byte[] sha256(byte[] data) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(data);
    }

    static byte[] hmacSha256(byte[] key, byte[] data) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(data);
    }

    static boolean verifyHmac(
            byte[] key, byte[] data, byte[] receivedTag) throws Exception {
        if (receivedTag == null || receivedTag.length != 32) {
            return false; // This application requires a full HMAC-SHA256 tag
        }
        byte[] actual = hmacSha256(key, data);
        return MessageDigest.isEqual(actual, receivedTag);
    }

    public static void main(String[] args) throws Exception {
        byte[] message = "record=42;status=approved"
                .getBytes(StandardCharsets.UTF_8);

        byte[] digest = sha256(message);
        System.out.println("SHA-256: " + HexFormat.of().formatHex(digest));

        byte[] key = new byte[32];
        new SecureRandom().nextBytes(key);
        try {
            byte[] tag = hmacSha256(key, message);
            System.out.println("HMAC valid: " + verifyHmac(key, message, tag));

            byte[] altered = "record=42;status=rejected"
                    .getBytes(StandardCharsets.UTF_8);
            System.out.println("HMAC altered valid: " +
                    verifyHmac(key, altered, tag));
            Arrays.fill(altered, (byte) 0);
        } finally {
            Arrays.fill(key, (byte) 0);
            Arrays.fill(message, (byte) 0);
        }
    }
}
```

Output: `HMAC valid: true` and `HMAC altered valid: false`. The SHA-256 line prints only a public digest and **does not authenticate who created the message**. HMAC provides solid message authentication guarantees **as long as the secret remains uncompromised**.

Implementation notes:

- `MessageDigest` and `Mac` are stateful; never share one mutable instance across multiple threads without synchronization.
- `MessageDigest.isEqual` avoids stopping at the first mismatching byte, yet **does not eliminate timing leakage across the whole request path** (e.g., `keyId` handling, key-store lookups, error responses).
- Keep HMAC keys in memory only as long as necessary; `Arrays.fill` does not guarantee clearing all heap/provider copies.
- In production, keys must be provisioned/recovered via KMS, HSM, or a secrets manager per policy; never generate a fresh key on each run if data from previous runs needs verification.
- Canonicalize **exact bytes** being signed/MACed—including version, tenant, timestamp, body, and encoding—avoiding ambiguous concatenation.
- Never compare raw hashes or MAC tags by prefix characters only; lengths and algorithms must be dictated by protocol.

## 11. Connecting hash choices to the cryptographic key lifecycle

An **unkeyed hash** has no key material to rotate or revoke. Yet many applications choosing a "hash" actually need a **keyed construction**, where key lifecycle governs security.

| Purpose | Key material | Required lifecycle management |
| --- | --- | --- |
| File SHA-256 and trusted digest | No key for hashing; if manifest is signed, a separate **signing key** exists. | Manage algorithm/digest versions and anchor trust; rotate signing keys, retain public keys to verify older data when needed. |
| Webhook HMAC | Shared secret key between parties or key in MAC-capable KMS. | Secure generation/provisioning, secret storage, tenant/purpose separation, `keyId`, rotation, old-key overlap window, revocation, and audit. |
| RSA-PSS/ECDSA/Ed25519 digital signatures | Private signing key and public verification key. | Restrict `Sign` rights, protect private key, publish trusted public key, manage trust/PKI/JWKS and historical signatures. |
| HKDF for encryption/MAC keys | IKM/PRK and derived subkeys. | Never log IKM/PRK, separate purpose labels, protect in memory, rotate root/DEK as needed. |
| Salted + peppered password hashing | Pepper is secret; salt is usually public. | Manage pepper via secrets/KMS, backups, permissions, and pepper-change/rehash plans. |
| AES-GCM envelope encryption | DEK encrypts data, KEK wraps DEK in KMS/HSM. | Separate `Encrypt`/`Decrypt`/`GenerateDataKey` permissions, rewrap vs. re-encrypt per compromised key type, audit, and recovery. |

Do not treat **rotating a hash algorithm** and **rotating a secret key** as the same action. Migrating data from SHA-1 to SHA-256 may require regenerating and re-signing metadata, whereas rotating an HMAC key changes new tags even though the algorithm stays SHA-256. Merely changing a `keyId` string does not generate a new secret.

### 11.1. HMAC key rotation scenario

Suppose an API uses HMAC-SHA256:

```text
Before rotation:
  keyId=partner-v1 -> use secret v1 to generate/verify new tags

During controlled transition:
  Sender switches to generating new tags with secret v2
  Receiver allows v2, plus v1 within a short policy window
  Every request carries keyId, timestamp, and requestId authenticated in MAC input

After transition:
  Block new requests using v1
  Disable/destroy v1 once dependencies end
  Check backups and audit logs, investigate if exposure signs appear
```

If v1 leaks, do not retain a normal grace period as if doing routine rotation; adjust policy and trigger incident response. Verifiers must restrict key lookup by **identified partner/tenant**, never blindly trusting an arbitrary `keyId` from the request.

### 11.2. Logging and auditing

When auditing keyed operations, record `actor`, `operation`, `keyId`, `keyVersion`, `algorithm`, `result`, timestamp, and `requestId`. Never log HMAC keys, peppers, private signing keys, plaintext, sensitive inputs, or shared secrets.

Computing plain SHA-256 can run locally inside the application without calling KMS because no secret exists. Meanwhile, `Sign`, `GenerateMac`, `VerifyMac`, `Decrypt`, and key-policy operations can require IAM, call-rate monitoring, separation of duties, and auditing in both the application and KMS/HSM.

## 12. Common mistakes when "choosing a hash"

| Wrong choice | Why it is dangerous | Better choice |
| --- | --- | --- |
| `SHA256(body)` to authenticate webhooks. | Anyone knowing the body can recompute the digest. | HMAC or digital signatures, plus replay protection. |
| Single-pass SHA-256 to store passwords. | Fast offline/dictionary attacks despite preimage resistance. | Argon2id/scrypt/PBKDF2/bcrypt with unique salts and evaluated parameters. |
| MD5/SHA-1 for new document signatures. | Practical collision attacks exist. | Hash and signature algorithms approved by current standards. |
| Using checksums from the same server to prove artifact trust. | Adversaries can alter both. | Signed manifests, independent trust stores, and publisher verification. |
| Hashing emails/phone numbers and calling it anonymous. | Guessable input space, allows data linkage. | Analyze privacy goals, tokenization, or scoped keyed HMAC. |
| Truncating SHA-256 down to a few bytes as a security ID. | Slashes collision resistance via the birthday bound. | Pick lengths by risk, data volume, and protocol; handle collisions. |
| Homemade `hash(secret \|\| message)` as a MAC. | Length-extension/unsafe structure risks. | Standard HMAC or evaluated MACs. |
| Swapping SHA-256 for SHA3-256 inside a fixed protocol. | Incompatible signatures or partner systems. | Follow defined suites, version during migration. |
| Using HKDF directly to store passwords. | HKDF is not engineered to slow guessing. | Dedicated password hashing. |
| Using hashes to "encrypt" records needing retrieval. | Hashes cannot recover plaintext or hide low-entropy data. | AEAD like AES-GCM and DEK/KEK management. |
| Pre-hashing before `SHA256withECDSA` in Java. | API already hashes messages; corrupts signing input. | Read signing/KMS contracts; check message vs. digest expectation. |
| Rotating HMAC keys without keeping key ID metadata for old tags. | Cannot verify legitimate in-flight requests/objects during transition. | Key ID/version, old-key overlap window, revocation, and auditing. |

## 13. Pre-implementation decision checklist

1. **Security goal:** error detection, integrity, origin authentication, password verification, key derivation, or confidentiality?
2. **Threat model:** can adversaries choose messages, swap digests, observe many tags, guess secrets, replay messages, or substitute public keys?
3. **Primitive:** is plain SHA-256 enough, or are HMAC, digital signatures, password hashing, HKDF, or AEAD genuinely required?
4. **Algorithm:** compliant with current standards and policies, supported by libraries/providers, and compatible with partners?
5. **Lengths:** are digest/tag/salt/key sizes sufficient for security targets, data volume, and trial limits? Any off-protocol truncation?
6. **Input data:** are byte encoding, canonicalization, length prefixes, versioning, tenant, and domain separation standardized?
7. **Trust anchors:** through which sources are expected hashes, public keys, or manifests authenticated?
8. **Secret keys:** do HMAC keys, signing private keys, peppers, IKM, and DEK/KEK have owners, permissions, safe storage, rotation, backups, and revocation?
9. **Operations:** anti-replay/rollback, secret-free logging, resource caps, auditing, and incident response in place?
10. **Migration:** is there a way to switch algorithms/versions while still verifying historical data and safely destroying unneeded keys?

## 14. Self-check questions

1. Why does comparing SHA-256 against a digest fetched from **the same untrusted server** fail to authenticate a release?
2. When choosing between SHA-256 and HMAC-SHA256 for webhooks, what are the criteria regarding **secret keys** and **who may create tags**?
3. Why do passwords need Argon2id or expensive password hashing, while fast SHA-256 suits hashing large files?
4. When do you need collision resistance versus preimage resistance? Why does truncating a 256-bit digest to 64 bits weaken a system?
5. A service uses ECDSA to sign a manifest containing an artifact's hash. What roles do the hash, private key, and public key each play?
6. What is the difference between HKDF and password hashing? Why isn't `SHA256(rootKey)` automatically a multi-purpose KDF?
7. An HMAC key leaked: is switching from SHA-256 to SHA-512 with the same key an adequate remediation?
8. Why can `SHA256(email)` be guessed and linked across data sources even without storing raw emails?
9. When rotating an HMAC secret or private signing key, what historical data must be retained and when can old keys be revoked/destroyed?
10. When designing a system holding customer data, why doesn't hashing replace AES-GCM with envelope encryption?

**Remember:** **choosing hashes by purpose means choosing the right security guarantees before choosing an algorithm name**. SHA-256/SHA-3 suit many digest problems; HMAC authenticates messages with shared secrets; digital signatures use private/public keys; Argon2id and specialized mechanisms protect passwords; HKDF derives keys; AEAD protects data confidentiality and integrity. For every keyed construction, security also depends on provisioning, storage, access control, auditing, rotation, revocation, and destruction across the key lifecycle.
