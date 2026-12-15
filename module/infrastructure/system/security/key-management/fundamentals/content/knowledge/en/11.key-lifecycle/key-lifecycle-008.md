# Register key – Registering cryptographic keys into a key management system

**Register key** is the step of recording **a newly created or received key** into an authoritative management system, binding the key to its **identifier, algorithm, intended usage, owner, provenance, access permissions, and lifecycle state**. Depending on the architecture, this step may also include validating the key, verifying **possession of the private key**, authenticating import provenance, or obtaining approval before allowing the key to be used.

In the **Key lifecycle** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key registration sits between **generation/intake** and **provisioning/activation for use**. It connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing into a consistent lifecycle: **generate → register/provision → store → use → rotate → revoke → destroy**.

> **Important distinction:** A **registered** key is not necessarily **trusted**, **activated**, or **permitted for use**. Having a record in a key registry does not automatically prove the private key is held by the right party, the public key belongs to the right identity, or the key can be used for all cryptographic operations.

## 1. What does key registration actually do?

Suppose Payment Service just created an Ed25519 key pair to sign payment events. If the private key is merely saved on one machine and the public key sent via email, other services struggle to answer:

- Which public key currently belongs to the production Payment Service?
- Is this key restricted to **signing events** or can it also sign **releases**?
- Who approved creating and registering the key?
- When does the key take effect; when must it rotate and be revoked?
- When old and new keys coexist, how do verifiers locate the exact right public key?
- Is the signing key genuinely protected in KMS/HSM, or are there private key copies elsewhere?
- If signing permission abuse is detected, which events depend on this key?

**Key registration** builds an authoritative governance record with enough information to answer these questions. It is not merely inserting a string into a database: the workflow must verify **source data trustworthiness and requester identity**, define **usage permissions**, and place the key into the lifecycle per policy.

### 1.1. Distinguishing register, generate, import, and activate

| Activity | Primary meaning | Are they the same operation? |
| --- | --- | --- |
| **Generate key** | Generate fresh key material via CSPRNG, KMS/HSM, or appropriate provider. | **No.** Generating key material does not automatically create a registration record in every system. |
| **Register key** | Bind a key to identifier, provenance, owner, usage, and policy in an authoritative registry. | It is a **governance and key-binding problem**. |
| **Import key** | Bring external key material into a vault/KMS/HSM via an appropriate import workflow. | Can be **part** of registration, yet carries higher sensitivity risk because it touches key material. |
| **Publish public key** | Make a public key available to verifiers/recipients over an appropriate channel. | Does not mean the key has been **identity-authenticated** or approved in the registry. |
| **Issue certificate** | A CA signs a certificate binding a public key to verified identity/attributes under a policy. | Differs from pure key registration; may take a registration record as input. |
| **Activate key** | Authorize the key for specified operations such as SIGN/VERIFY/ENCRYPT. | Should occur only after required checks and approvals. |
| **Rotate / retire / revoke / destroy** | Switch versions, stop new creation, withdraw trust/permissions, or destroy key material. | Occur in later stages; the registry must track continuously. |

In some KMS platforms, **CreateKey** both generates the key and creates identifier metadata; the system still needs to check policy and register the key's **business context**. Do not force an API literally named **RegisterKey** onto every provider.

## 2. Which key types must be registered?

Registration scope depends on architecture, yet at minimum must govern keys affecting durable data or identities.

| Key type | Example | Specific registration metadata |
| --- | --- | --- |
| **Symmetric DEK** | AES-256-GCM encrypting files/datasets. | Purpose, dataset/tenant, algorithm and mode, wrapped DEK, protecting KEK, key version. |
| **KEK / wrapping key** | KMS key wrapping multiple DEKs. | Scope of dependent DEKs, wrap/unwrap permissions, owner, and storage location. |
| **Private/public key pair** | Ed25519 event signing, RSA-OAEP decryption, X25519 key agreement. | Algorithm, key usage, private key custody, public key fingerprint, proof of possession when required. |
| **MAC key** | HMAC-SHA-256 protecting inter-service messages. | Parties knowing the secret, MAC create/verify rights, version, and sharing bounds. |
| **Release signing key** | Signing manifests or container artifacts. | Repository, workflow, release environment, trust channel, and approvals. |
| **TLS identity key** | Workload private key used in certificates. | Service identity, certificate, issuer, trust scope, validity, and renewal policy. |
| **Root/master key** | Top-level key in a protection hierarchy. | Special sensitivity, multi-party control, destruction impact, and recoverability. |

