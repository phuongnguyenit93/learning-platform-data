# Transport Key: A Key Used to Protect Cryptographic Key Transport

Suppose service A has just generated an AES key to encrypt data. Service B also needs to use that key, yet A cannot simply send 32 key bytes directly over an API and consider it secure. Beyond eavesdropping risks, the system must guarantee **the right recipient**, **the right key**, **the right purpose**, **no unauthorized substitution or replay**, and auditability of provisioning.

Within the **Key Classification** group, a **transport key** typically refers to **a key used to protect another key during transfer between parties or security domains**. It is a key role in key management, not the name of a specific algorithm. Depending on the architecture, a transport key may be a **symmetric key-encryption key (KEK)** used to wrap a key, or **the recipient's public key** in an asymmetric key transport mechanism. The key being transported is called the *transported key*; these two concepts must be kept distinct.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, transport keys bridge key generation and provisioning with storage, usage, rotation, revocation, destruction, KMS/HSM, envelope encryption, access control, and auditing. This is a critical link whenever a system must move key material across trust boundaries while minimizing plaintext key exposure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain transport key, transported key, and key transport mechanisms.
2. Distinguish a transport key from a DEK, KEK, root/master key, session key, and key-agreement key.
3. Describe methods of transporting keys via **symmetric key wrapping**, **public-key encryption**, or KMS/HSM workflows.
4. Analyze requirements for **confidentiality, integrity, source and destination authentication, intended purpose, and replay protection**.
5. Design provisioning, rotation, controlled import/export, and incident response workflows for transport keys.

## 2. What Is a Transport Key?

A **transport key** is a key used to protect other key material when that material is transferred from one entity or trust domain to another entity or domain. In much of key management literature, it is a type of **key-wrapping key** or **key-encryption key** specifically dedicated to transporting keys. Specifically:

- **Transport key:** the key protecting the transfer. Example: an AES KEK used to wrap a DEK before sending, or a recipient's RSA public key used to encrypt a DEK.
- **Transported key:** the key being transferred. Example: an AES DEK used to encrypt data at the target application.
- **Wrapped/encrypted key:** the ciphertext of the transported key after protection by an appropriate mechanism; this remains **encrypted key material**, not ordinary metadata.
- **Key transport:** the process where one party generates/selects a key secret and transfers it to another party under an appropriate protective mechanism.

Illustrative example:

~~~text
Key party A creates a DEK:   DEK = [32 secret bytes]
Existing transport KEK:      KEK = [securely shared AES key]

wrappedDEK = KeyWrap(KEK, DEK)

Sender  ------------------ wrappedDEK ------------------> Recipient
                                                            |
                                                     KeyUnwrap(KEK, wrappedDEK)
                                                            |
                                                           DEK
~~~

In this example, **KEK is the transport key**, **DEK is the transported key**, and **wrappedDEK** is the key material in protected form. The major assumption is that both sender and recipient already possess the exact KEK via a prior secure process. Creating a KEK and sending it in plaintext over email or an API merely pushes the security problem onto another key.

### 2.1. Naming Can Vary by System

Some systems use the term *transport key* for a public key used to import keys, while others use it for a KEK shared between two HSMs, a key protecting communication with a device, or a key used only during a provisioning session. Therefore, before integrating, read the contract to answer: **what key is protected, which wrapping algorithm is used, who holds the secret key, which operations are permitted, and how peers are authenticated**. You cannot deduce the security mechanism merely from a field named **transportKey**.

## 3. Comparing Transport Keys with Other Key Types

