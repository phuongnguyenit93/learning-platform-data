# RSA

> **Chapter:** Asymmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is RSA?

**RSA** is a family of **public-key cryptography** algorithms based on modular arithmetic with very large integers. The name RSA comes from the surnames of its three authors: Rivest, Shamir, and Adleman. An entity owns a **key pair**:

- **Public key:** can be distributed to parties that need to encrypt data sent to the key owner or verify signatures created by the key owner.
- **Private key:** must be kept secret, used to decrypt in an appropriate RSA encryption scheme or to create signatures in an appropriate RSA signing scheme.

RSA has two application groups that must be clearly distinguished:

1. **Encrypting small keys/secrets:** the sender uses the **recipient's public key** and the **RSA-OAEP** scheme to protect a symmetric key or appropriately sized secret material; the recipient uses the corresponding private key to recover it.
2. **Digital signatures:** the signer uses the **private key** and the **RSA-PSS** scheme to sign a message; the verifier uses a **source-authenticated public key** to check it.

**Never use "raw RSA" (textbook RSA) directly on data.** Modular exponentiation is the mathematical building block, whereas RSA-OAEP and RSA-PSS are complete schemes with padding, hashing, and security checks. The choice of scheme, parameters, random number source, and private key protection determines the security of the application.

For the **cryptographic key management** module, learning RSA is not just understanding how to encrypt and sign: more importantly, it is knowing **who generates the key pair, whether the public key is bound to the right identity, where the private key lives, how usage permissions are controlled, when to rotate, and how to handle existing data or signatures**.

## 2. Public-Key Principle of RSA

Conceptually, RSA key generation selects two large primes `p` and `q`, computes modulus `n = p × q`, then chooses a public exponent `e` and finds a private exponent `d` satisfying the mathematical condition to perform inverse transformations. A common choice for `e` is `65537`; the cryptographic library is responsible for selecting primes, validating constraints, and generating the key.

~~~text
Public key:  (n, e)
Private key: d and secret parameters that assist computation

Primitive RSA transformation (for mathematical illustration only):
    y = x^e mod n
    x = y^d mod n

Practical application:
    Encryption: RSA-OAEP, never call x^e mod n directly on plaintext
    Signing:    RSASSA-PSS, never sign directly with m^d mod n
~~~

The core point is that **knowing the public key must not lead to any practical ability to deduce the private key** under valid security assumptions and appropriate key sizes. However, the fact that RSA uses two primes **does not mean developers should search for primes or implement RSA arithmetic themselves**. Always use a maintained library, a secure key-generation mechanism, or a KMS/HSM.

### What Does RSA Key Length Mean?

RSA length is usually stated in bits of the **modulus `n`**, not the plaintext size that can be encrypted and not an equivalent AES key length.

| Modulus Length | How to Understand in Design |
| --- | --- |
| **1024-bit** | Unsuitable for new systems requiring modern security. |
| **2048-bit** | Minimum baseline still seen in many legacy systems; must be checked against security requirements and applicable policies. |
| **3072-bit** | Common reference when targeting roughly **128-bit** classical security, at higher computational cost than 2048-bit. |
| **4096-bit** | Larger modulus but increases key generation, signing/decryption cost, and signature size; not automatically the best choice for every application. |

**You cannot directly compare** "RSA-256" with "AES-256" by bit length; the two algorithm families have different structures and security levels. Furthermore, standard RSA **is not resistant to a sufficiently powerful quantum computer**; if a system requires long-term secrecy against quantum risk, post-quantum/hybrid mechanisms compliant with policy must also be evaluated.

## 3. RSA for Encryption: RSA-OAEP

