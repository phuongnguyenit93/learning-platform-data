# HSM — Hardware Security Modules in Cryptographic Key Storage and Management

## 1. What Is an HSM?

An **HSM (Hardware Security Module)** is a **specialized hardware device or module designed to protect cryptographic keys and perform cryptographic operations inside a defined security boundary** (*cryptographic boundary*). Depending on product design and certification, an HSM can provide key generation, key material protection, export restrictions, session and role management, access control, digital signing, encryption, decryption, key wrapping, key derivation, and other cryptographic functions.

Rather than storing a private key in a configuration file and loading it into application memory to sign, a system can keep the private key inside the HSM and ask the device to **perform the signing operation**. The application receives the **signature**, while the **private key is designed never to leave the HSM boundary in plaintext** when policies and the product support non-exportable keys.

For example, an invoice-issuing service keeps its private signing key inside an HSM. The `invoice-signer` service accepts an approved document, sends a signing request to the HSM via an API, and receives the corresponding ECDSA/RSA-PSS signature. The HSM never needs to hand the raw private key to the Java process.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the HSM is a core building block of **key generation, provisioning, storage, usage, rotation, revocation, and destruction**, closely tied to symmetric/asymmetric cryptography, digital signatures, KMS, envelope encryption, authorization, and auditing.

> **Principle:** **An HSM protects key material and operation execution within its boundary; it does not automatically understand business rules or protect key copies that have already escaped its boundary.** A *non-exportable* key can still be **abused via authorized APIs**, and a secure HSM does not automatically make surrounding applications secure.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain an HSM's security boundary and properties without confusing an HSM with a keystore or KMS.
2. Distinguish **keys generated/stored inside an HSM**, **key handles**, **public keys**, **wrapped keys**, and raw key material.
3. Understand HSM roles, key attributes, PKCS#11/JCA, export/import rules, and key usages.
4. Design **DEK/KEK** envelope encryption combining KMS/HSM.
5. Organize key lifecycles, key ceremonies, dual control, backup/DR, rotation, and secure destruction.
6. Analyze security limits: **signing oracles, decrypt oracles, IAM, plaintext caching, certificates, and historical data**.
7. Recognize how Java 11+ accesses an HSM via a **PKCS#11 provider** and the prerequisites for production deployment.

## 2. Where Does an HSM Fit in the Architecture?

An HSM is one **component of a key management system**, not a complete business system on its own.

