# Key Generation in a Cryptographic Module: Creating Key Material Within a Trusted Security Boundary

> **Chapter:** Key generation  
> **Lesson:** Key generation in a cryptographic module  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; combining symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing to protect keys securely.

## 1. Opening Scenario: Why Does Where a Key Is Created Matter?

A payment processing system needs two types of keys:

- **Signing private key** of the `Payment Service`: used to sign payment orders. The enterprise wants the private key to never leave the hardware security boundary.
- **Data Encryption Key (DEK)**: uses AES-GCM to encrypt invoice data in the application. The Java service needs to hold a DEK in memory very briefly for encryption, then store only the wrapped version (wrapped DEK).

There are three approaches that are often mistakenly treated as equivalent:

```text
Option A:
    Java SecureRandom -> generate key on heap -> write to database/plain config

Option B:
    KMS/HSM GenerateKey -> generate and retain key inside the module
    Java only calls Sign/Decrypt/Wrap through a key handle

Option C:
    KMS GenerateDataKey -> generate DEK inside the KMS system
    -> return plaintext DEK + encrypted/wrapped DEK to the application
    -> Java encrypts data using the plaintext DEK
```

**Options B and C do not share the same confidentiality boundary.** With B, a private key or KEK can be generated and **never exported in plaintext** from the device/module per configuration. With C, **the plaintext DEK intentionally enters the application process**, even though it was generated from a trusted random source inside the KMS system.

**Key generation in a cryptographic module** means using a cryptographic component with a clearly defined **boundary, algorithms, random source, key-material management mechanism, and access controls** to generate keys. The goal is to **reduce risk during key generation and exposure of key material**, not merely to call an API named `GenerateKey`.

A system can use a KMS/HSM to protect KEKs and signing keys while using Java/JCA to process DEKs on the client side. What matters is specifying **which key appears where, who is authorized to use it, and what evidence proves those assumptions**.

### Learning Objectives

After this lesson, you can:

1. Distinguish between **cryptographic module**, **HSM**, **KMS**, **TPM**, **JCA provider**, and **software CSPRNG**.
2. Explain **generation**, **derivation**, **import**, **unwrapping**, **key agreement**, and **key transport**.
3. Understand the path **entropy source → DRBG/CSPRNG → key generation → key object/handle**.
4. Identify key attributes such as **sensitive**, **extractable**, **usage**, **key ID**, **lifetime**, and **origin**.
5. Design flows to generate AES/KEK/HMAC/private signing keys for their intended purpose, avoiding unnecessary key export.
6. Read a **Java 17 JCA/JCE example with an explicitly specified provider** and understand the limits of the demo.
7. Distinguish **module-level key generation** from **KMS returning a plaintext DEK** for application use.
8. Build IAM, audit, rotation, incident response, backup/DR, and negative tests for the key generation workflow.
9. Understand how to evaluate **FIPS 140-3/CMVP** claims without confusing "using KMS/HSM" with "everything is certified."

---

## 2. First: What Is a Cryptographic Module?

### 2.1. The Module Boundary Concept

A **cryptographic module** is a combination of hardware, software, or firmware that performs cryptographic functions within a defined **cryptographic boundary**. Depending on the design, the boundary encompasses algorithms, random number generators, internal state, and key handling/storage mechanisms.

At the system level, there are typically these layers:

```mermaid
flowchart LR
    Caller["Java workload / operator"] --> API["API / driver / JCA provider"]
    API --> Module["Cryptographic module boundary"]
    Module --> RNG["Entropy / DRBG"]
    Module --> Key["Key objects / key handles"]
    Key --> Ops["Sign / MAC / Wrap / Decrypt"]
    Module --> Audit["Events / health state"]
```

This diagram is conceptual only. An **entropy source** may reside inside or outside the cryptographic boundary, depending on the module and certification design; an **audit service** may also reside outside the boundary. Do not infer actual placement solely from the diagram.

The **cryptographic boundary** answers: which data and operations belong to the part controlled by design? However, the **system-wide security boundary** also includes the KMS control plane, IAM, network, application hosts, operators, and recovery procedures.

### 2.2. Not Everything Named HSM/KMS Is Equivalent

| Component | Typical Role | What Must Be Verified |
|---|---|---|
| **HSM** (Hardware Security Module) | Dedicated hardware for managing and using keys via secure APIs. | Actual module/firmware, key attributes, policy, tenancy, backup, and supported algorithms. |
| **Cloud KMS** | Key management service and Create/Encrypt/Decrypt/Sign/Rotate APIs. | Where keys reside/are used; key type, service mode, IAM, key origin, and plaintext outputs. |
| **TPM** | Hardware component serving identity, attestation, sealing, and certain platform-specific key tasks. | Algorithms/capabilities, endorsement hierarchy, policy, resource limits; not automatically a general-purpose HSM. |
| **Java JCA/JCE Provider** | Abstraction exposing cryptographic algorithms and operations to Java applications. | Whether the provider executes inside the JVM, via native OS, or actually delegates to a token/HSM. |
| **Software cryptographic module** | Library/software with a defined security boundary. | Build, configuration, approved mode status if required, and where key material resides in RAM. |
| **Secrets Manager** | Stores/distributes secrets according to IAM and lifecycle. | Do not automatically infer that secrets are **generated** inside an HSM or are non-exportable. |

**KMS is a management service layer**; it does not mean every key in KMS is a non-exportable private key or that every client operation executes inside an HSM. You must read the **API semantics** of each key type and provider.

### 2.3. Key Boundaries Must Be Described as Data Flows

For each key type, you must know:

- **Who** requests creation?
- **Which cryptography** generates the key?
- **Where** is the entropy/DRBG source?
- **Where** do the key bytes exist after generation?
- **Can the key be exported** in plaintext or wrapped form?
- **Who** has permission to invoke cryptographic operations?
- **By what mechanism** is the key stored/persisted/backed up?
- **What copies** might logs, crash dumps, and tracing retain?
- **When rotated/disabled/destroyed**, are copies or sessions still outside the module?

A secure architecture does not stop at saying "the key is created in an HSM."

---

## 3. Do Not Confuse Key Generation with Other Ways of Obtaining Keys

### 3.1. Distinct Operations

| Operation | Description | Main Risks |
|---|---|---|
| **Generate key** | Generates new key material from a properly designed cryptographic random mechanism. | Weak entropy, wrong algorithm, wrong scope, unnecessary key export. |
| **Derive key** | Derives from input keying material/secret using a KDF. | Weak IKM, wrong context, lack of purpose separation, weak password. |
| **Import key** | Brings pre-existing key material from outside into a module. | Unknown key source, prior compromise, unprotected import, external copies. |
| **Unwrap key** | Recovers a key wrapped under a wrapping key. | Overly broad unwrap permissions, unbound metadata/AAD, raw key exposure. |
| **Key agreement** | Parties compute a shared secret via a protocol, e.g., authenticated ECDHE. | MITM, replay, wrong identity/transcript, improper ephemeral state storage. |
| **Key transport** | One party generates a key and transfers it to another using a protection mechanism. | Wrong recipient key, missing sender authentication, accepting stale packages. |
| **Rekey / rotate** | Replaces active material or keys according to lifecycle. | Confusing alias cutover with DEK re-encryption, losing ability to decrypt legacy data. |

### 3.2. Generating an RSA Key Inside an HSM vs. Importing an RSA Key into an HSM

**Generate inside module:**

```text
HSM DRBG -> module key generation -> private key object
                                   -> private key handle
```

**Import from application:**

```text
App CSPRNG -> RSA private key in host RAM
            -> import/wrap transport -> HSM key object
```

After import, the object in the HSM may be marked non-extractable depending on provider capabilities. However, the private key previously existed **outside the HSM**. You must not conclude it "was never exposed outside the HSM."

Therefore, the key inventory needs an `origin=GENERATED_IN_MODULE` field distinct from `origin=IMPORTED`, along with substantiated events/attestation or provider metadata.

### 3.3. Derivation Does Not Create Entropy

For example:

```text
weak password -> PBKDF2/Argon2id -> 32-byte KEK
```

A 256-bit KEK **does not mean 256 bits of entropy** if the passphrase is guessable. A password KDF increases guessing cost; it does not replace a CSPRNG when the goal is **generating an independent random key**.

HKDF also requires IKM of suitable quality. Deriving keys inside an HSM cannot fix low-entropy IKM unless the protocol genuinely mixes in an additional secret source that is adequately assured and properly evaluated.

### 3.4. Unwrap Is Not Equivalent to Key Generation

When a system executes:

```text
Unwrap(KEK, wrappedDEK) -> DEK
```

it is **recovering old material**; it does not generate a new DEK. If the DEK was already compromised or generated from a weak seed, unwrapping and rewrapping it under a strong KEK does not make the DEK more secure. To replace the content key, you must **generate a new DEK and re-encrypt the data** within the required scope.

---

## 4. Randomness Source: The First Prerequisite of Key Generation

### 4.1. Entropy Source, Seed, and DRBG

A typical key generation pipeline:

