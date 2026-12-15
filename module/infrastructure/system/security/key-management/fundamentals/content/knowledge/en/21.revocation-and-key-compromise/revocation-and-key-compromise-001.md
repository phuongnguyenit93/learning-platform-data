# What Is Key Compromise? — Detecting, Assessing, and Responding When Cryptographic Keys Lose Security

## 1. Concept of Key Compromise

**Key compromise** is a state in which **the confidentiality, integrity, control, or trustworthiness of a cryptographic key no longer satisfies its original security assumptions**. The most intuitive case is when a **private key, KEK, DEK, or MAC key is obtained by an unauthorized party**. However, key-related incidents can also arise as **abuse of signing/decryption APIs**, unauthorized modification of key policies, substitution of public keys/trust anchors, or key material generated from an insecure randomness source.

For example, a Java system uses an **AES-GCM DEK** to encrypt invoice data and uses KMS to protect the DEK. If the plaintext DEK is written into logs, anyone with permission to view those logs may be able to decrypt the related ciphertexts. Even though KMS still keeps the KEK secure, **a DEK copy that has appeared outside its permitted boundary** must be investigated as a key incident.

Another example: a private signing key **never leaves the HSM**, but an attacker compromises a workload identity permitted to call **Sign** and requests signing a fraudulent payment instruction. This is **abuse of key-usage capability**; there is no evidence yet that the raw private key was extracted. The impact on transactions can still be severe even though the non-exportable property of the key material has not been broken.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Revocation and compromise** chapter. The topic connects the entire key lifecycle—**generation → provisioning → storage → usage → rotation → revocation → destruction**—with symmetric and asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Key point:** When saying “a key is compromised,” you must specify **which key, whether material or usage capability is affected, how far the evidence goes, what an adversary can do with that key, and which ciphertexts/signatures/services still depend on it**. “The key has been changed” is not enough to claim the incident is resolved.

### 1.1. Which keys can be compromised?

| Key type | Material to protect | Consequences if control is lost |
| --- | --- | --- |
| **Symmetric DEK** | AES/AEAD key used directly to encrypt payloads | Ciphertexts encrypted with the DEK can be decrypted or manipulated depending on mode, data, and attack conditions |
| **KEK / wrapping key** | Key used to wrap DEKs | Multiple dependent wrapped DEKs can be unwrapped, expanding the blast radius |
| **HMAC/MAC key** | Secret shared between tag generator and verifier | Any party with the secret can forge tags; two parties sharing the secret cannot be distinguished from the HMAC alone |
| **Private signing key** | RSA-PSS/ECDSA/Ed25519 private material | Forged signatures can be created to impersonate the signing subject under the trust policy |
| **Private decryption key** | RSA-OAEP/recipient private key | Wrapped DEKs or data encrypted to the corresponding public key can be decrypted |
| **Key-agreement private key** | ECDH/X25519 long-term or ephemeral secret | Sessions/key establishment may be affected depending on protocol, authentication, and forward secrecy |
| **Root/intermediate CA private key** | CA certificate signing key | Fraudulent certificates accepted by parties trusting the CA can be issued; scope is typically very large |
| **KMS/HSM credentials, grants** | API permissions to use keys rather than raw material | Unauthorized Sign/Decrypt/Unwrap within the granted principal's scope |

A **public key** is generally **not a secret**. Many parties being able to read a public key is normal. The risk is **replacing a trusted public key with an attacker's key**, hijacking public-key distribution authority, or exposing the **corresponding private key**.

### 1.2. Key confidentiality differs from key-usage permission

Two questions must be separated:

1. **Has the attacker obtained raw key material?** If yes, the attacker can use the key outside KMS/HSM and retain copies even after the organization revokes permissions.
2. **Can the attacker ask the system holding the key to perform operations?** If yes, the attacker can create signatures or decrypt via API without possessing the raw key bytes.

A **non-exportable** key usually makes extraction via normal APIs difficult or impossible, but it does not by itself prove the system has no **signing/decryption oracle**. Conversely, revoking an IAM grant can stop API abuse but **cannot revoke a raw key that has already been copied**.

## 2. Situations to distinguish before drawing conclusions

The term “compromise” is often used broadly in incident response. To avoid over-inference, clearly classify the **affected target** and the **level of evidence**.

| Situation | What is known | What cannot be inferred automatically |
| --- | --- | --- |
| **Confirmed raw-key exposure** | Raw private/secret key found outside policy or evidence of extraction | Not guaranteed the attacker obtained all related ciphertexts |
| **Suspected key compromise** | Suspicious indicators exist, but key bytes exposure is not yet proven | Must not report “raw key exposure confirmed” |
| **Unauthorized crypto operation** | Sign/Decrypt/Unwrap called outside business authorization | Does not by itself prove KEK/private key was exported from HSM |
| **Compromised key-management principal** | IAM credential/token/key-admin role hijacked | Scope depends on grants, logs, and duration |
| **Public-key/trust substitution** | Registry, JWKS, certificate, or truststore altered | Does not imply the original raw private key leaked |
| **Weak key generation** | RNG/entropy/algorithm/provenance flaw | Not certain each key was guessed, but trust may no longer hold |
| **Nonce/IV misuse** | For example, AES-GCM nonce repeated under the same DEK | Raw DEK not necessarily disclosed, yet data/tags can be severely damaged |
| **Storage/backup exposure** | PKCS#12 file, secret vault export, or snapshot containing keys readable without authorization | Must check password/ACL, copies, and access evidence |

### 2.1. Confirmed, suspected, and potentially impacted

Three distinct levels of assertion:

- **Confirmed:** Direct, reliable evidence exists that key material or an operation left its permitted boundary.
- **Suspected:** Telemetry, access permissions, or anomalous indicators raise the possibility of compromise; evidence is not yet sufficient to confirm.
- **Potentially impacted:** Keys or data within a domain the attacker **could** have reached, requiring scoping and investigation.

A **heap dump containing a plaintext DEK** in a location accessible to unauthorized people is a finding that must be treated seriously. However, without evidence of who downloaded the dump, you must distinguish **DEK appeared outside its standard boundary** from **a specific party read it**.

### 2.2. Key compromise differs from credential compromise

A hijacked **short-lived workload token** may allow an attacker to call KMS Sign during its validity period. Once the token/grant is revoked, the abuse path can be blocked. Without evidence of key export, you should not claim the raw HSM key leaked.

However, **signatures already created** or **plaintext DEKs returned by KMS** during the compromise window still have consequences. The impact assessment must examine **operation outputs**, not only raw key material.

### 2.3. Compromise does not always mean immediate destruction

For a **private decryption key** suspected of compromise, destroying the key immediately before establishing a data recovery path can cause severe data loss, while if the attacker already holds a copy, destroying it at the source does not erase their copy. Perform **containment, evidence preservation, migration, and destruction approval** according to risk—never a blind deletion.

## 3. Why is key compromise more dangerous than losing an ordinary password?

Cryptographic keys typically protect **large volumes of data, multiple sessions, or multiple recipients**. A single exposed key can affect **both historical data stored in the past** and **future operations** until every party genuinely transitions to a new key.

### 3.1. Confidentiality, integrity, authenticity, and availability

| Property | Example impact of key compromise |
| --- | --- |
| **Confidentiality** | An attacker with a DEK/recipient private key can read corresponding captured ciphertexts |
| **Integrity** | An attacker with an AEAD key or MAC key can forge valid messages/tags within certain scopes |
| **Authenticity** | An attacker with a private signer or Sign API access can forge impersonating signatures |
| **Authorization boundary** | A workload with broad Unwrap permissions can become a “confused deputy” reading wrong-tenant data |
| **Availability** | Improperly sequenced key revocation/destruction breaks Decrypt access or TLS/JWT verification |
| **Auditability / trust** | Forged signatures, forged tokens, or altered trust anchors undermine evidence trustworthiness |

A **mathematically valid digital signature** does not by itself prove a business action was approved. If a private signer is exposed, an attacker can sign forged content. A **valid HMAC** likewise cannot distinguish which party generated the tag when both share the MAC key.

### 3.2. Forward secrecy does not solve every problem

Protocols like TLS 1.3 can use **authenticated ephemeral key agreement** to reduce the impact of exposing certain long-term authentication keys on **traffic of completed sessions**, under appropriate security assumptions and deployment conditions.

However, if a **long-lived application DEK** is transmitted inside TLS and then stored at both endpoints, TLS forward secrecy **does not make that DEK disappear**. Key compromise must be assessed according to the **actual key type and protocol**, rather than assuming “TLS was used” eliminates risk to data at rest.

### 3.3. A KEK's blast radius is larger than a single DEK

In envelope encryption:

~~~text
      KEK-prod-v3
         |
   Wraps multiple DEKs
      /      \
   DEK-A    DEK-B
    |         |
  Tenant A  Tenant B
  ciphertext ciphertext
~~~

If raw **DEK-A** leaks, the scope is primarily ciphertexts depending on DEK-A. If raw **KEK-prod-v3** leaks, an attacker can unwrap **multiple wrapped DEKs** if they also possess those blobs. Therefore, you must inventory the full **KEK → wrapped DEK → ciphertext → tenant/backup** relationship.

That does not mean all data was read: it still depends on whether the attacker obtained ciphertexts/wrapped blobs, operation permissions, algorithms, versions, and evidence. Yet the **potential blast radius** is typically much larger.

## 4. Attack surface across the key lifecycle

Key compromise can originate at many stages, not only when a secret file is stolen.

| Stage | Typical failure | Required indicators / protections |
| --- | --- | --- |
| **Generation** | Weak RNG, predictable seed, non-compliant algorithm/key size | CSPRNG/KMS/HSM, self-tests, provenance, key inventory |
| **Provisioning/distribution** | Sending raw key via chat/email, encrypting to spoofed public key | Recipient authentication, wrap/HPKE/TLS, manifest/audit |
| **Storage** | Private key in Git/container image, overly broad backups, weak PKCS#12 password | ACLs, secret manager/HSM, scanning, backup encryption/retention |
| **Usage** | Overly broad Sign/Unwrap APIs, missing tenant authorization | IAM least privilege, per-operation policy, anomaly detection |
| **Rotation** | Alias switched without changing key material, old version not revoked | Actual key version telemetry, cutover/negative tests |
| **Backup/DR** | Snapshots retaining old out-of-scope secrets, restore reviving revoked grants/trust | Inventory, controlled recovery, revocation epoch |
| **Revocation** | Disabled in KMS while clients keep trusting old signing key | Trust propagation, JWKS/cert cache invalidation |
| **Destruction** | Deleting one copy while raw key persists in dumps/partners | Dependency graph, destruction evidence, residual risk |