| Key Type | Primary Role | Typical Form | Relationship to Transport Key |
|---|---|---|---|
| **DEK (Data Encryption Key)** | Encrypts actual payload | AES-256 | Typically the **transported key**, not the key protecting transport |
| **KEK (Key Encryption Key)** | Wraps/unwraps other keys | AES key-wrapping key | Can **act as a transport key** when used to transfer keys between entities |
| **Transport key** | Protects keys during provisioning/transfer across trust boundaries | Symmetric KEK or recipient public key | A role defined by **purpose and usage workflow** |
| **Root/master key** | Protects lower key tiers or derives keys per architecture | Key material inside HSM/KMS | May protect KEKs, but should not automatically be used directly to transport every key |
| **Session key** | Protects traffic within one session | Symmetric AEAD key | May be transported or agreed upon; not implicitly a transport key |
| **Signing private key** | Generates digital signatures | Ed25519, ECDSA, RSA-PSS | May sign the transfer package to authenticate source, but is **not** a wrapping key |
| **Key-agreement private key** | Participates in establishing a shared secret | X25519/ECDH | Typically used in **key agreement**, distinct from one side choosing and transporting a key |

A key may carry multiple technical labels depending on context, yet **usage permissions** must be restricted by purpose. Never reuse a single AES key to encrypt customer data, wrap keys, and authenticate messages just because they are all symmetric keys.

### 3.1. Key Transport Differs from Key Agreement

This distinction is critical when reading protocol designs:

| Criterion | Key Transport | Key Agreement |
|---|---|---|
| How the shared secret is obtained | One party creates/selects a key and sends it to the recipient in protected form | Two or more parties jointly contribute to computing a shared secret |
| Typical examples | DEK wrapped by a KEK; RSA-OAEP protecting a sender-generated symmetric key | ECDH/X25519 followed by key derivation via KDF |
| Transmitted data | Encrypted/wrapped key plus required metadata | Typically ephemeral public keys and context |
| Main security questions | Is it the right recipient, right wrapping key, and right key to transfer? | Is the peer authenticated, and are public key and KDF handled properly? |
| Forward secrecy | **Not inherent**; depends on protocol and lifetime of protecting key | Achievable when using ephemeral agreement keys and erasing ephemeral secrets per protocol |

Do not equate **key transport** with a **TLS handshake**. TLS 1.3 normally uses key agreement ((EC)DHE or protocol-supported mechanisms) to establish session secrets; it does not use legacy RSA key transport to directly transmit a premaster secret. A TLS channel protects transport-layer communication, yet does not replace policies governing **exported/imported key material** at the application layer.

## 4. Three Common Transport Key Patterns

### 4.1. Symmetric Key Wrapping via a Shared KEK

Sender and recipient already hold the same KEK, securely provisioned beforehand. The sender wraps the DEK using **AES Key Wrap (AES-KW)** or **AES Key Wrap with Padding (AES-KWP)**; the recipient unwraps using the same KEK.

~~~mermaid
sequenceDiagram
    participant A as Party A HSM/KMS
    participant C as Transfer Channel
    participant B as Party B HSM/KMS
    Note over A,B: Both domains established a shared KEK via a secure process
    A->>A: Generate/select DEK and verify ExportWrapped permission
    A->>A: wrappedDEK = Wrap(KEK, DEK)
    A->>C: wrappedDEK + key reference + metadata
    C->>B: Transfer package
    B->>B: Authenticate sender, policy, and metadata
    B->>B: Unwrap(KEK, wrappedDEK) inside protected domain
    B-->>B: Store DEK under new policy and log audit
~~~

**AES-KW** per RFC 3394 includes an integrity check on the wrapped key value. **AES-KWP** per RFC 5649 supports input lengths that are not exact multiples required by AES-KW. However, AES-KW **does not itself authenticate sender identity, recipient, tenant, or external metadata**, nor does it inherently prevent replaying an old wrapped key. The system needs supplementary protocol controls for those requirements.

If the DEK is 32 bytes and the KEK is AES-256, they remain two **separate keys with distinct purposes** despite sharing the same length.

### 4.2. Asymmetric Key Transport to the Recipient's Public Key