```mermaid
flowchart TB
    E["Evaluated entropy source"] --> H["Health tests / conditioning"]
    H --> Seed["Seed material"]
    Seed --> DRBG["CSPRNG / DRBG instantiate"]
    DRBG --> Gen["Key generation algorithm"]
    Gen --> KO["Key object or plaintext key output per API"]
    Seed -->|"Reseed per design"| DRBG
```

The model **does not require fresh physical entropy for every single key byte**. Once the DRBG is instantiated from a sufficiently high-quality seed and its state is protected, it can produce many unpredictable outputs according to its designed mechanism.

Distinguish among:

- **Entropy source**: a source of unpredictability whose properties must be evaluated.
- **Seed**: input data fed to initialize/update the generator's state.
- **DRBG**: a deterministic cryptographic pseudorandom generator with internal state.
- **Generate**: the process of using output to create a key with the right format and parameters.
- **Reseed**: updating the internal state with fresh seed material when required by mechanism/policy.

### 4.2. Why Random-Looking Output Is Not Enough

A 256-bit key created by:

```text
SHA256(timestamp || processId)
```

may look very random, yet its inputs are predictable. Hashing does not increase source unpredictability. An attacker can search the small seed space and recover the key.

**Do not evaluate an entropy source merely by inspecting hex dumps, 0/1 bit balance, or output statistical tests.** Those tests can detect gross failures, but they do not prove a key is unpredictable under an attack model.

### 4.3. Entropy Starvation and Error States

In newly booted devices, low-variance IoT hardware, cloned VMs, or modules with failed health checks, the seed source may not yet be ready.

A serious cryptographic module may:

- Wait for source initialization to meet requirements.
- Return an error code/health error.
- Block keygen operations per security policy.
- Require a reseed or re-initialization procedure.

**Never work around this by replacing the DRBG with `Random`, a hardcoded seed, or a timestamp just to avoid blocking.**

However, not every `GenerateKey` failure is entropy starvation. Causes also include quota, slot/session limits, permissions, unsupported key size, HSM offline, network timeout, or firmware bugs. Diagnosis must rely on metrics/provider logs rather than guessing from latency.

### 4.4. VM Snapshots and Clones

If two VMs restore from the same PRNG state without proper unique-state/reseed mechanisms, they can emit identical output sequences. That threatens keys, tokens, nonces, or ephemeral secrets.

A separate HSM module can mitigate part of the host-cloning risk, but it does not replace controls over **any key generation paths still running in the application**, **unique key IDs**, and **runtime state** of software using its own CSPRNG.

---

## 5. Generating Each Key Type in a Cryptographic Module

### 5.1. Symmetric Key for AES

AES per FIPS 197 has defined key lengths:

| Variant | Key Length | Bytes |
|---|---:|---:|
| AES-128 | 128 bits | 16 |
| AES-192 | 192 bits | 24 |
| AES-256 | 256 bits | 32 |

When requesting a module to generate an AES key, specify clearly:

```text
algorithm = AES
keySizeBits = 256
purpose = KEY_WRAP or DATA_ENCRYPTION
origin = GENERATED_IN_MODULE
exportPolicy = per purpose
allowedOperations = per key purpose
```

An AES-256 key is not automatically secure if it exists in plaintext in configuration or is used across uncontrolled purposes.

### 5.2. KEK: Key Protecting Other Keys

A **Key Encryption Key (KEK)** is responsible for wrapping/unwrapping one or more DEKs.

For example:

```text
KEK: generated and protected by KMS/HSM
DEK: generated on demand and wrapped under the KEK
Ciphertext: encrypted with the DEK, not directly with the KEK
```

**Prioritize protecting the KEK within a tight scope** because a single KEK may protect many DEKs. With an HSM, you can enforce key attributes restricting export and allowing only wrapping/unwrapping operations under supported mechanisms.

### 5.3. DEK: Two Different Issuance Models

**Model 1 — DEK never leaves the module in plaintext:**

```text
App -> Encrypt(keyHandle, plaintext)
HSM -> ciphertext
```

The app may never hold the raw DEK, but it must send plaintext to the module/API and account for throughput, data locality, network, and algorithm support.

**Model 2 — DEK generated in KMS and returned in plaintext to the app:**

```text
App -> KMS GenerateDataKey
KMS -> plaintext DEK + encrypted DEK
App -> AES-GCM Encrypt(plaintextDEK, applicationData)
App -> store ciphertext + wrapped DEK + metadata
```

In Model 2, **the DEK has entered application memory**. You must limit its lifetime, prohibit logging/dumping the secret, restrict `GenerateDataKey` permissions, protect the key context, and avoid unjustified copies.

Never claim "we use KMS GenerateDataKey so the DEK never leaves the module." That is **false for APIs that return a plaintext data key**.

### 5.4. HMAC Key

An HMAC key requires unpredictable secret material sufficiently strong for the algorithm/model. In an HSM you can:

- Generate a symmetric secret key for HMAC.
- Set allowed operations to `SIGN`/`VERIFY` per the module's MAC API.
- Prohibit export if the application only needs to invoke module `GenerateMac`/`VerifyMac`.
- Use key ID/version and separate across partners/tenants/trust boundaries.

**HMAC-SHA-256** produces a 256-bit digest, but do not infer `hmacKeyBits=256` solely from the algorithm name. The inventory must record the actual key spec.

### 5.5. Private Signing Key

For Ed25519, ECDSA, RSA-PSS:

```text
Inside cryptographic module:
    GenerateKeyPair(...)
    private key: module object/handle
    public key: can be distributed via PKI/trust registry
    Sign(data digest/transcript): authorized API
```

The private key should not be exported in plaintext if policy requires it. The public key can usually be shared publicly, **but must be bound to an authenticated identity**; anyone can generate a key pair and sign.

For a signature to provide traceability/non-repudiation value, you must verify **the requester's Sign permissions, approval evidence, timestamp, signed payload, PKI, and audit**, not merely non-exportability.

### 5.6. ECDH/X25519 Keys and Ephemeral Secrets

A party may need an ephemeral key pair for an authenticated key agreement session. A cryptographic module can perform key pair generation/agreement if the provider supports it.

Check:

- Is the ephemeral private key kept inside the module or exported to the JVM?
- Is the shared secret returned externally or only usable for internal `DeriveKey`?
- Is the public key authenticated in the transcript with the peer identity?
- Are replay protection and key confirmation enforced?
- What is the usage lifetime/retirement policy for the session key?

Generating an X25519 keypair in an HSM **does not by itself create a secure protocol** if the transcript, identities, and freshness are not authenticated.

### 5.7. RSA Key Parameters

An example policy may require `RSA-3072` for new signing keys in a given context. However, the security level also depends on **padding** (e.g., RSA-PSS for signatures), hash, public exponent, generation source, and private key protection.

An RSA-3072 modulus **does not provide 3072 bits of security strength**; its classical security strength is approximately 128 bits according to commonly used reference tables. An inventory must distinguish key length from security strength.

---

## 6. Key Attributes: Determining Whether a Key Can Escape the Module

An HSM/cryptographic provider can assign attributes to a key object at generation time. Representation depends on the API. In PKCS#11, common attribute names include:

| PKCS#11 Attribute | Conceptual Meaning | Notes |
|---|---|---|
| `CKA_CLASS` | Object class, e.g., secret/private/public key. | Must be combined with key type and usage. |
| `CKA_KEY_TYPE` | Key algorithm type, e.g., AES/RSA. | Insufficient by itself for key usage policy. |
| `CKA_TOKEN` | Whether the object persists on the token or is session-scoped per API. | Exact persistence depends on module/provider. |
| `CKA_SENSITIVE` | Key material must be protected against disclosure through appropriate APIs. | Does not mean all copy paths are impossible. |
| `CKA_EXTRACTABLE` | Whether the key may be exported/wrapped per module capability. | Verify actual behavior/provider policy; do not rely solely on a label name. |
| `CKA_ENCRYPT`, `CKA_DECRYPT` | Permission to apply encryption/decryption operations. | Does not replace caller IAM. |
| `CKA_SIGN`, `CKA_VERIFY` | Key is allowed for signing/MAC or verification per mechanism. | Requires authorization/principal checks. |
| `CKA_WRAP`, `CKA_UNWRAP` | Capability to wrap/unwrap key objects. | Key exposure risk via improperly designed wrap mechanisms. |
| `CKA_DERIVE` | Allows using the key as derivation input. | Key separation and KDF context still matter. |
| `CKA_ID`, `CKA_LABEL` | Object reference/label. | **Not secrets** and must not be used as proof of authorization. |
| `CKA_ALWAYS_SENSITIVE`, `CKA_NEVER_EXTRACTABLE` | Attributes reflecting sensitive/non-extractable history per PKCS#11 semantics. | Meaningful when accurately reported by module/provider, but do not prove provenance outside the module. |

### 6.1. Sensitive and Non-Extractable Do Not Mean the Same Thing

A key may be protected from direct reading while still being allowed to be **wrapped/exported in protected form**. A non-extractable key per policy restricts extracting material via extraction mechanisms. Depending on the provider, these two attributes and object-creation rules differ.

**Do not infer:**

```text
Key is sensitive -> definitely cannot be exported
Key is non-extractable -> nobody can abuse the key
```