~~~mermaid
flowchart TD
    Client[Client / API caller] --> App[Java application]
    App --> Business[Business authorization: purpose, data scope]
    Business --> Policy[Control plane: key state, IAM, approval]
    Policy --> Api[KMS API / PKCS#11 / HSM client]
    Api --> HSM[HSM: cryptographic boundary]
    HSM --> Operation[Sign / Unwrap / GenerateKey / MAC]
    Operation --> Api
    Api --> App
    Policy --> Audit[Audit and monitoring]
    Api --> Audit
    App --> Data[(Ciphertext, metadata, public cert)]
~~~

A legitimate request traverses **multiple layers**:

- **Application:** verifies caller identity and business preconditions.
- **IAM/control plane:** verifies the principal is permitted to use the **exact key and operation**.
- **HSM/KMS:** enforces the restrictions supported by the device and API.
- **Data/metadata:** attaches key ID, version, algorithm, purpose, and verification/decryption metadata.
- **Audit:** records who did what, on which key, and with what outcome.

### An HSM Does Not Necessarily Store User Data

In a common design, the HSM **holds KEKs or private keys**, while databases store **ciphertexts and wrapped DEKs**. You do not need to send an entire database through the HSM to encrypt every record. Data can be processed using **temporary DEKs in the application** or provider-approved mechanisms, depending on the threat model and architecture.

Keeping most data outside the HSM avoids device capacity and throughput bottlenecks, yet places greater responsibility on **protecting DEKs, nonces, caches, and data access policies**.

## 3. What Is a *Cryptographic Boundary*?

A **cryptographic boundary** defines which components fall within the protected/evaluated perimeter of a cryptographic module—hardware, firmware, software, and interfaces as specified in product documentation and validation records. You cannot infer the boundary solely from the marketing label "Hardware Security Module."

Inside an HSM, depending on the product, there may be:

- Specialized cryptographic processors/firmware.
- Entropy sources and DRBGs designed for key generation.
- Controlled memory/storage for key material.
- Mechanisms to authenticate operators, roles, and sessions.
- Physical tamper detection or resistance hardware per assurance level.
- Network/PCIe/USB interfaces or host control protocols.

Outside the boundary may lie the **Java process, PKCS#11 library, application server, network, API gateway, administrators, and logging systems**. Those components **are not automatically protected by the HSM's hardware features**.

### 3.1. Tamper Evidence, Resistance, and Response

| Property | Meaning | Limitation |
| --- | --- | --- |
| **Tamper evidence** | Can reveal signs of physical interference | Does not inherently prevent successful tampering |
| **Tamper resistance** | Increases difficulty of physically extracting key material | Does not guarantee "unattackable" hardware |
| **Tamper detection** | Detects enclosure opening, sensor triggers, abnormal environmental conditions | Sensor coverage depends on design |
| **Tamper response** | May lock the device, zeroize sensitive memory, or act per policy | Behavior varies across HSMs; may impact availability |
| **Secure key storage** | Restricts access and key material lifecycle | Does not stop IAM bugs or API misuse |

Some HSMs **zeroize** sensitive material upon detecting tampering. However, **never assert that every HSM wipes every key under every physical disturbance**. Read the documentation regarding hardware, configuration, memory types, backups, and recovery behavior.

### 3.2. Do Not Treat an HSM as a Shield Against Every Attack

An HSM does not automatically prevent:

- A compromised application authorized to call `Sign` or `Decrypt`.
- Semantically wrong business payloads sent to the device in valid format.
- Plaintext DEK copies already returned via API.
- Nonce/AAD/tag bugs when the application runs AES-GCM.
- Missing peer authentication in ECDH.
- Issued JWTs/signatures still trusted by recipients.
- Broken authorization, missing tenant isolation, or compromised HSM management planes.
- Physical/side-channel risks outside the product's target or assurance level.

**An HSM's guarantees have explicit scope and assumptions**, never absolute security claims.

## 4. How Do HSM, KMS, TPM, TEE, and Keystores Differ?

| Technology | Nature | Typical Goal | Key Reminder |
| --- | --- | --- | --- |
| **HSM** | Specialized hardware module | Protect keys and run operations inside a defined boundary | Check product capabilities, certifications, IAM, and operations |
| **Managed KMS** | API-driven key management service, often HSM-backed per product | Create key resources, IAM, rotation, auditing, encryption APIs | Broader management APIs; customers need not operate HSMs directly |
| **Cloud HSM / dedicated HSM** | HSM provisioned as a cloud resource with dedicated governance | Direct control over partitions/PKCS#11/roles | Customer/provider responsibilities differ from managed KMS |
| **TPM** | Platform-bound security module | Measured boot, sealed keys, attestation, device identity | Does not automatically replace high-throughput server HSMs |
| **TEE / enclave** | Hardware/software isolated execution environment | Process code/data inside an isolated region | Assurance scope differs from HSM; lacks equivalent key-mgmt APIs by default |
| **Java KeyStore/PKCS#12** | Format or interface for storing/retrieving keys/certs | Manage private keys, truststores, applications | Decrypting file keys into the JVM lacks an equivalent hardware boundary |
| **Secret manager** | Service storing/distributing secrets | Credentials, API tokens, passwords, secret lifecycles | Not equivalent to hardware generating and using non-exportable keys |

### 4.1. Does "HSM-Backed KMS" Mean Full HSM Access?

Not necessarily. A managed KMS may use internal HSMs while exposing only predefined operations and policies. Customers may **lack** PKCS#11 access, direct partition administration, arbitrary algorithm choices, or low-level hardware HSM audits.

Conversely, a **dedicated cloud HSM** service can offer direct administrative control along with customer responsibility for **clustering, token roles, availability, backups, and policies**.

### 4.2. Is an Encrypted Keystore File Sufficient?

A password-protected PKCS#12 file works well for many applications, yet when opened, the private key enters **JVM/host memory**, posing a different threat model than a non-exportable HSM key. Never refer to a keystore file as an HSM.

Still, **an HSM is not mandatory for every key**: choose based on sensitivity, asset value, compliance requirements, operational model, and cost.

## 5. Classifying HSMs by Deployment Model

### 5.1. Network-Attached HSM

Applications communicate with the HSM over the network, typically through a client library or intermediary service.

**Advantages:** centralized administration, shared capacity across servers, easier clustering and unified key custody.

**Challenges:** network latency, connectivity, sessions, throughput, HA, TLS/mTLS, permission management, and network isolation.

### 5.2. PCIe / Directly Attached Appliances

The HSM is installed inside the host or closely attached to it.

**Advantages:** can reduce certain network dependencies, suited for specialized systems.

**Challenges:** server hardware lifecycles, hardware replacement, drivers, host privileges, and DR/backup procedures.

### 5.3. Cloud HSM and Managed KMS

Cloud HSMs provide physical devices inside provider data centers, though **shared-tenancy vs. dedicated-partition** architectures, privileges, and SLAs differ by service. Managed KMS simplifies lifecycle/HA while limiting direct hardware control.

### 5.4. Specialized Payment HSMs

**Payment HSMs** support domain-specific protocols and blocks such as PIN handling, card key management, or payment cryptography. Never assume a general-purpose PKCS#11 network HSM offers full payment functions, or vice versa.

**Choose an HSM by actual protocol and compliance requirements**, not merely the "HSM" label.

## 6. Standards and Assurance: What Is FIPS 140-3?

Some organizations require cryptographic modules validated under **FIPS 140-3**, a security standard for cryptographic modules. Within its scope, validation records and programs clarify **which exact module, version, configuration, and security level were validated**.

### Do Not Confuse Four Claims

1. **"Uses AES-256"**: strong algorithm, yet **does not prove** the HSM is validated.
2. **"Vendor says FIPS-compliant"**: marketing claims can differ from **official validation certificates**.
3. **"There is a certificate for the product line"**: may not cover the deployed **model, firmware, mode of operation, and environment**.
4. **"Uses a validated HSM"**: still **does not prove the whole application** satisfies other compliance requirements.

### What to Cross-Check

- Module name, vendor, hardware/firmware/software versions, and cryptographic boundary scope.
- Validation certificate, security policy, and applicable module assurance level.
- **Approved mode** and permitted algorithms/configurations in the operating environment.
- Key management roles, services, self-tests, entropy, and initialization conditions per documentation.
- Certificate status, firmware/version updates, and procedures for tamper or fault events.

**Never assume one default "FIPS level" across every HSM from a vendor.** Verify the exact version and record. Certification informs risk assessment; it does not replace system testing and threat modeling.

## 7. How Does an HSM Safeguard Keys?

Ideally, **secret key material** is generated or imported under controlled procedures and thereafter used only inside the boundary for permitted operations.

### Five Forms to Distinguish

| Form | Example | Can It Leave the Boundary? |
| --- | --- | --- |
| **Raw key material** | Private RSA/EC key bytes, AES KEK, HMAC secret | Only when policy and device permit; for non-exportable keys, no |
| **Key handle / object reference** | PKCS#11 object handle, provider key reference | Usually only a reference containing no secret; validity depends on API/session |
| **Public key / certificate** | RSA/EC public key, X.509 certificate | Usually distributable, though **trust provenance** must be verified |
| **Wrapped key** | DEK wrapped under a KEK | Can be stored/transmitted if scheme and key policy permit |
| **Ciphertext / MAC / signature** | Operation outputs | Returned per function, yet does not prove the request was business-approved |

### 7.1. Key Generation Inside the Boundary

One strong custody model is **generate-in-HSM**: the device generates key material and returns a key handle and public info. The private key never enters the application.

This mitigates risks from **compromised key-generation hosts**, while requiring trust in the RNG/DRBG, hardware, firmware, usage permissions, and import/export/backup workflows.

### 7.2. Importing Keys into an HSM

Sometimes an existing key must be imported. Verify:

- Where was the key originally generated, and with what entropy source?
- Did the raw key ever exist on hosts, logs, or backups?
- Which **encrypted, authenticated, and approved mechanism** protects the import path?
- After import, do copies remain outside the HSM?
- Are key-usage/export rules and responsibility for destroying old copies clear?

**Importing a weak or already-exposed key into an HSM does not make it secret or strong again.**

### 7.3. Export and Wrapping

Some HSMs permit **wrapped key export** or protected backups, depending on key type and policy. **Non-exportable** does not mean **impossible to back up/replicate**: many products provide dedicated backup/HA mechanisms under separate policies.

Conversely, never assume `C_Export` or similar operations exist in every API. In **PKCS#11**, extraction/wrapping depends on object attributes, mechanisms, and tokens; follow the API and vendor rules.

## 8. PKCS#11: Application Access Model for HSMs

**PKCS#11** is a standard programming interface for cryptographic tokens, HSMs, and compatible implementations. It structures interactions around **slots, tokens, sessions, objects, mechanisms, and operations**.

### Components

| Concept | Meaning | Example |
| --- | --- | --- |
| **Slot** | Interface/location where a token can appear | Slot 0 or vendor slot mapping |
| **Token** | Logical device/partition holding capabilities and objects | Signing key partition |
| **Session** | Communication and execution context with a token | Application login session |
| **Object** | Key/certificate/data object with attributes | Non-exportable private key |
| **Handle** | Temporary/API-scoped identifier for an object/session | Internal reference, not a raw secret |
| **Mechanism** | Operation/algorithm supported by the token | RSA-PSS, ECDSA, AES-KW per device |
| **Role/Login** | User/administrator identity and authentication state | User, Security Officer per token model |

### 8.1. Typical Key Attributes

Important PKCS#11 attributes:

| Attribute | Purpose |
| --- | --- |
| `CKA_CLASS` | Object class: secret/private/public key, certificate, etc. |
| `CKA_KEY_TYPE` | Key type, e.g., AES or RSA/EC per mechanism |
| `CKA_TOKEN` | Specifies token (persistent) object vs. session object |
| `CKA_PRIVATE` | Restricts object access based on login state |
| `CKA_SENSITIVE` | Prevents revealing sensitive attribute values via API |
| `CKA_EXTRACTABLE` | Controls whether key export or wrapping is allowed under rules |
| `CKA_NEVER_EXTRACTABLE` | Records that the object was never extractable within defined scope |
| `CKA_ALWAYS_SENSITIVE` | Records that the object was always sensitive within defined scope |
| `CKA_SIGN`, `CKA_VERIFY` | Permitted signature operations |
| `CKA_ENCRYPT`, `CKA_DECRYPT` | Permitted encryption/decryption operations |
| `CKA_WRAP`, `CKA_UNWRAP` | Permitted key-wrapping/unwrapping operations |
| `CKA_DERIVE` | Permits key derivation under supported mechanisms |
| `CKA_ID`, `CKA_LABEL` | Object identification/lookup metadata |

**Important:** `CKA_PRIVATE` **does not mean** "private key object" (that relates to `CKA_CLASS`) and is **not sufficient** to prove material cannot be exported. Combine attributes, roles, mechanisms, and token assurances.

### 8.2. Never Rely on `CKA_LABEL` as a Sole Secure Identifier

Labels may not be unique or may be mutable. **Object handles** may remain valid only for the current session. Inventory should tie to **provider resource IDs, key IDs/`CKA_ID`, versions, public key fingerprints, or managed identifiers**, with collision/ambiguity safeguards.

### 8.3. API Capabilities Vary

An HSM may support `CKM_RSA_PKCS_PSS` yet lack the exact hash, key size, or mechanism combination a Java app expects. A token may store AES keys without supporting AES-GCM over PKCS#11.

**Never infer algorithm support solely from PKCS#11 or JCA provider names.** Verify mechanism lists, key types, limits, and vendor documentation prior to deployment.

## 9. HSM and Java JCA/JCE: Two Interface Layers

In Java, familiar APIs like **`KeyStore`, `KeyPairGenerator`, `Signature`, `Cipher`, `Mac`, and `KeyAgreement`** operate through a **JCA/JCE provider**. Compatible providers map operations to PKCS#11 or vendor APIs.

~~~mermaid
flowchart TD
    App[Java business application] --> JCA[JCA/JCE: Signature, KeyStore, Cipher]
    JCA --> Provider[PKCS#11 or vendor provider]
    Provider --> Client[Native PKCS#11 library / driver]
    Client --> Token[HSM token/partition]
    Token --> Result[Signature, ciphertext, MAC, or key handle]
    Result --> App
~~~

### Provider Selection Is a Security Decision

If an app calls:

~~~java
Signature signer = Signature.getInstance("SHA256withRSA");
~~~

JCA picks a **provider by priority order**. That does not prove the signature was produced **inside the HSM**.

To control execution explicitly in an appropriate use case, specify:

~~~java
Signature signer = Signature.getInstance("SHA256withRSA", pkcs11Provider);
~~~

When the provider/token supports that mechanism, the private key is a **token key handle** and operations execute via the HSM provider. Still, **verify actual runtime execution** rather than assuming a key sits in the HSM merely because a provider name was passed.

### Avoid Byte-Level Key Material Unnecessarily

For non-exportable private keys, `PrivateKey.getEncoded()` may return `null` or be blocked by the provider. **A `null` return alone is not proof of hardware security.** Verify key origin, attributes, token, and policies using product tools.

## 10. Java 11+: Example Signing with a Private Key Stored in an HSM

The following example uses the **JDK's `SunPKCS11` provider (when packaged/configured)** to access a PKCS#11 token. It assumes **a test RSA private signing key and matching certificate already exist in the token**, provisioned for **testing**.

**Never run this example against production signing keys.** The code only illustrates connecting JCA to an HSM and signing a test string. Production requires **business approvals, IAM, auditing, key versioning, monitoring, and session management**.

### 10.1. Illustrative PKCS#11 Configuration File

~~~text
name = TrainingHsm
library = /opt/vendor/pkcs11/libpkcs11.so
slotListIndex = 0
~~~

Library path and slot are **placeholders**. Real configurations follow the HSM vendor's guide; on Windows, the native library path differs.

### 10.2. Java Code

~~~java
import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.security.cert.Certificate;
import java.util.Arrays;

public final class HsmPkcs11SigningDemo {

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: HsmPkcs11SigningDemo <pkcs11.cfg> <training-key-alias>");
        }

        String configPath = args[0];
        String alias = args[1];

        // Demo intentionally permits only training aliases to avoid unintended signing.
        if (!alias.startsWith("training-")) {
            throw new SecurityException("Training alias required");
        }

        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException(
                    "SunPKCS11 provider unavailable in this JDK runtime");
        }

        // Java 11+: create provider instance from token config file.
        Provider tokenProvider = base.configure(configPath);
        Security.addProvider(tokenProvider);

        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Interactive console required for test PIN");
        }

        char[] pin = console.readPassword("Training HSM PIN: ");
        if (pin == null || pin.length == 0) {
            throw new SecurityException("No PIN entered");
        }

        try {
            KeyStore tokenStore = KeyStore.getInstance(
                    "PKCS11", tokenProvider);
            tokenStore.load(null, pin);

            // Alias/key mapping, login, and access semantics depend on provider.
            Key key = tokenStore.getKey(alias, null);
            if (!(key instanceof PrivateKey)) {
                throw new IllegalStateException(
                        "Training private key not found");
            }

            Certificate certificate = tokenStore.getCertificate(alias);
            if (certificate == null) {
                throw new IllegalStateException(
                        "Training certificate not found");
            }

            // Assumes RSA key and SHA256withRSA support in the token.
            // Never use demo payloads with production signing keys.
            byte[] payload = (
                    "non-production-demo-payload-v1"
            ).getBytes(StandardCharsets.UTF_8);

            Signature signer = Signature.getInstance(
                    "SHA256withRSA", tokenProvider);
            signer.initSign((PrivateKey) key);
            signer.update(payload);
            byte[] signature = signer.sign();

            // Verify using public key from certificate (no private key needed).
            Signature verifier = Signature.getInstance("SHA256withRSA");
            verifier.initVerify(certificate.getPublicKey());
            verifier.update(payload);
            boolean valid = verifier.verify(signature);

            // Print only metadata/outcomes, NEVER PIN or key material.
            System.out.println("Token provider: "
                    + tokenProvider.getName());
            System.out.println("Test signature verified: " + valid);
            if (!valid) {
                throw new SecurityException("Signature verification failed");
            }

            // Signature is output; handle/store/reconcile per policy.
        } finally {
            Arrays.fill(pin, '\0');
        }
    }
}
~~~

