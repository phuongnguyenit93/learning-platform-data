# Private Key Protection in Asymmetric Cryptography

## 1. Why Must Private Keys Be Strictly Protected?

In **asymmetric cryptography**, a key pair consists of a **public key** and a **private key**. The public key can be shared according to the protocol's purpose; the private key must remain under the control of the authorized entity. The two keys are mathematically linked, yet knowing the public key **does not make computing the private key feasible** when the algorithm, parameters, and key length are properly chosen.

**Private key protection** is the set of measures protecting private key material, controlling key usage, and managing its lifecycle. It is a central pillar of cryptographic key management: a compromised or misused private key has consequences varying by its purpose:

- **Signing key:** An attacker can create forged signatures if they possess the private key or hijack permission to call signing operations. Example: forging software updates.
- **Decryption key:** An attacker can decrypt data encrypted to the corresponding public key, including older ciphertexts still stored.
- **Key-agreement key:** Private key compromise can jeopardize affected key-agreement sessions; impact depends on static vs. ephemeral keys and the protocol.
- **Authentication key:** An attacker can impersonate a server, device, or service in protocols accepting the corresponding public key/certificate.

For instance, a company uses a private key to sign software release packages. If the key file sits on a build machine readable by every CI job, a compromised job can steal the key. Moving the key into an HSM prevents exporting the material, yet if every job is still permitted to call `Sign`, a compromised job can ask the HSM to sign malware.

> **Principle:** Private key protection has three interconnected layers: **keeping key material secret**, **controlling authorization to perform operations with the key**, and **governing the lifecycle from generation to destruction**. One layer cannot substitute for another.

## 2. What Is a Private Key Used For?

Never make the sweeping statement that "a private key is used to encrypt." Its specific role depends on the algorithm and protocol.

| Mechanism | Role of Private Key | Role of Public Key | Examples |
| --- | --- | --- | --- |
| **Digital signature** | Creates signatures using RSA-PSS, ECDSA, or Ed25519 | Verifies signatures | Signing software, invoices, JWTs |
| **Public key encryption** | Decrypts data/keys encrypted to the public key | Encrypts for the recipient | RSA-OAEP in appropriate mechanisms |
| **Key agreement** | Participates in computing shared secret with peer's public key | Exchanged and authenticated between parties | ECDH, X25519 |
| **Public-key authentication** | Proves control of the private key per protocol | Verified via public key/certificate | TLS, SSH, device authentication |

**Separate key pairs by purpose**: signing keys, decryption keys, and key-agreement keys have different management requirements. Reusing one private key across multiple protocols increases incident blast radius or violates algorithm, certificate, and key-usage constraints.

### Assets Requiring Protection

1. **Key material:** the actual secret value of the private key, in an HSM/KMS, keystore file, memory, or device.
2. **Passphrases/passwords:** if leaked alongside an encrypted key file, an adversary can decrypt the file.
3. **Operation permissions:** `Sign`, `Decrypt`, and `DeriveKey` permissions can be abused even when a key is non-exportable.
4. **Administrative identities:** tokens, policies, roles, and grants authorized to permit access or alter key state.
5. **Copies and backups:** uncontrolled copies can cause leaks or render key destruction ineffective.
6. **Metadata and audits:** key ID/version, owner, certificates, approval evidence, and event logs.

## 3. Threat Model for Private Keys

Question to answer before choosing where to store a key: **where can an attacker obtain the key material, or force the system to use the key on their behalf?**