An attacker who compromises a credential with `Sign` permission can request signatures on unauthorized messages without ever extracting the private key.

### 6.2. Usage Flags Must Be Set at Generation Time

In some modules, key attributes are locked or restricted from modification after the key object is created. Therefore, key creation must bind:

```text
key purpose: SIGNING
privateKey operations: SIGN
publicKey operations: VERIFY
exportable: false per policy
```

Do not generate a key with broad permissions and "fix it later" in a non-transactional step, as this can create an exposure window or leave post-processing undone.

### 6.3. Is `getEncoded() == null` Sufficient Proof of Non-Exportability?

**No.** In Java, a `Key` object returned by a provider may have no encoding or may not support exporting raw key bytes. However, **`getEncoded()` returning `null` is not an independent certificate** that the device has disabled all export paths or that no copy ever existed outside the module.

You must verify using:

- Actual provider/HSM key attributes.
- Export/wrap policies and permissions.
- Key origin/generation audit.
- Module security policy and security testing.
- Host/client trust boundary and access rights.

### 6.4. A Key Handle Is Not a Secret

A key handle, resource URI, or `CKA_LABEL` may leak into logs without directly exposing key bytes. Still, it can reveal architecture, tenant, or purpose, and can be exploited in a confused-deputy attack if a service lets clients choose arbitrary handles.

The server must resolve **principal + tenant + purpose → approved immutable key ID/handle**, never trusting a handle supplied directly by the caller.

---

## 7. In KMS/HSM: What Should a Secure Key Generation Flow Look Like?

### 7.1. Ordered Steps

```mermaid
sequenceDiagram
    participant App as Caller / Provisioning service
    participant Auth as IAM / Approval
    participant KMS as KMS/HSM
    participant Inv as Key inventory
    participant Audit as Audit sink
    App->>Auth: Request GenerateKey(spec, purpose, owner)
    Auth-->>App: Permitted principal + scope
    App->>KMS: GenerateKey/GenerateKeyPair + attributes
    Note over KMS: Module DRBG + keygen + key object
    KMS-->>App: Key handle / public key / metadata
    App->>KMS: Read-only DescribeKey/attributes
    KMS-->>App: Algorithm, size, usage, export policy, origin
    App->>Inv: Persist immutable key ID/version + policy
    KMS-->>Audit: CreateKey event + principal/result
    App-->>Audit: Approval + inventory correlation
```

This is a business workflow model, not a single standard API. HSMs/PKCS#11/KMS systems have **different commands, capabilities, persistence semantics, and parameters**.

### 7.2. Pre-Generation Checks

Before generating:

1. Authenticate the request principal and workload.
2. Check `environment` (dev/stg/prod) and account/region/tenant.
3. Validate `owner`, `purpose`, `algorithm`, `parameterSet`, and `keyLengthBits`.
4. Determine whether the key must be **non-exportable** or whether plaintext output is permitted.
5. Determine key state/lifecycle/cryptoperiod/rotation owner.
6. Check quotas, naming reservations, and key ID uniqueness.
7. Verify Create/Generate permissions in KMS/HSM and approvals if required.
8. Select the approved provider/module/firmware.

**Never allow a user to supply an arbitrary `kmsKeyId` string and have a privileged service create/use a key outside their boundary.**

### 7.3. Post-Generation Metadata Reconciliation

An API returning success is not enough to conclude all attributes are correct. Verify:

```text
algorithm, parameter set, key length
key usage / allowed operations
key class and key origin
non-exportable policy / module key attributes
immutable key ID, material version
owner, environment, tenant scope
createdAt, policyVersion, audit reference
```

For non-exportable HSM keys, use the **metadata API** to inspect rather than attempting to export raw key bytes. When testing export prohibition, do so on a test key using a safe, vendor-supported method.

### 7.4. Idempotency and Partial Failures

An operational hazard:

```text
Provisioning -> HSM: GenerateKey
HSM successfully creates key-42
Network timeout before provisioning receives the response
Provisioning retries -> generates another key-43
```

Without reconciliation, key-42 can become an **orphaned key** with no owner, rotation policy, or inventory entry.

Solutions depending on the API:

- Idempotency token or request ID when supported.
- Provisioning state machine: `REQUESTED`, `CREATED`, `VERIFIED`, `ACTIVE`.
- Reconcile using resource IDs, audit events, or trusted key labels/metadata.
- Do not blindly retry key creation.
- Maintain a cleanup workflow for orphaned keys **only after** proving no dependencies remain.

### 7.5. Recording Key Origin

Example metadata:

```json
{
  "keyId": "hsm-key-0a91",
  "keyVersion": "v1",
  "purpose": "DIGITAL_SIGNATURE",
  "algorithm": "RSA-PSS",
  "parameterSet": "RSA-3072",
  "origin": "GENERATED_IN_MODULE",
  "exportPolicy": "NON_EXPORTABLE",
  "owner": "payment-signing-service",
  "environment": "prod",
  "state": "ACTIVE",
  "sourceRef": "hsm://example/partition/key-0a91",
  "createdAt": "2026-11-28T00:00:00Z",
  "policyVersion": "crypto-key-policy-example-v1"
}
```

This is **illustrative metadata**, not a real provider API description. Never record raw private keys, seeds, passphrases, DEKs, or HMAC secrets in inventory.

---

## 8. FIPS 140-3, CMVP, and Approved Mode: Understanding the Assurance Level

### 8.1. What Does FIPS 140-3 Evaluate?

**FIPS 140-3** is a security requirements standard for cryptographic modules, with evaluation and certificate issuance under an appropriate program (such as NIST CMVP).

The evaluated target typically covers a **specific module in a specific configuration/version**, its algorithms, services, key protection mechanisms, and the constraints stated in the module's **Security Policy**.

Do not claim:

```text
Application uses KMS -> entire application is FIPS 140-3 compliant
Vendor HSM was certified once
  -> every firmware version and every API call is valid
```

You must check the certificate, Security Policy, module version, operating mode, approved algorithms, and actual boundary scope.

### 8.2. The Module Security Policy Matters More Than Marketing Labels

An evaluation checklist should cover:

| Item | Question |
|---|---|
| **Module identifier** | Which module, which version, which certificate? |
| **Boundary** | Which components lie inside the cryptographic boundary? |
| **Mode** | How is approved mode enabled / how are its conditions satisfied? |
| **Algorithm services** | Which keygen, signing, RNG, and wrap/unwrap services are permitted in mode? |
| **Entropy/DRBG** | How are seed/DRBG mechanisms and health requirements described? |
| **Key handling** | How do key export/import, zeroization, and roles/identities work? |
| **Environment** | On which firmware, hardware, and OS/provider configurations is it supported? |
| **Operational constraints** | Are there self-tests, error states, dependencies, or special conditions? |

**System compliance** also requires the application to use the module properly. For example, software that generates a DEK from a timestamp and merely wraps it under an HSM KEK still introduces a weakness **outside the boundary**.

### 8.3. Related Standards

- **FIPS 140-3:** security requirements for cryptographic modules.
- **NIST SP 800-90A:** DRBG designs.
- **NIST SP 800-90B:** entropy source evaluation.
- **NIST SP 800-90C:** random bit generator constructions combining entropy sources and generation mechanisms.
- **NIST SP 800-133:** recommendations for cryptographic key generation.
- **NIST SP 800-57:** key lifecycle, purpose, cryptoperiod, and security strength.

**Do not infer that a module/DRBG combination is validated** solely because it uses algorithms named in these standards. When compliance is mandatory, verify the certificate/scope of the actual configuration.

---

## 9. Java 17: JCA/JCE Is an Abstraction, Not Proof That a Key Resides in an HSM

### 9.1. The Provider Determines the Execution Path

Java provides interfaces:

```java
KeyGenerator.getInstance("AES");
KeyPairGenerator.getInstance("RSA");
Signature.getInstance("SHA256withRSA");
Cipher.getInstance("AES/GCM/NoPadding");
```

If called as above **without specifying a provider**, JCA selects a provider according to runtime configuration. In many common configurations, key material may be generated/held in software.

