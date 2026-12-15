# Use key: safe cryptographic key usage in the key management lifecycle

## 1. Why does the "Use key" phase decide the security of the entire system?

A Java service stores payment data using **AES-256-GCM**. The key is generated from an adequately strong random source, wrapped in **KMS**, has a rotation schedule, and only administrators may modify policies. At first glance, the system manages keys well. However, in business-logic code, a service account holds permission to **Decrypt data across all tenants**, reuses **AES-GCM nonces**, or logs plaintext DEKs for debugging.

In those cases, the AES algorithm and the key may remain strong, yet the system used the key **with the wrong scope, wrong method, or wrong purpose**. A single mistake in the **Use key** phase is enough to break confidentiality, integrity, or auditability of data.

**Use key** is the phase in the **key lifecycle** when a key that has been generated, provisioned, and placed under policy controls is used to perform **permitted** cryptographic operations, within the proper **context** and **timeframe**.

Examples of key usage operations:

- Using a **DEK** (*Data Encryption Key*) to encrypt or decrypt data with AES-GCM.
- Using a **KEK** (*Key Encryption Key*) to **wrap/unwrap** a DEK instead of encrypting every record directly.
- Using a **private signing key** to create digital signatures, and a trusted **public verification key** to verify them.
- Using an **HMAC key** to generate or verify MACs.
- Using a **key-agreement private key** together with a peer's authenticated public key to compute a shared secret.
- Using a **root/IKM** with a standard KDF to derive purpose-labeled child keys.
- Using **KMS/HSM** to perform cryptographic operations without exporting the private key/KEK when supported by the platform.

**Core message:** a key should only be used with the **right algorithm, right purpose, right principal, right context, right lifecycle state**, and with sufficient controls before, during, and after the operation.

### Learning objectives

After this lesson, you can:

1. Locate **Use key** in the lifecycle from key generation through revocation/destruction.
2. Distinguish **key material**, **key reference**, **key usage**, **key state**, **cryptoperiod**, and **key operation**.
3. Design **Encrypt/Decrypt, Sign/Verify, GenerateMac/VerifyMac, DeriveKey, Wrap/Unwrap** permissions under *least privilege*.
4. Apply **AES-GCM, nonces, AAD, and authentication tags** properly when using DEKs.
5. Understand how to use private signing keys, HMAC keys, ECDH private keys, and derived keys without conflating their roles.
6. Implement a Java 17 example with **JCA/JCE** for AES-GCM and Ed25519 signatures; recognize parts that must be replaced with KMS/HSM in production.
7. Analyze risks during key usage: wrong tenant, KMS API abuse, nonce reuse, key confusion, replay, secret logging, key caching, and using revoked keys.
8. Establish auditing, error handling, rotation, cryptoperiods, and response plans when key material or key-usage permissions are exposed.

## 2. Where does Use key sit in the key lifecycle?

The key lifecycle typically consists of tightly coupled activities:

~~~mermaid
flowchart LR
    A["Create / generate key"] --> B["Register, provision, protect"]
    B --> C["Activate and grant permissions"]
    C --> D["USE KEY: permitted cryptographic operations"]
    D --> E["Monitor, evaluate cryptoperiod"]
    E --> F{"Still suitable?"}
    F -->|"Yes"| D
    F -->|"Needs change"| G["Rotate / rekey / change state"]
    G --> H["Use new key; handle old data"]
    H --> I["Revoke, deactivate, archive, or destroy"]
    F -->|"Must not be used"| I
~~~

The diagram is a learning model and does not dictate that every system uses identical state names. For example, KMS providers may use **Enabled, Disabled, PendingDeletion**; key management standards may distinguish phases for new encryption, processing legacy data, and archival.

### 2.1. "Holding a key" differs from "permitted to use a key"

An application possessing a **key ID** or **public key** does not mean it may execute every operation.

A valid key usage request should generally satisfy:

~~~text
ALLOW USE =
    Key exists and matches algorithm/key type
    AND Key is in a state permitting the operation
    AND Principal/workload is authenticated
    AND Principal is granted the exact action
    AND Key is allowed for the purpose/environment/tenant
    AND Business resource is authorized
    AND Cryptographic parameters (nonce, AAD, context...) are valid
    AND Cryptoperiod/rotation rules are obeyed
~~~

**Key ID is only an identifier**, not a permission. If an attacker changes the key ID field to another tenant's key and the application still uses it, the bug is in **key selection policy and authorization**, even if KMS executes the cryptographic math properly.

### 2.2. Key material and key reference

| Concept | Meaning | Control points |
| --- | --- | --- |
| **Key material** | Secret bytes or actual cryptographic material used | Keep secret, protect in memory, avoid logging and unintended export |
| **Key reference / key ID** | Name/ID used to select a key in KMS/HSM/keystore | Never trust a client-supplied ID without checking policy |
| **Key usage** | Types of operations permitted with the key | Encrypt does not grant Decrypt; Sign does not grant DeriveKey |
| **Key state** | Active/revoked/pending-deletion state of the key | Do not use Disabled or PendingDeletion keys for new tasks if policy forbids |
| **Cryptoperiod** | Time span a key is permitted for a specified function | Can separate new-protection lifetime from old-data processing lifetime |
| **Key version** | Version of key material or identifier across rotations | Old data may still require older versions |
| **Key policy / grant** | Permissions and conditions for invoking key operations | Requires least privilege, auditing, time bounds, and environment scoping |

**Key usage** also appears in **X.509 Key Usage/Extended Key Usage** certificates. Certificate fields are one constraint layer under PKI policy; they **do not replace KMS IAM or business authorization**.

### 2.3. Use key is a family of operations, not a single function

There is no universal Java method named `useKey` fitting every key type. Depending on the use case:

- **Cipher** encrypts/decrypts.
- **Mac** creates MACs and the application verifies MACs per protocol rules.
- **Signature** signs or verifies signatures.
- **KeyAgreement** performs part of key agreement.
- **SecretKeyFactory** or **Mac** under a KDF derives keys.
- **KMS/HSM SDK** calls the corresponding APIs supported by the platform.

A sound design must **choose the primitive and key usage before choosing the API**.

## 3. Separate key roles before use

For safe management, the system must know what **purpose** each key serves. Never reuse a key merely because "it's also 32 bytes long."