RSA-OAEP (**Optimal Asymmetric Encryption Padding**) is a modern RSA encryption scheme that adds randomized encoding and structural validation to avoid the weaknesses of primitive RSA. For new systems needing RSA encryption, OAEP with an appropriate hash parameter set is generally preferred over the older RSA PKCS#1 v1.5 encryption scheme.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Recipient
    S->>S: Authenticate R's public key
    S->>S: Generate symmetric DEK using CSPRNG
    S->>S: RSA-OAEP encrypt DEK with R's public key
    S->>S: AES-GCM encrypt data with DEK
    S->>R: Wrapped DEK + ciphertext + nonce/tag + metadata
    R->>R: RSA-OAEP decrypt DEK with private key
    R->>R: AES-GCM decrypt data and verify tag
~~~

The diagram shows that RSA typically **protects a symmetric key**, while large data is handled by AES-GCM or an appropriate symmetric AEAD. This combination is called **hybrid encryption**; when layering DEK/KEK and key storage mechanisms, it can be organized under an **envelope encryption** model.

### 3.1. Why Not Use RSA to Encrypt an Entire File?

RSA-OAEP can only encrypt a message smaller than the modulus minus the space reserved for encoding and the hash function:

\[
mLen \leq k - 2hLen - 2
\]

Where `k` is the modulus length in **bytes**, and `hLen` is the OAEP hash output length in bytes. For example, **RSA-2048** has `k = 256` bytes; if OAEP uses **SHA-256** with `hLen = 32`, the maximum message is **190 bytes**. You cannot feed a multi-megabyte file directly into a single RSA-OAEP operation.

Beyond size limits, RSA private-key operations are more expensive than symmetric encryption. Practical designs typically:

1. Generate a 256-bit DEK for AES-GCM or ChaCha20-Poly1305.
2. Encrypt the data with the DEK and a valid nonce.
3. Use RSA-OAEP to wrap the DEK for the recipient, or use a KMS service to wrap the DEK per policy.
4. Store/send the ciphertext, nonce, authentication tag, wrapped DEK, key ID, and format information.

**Note:** encrypting with a public key alone **does not verify the sender's identity**. Anyone possessing the public key can create a ciphertext sent to the recipient. If sender authentication is needed, an appropriate authentication/signature/protocol mechanism must be added; do not infer it from RSA-OAEP.

### 3.2. Explicitly Specifying OAEP Parameters

OAEP parameters include the **main hash function, MGF (Mask Generation Function), MGF1 hash function, and label**. In Java, do not assume the name `OAEPWithSHA-256AndMGF1Padding` guarantees every provider selects SHA-256 as the MGF1 hash function. If interoperability and a fixed format are required, **explicitly pass `OAEPParameterSpec`** and test both the encrypting and decrypting sides.

Do not arbitrarily switch between SHA-256 and SHA-1, change the MGF1 digest, or alter the label between the two ends. Parameter mismatches cause decryption to fail; weak or non-standard configurations can degrade security guarantees.

## 4. RSA for Digital Signatures: RSA-PSS

**RSA-PSS (RSASSA-PSS)** is a digital signature scheme using RSA and a randomized padding mechanism. The signer uses the **private key**; the recipient verifies with the corresponding **public key**:

~~~text
signature = RSASSA-PSS-Sign(privateKey, message)

valid = RSASSA-PSS-Verify(publicKey, message, signature)
~~~

In practice, the scheme uses a cryptographic hash function and specific encoding; the library handles these steps automatically. **Never compute a hash yourself and call raw RSA** because doing so easily introduces signature vulnerabilities and breaks protocol rules.

Digital signatures aim to provide:

- **Integrity:** modifying the message after signing causes verification to fail under appropriate security assumptions.
- **Origin authenticity:** if the public key is reliably bound to a subject, a valid signature indicates that the entity controlling the private key signed the corresponding data.
- **Traceability evidence:** the signature, certificate chain, timestamp, and signing logs can be stored to support auditing, though legal validity and historical proof also depend on policy and evidence infrastructure.

**A digital signature does not encrypt the message.** Anyone verifying the signature can still read the content if the message is not separately encrypted.