### 10.3. Mandatory Assumptions

- The JDK includes the **`SunPKCS11`** module/provider, the native library functions properly, and slot/token config is accurate.
- The token was initialized by custodians per workflow, holding an RSA key and certificate **inside the token** (or an appropriate certificate lookup).
- `SHA256withRSA` is supported by the token/provider for the chosen key.
- Logging in via `KeyStore.load(null, pin)` and `getKey(alias, null)` matches the provider's mapping. **Other tokens/providers may require different login or alias handling.**
- Checking the `training-` prefix is not an independent security control; it is merely a **demo safeguard**. Never use aliases for authorization or as proof a key resides in an HSM.
- `Arrays.fill` shrinks PIN retention in the Java array yet **does not guarantee wiping every copy in the JVM/native layer**.

### 10.4. What This Snippet Does Not Do

The example **does not create or provision keys**, verify FIPS validation, key attributes, certificate chains, EKU/PKI, independent roles, auditing, or customer policies. Nor does it **prevent** other operators or workloads from bypassing controls.

Production requires at minimum:

1. **Trusted key IDs/versions** bound to explicit purposes.
2. **Approvals on payloads/digests** prior to signing; never turn the device into a signing oracle.
3. **IAM/network boundaries** restricting access to legitimate signing workloads.
4. **Evidence of non-exportability** from key attributes and provider records.
5. Proper management of **PINs/credentials/token logins**, never hardcoded or logged.
6. Retries/idempotency, session management, rate limits, timeouts, and HA.
7. Integrity-protected logs and responses for offline tokens, suspended keys, or expired certs.
8. Validation of public keys/trust chains and signature formats per real protocol.