**Ephemeral session keys** (such as certain ephemeral ECDHE private keys) do not necessarily require individual records in a long-term registry. They can be governed through protocol rules, session IDs, and appropriate audits without **persisting private keys or shared secrets into management systems**. Registering excessive short-lived secrets into a registry can raise risk and misuse its purpose.

## 3. What metadata should a key registry store?

A key registration record may include these field groups:

| Group | Illustrative fields | Meaning |
| --- | --- | --- |
| **Identification** | keyId, version, alias, fingerprint | Select the exact key object and version. |
| **Type/algorithm** | keyType, algorithm, curve, mode, size, usage | Prevent using a signing key as an encryption key. |
| **Ownership/scope** | owner, service, tenant, environment, classification | Boundaries for accountability, data, and authorization. |
| **Provenance** | generatedInKMS, importedBYOK, provider, HSM reference | Know where the key was generated/stored; supports trust assessment. |
| **Evidence/checks** | publicKeySPKI, fingerprint, certificate, PoP result, attestation reference | Detect key substitution and bind key to principal per policy. |
| **Timing** | createdAt, registeredAt, notBefore, expiresAt, cryptoperiod | Schedule activation, rotation, and expiry checks. |
| **State** | registered, active, disabled, compromised, pendingDeletion | Control permitted operations across stages. |
| **Policy** | allowedOperations, IAM policy, approvalId, rotationPolicy | Enforce least privilege and separation of duties. |
| **Dependencies** | DEK count, wrappedByKeyId, affectedObjects, backups | Determine impact when revoking or destroying a key. |
| **Auditing** | actor, requestId, policyVersion, decision, timestamp | Investigate who introduced the key and why. |

These field names are an **illustrative model**, not a standard schema for a specific KMS. Systems may store key material in one place and metadata elsewhere. In that case, the registry holds **controlled references** instead of duplicating secrets.

### 3.1. How do key ID, alias, fingerprint, and certificate differ?

- **Key ID:** identifies a key object inside the management system. It may be a UUID or KMS-assigned identifier; it **is not itself a secret or proof of identity**.
- **Version:** distinguishes generations of key material, especially during rotation. An **alias** may point to newer versions over time, so never substitute an alias for a key version when decrypting historical data.
- **Fingerprint:** hash digest of a **specified public key encoding**, such as SHA-256 over X.509 SubjectPublicKeyInfo DER. Both systems must agree on the exact **hashed bytes**.
- **X.509 certificate:** structure containing a public key and attributes certified by a CA under a policy. The public key fingerprint and the **entire certificate** fingerprint usually differ.
- **JWK/JWKS `kid`:** label for selecting a key within a key set; **`kid` does not prove issuer, owner, or usage rights**.

Never let a user pick a keyId resembling a production key name and automatically gain usage permissions. Permissions must originate from **authenticated caller identity** and **server-side policy**.

### 3.2. Illustrative registration record example

~~~yaml
keyId: payment-events-sign-2026-02
version: 2
owner: payment-service
environment: production
tenantScope: payments-platform
keyType: asymmetric
algorithm: Ed25519
usage:
  - SIGN
  - VERIFY
custody:
  provider: organizational-kms
  privateKeyExportable: false
publicKey:
  format: X.509-SPKI-DER
  fingerprintSha256: "<verified-sha256-of-SPKI>"
registeredAt: "<ISO-8601 timestamp>"
activatedAt: null
status: REGISTERED
approvalRef: "<trusted-approval-reference>"
~~~