To work with an HSM through JCA, configure an appropriate provider (such as a supported PKCS#11-based provider on the runtime), verify the provider's algorithms, and use **explicit provider selection** on mandatory code paths.

**Do not equate** a Java API call with a "generated in module" guarantee. You must know where the provider executes operations, object classes/key attributes, and how it connects to the module.

### 9.2. Software `SecureRandom` Can Be Very Appropriate, But Is Not Equivalent to an HSM

For example:

```java
SecureRandom rng = new SecureRandom();
byte[] dek = new byte[32];
rng.nextBytes(dek);
```

This can be a standard way to use a CSPRNG to generate key material inside the JVM under an acceptable policy, **not proof that the key was generated inside an HSM**.

If a non-exportable key is required, generating a byte array on the heap from the start **fails the requirement**. Conversely, a DEK needed for high-speed application-level data encryption may intentionally be issued in plaintext via KMS and protected by runtime policy.

### 9.3. SunPKCS11 Is an Adapter, Not a Meaningful Module Name by Itself

In a Java environment with a configured PKCS#11 provider, the provider name may include a configuration-specific suffix. For example:

```text
SunPKCS11-MyTestToken
```

This only illustrates naming conventions. Actual provider names and supported capabilities are determined by the running system.

**Do not call `Security.getProvider("SunPKCS11")` and assume it is bound to a production HSM.** You must select the exact configured, vendor-supported provider and verify module status.

---

## 10. Java 17: Key Generation Example with an Explicitly Specified Provider

The following program is **intended only for authorized test tokens/modules** and illustrates **explicit provider selection**. It can create real key objects on the provider, consume quota/sessions, and require authorization; therefore, do not run it on a production HSM without a plan.

Objectives:

1. Select the provider by an **operator-approved** configured name.
2. Verify the provider exposes `KeyGenerator.AES` and `KeyPairGenerator.RSA` services.
3. Request AES-256 and RSA-3072 through the provider.
4. Record **non-sensitive** metadata from the result.
5. Do not call `getEncoded()` to read key bytes and do not log private keys.
6. Emphasize: **Java APIs do not verify all non-exportable attributes**; you must still inspect HSM metadata/attributes.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Provider;
import java.security.Security;
import java.security.interfaces.RSAPublicKey;

import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class ModuleBackedKeyGenerationDemo {

    private ModuleBackedKeyGenerationDemo() {}

    public static void main(String[] args)
            throws GeneralSecurityException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass the exact configured, approved provider name");
        }

        // Operator-configured name; do not take from arbitrary client input.
        String configuredProviderName = args[0];
        Provider provider = Security.getProvider(configuredProviderName);

        if (provider == null) {
            throw new IllegalStateException(
                    "Approved crypto provider was not registered");
        }

        if (provider.getService("KeyGenerator", "AES") == null
                || provider.getService("KeyPairGenerator", "RSA") == null) {
            throw new IllegalStateException(
                    "Provider lacks required key generation services");
        }

        // Example AES keygen in the selected provider.
        KeyGenerator aes = KeyGenerator.getInstance("AES", provider);
        aes.init(256);
        SecretKey secretKey = aes.generateKey();

        // Print only non-sensitive metadata.
        System.out.println(
                "Provider: " + provider.getName());
        System.out.println(
                "AES requested bits: 256");
        System.out.println(
                "AES algorithm: " + secretKey.getAlgorithm());

        // Example RSA keygen: inspect modulus only via the PUBLIC key.
        KeyPairGenerator rsa =
                KeyPairGenerator.getInstance("RSA", provider);
        rsa.initialize(3072);
        KeyPair pair = rsa.generateKeyPair();

        RSAPublicKey publicKey =
                (RSAPublicKey) pair.getPublic();
        System.out.println(
                "RSA modulus bits: "
                + publicKey.getModulus().bitLength());

        // DO NOT print secretKey.getEncoded().
        // DO NOT print pair.getPrivate().getEncoded().
        // Do not conclude non-exportable solely from this output.
        // Read back CKA_* / keySpec / origin through a trusted API.
    }
}
```

### 10.1. Interpreting the Output

Expected example output if the provider fully supports it:

```text
Provider: SunPKCS11-MyTestToken
AES requested bits: 256
AES algorithm: AES
RSA modulus bits: 3072
```

This output **is not a report of a live test run**; it depends on token/PKCS#11/JDK configuration, session permissions, algorithms, and firmware.

**What the program demonstrates:** JCA was instructed to execute keygen operations through the **selected provider** and can obtain public key metadata.

**What it does not prove:**

- That the provider actually connects to the approved HSM/firmware.
- That the key object has `CKA_EXTRACTABLE=false`.
- That the private key never appeared on the host when the module uses a different software model.
- That FIPS certification or approved mode is valid.
- That key persistence, key version/label, and rotation are properly configured.
- That all key-usage operations are also routed to the same provider.
- That IAM/tenant authorization is actually narrow enough.

### 10.2. Why Not Pass an Arbitrary `SecureRandom` into Keygen?

Some JCA APIs accept a `SecureRandom` parameter. However, if the requirement is **generation inside a cryptographic module using its internal RNG**, you must verify provider semantics. Passing a host `SecureRandom` into `KeyPairGenerator.initialize(...)` **neither proves** the module used a host seed nor proves **it did not use** a host seed.

The example above omits an RNG argument because its goal is to illustrate provider-backed keygen, **yet you must still verify against the provider's Security Policy and documentation**. Do not guess solely from Java method signatures.

### 10.3. Creating a Key Does Not Guarantee Persistent Key Storage

An HSM/PKCS#11 provider may create a **session object** or a **token object** depending on attributes/configuration. Some objects exist only for the session; others are persisted and require labels/IDs/cleanup.

When the requirement is "create a long-lived signing key," verify:

- The key object survives logout/restart per policy.
- Stable handle/key ID and registry mapping.
- Non-exportable and usage attributes.
- Appropriate backup/recovery mechanisms if allowed.
- That the private key is not exposed during provisioning.

The JCA snippet above **does not perform these checks automatically**.

### 10.4. What If the Token/Provider Does Not Support the Algorithm?

Never silently fall back from an HSM provider to a software provider for a private key required to be non-exportable. **Fail closed** and return a clear configuration error.

For certain workloads, policy may allow a software provider/CSPRNG for ephemeral keys or DEKs; that must be an **explicit design decision**, never an unintended fallback when the HSM is offline.

---

## 11. Java 17: Validating Key Generation Requests Before Calling the Module

Provisioning software can use a provider-independent policy guard. The example below illustrates:

- Accepting only **defined purposes**.
- Production signing keys must **not export raw private keys** per policy.
- AES DEKs/KEKs are handled differently from RSA signing keys.
- The principal must be authorized to generate for the tenant, environment, and operation.
- Decisions carry a **reason code** for testing and auditing.

This is a **policy demo**, not a universal cryptographic rule set for every organization.

```java
import java.util.Objects;
import java.util.Set;

public final class KeyGenerationPolicyDemo {

    enum Purpose {
        DATA_ENCRYPTION,
        KEY_WRAP,
        DIGITAL_SIGNATURE,
        MESSAGE_AUTH
    }

    record Principal(
            String id,
            String tenantId,
            String environment,
            Set<Purpose> allowedPurposes) {
        Principal {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(environment);
            allowedPurposes = Set.copyOf(allowedPurposes);
        }
    }

    record GenerationRequest(
            String tenantId,
            String environment,
            Purpose purpose,
            String algorithm,
            int keyBits,
            boolean exportablePlaintext) {}

    record Decision(boolean allowed, String reason) {
        static Decision permit() {
            return new Decision(true, "ALLOW");
        }
        static Decision deny(String reason) {
            return new Decision(false, reason);
        }
    }

    static Decision validate(
            Principal principal,
            GenerationRequest request,
            String authenticatedTenant,
            String trustedEnvironment) {

        if (principal == null || request == null
                || request.purpose() == null
                || request.algorithm() == null) {
            return Decision.deny("INVALID_REQUEST");
        }

        if (!principal.tenantId().equals(authenticatedTenant)
                || !request.tenantId().equals(authenticatedTenant)) {
            return Decision.deny("TENANT_MISMATCH");
        }

        if (!principal.environment().equals(trustedEnvironment)
                || !request.environment().equals(trustedEnvironment)) {
            return Decision.deny("ENVIRONMENT_MISMATCH");
        }

        if (!principal.allowedPurposes().contains(request.purpose())) {
            return Decision.deny("PURPOSE_NOT_GRANTED");
        }

        return switch (request.purpose()) {
            case DATA_ENCRYPTION ->
                    request.algorithm().equals("AES")
                    && (request.keyBits() == 128
                        || request.keyBits() == 256)
                    ? Decision.permit()
                    : Decision.deny("DEK_ALGORITHM_POLICY");

            case KEY_WRAP ->
                    !request.exportablePlaintext()
                    && request.algorithm().equals("AES")
                    && request.keyBits() == 256
                    ? Decision.permit()
                    : Decision.deny("KEK_NON_EXPORTABLE_REQUIRED");

            case DIGITAL_SIGNATURE ->
                    !request.exportablePlaintext()
                    && request.algorithm().equals("RSA-PSS")
                    && request.keyBits() >= 3072
                    ? Decision.permit()
                    : Decision.deny("SIGNING_KEY_POLICY");

            case MESSAGE_AUTH ->
                    !request.exportablePlaintext()
                    && request.algorithm().equals("HmacSHA256")
                    && request.keyBits() >= 256
                    ? Decision.permit()
                    : Decision.deny("HMAC_KEY_POLICY");
        };
    }