## 11. Key Models and Key Usage Inside an HSM

HSMs commonly protect multiple key types. **Do not reuse the same key material across unrelated purposes** simply because the hardware supports multiple mechanisms.

| Key Type | Purpose | Possible Operations | Key Controls |
| --- | --- | --- | --- |
| **Symmetric KEK** | Wrap/unwrap DEKs | `Wrap`/`Unwrap` or equivalent APIs | Restrict export, permissions, and track dependencies |
| **Private signing key** | Digital signatures/PKI/releases | `Sign` | Non-exportable where appropriate, content approval |
| **Public key** | Verify signatures | `Verify` | Trust, key ID, certificate status |
| **HMAC key** | Message authentication | `Generate`/`Verify` MAC | Shared-secret scoping, protocol anti-replay |
| **RSA-OAEP key** | Key transport/wrapping per design | `Encrypt`/`Decrypt` | Padding, key usage, trust, cross-protocol safety |
| **EC agreement key** | Derive shared secrets via ECDH | `Derive` | Peer public-key authentication and KDF |
| **Root/CA signing key** | Sign certificates or trust artifacts | `Sign` per PKI | Key ceremony, dual control, strong auditing |
| **Recovery key** | Recover protected keys | `Unwrap`/`Restore` per policy | Independent approval, TTL, break-glass |

**Hardware AES support does not mean every AES key should permit `Encrypt` and `Wrap` simultaneously.** Permissions must bind to **purpose**, key attributes, and principal.

### Key Origin and Provenance

Know whether a key was **generated inside the HSM**, imported externally, or restored from backup. `non-exportable` **after import** does not prove the key was never exported prior to HSM import.

Record key origin in inventory and collect vendor-provided evidence/attestation where required; never claim a key is "HSM-generated" solely because it currently has an HSM handle.

## 12. HSM in Envelope Encryption: DEKs, KEKs, and Wrapped Keys

A practical pattern: applications encrypt records using **symmetric DEKs**, while an HSM or KMS protects the **KEK** wrapping those DEKs.

~~~mermaid
sequenceDiagram
    participant Service as Billing service
    participant HSM as KMS/HSM
    participant DB as Database
    Service->>HSM: Request DEK or material per policy
    HSM-->>Service: Temporary plaintext DEK + wrapped DEK if supported
    Service->>Service: AES-GCM Encrypt (fresh nonce, proper AAD)
    Service->>DB: Ciphertext + nonce + tag + wrapped DEK + key IDs
    Note over Service: Limit plaintext DEK in RAM and caches
    DB-->>Service: Encrypted data and key metadata
    Service->>HSM: Unwrap DEK with exact KEK version and permission
    HSM-->>Service: Plaintext DEK if API/protocol permits
    Service->>Service: AES-GCM Decrypt and verify tag
~~~

### 12.1. What the HSM Protects

- **The KEK** need not leave the HSM in plaintext.
- **`Unwrap` permissions** are restricted by key ID, principal, and policy.
- The HSM can generate key material and run operations where supported.
- KEK administration can enforce dual control and auditing.

### 12.2. What the HSM Does Not Automatically Protect

- **Plaintext DEKs** already returned to the application, including copies in memory, crash dumps, or caches.
- **AES-GCM nonces**: the application must ensure nonces never repeat under the same DEK.
- **AAD and authentication tags**: must bind record, tenant, and version accurately and be verified on decryption.
- **Data authorization**: KMS knows a principal can `Unwrap`, not necessarily whether the end user may read that invoice.
- **Ciphertext backups**: restores must resolve exact wrapped DEK/KEK versions.

### 12.3. When the HSM Sits Directly on the Data Path

Some architectures execute encryption inside the HSM itself so raw keys never reach the application. This can fit highly sensitive data/operations, though HSMs may face **data-volume, latency, throughput, mechanism, or cost constraints**.

There is no rule that "all AES-GCM must run inside an HSM"; place the HSM according to **key boundaries, performance, and threat model**.

## 13. Digital Signing with an HSM: Protecting Private Keys and Preventing Signing Oracles

### 13.1. Signing Keys in HSMs

HSMs are a common choice for protecting private keys used to:

- Issue invoices and high-value documents.
- Sign software, firmware, containers/manifests, or releases.
- Sign CA/PKI certificates.
- Sign timestamp tokens or long-term evidence records.
- Sign high-assurance transactions or authentication assertions.

The private key can be marked **non-exportable**, while the public key/certificate is distributed over trusted channels.

### 13.2. What Is a Signing Oracle?

If a service is permitted to call `Sign` on a key without checking **what content is allowed to be signed**, an attacker can submit unauthorized digests or payloads and receive valid signatures. The HSM executed the cryptography faithfully, yet **business policy failed**.

~~~mermaid
flowchart TD
    Request[Signing request] --> Identity[Identity + permission]
    Identity --> Context[Purpose, tenant, payload type, business approval]
    Context -->|Failed| Deny[Deny and audit]
    Context -->|Passed| Version[Check key version/state/cryptoperiod]
    Version -->|Valid| HSM[HSM Sign]
    Version -->|Invalid| Deny
    HSM --> Signature[Signature + key ID/cert metadata]
    Signature --> Audit[Audit and downstream verification]
    Deny --> Audit
~~~

For high-risk code signing, approvals should bind the **exact artifact digest/manifest** and require two independent approvers. For invoice signing, permission should apply only once **the invoice is finalized and approved**.

### 13.3. Certificates and Historical Signatures

Storing a private key in an HSM **does not replace PKI mechanisms**. Check chains, certificate usage, `NotBefore`/`NotAfter`, CRL/OCSP, and recipient policies.

When rotating a private signing key, systems usually must **distribute the new public key/certificate before signing new outputs**. Historical signatures may still require public keys, certificates, and timestamps/LTV evidence. Deleting a private key does not erase previously created signatures; key compromise also demands evaluating historical signatures, not merely running `Verify`.