### 4.1. In source code and CI/CD

Keys can appear through:

- Hardcoding **AES/HMAC secrets**, private keys, or keystore passwords.
- Committing **.p12/.jks/.pem** files containing private material; Git history preserves old versions.
- CI logs, command-line arguments, deployment manifests, or environment snapshots.
- Test fixtures copying **production keys** into environments lacking equivalent protection.
- Container image layers, artifact registries, cached build outputs, and shared files.

A secret scanning alert does not by itself prove an attacker used the key, but it is a **signal to assess scope and decide on rotate/revoke**. Removing the secret line from the current branch **does not remove copies in history, registries, or clones**.

### 4.2. In process memory

When a **GenerateDataKey/Unwrap** API returns a plaintext DEK, the plaintext can exist in **SDK responses, SecretKey objects, heap, native buffers, logs, dumps, or caches**. An attacker able to debug/dump the process can retrieve the key even while the KEK remains safe in KMS.

Calling **Arrays.fill** only zeroes the array controlled by application code; it does not prove the JVM or crypto provider retains no copy. Managing heap dumps, debuggers, crash reports, and plaintext key lifetimes is part of lifecycle protection.

### 4.3. In HSM/KMS

An HSM can restrict raw key export, yet **KMS/HSM API misuse** can still occur via:

- Hijacked credentials, overly broad IAM roles, or unrevoked tokens.
- Principals granted **Sign/Decrypt/Unwrap** on keys for the wrong purpose/tenant.
- A signing service accepting arbitrary messages without business authorization.
- Unauthorized modification of KMS key policies/admin grants.
- Backup/replication/import of material violating non-exportable boundaries.

**Protecting key material and protecting key-usage permissions are two independent layers.** Both must have auditing and testing.

## 5. Indicators of compromise and limits of evidence

Detecting key compromise usually relies on **multiple evidence sources**, not a single log line.

### 5.1. Technical signals

1. **Secret scanning:** Detecting private keys/KEKs/DEKs/HMAC secrets in repositories, artifacts, logs, or public storage.
2. **KMS/HSM anomaly:** Spikes in Sign, Decrypt, Unwrap, Export, or ChangePolicy; unusual principals/regions.
3. **IAM drift:** Workloads receiving broader grants, or break-glass roles used outside approved changes.
4. **Certificate/JWKS event:** Public keys/trust anchors altered without a change ticket or fingerprint mismatch.
5. **Application errors:** Increased GCM authentication tag failures, signature mismatches, message replays, or certificate chain errors after a change.
6. **Storage exposure:** Backups/heap dumps/keystores readable by unnecessary principals.
7. **Cryptographic hygiene:** Reused AES-GCM nonces, faulty RNG, weak ECDSA signature nonces, or parameter downgrades.
8. **Known unauthorized operation:** A confirmed signature, token, or transaction created outside the approval workflow.

### 5.2. Signals insufficient in isolation

A JWT Verify failure **does not by itself prove the private signing key leaked**: the cause may be a stale JWKS cache, clock skew, algorithm mismatch, or misconfigured issuer.

A KMS AccessDenied event **does not by itself prove an attacker obtained a DEK**: it may mean the policy blocked the call properly. Conversely, the absence of AccessDenied **does not prove there was no abuse** if the attacker used hijacked legitimate permissions.

A key file successfully read by a service **does not prove every copy leaked**; however, if policy requires private material to be non-exportable and a file exists outside the HSM, **the protection boundary assumption has been violated** and must be assessed.

### 5.3. Evidence must be preserved during investigation

Within IR policy scope, retain:

- **Key ID/version, owner, purpose, environment, algorithm, provider**.
- **Principal, operation, timestamp, request/correlation ID**, KMS/HSM response metadata.
- **Change records, IAM grants, certificate/JWKS fingerprints**, and key state over time.
- **Storage access logs**, where the secret appeared, CI/artifact URLs or references.
- Related **ciphertext/wrapped DEK/signature references** and affected consumers.
- Timeline from earliest plausible exposure to containment/rotation/trust propagation.

**Do not copy raw DEKs/private keys into tickets or audit logs as “proof.”** If sensitive material must be collected for investigation, follow an approved forensic procedure, restrict access, and protect that evidence itself.

## 6. Assessing blast radius with a key dependency graph

The first question after identifying a key at risk of compromise is not “where do we switch the alias?” but **“which assets can this key affect?”**.

### 6.1. What information does a key inventory need?

| Attribute | Example | Used for |
| --- | --- | --- |
| **keyId / materialVersion** | billing-kek-prod / v3 | Pinpointing the exact material/version |
| **keyType / algorithm / usage** | AES KEK, Wrap/Unwrap | Determining attacker capabilities |
| **owner / environment / region** | billing-platform / prod / region-a | Assigning response and avoiding spillover to test |
| **tenant / dataDomain / purpose** | tenant-a / invoice-at-rest | Scoping data access |
| **createdAt / activatedAt / retiredAt** | UTC timestamps | Determining time-based exposure |
| **KMS/HSM reference / key state** | Key resource and grants | Containment on the right control plane |
| **wrappedDEK / ciphertext relationships** | KEK-v3 → DEK-17 → object-42 | Identifying datasets needing migration |
| **public-key consumers** | JWKS clients, mTLS peers | Distributing trust/revocation |
| **backup / replica / DR locations** | Snapshots and storage locations | Preventing old data or keys from reappearing |
| **incident / change / approval** | INC-123, CHG-456 | Tracking audit trail and decisions |

Without a dependency map, an organization can **rotate a key** and still miss encrypted objects, certificate consumers, or tenants relying on that version.

### 6.2. Tracing along the impact direction

~~~mermaid
flowchart TD
    INC["Compromise indicator<br/>key ID / principal / trust source"] --> CLASS{"Classify target?"}
    CLASS -->|"Raw DEK"| DEK["DEK version and usages"]
    CLASS -->|"Raw KEK"| KEK["KEK -> wrapped DEKs -> data"]
    CLASS -->|"Signing key / Sign API"| SIGN["Signatures, tokens, certificates,<br/>issuers, and verifiers"]
    CLASS -->|"MAC key"| MAC["Partners, webhook consumers,<br/>message history"]
    CLASS -->|"Key agreement / TLS"| TLS["Sessions, protocol,<br/>certificate/key schedule"]
    CLASS -->|"Trust registry"| TRUST["Public keys/trust anchors<br/>and relying parties"]
    DEK --> ASSET["Asset inventory<br/>tenant, object, backup, retention"]
    KEK --> ASSET
    SIGN --> ASSET
    MAC --> ASSET
    TLS --> ASSET
    TRUST --> ASSET
    ASSET --> RESPONSE["Containment + migration<br/>revocation, audit, residual risk"]
~~~

### 6.3. Exposure time must be tied to data/operations

Suppose raw DEK-v1 is found in a dump created at **T1**, data encrypted with DEK-v1 started at **T0**, and DEK-v2 was activated at **T2**. The potential scope is not only ciphertexts created **after T1**: if an attacker possesses DEK-v1 and ciphertexts stored **since T0**, older ciphertexts can also be decrypted.

Similarly, if a private signing key was copied at T1, a newly observed signature that validates mathematically under public key v1 **does not by itself prove it was created before T1**, unless reliable, appropriate temporal evidence exists.

### 6.4. A Key ID is not the secret itself

A log containing an exposed **key reference** is usually insufficient to decrypt data if the key material and unwrap permissions remain secure. However, key IDs/tenant references can help an attacker locate targets. Do not treat a key ID as proof of raw key exposure; at the same time, do not treat it as a “secret password” for granting KMS permissions.

## 7. Classifying urgency and containment decisions

Severity depends on **attacker privileges, data type, trust impact, potential for ongoing abuse, and system scope**. A suspected raw KEK leak may warrant strong precautionary action even before final conclusions are reached.

### 7.1. Initial decision table

| Indicator / finding | Immediate risk | Containment to consider |
| --- | --- | --- |
| **Raw private signing key exposed publicly** | Attacker can Sign outside HSM | Stop old Sign, publish trust/revocation, replace signer, investigate signatures |
| **Raw DEK/KEK in logs** | Log viewers can open related data | Block further logging/export, restrict evidence access, scope, replace key and data as needed |
| **Unauthorized KMS Sign/Decrypt calls** | Signatures/DEKs/plaintext already returned | Revoke principal/grants, isolate workload, investigate each operation and output |
| **HMAC partner secret exposed** | Forged webhooks/MACs possible | Block v1, distribute v2, enforce anti-replay and reconcile messages |
| **JWKS/truststore modified** | Verifiers may trust attacker key | Restore trust source, block updates, invalidate caches, investigate tokens/handshakes |
| **Suspected weak key-generation RNG** | Multiple key materials may be predictable | Stop generation path, identify key batches, regenerate from trusted source |
| **Unauthorized key deletion request** | Loss of Decrypt/Sign capability and availability risk | Block admin permissions, protect recovery, check pending state |
| **AES-GCM nonce reuse under a DEK** | Risk of confidentiality/integrity loss on ciphertexts | Stop Encrypt under DEK, investigate ciphertexts and migrate as needed |

### 7.2. Prioritize stopping ongoing harm

When grounds for containment exist, the order depends on the incident:

1. **Cut active abuse paths:** IAM credentials, grants, API endpoints, Sign/Decrypt permissions, or outbound secret publication.
2. **Preserve evidence:** Avoid deleting logs, history, policy state, and operation events needed for investigation.
3. **Keep legitimate data recoverable:** Do not destroy a decryption key prior to dependency analysis.
4. **Notify owners and relying parties** according to the level of trust affected.
5. **Transition to a new key from a clean zone** and verify permissions before opening traffic.

If a private signing key is **confirmed exposed**, do not let it continue signing during a “scheduled rotation” window simply because the cutover date has not arrived. However, **do not delete public verification keys/history**: trust and old-signature evidence must be controlled according to policy.

### 7.3. Suspension and revocation are not the same

- **Suspension:** Temporarily restricting one or more operations during investigation or while awaiting remediation.
- **Revocation:** Decision that a key/credential/trust **is no longer permitted to be used or trusted** within a defined scope.
- **Rotation:** Generating/activating new key material and updating consumers.
- **Destruction:** Deleting/destroying material per policy; may be irreversible.

