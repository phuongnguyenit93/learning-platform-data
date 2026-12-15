# Key Pair – Public Key and Private Key

A **key pair** consists of two mathematically related cryptographic keys in an asymmetric cryptosystem:

- **Public key:** can be distributed to others to verify signatures, encrypt data, or participate in establishing a shared secret, depending on the algorithm.
- **Private key:** controlled by the owner; used to sign, decrypt, or participate in establishing a shared secret, depending on the algorithm. This is the component that must be strictly protected.

A key pair is generated using an appropriate key generation algorithm. With secure algorithms and parameters, knowing the public key does not allow deriving the private key with practical computing power. The two keys **cannot swap roles arbitrarily**: usage capabilities depend on the algorithm and the purpose for which the key was generated.

In cryptographic key management (**SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**), understanding key pairs is foundational to designing the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction**. Key pairs connect the topics of symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. What Are Key Pairs Used For?

### 1.1. Digital Signing and Signature Verification

The owner uses the **private key to sign** a message (or data processed according to the signature algorithm). The recipient uses the corresponding **public key to verify** the signature. If the signature is valid and the public key has been authenticated as belonging to the correct subject, the recipient has grounds to trust that the data was not modified after signing and that the signature was created by the party controlling the private key.

~~~mermaid
flowchart LR
    A["Message"] --> B["Sign with private key"]
    P["Private key: keep secret"] --> B
    B --> C["Message + signature"]
    C --> D["Verify with public key"]
    U["Public key: owner authenticated"] --> D
    D --> E{"Valid signature?"}
    E -->|Yes| F["Accept integrity and signing origin per policy"]
    E -->|No| G["Reject"]
~~~

Example: a token-issuing service signs a JWT with its private key; services receiving the token verify the signature with the corresponding public key. **Signing does not encrypt content**: the token data remains readable without a separate encryption layer. Verification must also check allowed algorithms, expiration, issuer, audience, and business conditions.

### 1.2. Asymmetric Encryption and Decryption

With an **algorithm that supports encryption** such as RSA-OAEP, the sender can encrypt a small amount of data using the recipient's public key; only the party holding the corresponding private key can decrypt it. In real-world systems, people typically **encrypt large data with a symmetric key** (such as AES-GCM) and then use an appropriate asymmetric mechanism to protect that symmetric key.

Example hybrid encryption flow:

1. Generate a random **data encryption key (DEK)** to encrypt the file using an authenticated encryption algorithm, such as AES-GCM.
2. Protect the DEK with the recipient's public key via an appropriate standard mechanism, such as RSA-OAEP for sufficiently small inputs or a hybrid encryption scheme like HPKE.
3. Store or transmit the data ciphertext along with the protected DEK and necessary information (algorithm, nonce, key version).
4. The recipient uses their private key via the corresponding mechanism to recover the DEK, then decrypts and verifies the integrity of the data.

**Note:** Envelope encryption using KMS in practice also commonly relies on a KMS **symmetric master key (KEK)** to wrap the DEK; not every envelope encryption system requires a key pair.

### 1.3. Key Agreement

Some key pairs are used for **key agreement**, such as X25519. Both parties combine their own private key with the other party's public key to compute the same secret value, then use a key derivation function (KDF) to generate symmetric session keys. The resulting value should not be used directly as an AES key without performing the protocol's derivation step.

Key agreement **does not inherently authenticate identity**: if an attacker replaces the public key in transit, they can perform a man-in-the-middle (MITM) attack. The protocol must authenticate public keys, certificates, or the handshake transcript by design.

## 2. Distinguishing Types of Key Pairs

| Algorithm/Mechanism | Primary Use | Key Points to Remember |
| --- | --- | --- |
| **RSA-PSS** | RSA digital signatures | Uses secure padding/signing mode; never replace it with raw RSA operations. |
| **RSA-OAEP** | RSA asymmetric encryption | Input size is limited; suited for protecting small data or as part of a hybrid solution. |
| **ECDSA** (e.g., P-256) | Elliptic-curve digital signatures | Nonce quality during signing is critical; use standard libraries. |
| **Ed25519** | Digital signatures | Used for signing and verification; **not** an encryption or ECDH algorithm. |
| **X25519** | ECDH key agreement | Used to establish a shared secret; **not** a signing algorithm. |

Algorithm name, parameter set, key length, encryption/signature mode, and usage policies must be chosen together. Do not compare RSA key lengths and elliptic-curve key lengths by bit count alone because security levels are determined under different mathematical assumptions.