## 14. HSM with HMAC, ECDH, TLS, and KDFs

### 14.1. HMAC Keys

HSMs can protect HMAC keys and perform `GenerateMac`/`VerifyMac` if supported. **HMAC uses the same secret** to create and verify tags, unlike asymmetric signatures. If a partner must hold the HMAC secret, the sender's HSM cannot protect the partner's copy of that secret.

Policies must cover key versioning, authentication protocols, replay protection, message lifetimes, and rotation workflows.

### 14.2. Static Agreement Keys / ECDH

A private ECDH key can live in an HSM to reduce extraction risk. However, **raw ECDH does not authenticate peers**. Applications must still verify peer public keys and apply a **standard KDF**, binding identities/transcripts per protocol.

Some HSMs support `DeriveKey` and retain **derived key handles** on the token; others differ in capabilities and semantics. Never assume shared secrets can be exported or are always kept inside the boundary.

### 14.3. Ephemeral ECDHE/TLS

A TLS stack normally manages ephemeral ECDHE keys during handshakes. Using an HSM to hold a **long-term authentication private key** does not mean all traffic keys or ECDHE private keys reside inside the HSM.

**Forward secrecy** depends on the protocol, protection/destruction of ephemeral secrets, and authentication conditions—it does not appear automatically simply because an HSM is used.

### 14.4. HKDF and Password-Derived Keys

HSMs may support key-derivation mechanisms, yet **not every HSM supports HKDF or Argon2** under identical APIs. A non-exportable master key can derive subkeys **if supported by device and policy**.

For user passwords, never use a plain hash as a KEK. Use an approved password-based KDF with salt, cost parameters, and threat model; an HSM can protect a recovery root/pepper or KEK per design, yet cannot replace password verification and brute-force defenses.

## 15. Key Lifecycle Inside an HSM

HSMs must integrate into a **lifecycle control plane**. States such as **Pre-activation, Active, Suspended, Deactivated, Compromised, and Destroyed** form a **logical governance model**; specific token/object states and APIs need not share identical names.

~~~mermaid
stateDiagram-v2
    [*] --> PreActivation: Generate/import per policy
    PreActivation --> Active: Approval + key usage/IAM readiness
    PreActivation --> Destroyed: Destroy prior to use
    Active --> Suspended: Isolate or risk change
    Suspended --> Active: Review and approve resume
    Suspended --> Compromised: Concluded unsafe
    Active --> Deactivated: Stop new-use, move to key v2
    Active --> Compromised: Compromise detected
    Deactivated --> Destroyed: Dependencies and retention cleared
    Compromised --> Destroyed: Incident response and destruction
    Destroyed --> [*]
~~~

### 15.1. Generation and Pre-Activation

Create the key object and assign attributes, owner, purpose, key ID/version, and policy. **Never grant production usage** until verifying:

- Generation/import origin.
- Algorithm, key length/curve, and usage.
- Non-exportability where required.
- IAM/grants/roles and absence of self-escalation paths.
- Public key/certificate distribution readiness.
- Backup/DR and rollback procedures.
- Negative tests proving non-active keys are **genuinely blocked**.

### 15.2. Active

During Active state, operation permissions must match the exact workload and purpose. The HSM executes operations, while the application remains responsible for data semantics, key versions, and external authorization.

### 15.3. Suspended / Disabled

Upon signs of abuse, keys or principals can be blocked via HSM/KMS/IAM. However:

- `Disabled` at the provider may also block **`Decrypt`/`Unwrap`** for historical data.
- Cached plaintext DEKs, session keys, or issued tokens/signatures **do not vanish automatically**.
- Key objects/sessions have product-specific closure and revocation semantics; check product APIs.
- Run negative tests and monitor availability impacts.

### 15.4. Deactivated

The old key stops being used to **create new ciphertexts/signatures**, yet may remain needed for **legacy decrypt/unwrap** or retaining public verification material. Do not confuse this state with immediate material deletion.

### 15.5. Compromised and Destroyed

If a private/secret key is confirmed exposed, **do not simply re-enable it** after patching a bug. Replace key material, evaluate historical data/signatures, and revoke trust/permissions accordingly.

**Destroyed** requires verifying material was destroyed within the **provider's confirmed scope and mechanisms**, alongside backups, replicas, archives, and retention obligations. Deleting a label or alias is not proof of key-material destruction.

## 16. Key Owners, Key Custodians, Dual Control, and HSM Roles

HSMs typically define distinct administrative roles. However, **device roles** and **enterprise governance roles** do not always share identical names or duties.

| Role | Responsibilities | Should Not Have by Default |
| --- | --- | --- |
| **Key owner** | Approve purpose, cryptoperiod, rotation, recovery, destruction, and risk | Raw private keys or blanket HSM privileges |
| **Key custodian** | Generate/store/maintain keys, apply policies, run backups/rotations | `Sign`/`Decrypt` permissions outside duties |
| **HSM Security Officer / admin** | Manage tokens, roles, device configurations | Permission to self-grant key usage without approval |
| **Key user / workload** | Invoke permitted operations on designated keys | Permission to alter policies, backup/export, or destroy keys |
| **Security reviewer** | Independently verify algorithms/IAM/export/incidents | Permission to read secrets to review |
| **Auditor** | Reconcile approvals, key metadata, HSM events | Permission to alter audits or execute crypto operations |
| **Incident responder** | Isolate quickly and preserve evidence | Arbitrary authority to resume compromised keys |

### 16.1. Dual Control and Key Ceremonies

Critical actions such as **root signing key generation, master key recovery, material import/export, or destroying sensitive keys** may require **two independent people**, or an M-of-N quorum per policy.

Distinguish:

- **Dual control:** multiple individuals jointly authorize/participate in an operation.
- **Split knowledge:** no single person holds enough information to reconstruct the secret alone.
- **M-of-N threshold:** requires a threshold number of shares/principals per a designed scheme.
- **Key ceremony:** scripted set of actions with witnesses and recorded evidence.

Never assume every HSM natively provides 2-of-2 or 3-of-5 schemes. Verify **native support, key attributes, and operational procedures**; never split a secret string in half and call it secure secret sharing.

### 16.2. Preventing Self-Escalation

An admin may lack direct `Decrypt` permission yet hold rights to **edit key policies/grants to give themselves `Decrypt`**. When evaluating separation of duties, examine **indirect privileges** and accounts able to alter roles, trust, or pipelines.

Systems can use approval workflows, PAM/JIT, IAM boundaries, and independent audits to constrain excessive authority.

## 17. Backups, Replication, High Availability, and Disaster Recovery

An HSM can protect keys very effectively, yet if **material is lost without a recovery path**, business-critical encrypted data or signatures can face long-term disruption.

### 17.1. What Must Be Specified