If a shared KEK cannot or should not be used, the recipient can provide an authenticated public key. The sender encrypts the key to be transferred using a supported public-key encryption mechanism, such as **RSA-OAEP** with secure parameters and key length:

~~~text
                   SENDING PATH                       RECEIVING PATH
           Generate random DEK -------------------------+
                   |                                    |
           Authenticate public key B                    |
                   |                                    |
           RSA-OAEP Encrypt(DEK, public_B)              |
                   |                                    |
              encryptedDEK -----------------------> RSA-OAEP Decrypt
                                                    with private_B
                                                          |
                                                         DEK
~~~

The recipient keeps the **private key** secret, preferably decrypting inside an appropriate KMS/HSM. The public key does not require secrecy, **but must come from a trusted source and be bound to the intended recipient**; if an attacker substitutes the public key, the sender may encrypt the DEK for the attacker.

RSA-OAEP is suitable only for small payloads bounded by key length and OAEP parameters; it is typically used to transport a **DEK**, never to encrypt large application data. **RSA-OAEP alone does not prove who the sender is.** If sender authentication is required, design corresponding origin attestation, signatures, or protocol authentication.

Some systems use a **KEM (Key Encapsulation Mechanism)** to generate and encapsulate a secret and then derive keying material via a KDF; this family of mechanisms has different semantics from directly encrypting a pre-selected DEK. Never use the terms interchangeably if an API has specific requirements.

### 4.3. Protected Key Import/Export in KMS/HSM

Across multi-administration domains, one HSM may wrap a key with a **transport KEK** established between two domains, or a KMS may provide a public key/import token so the sender can wrap a key prior to import.

Conceptual workflow:

1. The recipient publishes **import parameters, wrapping algorithm, key reference, and expiration/usage limits** over an authenticated channel.
2. The sender verifies the exact recipient, algorithm, and policy **permitting export in protected form**.
3. The sender wraps the key material or uses the API-compliant transport mechanism; strictly avoid plaintext export paths if protection is mandated.
4. The recipient unwraps/imports inside KMS/HSM, setting **purpose, state, owner, tenant, and export policy** per target policy.
5. Both sides confirm the result, log audits, and erase intermediate plaintext where safely feasible.

The label **non-exportable** must be interpreted per each service's policy: some key types cannot be exported in any form, while others permit **wrapped export** yet forbid plaintext export. Never infer import/export capabilities merely from the words "KMS" or "HSM."

## 5. Is a Transport Key Always Different from Envelope Encryption?

**Envelope encryption** typically uses a **DEK** to encrypt data and a **KEK** to protect the DEK. When the wrapped DEK is transferred between parties or trust domains, the KEK is fulfilling **a transport key role**. However, if the wrapped DEK is simply stored alongside ciphertext within the same system, people may refer to the KEK as a **wrapping key** without using the term "transport key."

~~~mermaid
flowchart LR
    P["Original data"] --> E["AES-GCM with DEK"]
    D["Secret DEK"] --> E
    E --> C["Ciphertext + nonce + tag"]
    D --> W["Wrap DEK with transport KEK"]
    K["Transport KEK in KMS/HSM"] --> W
    W --> WK["Wrapped DEK"]
    WK --> T["Transfer to target domain"]
    C --> T
    T --> R["Authorize, unwrap, decrypt"]
~~~

| Component in Package | Role | Notes |
|---|---|---|
| **Plaintext DEK** | Key material to be transported | Never transmit plaintext over unprotected interfaces; minimize memory lifetime |
| **Transport KEK / receiving private key** | Key material used to protect or receive keys | Keep inside trusted boundary, restrict Wrap/Unwrap or Encrypt/Decrypt permissions |
| **Wrapped DEK** | Encrypted key material | Not "public metadata" merely because it can be stored alongside ciphertext |
| **Key ID, version, wrapping algorithm** | Metadata selecting the right protecting key and algorithm | Never trust values self-asserted by unauthenticated requests |
| **Recipient/tenant/purpose/message ID** | Transfer context and policy | Must be bound/authenticated via the container or protocol |
| **Nonce/IV/tag** | Parameters/components of data encryption or AEAD | Not a transport key; nonces must follow algorithm rules, especially avoiding reuse under the same GCM key |