**Difference from symmetric keys:** symmetric encryption uses the same secret key (or related derived keys) on both sides; a key pair contains a private key and a public key with distinct roles. In large systems, the two mechanisms typically collaborate rather than completely replacing one another.

## 3. Does Possessing a Public Key Mean Identity Is Authenticated?

**No.** A public key can be shared widely, but it must be verified that it actually belongs to the intended subject. If an attacker tricks an application into using a fake public key, the application might encrypt data for the wrong party or accept the attacker's forged signatures.

Ways to bind a public key to an identity or trusted entity include:

- **X.509/TLS certificates:** the system verifies the certificate chain, domain name, validity period, and usage conditions per trust policy.
- **SSH host keys:** the client records or checks the server key's fingerprint before trusting it.
- **JWKS in authentication systems:** the issuer publishes public keys along with a key identifier (**kid**); the verifier retrieves keys from a configured trusted source and enforces algorithm, issuer, audience, and expiry.
- **Fingerprint/out-of-band:** two parties compare key fingerprints over an out-of-band trusted channel when appropriate.

**`kid` is only a key selection identifier**, not proof that the key is trustworthy. An unauthorized replacement of a public key remains dangerous even though the key itself is not secret.

## 4. Key Pair Lifecycle in Key Management

Key pair management does not stop at the key generation command. Each phase requires an owner, usage policy, and audit evidence.

| Phase | Activities to Perform | Risks When Done Wrong |
| --- | --- | --- |
| **Generation** | Use a cryptographically secure random number generator and approved algorithms/parameters; prefer generating private keys inside KMS/HSM when high security is required. | Predictable, overly weak, or duplicate keys. |
| **Provisioning/Registration** | Attach key ID, owner, environment, usage purpose, version, and authenticated public key/certificate. | Applications use the wrong key or accept a spoofed public key. |
| **Storage** | Protect private keys with HSM/KMS, secret stores, or encrypted storage with strict ACLs; distribute public keys with integrity protection. | Private keys leak via files, backups, environment variables, logs, or repositories. |
| **Usage** | Restrict sign/decrypt permissions by service and purpose, log access, avoid exporting private keys unless necessary. | Abuse of signing or decryption functions even without extracting raw key bytes. |
| **Rotation** | Create a new key pair, publish the new public key, transition applications to the new key ID, and plan support for old data/signatures. | Loss of ability to decrypt historical data or verify still-valid tokens/signatures. |
| **Revocation/Retirement** | Revoke key usage permissions and execute certificate revocation mechanisms, updating trusted keys/JWKS depending on system type. | Compromised keys remain accepted or continue generating signatures. |
| **Destruction** | Destroy key material and copies per policy, checking retention periods and recovery requirements. | Residual keys get exposed or data is permanently lost due to premature destruction. |

Example when rotating a JWT signing key: issue new tokens with private key version **K2**, while temporarily retaining public key **K1** in JWKS to verify unexpired K1 tokens. After the acceptance window expires, remove K1 per policy. If K1 is compromised, incident response may need to invalidate K1 tokens sooner, accepting the availability trade-off.

For key pairs used for **decryption**, old data typically still requires the old private key until it is decrypted and re-encrypted or handled under retention policy. Deleting a private key while ciphertexts still depend on it can make data unrecoverable.

## 5. Role of KMS, HSM, and Access Control

A **KMS (Key Management Service)** manages key lifecycle and usage policies via APIs. An **HSM (Hardware Security Module)** is dedicated hardware equipped with mechanisms to protect key material and execute cryptographic operations within the device's security boundary. A KMS service may use an HSM behind the scenes, but you must review the provider's actual capabilities and protection guarantees.

In a KMS/HSM-protected asymmetric key model:

1. The service generates the key pair according to the chosen algorithm and purpose.
2. **The private key can be marked non-exportable** and used only through signing or decryption APIs supported by the service.
3. The application receives the public key or certificate to distribute to systems needing verification/encryption.
4. Every sign/decrypt call is authorized by service identity, key scope, and environment; the system monitors for anomalous usage.

Thus, protecting a private key is not just about keeping its bytes secret. An attacker with permission to call the signing API can still produce unauthorized signatures. You must apply **least privilege**, separation of duties between key administration and key usage, approval policies when needed, traffic monitoring, and alerting.

Not every KMS supports the same algorithms or allows using a single key for both signing and decryption. Check the service's **key usage** declarations, API interfaces, and signature/ciphertext formats before designing integration.

## 6. Java Example: Generating a Key Pair and Signing/Verifying with Ed25519