1. **What is backed up?** Raw material, wrapped internal backups, HSM cluster state, key handles, certificates, or metadata?
2. **Does the HSM hold non-exportable keys?** Are there protected backup/clone/restore mechanisms?
3. **Who controls backups?** Are dual control, tokens/quorums, access reviews, and audits enforced?
4. **Where can restores run?** Identical device model/firmware, partition, account/region, or only within the cluster?
5. **Do key identities remain intact?** Must applications update key IDs, `CKA_ID`, aliases, or certificate bindings?
6. **What must be restored together?** Key material, key attributes, IAM/roles, object metadata, wrapped DEKs, and data backups.
7. **When can backups be destroyed?** Do retention policies and recovery copies still rely on older keys?

### 17.2. An HA Cluster Does Not Replace Backups

A synchronized HSM cluster boosts **availability**, yet policy bugs, accidental deletions, admin compromises, or bad updates can **replicate across synchronized nodes**. Thus HA never replaces **controlled backups and recovery paths after logical errors**.

### 17.3. Restore Drills Must Test Realistic Data Within Permitted Scope

Do not merely confirm "the appliance is online." Verify using test data:

- After restore, do key IDs/attributes and permissions remain accurate?
- Can a test DEK be unwrapped or a test signature verified?
- Are previously revoked key/policy versions prevented from silently coming back?
- Are operator identity, time, and target device audited?
- Were any uncontrolled key copies accidentally created?

**Never extract full secrets in plaintext to prove a restore succeeded unless explicitly required and tightly controlled.**

## 18. Rotation: Changing Key Material, Not Just Aliases

### 18.1. KEK Rotation

In envelope encryption, rotating a **KEK** may follow:

1. Generate `KEK-v2` inside HSM/KMS and configure policies.
2. Ensure apps/readers understand the new key version.
3. Activate `v2` for **wrapping new DEKs** and stop new wraps under `v1`.
4. **Rewrap** existing `v1`-wrapped DEKs on schedule.
5. Keep `v1` for legacy **`Unwrap`** while dependent data remains and the key is uncompromised.
6. Confirm backups/DR and all wrapped DEKs have migrated.
7. Destroy `v1` only after passing retention/dependency checks.

**Rewrapping does not require re-encrypting all data.** Since DEKs stay the same, AES-GCM ciphertexts can stay unchanged.

### 18.2. DEK Rotation

If a **DEK leaked**, rotating the KEK is insufficient. Adversaries holding the DEK can still decrypt existing ciphertexts. **Evaluate replacing the DEK and re-encrypting data** with a new key and compliant nonces, updating metadata and assessing historical data impact.

### 18.3. Private Signing Key Rotation

Generate a **new private/public key pair** and distribute the public key/certificate prior to signing new payloads. Retire the old key from `Sign`, while retaining the public key/certificate for historical verification.

**Renewing a certificate with the same private key is not private-key rotation.** Confirm the actual key pair changed.

### 18.4. Automatic Rotation in Managed KMS

Some KMS platforms automatically rotate **backing key material** under a logical key resource, yet that **does not re-encrypt external ciphertexts** and **does not apply identically** to all symmetric, asymmetric, or imported keys. Self-managed HSMs likewise do not automatically schedule key rotation by default.

Distinguish **logical resource ID, material version, application key version, and alias**; test legacy restore/decryption behavior before relying on automatic rotation.

## 19. Secure Deletion and Zeroization

**Zeroization** erases or invalidates secrets within a defined boundary via a designed mechanism, unlike merely deleting a metadata record.

In an HSM, destruction workflows may include:

- Marking the key no longer permitted for use.
- Revoking grants/roles and closing active sessions.
- Destroying the object/key material or handle via API.
- Propagating state across cluster nodes/replicas and backups.
- Recording evidence of timestamps, operators, key IDs, and provider outcomes.

**Never promise that calling `DeleteKey` immediately zeroizes all copies in every backup.** A managed KMS may enforce a **pending deletion** window; an HSM may store encrypted backups requiring separate deletion procedures.

### Destruction Readiness Checklist

- No wrapped DEKs, ciphertexts, or backups still require the old key?
- No operations still need the old private key to generate outputs? Is public material retained for verification?
- Are there legal holds or retention rules prohibiting deletion?
- Do replicas/DR instances still retain the key or wrapped copies?
- Are owner/security approvals and separation of duties satisfied where required?
- Was deletion confirmed by provider events and reconciled audits?

**Suspending or changing an alias is reversible; destroying key material can cause irreversible data loss.**

## 20. Performance, Throughput, Session Pools, and Availability

HSMs are often shared resources with finite limits. System design must prevent turning the HSM into a **bottleneck or single point of failure**.

### Factors to Measure

| Factor | Risk | Control Direction |
| --- | --- | --- |
| Per-signature/unwrap latency | Increases API response times | Async workflows where suitable; optimize call paths and frequency |
| Peak signing TPS | Exceeds HSM capacity or quotas | Capacity planning, rate limiting, HA |
| Session/login limits | Session exhaustion or timeouts | Provider-aligned session pooling, backoff, leak prevention |
| Network/driver failures | Widespread `Sign`/`Unwrap` failures | HA clusters, safe retries, health monitoring |
| Cert/key version switches | Services use wrong keys | Versioned routing and preflight checks |
| DEK caching | Cuts calls yet widens exposure | Bounded TTL/capacity, best-effort zeroization, compromise runbooks |
| Cross-region DR | High latency or missing key material | Verify replication/restore semantics |
| Audit volume | Dropped logs or system congestion | Reliable pipelines, controlled sampling for auxiliary telemetry without dropping mandatory logs |

### Fail Closed or Fail Open?

For sensitive cryptographic operations, when the HSM reports **inability to verify permissions, suspended key, or unclear policy**, never fall back to a **file-stored private key**, test secret, or unapproved older key version. That is a **fail-open** bug.

Applications can use **queues, retries, explicit error handling, and HA mechanisms**; fallback is permissible only under a **securely governed backup plan**.

### Idempotency

Especially with **digital signatures**, a retry can produce a second signature or double-process a transaction. Whether an operation is deterministic varies by algorithm and provider. Systems must define **transaction IDs, request digests, processing states, and business-layer idempotency**, never relying on identical byte-for-byte signatures to detect retries.

## 21. Case Study: Billing Using an HSM to Sign and Protect DEKs

### Context

An invoicing platform must:

- Encrypt customer details and invoice files.
- Digitally sign invoices before sending them to partners.
- Retain ability to decrypt records for years per retention rules.
- Rotate keys without service downtime.
- Produce audit evidence showing who used which key for which operation.

### Recommended Architecture

| Asset | Storage / Usage Location | Rules |
| --- | --- | --- |
| **AES-GCM DEK** | Generated per object/shard per design, short-lived in app; wrapped DEK saved with data | Never log DEKs; never reuse nonces under the same key |
| **KEK** | Dedicated HSM/KMS key with `Wrap`/`Unwrap` | Specific service IAM, rotation/backup/DR |
| **Invoice-signing private key** | Non-exportable in HSM if supported | `Sign` only after business approval |
| **Public verification key/cert** | Trust store and invoice metadata | Authenticated distribution; verify chains/usage |
| **Key inventory** | Trusted control plane | Purpose, key ID/version, owner, cryptoperiod, dependencies |
| **Auditing** | Log system with dedicated privileges and retention | Record principal, operation, outcome, policy revision |
| **Recovery** | Dedicated governance workflow | Independent approvals, tested restores, data checks |