### RSA-PSS vs. RSA PKCS#1 v1.5 Signature

RSA PKCS#1 v1.5 **for signatures** still exists in many protocols and legacy systems. RSA-PSS is the modern choice generally preferred for new signing designs when supported by the platform. Do not confuse **PKCS#1 v1.5 encryption** with **PKCS#1 v1.5 signature**: they are two different schemes with distinct risk models.

In PSS, the critical parameters are **hash**, **MGF1 hash**, **salt length**, and **trailer field**. Both sides must agree on the exact parameter set and pre-signing message format (for example, canonical JSON or binary encoding with explicit field lengths).

If a public key is shared without verifying its origin, an attacker can substitute their own public key and present a valid signature under the fake key. Therefore, **public key distribution and authentication** are also an indispensable part of key management.

## 5. How Is a Public Key Trusted? Digital Certificates and PKI

A public key is **not secret**, but **must be authenticated to the right subject** in scenarios requiring anti-spoofing.

**Public Key Infrastructure (PKI)** commonly uses **X.509 digital certificates** signed by a Certificate Authority (CA) to bind an identity, public key, usage scope, and validity period into a verifiable structure.

~~~mermaid
flowchart LR
    Root[Trusted Root CA] -->|Signs certificate| Intermediate[Intermediate CA]
    Intermediate -->|Signs certificate| Cert[Service certificate]
    Cert --> Pub[Service public key]
    Pub --> Verify[Verify signature / authenticate partner]
    Policy[Hostname, validity, key usage, revocation, policy] --> Verify
~~~

When checking a certificate or signature, the system must evaluate the **trust chain, subject name/identity, validity period, permitted key usage, algorithms, revocation status when applicable, and application policy**. Mathematically checking a signature against a public key of unknown origin **does not prove** the sender's identity.

**TLS 1.3 example:** a server can use an appropriate RSA private key to **sign and authenticate part of the handshake** per the protocol-supported scheme; symmetric traffic keys are derived via the key schedule (typically with contributions from (EC)DHE). **TLS 1.3 does not use the legacy RSA key transport / RSA key exchange of TLS 1.2.** Thus, "a TLS certificate with an RSA key" does not mean HTTPS data is encrypted directly with RSA.

**Long-term digital signatures:** when verifying records signed many years ago, current certificate expiration must not be treated as the sole condition. You may need **trusted signing-time evidence**, certificate status at the relevant time, timestamps, and a historical verification policy.

## 6. RSA Key Pair Lifecycle Management

An RSA key pair may persist across many TLS sessions, signing operations, or encryption batches. Therefore, lifecycle management must be more concrete than "generate a key pair and save a PEM file."

| Stage | Actions Required | Risk if Done Wrong |
| --- | --- | --- |
| **Policy definition** | Define `ENCRYPT/DECRYPT` vs. `SIGN/VERIFY` purpose, owner, security level, cryptoperiod, recovery plan | Sharing one key across purposes, unclear accountability |
| **Generation** | Generate key pair via trusted library/CSPRNG or inside HSM/KMS, with compliant modulus and parameters | Weak primes, low entropy, easily derivable key |
| **Provisioning** | Grant private-key usage to the right workload; publish public key/certificate via trusted channel | Private key exposure or public key substitution |
| **Storage** | Store private key in KMS/HSM/protected keystore; restrict export, controlled backups | Private key leaked via source, files, images, backups, logs |
| **Use** | Enforce `Sign` or `Decrypt` permissions, monitor key ID, caller identity, outcomes, and quotas | Unauthorized signing, unauthorized data decryption |
| **Rotation** | Create new pair, route new operations to new key, maintain handling for old data/signatures when needed | Inability to read old ciphertexts, broken verification |
| **Retire / revoke** | Stop new signing/encrypting with old key, revoke certificate/permissions when needed | Old key remains trusted or continues to be used |
| **Destroy** | Destroy private key material when no dependencies remain and retention obligations are met | Loss of decryption capability or failure to meet retention obligations |

