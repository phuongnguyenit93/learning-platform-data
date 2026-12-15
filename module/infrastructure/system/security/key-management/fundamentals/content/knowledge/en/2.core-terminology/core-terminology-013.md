# Key Revocation

## 1. What Is Key Revocation?

**Key revocation** is the act of **withdrawing usage permissions or trust in a cryptographic key** before the time the key would otherwise remain accepted, or when an event makes continuing to trust the key unsafe. The goal is to stop the key from being used for unauthorized operations and limit damage from data, sessions, or signatures bound to that key.

A key may be revoked for many reasons:

- **Suspected or confirmed key compromise**: private key copied, DEK appeared in logs, KEK accessed without authorization.
- **Owner or permission changes**: employee leaves organization; service decommissioned or loses data processing rights.
- **Key no longer trustworthy**: flawed key generation process, algorithm/configuration deemed weak, certificate misissued, or identity info no longer accurate.
- **Key outside operational scope**: project ended, partnership terminated, or policy changed.
- **Incident response**: urgent need to block decryption, signing, or key wrapping with a specific version.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, key revocation is part of the key lifecycle: **generation → provisioning → storage → usage → rotation → revocation → destruction**. It connects directly to symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

**Crucial point:** Revocation is a decision **about usage permissions and trust**, not a cryptographic operation that automatically makes leaked key copies vanish. How effective revocation is depends on where the key resides, where trust decisions are enforced, and how quickly counterparties can update.

## 2. Distinguishing Revocation from Rotation, Disablement, Expiration, and Destruction

The following terms often appear in the same workflow yet solve different problems.

| Term | Meaning | What to Note |
|---|---|---|
| **Key rotation** | Generating/switching to new key material or a new version to replace an old key in operations | Old key may still be used to read historical data; rotation alone does not stop an attacker using a copy of the old key |
| **Key revocation** | Withdrawing usage permissions or deciding to no longer trust a key/certificate | Must have enforcement mechanisms and notifications to verifying/consuming components |
| **Key disablement** | Moving a key into a state where the management service disallows performing operations | In KMS, this is often the technical mechanism enforcing revocation; cannot block key copies already exported from KMS |
| **Key expiration** | Key or certificate passes its defined validity deadline | Can occur on schedule, not necessarily due to an incident; requires expiration-checking policies |
| **Key destruction** | Eliminating the ability to recover/use key material within the control scope | Can make encrypted data undecryptable; requires reviewing backups, caches, and copies |
| **Access revocation** | Stripping an identity's permissions toward an API/key | Key can still work for remaining identities; may suffice when there is no sign of key exposure |

**Example:** An employee leaves, yet the private key never left the HSM, access is gone, and there is no sign of breach. The organization can revoke account permissions, revoke certificates tied to the identity if needed, and consider rotation per policy. Conversely, if the private key was copied, simply disabling the account is insufficient: parties must stop trusting the old key, keys must be replaced, and consequences remediated.

Also distinguish **stopping use of a key to create new data/signatures** from **stopping acceptance of a key when reading or verifying old data**. Systems may need to decrypt historical records with old versions during a transition phase; when a key is compromised, retaining decryption permissions for the old version is a tightly controlled risk decision.

## 3. Revocation Works Differently by Key Type

### 3.1. Symmetric Keys: AES Keys, DEKs, and KEKs

A symmetric key can encrypt and decrypt the same dataset. If a **Data Encryption Key (DEK)** is compromised, anyone holding the DEK and related ciphertext can decrypt locally without calling the service. Therefore:

1. Stop creating new ciphertexts with the exposed DEK and block operations using it in the service.
2. Identify data, backups, and systems using the DEK.
3. Generate a new DEK, re-encrypt data needing protection, and migrate readers/writers to the new version.
4. Control old data/plaintext and old copies; note that data already decrypted by an attacker cannot be made secret again simply by changing keys.

For a **Key Encryption Key (KEK)** wrapping DEKs in envelope encryption, assess specific exposure level:

- **Scheduled rotation, no suspected exposure**: DEKs can be rewrapped with a new KEK without re-encrypting all data, if design permits.
- **Compromised KEK**: an attacker may be able to unwrap old DEKs they collected alongside the KEK. Rewrapping protects active copies after cutover, yet **cannot invalidate old encrypted DEKs, ciphertexts, or old KEKs the attacker already saved**. Investigate scope and consider generating new DEKs and re-encrypting affected data.
- **KEK unexposed but a service's decrypt permission hijacked**: revoking KMS usage permissions and remediating the service identity can be the first measure; still evaluate whether any DEKs/plaintext were extracted.