### Business Flow

~~~mermaid
sequenceDiagram
    participant User as Billing API
    participant App as Java Billing service
    participant KMS as KMS/HSM
    participant Data as Data store
    participant Audit as Security audit
    User->>App: Approved invoice
    App->>App: Verify identity, invoice state, tenant
    App->>KMS: Generate/wrap DEK per policy
    KMS-->>App: Temporary DEK + wrapped DEK (if supported)
    App->>Data: Store AES-GCM ciphertext, tag, nonce, key IDs
    App->>KMS: Sign canonical invoice digest with signing key
    KMS-->>App: Signature
    App->>Data: Store signature, cert/key version
    KMS-->>Audit: Operation logs per provider capabilities
    App-->>Audit: Business approval + request correlation
~~~

### Scenario 1 — Exposed `Sign` Credential

- Isolate the service credential/grant and suspend the signing key per runbook if needed.
- Investigate signatures generated by the HSM: the HSM **did not verify whether invoices were legitimately finalized**.
- Determine whether the private key itself leaked; `non-exportable` cuts raw-leak paths without eliminating unauthorized signing risk.
- Upon replacing the signing key, distribute the new public key/certificate and address trust for older signatures.

### Scenario 2 — Overly Broad KEK `Unwrap` Grant

- Revoke the grant or isolate the key per risk level.
- Assess which plaintext DEKs could have been returned.
- If **DEKs leaked**, rewrapping alone is insufficient; evaluate re-encrypting data.
- Disabling the KEK may break reads for records requiring fresh unwraps.
- Coordinate cache invalidation and availability; **cached DEKs are not automatically wiped when the KEK is disabled**.

### Scenario 3 — HSM Appliance Lost or Unavailable

- Fail over to the standby cluster/region **per tested procedure**.
- If non-exportable key material existed on only one appliance with no backup/replication, signing or unwrapping capability can be lost.
- Never recover by keeping an unapproved plaintext private key outside KMS "just in case."
- Review HA, DR, custodian permissions, and restore evidence.

## 22. Case Study: HSM Protecting Software-Signing Keys

A software release pipeline uses private key `release-signing-v3` inside an HSM. The build system creates artifacts, while the signing workflow carries extreme risk because a valid signature can lead thousands of devices to trust and install a release.

### Safer Workflow

1. Build produces artifacts from governed sources, generating a manifest and digest.
2. **Release owner** approves the exact manifest/digest and version/channel.
3. **Independent security approver** checks provenance, release criteria, and key usage.
4. **Signing service** verifies approvals, locks immutable payloads, and checks key state.
5. HSM executes `Sign` on the **exact approved digest** using the non-exportable private key.
6. Output includes signature, key/cert identifier, manifest, and audit correlation.
7. Consumers verify signature, trust, version/policy, and anti-rollback controls.
8. During rotation, distribute the new public verification key ahead of cutover and preserve info needed to verify legacy artifacts.

### A Critical Bug That Can Still Occur

If the HSM `Sign` API is granted to the entire CI service account and the approval workflow is merely an unenforced UI step, an attacker compromising CI can invoke the HSM directly to sign malicious artifacts.

**The HSM protected the private key yet did not protect the signing-content authorization workflow.** Control **provider access paths, IAM/grants, and approved signing contents**.

## 23. HSM and Incident Response

### 23.1. Distinguishing Types of Compromise

| Scenario | What May Be Exposed | Response Direction |
| --- | --- | --- |
| App service credential stolen | Rights to call granted HSM/KMS APIs | Revoke credential/grant; investigate `Sign`/`Decrypt`/`Unwrap` |
| Exportable private key stolen | Raw private key may be outside HSM | Replace key/cert, revoke trust, evaluate historical signatures |
| HSM tamper alarm | Unclear immediately whether material leaked or zeroized | Isolate, follow vendor guidance, preserve logs, assess DR |
| Misconfigured KEK policy | `Unwrap` permitted broader than intended | Block access, identify affected DEKs/ciphertexts |
| Plaintext DEK cache accessed | Raw DEKs outside boundary | Replace DEKs/re-encrypt per scope; changing KEK alone is insufficient |
| Signing oracle | Valid signatures on unapproved content | Investigate artifacts/tokens/signatures and release channels |
| HSM admin credential compromised | Can alter policies, key states, or grants | Isolate role, audit self-escalation, inspect logs |
| Complete HSM loss | Loss of key usage or key material | DR/backups/replicas, controlled recovery |

### 23.2. Basic Runbook

1. **Identify:** key ID/version, role, principal, HSM partition, environment, and timestamp.
2. **Contain:** block credentials/grants or key operations within needed scope; assess active data flows.
3. **Preserve evidence:** provider logs, application audits, approvals, key metadata, related requests.
4. **Classify exposure:** raw material or API privileges only? Were plaintext DEKs/caches involved?
5. **Assess historical impact:** ciphertexts, DEKs, wrapped keys, signatures, JWTs, HMACs, ECDH sessions, backups.
6. **Generate and activate new keys** from a trusted source as needed, with tight IAM policies.
7. **Migrate/revoke trust:** rewrap, re-encrypt, JWKS/certificate updates, partner notifications.
8. **Test and audit:** negative tests, restore/DR, provider states, and historical data.
9. **Destroy/close incident** per dependencies, retention, and approvals without destroying evidence.

### 23.3. Suspension Does Not Restore Secrecy to Exposed Material

A private key copied outside the HSM **does not become secret again** via `DisableKey`. An exposed raw DEK **does not become safe again** by wrapping it with another KEK. HSMs reduce exposure risk, yet cannot alter the fact that an adversary already holds a copy.

## 24. Auditing and Monitoring for HSMs

### Illustrative Audit Record

~~~yaml
eventType: "HSM_SIGN_REQUEST"
requestId: "req-2030-0941"
keyId: "billing-invoice-signing-v2"
keyVersion: "v2"
purpose: "INVOICE_SIGNATURE"
principal: "billing-invoice-signer"
environment: "production"
operation: "Sign"
businessApprovalRef: "invoice-approval-id"
keyPolicyRevision: "hsm-policy-v12"
providerResult: "SUCCESS"
occurredAtUtc: "2030-06-10T10:14:03Z"
auditCorrelationId: "corr-7fa2"
~~~

This is an **example structure**, not a universal HSM event schema. Depending on the product, provider logs may omit business context; applications must record **their own events with correlation IDs** linking back to business decisions.

### Events Worth Monitoring

- `GenerateKey`, `ImportKey`, key attribute modifications, and policy/grant changes.
- Anomalous `Sign`, `Decrypt`, `Unwrap`, or `DeriveKey` by key/version/principal.
- Admin logins, auth failures, role elevations, and administrative sessions.
- Export/backup/restore commands and key ceremonies.
- Tamper events, hardware faults, entropy/DRBG self-tests, and health degradation.
- Key activation, suspension, rotation, scheduled deletion, and completed destruction.
- Drift between application key inventory and provider key resources.
- Denied requests, retries, session exhaustion, throughput/latency, and HA failovers.