    public static void main(String[] args) {
        Principal paymentService = new Principal(
                "payment-service", "merchant-a", "prod",
                Set.of(Purpose.DATA_ENCRYPTION, Purpose.KEY_WRAP));

        GenerationRequest goodKek = new GenerationRequest(
                "merchant-a", "prod", Purpose.KEY_WRAP,
                "AES", 256, false);
        GenerationRequest badKek = new GenerationRequest(
                "merchant-a", "prod", Purpose.KEY_WRAP,
                "AES", 256, true);
        GenerationRequest anotherTenant = new GenerationRequest(
                "merchant-b", "prod", Purpose.KEY_WRAP,
                "AES", 256, false);

        System.out.println(validate(
                paymentService, goodKek, "merchant-a", "prod").reason());
        System.out.println(validate(
                paymentService, badKek, "merchant-a", "prod").reason());
        System.out.println(validate(
                paymentService, anotherTenant, "merchant-a", "prod").reason());
    }
}
```

### 11.1. Expected Output

```text
ALLOW
KEK_NON_EXPORTABLE_REQUIRED
TENANT_MISMATCH
```

### 11.2. Important Limitations

An `ALLOW` result **does not mean** the module actually created a secure key. This guard only confirms the request **matches application policy**.

When issuing the command:

1. KMS/HSM IAM must independently verify the principal and grants.
2. Create the key with **actual attributes** matching `exportPolicy`, usage, and persistence.
3. Read back metadata after creation and verify it.
4. Record key ID/version, owner, purpose, and origin in inventory.
5. Audit the request/result without logging raw keys.
6. If metadata is wrong, **do not activate**; handle the object per runbook.

The example uses RSA-PSS `keyBits>=3072` to illustrate a lesson-level rule. In practice, you must whitelist algorithms/parameter sets per current standards; not every arbitrarily larger key is automatically allowed and unbounded key sizes should not be permitted. Policy must also define OAEP/PSS parameters, cryptoperiods, and approved modes.

---

## 12. Generating a KEK in an HSM and Using Envelope Encryption

### 12.1. Standard Flow

```mermaid
sequenceDiagram
    participant A as Java application
    participant K as KMS/HSM
    participant DB as Database
    A->>K: GenerateDataKey under KEK keyId/context
    K-->>A: Plaintext DEK + Wrapped DEK
    Note over A: Plaintext DEK resides in app memory
    Note over A: AES-GCM encrypt(payload, DEK, nonce, AAD)
    A->>DB: Ciphertext + nonce + tag + wrappedDEK + keyRef
    Note over A: Drop references/best-effort zeroize DEK
    A->>K: On decrypt: unwrap per IAM/context
    K-->>A: Plaintext DEK if API returns plaintext
    A->>DB: Read ciphertext and metadata
    Note over A: AES-GCM decrypt + verify tag
```

**Not every KMS has the same `GenerateDataKey` API or return shape.** The diagram reflects a common API class that can return both plaintext and wrapped data keys.

### 12.2. Security Boundaries

| Material | Where? | What Protects It? |
|---|---|---|
| **KEK** | Inside KMS/HSM or per service model. | Key policy, cryptographic module, IAM, audit, cryptoperiod. |
| **Plaintext DEK** | Inside the application at time of use, if the API returns plaintext. | Workload isolation, memory hygiene, least privilege, no logs/dumps. |
| **Wrapped DEK** | Database/object storage alongside ciphertext. | Confidentiality and integrity of the wrapping mechanism, key reference/context. |
| **Ciphertext** | Storage/backups. | AEAD and key management, version, nonce, AAD. |
| **Metadata** | Application DB/inventory. | Integrity, authorization, anti-rollback when needed. |

Common pitfall: just because the KEK is non-exportable does not mean **the DEK cannot be exposed from the Java process**. For highly sensitive data, evaluate the application memory threat model and consider server-side cryptographic operations if appropriate.

### 12.3. Never Store Raw DEKs Alongside Ciphertext

Wrong:

```json
{
  "ciphertext": "...",
  "rawDekBase64": "...",
  "nonce": "..."
}
```

Right in principle:

```json
{
  "ciphertext": "...",
  "wrappedDek": "...",
  "wrappingKeyId": "immutable-key-id-or-version",
  "nonce": "...",
  "aeadAlgorithm": "AES-256-GCM",
  "aadVersion": 2
}
```

This JSON is illustrative only. You must design actual **serialization versioning, tag, AAD, nonce uniqueness**, and error handling.

### 12.4. AAD and Encryption Context

For multi-tenant applications, AAD can bind:

```text
protocolVersion
tenantId
objectId
purpose
keyMaterialVersion
```

Values must come from **authenticated/authorized context**, not purely from client input. KMS encryption context, if supported, must likewise have proper canonicalization/authorization.

Encryption context helps bind the wrapper to metadata, but **does not replace** IAM or application-level tenant/resource checks.

### 12.5. AES-GCM Nonces Must Still Be Unique

Even when a DEK is generated in a cryptographic module, reusing an AES-GCM nonce under the same DEK can break security.

You need:

- An appropriate nonce strategy (96-bit random with usage limits or managed counters).
- No nonce collisions under the same key across multiple instances/restarts.
- Appropriate key usage limits and rotation.
- AAD and authentication tag stored in the record.
- Replay/rollback handling at the protocol/storage layer if needed.

**A good DEK source does not fix nonce or replay bugs.**

---

## 13. KMS `GenerateDataKey` vs. HSM `GenerateKey`: Do Not Equate Them

### 13.1. Comparing Three Models

| Model | Generation Location | Plaintext Key in App? | Typical Use |
|---|---|---|---|
| **HSM GenerateKey non-extractable** | Module/HSM | Not through normal APIs per policy/attributes. | KEK, long-term signing key, MAC key with in-HSM operations. |
| **KMS GenerateDataKey returning plaintext** | KMS service/module per provider architecture | **Yes**, API returns plaintext DEK. | Client-side envelope encryption. |
| **Java KeyGenerator software** | JVM/software provider | **Yes, or accessible in process/provider** per implementation. | Ephemeral DEKs and policy-permitted cases. |

**Do not rely on the name "GenerateKey" to infer key output.** Always read the API contract and actual `exportable` state.

### 13.2. APIs with an Option Not to Return a Plaintext DEK

Some KMS systems provide an API or mode to generate a data key **returning only the wrapped/encrypted key**, suitable when plaintext will be handled by another processor or kept confidential until actually needed.

However, **data-key ciphertext alone does not let the application encrypt payloads** unless the application has an authorized path to use/unwrap the key. Design the entire data flow rather than calling a "without plaintext" API and assuming the data is automatically protected.

### 13.3. A Non-Exportable Key Can Still Be Abused via Operations

An attacker who compromises a workload with `Sign` permission can sign unauthorized data using the HSM key, even without extracting the private key.

Therefore:

```text
Non-exportability -> reduces material extraction risk.
IAM/authorization -> restricts who, which operation, which data.
Audit/approval     -> detects and controls abuse.
```

These three control groups complement one another.

---

## 14. IAM, Attestation, Approval, and Access Control

### 14.1. Least Privilege by Key Purpose

| Role | May Need | Should Not Be Granted by Default |
|---|---|---|
| **Key Provisioner** | Create keys per spec/approval; read metadata. | Cross-tenant `Decrypt` or raw key export. |
| **Signing Workload** | `Sign` on permitted key ID for specific purpose. | `Decrypt` financial data, change key policy, destroy. |
| **Data Writer** | `GenerateDataKey` or encrypt under permitted KEK. | `ScheduleDeletion`, `ExportKey`, Sign with CA key. |
| **Data Reader** | `Decrypt/Unwrap` for authorized tenant/object per policy. | Access to all cross-tenant keys. |
| **Key Administrator** | Rotate/disable and lifecycle per workflow. | Implicit reading of application plaintext. |
| **Auditor** | Read audit/key metadata and compliance evidence. | Decrypt, Sign, export keys, modify logs. |
| **Recovery Operator** | Recovery within approved windows. | Permanent standing self-approval for all operations. |

### 14.2. Segregation of Duties

High-risk actions may require two people / independent approvals:

- Modifying organization-level KEK key policies/grants.
- Import/BYOK or changing recovery credentials.
- Generating broad-scope root/signing keys.
- Exporting keys in permitted environments.
- Restoring or permanently destroying private keys or KEKs that still have dependencies.

**Distinguish two independent approvals from two clicks by the same principal.**

### 14.3. Attestation Must Be Understood Accurately

Some devices/systems can provide attestation evidence regarding key origin or environment. However, attestation **has a specific scope**:

- It can prove which device/state a key is bound to.
- It does not by itself prove that the end user is actually authorized.
- It does not prove every application ciphertext is secure.
- You must verify the evidence chain, challenge freshness, Security Policy, and algorithms.

Never treat an application-written `"origin": "HSM"` string as attestation evidence.

### 14.4. Do Not Let Clients Arbitrarily Choose Key Handles

Wrong:

```java
// Do not accept a privileged resource ID claimed by the client.
kms.sign(request.getKeyId(), request.getMessage());
```

Required:

1. Authenticate the principal.
2. Determine tenant, environment, and purpose server-side.
3. Resolve the logical name via a trusted registry.
4. Check allowed operations and key state.
5. Call KMS on the authorized immutable key ID/resource.
6. Audit the key ID/version and request correlation.

This mitigates **confused deputy** attacks when a backend holds broader KMS permissions than the requester.

---

## 15. Key Inventory: Proving Where a Key Was Generated

### 15.1. Minimum Metadata Schema

A record should contain:

| Field | Meaning |
|---|---|
| `logicalName` | Logical role name, stable across rotations. |
| `keyId`, `materialVersion` | Immutable identifier of the key object/material. |
| `algorithm`, `parameterSet` | AES-256, RSA-3072, Ed25519, or appropriate named set. |
| `lengthKind`, `keyLengthBits` | Distinguishes AES bits, RSA modulus, EC group; never measure PEM length. |
| `keyPurpose` | DEK, KEK, HMAC, signing, key agreement. |
| `origin` | `GENERATED_IN_MODULE`, `IMPORTED`, `DERIVED`, `APPLICATION_GENERATED`. |
| `moduleRef`, `providerVersion` | Actual module/provider and approved configuration. |
| `exportPolicy`, `usageAttributes` | Non-exportable, Sign/Wrap/Decrypt/Derive, per capability. |
| `environment`, `tenantScope`, `owner` | Trust boundary and accountability. |
| `createdAt`, `activateAt`, `rotateBy` | Lifecycle and cryptoperiod. |
| `keyState` | ACTIVE, DECRYPT_ONLY, DISABLED, DESTROY_PENDING, DESTROYED. |
| `auditRef` | Correlation with GenerateKey command/approval. |
| `policyVersion`, `lastVerifiedAt` | Rules and reconciliation timestamp. |

**Never store raw keys, private keys, seeds, or passphrases in inventory.**

### 15.2. Source of Truth and Metadata Consistency

If an app declares:

```text
origin=GENERATED_IN_MODULE
exportPolicy=NON_EXPORTABLE
```

yet HSM metadata shows the object was imported or is extractable, the system must raise a **drift/conflict** alert rather than silently overwriting the report to look clean.

Prefer evidence from a trusted provider along with **provenance evidence** when needed; an internal database flag does not replace actual module guarantees.

### 15.3. Externally Generated Keys Still Need Inventory

Not every key must live inside KMS. For example, ephemeral X25519 keys or DEKs created with policy-permitted software CSPRNG still need:

- Algorithm/size/parameter set.
- Origin/source and crypto library/provider.
- Purpose, scope, and usage lifetime.
- Key ID/reference when data is persisted.
- Lifecycle/audit proportional to risk.

An inventory listing only HSM keys can miss **a large share of actual DEKs** in envelope encryption.

---

## 16. Rotation and Key Lifecycle After Generation

### 16.1. Main States

```mermaid
flowchart LR
    Generate["GENERATED"] --> Activate["ACTIVE"]
    Activate --> Retire["DECRYPT_ONLY / VERIFY_ONLY"]
    Retire --> Disable["DISABLED"]
    Disable --> Destroy["DESTROYED"]
    Activate -->|"Incident"| Revoke["REVOKED / COMPROMISED"]
    Revoke --> Destroy