| Risk Source | Real-World Example | Consequence |
| --- | --- | --- |
| **Repositories / build artifacts** | Committing `.pem`, `.p12`, embedding keys in container images | Copies spread across Git history, registries, and caches |
| **File systems / backups** | Unnecessary accounts having read access to key files | Private key theft |
| **Process memory** | Heap dumps, core dumps, debuggers, compromised host | Exposure of decrypted keys in RAM |
| **CI/CD and secrets** | Pipeline printing passwords to logs; untrusted job granted signing permission | Secret leakage or abuse of signing operations |
| **IAM and KMS/HSM** | Admin granting themselves `Sign` or `Decrypt`; overly broad roles | Unauthorized key use even if non-exportable |
| **Personnel/operations** | Shared accounts, handoffs without revoking access | Inability to trace who performed operations |
| **Protocols and libraries** | Wrong algorithm, inappropriate padding, side-channel bugs | Key leakage or breaking protection goals |
| **Lost devices** | Laptop holding an unprotected SSH private key | Impersonation while verifiers still trust the public key |

### How Does Key Material Exposure Differ from Permission Abuse?

- **Key disclosure:** An adversary obtains a copy of the private key. Removing access to the original file **does not revoke copies already stolen**; the key pair must be rotated and related trust/data addressed.
- **Unauthorized key usage:** An adversary lacks the private key, yet invokes `Sign`, `Decrypt`, or `DeriveKey` APIs by hijacking an identity or permission. Isolate permissions, investigate operations, and evaluate key rotation requirements.
- **Loss of availability:** Private key is accidentally deleted with no recovery path; the system cannot decrypt data or continue signing/authenticating. Recovery capabilities must be designed for long-lived keys.

The term **non-exportable** generally indicates that a key management interface prohibits exporting private key material. It does not mean operation permissions cannot be abused or that the key is immune to operational, device, and configuration errors.

## 4. Protecting Private Keys from Creation

### 4.1. Key Generators and Trusted Parameters

Private keys must be generated using a **cryptographically secure random source (CSPRNG)** and recognized algorithms/parameter groups. Never derive private keys from timestamps, usernames, password hashes, or general-purpose random generators such as `java.util.Random`.

| Purpose | Common Potentially Suitable Choices | What to Verify |
| --- | --- | --- |
| Digital signature | RSA-PSS with sufficient key strength; ECDSA P-256/P-384; Ed25519 where supported | Protocol, signature encoding, operability, and compliance |
| Decrypting transported keys | RSA-OAEP with proper parameters | Never use "raw" RSA; never directly encrypt large volumes of data |
| Key agreement | ECDH with standard curves, X25519 | Peer public key authentication, shared secret/KDF handling |
| Server certificates | Public-key algorithms supported by TLS/PKI | Certificate management, renewal, trust chains, hostnames |

Do not swap an Ed25519 signing key with an X25519 key-agreement key just because they belong to related curve families. Algorithms and key usage must match protocol design.

### 4.2. Generate Where the Key Is Used Whenever Possible

For sensitive keys, prefer **generating the private key inside an HSM, TPM, secure enclave, or KMS service supporting the algorithm**. The application receives a **key ID/handle** to invoke permitted operations without ever retrieving key material.

If business requirements dictate using a software keystore, generate, store, load, and back it up within a controlled process; minimize the number of copies, authorized personnel, and duration the private key exists in plaintext.

A **non-exportable** policy should be decided at creation time. A private key already copied across multiple machines cannot be treated as "never exported" merely by moving the original into an HSM.

## 5. Protecting Private Keys at Rest

### 5.1. Distinguishing Key Formats and Security Levels

| Format / Storage Location | Content | Protection Notes |
| --- | --- | --- |
| **PEM `BEGIN PRIVATE KEY`** | Usually Base64-encoded PKCS#8 private key, **unencrypted** | Base64 is not encryption; never commit to repositories/logs |
| **PEM `BEGIN ENCRYPTED PRIVATE KEY`** | PKCS#8 encrypted with a passphrase per matching algorithm | Verify KDF/PBE, password policy, and file permissions |
| **PKCS#12 (`.p12`, `.pfx`)** | Container holding private key/certificate with protection depending on config/provider | Protect password, file, and appropriate encryption algorithms |
| **Java KeyStore (`JKS`)** | Legacy Java keystore format | Usually consider PKCS#12 or HSM/KMS for new designs |
| **PKCS#11 token/HSM** | Reference to a private key inside a device/module | Private key may be non-exportable; used via operations/handles |
| **Cloud KMS resource** | Identifier and metadata of a service-managed key | Must verify asymmetric key support and actual permissions |