The example below uses Java 17+ and the **Java Cryptography Architecture (JCA)** API to demonstrate three steps: generating a key pair, signing with the private key, and verifying with the public key.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class KeyPairDemo {
    public static void main(String[] args) throws Exception {
        // 1. Generate an Ed25519 key pair for an in-memory example.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keyPair = generator.generateKeyPair();

        byte[] message = "Phe duyet don hang #123"
                .getBytes(StandardCharsets.UTF_8);

        // 2. Owner signs with the private key.
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keyPair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        // 3. Recipient verifies with the corresponding public key.
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keyPair.getPublic());
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        // If content is modified, the signature is no longer valid.
        Signature tamperedVerifier = Signature.getInstance("Ed25519");
        tamperedVerifier.initVerify(keyPair.getPublic());
        tamperedVerifier.update("Phe duyet don hang #999"
                .getBytes(StandardCharsets.UTF_8));
        boolean tamperedValid = tamperedVerifier.verify(signature);

        System.out.println("Original valid: " + valid);        // true
        System.out.println("Modified valid: " + tamperedValid); // false
    }
}
~~~

**Significance:** the signature depends on the exact message and private key. The public key is sufficient to verify the signature without knowing the private key. However, this example does not prove who the signer is: production systems must still authenticate the binding between the public key and the identity of the person/issuing authority.

This is demonstration code with the private key residing in application memory. In systems with high key management requirements, the application should call KMS/HSM to sign by key ID and use an authenticated public key to verify. Do not write private keys to console, logs, source code, or unprotected external memory. Key and signature formats during system interoperability must follow their respective standards.

## 7. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Putting private keys into Git, images, static configs, or logs | Anyone who can read them can impersonate signing or decrypt depending on key purpose. | Use KMS/HSM or secret stores; scan for leaks, revoke/rotate keys if exposed. |
| Fetching public keys from unauthenticated sources | Key substitution attacks, MITM, or trusting forged signatures. | Verify certificates, fingerprints, issuer identity, and trusted JWKS sources. |
| Using Ed25519 to "encrypt", X25519 to "sign" | Incompatible APIs, flawed security properties in design. | Select algorithms matching their true function and configure distinct key usage. |
| Implementing cryptographic primitives yourself or using raw RSA | Padding, protocol, or data-handling flaws make the mechanism insecure. | Use vetted libraries/protocols, e.g., RSA-OAEP, RSA-PSS, HPKE. |
| Reusing one key pair for multiple unrelated purposes | Hard to isolate incidents, expands blast radius on key compromise. | Separate keys by purpose, environment, application, and usage policy. |
| Rotating keys while forgetting old data or tokens | Verification breaks, decryption capability is lost, or service outages occur. | Manage versions, transition periods, token lifetimes, and re-encrypt when needed. |
| Protecting only private key bytes while opening sign API access to all services | Attackers can abuse the key even without exporting the private key. | Restrict permissions by identity, key, purpose; audit and alert on anomalies. |
| Having no recovery process for critical decryption keys | Losing the key causes irreversible data loss. | Build controlled backup/recovery aligned with sensitivity; test periodically. |

## 8. Design Scenario: Signing Key for a Payment Service

A system has a **Payment Service** that publishes payment events and a **Ledger Service** that consumes them:

1. Payment Service owns signing key pair **P1**; the private key resides in KMS and only the Payment Service workload identity has sign permission.
2. Public key P1 is distributed via a trusted channel with a **key ID**. Ledger Service stores or retrieves the public key from an authenticated source.
3. When an event occurs, Payment Service signs canonicalized data containing transaction ID, amount, currency, timestamp, and message version. Ledger Service checks the signature, key ID, message age, and replay protection before posting to the ledger.
4. When rotating to **P2**, Ledger Service receives public key P2 before Payment Service begins signing with private key P2. Key P1 continues to be accepted only within a policy-permitted window.
5. If private key P1 is suspected of compromise, administrators disable P1 signing permissions, notify stakeholders, and update verification policy; operations reconciles events from the affected timeframe.

The key pair helps verify event integrity and signing origin; it **does not replace** service authentication, business authorization, replay protection, amount validation, or encryption of sensitive data.

## 9. Quick Takeaways

- **The private key is a secret requiring strict control; the public key is shared, yet its true owner must be authenticated.**
- Key pairs for **signing**, **encryption**, and **key agreement** serve different functions and cannot be substituted for one another.
- KMS/HSM helps manage and isolate private key operations; permissions to call key-using APIs must also be protected and audited.
- Key rotation, revocation, and destruction must account for tokens, signatures, and historical data still dependent on each key version.
- Secure systems must combine asymmetric cryptography with symmetric encryption, access control, identity management, logging, and an incident response plan.