Do not use a single **active=false** flag as the answer for every goal. A public signing key may still need to **Verify historical signatures** under separate evidence, while disallowing **new Sign**. For a KEK, you might halt **new Wrap** while temporarily permitting **legacy Unwrap** under a supervised migration workflow.

## 8. Incident response: from detection to recovery

A runbook needs consistent steps without being **mechanical**: raw key leaks, API abuse, and trust-source compromises differ.

~~~mermaid
sequenceDiagram
    participant MON as Monitoring / detector
    participant IR as Incident Response
    participant OWNER as App/Data owner
    participant KMS as KMS/HSM + IAM
    participant APP as Applications / verifiers
    participant DR as Backup / DR / partners
    MON->>IR: Compromise indicator + evidence references
    IR->>OWNER: Verify key ID, purpose, asset inventory
    IR->>KMS: Block grants/operations needed for containment
    IR->>APP: Isolate workload or old trust
    OWNER->>OWNER: Scope ciphertexts / signatures / tenants
    OWNER->>KMS: Generate new key from clean boundary
    KMS-->>OWNER: New key reference/public material
    OWNER->>APP: Cut over and update public trust / grants
    OWNER->>DR: Rewrap/re-encrypt and reconcile backups as needed
    APP-->>IR: Negative tests / readback / telemetry
    DR-->>IR: Recovery tests / acknowledged updates
    IR->>IR: Assess residual risk and close on evidence
~~~

### 8.1. Step 0 — Activate Incident Response

Notify the right **security on-call, application owner, KMS/PKI owner, data owner, and operations/DR** per policy. Assign an **incident ID**, designate the containment decision-maker, and log the timeline.

Do not post raw secrets in coordination channels. An incident may involve personal data or notification duties; coordinate with legal/compliance per procedure and applicable law, **without assuming every rotation requires the same notifications**.

### 8.2. Step 1 — Identify what was compromised

Questions:

- Was raw key material exported, or was only **usage permission** abused?
- Does it involve a **DEK, KEK, MAC, signing, decrypt, CA root, trust anchor, or KMS credential**?
- Is there evidence of **tenant, region, environment, key version, and timestamps**?
- Which **API calls/outputs** were produced? If Sign, which signatures? If Unwrap, which raw DEKs might have been returned?
- Is there an **alg/nonce/RNG weakness** compromising data without leaking the raw key?

### 8.3. Step 2 — Contain and preserve legitimate read paths

Possible actions include:

- **Revoke/suspend IAM grants and credentials**, lock down compromised workloads.
- **Disable new Sign/Wrap/Encrypt** under the suspected key per policy.
- **Cut export paths** or fix access permissions on files, backups, and secret versions.
- **Update trust/revocation** at relying parties when a private signing/CA key is exposed.
- **Isolate historical read paths**: Decrypt/Unwrap only via an approved workflow if data still requires migration.

**Never destroy a KEK still protecting millions of wrapped DEKs before verifying a recovery path.** Containment and destruction are two different decisions.

### 8.4. Step 3 — Replace the key and eliminate the leak source

Generate new key material from a **secure CSPRNG/KMS/HSM**, with proper key usage and permissions. If the RNG source or HSM instance itself is suspected compromised, do not generate new keys through that source until it is cleaned and assessed.

Simultaneously fix the **root cause**: overly broad IAM, secret logging, CI pipeline, certificate trust registry, or nonce allocator bug. If you only replace the key while continuing to log the new DEK, the incident will repeat.

### 8.5. Step 4 — Migrate data and dependent systems

- **DEK exposure:** Evaluate re-encrypting still-needed ciphertexts under a new DEK.
- **KEK exposure:** Assess wrapped DEKs/ciphertexts the attacker may hold; rewrap with a new KEK and potentially replace DEKs depending on exposure severity.
- **Signing key exposure:** Issue a new signer, update public trust, and set policy for historical signatures.
- **MAC key exposure:** Distribute a new secret to shared parties, block the old key, and check for replays.
- **Trust substitution:** Restore registry/CA trust and review previously accepted tokens/certificates.

### 8.6. Step 5 — Verify and close the incident

Do not declare “complete” solely because the **CreateKey/Rotate** API returned success. You must test:

1. The old key **no longer creates new protection** where policy forbids it.
2. Revoked principals **can no longer Sign/Unwrap/Decrypt**.
3. Verifiers have genuinely **updated trust**; caches and offline parties are tracked.
4. Data migration/rewrap includes **readback**, with no loss of needed ciphertexts.
5. Backup/DR restores **do not resurrect revoked keys/grants/trust**.
6. Root cause is fixed, audit is sufficient, and residual risk is documented.

## 9. Revocation, rotation, rewrap, re-encrypt, and destruction

These five action groups are easily conflated during an incident.

| Action | Target changed | What it solves | What it does not solve by itself |
| --- | --- | --- | --- |
| **Revoke grant/credential** | IAM principal or API permission | Blocks a KMS/HSM call path | Raw keys attacker copied, outputs already returned |
| **Revoke certificate/public trust** | Verifier's decision to trust key/identity | Blocks signature/cert acceptance as trust updates | Private key bytes held by attacker, un-updated verifiers |
| **Rotate key** | Key material used for new operations | Limits future dependence on the old key | Old ciphertexts/signatures, stolen raw key copies |
| **Rewrap DEK** | KEK/wrapped key blob | Transitions the DEK protection layer | Exposed old DEK or payload encryption under old DEK |
| **Re-encrypt payload** | DEK and ciphertext | Produces new ciphertext under a new key | Ciphertexts + DEKs the attacker already obtained |
| **Destroy key** | Material within managed boundary | Blocks material use inside that boundary, supports conditional crypto-erasure | External copies, copied plaintext, record history |

### 9.1. When is rewrap enough?

For example, an organization replaces a **KEK due to policy/provider changes**, with no evidence of raw KEK/DEK exposure and the current DEK still within its cryptoperiod. In that case, **rewrapping the same DEK** under a new KEK can be appropriate.

Conversely, when a **raw KEK leaked** and an attacker could have obtained wrapped DEKs, rewrapping today **does not revoke old copies of DEKs that may already have been unwrapped**. Old data must be analyzed and **generating new DEKs / re-encrypting** considered.

### 9.2. When must the DEK be replaced?

If there is evidence a **raw DEK** was exposed to an unauthorized party, treat dependent ciphertexts as at risk. Creating a new DEK for future Encrypt operations is critical; to reduce exposure of retained data, consider **re-encryption**. Ciphertexts the attacker already captured along with the old DEK cannot be recovered by operations on the current system.

### 9.3. Disable differs from Destroy

KMS/HSMs typically provide states such as **Enabled, Disabled, PendingDeletion**, or equivalents, but exact semantics depend on the provider. Disable can block API operations; it **does not delete ciphertexts, raw key copies, or audit history**. Deletion may have a waiting period or require quorum/approval; **pending deletion is not destroyed**.

### 9.4. Scheduled rotation differs from emergency rotation

In **planned rotation**, a **bounded overlap** may exist for verifiers and clients because the old key remains trusted within the allowed window. In a **compromise**, allowing continued use of the old key for convenience can leave an opportunity for continued forgery/decryption.

Choose based on **incident type, trust state, and policy**, rather than using the same cron-job cutover for every incident.

## 10. Key compromise in envelope encryption: DEK and KEK

Envelope encryption separates the **data encryption key (DEK)** from the **DEK-protecting key (KEK)**. This is a major security benefit, but it also creates dependency relationships that must be understood during an incident.

### 10.1. A typical envelope record

~~~text
recordId: invoice-42
tenantId: tenant-a
payloadAlgorithm: AES-256-GCM
kekReference: billing-kek-v3
encryptedDataKey: wrapped-DEK-42
payloadNonce: nonce-42
payloadCiphertextAndTag: encrypted-invoice-42
context: tenant-a / invoice-42 / invoice-at-rest
~~~

The application uses the DEK for **AES-GCM Encrypt/Decrypt** and uses KMS/HSM to **Wrap/Unwrap** the DEK under the KEK. Some KMS services provide an API similar to **GenerateDataKey** that returns both a temporary plaintext DEK and an encrypted data key; in that case the **Java process** itself still needs to protect the plaintext DEK in memory.

**Do not treat an opaque wrapped DEK as a plaintext secret.** At the same time, do not let an attacker arbitrarily swap the key reference, tenant, or encryption context; the envelope's integrity, authorization, and interpretability must be protected.

### 10.2. If a raw DEK leaks

1. Identify the affected **key ID/version or encrypted data key instance**.
2. List records, tenants, backups, and ciphertexts encrypted under that DEK.
3. Block **new Encrypt** with the old DEK; stop leak paths such as logging/heap exports.
4. Generate a fresh DEK from a secure source and update envelopes for new data.
5. For retained data, evaluate **decrypting and re-encrypting** under the new DEK.
6. Verify the **AEAD tag/AAD** when reading old records; write new records atomically.
7. Account for the fact that the attacker may have obtained **old DEK + ciphertext**; disclose residual risk per procedure.

**Replacing only the KEK to rewrap the same exposed DEK does not restore confidentiality of that data.**

### 10.3. If a raw KEK leaks

1. Identify the KEK resource, material version, algorithm, state, and where the raw KEK could have been exported.
2. List **every wrapped DEK** created under that material, including backups/regions/archives.
3. Determine which **wrapped DEKs/ciphertexts** the attacker could have obtained.
4. Block unauthorized Wrap/Unwrap and revoke IAM/export paths.
5. Generate a new KEK and rewrap eligible DEKs.
6. When risk indicates old DEKs could also have been unwrapped, evaluate **DEK replacement and payload re-encryption**.
7. Check backup/DR before destroying the old KEK; do not make recovery impossible.

Some managed KMS systems **do not export raw KEKs** via normal APIs. If the incident is **abuse of Decrypt/Unwrap permissions** without evidence of raw KEK export, scope and remediation should be based on **operation outputs**, rather than describing it as “KEK bytes were stolen.”

### 10.4. If the attacker only has ciphertext + wrapped DEK

When primitives are used properly and both the KEK and Unwrap permissions remain protected, obtaining the database **does not equate to obtaining plaintext DEKs**. However:

- The attacker may look for **nonce reuse, missing AAD, algorithm downgrade, or key version confusion**.
- The attacker may try to **modify/swap the entire envelope** to trigger the application into processing the wrong context.
- If they compromise a workload authorized by KMS to Unwrap, the boundary between storage and KEK can be crossed.