A `.pem` file extension **does not tell you** whether a key is encrypted. Similarly, password-protecting a `.p12` does not replace host access control: a process able to read the file and knowing the password can still load the private key into memory.

### 5.2. Protecting Passphrases

Passphrases unlocking keystores should be distributed through a **secret manager** or an approved secret-provisioning mechanism with dedicated identities and audits. Avoid hardcoding in source code, storing alongside the key file, pasting into tickets/chats, printing to CI logs, or passing on command lines exposed in shell history.

If human-entered passphrases must be used, evaluate passphrase strength and the **password-based key derivation** mechanism encrypting the file. Never turn a password into a private key via a simple hash.

Additional measures include: restricting file permissions, disk encryption, process isolation, protecting backups, limiting debug privileges, and revoking access upon staff changes. These are **defense-in-depth** layers.

## 6. Protecting Private Keys in Transit and in Use

### 6.1. Minimize Moving Private Keys

In many architectures, **the private key never needs to be sent over the network**. Public keys or certificates are distributed; the private key stays where operations execute. If moving a private key is unavoidable (key import, authorized recovery, provider migration), the process must:

1. Clearly document justification, owner approval, timing, source, and destination.
2. Use supported export/import mechanisms, encrypted transport, and integrity verification.
3. Protect key material using appropriate wrapping/encryption; separately govern key-wrapping keys or unwrapping permissions.
4. Remove intermediate files and verify no leakage into logs, caches, email, chat, or unintended backups.
5. Record events and evidence of requester, approver, executor, and outcome.

Simply using TLS for the transport channel **is not enough** if the private key is then left unencrypted on the receiving host or written to logs.

### 6.2. When the Private Key Resides in Memory

With software keystores, an application decrypts the private key into RAM and uses JCA/JCE to sign or decrypt. Guard against heap dumps, core dumps, debug endpoints, swap, remote code execution, and overly broad host privileges.

With supported HSM/KMS, the application requests `Sign` or `Decrypt` via API and the private key **never leaves the protected boundary**. Still, compromise of an application identity permitted to call the API remains a real risk. Also check whether the API requires sending plaintext, digests, or ciphertexts and protect those inputs.

In Java, **it is impossible to guarantee all private key copies are wiped from RAM** solely by dropping references or zeroing a byte array. Avoid `getEncoded()` and `String` representations of keys, never print key objects, minimize sensitive data lifetimes, and prefer non-exportable key handles when appropriate.

## 7. Choosing KMS, HSM, TPM, or Secret Manager

| Tool | Strengths | Limitations to Understand |
| --- | --- | --- |
| **Encrypted software keystore** | Easy Java integration and small-scale operations | Key is normally loaded into app RAM once unlocked |
| **HSM** | Protects private keys and performs operations inside module; can be non-exportable | Must verify algorithms, drivers, HA/DR, PINs, auditing, and cost |
| **Cloud KMS** | Centralized APIs, IAM, rotation, and logging | `Sign`, `Decrypt`, import/export, and replication support depend on provider |
| **TPM / secure enclave** | Device-bound key protection | Backup/migration mechanisms and APIs differ from centralized KMS |
| **Secret manager** | Controlled secret storage and distribution | Storing a private key file in a secret manager **is not the same as** signing directly inside an HSM |

### Signature Diagram with a Non-Exportable Private Key