### 6.1. Separating Keys by Purpose

A system should consider using **two separate RSA key pairs** for **signing** and **decryption/unwrapping**, rather than using the same private key for all tasks. Separation helps scope permissions and prevents a workflow authorized to sign from being able to decrypt data.

**Private keys should not be exported from an HSM/KMS** whenever mechanisms and operational requirements allow. A signing service can call the `Sign` API without receiving private key bytes. With RSA-OAEP, a service can call `Decrypt/Unwrap` under its permissions, while policy changes and key deletion are managed by a separate role.

### 6.2. Rotation Must Account for Existing Data

Suppose RSA key pair `rsa-wrap-v1` is used to wrap DEKs for three months. When switching to `rsa-wrap-v2`:

1. New data and DEKs are wrapped under public key `v2`.
2. Legacy wrapped DEKs still require the ability to use private key `v1`, unless they have been rewrapped.
3. The system must store **key ID, key version, OAEP algorithm, and parameters** to unwrap accurately.
4. Only disable decryption permissions or destroy `v1` after checking backups, snapshots, and unmigrated data.

For **signing keys**, stopping new signatures with the old private key does not mean deleting the associated public key/certificate: legacy records may still require verification during their retention period.

### 6.3. If a Private Key Is Compromised

**Do not wait for the scheduled rotation.** Isolate the compromised identity, stop misuse of the key, review KMS/HSM logs, generate a replacement key, and transition trust:

- **Compromised signing private key:** address the possibility of forged signatures, revoke the certificate or trust binding per the active mechanism, update trusted public keys, and investigate signatures within the affected window.
- **Compromised decryption/unwrapping private key:** an attacker can decrypt any wrapped DEK they collected, even from before rotation. Rewrapping current data alone **does not erase previously exposed wrapped DEK copies**; evaluate DEKs, ciphertexts, data scope, and consider rotating DEKs and re-encrypting.

With RSA-OAEP, do not treat rotation as a way to make already-exposed information secret again. Once an attacker holds the private key and has saved ciphertexts created for that public key, changing the current configuration does not prevent already-captured records from being decrypted.

## 7. RSA in KMS, HSM, and Envelope Encryption

**KMS** provides the layer for identity management, permission policies, key lifecycle, and cryptographic operation APIs. **HSM** provides a dedicated hardware boundary for holding and using sensitive keys according to device capabilities. A KMS may use an HSM behind the scenes, but **not every RSA algorithm or mode is available on every KMS/HSM**.

Reference design:

~~~mermaid
flowchart TD
    Owner[Key management team] -->|Policy, rotation, audit| KMS[KMS / HSM]
    App[Application] -->|Encrypt with DEK| Store[(Ciphertext + tag + nonce)]
    App -->|Wrap DEK with RSA-OAEP or KMS API| Wrapped[Wrapped DEK]
    Wrapped --> Store
    KMS -->|Holds non-exportable RSA private key| RSA[RSA decryption key]
    App -->|Authorized unwrap request| KMS
    App -->|Sign per business authorization| KMS
    KMS -->|Holds separate signing private key| Sign[RSA-PSS key]
    Audit[Audit system] <-->|Key usage & policy events| KMS
~~~

In this model, **RSA is one way to wrap a DEK**, not a mandatory requirement for all envelope encryption. Many KMS services use symmetric KEKs to wrap DEKs. Choosing between RSA-OAEP and AES key wrap / AEAD depends on **recipient requirements, public-key distribution capability, access policies, performance, and KMS capabilities**.

For multi-tenant data:

- Application authorization determines **which user is allowed to view a record**.
- IAM/KMS policy determines **which workload is allowed to sign or decrypt a DEK**.
- Protocol-protected metadata helps accurately determine **tenant, key ID, algorithm, version, and AAD**.
- Audit logs record caller identity, operation type, key, and outcome; **never log private keys, DEKs, or plaintext**.