This is **illustrative data, not production YAML from the lesson or a standard API format**. A key not yet approved or bound to the proper trust policy can be recorded as **REGISTERED** while **forbidden to SIGN**.

Registration metadata must be protected for integrity, write authorization, and change history. Callers must not arbitrarily mutate **owner, allowedOperations, keyType**, or status through an ordinary update request.

## 4. Zero-trust key registration workflow

A typical workflow:

~~~mermaid
flowchart TD
    REQUEST["Key registration request"] --> AUTH["Authenticate caller and check register permission"]
    AUTH --> ORIGIN["Validate key type, provenance, and policy"]
    ORIGIN --> VALIDATE["Validate algorithm, encoding, key usage, expiry"]
    VALIDATE --> PROOF["Verify possession or import provenance"]
    PROOF --> DUP["Check fingerprint/key ID, conflicts, and idempotency"]
    DUP --> RECORD["Persist metadata, owner, version, REGISTERED state"]
    RECORD --> APPROVE{"Approval/activation permitted?"}
    APPROVE -->|Not yet| HOLD["Keep in non-active state"]
    APPROVE -->|Yes| ACTIVE["ACTIVE: permit operations per policy"]
    ACTIVE --> AUDIT["Audit; track rotate/revoke/destroy"]
    HOLD --> AUDIT
~~~

Steps must be enforced against **real permissions and state**. If any step fails, the system must **reject or hold the key in an inactive state**, rather than recording success and automatically granting usage rights.

### 4.1. Request intake

- Callers must be **authenticated**: workload identity, privileged account, or protected administrative channel.
- Verify **which key types** the caller is allowed to register for which owner/tenant/environment.
- Check record format, algorithm, key usage, size, or curve against an allowlist.
- Separate **public key registration** requests from **private/symmetric key material import** requests: the two paths carry different risks and protective APIs.

### 4.2. Verifying provenance and key possession

For a **public key** used for signatures, one mechanism is **Proof of Possession (PoP)**: the registrant signs a fresh challenge using the corresponding private key, and the registry verifies the signature with the submitted public key.

PoP demonstrates that **the requester can use the corresponding private key at check time** (or holds permission to invoke a signing system on its behalf). However, **PoP alone does not prove they are authorized to register a key under Payment Service or another tenant**. The registry must independently authenticate the caller and permission to bind a key to that identity.

With **KMS/HSM**, verify provenance via trusted metadata, provider policies, and **attestation** if supported and required. Never assume a self-declared `generatedInHSM=true` string suffices to prove a key was generated inside an HSM.

### 4.3. Handling duplicates and consistency

- The same public key may be submitted multiple times due to retries. Define an **idempotency key**, duplicate policy, and rules for matching owner/usage/version.
- A **duplicate fingerprint** does not mean metadata can simply be merged. If two unrelated principals register the same public key, this can be a **critical alert** for key reuse or identity spoofing.
- When writing records and granting KMS permissions, avoid states where **metadata succeeds while ACLs fail to apply** or **ACLs open before record approval**.
- Key IDs/aliases may be reused under system-specific rules, yet **key material versions and object identity** must remain unambiguous.

## 5. Differences in registering public keys, private keys, and secret keys

### 5.1. Public key registry

Public keys may be stored as SPKI DER/PEM or JWK depending on protocol. The registry must verify:

1. **Algorithm and key usage**: Ed25519 for VERIFY; X25519 for key agreement; RSA must define SIGN/DECRYPT and padding at point of use.
2. **Trust source/owner**: who is allowed to register a key for a service or account?
3. **Proof of Possession** if required; choose fresh, expiring, single-use challenges.
4. **Fingerprint and encoding** matching conventions.
5. **Validity state** and distribution of public key/certificate.
6. **Usage permissions**: entities allowed to fetch public keys to verify differ from entities allowed to sign with the private key.

Merely publishing a public key into JWKS does not automatically make it trusted by every verifier. Consumers need a **configured trusted issuer/JWKS URL, allowed algorithms, audience, and trust scope**.

### 5.2. Private keys and symmetric key material