| Key role | Appropriate operations | What must NOT be done |
| --- | --- | --- |
| **Symmetric DEK** | Encrypt/Decrypt content with appropriate AEAD | Share as a signing key, HMAC root, or KEK without explicit design |
| **KEK** | Wrap/Unwrap DEKs; protect other keys | Export KEK and arbitrarily encrypt every record directly |
| **HMAC key** | GenerateMac/VerifyMac per purpose | Expose secret to every client or reuse as an AES key |
| **Private signing key** | Sign permitted messages/manifests | Arbitrarily use as an ECDH private key or RSA decryption key |
| **Public verification key** | Verify signatures with right identity/trust | Accept any public key from the request and conclude signer is trusted |
| **Private agreement key** | KeyAgreement per exact protocol | Use shared secret directly as AES key, skip peer authentication |
| **Root key / KDF IKM** | Derive child keys by label/context | Distribute to every microservice or log root in telemetry |
| **Session/traffic key** | AEAD for one connection direction/epoch | Keep long-term to encrypt backups/databases |
| **Password-derived key** | Used within exact password-KDF scope | Use raw password or SHA-256(password) as AES key |

**Domain separation principle:** keys with different purposes, roles, protocols, tenants, or transmission directions should be generated/protected so the same key material is never accidentally reused across contexts with interaction risks.

Separating keys by role also shrinks the blast radius if one key or workload is compromised. However, if all derived keys come from the **same compromised root**, an attacker knowing the context can still derive corresponding child keys.

## 4. Key usage workflow: before – during – after controls

A sensitive task like decrypting a tenant's invoice can be implemented across three verification groups.

### 4.1. Before using the key

1. **Authenticate principal/workload:** who is making the call?
2. **Business authorization:** is the principal allowed to read/modify the requested invoice and tenant?
3. **Select the right key:** which key reference is bound to the environment, tenant, purpose, and version?
4. **Check state:** is the key Enabled/Active per policy? Is it disabled or scheduled for deletion?
5. **Check algorithm:** does the key type match AES-GCM, RSA-PSS, Ed25519, HMAC, or wrapping?
6. **Validate inputs:** are payload, key ID, nonce, AAD, signature, and formats within bounds?
7. **Check cryptoperiod:** is creating **new** ciphertexts/signatures permitted with this key?
8. **Resource limits:** are payload size, operation count, quotas, and rate limits acceptable?

### 4.2. During the cryptographic operation

- Use only **standard primitives** via maintained implementations.
- Never disable tag verification or skip signature validation on error.
- Clearly separate **Encrypt** and **Decrypt**, or **Sign** and **Verify**, in policies.
- Never send plaintext root keys, private keys, or KEKs to workloads that do not need to see them.
- Manage unique nonces/IVs per algorithm requirements.
- Bind AAD/encryption context to **authenticated context**.
- Never pass unauthenticated plaintext to business processing steps.
- Never perform **"try every key until one decrypts"** without an explicit migration policy.

### 4.3. After the operation

- Zero out or minimize lifetime of **plaintext DEKs, shared secrets, MAC keys, or derived keys** when possible.
- Never write private keys/DEKs/plaintexts into logs for debugging.
- Record **key ID/version, principal, action, resource, outcome, and request ID** in appropriate audits.
- Monitor authentication failures, permission abuse, and anomalous metrics.
- Never return error messages revealing other tenants' data or internal key details.
- Tag objects with which key version they used to support **rotation, migration, and recovery**.

~~~mermaid
flowchart TD
    A["Key usage request"] --> B["Identity + business authorization"]
    B --> C{"Authorized?"}
    C -->|"No"| X["Deny and log appropriate event"]
    C -->|"Yes"| D["Select key ID/version per policy"]
    D --> E["Check state, usage, algorithm, context"]
    E --> F{"Operation permitted?"}
    F -->|"No"| X
    F -->|"Yes"| G["KMS/HSM/JCA performs cryptographic op"]
    G --> H{"Verification succeeded?"}
    H -->|"No"| Y["Discard result, handle error safely"]
    H -->|"Yes"| I["Process authenticated data"]
    I --> J["Audit metadata; minimize secret retention"]
    X --> J
    Y --> J
~~~

**Never use decryption output to decide who is allowed to read that same data.** Permissions must be decided from principal and resource policy before or independently of cryptographic operations.

## 5. Use key for symmetric encryption: AES-GCM and DEKs

### 5.1. Encrypt and Decrypt are two different permissions

In **AES-GCM**, the same secret DEK is used for both encryption and decryption, yet **API invocation permissions** can be separated:

- **Producer:** needs to encrypt new messages/records.
- **Consumer:** needs to decrypt authorized content.
- **Auditor:** does not need to view plaintext, only metadata and audit results.
- **Key administrator:** manages policies/rotation, not automatically allowed to decrypt all records.

If a service that only needs Encrypt is granted permission to **Decrypt every DEK**, compromising that service lets an attacker read historical data far beyond its business need.

### 5.2. AES-GCM has four mandatory components

~~~text
Encrypt(DEK, nonce, plaintext, AAD)
       -> ciphertext + authentication tag

Decrypt(DEK, nonce, ciphertext, tag, expectedAAD)
       -> plaintext ONLY IF tag is valid
       -> authentication failure otherwise
~~~

| Component | What to get right |
| --- | --- |
| **DEK** | Strongly generated, right length, right purpose, managed key ID/version |
| **Nonce/IV** | Guarantee **never repeats under the same AES-GCM key**; track encryption count |
| **AAD** | Unencrypted yet authenticated metadata; exact same bytes on decryption |
| **Authentication tag** | Verified before using plaintext; never omit or truncate arbitrarily |

**Nonce reuse under the same AES-GCM key** is a severe flaw: it can break both confidentiality and integrity. Adding AAD or using a 256-bit DEK **does not fix nonce reuse**.

A **96-bit** nonce length is generally preferred for AES-GCM. With random nonces, account for collision probability at high volume; with counter nonces, ensure uniqueness across restarts, failovers, clones, and multiple instances. Choose the nonce strategy based on operational model, data volume limits, and cryptoperiod.

### 5.3. AAD binds ciphertexts to context

Example multi-tenant system:

~~~text
Plaintext = contents of invoice 154
AAD       = Encode("billing/v1", "invoice", tenantId="A", recordId="154")
DEK       = DEK scoped appropriately
~~~

If the server receives a request to read **tenant B**'s data, it must check permissions and build **expected AAD from the authenticated context**, rather than blindly trusting a mutable tenant ID stored inside the record. If an attacker moves **ciphertext, tag, nonce, and metadata together** and the application feeds that unverified metadata into AAD, record swapping can still pass authentication.

Define an **unambiguous AAD byte encoding** such as length-prefix, TLV, or canonical form; field ordering, Unicode normalization, and format version must stay consistent.

### 5.4. An authentication tag does not prove freshness

A valid ciphertext + AAD + nonce + tag can be **replayed intact**. AEAD authenticates integrity under the key, and does not inherently prevent **replay/rollback**.