Therefore, **context protection and data authorization** remain necessary even when the wrapped DEK is a validly encrypted blob.

### 10.5. Re-encryption must be verifiable

When executing post-compromise migration:

- Do not emit plaintext to a message bus or logs.
- Use a fresh DEK and fresh nonce with AEAD.
- Bind AAD to **record/tenant/purpose from a trusted source**.
- Use transactions/CAS to prevent races between the rotation worker and writers.
- Reconcile migrated record counts, failures, and backups.
- Only retire/decommission the old path when **readback + retention + recovery** pass.

If an attacker already captured old ciphertexts and the raw key, re-encrypting production data cannot **erase the uncontrolled copies**. The incident may also require a data impact assessment rather than merely reporting “100% migrated.”

## 11. Private signing key compromise and trust in signatures

A **private signing key** belongs to the asymmetric model: the signer holds private material, and verifiers use a public key trusted via **PKI, certificate, JWKS, or a trusted registry**. If an attacker has the private key, they can generate mathematically valid signatures over forged data.

### 11.1. Two different incident types

| Situation | Evidence | Measures |
| --- | --- | --- |
| **Raw private signer exposed** | Secret material left its permitted boundary | Rotate key pair, revoke trust, investigate signatures and consumers |
| **KMS/HSM Sign API abuse** | Sign operation invoked by a compromised principal | Revoke credentials/grants, investigate signed payloads; assess key replacement based on scope |

A **non-exportable** HSM can reduce the risk of raw private key extraction via API, but it does not prevent forged signatures if the application allows signing **arbitrary bytes** without checking user, tenant, document, and purpose.

### 11.2. The public key can still Verify forged signatures

Suppose an attacker obtained **private key-v1**, crafted a forged JWT with **kid=v1**, and signed it. A verifier using public-v1 may return **Verify=true** because the signature is mathematically valid.

That is why **Verify=true is not enough to trust a message**. You need:

- Public keys from an **authenticated issuer/trust registry**.
- Fixed **allowed algorithms** and correct key types.
- **Revocation/key state** scoped to issuer and accepted time.
- JWT claims such as **iss, aud, exp, nbf**, and user policy.
- Token/session revocation when needed; not merely checking a signature.

Never allow a JWT header to specify an arbitrary URL/JWKS source and trust the returned key. Never use another issuer's key merely because the **kid** matches.

### 11.3. X.509 certificate revocation

For X.509 certificates, a PKI system can publish revocation status via **CRL, OCSP, or appropriate status/trust update mechanisms**. How far verifiers enforce it depends on **protocol profile, revocation checking configuration, cache lifetime, connectivity, and fail-open/fail-closed policy**.

**Never assume that publishing a new CRL/OCSP makes all clients immediately reject the certificate.** Measure **revocation propagation**, test relying parties, and handle offline clients.

### 11.4. Are all historical signatures invalid?

You cannot mechanically conclude “every signature ever created with the compromised key is forged” or “all old signatures remain valid.” Assessment depends on:

- When the key could have been compromised, supported by **reliable temporal evidence**.
- Certificate, chain, usage, revocation info, and policy at signing time.
- Signed message bytes, signature, and issuer/recipient context.
- Legal, archival, transaction reconciliation, and trust framework requirements.

A **signedAt** field inside a payload crafted by the attacker **is not an independent trusted timestamp**. If the system needs to prove a signature existed before compromise, an appropriate temporal-evidence mechanism is required.

### 11.5. Root CA compromise can have a wide blast radius

If the private key of a CA trusted by many systems leaks, an attacker can issue fraudulent certificates within that CA's key usage and trust scope. Remediation may require:

- Halting/revoking the CA key and associated issuance pipelines.
- Issuing a new trust anchor/intermediate per a reviewed plan.
- Updating client/server truststores, certificate chains, and pinning.
- Investigating issued certificates and potentially spoofed handshakes/identities.
- Broad coordination with relying parties, not just restarting one service.

**No single leaf certificate rotation suffices to resolve every CA compromise.**

## 12. Exposed MAC keys, HMAC, and shared secrets

With **HMAC**, both the creator and verifier typically share the secret. If one side is compromised and the secret is copied, that party or the attacker can create valid message authentication tags.

### 12.1. Why does HMAC not provide non-repudiation?

If organizations A and B share an HMAC key, a valid tag **does not prove A alone** created it; B can also create the tag. This differs from digital signatures with a **private key exclusive to the signer and a public key for verifiers**.

When investigating a forged webhook, combine **request IDs, application logs, sender identity, timing, network evidence, and business state** rather than relying solely on the HMAC tag for attribution.

### 12.2. Emergency rotation of a shared secret

Illustrative process:

1. Pause or restrict sensitive webhooks if forgery risk remains.
2. Generate **HMAC-v2** from a suitable secret source and separate partners/tenants if needed.
3. Distribute v2 to recipients over an authenticated channel/manifest.
4. Update senders and receivers, attaching the **key version** to messages.
5. Block v1 based on risk level; **do not allow a long planned overlap** when v1 has leaked.
6. Add anti-replay controls: timestamp, request ID, expiry/nonce, and idempotency within the MAC-covered format.
7. Reconcile messages/transactions during the window when key-v1 could have been abused.

A copied v1 secret **does not vanish** when a secret manager labels v1 disabled. You must prevent systems from continuing to **trust or use** that secret.

### 12.3. “Keeping both v1 and v2 to avoid dropping traffic” is a risk decision

For scheduled rotation while v1 is still secure, a dual-acceptance window can make sense. When v1 is compromised, **accepting HMAC-v1 means potentially accepting forged tags created by the attacker**. If continuity requires maintaining it, there must be an **approved exception, scope, deadline, and compensating controls**—never keep v1 indefinitely by default.

## 13. Compromised KMS/HSM: material and operations must be investigated separately

A KMS/HSM incident can impact multiple layers:

### 13.1. Compromised IAM principal

An attacker can invoke any operations granted to that principal. Initial steps:

1. Revoke credentials/grants/role sessions and block the caller source.
2. Inspect **KMS/HSM audit logs** by key ID, principal, operation, result, and timestamp.
3. Determine whether any **Sign/Decrypt/Unwrap/GenerateDataKey/Export** calls succeeded.
4. Correlate with application logs to identify which **payloads/datasets** were actually affected.
5. Review returned outputs, caches/dumps, and data the attacker may have copied.
6. Fix IAM conditions, key/resource policies, and application authorization.

An **AccessDenied event** can show the policy blocked a specific call, but it does not negate other operations that succeeded.

### 13.2. Altered HSM key attributes or policy

If an admin role is hijacked and the attacker alters **Sign, Decrypt, Derive, Export** permissions, check:

- Was the key material ever **exportable** or imported from outside?
- When did the policy/attribute changes actually take effect?
- Which sessions held admin or key-usage permissions after the change?
- Were aliases, key versions, or certificate/trust sources changed?
- Do backups/replication preserve that improper state?

**Do not merely restore the policy and declare the raw key unexposed.** Base conclusions on exportability, operation evidence, and actual scope.

### 13.3. A KMS outage is not a key compromise

A KMS service outage can cause application Decrypt/Sign calls to fail even though key material remains safe. Do not use an outage as an excuse to:

- Export a raw KEK to a temporary file.
- Hardcode a fallback AES/HMAC key.
- Skip digital signatures or disable certificate verification.
- Reuse an old revoked key.

Implement **HA/DR, bounded retries, circuit breakers, and fail-closed behavior** per policy. Declare compromise only when appropriate evidence exists; do not equate an availability incident with a confidentiality incident.

## 14. Substituted public keys, JWKS, certificates, and truststores

This incident class is frequently mislabeled a “private key leak.” In reality, an adversary can **impersonate by altering the source the verifier trusts**, without needing the legitimate subject's private key.

### 14.1. JWKS substitution example

A JWT verifier is configured to fetch public keys from an authenticated issuer. If an attacker gains control of the JWKS endpoint or key distribution path, they can:

1. Publish a public key they own.
2. Sign tokens using the corresponding private key.
3. When the verifier trusts the spoofed JWKS, it can accept tokens signed by the attacker.

Remediation must include **restoring the trusted JWKS source, changing permissions, invalidating caches, and investigating tokens**, not merely rotating the issuer's genuine private key.

### 14.2. Truststore CA root replacement example

A Java service uses a truststore to authenticate partner certificates. If an attacker adds **their own CA root** to the truststore, the service can trust fraudulent certificates issued under that root, depending on endpoint identity checking and certificate profiles.

Response:

- Restore the truststore from an approved source.
- Check **filesystem ACLs, CI/deployment pipeline, integrity, and audit**.
- Verify hostname/SAN/EKU and CA path validation.
- Assess connections/transactions performed during the window when the truststore was modified.
- Negative test: certificates issued by unapproved roots must be rejected.

### 14.3. What key fingerprints help with—and what they do not

Public-key/certificate fingerprints can help detect key changes, but the **fingerprint source must be trustworthy**. Sending a public key and its fingerprint over the same MITM-controlled channel does not prove the recipient's identity.

For public-key enrollment, use **PKI, a signed registry, out-of-band verification, or a vetted authentication mechanism**. Rotation must update the trust source under approval, never allowing clients to automatically accept any new fingerprint simply because the old key fails.

### 14.4. Key compromise and trust compromise can occur together

If an attacker hijacks both the **KMS admin role** and the **JWKS registry**, they can both alter Sign permissions and feed forged public keys to verifiers. Incident scoping must examine **permissions across the control chain**, not limit investigation to one resource simply because the first alert mentioned it.

## 15. Key compromise and cryptoperiod: do not wait for scheduled rotation

**Cryptoperiod** defines the timeframe a key is permitted for specific operations under policy. Scheduled rotation limits how long material creates new protections, but **a compromise incident requires an event-driven response**.

### 15.1. Planned rotation differs from emergency response

| Aspect | Planned rotation | Compromise response |
| --- | --- | --- |
| **Cause** | Expiry, usage limit, or policy transition | Confidentiality loss, key API abuse, spoofed trust, or serious suspicion |
| **Preparation** | Can pre-publish public keys, run canaries | Containment may need to execute immediately before full preparation |
| **Old-key overlap** | Can be bounded while key remains secure | Must assess ongoing attacker exploitation; typically shortened/blocked |
| **Historical data** | Usually retains Decrypt/Verify paths per retention | May require re-encryption or assessment of historical signatures |
| **Trust change** | Distribute public key v2 on schedule | Revoke/invalidate v1 once no longer trusted |
| **Completion evidence** | Writers/signers transitioned and historical reads still work | Beyond cutover, includes incident scope, forensic evidence, and residual risk |