**Private keys** and **secret keys/KEKs/DEKs** are data that must remain confidential. Registration workflows must never ask callers to send plaintext key material to a generic API just to compute fingerprints or metadata.

If the organization uses **BYOK (Bring Your Own Key)** or imported key material, follow exact KMS/HSM procedures:

- Authenticate the principal authorized to import and supported purposes/algorithms.
- Use **standardized key-transfer mechanisms** or the provider's public wrapping key/import certificate when required by the product.
- Never write key material into logs, tickets, repositories, or unprotected temp files.
- Check imported key expiration, recoverability, export policies, and behavior when key material expires or is deleted.
- Activate only after import succeeds, policy is verified, and dependency controls are in place.

Some services expose **ImportKeyMaterial** or equivalent objects; **there is no universal import operation name or mechanism across all providers**. Imported keys may have different rotation, expiration, and backup rules from internally generated keys.

### 5.3. Registering DEKs under envelope encryption

An AES-GCM DEK can be randomly generated and **wrapped under a KEK** in KMS/HSM. The application stores:

~~~text
Data ciphertext + nonce + tag
Wrapped DEK + KEK key ID/version
DEK logical ID + algorithm/mode + tenant/object scope
~~~ 

The registry should only keep info needed to **trace which KEK a DEK depends on**, DEK age/replacement policy, and data region. It does not need to store **plaintext DEKs** in the registry. When many DEKs are protected by one KEK, dependency records help avoid **destroying a KEK while data still needs decryption**.

**Rotating a KEK** can result in **rewrapping DEKs** without re-encrypting data ciphertexts. **Rotating a DEK** typically requires evaluating re-encryption of old data. The registry must distinguish these two version types.

## 6. Java 17: public key registration example with Proof of Possession

The example below illustrates a simple **public-key registry**: the registrant proves ability to sign with an Ed25519 private key, the registry checks caller identity from a **mocked** authentication layer, binds key usage and fingerprint, and creates a record in the **REGISTERED** state without granting signing rights yet.

**This is a single-process demo, not a production key registration service.** Production needs real authentication, single-use challenges with TTL bound to session/caller, tenant authorization, transactions/idempotency, durable storage, auditing, and DoS limits.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.interfaces.EdECPublicKey;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;

public class KeyRegistrationDemo {
    record RegisteredKey(String id, String owner, String purpose,
                         String algorithm, String fingerprint, String status) {}

    // Simplified synchronous demo: only one pending challenge per owner.
    static final class Registry {
        private final SecureRandom rng = new SecureRandom();
        private final Map<String, byte[]> pending = new HashMap<>();
        private final Map<String, RegisteredKey> records = new HashMap<>();

        private static void field(DataOutputStream out, byte[] bytes)
                throws Exception {
            out.writeInt(bytes.length);
            out.write(bytes);
        }

        static byte[] proofInput(String owner, String purpose,
                                 byte[] challenge, byte[] encodedPublic)
                throws Exception {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(buffer);
            field(out, "key-registration-demo/v1"
                    .getBytes(StandardCharsets.UTF_8));
            field(out, owner.getBytes(StandardCharsets.UTF_8));
            field(out, purpose.getBytes(StandardCharsets.UTF_8));
            field(out, challenge);
            field(out, encodedPublic);
            out.flush();
            return buffer.toByteArray();
        }

        byte[] issueChallenge(String authenticatedOwner) {
            // In production: authenticate caller first, TTL, and anti-replay.
            if (!"payment-service-prod".equals(authenticatedOwner)) {
                throw new SecurityException("Caller is not authorized");
            }
            byte[] challenge = new byte[32];
            rng.nextBytes(challenge);
            pending.put(authenticatedOwner, challenge);
            return challenge.clone();
        }