If metadata is packaged as JSON alongside a wrapped DEK, modifying that JSON will not necessarily cause **AES-KW unwrap to fail**. You must design a way to **bind metadata to the protected key material**: for example, a container with a signature/MAC authenticating the entire package, an authenticated key block protocol, or AEAD with explicitly defined AAD. Merely using HTTPS on the wire does not authenticate the package once it is stored, forwarded, or read back in another system.

## 6. Java 17 Example: AES Key Wrap Protecting a DEK During Transfer

This example uses **AESWrap** from the Java Cryptography Architecture (JCA), available in standard providers such as SunJCE on OpenJDK/Oracle JDK 17. The program simulates two parties already provisioned with **the same transport KEK**. In real deployments, the KEK should be provisioned and kept inside a KMS/HSM or proper key management mechanism; never transmit the KEK using the wrapped DEK exchange mechanism.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class TransportKeyDemo {
    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);

        // Simulates a KEK securely distributed to two domains.
        SecretKey transportKek = generator.generateKey();

        // This DEK is the transported key material.
        SecretKey originalDek = generator.generateKey();

        // Sender: AES Key Wrap uses KEK to protect DEK.
        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.WRAP_MODE, transportKek);
        byte[] wrappedDek = wrapper.wrap(originalDek);

        // Exchange only wrappedDek along with authenticated metadata.
        System.out.println("Wrapped DEK (Base64): "
                + Base64.getEncoder().encodeToString(wrappedDek));

        // Recipient: already possesses the same transport KEK over a secure channel.
        Cipher unwrapper = Cipher.getInstance("AESWrap");
        unwrapper.init(Cipher.UNWRAP_MODE, transportKek);
        SecretKey receivedDek = (SecretKey) unwrapper.unwrap(
                wrappedDek, "AES", Cipher.SECRET_KEY);

        // Verify the exact DEK was received: encrypt with original key,
        // decrypt with unwrapped key at recipient side.
        byte[] nonce = new byte[12];
        new SecureRandom().nextBytes(nonce);
        byte[] plaintext = "demo data".getBytes(StandardCharsets.UTF_8);

        Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
        encryptor.init(Cipher.ENCRYPT_MODE, originalDek,
                new GCMParameterSpec(128, nonce));
        byte[] ciphertextAndTag = encryptor.doFinal(plaintext);

        Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
        decryptor.init(Cipher.DECRYPT_MODE, receivedDek,
                new GCMParameterSpec(128, nonce));
        byte[] restored = decryptor.doFinal(ciphertextAndTag);

        System.out.println("Restored: "
                + new String(restored, StandardCharsets.UTF_8));

        // Never log transportKek.getEncoded() or originalDek.getEncoded().
    }
}
~~~

Save as **TransportKeyDemo.java** and run with JDK 17+:

~~~bash
javac TransportKeyDemo.java
java TransportKeyDemo
~~~

The output prints **Wrapped DEK (Base64): ...** and **Restored: demo data**. The wrapped DEK value changes across runs because the program generates fresh random KEKs and DEKs. This demonstrates the **wrap → key-ciphertext transfer → unwrap → key usage** mechanism, not a complete key-provisioning protocol implementation.

**Four security limitations of the demo to understand clearly:**