Revoking or disabling a KEK in KMS does not delete DEK material already fetched by applications and held in RAM, caches, logs, or backups.

### 3.2. Private Keys Used for Digital Signing

With digital signatures, the **private key** creates signatures and the **public key** verifies signatures. Public keys are inherently publishable. When a private key is compromised:

- An attacker can produce mathematically valid signatures.
- Replace the private key and notify verifiers so they stop accepting the old key per policy.
- If using **PKI digital certificates**, revoke the related certificate, publish status via CA mechanisms, and update trust configurations.
- If applications distribute public keys directly, remove or mark untrusted at **every verifier**, including active app instances, gateways, and caches.

An old signature **may still verify mathematically** after the private key is revoked. Whether to accept signatures created **before the incident timestamp** is a question of trustworthy signing time, certificates, timestamps, and validation policy. Never automatically treat all past signatures as forged, nor blindly trust every signature just because `Verify` returns success.

### 3.3. Public Keys Used for Encryption or Key Agreement

If a decryption private key is exposed, data previously encrypted to the corresponding public key may be readable if an attacker saved ciphertexts. Replace the key pair, stop encrypting new data to the old public key, and evaluate re-encrypting stored data.

For key-exchange protocols, identify which long-lived key authenticates identity and which session keys were derived. Revoking a certificate or long-lived private key affects **new connections once the checking party updates status**; it does not automatically invalidate already-established sessions or erase stolen session secrets. Response depends on the protocol and forward secrecy properties.

### 3.4. JWT Signing Keys, API Tokens, and Distributed Systems

When a JWT or token signing key is compromised:

- Attackers can mint tokens with valid signatures until verifiers reject that key.
- Changing **`kid`** (key ID) or issuing a new key does not automatically make verifiers reject tokens signed with the old key.
- If verifiers fetch keys via JWKS, review **cache TTLs**, key refresh behavior, and policies to reject a revoked key ID.
- Issued tokens may remain valid until expiry, unless there are revocation/token denylist mechanisms, session versioning, or changed signature acceptance policies.
- Related refresh tokens or login sessions must be revoked if the risk model requires it.

This is a classic illustration that **revocation is distributed**: every verifier must genuinely receive and enforce revocation information.

## 4. Digital Certificate Revocation: CRL, OCSP, and Limitations

In **Public Key Infrastructure (PKI)**, a **digital certificate** binds a public key to a subject and is signed by a Certificate Authority (CA). Certificate revocation announces that the certificate is no longer trusted per policy, even before its stated expiration date.

| Mechanism | How It Works | Limitations to Know |
|---|---|---|
| **CRL (Certificate Revocation List)** | CA publishes a list of revoked certificates; checkers download and check per policy | List has update intervals, can lag; clients must download and actually check |
| **OCSP (Online Certificate Status Protocol)** | Checker queries a responder for a certificate's status | Depends on availability, caches, and policy when results cannot be fetched |
| **OCSP stapling** | Server attaches a signed OCSP status response during handshake per supported protocol | Still depends on freshness/expiry of the response and how clients verify |
| **Internal trust list / denylist** | System actively rejects specific fingerprints, certificate serials, or key IDs | Must distribute completely and prevent stale caches from continuing to accept |

When checking PKI status, authenticate the origin and signature of responses, validity timestamps, and relation to the proper certificate/CA. If status lookup fails, both **fail-open** (still accept) and **fail-closed** (reject) carry operational and security consequences; policy depends on application type and trust requirements. Never assume all browsers or TLS libraries handle revocation identically.

**Certificate revocation does not delete the private key** from a compromised device. Someone holding the private key can still create signatures; those signatures will be rejected **only where status/trust checks are properly enforced**.

## 5. When to Revoke Immediately vs. on Schedule?

| Situation | Action Direction |
|---|---|
| Transaction-signing private key discovered in a public repository | Revoke/lock trust immediately, replace key pair, and audit signature history |
| DEK logged in production logs accessible out of scope | Stop using DEK, investigate affected data, create new DEK and re-encrypt if needed |
| Service account hijacked to call KMS decrypt | Strip identity/access rights, scope decrypt requests, assess DEK/plaintext exposure, and decide key replacement |
| Active TLS certificate identified with wrong identity or exposed private key | Revoke certificate, issue new certificate/key, and update servers/clients |
| KEK due for rotation, no signs of incident | Activate new KEK, rewrap or keep historical version per design, test then retire old KEK |
| Normal user leaves company, key inside HSM with no sign of exposure | Revoke permissions and identity, review policies/certificates, decide key replacement by responsibility scope |