### Auditing Must Be Complete Without Leaking Secrets

**Never log:** private keys, raw AES/HMAC keys, plaintext DEKs, PRKs/masters, HSM PINs, recovery secrets, sensitive payloads, or unnecessary customer data.

For digests used to bind approvals, assess **what data was hashed, whether it reveals sensitive content, trust sources, and audit read privileges**. A public digest of low-entropy data can leak secrets via guessing; never assume hashes are universally harmless.

## 25. Common Mistakes When Using HSMs

| Mistake | Why Dangerous | Proper Control |
| --- | --- | --- |
| Thinking an HSM secures the entire system | Apps/IAM can still be abused | Defense in depth, business approvals |
| Keeping private key in HSM and granting `Sign` to every workload | Signing oracle and unauthorized signatures | Purpose, exact digest, least privilege |
| Assuming non-exportable means no copy can exist | Imported keys or old backups may exist | Key provenance, control import/export/DR |
| Treating one model's FIPS 140-3 cert as universal | Wrong boundary/version/mode | Verify exact certificate and security policy |
| Calling default JCA and assuming it uses the HSM | May select a software provider | Specify provider explicitly; verify runtime execution |
| Using `Key.getEncoded() == null` to prove hardware residency | Merely an API behavior | Check token/object attributes and provenance |
| Renaming labels/aliases to "rotate" | Key material may remain unchanged | Generate fresh material and verify key/version |
| Putting PINs or raw keys into config files | Increases secret leakage paths | Secure credential delivery, no logging |
| Treating HSM backups like plaintext file copies | Bypasses supported safeguards | Vendor-protected backup/restore |
| Skipping restore/DR tests | Hardware failure leads to key loss | DR drills with test keys and sample data |
| Using HSM KEK directly to encrypt every record | High latency, mixed responsibilities | DEK/KEK envelope encryption where suitable |
| Disabling KEK and expecting all data decryption to stop | Cached plaintext DEKs may survive | Cache governance, workload isolation |
| Deleting KEK while old wrapped DEKs/backups remain | Unrecoverable data loss | Dependency inventory before Destroy |
| Only rewrapping after a DEK leaked | Stolen DEK still decrypts ciphertext | Replace DEK, re-encrypt, incident response |
| Reusing an EC key for both ECDSA and ECDH unchecked | Mixes purposes/key usages | Separate key pairs by protocol |
| Assuming HSM stops MITM in ECDH | HSM does not replace peer authentication | Verify peer public keys and transcripts |
| Failing to limit HSM sessions/grants | Exhausts sessions and broadens access | Pooling, timeouts, least privilege |
| Missing correlation between app logs and KMS/HSM logs | Cannot link signatures to specific invoices | Correlation IDs, two-layer auditing |
| Allowing one admin to edit policies and use keys | Self-escalation | SoD, dual control, PAM, and auditing |
| Ignoring HA clusters and network latency | Single points of failure | Capacity planning, HA/DR, fail closed |
| Thinking deleting an alias deletes key material | Key material can still persist | Provider deletion/destruction evidence |

## 26. HSM Production Deployment Checklist

1. **Purpose:** which key types (KEK, signing, HMAC, static ECDH, CA, recovery) does the HSM protect, and why is a hardware boundary needed?
2. **Threat model:** which adversaries matter—OS admins, host malware, insiders, physical attackers, compromised KMS credentials?
3. **Product assurance:** are model, firmware, FIPS 140-3 validation/mode, and assurances verified for the exact scope needed?
4. **Key generation:** are keys generated inside the HSM via proper entropy/DRBG or imported from vetted sources?
5. **Key provenance:** does inventory accurately record generated/imported/restored, and whether material ever existed outside the HSM?
6. **Attributes:** are non-exportability, sensitivity, allowed operations, token persistence, roles, and supported mechanisms properly configured?
7. **Providers/APIs:** do PKCS#11/JCA or KMS APIs support needed algorithms, key sizes, signature schemes, key wrapping, and sessions?
8. **No raw secret export:** are export/import/backup paths verified and logs kept free of private keys/DEKs/HMAC secrets/PINs?
9. **IAM/SoD:** are key owner, custodian, key user, security reviewer, and auditor roles separated; can admins self-escalate?
10. **Key ceremonies:** for critical root/recovery/CA keys, are dual control/M-of-N and ceremony evidence evaluated?
11. **Pre-activation:** are new keys blocked from production prior to approval, verified by negative tests?
12. **Signing policy:** do signing workloads match exact key/version/purpose, with business approval on contents/digests?
13. **PKI:** are public keys, certificate chains, key usages, revocation, timestamps/LTV, and retention addressed?
14. **Envelope encryption:** are DEKs and KEKs separated, wrapped DEK + metadata sufficient to decrypt, and AES-GCM nonces non-repeating?
15. **Plaintext DEKs:** if apps receive DEKs from KMS, are memory/caches, logging, and compromise isolation controlled?
16. **HMAC/ECDH:** are shared secrets scoped properly; do ECDH flows enforce peer auth, KDFs, and separate lifecycles?
17. **Cryptoperiod:** are key state, rotation triggers/schedules, new-use vs. legacy operations, and dependencies documented?
18. **Rotation:** are cutover, rewrap/re-encrypt, rollback, auditing, and reader/verifier tests in place?
19. **Suspension:** can specific operations/principals be blocked—including direct API calls—with cache/session effects understood?
20. **Backup/DR:** are HA and supported backups tested with restores, key identities, recovery permissions, and historical data?
21. **Deletion:** is destruction performed only after dependencies/retention clear, reconciling backups and provider zeroization evidence?
22. **Operational capacity:** are latency, TPS, session limits, fault tolerance, network isolation, and patching strategies measured?
23. **Auditing:** are HSM/KMS + business audits linked via correlation IDs, with independent read access and retention?
24. **Incident response:** do runbooks distinguish exposed credentials, raw KEK/DEK/private keys, signing oracles, and physical tampering?
25. **Negative tests:** are wrong-tenant, wrong-purpose, and suspended-key calls rejected; can admins bypass workflows?
26. **Reviews:** are certificates, firmware, key policies, export permissions, orphan keys, and recovery paths reviewed regularly?

### Key Takeaways

An **HSM** is a **hardware module protecting cryptographic keys and executing operations inside a defined cryptographic boundary**. It suits **private signing keys, KEKs, root/CA/recovery keys, HMAC, and key agreement** per product capabilities, supporting controls over **key generation, non-exportability, key usage, operator roles, backups, and auditing**. Yet an HSM **does not replace KMS/control planes, IAM, business content checks, PKI, AES-GCM nonce/AAD management, or historical data governance**. In **envelope encryption**, KEKs can remain inside the HSM while DEKs run temporarily in the application; therefore, **plaintext DEK caches remain a risk to manage**. A secure design integrates the HSM with **key owners/custodians, dual control where needed, state management, rotation, backup/DR, revocation, and evidenced destruction**—always verifying the HSM's actual capabilities rather than relying on product names or marketing claims.