~~~mermaid
flowchart LR
    O[Key owner] -->|Approves policy and authorized callers| P[Key usage permissions]
    C[Key custodian] -->|Creates and administers per workflow| H[KMS/HSM: private signing key]
    P --> H
    A[Application with Sign permission] -->|Requests signing of valid data/digest| H
    H -->|Signature| A
    A -->|Data and signature| R[Recipient]
    U[Public key or certificate] -->|Verify| R
    H --> L[Audit log: key ID, caller, timestamp]
    V[Auditor] -->|Reviews| L
~~~

What must be protected is not merely non-exportability, but also **who has permission to invoke signing**, **what types of data can be signed**, and who can **modify policies** to grant themselves access.

### Segregation of Duties

| Role | Responsibility | Critical Restriction |
| --- | --- | --- |
| **Key owner** | Approves purpose, applications, cryptoperiod, rotation, and risk | Does not automatically hold private key or `Sign` permission |
| **Key custodian** | Creates/configures keys, secures KMS/HSM, executes lifecycle, monitors logs | Cannot self-grant usage outside approvals |
| **Key user / application** | Calls granted operations on exact key ID | Cannot edit policies, create/delete keys, or export material |
| **Security reviewer / auditor** | Audits separation of duties, permission changes, usage history | Appropriate read access; needs no private key |

**Separation of duties** ensures an administrator cannot independently request, approve, grant, and use a sensitive private key in the same chain of actions. High-risk operations such as importing/exporting key material or destroying root keys may require **dual control** per policy.

## 8. Java Example: PKCS#12 and Digital Signatures

This example illustrates a password-protected **software keystore**. We generate an EC key and self-signed certificate in a test environment, then load the private key to sign and use the public key to verify the signature.

**Step 1 — Create a test keystore** with JDK 11+:

~~~bash
keytool -genkeypair \
  -alias demo-signing \
  -keyalg EC \
  -keysize 256 \
  -sigalg SHA256withECDSA \
  -storetype PKCS12 \
  -keystore demo-signing.p12 \
  -validity 30 \
  -dname "CN=Demo Signing, OU=Learning, O=Example, C=VN"
~~~

Do not pass the password on the command line; `keytool` will prompt interactively. In real environments, protect keystore files and passwords, using keys/certificates issued through formal processes. **The self-signed certificate in this example is for learning only** and does not prove identity validated by a trusted CA.

**Step 2 — Load the private key and perform signing/verification**:

~~~java
import java.io.Console;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;
import java.security.cert.Certificate;
import java.util.Arrays;

public final class PrivateKeyProtectionDemo {
    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Use an interactive terminal for password entry");
        }

        char[] password = console.readPassword("PKCS#12 password: ");
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Password is required");
        }

        KeyStore store = KeyStore.getInstance("PKCS12");
        PrivateKey privateKey;
        PublicKey publicKey;

        try {
            try (InputStream in = Files.newInputStream(
                    Path.of("demo-signing.p12"))) {
                store.load(in, password);
            }

            Key key = store.getKey("demo-signing", password);
            if (!(key instanceof PrivateKey)) {
                throw new IllegalStateException("Missing private key entry");
            }
            privateKey = (PrivateKey) key;

            Certificate cert = store.getCertificate("demo-signing");
            if (cert == null) {
                throw new IllegalStateException("Missing certificate");
            }
            publicKey = cert.getPublicKey();
        } finally {
            Arrays.fill(password, '\0'); // wipe app-managed copy
        }

        byte[] message = "release:2026.11".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(privateKey);
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(publicKey);
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        System.out.println("Signature valid: " + valid);
        // Never print private key, getEncoded(), or password.
    }
}
~~~

**Expected output:** prints `Signature valid: true`. This proves the signature matches the loaded public key; it **does not prove the self-signed certificate has external trust**.

Points to clearly understand:

- `Console.readPassword` suppresses echo during input, yet password and private key may still be processed in RAM; wiping `char[]` is only **best effort**.
- `KeyStore.getKey` brings a private key object into the process; an encrypted file at rest does not mean the key cannot be extracted during use.
- Never log keys or passwords, never enable debug secret printing; restrict permissions on `.p12` files and backup locations.
- The program **does not verify certificate trust**. Production applications must validate trust chains/identities and key usage when required by the protocol.
- For high-security systems, replace software keys with a provider-supported **PKCS#11/HSM provider** or **KMS Sign API** so the application uses a key handle without an exportable private key copy.

## 9. Private Key Usage Permissions Must Be Controlled Independently

Even when key material sits inside an HSM, if a microservice is allowed to sign arbitrary bytes from unvalidated requests, it can become a **signing oracle**: an attacker submits malicious data and receives a valid signature.

### 9.1. Least Privilege

An invoice-signing service should only have `Sign` permission on its exact signing key, exact algorithm, and within required scope. It does not need `Decrypt`, policy edits, grant creation, key deletion, or access to another system's signing key.

~~~text
# Conceptual permission model, NOT a specific KMS policy syntax.
principal: invoice-signing-service
resource: invoice-signing-key/production
allowedOperation: Sign
allowedAlgorithm: ECDSA_SHA_256

disallowedOperations:
  - ExportPrivateKey
  - DeleteKey
  - ChangeKeyPolicy
  - UseOtherSigningKeys
~~~

Actual permissions/conditions depend on the product. Writing action names on paper **does not enforce API behavior**; they must be mapped into IAM, key policies, service accounts, and validation checks.

### 9.2. Business Validation Before Signing

Beyond IAM, the service must verify the record is approved, content type is valid, tenant, version, correlation ID, and rate limits. For software releases, verify the artifact/digest came from a pipeline that completed testing and approvals. An HSM cannot decide whether content is legitimate or approved.

### 9.3. Audit Both Usage and Administration

Record **key ID/version, caller, operation, algorithm, timestamp, outcome, correlation ID**, and related approval decisions. When signature traceability is needed, store artifact/digest identifiers per policy. **Never log private keys, passphrases, sensitive plaintext, or shared secrets**.

Monitor administrative events such as IAM/grant edits, logging disabled, alias changes, key disabling, and scheduled deletion. Audit logs must be protected from unauthorized modification/deletion and have clear retention periods.

## 10. Private Key Lifecycle: Creation, Provisioning, Usage, Rotation, and Destruction

| Stage | Management Requirement | Required Evidence |
| --- | --- | --- |
| **Proposal** | Define owner, custodian, purpose, algorithm, related data | Key inventory and approval |
| **Creation** | Generate with CSPRNG; choose storage boundary, export policy, key usage | Creation log and metadata |
| **Provisioning** | Distribute **public key/certificate**; grant private key usage only to required services | Key policy/IAM and approvals |
| **Storage** | Protect files/HSM/KMS, passphrases, backups | Permission checks and restore testing |
| **Usage** | Restrict operations, identities, algorithms, and data | `Sign`/`Decrypt` logs, alerts |
| **Rotation** | Create new key pair, update certificates/public keys, switch applications | Plan and test outcomes |
| **Revocation/retirement** | Block new operations per policy, revoke certificates/grants as needed | Decisions and change logs |
| **Destruction** | Destroy only after dependencies, retention, and legal requirements end | Destruction approval and backup-handling evidence |

### 10.1. Signing Keys and Decryption Keys Have Different Retirement Workflows

For a **private signing key**, after cutting over to `v2`, stop new signing with `v1` per policy. Recipients may need **old public keys, certificates, verification data, and timestamps** to verify historical signatures. Never delete public materials just because the private key retired.

For a **private decryption key**, old data encrypted to `v1` may still require private key `v1`. Before destruction, check ciphertexts, archives, backups, and **re-encryption or key-migration plans**. Destroying too early can cause permanent data loss.

For **ephemeral key-agreement private keys**, limit lifetime and erase session secrets when no longer needed. Keeping ephemeral private keys indefinitely can defeat **forward secrecy** expectations.