Not every event should turn into **immediate key destruction**. Destroying before inventorying dependent data can cause permanent data loss. Yet during a severe breach, prolonging old key usage for operational convenience can worsen damage. Procedures must define authority, emergency thresholds, and service continuity plans.

## 6. Key Revocation Workflow in Real Systems

A sound workflow must both **block insecure key usage** and maintain access to valid data within acceptable risk.

~~~mermaid
flowchart TD
    A["Detect risk / revocation request"] --> B["Verify key identity, purpose, and blast radius"]
    B --> C{"Suspected key leak or abuse?"}
    C -->|Yes| D["Isolate permissions, block operations, and emergency notify"]
    C -->|No| E["Plan version transition"]
    D --> F["Generate or activate replacement key"]
    E --> F
    F --> G["Migrate apps, data, certificates, and verifiers"]
    G --> H["Check old records, caches, backups, and dependents"]
    H --> I{"Revocation criteria met?"}
    I -->|No| G
    I -->|Yes| J["Disable / officially revoke"]
    J --> K["Audit and schedule retention or controlled destruction"]
~~~

### Step 1: Identify Exact Key and Impact

Gather **key ID, key version, algorithm, key usage, owner, tenant, application**, environment, and parent/child key relationships (KEK/DEK). Determine whether the key resides in HSM/KMS or was exported, where it is cached, and where verifiers check trust. Never rely solely on an alias since an alias may point to another version.

### Step 2: Classify Incident and Decide Isolation

If signs of key exposure exist, prioritize stopping bad actors from calling APIs or using compromised identities. Measures may include **disabling key versions**, revoking IAM, blocking principals, revoking certificates, shutting down abused endpoints, and invalidating sessions. Note the risk of disrupting historical data reads when disabling keys.

Non-emergency cases can maintain a controlled **overlap** window for applications to transition. Emergencies may require accepting temporary degraded functionality for safety.

### Step 3: Create Replacement Key and Switch New Write Paths

Generate keys via CSPRNG/HSM/KMS, confirm algorithm and access policies, test with a limited group, then switch new **encrypt/sign/wrap** tasks to the new key. Simultaneously update certificates, trust stores, JWKS, or routing configs across the system.

### Step 4: Handle Old Data and Artifacts

Depending on key type:

- Compromised DEK: generate a new DEK and **decrypt then re-encrypt** affected records inside a controlled channel.
- Scheduled KEK rotation: can **rewrap DEKs**; if KEK compromised, also assess old encrypted DEK/ciphertext copies the adversary already collected.
- Compromised signing key: swap key pairs, update verifiers, address issued tokens/certificates, and decide how to trust historical signatures.
- Compromised asymmetric encryption key: stop using old public key, inspect data encrypted to it, and replace keys.
- Active sessions using old keys: evaluate terminating sessions, reissuing tokens, or re-establishing connections.

A transitioning system must know clearly **which version** each ciphertext belongs to; otherwise it easily enters a state where the new key works yet old data cannot be decrypted.

### Step 5: Propagate State to All Enforcement Points

Revocation status must be enforced by authoritative components: KMS/HSM, IAM, signature-verifying apps, CAs, API gateways, PKI libraries, or token systems. Account for caches, un-updated instances, offline clients, and older software releases.

### Step 6: Verify and Record Evidence

Confirm via deliberate testing:

- New **encrypt/sign/unwrap** requests using the revoked key are rejected at enforcement points.
- Flows using the replacement key work properly without losing data.
- Verifiers reject new signatures/tokens carrying keys no longer trusted per policy.
- Historical data read scenarios match organizational decisions.
- Events **who requested, who approved, who executed, outcome, and timestamp** are written to audit logs.

Once transition criteria are met, the key can be marked disabled/revoked; old key material is retained or destroyed per data, compliance, and recoverability policies.

## 7. Example: Revoking a KEK in an Envelope Encryption System

Suppose a Java application stores customer records with AES-256-GCM. Each record has its own **DEK**. DEKs are encrypted under **KEK v1** managed by KMS.

~~~text
Before key replacement:

Record X
  ├── ciphertext + nonce + authentication tag
  ├── encrypted DEK (wrapped by KEK v1)
  └── key reference = KEK v1

KMS
  └── KEK v1: ACTIVE
~~~

If KEK v1 reaches scheduled rotation without compromise:

1. KMS creates or activates **KEK v2**.
2. Application begins wrapping new DEKs with KEK v2.
3. Each record has its **encrypted DEK rewrapped** from v1 to v2 under controlled access permissions.
4. Read back migrated records using KEK v2 and verify AEAD tag/AAD; record migration status per record.
5. When no data needs v1 and all backups are handled appropriately, disable v1, then consider destruction per policy.