        RegisteredKey register(
                String authenticatedOwner, String purpose,
                PublicKey candidate, byte[] proofSignature) throws Exception {
            // Fetch server-side challenge and consume exactly once.
            byte[] challenge = pending.remove(authenticatedOwner);
            if (challenge == null) {
                throw new SecurityException("Missing or reused challenge");
            }
            if (!"payment-service-prod".equals(authenticatedOwner)
                    || !"PAYMENT_EVENT_SIGNING".equals(purpose)) {
                throw new SecurityException("Key purpose not allowed");
            }
            if (!(candidate instanceof EdECPublicKey ed)
                    || !"Ed25519".equals(ed.getParams().getName())) {
                throw new SecurityException("Unsupported public key");
            }

            byte[] encoded = candidate.getEncoded(); // X.509 SPKI DER
            byte[] toVerify = proofInput(
                    authenticatedOwner, purpose, challenge, encoded);
            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(candidate);
            verifier.update(toVerify);
            if (!verifier.verify(proofSignature)) {
                throw new SecurityException("Invalid proof of possession");
            }

            String fingerprint = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(encoded));
            if (records.values().stream().anyMatch(
                    item -> item.fingerprint().equals(fingerprint))) {
                throw new SecurityException("Key already registered");
            }

            RegisteredKey record = new RegisteredKey(
                    UUID.randomUUID().toString(), authenticatedOwner,
                    purpose, "Ed25519", fingerprint, "REGISTERED");
            records.put(record.id(), record);
            return record;
        }
    }

    public static void main(String[] args) throws Exception {
        Registry registry = new Registry();

        // Demo: caller was already authenticated by an outer layer.
        String authenticatedOwner = "payment-service-prod";
        String purpose = "PAYMENT_EVENT_SIGNING";
        KeyPair pair = KeyPairGenerator.getInstance("Ed25519")
                .generateKeyPair();

        byte[] challenge = registry.issueChallenge(authenticatedOwner);
        byte[] payload = Registry.proofInput(
                authenticatedOwner, purpose, challenge,
                pair.getPublic().getEncoded());

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(payload);
        byte[] proof = signer.sign();

        RegisteredKey registered = registry.register(
                authenticatedOwner, purpose, pair.getPublic(), proof);
        System.out.println("Key ID: " + registered.id());
        System.out.println("Status: " + registered.status());
        System.out.println("Public fingerprint: "
                + registered.fingerprint());

        // Never print private key; REGISTERED does not mean ACTIVE.
    }
}
~~~

### 6.1. What does the example demonstrate?

- A registry-issued random challenge prevents reusing an old registration signature within the demo's **simple synchronous model**.
- The signature covers **owner, purpose, challenge, public key encoding, and protocol version**; this detects field tampering during proof.
- The registry validates Ed25519 algorithm, authorization against a **mocked authenticated owner**, PoP signature, and duplicate fingerprint records.
- The system-assigned **key ID** differs from the **SHA-256 fingerprint** over the public key.
- The **REGISTERED** status only records that the key was accepted into the registry; it **does not automatically open SIGN permissions**.

### 6.2. What the demo does not solve yet

- No real caller authentication, sessions, tenant authorization, RBAC, or multi-party approval.
- Challenges live only in RAM, without TTLs, distributed anti-replay, concurrent request handling, or crash/restart handling.
- In-memory maps provide no transactions, uniqueness indexes, durable auditing, or alerts when fingerprints collide across owners.
- PoP only proves **ability to use the private key**, not that key material was generated inside an HSM or was never exported.
- The code only registers a **public key**; never submit **plaintext private keys/DEKs/KEKs** into a registry following this pattern.
- Does not publish keys via PKI/JWKS or implement consumer trust checks. Nor does it include rotate, revoke, disable, and destroy mechanisms.

## 7. Key registration in PKI, certificates, and verification systems

### 7.1. CSR and private key control

In **PKI (Public Key Infrastructure)**, a party can generate a **Certificate Signing Request (CSR)** containing the public key and certificate request attributes. A CSR normally carries a signature proving ability to use the private key per the applicable format. However:

- **A valid CSR does not automatically prove subject identity**: the CA/RA must still verify domain, organization, user, or workload per policy.
- The CA signs the **certificate** once issuance criteria are met; internal key registration and certificate issuance are distinct operations.
- Relying parties must subsequently verify **trust chain, identity, purpose, validity period, and revocation status** per protocol.
- In mTLS, client certificates authenticate workloads yet **do not replace authorization** for tenants or data.