If a transaction has business side effects, require **event IDs, sequences, versions, validated timestamps, idempotency state, or secure counters** per protocol. Do not put a timestamp in AAD alone and assume replay is blocked.

## 6. Use key for digital signatures: Sign and Verify

### 6.1. Private signing keys must have narrow usage permissions

With **Ed25519, ECDSA, or RSA-PSS**, the private signing key generates signatures, while the matching public verification key checks them.

~~~text
Sign(privateSigningKey, exactMessageBytes) -> signature
Verify(trustedPublicKey, exactMessageBytes, signature) -> true/false
~~~

Having the **private key** or permission to call HSM/KMS **Sign** enables creating valid cryptographic signatures. However, a valid signature can still attest **unauthorized content** if the signing service is compromised or fails to check business authorization before signing.

Separate:

1. **Permission to call Sign:** is the workload allowed to use this signing key?
2. **Permission to sign content:** is the workload allowed to issue this manifest, invoice, or token carrying these claims?
3. **Verify/trust permission:** does the recipient trust the public key for the right issuer/purpose?
4. **Freshness and state:** is the message still valid, un-replayed, and business-valid?

### 6.2. Verification keys must be trusted independently

If a client sends message, signature, and an arbitrary public key, Verify can return **true** even when an attacker generated their own key pair and signed forged data.

Use a **trust store, X.509 PKI, or a configured trusted JWKS endpoint**. The **kid** field only selects a key within the right issuer's key set; never turn **self-declared `kid/jku/x5u` fields in a token** into an unbounded trust source.

For X.509 certificates, verify chain, identity, validity, key usage, and revocation per policy. For JWTs, after signature verification, still verify **issuer, audience, exp/nbf, token type, and authorization**.

### 6.3. Signatures do not encrypt data

Digital signatures verify consistency among content, signature, and verification key, yet **do not hide content**. To protect invoice confidentiality, AES-GCM or appropriate encryption is still needed.

A product might use:

- **Private signing key** in an HSM to sign software manifests.
- **Public verification key** on clients to verify manifests.
- **SHA-256** to match each artifact against the signed manifest.
- Separate **DEK/KEK** if artifacts hold data needing encryption.

Never arbitrarily reuse an Ed25519 signing key as a KEK or ECDH private key.

## 7. Use key for HMAC/MAC, KDFs, and key agreement

### 7.1. HMAC: GenerateMac differs from VerifyMac

**HMAC-SHA256** uses a secret key to produce an authentication tag:

~~~text
mac = HMAC-SHA256(macKey, messageBytes)
valid = ConstantTimeEqual(
    HMAC-SHA256(macKey, receivedBytes), receivedMac)
~~~

If an application holds the **raw HMAC key**, cryptographically it can both **create and verify** tags. Therefore, distinguishing **GenerateMac** and **VerifyMac** permissions becomes genuinely enforceable when the key stays inside **KMS/HSM** and the service exposes two separately permissioned APIs without exporting key material.

Do not hand a raw HMAC key to every client just so they can verify webhooks: any client holding that key can **forge MACs**. If public verification is required, consider **digital signatures**.

**Never construct a MAC as SHA256(secret || message)** or a homegrown hash construction. Use standard HMAC bound to purpose, timestamp/event ID, and authenticated context per protocol.

### 7.2. KDF: permission to use root secrets is highly sensitive

A **Key Derivation Function** such as **HKDF** can derive child keys from strong input key material:

~~~text
rootSecret/IKM
    |
    +-- KDF(info="billing/v1|encrypt|tenant-A") -> DEK or key material A
    +-- KDF(info="billing/v1|audit-mac|tenant-A") -> MAC key B
    +-- KDF(info="billing/v1|wrap|tenant-A") -> KEK-like key C
~~~

Labels are illustrative only. Protocols must define **salt, info, byte encoding, output length**, and safe usage. Avoid sharing one root across all purposes if an overly broad DeriveKey permission can derive every child key.

**DeriveKey permission can be dangerous even when the root is non-exportable.** If a principal can ask the HSM to derive keys for any purpose/tenant, an attacker compromising that principal can use key material via the API without learning raw root bytes.

Weak password inputs **must not be fed directly into fast HKDF** and assumed brute-force resistant. Passwords require an appropriate **password-based KDF** like Argon2id, scrypt, or PBKDF2 per policy.

### 7.3. KeyAgreement: a shared secret is not yet a ready-to-use key

In ECDH/X25519 key agreement:

1. Each side holds its own private key.
2. Both sides exchange public keys.
3. Combine own private key and peer public key to compute a **shared secret**.
4. Derive traffic keys through a **KDF/key schedule** per protocol.
5. Authenticate the peer/transcript and use AEAD for data.

**Without peer authentication, ECDH is vulnerable to MITM.** Nor should you directly use the raw shared secret as an AES key or use one traffic key for both directions without key separation. In Java systems, usually let **TLS 1.3/JSSE** handle full authenticated key establishment.

### 7.4. Key wrapping is not key derivation

**Wrap/Unwrap** uses a KEK to protect another key (typically a DEK), e.g.:

~~~text
Random DEK ──Wrap with KEK──> WrappedDEK
WrappedDEK ──Unwrap with KEK──> Original DEK
~~~

**Derive**, by contrast, produces key material from a secret and KDF parameters. A DEK can be **randomly generated and wrapped**, or in some designs derived per policy; never conflate the two operations.

When wrapping, use **AES-KW/AES-KWP**, AEAD, or an appropriate KMS/HSM wrapping API. With AEAD mechanisms, handle nonce/tag and AAD/context per algorithm requirements; never use AES-ECB to "encrypt keys."

## 8. Key usage in envelope encryption

**Envelope encryption** is a practical pattern separating permissions between data-processing applications and key-management infrastructure.

### 8.1. Data encryption flow

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant K as KMS/HSM
    participant D as Data Store
    A->>A: Check identity, tenant, write permission
    A->>K: GenerateDataKey or Wrap per policy
    K-->>A: Ephemeral plaintext DEK + wrapped DEK
    A->>A: AES-GCM Encrypt with DEK, nonce, expected AAD
    A->>D: Store ciphertext/tag, nonce, wrapped DEK, key ID/version
    A->>A: Minimize plaintext DEK retention
    Note over A,K: KEK never needs to leave KMS/HSM
~~~

### 8.2. Data decryption flow

~~~mermaid
sequenceDiagram
    participant A as Java Application
    participant K as KMS/HSM
    participant D as Data Store
    A->>A: Authenticate principal and resource read permission
    A->>D: Fetch ciphertext/tag, nonce, wrapped DEK, version
    D-->>A: Encrypted package
    A->>K: Unwrap/Decrypt wrapped DEK per policy/context
    K-->>A: Ephemeral plaintext DEK if permitted
    A->>A: AES-GCM Decrypt with resource's expected AAD
    A->>A: Use plaintext only if tag is valid
    A->>A: Minimize plaintext DEK retention