~~~text
After rewrap:

Record X
  ├── ciphertext + nonce + authentication tag (unchanged)
  ├── encrypted DEK (wrapped by KEK v2)
  └── key reference = KEK v2

KMS
  ├── KEK v1: DISABLED / RETIRED
  └── KEK v2: ACTIVE
~~~

**Security condition:** The flow above is for normal rotation. If v1 was captured by an adversary along with old encrypted DEKs and ciphertexts, **rewrapping alone cannot revoke decryption capability from the dataset the adversary already copied**. Investigate scope and potentially replace DEKs, re-encrypting affected records. If data was already exposed earlier, post-incident actions only prevent future risk and limit further impact.

### Illustrative Application Logic

The Java-style pseudocode below places unwrapping at **KMS**. KMS is responsible for authentication, authorization, checking key state, and rejecting operations when a key version is disabled/revoked. Having the application read a status flag in a database itself is insufficient to guarantee revocation.

~~~java
byte[] readEncryptedRecord(User user, EncryptedRecord record) {
    // Authorizer checks record read permission by user and tenant.
    authorizer.requireRead(user, record.tenantId(), record.recordId());

    // KMS authenticates workload identity, checks permissions and KEK state.
    // If key version is no longer permitted for use, unwrap fails.
    byte[] dek = kms.unwrap(
        record.keyVersion(),
        record.encryptedDek(),
        record.encryptionContext()
    );

    try {
        return aesGcmDecrypt(
            dek,
            record.nonce(),
            record.ciphertextWithTag(),
            record.authenticatedMetadata()
        );
    } finally {
        Arrays.fill(dek, (byte) 0); // Reduce lifetime of byte[] holding DEK.
    }
}
~~~

This is **pseudocode**: interface and method names are hypothetical; KMS APIs differ. Zeroing byte arrays is best-effort exposure reduction within application control, not a guarantee of wiping all copies in the JVM/provider. Avoid logging keys and plaintext, control caches, use AAD/encryption context properly, and handle revoked-key exceptions as expected operational conditions.

## 8. Example: Signing Key Revoked Yet Tokens Still Accepted

Suppose a system has a gateway and three services verifying JWTs with the corresponding public key **K-sign-v1**:

~~~text
T0: Signing service creates JWT with private key v1.
T1: Private key v1 is exposed; system detects incident.
T2: Signing service switches to private key v2.
T3: Gateway updates JWKS; Service A has also updated.
T4: Service B and Service C still hold cached public key v1.
T5: Attacker mints new JWT with private key v1.
~~~

If Service B/C still accept key v1, forged JWTs **can still verify as valid signatures** at those two services. Therefore, signing key revocation workflows must address key acceptance policies, caches, and issued tokens. Some systems must bump session versions, block tokens by identity, and force users to re-authenticate.

Never assume removing public key v1 from the JWKS endpoint immediately purges v1 from every cache. Nor equate a valid signature with valid access: verifiers must check allowed algorithms, issuer, audience, expiry, scopes, and application conditions.

## 9. Designing Policies and Auditing for Key Revocation

A sound key management organization should pre-define **who can revoke**, **trigger conditions**, **propagation speed**, **impact on old data**, and **confirmation evidence**.

| Policy Topic | Design Questions |
|---|---|
| **Operation permissions** | Which roles can disable/revoke key versions, edit policies, create replacement keys, or schedule deletion? |
| **Separation of duties** | Are one approver and one executor required for destruction? Is there an audited emergency path? |
| **Blast radius** | Which apps, tenants, records, certificates, tokens, and backups rely on the key version? |
| **Revocation RTO** | Within what maximum timeframe must the system block use of a compromised key? |
| **State propagation** | How do caches, offline devices, gateways, and verifiers update policies? |
| **Old key retention** | How long must historical data be decrypted? When is destruction allowed? |
| **Recovery** | Is there a plan to recover legitimate data without accidentally re-enabling a compromised key? |
| **Auditing** | Record who/which request/which approval/which action/which key ID/version/what outcome, while avoiding logging key material or plaintext? |

Auditable events include: exposure indicator detection, revocation request, approval, disable or revoke, creation and activation of new version, rewrap/re-encrypt, certificate replacement, verifier updates, negative testing, deletion schedule, and completion confirmation.

Never write **plaintext DEKs, private keys, valid access tokens, or sensitive data contents** into incident logs. Read access to audit logs must be restricted commensurately.

## 10. Common Failures and Preventive Measures