```

This is an illustrative state model. Real KMS/HSM systems have different states, recovery options, and deletion waiting periods. Transitioning to `DESTROYED` requires checking for dependent data and evidence.

### 16.2. KEK Rotation

If KEK-v3 protects many DEKs and KEK-v4 is generated inside the module:

```text
DEK remains unchanged
wrappedDEK_v3 -> unwrap/rewrap -> wrappedDEK_v4
content ciphertext can remain unchanged
```

It **may** be unnecessary to re-encrypt content if the DEK is still secure and rewrapping is done properly. However, key origin, access controls, AAD, version metadata, backups, and old wrapped copies must still be managed.

### 16.3. DEK Rotation

If the old DEK is compromised or violates policy:

```text
DEK_old -> DEK_new (CSPRNG/KMS approved)
decrypt old ciphertext -> re-encrypt under DEK_new
```

**Rewrapping the same old DEK does not fix compromise or weak DEK entropy.** You must re-encrypt affected data within scope and inspect backup/snapshot copies.

### 16.4. Signing Key Rotation

When generating a new private signing key:

- Register the immutable key ID/version and corresponding public key.
- If certificates are used, issue and verify the certificate/chain properly.
- Switch new signing operations to the new key per policy.
- Retain the ability to verify historical evidence per retention policy.
- Do not let untrusted requests select arbitrary public keys via `kid`.
- On compromise, evaluate trust in previously issued signatures, audit logs, and timestamps.

### 16.5. Destruction and Zeroization

`Destroy` inside a module does not automatically delete **copies outside the module** if the key was previously exported/imported, backed up, or existed as a plaintext DEK on a host.

Distinguish:

- Deleting/zeroizing the key object inside the module using supported mechanisms.
- Destroying key versions and material on replicas/HA nodes per policy.
- Clearing application caches and limiting memory exposure.
- Handling wrapped copies/backups and key dependencies.
- Retaining governance/audit evidence per retention periods.

In Java, `Arrays.fill()` is **best effort for a specific byte array**, with no guarantee that every copy created by the JVM/provider/GC is erased. For strict zeroization requirements, examine the HSM/module's security boundary and mechanisms.

---

## 17. Backup, High Availability, and Disaster Recovery

### 17.1. What Does Non-Exportable Mean for Backup?

A non-exportable private key cannot be exported in plaintext via normal APIs, yet an HSM system may still offer a **dedicated, properly protected backup/replication mechanism** (depending on type, policy, and vendor).

Therefore, ask:

- Is backup permitted by security policy?
- In what form is the key replicated?
- What quorum/authorization governs backup and restore?
- Does a restore preserve the **key ID/version** or exact mapping?
- Does the backup include key attributes/policies or only material?
- Can restore cause state replay/rollback or resurrect old permissions?

**Do not assume non-exportable means unrecoverable**, nor assume every HSM provides secure backup by default.

### 17.2. Do Not Create an Uncontrolled "Second Root Key"

For DR, some teams export a raw KEK and store it in a password-protected zip file. This can defeat the non-exportable objective.

Recovery must use **vendor- and policy-approved mechanisms** with role separation and evidence. If key escrow is required, it must have a clear threat model and access controls, not ad hoc implementation.

### 17.3. Testing Historical Data Readability

A safe DR test requires:

1. Selecting test ciphertexts/wrapped DEKs across multiple key versions.
2. Restoring the corresponding inventory/key references.
3. Verifying the module/KMS is ready with proper permissions.
4. Unwrapping/decrypting sample records with valid context.
5. Checking AEAD authentication tags/signatures.
6. Confirming logging, latency, and audit.
7. Ensuring restore does not roll an active alias back to a retired key.

**Good key generation still leads to permanent data loss if DR loses keys.**

### 17.4. Multi-Region and Tenant Isolation

A cloud KMS may support multi-region keys or cross-region replicas depending on provider architecture. However:

- Do not assume key material and state synchronize automatically across every region.
- Do not let global replicas break tenant boundaries or data residency.
- Do not replace key IDs/versions in ciphertexts with dynamic regional aliases.
- Test failover latency and principal permissions at the recovery site.
- Audit all permitted replicate/import/export/restore activities.

---

## 18. Troubleshooting Key Generation Failures

### 18.1. Failure Categories

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `GenerateKey` denied | IAM/key policy/role/session. | Principal, allowed operations, HSM login, and audit. |
| `InvalidKeySize` or unsupported algorithm | Module does not support parameter or mode. | Key spec/provider capabilities and crypto policy. |
| High keygen latency | DRBG/entropy, HSM load, queue, or network. | Timing, module health, API metrics, and kernel/provider. |
| Key creation succeeds but key disappears after restart | Session-only object or persistence config. | Token/session attributes and lifecycle docs. |
| Key is exportable despite policy prohibition | Wrong attributes/provisioning or provider bypass. | Provider metadata and controlled test on a test key. |
| Application logs raw key | Exception/serialization or debug code. | Log scanning and code path review. |
| Alias points to wrong key | Race, stale cache, missing conditional update. | Registry revision, cutover audit, and reconciliation. |
| HSM unavailable | Device/cluster outage, network, quorum, or token state. | Health dashboard, HA state, support logs. |
| Keygen succeeds but inventory is missing | Provisioning timeout/partial failure. | Audit operation ID, reconciliation jobs. |
| Key used by wrong tenant | Confused deputy or overly broad IAM. | Authenticated tenant context, key mapping, and negative tests. |

**Do not diagnose entropy starvation solely from a hanging request**; the cause could be contention, quota, or permissions. Nor conclude "no hang means good entropy."

### 18.2. Fail Closed for Non-Exportable Key Requirements

When the HSM is offline, never fall back to:

```text
Generate RSA keypair in JVM -> store private key in DB
```

if policy mandates that the private key be generated/retained inside the module and non-exportable.

The system should:

- Reject/defer key creation with an identifiable error.
- Avoid creating non-compliant raw private keys.
- Alert owners/SRE and preserve the request audit.
- Retry with limits, backoff, and idempotency where possible.
- After recovery, reconcile any partially created key objects.

### 18.3. Maintaining Service Availability Without Downgrading Security

Depending on design, functions that only **verify public signatures** or read safely cached data may continue while KMS is offline, whereas creating new keys must stop. This is **graceful degradation under risk policy**, not a fallback to weak keys.

Any temporary mode must explicitly define expiration, permissions, audit, and affected data.

---

## 19. Quality Testing and Evidence for Module-Backed Keygen

### 19.1. Test Categories

**Functional:**

- Supported algorithms/parameter sets/key sizes are created properly.
- Public/private keypair matches; Sign/Verify succeeds.
- AES/HMAC keys operate properly for their test purpose.
- Key ID/version and metadata are persisted/read back.

**Negative/security:**

- Principals lacking `GenerateKey` permission are blocked.
- Key creation with `exportable=true` is blocked when policy requires non-exportable.
- A tenant-A client cannot specify a tenant-B key handle.
- Signing keys cannot be used as DEKs.
- Requests with invalid algorithms/sizes/usage are rejected.
- Keys in DISABLED state cannot perform new operations.
- Provider disconnection does not trigger software fallback key generation.
- Errors never log raw keys or secrets.

**Operational:**

- Cold boot/entropy readiness.
- HSM full / near quota.
- Concurrent requests and retries after timeout.
- Node failover, HSM replication, session reconnection.
- Inventory reconciliation detecting orphaned objects.
- Backup/DR decrypt/verify of historical test data.

### 19.2. Safe Non-Exportability Testing

Never attempt to export a production private key just to "see if it gets blocked." Using a test key under authorized conditions:

1. Create a non-exportable key via approved provisioning.
2. Read key attributes directly via the provider API.
3. Use a controlled export/wrap path to verify the provider denies it when policy forbids it.
4. Record key ID/test result/audit without recording raw key bytes.
5. Destroy the test key per procedure and verify state.

A test returning `DENIED` at an API gateway because a URL does not exist **does not prove** the module denies export. Verify the request reached the responsible enforcement layer.

### 19.3. Sample Evidence

```yaml
requirementId: KP-GENERATE-IN-MODULE
controlId: CT-HSM-KEYGEN-01
keyId: example-test-key-004
environment: controlled-test
moduleRef: approved-module-profile
operation: GenerateKeyPair
algorithm: RSA
keyBits: 3072
origin: GENERATED_IN_MODULE
exportPolicy: NON_EXPORTABLE
testCaseId: T-HSM-NONEXPORT-01
expectedResult: DENIED
actualResult: DENIED
evidenceRef: secure-audit-record-id
result: PASS
```

This is **illustrative evidence**. Fields like `origin`/`exportPolicy` must be verified from authoritative sources rather than self-asserted as proof.

### 19.4. Design vs. Operating Effectiveness

**Design effectiveness:** the module, key attributes, and IAM are designed to keep private keys non-exportable.

**Operating effectiveness:** over the evaluation period, **every signing key in scope** was generated via the proper workflow; there were no uncontrolled bypasses/imports; auditing was complete; and negative tests and reconciliations passed.

Documentation stating "the HSM supports non-exportable keys" does not prove every production private key was generated in that mode.

---

## 20. Case Study: Key Generation for an Invoice and Payment Platform

### 20.1. Context

An enterprise operates:

- `Invoice Service` (Java 17) encrypting invoices.
- `Payment Service` signing payment documents.
- `Audit Service` verifying and storing evidence.
- Cloud KMS/HSM protecting KEKs and private signing keys.
- Multiple tenants across `dev`, `stg`, and `prod` environments.
- A database storing ciphertexts and versioned wrapped DEKs.
- CI/IaC, key inventory, SIEM, and backup/DR.

### 20.2. Key Requirements

| Key | Purpose | Required Boundary |
|---|---|---|
| `invoice-DEK` | AES-256-GCM encrypting individual documents/data groups. | Generated securely; plaintext may reside temporarily in Java per policy. |
| `invoice-KEK` | Wraps DEKs. | Generated in KMS/HSM, restricted extraction and unwrap permissions. |
| `payment-signing-key` | Signs messages. | Generated and kept non-exportable in an appropriate HSM; Sign only via API. |
| `webhook-HMAC-key` | Verifies partner webhooks. | Generated separately per trust boundary; export policy depends on verification location. |
| `tls-session-secret` | Protects inter-service connections. | Generated/derived by TLS protocol; never reuse signing keys/DEKs. |

### 20.3. Proposed Design

**Invoice Service:**

1. Authenticate workload and tenant.
2. Call KMS GenerateDataKey or an approved keygen flow.
3. Receive plaintext DEK in Java **only when permitted by policy**.
4. Encrypt with AES-GCM using appropriate nonce/AAD.
5. Store wrapped DEK + immutable KEK ref + ciphertext/tag/nonce.
6. Never persist raw DEK; minimize memory exposure.
7. Audit key ID/version without logging raw keys.

**Payment Service:**

1. Provisioner is authorized to generate signing keys per spec in the HSM.
2. Verify non-exportability, key ID/version, algorithm, owner, and audit.
3. Bind the public key to workload identity/PKI.
4. Payment Service holds only `Sign` permission on specific keys and operation policies.
5. Every Sign request checks business authorization; may require approval or signing context records.
6. Rotate signing keys per cryptoperiod while preserving historical verification capability.

### 20.4. Boundary Diagram

```mermaid
flowchart TB
    App["Invoice Service (Java)"] -->|"GenerateDataKey"| KMS["KMS / Cryptographic module"]
    KMS -->|"plaintext DEK + wrapped DEK"| App
    App -->|"AES-GCM"| DB["Ciphertext + wrapped DEK"]
    SignApp["Payment Service"] -->|"Sign via key handle"| HSM["HSM non-exportable signing key"]
    HSM -->|"Signature, not private key"| SignApp
    App --> Inv["Key inventory / audit"]
    SignApp --> Inv
    KMS --> Inv
    HSM --> Inv