### 15.2. Policy-driven state machine

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create and activate key
    ACTIVE --> RETIRED: Originator period ended
    ACTIVE --> SUSPENDED: Suspected compromise
    RETIRED --> SUSPENDED: Anomaly detected
    SUSPENDED --> REVOKED: Loss of trust confirmed
    SUSPENDED --> ACTIVE: Investigation confirms false alarm, approved
    REVOKED --> DESTROY_PENDING: Dependencies and retention checked
    RETIRED --> DESTROY_PENDING: No longer needed, approved
    DESTROY_PENDING --> DESTROYED: Destroyed and verified
    DESTROYED --> [*]
~~~

**This state machine is a business/policy model, not the default state set of any specific KMS.** Providers may expose different key states; you must map **Sign/Encrypt/Wrap/Decrypt/Verify/Unwrap permissions** and trust conditions accurately.

### 15.3. Separating new-originator rights from historical usage

A **DEK-v1** retired on schedule may still be allowed to **Decrypt** old data; it should not continue to **Encrypt** new data. If **raw DEK-v1 leaked**, retaining internal Decrypt for migration must come with restricted permissions, while external data copies may already be affected.

A retired private signer-v1 may **no longer Sign**, while public-v1 continues to Verify historical signatures per policy. If signer-v1 is compromised, **relying-party trust decisions** may change sharply; never substitute `Verify=true` for trust evaluation.

### 15.4. Conditions before destruction

**Destruction** is a potentially irreversible point. You must verify:

- Ciphertexts/wrapped DEKs still needing decryption or migration.
- Backups, snapshots, replicas, long-term archives, and DR.
- Public-key/certificate evidence needed to Verify historical documents.
- Legal holds, retention, and data sharing the same key domain.
- Raw key copies outside the HSM inventoried as far as possible.
- Independent approval, KMS/HSM deletion state, and audit.

During an incident, you may need **disable/suspend** for containment before destruction conditions are met. **Pausing key use does not mean believing the key has been erased everywhere.**

## 16. Preparing in advance to reduce compromise response time

Effective response relies on decisions **designed before an incident occurs**.

### 16.1. Ownership and separation of duties

- **Application owner:** Knows workflows and places using keys.
- **Data owner:** Defines data sensitivity, retention, and recovery requirements.
- **Security/IR:** Determines risk level, containment, trust/revocation, and communications.
- **KMS/HSM/PKI admin:** Executes key policies, grants, create/disable/rotate within authority.
- **SRE/DR:** Coordinates rollouts, cache invalidation, backup/restore, and monitoring.
- **Audit/compliance:** Evaluates evidence, recordkeeping requirements, and exceptions.

**Never grant all CreateKey/Export/Sign/Decrypt/DeleteKey permissions** to a single workload merely for fast incident handling. Prepare a **break-glass workflow** with dual approval, expiry, and auditing.

### 16.2. Key inventory and dependency index

To look up a key ID in a few steps rather than manually searching repositories, the inventory should record:

~~~yaml
# Illustrative metadata example; contains no raw keys.
keyId: billing-data-kek-prod
keyMaterialVersion: v3
owner: billing-platform
environment: production
type: symmetric-key-encryption
purpose: wrap-invoice-deks
provider: managed-kms
operations: [Wrap, Unwrap]
state: ACTIVE
dependents:
  dataDomains: [tenant-a-invoices, tenant-b-invoices]
  wrappedDekIndex: envelope-store-index
  backupPolicy: billing-prod-backups
controls:
  exportAllowed: false
  requireScopedKmsGrants: true
  requireTenantAuthorization: true
  auditKeyUse: true
  incidentRunbook: key-compromise-v2
~~~

**This is a hypothetical policy/inventory**, not a standard SDK syntax. The **exportAllowed: false** field is only a governance requirement until enforced by real KMS/HSM capabilities.

### 16.3. Binding key versions to data

A ciphertext should contain or reference **algorithm, nonce/tag, wrapped DEK, KEK key resource/material version, and required context data** under an approved format. A signature needs **key ID/version, issuer/purpose, and signed bytes**.

If only an alias like **current-key** is stored, it becomes hard after rotation to tell which key old ciphertexts used. And during a compromise, it becomes hard to identify affected data/recipients.

### 16.4. Defining readiness procedures

Organizations should prepare and rehearse:

1. How to **revoke IAM/KMS grants** without missing active sessions.
2. How to **rotate key pairs** or DEKs/KEKs without breaking backups.
3. How to **publish revocation info and public verification keys** to recipients.
4. How to **re-encrypt/rewrap** with versioned metadata, idempotency, and testing.
5. How to **reconcile DR restores** with the latest key state/trust epoch.
6. How to **record audits** and assess residual risk.

Run **tabletop exercises** to test: “if a root CA/private signing key/KEK leaks after hours, do on-call responders have the authority and information needed to contain it?”.

## 17. Java 17: incident triage model and choosing a response path

The snippet below illustrates **separating the nature of evidence from key type** before choosing a workflow. It **does not call KMS, delete keys, or automate incident response**. The goal is to prevent the mindset “every compromise just needs Rotate.”

~~~java
import java.util.Objects;

public final class KeyCompromiseTriageDemo {
    private KeyCompromiseTriageDemo() {}

    enum KeyKind { DEK, KEK, SIGNING_PRIVATE, HMAC, TRUST_SOURCE }

    enum Evidence {
        CONFIRMED_RAW_KEY_EXPOSURE,
        CONFIRMED_UNAUTHORIZED_KEY_USE,
        CONFIRMED_TRUST_SUBSTITUTION,
        SUSPICIOUS_ACTIVITY_ONLY
    }

    record Incident(
            String incidentId,
            String keyId,
            KeyKind keyKind,
            Evidence evidence
    ) {}

    record Plan(
            boolean containImmediately,
            boolean investigateRawMaterialExposure,
            boolean evaluateDataReEncryption,
            boolean propagateVerificationTrustChange,
            String initialPriority
    ) {}

    static Plan assess(Incident incident) {
        Objects.requireNonNull(incident);
        Objects.requireNonNull(incident.incidentId());
        Objects.requireNonNull(incident.keyId());
        Objects.requireNonNull(incident.keyKind());
        Objects.requireNonNull(incident.evidence());

        boolean knownRaw =
                incident.evidence() == Evidence.CONFIRMED_RAW_KEY_EXPOSURE;
        boolean knownAbuse =
                incident.evidence() == Evidence.CONFIRMED_UNAUTHORIZED_KEY_USE;
        boolean trustTampered =
                incident.evidence() == Evidence.CONFIRMED_TRUST_SUBSTITUTION;

        // Triage guidance only: actual impact assessment must also rely
        // on inventory, data sensitivity, and concrete evidence.
        boolean dataRisk = (incident.keyKind() == KeyKind.DEK ||
                incident.keyKind() == KeyKind.KEK) &&
                (knownRaw || knownAbuse);
        boolean trustRisk =
                incident.keyKind() == KeyKind.TRUST_SOURCE ||
                (incident.keyKind() == KeyKind.SIGNING_PRIVATE &&
                        (knownRaw || knownAbuse));

        boolean contain = knownRaw || knownAbuse || trustTampered;
        String priority = contain
                ? "Contain active abuse and preserve evidence"
                : "Investigate and apply precautionary policy";

        return new Plan(
                contain,
                !trustTampered, // Investigate raw exposure when appropriate;
                                // this is NOT a conclusion that the key leaked.
                dataRisk,
                trustRisk || trustTampered,
                priority);
    }

    public static void main(String[] args) {
        Incident leakedDek = new Incident(
                "INC-100", "invoice-dek-v7", KeyKind.DEK,
                Evidence.CONFIRMED_RAW_KEY_EXPOSURE);
        Incident signerAbuse = new Incident(
                "INC-101", "billing-signer-v2", KeyKind.SIGNING_PRIVATE,
                Evidence.CONFIRMED_UNAUTHORIZED_KEY_USE);
        Incident jwksTamper = new Incident(
                "INC-102", "issuer-jwks", KeyKind.TRUST_SOURCE,
                Evidence.CONFIRMED_TRUST_SUBSTITUTION);

        Plan p1 = assess(leakedDek);
        Plan p2 = assess(signerAbuse);
        Plan p3 = assess(jwksTamper);

        System.out.println("DEK data-review: " +
                p1.evaluateDataReEncryption());
        System.out.println("Signer trust-review: " +
                p2.propagateVerificationTrustChange());
        System.out.println("JWKS trust-review: " +
                p3.propagateVerificationTrustChange());
        System.out.println("JWKS raw-key confirmed: " +
                (jwksTamper.evidence() ==
                        Evidence.CONFIRMED_RAW_KEY_EXPOSURE));
    }
}
~~~

Illustrative output:

~~~text
DEK data-review: true
Signer trust-review: true
JWKS trust-review: true
JWKS raw-key confirmed: false
~~~

### 17.1. What the code is not allowed to decide automatically

- **Actual severity:** A KEK protecting highly sensitive data has a different blast radius than a DEK for one test record.
- **Containment threshold for suspected compromise:** A severe alert may require immediate suspension even before confirmation; the demo illustrates logic rather than replacing IR policy.
- **Whether full re-encryption is required:** You must investigate which ciphertexts, wrapped DEKs, or plaintexts the attacker obtained, and what copies remain.
- **Whether public trust must be revoked immediately:** For Sign API abuse with an unexposed private key, the organization must determine token/signature scope rather than assuming all keys must be revoked like a raw-key leak.
- **Whether a key may be destroyed:** Required data, backup/DR, and approvals must be evaluated.

**The Plan above is a guidance record**, not a command set to run against production KMS. Automatically deleting/rotating every key marked “suspicious” can simultaneously break availability and destroy evidence.

### 17.2. Implementing real policy

If an application has an incident workflow, use:

- **Immutable incident ID**, key ID/version, and UTC timestamps.
- **Approved policy version** to explain decisions.
- **Role-based approval** for revoke, rewrap, re-encrypt, and destroy.
- **KMS/HSM operation logs** correlated with the workflow.
- **Readback/negative tests** before closing tickets.

An engine that only reads metadata does not replace **KMS IAM enforcement**, **business authorization**, or **cryptographic provider validation**.

## 18. Java 17: illustrating data re-encryption after a DEK is compromised