1. **Bootstrapping the shared KEK is a separate problem.** Both entities in the program share one `SecretKey` object because they reside in the same process. Across two different hosts/HSMs, an initial KEK establishment and key-identification mechanism must exist securely.
2. **AESWrap does not protect full package metadata.** The demo lacks a signature/MAC covering key ID, owner, tenant, purpose, version, message ID, or anti-replay; production systems must add these per their threat model.
3. **The DEK is generated in Java memory for illustration.** With non-exportable HSM keys, invoke internal **Wrap/Unwrap** APIs instead of reading key bytes into the application; availability depends on the provider.
4. **AES-GCM requires a fresh nonce per encryption under the same DEK.** The example encrypts only once. Multi-instance or high-throughput systems must design unique nonce allocation and appropriate key usage limits.

If a provider reports no support for **AESWrap**, select a vetted provider and wrapping mechanism meeting interoperability requirements between both sides. Never substitute AES-ECB or custom raw-key encryption lacking integrity protection.

## 7. Metadata and Key Exchange Contract

Every key transfer should have a clear *contract* to prevent cryptographic success paired with policy failure:

| Illustrative Field | Why Needed |
|---|---|
| **transferId / messageId** | Distinguishes transfer events, supports idempotency and anti-replay handling |
| **senderId / recipientId** | Identifies exact sending principal and authorized recipient |
| **transportKeyId / transportKeyVersion** | Selects the right KEK or private key for unwrapping |
| **wrappedKey / wrappedKeyAlgorithm** | Protected key material and corresponding wrapping mechanism |
| **importedKeyType / purpose** | Constrains target key to AES, HMAC, signing, or another purpose |
| **tenant / application / environment** | Scopes eligible users and usage context |
| **issuedAt / expiresAt / policyRef** | Governs package validity window and import policy |
| **integrity / authentication proof** | Signature/MAC or authenticated container binding contents to a trusted source |

Field names are an **illustrative schema**, not a mandatory standard. A JSON object containing these fields **is not automatically secure** without authentication, access control, and binding into the protection context.

Illustrative JSON to visualize a transfer package (**all values are placeholders**):

~~~json
{
  "formatVersion": 1,
  "transferId": "transfer-2026-001",
  "senderId": "kms-domain-a",
  "recipientId": "kms-domain-b",
  "transportKeyId": "transport-kek",
  "transportKeyVersion": "v7",
  "wrappedKeyAlgorithm": "AES-KW",
  "wrappedKey": "<BASE64_WRAPPED_KEY>",
  "importedKeyType": "AES-256",
  "purpose": "DATA_ENCRYPTION",
  "tenant": "tenant-42",
  "expiresAt": "<POLICY_DEFINED_TIME>",
  "authenticationProof": "<SIGNATURE_OR_MAC_OVER_CANONICAL_PACKAGE>"
}
~~~

Agree on **canonicalization rules**, encoding, and which fields are authenticated. If a signature covers the package, the recipient must also know the sender's verification public key from a **trusted source**. A client permitted to view `wrappedKey` does not implicitly gain permission to unwrap or alter the key's intended purpose.

## 8. Access Control, Auditing, and Transport Key Lifecycle

### 8.1. Who Is Permitted to Do What?

| Role | Suggested Permissions | Permissions to Restrict |
|---|---|---|
| **Key administrator** | Configure policies, lifecycle, identifiers, and permissions | Not automatically permitted to view/export raw keys or use every key |
| **Exporting service** | Wrap/export **in protected form** for authorized key/recipient | Must not move raw private keys/DEKs to arbitrary destinations |
| **Importing service** | Validate package, unwrap/import into target domain, and attach proper purpose | Must not use another tenant's transport keys |
| **Data processing service** | Use provisioned DEKs for application encryption/decryption | Needs no administrative permission on transport KEKs |
| **Auditor** | Read metadata, outcomes, and business logs | Needs no permission to read private keys, KEKs, or DEKs |

Separate **Wrap**, **Unwrap**, **ImportKey**, **ExportWrappedKey**, **ManagePolicy**, and **DestroyKey** where supported by KMS/HSM. Overly broad **Decrypt/Unwrap** permissions can let a compromised account obtain DEKs without ever learning raw KEK bytes.