```

The `plaintext DEK + wrapped DEK` arrow highlights that **the DEK has left the KMS boundary** per the API. Conversely, Sign returns a **signature**, not the private key.

### 20.5. Acceptance Tests

| Scenario | Expected Result |
|---|---|
| Generate `payment-signing-key` per policy | Non-exportable HSM key object, complete audit and inventory. |
| Attempt software signing keygen while HSM is offline | Rejected, no fallback. |
| Tenant-A requests to use Tenant-B's key | Blocked by app authz and KMS/IAM. |
| Invoice using valid KEK | Wrapped DEK and ciphertext decrypt properly per key version/AAD. |
| Wrong AAD or modified ciphertext | AES-GCM decryption fails. |
| Writing DEK into error logs | Log redaction test fails; application must be fixed. |
| Rotate KEK | Wrapped DEK migration verified; ciphertext remains readable. |
| Compromised DEK | Generate new DEK, re-encrypt data in scope; rewrapping is insufficient. |
| Compromised signing key | Revoke/replace, assess historical signatures/evidence and active sessions. |
| Key created successfully but API timed out | Reconcile orphaned key via audit/provider ID, no blind retry. |
| Backup restore | Correct key versions and sample data decrypt/verify cleanly. |

### 20.6. Lessons from the Case Study

There is no single answer "every key must be non-exportable" for every task:

- An **HSM signing key** must stay secret and execute `Sign` inside the module.
- A **KMS KEK** must be protected from unnecessary export.
- A **DEK for application-level AES-GCM** may intentionally be exported in plaintext from KMS briefly.
- An **ephemeral TLS key** belongs to the key-establishment protocol and its own key schedule.

Good design requires **a boundary and policy for each key purpose**, rather than slapping a blanket "generated in HSM" label and ignoring the secret's path.

---

## 21. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Calling `new SecureRandom()` and claiming the key was generated in an HSM | Confuses secret storage boundaries | Verify the actual provider/module |
| Assuming KMS `GenerateDataKey` guarantees the DEK never leaves the module | Plaintext DEK may reside in the JVM | Check API output and memory/authorization controls |
| Importing a key into an HSM and claiming it "never existed outside" | False provenance, missed copies | Record `origin=IMPORTED` and evaluate the source |
| Using a non-cryptographic PRNG to generate a key then wrapping it with KMS | Key remains predictable | Approved CSPRNG/DRBG right from the source |
| Using `getEncoded()==null` as proof of non-exportability | Can misread API/provider behavior | Verify HSM key attributes and policies |
| Equating sensitive with non-extractable | Export/wrap paths may still exist | Understand distinct attributes |
| Granting `Sign` and `Decrypt` everywhere | Increases blast radius and abuse | Separate allowed operations by purpose |
| Tracking only key labels/aliases without immutable IDs/versions | Hard to trace/decrypt historical data | Key registry with immutable mappings |
| Failing to block HSM→software fallback | Private key may appear in RAM | Fail closed when non-exportability is mandatory |
| Treating a FIPS logo as system-wide compliance | Wrong boundary/approved mode | Check CMVP/Security Policy and actual configuration |
| Testing entropy via output histograms | Does not prove seed unpredictability | Evaluate entropy source/DRBG/provider |
| Using AES-256 key with repeated GCM nonces | Breaks AEAD guarantees | Nonce uniqueness and usage limits |
| Generating a valid DEK but storing raw DEK alongside ciphertext | Loses data confidentiality | Wrapped DEKs and least privilege |
| Non-exportable key with overly broad Sign permissions | Attacker can still abuse a signing oracle | IAM, operation authorization, and auditing |
| Not checking key persistence | Key disappears after session/restart | Token object vs. session object policy |
| Blindly retrying `CreateKey` after timeout | Orphaned keys, inventory drift | Idempotency/reconciliation |
| Rotating a KMS KEK and assuming all DEKs changed | Old wrapped DEKs still exist | Dependency catalog + rewrap tests |
| Rewrapping a compromised DEK | DEK does not become secret again | DEK rotation and re-encryption |
| Deleting a key before checking backups | Potential permanent data loss | Deletion gate and DR tests |
| Not auditing GenerateKey/Sign/Decrypt | Cannot trace privileges or incidents | Immutable/retained audit per policy |
| Treating a TPM as a general-purpose HSM | Mismatched hardware capabilities/limits | Select modules by purpose/capabilities |
| Logging raw keys for auditability | Creates secret leakage copies | Log only key ID, version, actor, result |

---

## 22. Production Checklist: Key Generation in a Cryptographic Module

### Module Selection and Verification

- [ ] Define the cryptographic boundary and exact module/provider/firmware.
- [ ] Verify appropriate algorithms, key sizes, and key generation capabilities.
- [ ] Verify entropy source, DRBG, and health behavior per documentation/provider.
- [ ] If FIPS is required, verify the certificate, approved mode, and applicable security policy.
- [ ] Never assume every KMS/HSM key is non-exportable or every operation stays inside the module.
- [ ] Establish procedures to configure, patch, and verify module versions.

### Provisioning and Key Attributes

- [ ] Requests include approved owner, purpose, environment, tenant, and algorithm.
- [ ] Only authorized principals may call GenerateKey/GenerateKeyPair.
- [ ] Key usage attributes and export policies are set at creation time.
- [ ] Private signing keys and critical KEKs are non-exportable when policy requires.
- [ ] Perform post-creation metadata/readback checks; record immutable key ID/version.
- [ ] Never export raw keys solely to confirm key length/algorithm.
- [ ] Do not confuse generated, derived, imported, and unwrapped keys.
- [ ] Implement idempotency or reconciliation on provisioning timeouts.

### Application and Envelope Encryption

- [ ] Explicitly identify which keys may enter the JVM as plaintext DEKs.
- [ ] Enforce least privilege for `GenerateDataKey`, `Decrypt`, `Sign`, `Wrap`, and `CreateKey`.
- [ ] Derive tenant/resource and allowed purpose from authenticated context.
- [ ] Never let clients choose arbitrary key handles through a privileged backend.
- [ ] Use DEKs with AES-GCM enforcing proper nonce/AAD/tag/usage limits.
- [ ] Store wrapped DEK + key reference; never store raw DEK alongside ciphertext.
- [ ] Never write secrets to logs, traces, crash reports, or databases.
- [ ] When HSM is offline, never fall back to weak keygen or policy-violating export.

### Lifecycle and Operations

- [ ] Maintain an inventory of key origin, algorithm, size, purpose, state, and version.
- [ ] Audit keygen, key policy changes, import/restore, and key usage.
- [ ] Rotation distinguishes alias cutover, KEK rewrap, DEK re-encryption, and signing key rotation.
- [ ] Establish disable/revoke/delete plans and dependency gates.
- [ ] Backup/DR verifies ability to decrypt/verify historical data.
- [ ] Maintain health metrics, quota monitoring, latency tracking, and incident runbooks.
- [ ] Implement negative tests for non-exportability, cross-tenant access, and no-fallback.
- [ ] Periodically review orphaned keys, overprivileged grants, and metadata drift.

---

## 23. Self-Check Questions

**Question 1.** Why does `KeyGenerator.getInstance("AES")` in Java not prove a key was generated inside an HSM?

**Hint:** JCA selects a provider from configuration; the operation may run in software. You must verify the provider/module and key attributes.

**Question 2.** A KMS returns a plaintext DEK and a wrapped DEK to Java. Can you claim the DEK never left the KMS boundary?

**Hint:** No. The plaintext DEK was exported to the application per the API contract, requiring memory security and least privilege.

**Question 3.** An HSM creates a non-exportable private key. Can an attacker abuse the key if they obtain `Sign` credentials?

**Hint:** Yes. Non-exportability does not replace IAM, application authorization, and auditing.

**Question 4.** A private key is imported into an HSM and marked non-exportable. Can you assert it never existed outside the HSM?

**Hint:** No. Its origin must be recorded as imported, and external copies/sources must be evaluated.

**Question 5.** Are `CKA_SENSITIVE` and `CKA_EXTRACTABLE` synonymous?

**Hint:** No. One attribute relates to protecting sensitivity, while the other governs whether the key may be exported under mechanisms and policy.

**Question 6.** Why does a 256-bit output from `SHA256(timestamp)` fail to meet the requirements for generating a strong random DEK?

**Hint:** Low input entropy remains low; hashing cannot create a 256-bit secret source out of nothing.

**Question 7.** Why check session objects versus token objects when creating HSM keys?

**Hint:** It affects persistence/lifetime; a key can vanish when the session closes if created with the wrong attributes.

**Question 8.** An HSM holds a FIPS 140-3 certificate. Does that make the entire Java app automatically FIPS compliant?

**Hint:** No. You need the right module/version/approved mode and every cryptographic flow in scope aligned with policy.

**Question 9.** Why is idempotency needed in CreateKey provisioning?

**Hint:** The HSM may succeed in creating the key while the response is lost; blind retries spawn orphaned keys and inventory drift.

**Question 10.** Does rotating to a new KEK automatically change old DEKs or old data ciphertexts?

**Hint:** No. KEK rotation may only require rewrapping; changing DEKs requires corresponding re-encryption.

**Question 11.** If a raw DEK is compromised, is wrapping it under a strong non-exportable KEK enough?

**Hint:** No. The DEK remains compromised; you must generate a new key and re-encrypt affected data.

**Question 12.** When a non-exportable signer private key is generated, can the public key be made public?

**Hint:** Yes, provided it is bound to the right identity/PKI. A public key does not prove trust on its own.

**Question 13.** A dev service receives a client request asking to use a production HSM key. Where must controls live?

**Hint:** Server-side authorization, trusted resource registry, and KMS/HSM IAM; never rely on a client-supplied name/key ID.

**Question 14.** Why is `getEncoded() == null` insufficient to prove module-backed non-exportability?

**Hint:** JCA encoding behavior does not cover all attributes, provider paths, or provenance. You need metadata/controlled tests from the module.

**Question 15.** Why can proper key generation still lead to permanent data loss?

**Hint:** Deleting a key version/KEK before migrating wrapped DEKs, unrecoverable backups, or a registry lacking historical key references.

---

## 24. Summary

**Key generation in a cryptographic module** is an **architectural and trust-boundary decision**, not merely an API choice. A module can provide CSPRNG/DRBG, key generation, key objects/handles, and protective attributes, yet the application must still manage **IAM, purpose, metadata, lifecycle, auditing, and any secrets that enter host memory**.

To implement this properly:

1. **Define key types and boundary requirements:** KEK, DEK, signing key, HMAC, or key agreement.
2. **Verify the module and keygen source:** entropy/DRBG, algorithms, parameter sets, firmware/provider, and FIPS scope if mandatory.
3. **Set key attributes at creation time:** usage, sensitivity, extractability, persistence, ownership, and version.
4. **Do not confuse keygen with import/derive/unwrap**, nor confuse non-exportable HSM keys with KMS APIs returning plaintext DEKs.
5. **Protect the full lifecycle:** provisioning, IAM, auditing, rotation, revocation, deletion, backup/DR, and negative tests.
6. **Do not treat the module as a substitute for application security:** AES-GCM nonces/AAD, tenant authorization, TLS handshake/replay protection, and memory hygiene remain essential.

A system can create private keys **that cannot be exported from an HSM**, use KMS to **generate plaintext DEKs under control**, and run Java 17 safely — provided each key type has an **accurately described threat model and data flow**.

### Foundational References

- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — module security requirements and validation boundaries.
- **NIST SP 800-133 Rev. 2**, *Recommendation for Cryptographic Key Generation* — principles for purpose-based key generation and randomness sources.
- **NIST SP 800-90A Rev. 1**, *Recommendation for Random Number Generation Using Deterministic Random Bit Generators* — DRBG families.
- **NIST SP 800-90B**, *Recommendation for the Entropy Sources Used for Random Bit Generation* — entropy sources and health tests.
- **NIST SP 800-90C**, *Recommendation for Random Bit Generator (RBG) Constructions* — combining entropy sources and generation mechanisms.
- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — security strength, cryptoperiods, and key lifecycle.
- **PKCS #11 (Cryptoki) specification** — key objects, attributes, session/token objects, and GenerateKey/GenerateKeyPair operations.
- **Java SE 17 API**, *JCA/JCE Provider, KeyGenerator, KeyPairGenerator, SecureRandom* — interfaces and provider-dependent behavior.
- **OWASP Key Management Cheat Sheet** — key sources, HSM/KMS, IAM, lifecycle, and auditing.
- **OWASP Cryptographic Storage Cheat Sheet** — envelope encryption, AEAD, and protecting encrypted data.