### 7.2. JWT/JWKS key registration

A token-issuing service can register signing public keys with key ID, algorithm, and issuer, then publish via **JWKS**. Verifiers must pin **trusted issuer and JWKS source**, apply algorithm allowlists, and verify token audience/expiry.

**Never trust an algorithm or key-fetch URL simply because it appears in a client-sent JWT header.** An attacker could supply a self-generated public key and a valid signature under that key; if the verifier does not bind keys to the right issuer, registration records offer no defense.

### 7.3. Key attestation and key custody

In systems using HSMs or secure hardware, some products provide **key attestation** or evidence that a key was generated/stored inside a specific boundary. When compliance requires it, the registry can link key records to attestation references verified against an appropriate trust anchor.

**Attestation is not a universal proof across all device types.** Evidence type, trust chain, timestamp, subject key, and provider policies must be inspected. Never infer from device name or self-declared metadata that a key is guaranteed non-exportable.

## 8. Registration states and the key lifecycle

There is no single mandatory state set for every KMS. A system may design **illustrative** states:

| State | Meaning | Typically permitted operations |
| --- | --- | --- |
| **CREATED / IMPORT_PENDING** | Key just generated or awaiting material import completion. | Supply import data and validate; not yet used in production. |
| **REGISTERED** | Registry holds identifier, metadata, and minimum evidence. | Lookup/inspection; may await approval. |
| **ACTIVE** | Key satisfies usage conditions per policy. | SIGN/VERIFY/ENCRYPT/DECRYPT/WRAP/UNWRAP granted specifically per key usage. |
| **SUSPENDED / DISABLED** | Temporarily pauses some or all usage permissions. | Lookup/audit; cryptographic operations blocked per policy. |
| **RETIRED** | Stopped for new creation; may still be needed to read/verify history. | Legacy VERIFY or DECRYPT if permitted. |
| **REVOKED / COMPROMISED** | Key is no longer trusted within defined scope and timeframe. | Restricted/denied per policy and incident workflow. |
| **PENDING_DELETION / DESTROYED** | Scheduled for destruction or key material destroyed with evidence. | Only relevant audit/metadata actions; no cryptographic use once destroyed. |

This is a **conceptual explanatory model**, not exact states returned by any specific KMS. **REVOKED** for certificates/public keys can mean something different from **DISABLED** for key material in KMS. Never automatically map them to the same boolean flag.

~~~mermaid
flowchart LR
    CREATED["CREATED / IMPORT_PENDING"] --> REGISTERED["REGISTERED"]
    REGISTERED --> APPROVED{"Approved?"}
    APPROVED -->|Yes| ACTIVE["ACTIVE"]
    APPROVED -->|Not yet| REGISTERED
    ACTIVE --> ROTATE["Create and register new key version"]
    ROTATE --> RETIRED["RETIRED: old key"]
    ACTIVE --> DISABLED["DISABLED / REVOKED"]
    RETIRED --> DESTROY["Destroy when no dependencies remain"]
    DISABLED --> DESTROY
~~~

**Design rule:** Registration and activation should be **two separately auditable decisions** when risk demands. Do not automatically activate an imported key in production simply because format validation succeeded.

## 9. Real-world scenario: registering Payment Service event-signing keys

A system consists of **Payment Service**, **Ledger Service**, and a central **Key Registry/KMS**:

### 9.1. Generation and registration

1. The security team grants Payment Service permission to create an **Ed25519 signing key** in production only.
2. The private key is generated inside KMS/HSM if the system supports the algorithm and policy; or generated in a trusted environment and protected via an approved mechanism.
3. Payment Service submits a registration request for the **public key**, key ID/reference, purpose **PAYMENT_EVENT_SIGNING**, and owner set to the authenticated workload identity.
4. The registry validates policy; uses PoP, KMS evidence, or certificates as required. If approval is needed, stores the record in **REGISTERED**.
5. An authorized administrator approves; the system updates status to **ACTIVE** and publishes the public key via trusted registry/JWKS.
6. Ledger Service retrieves the new key version from the trusted source and validates algorithm/issuer/trust before Verifying.