When a **raw DEK** is compromised, **rewrapping the same DEK under a new KEK** does not alter the attacker's ability to decrypt old ciphertexts. One measure for data still under your control is **re-encrypting under a fresh DEK**.

The example below illustrates:

1. Creating **independent DEK-v1 and DEK-v2** using a Java CSPRNG/provider.
2. Creating ciphertext-v1 under AES-GCM with **nonce-v1**.
3. Checking migration authorization and decrypting v1 with **expected AAD**.
4. Re-encrypting the same plaintext with DEK-v2 and a **fresh nonce-v2**.
5. Reading the new record only with the matching key version and AAD.

**Limitations:** Keys in the example reside in the JVM to explain the cryptographic operations. Production should use **KMS/HSM for KEKs and manage encrypted DEKs**, with separate persistence, IAM, concurrency control, and auditing. The code does not address ciphertexts/DEKs the attacker already obtained.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class DekCompromiseMigrationDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private DekCompromiseMigrationDemo() {}

    record Envelope(
            String dekVersion,
            byte[] nonce,
            byte[] ciphertextAndTag
    ) {}

    static SecretKey freshDek() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] trustedAad(String tenant, String recordId) {
        // Caller must authenticate tenant/record from a trusted source.
        byte[] t = tenant.getBytes(StandardCharsets.UTF_8);
        byte[] r = recordId.getBytes(StandardCharsets.UTF_8);
        return ByteBuffer.allocate(12 + t.length + r.length)
                .putInt(0x44454B31) // DEK1: domain/format version
                .putInt(t.length).put(t)
                .putInt(r.length).put(r)
                .array();
    }

    static Envelope encrypt(
            String keyVersion,
            SecretKey dek,
            byte[] plaintext,
            byte[] aad
    ) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return new Envelope(keyVersion, nonce, cipher.doFinal(plaintext));
    }

    static byte[] decrypt(
            Envelope record,
            String expectedKeyVersion,
            SecretKey dek,
            byte[] expectedAad
    ) throws Exception {
        if (!expectedKeyVersion.equals(record.dekVersion()) ||
                record.nonce().length != NONCE_BYTES) {
            throw new SecurityException("Key version/format mismatch");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, record.nonce()));
        cipher.updateAAD(expectedAad);
        return cipher.doFinal(record.ciphertextAndTag());
    }

    static Envelope migrateAfterExposure(
            Envelope existing,
            SecretKey oldDek,
            SecretKey newDek,
            byte[] trustedAad,
            boolean approvedMigration
    ) throws Exception {
        if (!approvedMigration ||
                !"dek-v1".equals(existing.dekVersion())) {
            throw new SecurityException("Migration not authorized");
        }

        byte[] plaintext = decrypt(
                existing, "dek-v1", oldDek, trustedAad);
        try {
            return encrypt("dek-v2", newDek, plaintext, trustedAad);
        } finally {
            Arrays.fill(plaintext, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        SecretKey oldDek = freshDek();
        SecretKey newDek = freshDek();
        byte[] plaintext = "Invoice tenant A no 42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad = trustedAad("tenant-a", "invoice-42");

        Envelope oldRecord = encrypt(
                "dek-v1", oldDek, plaintext, aad);
        Envelope newRecord = migrateAfterExposure(
                oldRecord, oldDek, newDek, aad, true);

        byte[] reopened = decrypt(
                newRecord, "dek-v2", newDek,
                trustedAad("tenant-a", "invoice-42"));
        try {
            System.out.println("Migration OK: " +
                    Arrays.equals(plaintext, reopened));
            System.out.println("New key version: " +
                    newRecord.dekVersion());
        } finally {
            Arrays.fill(reopened, (byte) 0);
        }

        try {
            decrypt(newRecord, "dek-v2", newDek,
                    trustedAad("tenant-b", "invoice-42"));
            System.out.println("Unexpected success");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong AAD rejected: true");
        }
    }
}
~~~

Illustrative output:

~~~text
Migration OK: true
New key version: dek-v2
Wrong AAD rejected: true
~~~

### 18.1. Why does re-encrypt differ from rewrap?

In the example, **ciphertext-v2 is created with different key material**, and the record stores the **new version**. Rewrap only changes the encrypted blob protecting **the same DEK**, without generating a new key for the payload.

If **raw DEK-v1 was already copied by an attacker**, they can still use it with **ciphertext-v1** they copied; creating ciphertext-v2 in the database does not change that fact.

### 18.2. Why are the authentication tag and AAD important?

AES-GCM checks the **authenticity of the ciphertext against the key/nonce/AAD**. When the tenant changes from A to B in the expected AAD, Decrypt fails rather than silently opening ciphertext from the wrong domain.

However, **expected AAD must be built by the application from an authenticated tenant/record**. If a client can choose the tenant freely and the application uses that value to construct AAD and allow Unwrap, AAD does not replace record-level authorization.

### 18.3. Limits that must be addressed in production

- **Do not store raw KEKs/DEKs in a long-lived Map or singleton** just for migration convenience. Use KMS/HSM and encrypted DEKs per approved design.
- **Do not treat array fields in a record as deeply immutable**; parsers need defensive copies, bounds checks, and schema validation.
- **Do not treat Arrays.fill as guaranteed full zeroization**: SecretKey, the provider, JVM heap, and native memory may retain copies.
- **Do not use demo code as a bulk migration tool**: you need transactions, optimistic concurrency, idempotency, backpressure, progress checkpoints, and readback.
- **Do not delete old keys immediately after a unit test**: inventory backup/DR and legal retention first.
- **Do not catch AEADBadTagException and fall back to plaintext or skip AAD.** When tag verification fails, fail closed and investigate.
- **Do not continue Encrypting under a compromised DEK** while migration runs.
- **Do not claim data has been revoked from an attacker** merely because the production record was replaced.

## 19. Backup, DR, and forensic evidence after compromise

During an incident, key material and encrypted records may exist in **snapshots, object versions, VM backups, KMS/HSM replication, filesystem copies, partner exports, trace logs, and heap dumps**.

### 19.1. Backups retain old versions of keys/ciphertexts

Suppose:

~~~text
T0: Backup contains wrappedDEK-v1 under KEK-v1
T1: Potential KEK-v1 exposure detected
T2: Production rewraps to KEK-v2 or re-encrypts data
T3: KEK-v1 destroyed without inventorying backups
T4: DR restores T0 data
~~~

If T0 data still has retention obligations and no valid unwrap path exists, at T4 **plaintext cannot be recovered** even though the backup remains intact. Therefore, an incident runbook needs **data owners and DR owners** to balance containment with availability and retention.

### 19.2. Restores must not resurrect revoked permissions/trust

A pre-incident snapshot can restore:

- IAM grants for a compromised principal.
- Aliases pointing to an old private signer.
- JWKS/truststores still trusting revoked public keys.
- Secret manager versions containing old MAC keys.
- Application configs permitting overly broad Sign/Unwrap APIs.

There must be an **authoritative control plane/trust registry** to reconcile state after restore. Use a **revocation epoch/tombstone** or equivalent architectural mechanism rather than simply restoring old config files and opening traffic.

### 19.3. Evidence retention differs from secret retention

You may need to retain **incident reports, key references, operation logs, signatures, certificate chains, and timestamps** per policy. That **does not mean retaining raw private keys or DEKs** in audit logs.

Forensic evidence may contain secrets due to the incident; apply dedicated access controls, encryption, retention periods, and chain-of-custody. If legal/compliance requires preserving an original artifact, handle it via a specialized process rather than redistributing keys in tickets.

### 19.4. Crypto-shredding requires qualified statements

Destroying a key can help make data undecryptable **within the scope of copies the organization controls**, provided no other decryption path exists.

However:

1. If an attacker already holds the raw key/ciphertext, destroying it in KMS **does not erase their copy**.
2. If backups still hold the key or wrapped DEKs remain unwrappable, erasure is not complete against that goal.
3. If plaintext copies exist, destroying the key does not destroy the plaintext.
4. If multiple tenants share a key, destruction can affect another tenant's legitimate data.
5. If legal holds or retention apply, premature destruction can violate obligations and cause data loss.

**Destruction must be the outcome of a dependency/evidence review, not the default action immediately upon a compromise alert.**

## 20. Multi-tenant and multi-region: scope instead of blindly rotating everything

### 20.1. Tenant isolation

A dedicated DEK for tenant A typically yields a smaller blast radius than a DEK shared between A and B, though actual risk also depends on **data classification, ciphertext count, key storage, and IAM**. A shared KMS KEK may protect multiple tenants; if grants do not constrain context, a compromised workload could request broad Unwraps.

When investigating:

1. Which **tenants/data domains** does this key/version protect?
2. Within what scope does the principal hold **Wrap/Unwrap/Sign** permissions?
3. Does the KMS encryption context include tenant/purpose? Is it built from a **trusted source**?
4. Does the application enforce **record-level authorization** before KMS calls?
5. Which tenants' ciphertexts/wrapped DEKs could the attacker read?

**An encryption context containing a client-supplied tenant field does not by itself prove the caller is authorized for that tenant.**

### 20.2. Production and staging

Do not assume keys are safe simply because they are “KMS-encrypted” if staging/test has permission to Unwrap the production KEK. A production database copied to staging can contain **wrapped DEKs and ciphertexts**, and an overly broad staging IAM role could allow decrypting them.

Separate **KMS key resources, grants, workload identities, and secret versions** by environment; any data-migration/DR exceptions must carry explicit approvals and tight limits.

### 20.3. Multi-region key replication

A KMS may offer multi-region keys, replicated regions, or separate material depending on the provider. Identical key IDs/aliases across two regions **do not automatically prove identical key material or identical permissions**.

Incident response needs to:

- Identify where key material/grants/replicas exist.
- Check where and when **Revoke/Disable/Delete** takes effect.
- Reconcile wrapped DEKs/ciphertexts, backups, and DR access.
- Monitor instances still using old aliases/key versions due to caches or un-updated regions.
- Avoid claiming Sign/Unwrap is cut off globally when only one region confirmed.

### 20.4. Avoid thundering herd during migration

When millions of records must be re-encrypted, running jobs simultaneously across all regions can cause KMS throttling, memory pressure, or outages. Enforce **batch sizes, concurrency limits, idempotency, retry/backoff, CAS transactions, and progress metrics**.

Do not sacrifice integrity for speed: each record should be read back or verified against its AEAD tag/AAD and appropriate key-version metadata.

## 21. Case study: key compromise at a Java payment platform

An enterprise has the following architecture:

- **Payments API:** Authenticates user and partner transaction requests.
- **Billing Service:** Encrypts invoices with **AES-GCM DEKs**.
- **Production KMS:** Holds **KEKs** and provides data-key generation/unwrapping APIs.
- **Receipt Signer:** Signs receipts using an **Ed25519 private key in an HSM**.
- **Partner Gateway:** Authenticates webhooks using a per-partner shared **HMAC key**.
- **JWKS/PKI service:** Distributes public verification keys and certificate trust.
- **Security/IR, Application owner, SRE, and Data owner:** Manage incidents, permissions, historical data, and DR.

### 21.1. Incident A — Plaintext DEK appears in application logs

**Detection:** A secret scanner finds a DEK-formatted string in Billing Service logs.

**Things to check:**

- Is it a **real raw DEK**, an encrypted data key blob, or just a test fixture/dummy string?
- Which key version, tenant/data domain, and timeframe does it belong to?
- Who can read the logs, are logs exported to SIEM/vendors, and are retention copies kept?
- Which ciphertexts/wrapped DEKs are protected by that DEK?
- Is the application still logging raw DEKs after every Unwrap?

**Illustrative actions:**

1. Stop logging plaintext keys and restrict log access per evidence-preservation procedures.
2. Confirm the DEK/version/ownership from a trusted source without copying the raw key into the incident ticket.
3. Block new Encrypt operations with the exposed DEK and generate a fresh DEK for new data.
4. Scope still-needed ciphertexts to **re-encrypt**; reconcile backup/DR.
5. Check KMS audits for any accompanying API abuse.
6. Assess whether historical data may have been read unintentionally and document residual risk.

**Key takeaway:** The KEK in KMS may not be compromised; actions must focus on **DEK exposure** and dependent data. Rewrapping the DEK under another KEK alone **is not enough**.

### 21.2. Incident B — Spike in KMS Unwrap from Analytics Service

**Detection:** KMS audit records thousands of Decrypt/Unwrap operations from the Analytics Service principal, outside expected volume.

**Cannot conclude yet:** That the raw KEK left KMS. Those operations may have returned **plaintext DEKs** to the workload.

**Illustrative actions:**

1. Isolate the workload and revoke the principal/grants within the needed scope.
2. Correlate KMS logs with data access logs to identify **wrapped DEKs, records, tenants, and outputs**.
3. Check for a **tenant authorization** flaw or data access API bypass.
4. Assess which DEKs were unwrapped and which plaintexts were read or exported.
5. Replace/adjust IAM and application authorization; consider re-encrypting affected data domains.
6. Test that the old principal can no longer Unwrap and legitimate workloads retain proper access.

**Key takeaway:** This may be **API abuse and data exposure**, not necessarily a **raw KEK compromise**. Accurate characterization drives accurate remediation.

### 21.3. Incident C — Receipt signing workload compromised

**Detection:** Sign API calls from the Receipt Signer principal occur after hours, with document IDs absent from approved transactions.

**Illustrative actions:**

1. Block the principal and Sign permissions; preserve signature operation logs.
2. Inventory receipts signed during the anomalous window.
3. Check **business authorization** before Sign: does it allow signing arbitrary bytes or self-selecting tenant/keyId?
4. Evaluate whether private signing material was exported or imported from a file outside the HSM.
5. If needed, generate a new signing pair, publish the trusted public key, and notify relying parties.
6. Inspect revocation/caches, suspicious signature lists, and temporal evidence.
7. Restrict the Sign API by key purpose, document state, and rate limits.

**Key takeaway:** A non-exportable HSM does not invalidate signatures **created by the HSM on unauthorized requests**. You must address **content trust and signer authorization**, not just raw key bytes.

### 21.4. Incident D — Webhook HMAC key sent to the wrong partner

**Detection:** A secret-v1 intended for partner A was provisioned via the portal to partner B.

**Illustrative actions:**

1. Confirm whether partner B downloaded/viewed secret-v1.
2. Treat key-v1 as **compromised in sharing scope** if an unauthorized recipient obtained it.
3. Generate an independent HMAC-v2 for A and distribute over an authenticated channel.
4. Stop verifier acceptance of v1 on an emergency schedule; check anti-replay.
5. Reconcile webhooks and transactions that could have been forged in the affected window.
6. Fix partner mapping/authorization in the secret distribution service.

**Key takeaway:** A shared secret cannot have a mis-provisioned copy revoked merely by changing a portal password.

### 21.5. Responsibility matrix

| Decision | Primary responsible role | Required evidence |
| --- | --- | --- |
| Confirm raw-key exposure vs API abuse | IR/Security with KMS/app owner | Logs, artifacts, key provenance |
| Suspend/lock permissions/operations | KMS/IAM admin per IR runbook | Policy changes, responses, and timestamps |
| Scope dependent data | Application + Data owner | Dependency inventory, record counts |
| Rewrap/re-encrypt migration | Application/DB/SRE per approval | CAS/readback, failed records, audit |
| Trust revocation/JWKS/certificate rollout | PKI/Identity owner | Consumer acknowledgements, negative tests |
| DR/backup reconciliation | SRE/DR + Security | Restore results, revocation state |
| Incident closure | Incident commander per governance | Evidence, residual risk, completed remediation |

Not every incident requires **rotating every key across the enterprise**. Scope by key purpose, permissions, where material resides, and which data actually depends on it.

## 22. Monitoring, auditing, and testing after key compromise

### 22.1. Recommended audit fields

| Audit field | Purpose |
| --- | --- |
| **incidentId / correlationId / changeId** | Links events to response decisions |
| **keyId, materialVersion, algorithm, purpose** | Identifies which key was involved |
| **owner, environment, tenant/data domain** | Scope and accountability |
| **principal / operation / result** | Who called Sign/Decrypt/Unwrap/Export |
| **before/after key state** | Verifies containment effectiveness |
| **trust source / certificate/JWKS fingerprint** | Verifies public-key trustworthiness |
| **revocation/activation timestamps** | Measures propagation lag and new-key trust start |
| **consumer acknowledgement** | Which recipients updated and which have not |
| **migration counts** | Encrypted objects/wrapped DEKs processed and still failing |
| **backup/DR tests** | Proves no data loss or resurrection of old keys |
| **residualRisk / exceptions** | Prevents closing the incident beyond what evidence supports |

Never store raw private keys, DEKs, KEKs, HMAC secrets, HSM PINs, or plaintext PII solely for auditing. If context or document hashes could reveal sensitive data, apply appropriate **data classification and retention**.

### 22.2. Actionable alerts

| Signal | Typical action |
| --- | --- |
| Secret scan detects private key/DEK in artifact | Scope copies, restrict access, evaluate rotation |
| Anomalous spike in KMS Sign/Unwrap | Check principals, key scopes, data accesses, containment |
| Key policy/Export permission modified | Cross-check change ticket, revert/block per IR, check material |
| JWT verifier uses public key outside trusted issuer | Block tokens, investigate trust/JWKS source |
| Revoked signing key still receiving Sign calls | Block/investigate alternate API path or state propagation |
| Old KEK used for new Wrap after cutover | Locate writer caches/grants, block operation |
| Spike in GCM tag failures | Check tampering, wrong AAD/key version, corrupted data |
| DR restore reactivates old grants | Block traffic, reconcile control plane state |
| Unacknowledged partner after emergency revoke | Escalate; record residual risk and compensating controls |

### 22.3. Negative test matrix

| Test case | Expected result |
| --- | --- |
| Revoked principal calls KMS Sign | Rejected; audit records operation and result |
| Revoked principal calls KMS Unwrap | Rejected; no plaintext DEK returned |
| Old raw DEK no longer used by writers to Encrypt | New data uses safe key version |
| Old KEK retained for migration | Disallowed for new Wrap; historical Unwrap only under approval |
| New DEK decrypts re-encrypted payload | Succeeds with right nonce/AAD and key version |
| Wrong AAD/tenant on ciphertext | AEAD tag validation fails |
| Migrated record modified mid-flight | CAS/transaction prevents improper overwrite |
| Revoked public signer key served from stale JWKS cache | Verifier enforces trust/revocation policy, rejects unauthorized use |
| JWT uses algorithm outside issuer policy | Rejected for algorithm confusion |
| Unapproved root added to truststore | Integrity/deployment policy blocks it |
| Exposed HMAC-v1 continues to be sent | Rejected per emergency cutoff |
| Old valid webhook replayed | Anti-replay/idempotency rejects it |
| KMS outage | No fallback to plaintext/hardcoded secret |
| Staging workload tries to Unwrap production KEK | IAM/key policy denies |
| DR restores pre-revocation snapshot | Does not resurrect grants/trust/old signer |
| Destroy KEK with readable wrapped DEKs remaining | Dependency review blocks destruction |
| Secret written to error log or trace | Security tests/scans detect it |
| Public-key trust sourced from unauthenticated user input | Registry/PKI allowlist rejects it |

### 22.4. What evidence suffices to report completion?

An incident can be considered **technically remediated** under approved criteria when:

1. **Active attack paths** have been contained.
2. **Fresh material** is generated and provisioned cleanly without repeating the leak source.
3. **Applications actually use the new key** for new operations, evidenced by key ID/version telemetry.
4. **Still-needed data** is re-encrypted/rewrapped when assessment requires it, with readback verified.
5. **Relying parties** have received revocation/trust updates, or un-updated risks are documented.
6. **Backup/DR** has been reconciled, resurrecting no old keys/grants.
7. **Root cause** is fixed and policies tested.
8. **Residual risk** (potentially read data, forged signatures, external copies) is stated honestly.

You do not need proof that an attacker read every byte before recognizing a **key-exposure incident** as severe. Conversely, you cannot claim to have “erased all exposed data” via rotation when the attacker could have copied it beforehand.

## 23. Common misconceptions and anti-patterns

| Misconception / mistake | Why it is dangerous | Correct understanding or practice |
| --- | --- | --- |
| **“KMS with HSM cannot be compromised.”** | IAM/admin/API abuse can still cause unauthorized signing or decryption | Protect key material, usage rights, content authorization, and logs together |
| **“No raw key in logs means the key is safe.”** | Keys can leak via dumps, CI, snapshots, backups, or API outputs | Assess the entire lifecycle and all boundaries |
| **“KMS Decrypt abuse means the raw KEK leaked.”** | May simply be a hijacked API permission returning plaintext DEKs | Distinguish raw material exposure from key-use abuse |
| **“Non-exportable private signing key prevents forgery.”** | Attacker holding a workload with Sign rights can still sign | Control signer principals, document authorization, and audit |
| **“Publicly readable public key is a key compromise.”** | Public keys are meant to be public | The issue is private key exposure or public trust substitution |
| **“Valid signature means valid transaction.”** | Signatures do not check permissions, business content, or revocation | Verify right key + issuer/purpose/trust + authorization |
| **“Changing the alias rotates the key.”** | The alias may still point to the same raw material | Verify actual key ID/material version and cutover |
| **“Changing keystore password fixes a leaked private key.”** | An attacker who already holds the key bytes can still use them | Generate a new key pair, revoke trust, and assess signatures |
| **“Rewrapping the DEK suffices after raw DEK exposure.”** | The DEK itself is unchanged; old ciphertexts remain vulnerable | Assess new DEK and payload re-encryption |
| **“Rewrapping under a new KEK revokes a stolen old KEK.”** | Attacker holding old KEK and old wrapped blobs can still unwrap | Assess old copies, DEK/data remediation, and residual risk |
| **“Destroy KEK immediately upon detecting a leak.”** | May destroy recovery of legitimate data | Contain first, review dependencies/migration/backups, then destroy |
| **“Updating CRL/OCSP means all clients reject immediately.”** | Clients have differing caches/offline/revocation configs | Verify trust propagation and relying-party negative tests |
| **“Removing a JWT key from JWKS immediately invalidates old tokens.”** | Caches, offline verifiers, and issuer config may still accept v1 | Enforce revocation/issuer policy and actual cache invalidation |
| **“Scheduled rotation handles all key compromises.”** | Compromise can happen before expiry and demands immediate action | Event-driven emergency response |
| **“TLS forward secrecy protects all DEKs at rest.”** | Transport forward secrecy does not erase provisioned/stored raw DEKs | Assess each key type and where secrets live |
| **“Revoking IAM removes the key from the attacker.”** | Copied raw secrets do not depend on IAM | Replace material and assess affected data/trust |
| **“KMS AccessDenied proves no intrusion occurred.”** | Successful operations may have occurred earlier | Inspect full key/operation logs and timeline |
| **“AES-GCM tag error definitely means raw DEK leak.”** | May be data corruption, wrong AAD/nonce/version | Investigate root cause; tag failure remains an integrity signal |
| **“Random nonces never collide.”** | Nonce collisions can happen based on usage/design | Manage uniqueness/limits, rotate DEK by usage as needed |
| **“Valid HMAC tag proves partner A sent it.”** | Verifiers sharing the MAC secret can also create tags | Combine identity/network/audit; use asymmetric signatures for public verification |
| **“Every historical signature with a leaked key is forged.”** | Lacks distinction of timing and trusted evidence | Assess trust and timestamps per policy |
| **“All historical signatures are fine because Verify=true.”** | An attacker with the key can create forged signatures | Verify provenance, revocation, and reliable timestamps |
| **“Secret deleted from current Git removes all risk.”** | Git history, forks, caches, artifacts retain copies | Rotate/contain and review copy scope |
| **“Log plaintext DEK during audit for investigation.”** | Logs become a new key leak location | Log only IDs, operations, safe hashes/references, and approvals |
| **“Backups are safer if we keep all raw keys forever.”** | Increases blast radius and defeats crypto-erasure | Approved retention and key recovery, no hidden exports |
| **“Restore succeeded so trust is right too.”** | Snapshots can resurrect revoked keys/grants | Reconcile control plane/revocation epoch after restore |
| **“KMS outage is key compromise.”** | Confuses availability with confidentiality/integrity | Classify evidence first; handle HA/DR properly |
| **“Production is re-encrypted so the attacker forgot old data.”** | Stolen DEK+ciphertext remain decryptable externally | Document residual risk and data impact |

## 24. Checklist for assessing and responding to key compromise

When preparing a system or handling a real incident, use this checklist to avoid blind spots:

1. **Key identity:** Are key ID, material version, type, algorithm, purpose, and owner identified?
2. **Evidence class:** Is this confirmed raw-key exposure, suspected compromise, API abuse, trust substitution, or primitive misuse?
3. **Data classification:** Does the key protect personal data, financial records, certificates, critical systems, or test data?
4. **Threat capability:** Does the attacker have raw keys, API permissions, ciphertexts, wrapped DEKs, public trust, or a combination?
5. **Timeline:** When was the key created/activated, and when did compromise begin, get detected, and get blocked?
6. **Inventory:** Are KEK → DEK → ciphertext and signer → public verifiers/signed artifacts relationships mapped?
7. **Tenant scope:** Are potentially impacted tenants/records/data domains listed and record authorization checked?
8. **Environment:** Are dev/test/staging/prod/DR truly separated in keys, grants, and public trust?
9. **Immediate containment:** Have abused Sign/Decrypt/Unwrap/Export paths been stopped per policy?
10. **Credentials:** Have IAM grants, workload tokens, sessions, admin roles, and break-glass access been addressed?
11. **Key material:** Could raw keys have been exported/imported outside KMS/HSM or appeared in memory/artifacts?
12. **Secret locations:** Have logs, CI artifacts, images, Git history, dumps, files, backups, and partner distributions been checked?
13. **Evidence protection:** Are logs/evidence preserved with restricted access without duplicating raw secrets into tickets?
14. **Data exposure:** Is there evidence an attacker decrypted/read data, or only potential exposure?
15. **Signing scope:** For a private signer, are affected signatures/JWTs/certificates/issuers/relying parties identified?
16. **MAC scope:** For a shared HMAC secret, which recipients hold copies and what are the replay/overlap windows?
17. **Trusted public keys:** Were PKI/JWKS/truststores altered, and do clients/verifiers cache old keys?
18. **Containment vs destroy:** Is legitimate data recovery preserved while blocking new protections under the old key?
19. **Replacement generation:** Is the new key generated from a trusted CSPRNG/KMS/HSM with proper purpose/algorithm?
20. **New grants:** Do new IAM policies follow least privilege without temporary wildcard grants left behind?
21. **Rewrap vs re-encrypt:** Is it clear where only KEK transition is needed versus where raw DEK/data needs re-encryption?
22. **AEAD integrity:** Does migration verify tag/AAD, fresh nonces, key versions, and record authorization?
23. **Concurrency:** Does bulk migration have transactions/CAS, idempotent retries, progress checkpoints, and quota controls?
24. **Trust propagation:** Is there evidence revocation/certificate/JWKS/partner updates were received and enforced?
25. **Historical signatures:** Is there a policy for historical Verify, trusted timestamps, and retained certificate/revocation evidence?
26. **Replay prevention:** Do signed JWTs/webhooks/commands enforce request IDs, time windows, audiences, and idempotency as needed?
27. **KMS/HSM semantics:** Are Disabled, Revoked, PendingDeletion, and Destroyed distinguished per the actual backend?
28. **Backup/DR:** Are snapshots, key recovery, and restores verified not to resurrect revoked grants/trust?
29. **Destruction approval:** Have Owner/Security/Data Owner confirmed dependencies, retention, legal hold, and recovery before destruction?
30. **Negative tests:** Can old principals no longer Sign/Unwrap; are tampered/wrong AAD/key/version rejected; do verifiers distrust spoofed keys?
31. **Telemetry:** Are actual key versions, old-key-use alerts, KMS anomaly metrics, and consumer readiness tracked?
32. **Residual risk:** Are potentially copied data/signatures and un-revocable external copies honestly documented?
33. **Communications:** Is there a coordination process for owners, partners, compliance/legal as needed?
34. **Root cause:** Was the leak path, IAM policy, code logging, trust registry, or nonce/RNG bug fixed?
35. **Closure:** Is there evidence of cutover, remediation, DR, audit, and closure approval rather than just a “ROTATED” status?

### 24.1. Five questions to ask immediately during triage

**Question 1 — Are we dealing with stolen raw key material or abused key-usage permissions?** These two conditions require different containment measures.

**Question 2 — Which key, which version, and which tenant/data domain?** Never rely solely on an alias or filename.

**Question 3 — Which ciphertexts, signatures, and systems actually rely on that key?** You need a dependency graph and timeline.

**Question 4 — Can we stop ongoing harm while preserving legitimate data recovery?** Never blindly delete a KEK or private decryption key.

**Question 5 — How will we prove successful recovery and report residual risk?** You need logs, negative tests, readback, and DR evidence.

## 25. Key takeaways

- **Key compromise** occurs when key material, usage rights, or key trustworthiness no longer meet security assumptions. It can be **raw key exposure, API abuse, trust-source substitution, or primitive generation/usage flaws**.
- **Do not equate an exposed raw key with a hijacked IAM/KMS principal.** Both can have serious consequences, yet require different investigation and remediation.
- **An exposed DEK** can affect data encrypted under that DEK; **an exposed KEK** can affect multiple wrapped DEKs. Rewrapping does not fix an exposed raw DEK; replace the DEK and **re-encrypt** when required.
- **An exposed private signing key** enables forged signatures; a **non-exportable HSM** lowers raw-material extraction risk but does not eliminate a **signing oracle** if callers hold improper Sign permissions.
- **Public keys are usually not secret**, but public-key registries, certificate trust, and JWKS must be authenticated; a substituted trust source can cause verifiers to accept forged signatures.
- **An exposed HMAC secret** allows forging MACs, and HMAC cannot prove which sender created a tag when the secret is shared.
- **Revocation, rotation, rewrap, re-encrypt, and destruction are distinct operations**; do not use a single action as a substitute for the entire IR workflow.
- **Scheduled rotation is insufficient for compromise.** You must have emergency containment, key versioning, IAM, trust propagation, auditing, and a way to handle historical data.
- **Destroying a key does not revoke raw key copies or ciphertexts already taken by an attacker.** At the same time, premature destruction can destroy data still under retention obligations.
- **Backup/DR and negative testing** are essential: old keys/grants/trust must not be resurrected after restore, and still-needed data must remain readable under proper authorization.
- **Incident conclusions must be grounded in evidence and residual risk**, not merely a dashboard showing “ROTATED,” “DISABLED,” or “RESOLVED.”

When encountering an indicator of **key compromise**, start with three questions: **“Which key material, usage permission, or trust-source control does the adversary hold?”, “Which ciphertexts, signatures, users, and systems may be impacted?”, and “How must we contain, replace keys, restore trust, and handle historical data without introducing further risk?”** Only a workflow that answers those questions with **key inventory, KMS/HSM policies, application authorization, auditing, testing, and recovery evidence** can manage cryptographic key incidents safely and responsibly.