### 10.2. Distinguishing "Revocation" Actions

- **Certificate revocation:** Relying parties can evaluate trust status via PKI/CRL/OCSP and policy.
- **Revoking usage permissions:** Blocks a principal from calling `Sign` or `Decrypt` through KMS/HSM.
- **Disabling a key:** Blocks operations per the semantics of the KMS/HSM product.
- **Destroying a private key:** Destroys the secret material, potentially irreversibly.

Revoking a certificate **does not destroy the private key**; destroying a private key **does not notify** all parties that trusted the public key/certificate. The steps must be coordinated.

### 10.3. Backup and Recovery

Long-term data decryption keys usually require controlled recovery mechanisms. For non-exportable HSM keys, HA/DR options may rely on **product-supported internal replication/backup**, rather than exporting raw key files. Define who can restore, whether two-person (**dual control**) approval is required, run periodic tests, protect backup copies, and dispose of backups when retention expires.

Never manually "split a private key into several text chunks" and call it **split knowledge**. If secret sharing is required, use vetted cryptographic mechanisms and procedures.

## 11. Incident Response When Private Key Compromise Is Suspected

Suppose a CI job produces a signature on an unapproved artifact. Either a service identity was compromised, or the private signing key was copied.

A response workflow can include:

1. **Containment:** Suspend signing permissions for the involved identity, stop new requests, and preserve logs. Emergency response authority should be pre-defined.
2. **Triage:** Determine whether only `Sign` permission was abused or **private key material leaked**; establish timelines and affected key versions.
3. **Investigation:** Identify potentially affected signatures, ciphertexts, sessions, and partners; preserve required evidence.
4. **Replacement:** Create a new key pair from a trusted source, re-issue least-privilege permissions, update public keys/trust stores, and revoke certificates if appropriate.
5. **Data remediation:** If a decryption private key leaked, assess legacy data, DEK rewrapping options, re-encryption, or architectural adjustments.
6. **Recovery and validation:** Test sign/verify, old data access, denied permissions, and auditing before reopening the system.
7. **Post-incident review:** Document findings, fix root causes, check backups/copies, update inventory and runbooks.

**Never automatically permanently delete a decryption private key upon an alert**, as doing so can destroy access to valid data and hamper investigation. Prioritize isolating permissions and preserving evidence, then decide subsequent lifecycle steps based on risk assessment.

If a **private key was stolen**, merely changing the password on the old keystore file does not restore secrecy: the adversary still holds a copy of the key material. Rotate the key pair and address parties still trusting the old public key.

## 12. Real-World Scenario: Invoice Signing, Database Encryption, and HTTPS

An invoicing platform has three distinct needs:

| Need | Key Type | Protection Approach |
| --- | --- | --- |
| **Signing PDF invoices** | ECDSA/RSA-PSS private signing key and public verification key | KMS/HSM when supported, control `Sign`, verify content before signing |
| **Encrypting database records** | Symmetric AES-GCM DEK wrapped by a KMS KEK | Manage IV/nonce per DEK, key version, `Decrypt`, and retention |
| **HTTPS/TLS** | Certificate-bound private authentication key, ephemeral (EC)DHE keys, and symmetric traffic keys | Manage TLS/PKI per standard protocols; never retain ephemeral session keys indefinitely |

### Invoice Signing Flow

~~~mermaid
sequenceDiagram
    participant App as billing-service
    participant Approval as Policy/Approval
    participant HSM as KMS/HSM
    participant Client as Recipient
    App->>Approval: Authenticated invoice signing request
    Approval-->>App: Approved
    App->>HSM: Sign(digest/content per API, key ID)
    Note over HSM: Private key remains inside protected boundary
    HSM-->>App: Signature and key metadata
    App->>Client: Invoice + signature + verification info
    Client->>Client: Verify using trusted public key/certificate
~~~