~~~

Note: many KMS services return a **plaintext data key** to the application to encrypt payloads itself. In that model, the application must still protect the DEK against **RAM, logs, heap dumps, tracing, and crash reports**. KMS keeping a KEK non-exportable **does not mean plaintext DEKs never appear in the application**.

### 8.3. KMS encryption context

Some KMS platforms support an **encryption context** or **AAD** parameter to bind wrapped DEKs to tenant/purpose. Conceptual example:

~~~json
{
  "service": "billing",
  "environment": "production",
  "tenant": "tenant-A",
  "purpose": "invoice-data-key"
}
~~~

- This context is **typically non-secret** and may appear in audit logs; never put passwords, tokens, or sensitive data into it.
- On unwrap, the service must usually supply the matching context per API requirements.
- **KMS context on a wrapped DEK does not automatically replace AES-GCM AAD on application-encrypted data**.
- Tenant ID must come from an **authenticated and authorized context**, never trusting arbitrary caller-supplied values.
- Exact features, key types, and encryption context handling **depend on the KMS provider**; never assume identical APIs everywhere.

### 8.4. When to choose envelope encryption?

Suitable when:

- Data is stored long-term or records have independent lifecycles.
- KMS permissions must be scoped by service/tenant.
- You want to rotate **KEKs separately from DEKs**.
- Backups/restores and auditing of unwrap operations are needed.
- You want to limit key exposure scope using dedicated DEKs per object/dataset.

Do not embed **one hard-coded root secret** across every application to derive all DEKs when KMS can enforce cleaner security boundaries.

## 9. Java 17 example: proper use of DEK and signing key

The example below performs two distinct roles:

1. Use **AES-256-GCM** with a demo DEK to encrypt and decrypt an invoice bound to tenant/record AAD.
2. Use **Ed25519** with a demo private signing key to sign a message, and the matching public verification key to Verify.

**Limitations:** the program generates keys directly in the JVM for easy execution. In production, the DEK should come from a protected key workflow (typically **KMS/envelope encryption**) and the private signing key should be protected via **KMS/HSM/keystore** with narrow Sign permissions. The example does **not** create real IAM policies, authenticate users, or send audits to external services.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class UseKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;  // 96 bits
    private static final int TAG_BITS = 128;
    private static final int AAD_VERSION = 1;

    // Demo: record contains mutable byte[] arrays.
    // Production needs defensive copies and safe serialization.
    public record EncryptedRecord(
            int aadVersion,
            byte[] nonce,
            byte[] ciphertextAndTag) {}

    private static byte[] aad(String tenant, String invoice)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(AAD_VERSION);
            writeString(out, "billing/invoice-content");
            writeString(out, tenant);
            writeString(out, invoice);
        }
        return bytes.toByteArray();
    }

    private static void writeString(DataOutputStream out, String text)
            throws IOException {
        byte[] value = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(value.length);  // Length-prefix in bytes.
        out.write(value);
    }

    public static EncryptedRecord encrypt(
            SecretKey dek,
            byte[] plaintext,
            String authorizedTenant,
            String authorizedInvoice) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, nonce));

        // Must supply AAD before processing data.
        cipher.updateAAD(aad(authorizedTenant, authorizedInvoice));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(
            AAD_VERSION, nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey dek,
            EncryptedRecord stored,
            String authorizedTenant,
            String authorizedInvoice) throws Exception {

        if (stored.aadVersion() != AAD_VERSION ||
                stored.nonce().length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid metadata");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, stored.nonce()));

        // Do not read tenant solely from tamperable metadata.
        cipher.updateAAD(aad(authorizedTenant, authorizedInvoice));

        // Returns plaintext ONLY IF authentication tag is valid.
        return cipher.doFinal(stored.ciphertextAndTag());
    }

    public static byte[] sign(
            java.security.PrivateKey signingKey,
            byte[] exactMessage) throws Exception {
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(signingKey);
        signer.update(exactMessage);
        return signer.sign();
    }

    public static boolean verify(
            java.security.PublicKey trustedVerificationKey,
            byte[] exactMessage,
            byte[] signatureBytes) throws Exception {
        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(trustedVerificationKey);
        verifier.update(exactMessage);
        return verifier.verify(signatureBytes);
    }

    public static void main(String[] args) throws Exception {
        // Demo only. Production: DEK protected via KMS.
        KeyGenerator aes = KeyGenerator.getInstance("AES");
        aes.init(256);
        SecretKey dek = aes.generateKey();

        byte[] invoice = "invoice=154;amount=250000"
            .getBytes(StandardCharsets.UTF_8);

        EncryptedRecord stored = encrypt(
            dek, invoice, "tenant-A", "invoice-154");

        byte[] restored = decrypt(
            dek, stored, "tenant-A", "invoice-154");

        System.out.println("Authorized context decrypts: " +
            Arrays.equals(invoice, restored));

        try {
            decrypt(dek, stored, "tenant-B", "invoice-154");
            throw new AssertionError("Expected AEAD tag failure");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong tenant rejected: true");
        }

        // Separate Ed25519 pair; do not use DEK as signing key.
        KeyPairGenerator ed25519 =
            KeyPairGenerator.getInstance("Ed25519");
        KeyPair publisher = ed25519.generateKeyPair();

        byte[] manifest = "release=billing-v1;sha256=example"
            .getBytes(StandardCharsets.UTF_8);

        byte[] signature = sign(publisher.getPrivate(), manifest);
        System.out.println("Valid signature: " +
            verify(publisher.getPublic(), manifest, signature));

        byte[] altered = "release=billing-v2;sha256=example"
            .getBytes(StandardCharsets.UTF_8);
        System.out.println("Modified manifest verifies: " +
            verify(publisher.getPublic(), altered, signature));
    }
}
~~~

Expected output:

~~~text
Authorized context decrypts: true
Wrong tenant rejected: true
Valid signature: true
Modified manifest verifies: false
~~~

### 9.1. Principles demonstrated in the code