### 8.2. Lifecycle Management

~~~mermaid
flowchart TD
    A["Generate/import appropriate transport key"] --> B["Authenticate parties and assign owner/purpose"]
    B --> C["Distribute/register securely"]
    C --> D["Activate wrap/unwrap permissions"]
    D --> E["Audit every key transfer"]
    E --> F["Rotation due or incident occurs"]
    F --> G["Provision new transport key version"]
    G --> H["Switch new packages to new version"]
    H --> I["Handle legacy keys/packages still depending on old version"]
    I --> J["Disable and destroy when conditions are met"]
~~~

**Rotating a transport key does not automatically rotate every transported DEK.** When changing KEK from **v7** to **v8**, old wrapped DEKs may still need **v7** to unwrap. You may need to **rewrap** DEKs with the new KEK, update key IDs/versions, and test recoverability before destroying v7. Rewrapping replaces the key protecting the DEK, yet **does not change the DEK itself**; if a DEK was compromised, generate a new DEK and plan to re-encrypt data accordingly.

**Revocation/disabling** blocks or restricts transport key usage per policy, yet KEK copies existing in another domain or already-decrypted records remain a risk. **Destruction** must account for historical data, backups, distributed copies, and recovery workflows. For a specific KMS tool, deletion behavior, waiting periods, and reversibility vary by service.

### 8.3. What Should and Should Not Be Audited?

Log: **actor/service identity**, timestamp, **key ID/version**, **Wrap/Unwrap/Import/Export** action, tenant, recipient, transfer ID, request source, outcome, and safe error codes. Never log **KEKs, plaintext DEKs, private keys, passphrases, confidential context fields, or sensitive raw payloads**. Logs must be protected and support request correlation for incident investigation.

## 9. Threat Model: How Can Key Transport Fail?

| Mistake | Consequence | Defense |
|---|---|---|
| Sending plaintext DEK via API, email, logs, or temp files | Key leak even while application data stays encrypted | Wrap/encrypt keys via standard mechanisms; restrict plaintext export and intermediate copies |
| Bootstrapping shared KEK over an insecure channel | Eavesdroppers can unwrap every passing key | Bootstrap KEK via KMS/HSM, authenticated provisioning workflows, or appropriate public-key mechanisms |
| Failing to authenticate recipient public key | DEK encrypted for an attacker | PKI/pinning/trusted channel; verify recipient and key reference |
| Using AES-KW wrappedKey without binding metadata | Package recipient, purpose, tenant, or key ID can be tampered with | Authenticate full container/context via MAC/signature or supporting protocol |
| Re-importing old packages repeatedly | Replay, unauthorized restoration of old key state, policy bypass | Transfer IDs, protocol nonces, expiration windows, idempotency, and anti-replay registry |
| Sharing one transport key across domains without authorization checks | One compromised account affects multiple tenants/systems | Separate domains, purposes, environments, and roles by risk |
| Failing to record transport KEK version | After rotation, unable to identify which key unwraps old records | Persist exact key ID/version per KMS contract |
| Destroying KEK before rewrapping old packages | Unable to recover transported keys, losing data decryption capability | Rewrap, test restore/rollback, controlled deletion process |
| Allowing unrestricted unwrap | Anyone with API access can obtain DEKs even while raw KEK stays safe | Least-privilege IAM, workload identity, quotas, approvals if warranted, audit and alerts |
| Building custom wrapping with AES-ECB or unauthenticated AES-CBC | Keys tampered/swapped, decryption bugs, or side/oracle attacks | Use AES-KW/AES-KWP, AEAD, or standard key blocks; verify the full contract |

Even a **valid TLS connection** still requires application-layer provisioning and authorization policies: if an internal service is compromised, it can send completely valid unwrap requests over HTTPS. Transport protection and **key-usage** access control are complementary layers.

## 10. Scenario Example: Transferring a DEK Between Two KMS Domains