The application only needs to receive the signature, yet **must verify content and approval status before calling the HSM**. A signing API accepting arbitrary bytes without validation can be abused.

For storage, the **envelope encryption** model typically uses an AES-GCM DEK to encrypt data while a KMS-managed KEK wraps the DEK. Never use a private signing key as a DEK or direct substitute for a KEK. If using public-key encryption to transport a data key to a partner, the partner's private decryption key requires its own protection, recovery, and lifecycle policy.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `.pem`/`.p12` and passwords into Git | Key exposed via history, caches, and artifacts | Rotate key if exposed; handle copies, permissions, and process |
| Treating PEM/Base64 as encryption | Private key is in plaintext | Use actual key encryption or HSM/KMS |
| Hardcoding passphrases in applications | Password easily extracted from source or logs | Secret manager, access control, and auditing |
| Granting multiple services `Sign` on the same key | Compromise of one service affects multiple functions | Dedicated keys per app/purpose and least-privilege IAM |
| Protecting key material only, without checking signed payload | Signing oracle signs malicious data | Content approval workflow and business constraints |
| Admin granting `Decrypt` to themselves | Bypasses separation of duties | Control policies/grants and require independent approval |
| Logging `getEncoded()` or private key objects | Keys and copies exposed in observability stacks | Do not export unnecessarily; audit logging/dumps |
| Using one key pair for signing, decryption, and ECDH | Expands blast radius; protocol/key-usage errors | Separate keys by algorithm and purpose |
| Rotating signing key then deleting old public key/certificate | Cannot verify historical signatures | Retain verification info per retention policy |
| Destroying decryption key while legacy data depends on it | Cannot decrypt archives/backups | Inventory dependencies and test restore |
| Revoking certificate while leaving signing API active | Operations can still be abused or unupdated peers accept it | Revoke permissions, rotate keys, and notify trust stores |

## 14. Pre-Production Checklist

1. **Purpose:** Is this private key for `Sign`, `Decrypt`, or `Key Agreement`? Are keys separated by purpose and environment?
2. **Generation:** Are CSPRNG, proper algorithm/length, and generation location decided before deployment?
3. **Storage:** Where does the key live: encrypted PKCS#8, PKCS#12, HSM, KMS, or device? Is the export policy explicit?
4. **Passphrase/secrets:** Provisioned via trusted mechanism? Any risk of leakage via shell, CI/CD, logs, images, or backups?
5. **In use:** Are host/debug/dump privileges restricted and private keys kept out of application memory when unnecessary?
6. **Access control:** Are only exact principals allowed valid operations? Who can edit policies, create grants, and self-authorize?
7. **Business controls:** Is signed content approved and bound to the right system/tenant/version?
8. **Lifecycle:** Are owner, custodian, key state, cryptoperiod, rotation, revocation, and destruction tracked in an inventory?
9. **Recoverability:** Are old decryption keys and backups still needed to read data? Have HSM/KMS HA/DR mechanisms been tested?
10. **Historical signatures:** Are old public keys/certificates and verification evidence retained long enough per policy?
11. **Monitoring:** Do logs capture caller, key ID/version, operation, timestamp, approval, and alerts without private keys/passwords?
12. **Incident response:** Is there a runbook to rapidly isolate, rotate keys, update trust stores, and assess data upon suspected key compromise?

### Key Takeaways

**Private key protection** is more than "putting a password on a key file." A secure system generates private keys from trusted sources, prefers **non-exportable keys inside KMS/HSM** where appropriate, controls **permissions to invoke operations**, protects files/memory/copies, and manages **rotation, revocation, recovery, destruction, and auditing**. Signing keys focus on protecting signature creation; decryption keys must account for reading legacy data; key-agreement keys require handling shared secrets and forward secrecy. Properly combining these layers with symmetric cryptography, digital signatures, and envelope encryption yields an operable, verifiable key lifecycle.