Being granted `Decrypt` in KMS does not mean every user of the application is allowed to view all data.

## 8. Java 17 Example: RSA-OAEP and RSA-PSS

The following example demonstrates **two separate key pairs**: one pair to wrap/recover an AES-256 DEK using RSA-OAEP, and one pair to sign/verify using RSA-PSS. This is a **local example** for learning the APIs and does not yet include secure key storage, PKI, IAM, KMS, or incident recovery.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public class RsaKeyManagementDemo {
    private static final OAEPParameterSpec OAEP_SHA256 =
            new OAEPParameterSpec(
                    "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                    PSource.PSpecified.DEFAULT);

    private static final PSSParameterSpec PSS_SHA256 =
            new PSSParameterSpec(
                    "SHA-256", "MGF1", MGF1ParameterSpec.SHA256,
                    32, PSSParameterSpec.TRAILER_FIELD_BC);

    static KeyPair newRsaKeyPair() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072); // Demo: 3072-bit modulus.
        return generator.generateKeyPair();
    }

    public static void main(String[] args) throws Exception {
        // Two key pairs serving different purposes.
        KeyPair wrappingKey = newRsaKeyPair();
        KeyPair signingKey = newRsaKeyPair();

        KeyGenerator aes = KeyGenerator.getInstance("AES");
        aes.init(256);
        SecretKey dek = aes.generateKey();

        // Wrap DEK using public key; explicitly specify OAEP SHA-256 / MGF1 SHA-256.
        Cipher wrap = Cipher.getInstance(
                "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        wrap.init(Cipher.ENCRYPT_MODE, wrappingKey.getPublic(), OAEP_SHA256);
        byte[] wrappedDek = wrap.doFinal(dek.getEncoded());

        // Only the entity with the private key and proper permissions can unwrap.
        Cipher unwrap = Cipher.getInstance(
                "RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        unwrap.init(Cipher.DECRYPT_MODE, wrappingKey.getPrivate(), OAEP_SHA256);
        byte[] restoredDek = unwrap.doFinal(wrappedDek);
        if (!MessageDigest.isEqual(dek.getEncoded(), restoredDek)) {
            throw new IllegalStateException("DEK mismatch");
        }

        byte[] message = "Order: 123|amount=500"
                .getBytes(StandardCharsets.UTF_8);

        // Sign with the private key dedicated solely to signing.
        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(PSS_SHA256);
        signer.initSign(signingKey.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // The verifier needs the genuine, origin-authenticated public key.
        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(PSS_SHA256);
        verifier.initVerify(signingKey.getPublic());
        verifier.update(message);
        if (!verifier.verify(signature)) {
            throw new IllegalStateException("Invalid signature");
        }

        // Modifying the message after signing: verification must fail.
        verifier.initVerify(signingKey.getPublic());
        verifier.update("Order: 123|amount=900"
                .getBytes(StandardCharsets.UTF_8));
        if (verifier.verify(signature)) {
            throw new AssertionError("Tampered message accepted");
        }
        System.out.println("RSA-OAEP and RSA-PSS: OK");
    }
}
~~~

### Mandatory Points When Moving the Example to a Real System

1. **Never store long-term private keys in source code or configuration files.** A KMS/HSM or protected keystore should manage lifecycle and permissions where appropriate.
2. **Never treat a public key from a request as trustworthy.** A trusted distribution mechanism such as PKI, managed fingerprints, or a suitable trust store is required.
3. **Wrap small keys; encrypt bulk data with AEAD.** This sample wraps the DEK and does not yet show the AES-GCM payload encryption and nonce/tag management steps.
4. **Pass exact OAEP/PSS parameters across all components.** Differences in hash, MGF1 hash, PSS salt length, or message formatting cause compatibility failures.
5. **Handle decryption/signing errors per policy.** Never return error details that could create an oracle, and never try decrypting with a weak scheme as an unapproved fallback.
6. **Message formatting before signing must be deterministic.** For JSON, define clear canonicalization/encoding rather than signing arbitrary strings and verifying against differently serialized strings.
7. **Store key ID, version, and algorithm parameters** alongside the wrapped DEK or signature to support rotation and historical verification.
8. **Restrict and audit private-key operations** such as `Sign` and `Decrypt` by workload, tenant, quota, and risk.

## 9. Common Risks and Mistakes

| Mistake | Consequence | Appropriate Mitigation |
| --- | --- | --- |
| Using textbook RSA, custom padding, or manual byte handling | Can break encryption and signature security | Use RSA-OAEP/RSA-PSS via standard libraries |
| Using RSA to encrypt an entire large payload | Exceeds size limits, high resource cost | Hybrid/envelope encryption: RSA protects DEK, AEAD encrypts data |
| Assuming a public key with a valid signature suffices to trust identity | Could verify an impersonator's signature | Authenticate certificate chain/trust binding and identity |
| Storing plaintext private keys in Git, images, or unprotected backups | Anyone reading a copy can sign or decrypt | KMS/HSM, least privilege, controlled backups |
| Sharing one private key for all purposes | Broadens blast radius on compromise | Separate signing and unwrapping keys, separate environments/tenants as appropriate |
| Rotating keys while forgetting legacy wrapped DEKs | Inability to read legacy data or restore backups | Store key ID/version, maintain controlled legacy access, rewrap |
| Only rotating the KEK after an old private key leaks | Old ciphertext/wrapped DEK copies can still be decrypted | Assess DEK exposure, re-encrypt when needed, execute incident response |
| Signing non-canonical data or lacking context | Signatures may not cover intended transaction semantics | Versioned format, domain separation, and signing context |
| Ignoring expired/revoked certificates during verification | Trusting invalid identities or documents | Build PKI policies and point-in-time verification |
| Using RSA 1024 or legacy parameters purely for compatibility | Security level fails modern requirements | Review modulus length, schemes, cryptoperiod, and upgrade path |
| Assuming digital signatures encrypt content | Cleartext data leaks in signed messages | Encrypt separately if confidentiality is needed |
| Not auditing sign/decrypt operations | Difficult to detect private key abuse | Access control, event logging, and anomaly alerts |

## 10. Real-World Scenario: Signing Invoices and Protecting Customer Data

An invoicing service needs to **sign electronic invoices** and **encrypt customer data** at rest. The architecture uses two separate mechanisms:

- **RSA-PSS signing key:** the private key resides in an HSM/KMS or equivalent protected boundary; the issuing service has permission to call `Sign` on business-approved data. The public key/certificate is used to verify signatures.
- **Symmetric DEK + KEK:** customer data is encrypted with AES-GCM; the DEK is protected by KMS or RSA-OAEP per the approved design.

**When issuing an invoice:** the application checks user permissions, canonicalizes the data to be signed (fixed byte encoding), submits the hash/message to the signing workflow per API, and stores the signature along with key ID, data format, and required evidence. The recipient verifies the signature **and** authenticates the public key/certificate per policy.

**When reading customer records:** the application checks record access permissions, unwraps the DEK if authorized, verifies the AEAD tag, and passes plaintext only into authorized business flows. `Sign` permission must never implicitly grant `Decrypt` permission, and vice versa.

**When rotating the signing key:** the service begins signing new invoices with the new private key; the old version's public key/certificate is retained to verify historical records per retention periods and evidence policy. If the old signing private key is compromised, potentially forged signatures must be assessed and certificate revocation/re-issuance triggered where applicable.

**When rotating the DEK-wrapping key:** new data uses the new KEK. For legacy wrapped DEKs, rewrapping capability and backup recovery must be verified before disabling the old private key. If the private key is compromised, account for the possibility that an attacker already captured old wrapped DEKs, rather than merely changing the key alias in the application.

This scenario highlights the interplay between **asymmetric cryptography, digital signatures, symmetric encryption, KMS/HSM, envelope encryption, access control, and auditing** in a real system.

## 11. Secure RSA Design Checklist

- [ ] Is RSA used for **OAEP key wrapping** or **PSS signing**, with keys separated by purpose?
- [ ] Do the modulus, algorithm, hash/MGF1/salt parameters, and cryptoperiod comply with applicable policies?
- [ ] Is the key pair generated by a CSPRNG or inside a trusted KMS/HSM/keystore?
- [ ] Is the private key non-exportable or prevented from plaintext storage outside approved boundaries?
- [ ] Does the public key/certificate have mechanisms to verify identity, chain, validity, key usage, and revocation?
- [ ] Is bulk data encrypted using AEAD with a DEK instead of directly with RSA?
- [ ] Are key ID/version and algorithm metadata stored to decrypt legacy data and verify historical signatures?
- [ ] Do IAM/KMS policies clearly separate `Sign`, `Decrypt/Unwrap`, policy administration, and business permissions?
- [ ] Does rotation account for backups, legacy wrapped DEKs, certificates, and historical verification needs?
- [ ] Is there an incident process for private key compromise, investigating anomalous signatures, and assessing exposed data?
- [ ] Does auditing track sensitive operations without logging private keys, DEKs, or plaintext?
- [ ] Have long-term requirements and a post-quantum cryptography roadmap been evaluated when needed?

## 12. Self-Check Questions

**1. Does RSA always use the private key to encrypt and the public key to decrypt?**  
No. In **RSA-OAEP**, the sender uses the **recipient's public key to encrypt**; the recipient uses the private key to decrypt. In **RSA-PSS**, the signer uses the private key to sign and the verifier uses the public key to verify. The two workflows have different schemes and objectives.

**2. Can a 10 MB file be encrypted directly using RSA-OAEP?**  
No. RSA-OAEP limits message size based on modulus and hash length. The system should use AEAD to encrypt the file with a DEK, then wrap the DEK with RSA-OAEP/KMS.

**3. Why is successful signature verification alone not enough to conclude the signer's identity?**  
Because verification only proves the signature corresponds to a public key. A trusted source is needed to bind that public key to an identity and key usage policy.

**4. Can RSA-OAEP replace RSA-PSS for signing?**  
No. RSA-OAEP is an encryption scheme and RSA-PSS is a digital signature scheme; they must not be substituted arbitrarily.

**5. Why store key ID/version when an RSA key pair is rotated?**  
Because legacy wrapped DEKs may require the old private key version to decrypt, and legacy signatures require the exact public key version to verify.

**6. Is simply rewrapping DEKs enough to be safe after an old RSA private key leaks?**  
Not necessarily. If an attacker already possesses the old private key and wrapped DEKs, they can decrypt the DEKs and captured ciphertexts. Affected data must be assessed, and DEK replacement with re-encryption should be considered.

**7. If TLS 1.3 uses an RSA certificate, is HTTPS traffic encrypted with RSA?**  
No. The RSA key can be used to sign for handshake authentication; traffic is protected by symmetric traffic keys derived from the TLS key schedule.

## Key Takeaways

**RSA is public-key cryptography with two core applications: RSA-OAEP for protecting small secrets/symmetric keys and RSA-PSS for digital signatures.** A secure system must use proper schemes and parameters, authenticate public keys, protect private keys, enforce purpose-based permissions, manage versions and cryptoperiods, plan rotation/revocation, audit operations, and preserve the ability to read legacy data or verify legacy signatures. In real applications, RSA commonly combines with **symmetric AEAD, KMS/HSM, and envelope encryption** rather than processing all data directly.