### 9.2. Usage and rotation

1. Payment Service uses only private key **S1** to sign permitted events; KMS checks **SIGN permission**.
2. Each event includes key ID, version, issuer, audience, transaction ID, tenant, and anti-replay data inside the signed payload per protocol.
3. Ledger Service uses registered public key S1, verifies the signature, then **checks business permissions and event ID** before posting to the ledger.
4. When rotating, the system creates **S2**, registers/validates/approves, and **publishes public key S2 before** switching new signing traffic.
5. During the transition window, the system may retain S1 to **verify still-valid old events**, while blocking new signatures after the retirement timestamp.
6. When S1 is compromised, the registry updates state, trust policy, and notifies consumers; all signatures/events potentially forged during the exposure window must be investigated.

**Cryptographically, private key S1 is not needed to verify historical signatures**; a trusted public key and appropriate time policy/evidence are needed. Conversely, if S1 is a private key used to **decrypt** historical data, premature destruction can make data unrecoverable.

### 9.3. What if the key registry is compromised?

An attacker able to alter the mapping from Payment Service to their own public key can make verifiers accept forged signatures if systems **blindly trust the current record**. Hence, the registry is a **trust-boundary component**, requiring:

- Strict write permissions, approvals for public key/owner edits, and separation of duties.
- Immutable logs per platform capability, alerts on fingerprint or trust-anchor replacements.
- Trusted origins for public keys/certificates and version reconciliation.
- Controlled mechanisms for consumers receiving **trust updates**, rather than automatically accepting any newly appearing key.
- Controlled trust-policy rollback plans and security verification of issued records.

## 10. Risks, access controls, and auditing

| Mistake | Consequence | Controls |
| --- | --- | --- |
| Treating public key registration as identity authentication | Attacker registers a fake key under another service's name. | Caller authentication, owner mapping, and PoP/certificates when needed. |
| Comparing only fingerprints without knowing key provenance | Fails to prove public key belongs to the right owner. | Trust anchors, approval workflows, and registration auditing. |
| Letting caller self-select SIGN/DECRYPT/UNWRAP permissions | Privilege escalation for key usage. | Server-side policy and key usage; separate admin and usage roles. |
| Importing plaintext secret keys through a generic endpoint | Key material exposed in transit, logs, or memory. | Use KMS/HSM-supported import, wrapped transfer, and secure channels. |
| Storing private keys in the key registry for lookup convenience | Expands secret exposure surface and mixes scopes. | Registry stores metadata/references; private keys stay in KMS/HSM or dedicated vaults. |
| Rotating aliases without storing key versions | Cannot unwrap/decrypt historical ciphertexts. | Store key ID + key version/KEK reference with ciphertexts. |
| Skipping approval before ACTIVE | Unvalidated key enters production use. | Separate registration gate and activation policy. |
| Reusing PoP challenges multiple times | Replay or binding keys into wrong context. | Fresh challenge, TTL, single use, bound to owner/purpose. |
| Not managing duplicate fingerprints | Same key appears across multiple tenants or services. | Duplicate checks, sharing policy, and risk alerts. |
| Not tracking key dependencies | Destroying a KEK or DEK while data still needs decryption. | Inventory wrapped DEKs, ciphertexts, backups, and retention. |
| Excluding the registry from the threat model | Attacker alters trust mapping to legitimize forged signatures. | Least privilege, edit authorization, auditing, and trust-source verification. |
| Forgetting to update consumers on rotate/revoke | Receiving services reject new keys or keep trusting exposed keys. | Versioned trust distribution and monitoring. |
| Believing non-exportable keys cannot be abused | Adversary hijacking Sign/Decrypt APIs still operates illegitimately. | IAM, usage scoping, and auditing sensitive commands. |
| Logging secrets or raw requests containing private keys | Leaks key material to monitoring systems. | Log only non-sensitive key ID/fingerprint/actor/decision. |