1. **Key role separation:** DEK only runs AES-GCM; Ed25519 private/public keys run Sign/Verify separately.
2. **Sufficient AES key strength:** demo generates with KeyGenerator + proper provider source rather than raw passwords.
3. **Nonce:** 12 fresh bytes per encryption in the example. Random nonces **do not guarantee absolute uniqueness**; production needs volume bounds and a non-repeating strategy under the same DEK.
4. **AAD:** encoded with fixed order and length-prefix to prevent tenant/record ambiguity.
5. **Never trust record metadata for authorization:** tenant/invoice inputs must come from **verified business-layer permissions**.
6. **Tag check:** AES-GCM `doFinal` validates authentication; never use plaintext on decryption failure.
7. **Signature API:** JCA `Signature` checks exact message bytes under Ed25519, without assembling custom hash/signature wrappers.
8. **Public key trust:** example uses the demo pair's public key; production must load verification keys from an **authenticated source** (PKI/trust store/JWKS policy).
9. **Cipher instances:** created per operation; never share Cipher objects unsafely across threads/requests.
10. **No raw key printing:** output prints booleans only to confirm behavior.

### 9.2. What the demo does NOT cover

- No **KMS GenerateDataKey**, wrapped DEKs, KMS encryption context, or key ID/version selection.
- No **principal authentication**, IAM, RBAC/ABAC, or real invoice permission checks.
- No quotas/rate limits, idempotency, rollback protection, or cryptoperiod lifecycle.
- No KMS/HSM operation auditing or key policy management.
- No durable storage format or immutable record API.
- Does not simulate TLS or peer authentication; transport security requires TLS separately.
- Does not guarantee **complete secret erasure in the JVM**: SecretKey/providers may retain copies in inaccessible memory.

**The code illustrates proper primitive usage, not a complete production key management service.** Do not deploy verbatim without designing permissions, nonce management, storage, and key lifecycle.

## 10. Managing keys while actively in use

### 10.1. Cryptoperiod and key state

A key typically has a **cryptoperiod**: the timeframe during which it may be used for specific tasks. Distinguish:

- **Protecting new data:** new Encrypt, Sign, GenerateMac, or Wrap.
- **Processing old data:** old Decrypt, Verify, or Unwrap while policy still allows.
- **Disabled/revoked:** prohibited within the blocked scope.
- **Pending destruction or destroyed:** dependent data may lose recovery paths.

Some designs offer **decrypt-only** or **verify-only** states for old keys post-rotation; some KMS services only offer broader Enabled/Disabled states. Never assume every provider enforces identical state-based permissions.

Example conceptual policy table:

| Application state | New Encrypt/Sign | Old Decrypt/Verify | Notes |
| --- | --- | --- | --- |
| **ACTIVE** | Yes, per permissions | Yes, per permissions | Within permitted cryptoperiod |
| **LEGACY_READ_ONLY** | No | Limited if policy permits | Used during transition and old-data recovery |
| **SUSPENDED** | No | Per incident decision, usually no | Pending investigation or restoration |
| **REVOKED** | No | No for revoked use case | Assess data/dependencies |
| **DESTROYED** | No | No | Old data may lose accessibility |

These are **system policy-layer states**, not mandatory state names across all KMS/HSMs.

### 10.2. Rotation does not automatically migrate all ciphertexts to the new key

When rotating KEKs/DEKs:

~~~text
Before rotation:
  plaintext --DEK-v1--> ciphertext-v1
  DEK-v1 --KEK-v1--> wrappedDEK-v1

After one form of rewrap:
  ciphertext-v1 remains unchanged
  same DEK-v1 --KEK-v2--> wrappedDEK-v2

After re-encrypt:
  plaintext --DEK-v2 + fresh nonce--> ciphertext-v2
  DEK-v2 --permitted KEK--> wrappedDEK-v2
~~~

- **Rewrapping DEK** changes the wrapping layer without necessarily altering data ciphertexts.
- **Re-encrypting** with a new DEK requires reading old data, generating new ciphertexts/tags/nonces, and updating metadata.
- **Rotating KEK** does not replace TLS session keys.
- **Rotating signing keys** does not automatically invalidate all historical signatures; time-based Verify policies and trust evidence must be defined.
- If the **old key was compromised**, rewrapping the same DEK may be **insufficient**, since the attacker may already hold the DEK or old wrapped copies.

### 10.3. Deleting keys can cause data loss

Before disabling/destroying a KEK, DEK, or root:

1. Inventory which ciphertexts and backups still depend on the key.
2. Verify key versions, wrapped DEKs, and metadata are complete.
3. Test decryption/restores under controlled conditions.
4. Complete migration/re-encryption/rewrap per plan.
5. Check retention, legal requirements, and published data.
6. Apply approval workflow, waiting period, and auditing.

Never destroy an old KEK merely because **all newly written records** use the new KEK; backups and old records may still require the old KEK.

### 10.4. Key caching: performance vs. blast radius

Reading/unwrapping DEKs through KMS can add latency, so many systems cache **plaintext DEKs** in memory. However, caching extends secret lifetime and increases how much data can be exposed if a process is compromised.

Evaluate:

- TTL and max Encrypt/Decrypt count per DEK.
- Cache scoping by tenant, data classification, service, and process.
- How caches are flushed upon key revocation/disablement or incident detection.
- Preventing export via dumps/traces/metrics.
- Managing nonces when multiple workers share a DEK.
- Permission limits, quotas, and tracking cache hits/misses **without logging raw DEKs**.

**Long-lived caching to cut KMS cost is not purely a performance decision**; it changes the threat model and key usage lifecycle.

## 11. Key authorization: IAM, RBAC/ABAC, and separation of duties

### 11.1. Example permission matrix

| Principal/role | Encrypt/GenerateDataKey | Decrypt/Unwrap | Sign | Verify | Policy admin |
| --- | --- | --- | --- | --- | --- |
| **billing-writer** | Permitted DEK/tenant only | No by default | No | May Verify public key if needed | No |
| **billing-reader** | No by default | Authorized records only | No | May | No |
| **release-signer** | No | No | Release signing key only, post-approval | May | No |
| **release-verifier** | No | No | No | Trusted public key | No |
| **key-admin** | No by default | No by default | No by default | No by default | Per approval workflow |
| **security-auditor** | No | No | No | Metadata/Verify only if needed | Read-only audit |

This matrix is a design pattern. IAM action names vary across KMS/HSM APIs. **Never use imaginary action names as production policies**; map to the provider's real permissions.

### 11.2. Two authorization layers cannot substitute for each other

**KMS/HSM layer:** which workload may call which operation on which key ID.

**Business layer:** whether that principal may read/encrypt/sign a specific tenant's or record's content.

A workload may hold KMS permission to Decrypt a valid KEK, yet the application must still refuse reading another tenant's invoice. KMS does not always know every invoice ownership rule in the database.

### 11.3. Key usage must bind to purpose

For example, a signing key permitted to sign **release manifests** must not be reused to sign **access tokens** merely because both use Ed25519. If KMS/HSM APIs cannot express every purpose natively, the system must enforce controls via:

- Independent keys for each critical purpose.
- Least-privilege workload identities.
- Wrapper signing APIs checking schema, namespace, issuer, and approvals.
- Audit policies and misuse detection.
- Never sharing Sign permissions simply because a key is labeled "production."

### 11.4. Multi-tenant scoping

Designs may use dedicated keys per tenant, a shared KEK with per-tenant DEKs, or tenant-separated derived keys. Options yield different exposure scopes:

- **Key per tenant:** clearer material boundaries, higher management overhead.
- **DEK per record/object:** bounds data affected if one DEK leaks.
- **Shared KEK across many DEKs:** convenient, yet unwrap permissions require tight scoping.
- **Derived keys from a shared root:** fewer stored keys, yet root exposure affects multiple tenants.

No single choice fits every system. Evaluate **blast radius, performance, permission policies, auditing, rotation, and recoverability**.

## 12. Dangerous mistakes during the Use key phase

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| **Using raw password as AES key** | Predictable key, offline brute force | Password-based KDF or random DEK |
| **Using one key for multiple purposes** | Scope confusion and larger blast radius | Key separation, domain separation |
| **Reusing nonce under the same AES-GCM key** | Can break confidentiality/integrity | Nonce strategy and per-key usage limits |
| **Skipping tag check when Decrypt fails** | Accepts untrusted plaintext | AEAD and fail-closed |
| **Building AAD only from tamperable record fields** | Fails to stop moving ciphertexts to wrong context | Expected AAD from authorized principal/resource |
| **Trusting client-specified key ID** | Selects wrong tenant/environment key | Allowlist and map keys by identity/purpose |
| **Assuming valid Sign means valid content** | Signing service signs unauthorized content | Check approval/schema/authorization before Sign |
| **Trusting any public verification key** | Attacker self-signs and supplies Verify key | PKI/JWKS/trust store bound to right issuer |
| **Lacking anti-replay** | Reprocesses valid messages/transactions | Timestamp/event ID/idempotency/sequence |
| **Granting GenerateMac and VerifyMac broadly together** | Verify workload with raw key can forge MACs | HSM permission split, key scope, protective APIs |
| **KMS Decrypt across all tenants** | Compromising one account reads massive data | IAM least privilege + business authorization |
| **Caching plaintext DEKs indefinitely** | Expands blast radius and secret retention | TTLs, usage caps, cache flushing, auditing |
| **Logging raw keys/PRKs/DEKs/secrets** | Secrets copied into logs and backups | Redaction, secure observability |
| **Using deactivated key for new Encrypt** | Violates cryptoperiod/policy | Key state checks and version-based key selection |
| **Destroying old key before migration** | Loses ability to open data and backups | Inventory, dependency checks, restore rehearsals |
| **Relying on TLS in place of business authorization** | Authenticated connection accesses wrong tenant | Application-layer IAM/authorization |
| **Rolling custom key exchange** | MITM, downgrade, role and nonce bugs | Analyzed TLS 1.3 / AKE protocols |

### 12.1. "Crypto succeeded" does not mean business succeeded

AES-GCM can successfully decrypt an entirely valid invoice belonging to **tenant A**. If the request came from a **tenant B** user, cryptographic decryption could still yield valid plaintext **under the same DEK and matching AAD**. Rejecting it is the responsibility of **authorization policy**.

Similarly, an Ed25519 signature may Verify cleanly yet instruct **re-paying an already-processed transaction**. Anti-replay/idempotency checks are mandatory.

### 12.2. Verification failures must not leak data

When receiving **AEADBadTagException**, nonexistent key ID, invalid signature, or KMS AccessDenied:

- Never retry by **dropping tag/AAD** or trying out-of-policy keys to "rescue" the request.
- Never include secrets, partial plaintext, or sensitive request content in error responses.
- Never return details letting unauthorized callers distinguish another tenant's data.
- Log standardized errors, correlation/request IDs, and appropriate audit info.
- If error rates spike anomalously, investigate **migrations/schemas/configs** and attack indicators.

Not every tag failure is an attack; it can stem from AAD serialization changes, wrong key versions, data corruption, or mismatched nonces. Yet **every tag failure must fail closed** on plaintext.

## 13. Auditing and observability during key usage

### 13.1. What to record in audit logs?

| Information | Can be logged? | Notes |
| --- | --- | --- |
| **Timestamp, request/correlation ID** | Yes | Supports event investigation |
| **Principal/workload identity** | Yes | Per data-protection policy |
| **Key ID/version** | Usually yes | Not raw key material |
| **Action** (Encrypt, Decrypt, Sign, Unwrap...) | Yes | With outcome/cause |
| **Algorithm, policy version, environment** | Yes | Based on sensitivity |
| **Tenant/resource ID** | Conditional | May be sensitive; apply masking/minimization |
| **KMS encryption context** | Only when policy-safe | Some contexts appear in cloud audit logs |
| **Plaintext/DEK/KEK/private key/secret/pepper** | **No** | Logging secrets breaks protection boundaries |
| **Access token/password/full sensitive signed payload** | **No** | Avoid exposing personal data and credentials |

Auditing must protect **read access, edit/delete access, integrity, retention, and searchability**. If an attacker can use a key and then edit/delete logs under the same account, the system struggles to prove what happened.

### 13.2. Metrics worth tracking

- Counts of **Decrypt/Unwrap** by principal, key ID, tenant, and time.
- Rising **AccessDenied** or authentication tag failure rates.
- Anomalous **Sign/GenerateMac** counts by workload/purpose.
- Encrypted volume under a DEK approaching cryptoperiod/nonce policy limits.
- Requests targeting nonexistent key IDs, wrong key states, or wrong environments.
- Edits to IAM grants, key policies, Enabled/Disabled states, rotation schedules, and key deletions.
- Systems still using old versions outside permitted migration windows.
- Backup/restore test results for encrypted data.

**Metrics do not replace authorization**. Detecting abuse post-facto is a secondary layer; proper permission checks remain mandatory before every operation.

### 13.3. Key usage can cause side-channels or leaks via side operations

Cryptographic systems should use vetted providers/libraries instead of hand-writing secret comparison loops that leak timing. When comparing MACs, prefer APIs like **`MessageDigest.isEqual`** on length-validated byte arrays, or standardized verification functions.

Never return overly verbose error messages leaking which key version is active, which tenant owns a ciphertext, or whether a user identifier exists. Also prevent callers from probing large numbers of key IDs outside their authorized scope for **key enumeration**.

## 14. Key management during incidents

A Use key incident does not necessarily stem from **key material exposure**. It may be **key-usage permission exposure**, an IAM misconfiguration, or an improperly authorizing business API path.

### 14.1. Classifying incidents to choose actions