| Design/Operational Mistake | Consequence | Mitigation |
|---|---|---|
| Changing only alias/kid and assuming old key is revoked | Verifiers or apps still use old key material | Enforce rejection at KMS and all verifiers; test from multiple points |
| Turning off KMS key while copies of key material remain outside KMS | Holders of copies still decrypt/sign locally | Inventory exports, caches, and backups; minimize export locations |
| Accidentally revoking KEK before migrating data | Valid data becomes undecryptable | Classify incidents, prepare migration plans and emergency modes |
| Only rewrapping DEKs when KEK leaked and old data was copied | Fails to remediate decryption capability on stolen dataset | Assess scope, replace DEKs and re-encrypt when needed |
| Ignoring CRL/OCSP/trust stores and caches | Clients still trust revoked certificates | Check real status, cache policies, and propagation capability |
| Forgetting JWTs, active sessions, or offline clients | Insecure tokens and connections remain accepted | Invalidation policies, session renewal, and latency controls |
| Not knowing which key version records belong to | Cannot transition/recover accurately | Store key ID/version and required metadata alongside ciphertext |
| Having no runbook or rehearsal | Slow response, wrong actions, prolonged outages | Rehearse revocation workflows, failure testing, and safe rollbacks |
| Destroying keys while backups still need decryption | Irrecoverable data loss | Check dependencies and retention before destruction |
| Treating valid historical signatures as inherently trustworthy | May accept forged artifacts created after key compromise | Apply timestamps, evidence, and point-in-time trust policies |

## 11. Test Criteria to Confirm Successful Revocation

Revocation must be tested at **real enforcement points**, not just in metadata tables. The following matrix can be used in test environments:

| Scenario | Expected Outcome |
|---|---|
| Call KMS decrypt/unwrap with ACTIVE version and proper permissions | Processed normally |
| Disable key version; continue calling decrypt/unwrap via KMS | KMS rejects per state and policy |
| Principal loses KMS permission while key version remains ACTIVE | That principal is denied; properly authorized services still work |
| Signing service switches to v2; verifier revoked v1 | New signatures/tokens relying on v1 are rejected per policy |
| Un-updated verifier or stale v1 cache | Risk of continuing to accept v1 detected; cache remediation triggers |
| Record rewrapped under KEK v2 | Read via v2 path; no silent dependency on v1 |
| Old key destroyed after migration | No mandatory records/backups require that key for lawful recovery |
| Revocation operation invoked by unauthorized user | Rejected and logged appropriately in audit logs |

Test results must record timestamp, version, caller identity, environment, and rejection error. One passing test on one instance does not prove all instances, deployment regions, or clients enforce the revoked state.

## 12. Self-Check Questions

**1. If a KEK is disabled in KMS, does someone holding a plaintext KEK copy lose the ability to unwrap DEKs?**

**Answer:** No. Disabling blocks the usage path through KMS; it does not stop someone who already holds the key material from running the algorithm outside KMS.

**2. Can rotation and revocation happen at the same time?**

**Answer:** Yes. When revoking an old key due to compromise, systems typically create/activate a new key and shift dependencies to it. Yet rotation does not automatically replace revoking trust in the old key.

**3. Why does revoking a JWT signing private key not automatically invalidate all old tokens?**

**Answer:** Because verifiers may continue accepting the old public key or hold stale caches. Tokens may still satisfy expiry conditions and signature checks. Verification policies, caches, and session/token handling must be updated per system model.

**4. Why does digital certificate revocation not equal deleting the private key?**

**Answer:** Certificate revocation is a notification/trust-withdrawal mechanism. It does not erase a copied private key; clients must perform checks and reject the certificate per policy.

**5. When is re-encrypting needed instead of only rewrapping?**

**Answer:** Replacing a DEK or reducing data exposure from a compromised DEK/KEK may require re-encrypting data with a new DEK. Normal rewrapping changes only the DEK protection layer; it does not change data ciphertexts or erase old copies an adversary already took.

**6. What testing proves revocation better than merely seeing a `REVOKED` status flag?**

**Answer:** Testing actual cryptographic requests being rejected at KMS/verifiers, confirming caches and instances updated, valid data still processing properly, and audit evidence recorded for events.

## 13. Remember

**Key revocation** is the process of withdrawing **usage permissions and trust** for a key within controllable bounds. A secure revocation workflow must answer: **Which key? Why revoke? Who enforces? Who still trusts or holds copies? Which data/signatures/tokens are affected? When can full disablement and destruction occur?**

Therefore, key revocation must be designed together with **key lifecycle, IAM, KMS/HSM, certificate validation, rotation, envelope encryption, version management, auditing, and data recovery**. What determines effectiveness is not merely flipping a state flag, but verifying that active components have stopped using or trusting the unsafe key according to policy.