### 10.1. Audit events to record

- **RegisterRequested:** authenticated actor/workload, owner/tenant, key type, usage, request ID, timestamp.
- **ProofVerified / ProofRejected:** verification method, result, reason code; avoid logging raw secrets/challenges unnecessarily.
- **KeyRegistered:** key ID, version, public key fingerprint, KMS provenance/identifier, policy version.
- **KeyApproved / Activated:** approver, granted permissions, timestamp, and evidence.
- **KeyMetadataChanged:** which sensitive metadata changed under which workflow, old/new values, and reason.
- **KeyRotated / Retired / Revoked / Destroyed:** related key references, dependencies, decision, and verification outcomes.

Specifically for changes to **owner, trusted signer, key usage, KEK mapping, or Active state**, set up monitoring, separation of duties, and historical lookup mechanisms for incident investigation.

## 11. Key registration design checklist

Before letting a key be registered and used, answer:

1. **Provenance:** where was the key generated? Does it have adequate entropy, algorithm, and protection level?
2. **Identity:** who requested registration, which owner/tenant, and what is the caller authentication source?
3. **Scope:** is the key for SIGN, VERIFY, ENCRYPT, DECRYPT, WRAP, UNWRAP, or MAC?
4. **Representation:** are SPKI/JWK public keys, certificates, encodings, and key size/curve validated?
5. **Trust:** what proof of possession, certificate, or attestation is required? Verified against the right trust anchor?
6. **Secret handling:** is private/symmetric key material kept outside the registry, out of logs, and transferred via secure mechanisms?
7. **Identification:** how are key IDs, aliases, and key material versions managed?
8. **Conflicts:** how are duplicate fingerprints, repeated requests, concurrent registrations, and tenant isolation handled?
9. **Approvals:** who can REGISTER, who can ACTIVATE, and who can CHANGE POLICY?
10. **Lifecycle:** when to rotate/retire/revoke/destroy; do states properly constrain API permissions?
11. **Dependencies:** which DEKs are wrapped by this KEK; which ciphertexts, certificates, releases, or backups depend on it?
12. **Consumers:** do services update trust on new/revoked keys; do they check issuer/audience/purpose?
13. **Auditing:** can you trace who registered, modified metadata, granted permissions, and approved key usage?
14. **Incidents:** can you rapidly disable keys, revoke trust, restore mappings, and assess impact scope?

## 12. Self-check questions

1. How does **Register key** differ from **generate key** and **activate key**?
2. Why is a public key sitting in a registry insufficient to prove it belongs to Payment Service?
3. What does **Proof of Possession** prove, and what does it **not prove** about the registrant's identity?
4. Are key ID, alias, fingerprint, and X.509 certificate the same thing?
5. When registering DEKs/KEKs, why should plaintext DEKs not be stored in the registry?
6. How must a **BYOK/import key material** workflow protect differently from public key registration?
7. Why should a registry separate REGISTERED and ACTIVE states in high-risk environments?
8. Which version metadata must be stored so AES-GCM data remains decryptable after KEK rotation?
9. What damage can an attacker cause if they hold permission to edit public key mappings in the registry?
10. When switching signing key S1 to S2, why must public key S2 be published before new signing?
11. Does destroying a signing private key render historical digital signatures unverifiable with the public key?
12. If an HSM key is non-exportable, can a service with uncontrolled Sign API permission still abuse the key?
13. For ephemeral ECDHE private keys, is it necessary to record key material in a durable registry?
14. Which metadata/audit fields help investigate a fraudulent key registration operation?

**Key takeaway:** **Register key** is the step of bringing a key into a **controlled governance and trust system**, not merely saving an identifier. Safe registration requires **authenticating callers, verifying provenance and algorithms, binding owner/usage/version, proving possession or key source when appropriate, separating registration from activation, enforcing permissions, and auditing**. A sound key registry enables KMS/HSM, digital signatures, symmetric encryption, and envelope encryption to operate consistently throughout the key lifecycle while reducing risks of misusing keys, spoofing identities, and losing data upon revocation or destruction.