| Incident | Primary risk | Actions to consider |
| --- | --- | --- |
| **Plaintext DEK exposed** | Ciphertexts under the DEK can be decrypted | Revoke permissions, replace DEK, and re-encrypt related data |
| **KEK exposed** | Wrapped DEKs can be opened | Investigate wrapped DEKs, replace KEK, assess whether DEKs must be replaced |
| **KMS Decrypt grant abused** | Attacker can fetch DEKs/decrypt plaintext via API | Revoke principal/grant, audit usage, assess already-read data |
| **Signing private key exposed** | Attacker can forge signatures | Revoke/rotate signing key, update verifiers/trust |
| **Signing workload hijacked, key non-exportable** | Forged signatures can still be generated via HSM | Disable Sign permission, investigate signed artifacts/messages |
| **HMAC key exposed** | Forged MACs can be created | Rotate, analyze replay and already-accepted messages |
| **ECDH/session secret exposed** | Session traffic affected | Terminate sessions, rekey, and assess scope |
| **Derivation root/IKM exposed** | Many derived keys can be recomputed | Identify all child keys, replace root, and migrate |
| **AES-GCM nonce reused** | Data confidentiality/integrity can be lost | Stop Encrypt under affected key, investigate, and replace key |
| **Key destroyed prematurely** | Loss of data recovery capability | Recovery workflow if valid copies/backups remain; post-incident review |

### 14.2. Minimum response workflow

1. **Stop the risky behavior:** disable principal/grants, halt faulty encryption tasks, or close affected endpoints.
2. **Identify the key type:** DEK, KEK, signing key, HMAC, static agreement, session, or root.
3. **Determine scope:** which tenants, records, sessions, backups, wrapped DEKs, and workloads are affected.
4. **Collect audits** on key use, policy edits, and related requests; protect evidence.
5. **Revoke or restrict permissions** when possible, without relying solely on key deletion.
6. **Generate new keys/credentials**, update trust and key selection.
7. **Rewrap/re-encrypt/re-sign** as needed based on lost secrecy and business requirements.
8. **Test recovery** and monitor data/callers using old versions.
9. **Root cause analysis**: code, IAM, KMS grants, nonce strategy, logging, key caches, or human processes.

**Never claim rotation restores secrecy to old data**. If an attacker already copied plaintext or the old DEK and ciphertexts, a new wrapping layer does not erase their copies.

### 14.3. When KMS/HSM does not export keys

A **non-exportable** KEK or private signing key can still be **abused via API** if callers hold improper operation permissions. Therefore incident reports should distinguish:

- **Key material compromise:** attacker holds secret bytes.
- **Key usage compromise:** attacker can call Encrypt/Decrypt/Sign/Unwrap/Derive.
- **Policy compromise:** attacker alters policies, grants, or trust anchors.
- **Data compromise:** attacker reads plaintext or manipulates data improperly, even without taking raw keys.

Each type requires a distinct response; checking only "was the raw key exported?" is insufficient.

## 15. Real-world scenario: PaymentService using DEK/KEK and signing keys

### 15.1. Requirements

A **PaymentService** serves multiple tenants, stores encrypted invoices, sends digitally signed webhooks, and communicates over HTTPS with partners. The system must:

- Keep invoice contents confidential.
- Prevent swapping invoices across tenants.
- Specify exactly which workloads hold read/write permissions.
- Protect private signing keys so partners can verify webhooks.
- Support rotation, backups, auditing, and incident response.
- Limit blast radius if one service account is compromised.

### 15.2. Layered design

~~~mermaid
flowchart TD
    C["Client over TLS 1.3"] --> API["PaymentService API"]
    API --> AUTH["Identity + tenant authorization"]
    AUTH --> WRITE["Invoice writer"]
    AUTH --> READ["Invoice reader"]
    WRITE -->|"GenerateDataKey / Wrap"| KMS["KMS/HSM: KEK and policy"]
    READ -->|"Unwrap per permission"| KMS
    WRITE --> ENC["AES-GCM with DEK, nonce, AAD"]
    ENC --> DB["Database: ciphertext + wrapped DEK + version"]
    DB --> READ
    READ --> DEC["AES-GCM Decrypt + tag check"]
    AUTH --> HOOK["Webhook publisher"]
    HOOK -->|"Sign per purpose"| SIGN["Private signing key in KMS/HSM"]
    SIGN --> OUT["Webhook + signature + key ID"]
    OUT --> VERIFY["Partner Verifies with authenticated public key"]
    KMS --> AUDIT["Audit key use and policy changes"]
    SIGN --> AUDIT
    AUTH --> AUDIT
~~~

### 15.3. Invoice write flow

1. Request is authenticated and **tenant A write permission** is checked.
2. Service picks the configured **key reference** by environment/purpose/tenant; never trusts arbitrary key IDs from requests.
3. KMS issues a random DEK and wrapped DEK per policy, or executes an equivalent mechanism.
4. Service creates an AES-GCM nonce following strategy and **AAD from tenant A + invoice ID**.
5. Service Encrypts and saves ciphertext/tag, nonce, wrapped DEK, version, and metadata.
6. Never cache raw DEKs longer than policy allows; never log DEKs or plaintexts.
7. Audit key usage outcomes and request without exposing secrets.

### 15.4. Invoice read flow

1. Authenticate reader and verify permissions on tenant A's **invoice ID**.
2. Fetch record and determine **key version** from controlled metadata.
3. Call KMS Unwrap/Decrypt for the wrapped DEK using a **read-authorized principal** and matching context.
4. AEAD Decrypt using **expected AAD from the authorized context**.
5. Use plaintext only when tag is valid; fail closed on failure.
6. Audit and minimize DEK lifetime.

### 15.5. Signed webhook flow

1. Service verifies the event is approved and payload matches standard format.
2. Uses a **private signing key** with right purpose, key ID/version, and narrow Sign permission.
3. Signs exact bytes per protocol and sends signature with key-identifying metadata.
4. Partner uses public key from a **trusted JWKS/trust store/certificate** to Verify.
5. Partner independently verifies **issuer, event ID, timestamp, replay, tenant, and business permissions**.

**Trade-off:** if one principal holds both permission to Unwrap every DEK and Sign every webhook, a single service flaw can compromise both data confidentiality and message authenticity. Separating principals/key usage reduces blast radius.

## 16. Safe Use key checklist

Before putting a key operation into production, verify:

1. **Role:** is this a DEK, KEK, MAC key, signing key, agreement key, root/derived key, or session key?
2. **Purpose:** is the key authorized for this algorithm, business flow, and environment?
3. **Principal:** is the caller authenticated with an appropriate workload/user identity?
4. **Business authorization:** does the caller have permission for the specific tenant/record/transaction?
5. **Key selection:** is key ID/version chosen from a trusted registry/config, never blindly from clients?
6. **State:** is the key Enabled/Active for the current operation type?
7. **Cryptoperiod:** are new ciphertexts/signatures being created with a key past its new-protection window?
8. **Least privilege:** are Encrypt/Decrypt, Sign/Verify, GenerateMac/VerifyMac, and Wrap/Unwrap permissions separated appropriately?
9. **Non-exportable:** must raw material leave, or can it execute via KMS/HSM APIs?
10. **DEK handling:** do plaintext DEKs have short lifetimes and stay out of logs/dumps?
11. **AEAD:** does AES-GCM/AEAD use proper mode, tag length, and fail-closed behavior?
12. **Nonce:** are nonces/IVs guaranteed non-repeating under the same key across multiple instances/restarts?
13. **AAD/context:** does it bind tenant, purpose, and record with deterministic byte encoding?
14. **Replay:** does the application check freshness, event ID, or sequence when required?
15. **Signature:** are signing keys used on approved payloads, and do verifiers fetch public keys from the right issuer's trust?
16. **KDF:** do derived keys have domain separation; are raw passwords handled by a password-based KDF when needed?
17. **Agreement:** are peer identity and transcript authenticated, without using raw shared secrets as AES keys?
18. **Wrapping:** do KEKs use proper wrap APIs, never ECB or integrity-free algorithms?
19. **Audit:** are key use, policy/grant edits, state, and errors logged without leaking secrets?
20. **Caching:** are there TTLs, per-key usage limits, and eviction mechanisms on revocation/incident?
21. **Rotation:** do old data records track key versions, with decrypt-only/verify-only policies and migration plans?
22. **Recovery:** do backups retain sufficient KEKs/DEKs/wrapped DEKs/contexts to restore; no premature key deletion?
23. **Incident:** are raw key leaks, API permission leaks, and data leaks distinguished?
24. **Testing:** tested wrong tenant/AAD, modified tags, wrong signers, wrong states, permission denials, nonce strategy, and key rotation?

## 17. Self-check questions

**Question 1.** Does a service granted KMS Encrypt permission automatically need KMS Decrypt permission?

**Answer:** Not by default. Permissions should follow business needs. A service only producing encrypted data may never need to read all data back; granting broad Decrypt widens damage when a workload is compromised.

**Question 2.** KMS keeps the KEK non-exportable, yet the application fetches plaintext DEKs and logs them to an observability system. Is that safe?

**Answer:** No. Keeping the KEK non-exportable in KMS does not protect DEKs already returned to the application. Anyone accessing the logs can grab DEKs and decrypt corresponding ciphertexts.

**Question 3.** Why must the same AES-GCM key never reuse nonces?

**Answer:** Nonce reuse under the same key can break both GCM confidentiality and integrity. A 256-bit key, full AAD, or a strong KMS cannot fix this flaw.

**Question 4.** If a record declares tenant A and the app constructs AAD from that field, does AAD guarantee preventing swapping the whole record to tenant B?

**Answer:** Not necessarily. An attacker could move ciphertext, tag, nonce, and metadata together. The decryptor must build/verify expected AAD from the **authorized tenant and resource**, not solely from a tamperable record field.

**Question 5.** An Ed25519 signature Verifies cleanly using a public key attached to the request. Is the issuer authenticated?

**Answer:** No. Public keys must bind to identity, purpose, and trust policy. An attacker can generate their own key pair and sign forged messages.

**Question 6.** An HSM holds a non-exportable signing private key. A workload with Sign permission is hijacked. Can forged messages be signed?

**Answer:** Yes. An attacker can abuse the Sign API even though the private key never leaves the HSM. IAM, purpose restrictions, business checks, and auditing are required.

**Question 7.** Can one HMAC key be reused for both AES-GCM and HMAC to save on key count?

**Answer:** You should not reuse identical key material across primitives. Separate keys by purpose or derive distinct keys with a KDF using domain separation per standard design.

**Question 8.** After KEK rotation, if wrapped DEKs were rewrapped, must data ciphertexts change?

**Answer:** No. Rewrapping changes the DEK protection layer while keeping DEKs and data ciphertexts intact. Re-encrypting needs a new DEK and generates new ciphertexts/tags/nonces.

**Question 9.** An old key has expired for new Encrypt. Can Decrypt permission for old records be retained?

**Answer:** Yes, if policy, key state, and cryptoperiod permit. Some architectures include a decrypt-only/read-only phase; avoid leaving broad rights indefinitely and destroy keys once dependencies finish.

**Question 10.** Is updating IAM policy without replacing the DEK enough if an attacker obtained the plaintext DEK?

**Answer:** No. Revoking API permissions blocks new operations yet cannot make the attacker forget the DEK. Assess exposed data/ciphertexts and consider generating a new DEK and re-encrypting.

**Question 11.** TLS 1.3 authenticated the connection between two services; can tenant authorization checks be skipped when decrypting data?

**Answer:** No. TLS protects the channel and authenticates peers per configuration; permission to read a tenant's invoices is a separate business authorization concern.

**Question 12.** Why not delete the old KEK immediately once all new records use the new KEK?

**Answer:** Old data and backups may still contain wrapped DEKs needing the old KEK to open. Inventory dependencies, migrate, and test restores before destruction.

**Question 13.** Why should tag errors or KMS AccessDenied be logged while withholding full details from clients?

**Answer:** Audits help investigate misconfigurations or attacks, whereas overly verbose responses can leak key structure, record state, or cross-tenant details. Return appropriate generic errors and log non-sensitive data.

**Question 14.** What is the value of distinguishing key material exposure from key-usage permission exposure?

**Answer:** An attacker needs no raw KEK/private key if they hold permission to invoke Decrypt/Unwrap/Sign/Derive. You must revoke permissions, inspect audits, and assess data/signatures created or accessed, alongside replacing keys when needed.

## Conclusion

**Use key is the stage where key management delivers value—and also where small errors can break the entire system.** A strong key is only secure when used with the **right algorithm, right purpose, right principal, right tenant/resource, right lifecycle state, and right cryptographic parameters**.

In Java systems, use **JCA/JCE** or **KMS/HSM** APIs matching the key role: **DEKs for AES-GCM, KEKs for wrap/unwrap, signing private keys for Sign, trusted public keys for Verify, HMAC keys for MACs, and KDF/key agreement per standard protocols**. Pair them with **IAM least privilege, AEAD nonce/AAD/tag, key ID/version, cryptoperiods, rotation, revocation, backup/restore, and auditing**.

**Key management does not stop at keeping keys secret: usage permissions, usage context, and how cryptographic outputs are handled decide whether data is genuinely protected.**