An enterprise operates **KMS-A** for its storage system and **KMS-B** for its analytics system. A DEK must be transferred from domain A to domain B for authorized data processing, while policy forbids transmitting raw DEKs.

**Proposed workflow:**

1. The data owner approves tenant scope, data type, expiration, and **ANALYTICS_DECRYPT** purpose.
2. Both domains mutually authenticate; party B supplies **wrapping/import parameters** from an authenticated source, or both domains have established a shared KEK via a secure mechanism.
3. KMS-A validates export policy, produces a **wrapped DEK** using the exact algorithm, and records transfer ID, source key ID/version, destination recipient, and timestamp.
4. The transfer service sends a package **with all metadata authenticated**, enforcing replay and expiration controls.
5. KMS-B verifies signature/MAC, recipient, tenant, allowed purpose, version, and non-duplicate transfer ID, then unwraps/imports inside its protection boundary; it assigns target key ID and policy.
6. Both sides reconcile audits by transfer ID. When rotating to a new transport key, legacy packages/data are rewrapped or limited unwrap capability is retained until dependencies expire.

If KMS-A **does not support wrapped export** for the source key, this workflow must adapt to actual platform capabilities; never attempt to extract raw keys via debugging, backups, or policy-bypass tricks. When the trust model forbids moving keys, consider having system B invoke authorized operations at A rather than exporting key material.

## 11. Transport Key Design Checklist

1. **Classification:** which is the transport key, which is the transported key, and which is merely metadata?
2. **Algorithm choice:** are AES-KW/KWP, public-key encryption/KEM, or KMS/HSM import/export APIs suitable for the key type and threat model?
3. **Bootstrap:** did both parties obtain protection keys/key pairs from a trusted channel and authenticate the exact recipient?
4. **Permission boundaries:** who can generate, wrap, unwrap, export, import, administer policy, and destroy? Are tenants/environments/purposes separated?
5. **Package protection:** are integrity, source authentication, recipient, key version, purpose attributes, and anti-replay enforced?
6. **Reference storage:** are wrapping algorithm, transport key ID/version, and information needed for decryption/recovery preserved?
7. **Minimizing exposure:** are raw keys kept out of logs, code, CI/CD, temp files, and API responses?
8. **Rotation:** how will legacy wrapped keys be rewrapped or consumed after a KEK change?
9. **Revocation/destruction:** have all dependent packages, historical data, and backups been evaluated?
10. **Auditing:** does every transfer have a transfer ID, actor, target, outcome, and traceability?

### Self-Check Questions

**Question 1.** Party A wraps a DEK using KEK-1 and sends the wrapped DEK to B. Which key is the transport key?

**Answer:** **KEK-1** is the transport key; **DEK** is the transported key; **wrapped DEK** is the protected representation of the DEK.

**Question 2.** Since AES-KW is used, can we trust all **tenant** and **recipientId** fields in the accompanying JSON?

**Answer:** **No.** AES-KW protects the wrapped key value but does not automatically bind external JSON metadata. Package authentication and source/target policy checks are required.

**Question 3.** KMS rotates KEK v2 to v3. Can wrapped DEKs created under v2 automatically be unwrapped by v3?

**Answer:** **No.** You must retain access to KEK v2 to unwrap, or perform a controlled **rewrap** workflow under v3.

**Question 4.** Why isn't ECDH simply described as "sending a transport key"?

**Answer:** ECDH is **key agreement**: parties jointly compute a shared secret from their own private key and the peer's public key, then derive keys; there is no step where one party pre-selects a DEK and encrypts it for transmission per traditional key transport.

**Core Takeaway:** A transport key protects **key material in transit**, while protocol design ensures **the right party, right purpose, right version, and right permissions**. A wrapped key is only one piece of a secure key management workflow; the system also needs authentication, bound metadata, authorization, auditing, and complete rotation/recovery planning.
