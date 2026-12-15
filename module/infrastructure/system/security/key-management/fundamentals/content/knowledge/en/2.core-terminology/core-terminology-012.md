# Key Compromise: When a Cryptographic Key Is Compromised

> **Chapter:** Core Terminology  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

**Key compromise** is a situation where the confidentiality, integrity, or control of a **cryptographic key** has been breached, or there are reasonable grounds to suspect a breach. This is a severe security event because keys govern who can **decrypt data**, **create signatures**, **produce authentication codes**, or **execute cryptographic operations**. An incident can affect previously stored data, new data, and other systems' trust in cryptographic outputs.

Crucially, **key compromise is not synonymous solely with a hacker reading raw key bytes**. If an attacker cannot export a private key yet hijacks an identity authorized to call `Sign` in KMS, they can still generate unauthorized signatures. Likewise, if they gain permission to call `Decrypt` across a large ciphertext set, they can obtain plaintext even while key material stays inside an HSM.

After this lesson, learners can:

- Identify forms and indicators of **key compromise** across the lifecycle of key generation, provisioning, storage, usage, rotation, revocation, and destruction.
- Distinguish **key material exposure**, **abuse of key usage permissions**, **loss of key-mapping authenticity**, and related but non-equivalent incidents.
- Estimate blast radius by key type: **DEK**, **KEK**, symmetric keys, signing private keys, HMAC keys, and connection protocol keys.
- Sequence incident response: stop abuse, assess affected data, replace keys, migrate data/trust, verify, and retire old keys.
- Design access control and auditing on KMS/HSM to reduce the likelihood and impact of key compromise.

## 1. Understanding "Compromise" Accurately

A system using cryptographic keys relies on several security assumptions:

1. **Secret key** material exists only in approved locations.
2. Only authorized principals may use the key, for the right **purpose** and **operations**.
3. Users and verifiers trust the **authentic public key/exact key identifier**, not an attacker's key.
4. The key remains within its usage period and can be disabled, replaced, and destroyed per policy.

When one of these critical assumptions is no longer trustworthy, key compromise must be evaluated. Depending on the system, "compromised" may be **confirmed** or **reasonably suspected**; do not wait for proof of key extraction before halting abuse.

### 1.1. Four Situations to Distinguish

| Situation | Example | Security Meaning |
|---|---|---|
| **Material exposure** | Private key in a public repository; KEK copy appears in a crash dump | Someone with a copy can use the key **outside** KMS/HSM control boundaries |
| **Unauthorized key use** | Workload identity hijacked and calls KMS `Decrypt` or `Sign` | Can decrypt or sign without permission even without seeing key bytes |
| **Key control/policy compromise** | Attacker edits key policy, adds grants, repoints alias, or schedules deletion | Can open key usage permissions, redirect usage, or cause outages |
| **Key authenticity substitution** | Public key/JWKS swapped; fake key injected into trust store | Verifiers may mistakenly trust an attacker's signatures or keys |

For a **public key**, others knowing the public key value is normal and **not a compromise**. Risk lies in the corresponding private key or in the public key being swapped, misbound to an identity, or wrongly trusted. A public key can be public, yet its **integrity and authenticity** must be protected.

### 1.2. Related but Distinct Concepts

- **Key exposure:** key material is displayed, copied, or potentially escaped the security boundary; can be direct evidence of compromise or grounds to suspect compromise.
- **Key misuse:** key used for the wrong operation, wrong principal, or wrong purpose; may result from key exposure, IAM hijack, or design flaws.
- **Key loss:** loss of ability to access/recover a key, e.g., deleting a key or losing the sole backup. This is an **availability** issue; it can happen with no sign anyone else knows the key.
- **Key expiration/rotation:** key reaches due date, ends cryptoperiod, or changes version on schedule. Periodic rotation **does not prove** the old key was compromised.
- **Algorithm/protocol compromise:** algorithm or implementation is no longer sufficiently secure, e.g., nonce reused in an encryption scheme that forbids it. Keys may need replacement and data re-encryption even if no key copying was observed.
- **Credential compromise:** exposure of passwords, API tokens, or API keys used for authentication. Having "key" in the name does not turn an API key into a cryptographic key. However, if that credential permits calling KMS, credential compromise can lead to **unauthorized key use**.

## 2. Why Is Key Exposure Dangerous?

The severity depends on **role**, **coverage scope**, **usage permissions**, **validity duration**, and **data reachable by the attacker**.

### 2.1. Symmetric Encryption

If a secret AES key is exposed, anyone holding the key can decrypt ciphertext **given the required input data**, such as ciphertext, nonce/IV, and authentication tag (depending on mode). Switching keys for new data **does not remove the ability to decrypt old ciphertexts** the attacker already copied alongside the old key.

If the same key is used across too many tenants, tables, or timeframes, the blast radius is large. Conversely, designing dedicated DEKs per object or dataset shrinks the affected scope if only one DEK is exposed.

For authenticated encryption mechanisms like AES-GCM, following nonce, tag, and AAD rules remains mandatory. Rotation cannot be treated as a complete fix for a cryptographic implementation bug that already leaked data or broke integrity.

### 2.2. Asymmetric Private Keys

An exposed **signing** private key allows creating forged signatures indistinguishable from the owner's; this is an **authenticity and integrity** risk. In JWT or e-document systems, verifiers must know **when to stop trusting the old key**. Not every signature ever created with that key is necessarily forged, yet distinguishing valid signatures from forged ones after the compromise timestamp can be very difficult without trustworthy verification data.

An exposed **decryption/secret-establishment** private key can impact related messages or sessions depending on algorithm, protocol, and session key generation. For example, **forward secrecy** in a properly implemented protocol can limit decrypting past finished sessions from later exposure of a certificate private key; one must not conclude all old or new TLS connections were definitely decrypted.

### 2.3. HMAC Keys

When a secret HMAC key is exposed, an attacker can generate **valid MACs** for arbitrary messages, e.g., forging webhooks given sufficient protocol context. Because HMAC keys are often shared between producer and verifier, broader key distribution creates more potential leak points. Where possible, issue keys per partner/workload and manage versions to replace individual scopes separately.

### 2.4. Root Keys in Envelope Encryption

In **envelope encryption**, a **data-encryption key (DEK)** encrypts data; a **key-encryption key (KEK)** wraps/protects the DEK. The KEK may be held inside KMS/HSM.

```mermaid
flowchart LR
    DATA["Plaintext"] -->|"Encrypt with DEK"| C["Data ciphertext"]
    DEK["DEK"] -->|"Wrap with KEK"| W["Wrapped DEK"]
    KEK["KEK in KMS/HSM"] -->|"Protects"| W
    C --> STORE["Storage"]
    W --> STORE
```

If **one DEK** is exposed, scope is usually the data encrypted under that DEK. If a **KEK** is exposed as key material and the attacker holds corresponding wrapped DEKs, scope can spread across **many datasets**. If the attacker only gained permission to **call KMS Decrypt/Unwrap** without KEK material, scope depends on which ciphertexts/wrapped DEKs they reached, permission limits, invocation conditions, and how long permissions were abused.

**Rewrapping** DEKs with a new KEK protects wrapped DEKs going forward, yet **does not revoke** plaintext DEKs or ciphertexts the attacker already took. If a DEK was exposed, evaluate the need to **generate a new DEK and re-encrypt data**. If only rotating the KEK, rewrapping may suffice to transition to protection under the new key **when DEKs remain uncompromised and the threat model permits**.

## 3. At Which Lifecycle Stages Does Key Compromise Occur?

| Stage | How Compromise Can Appear | Related Preventive Measures |
|---|---|---|
| **Key generation** | Weak random source, leaked seed, generating keys on a compromised build host | Use proper CSPRNG/KMS/HSM, control environment and entropy sources |
| **Provisioning/distribution** | Sending private keys over chat, email, artifacts, or insecure channels | Prefer granting key usage permissions over copying keys; protect transport and workload identity |
| **Storage** | Keys in repositories, config files, dumped env vars, public backups | Dedicated keystores, encryption at rest, backup controls, minimize copies |
| **Usage** | `Sign` or `Decrypt` permissions abused; app hit by remote code execution | Least privilege, role separation, restrict key purpose, operation monitoring |
| **Rotation** | Keeping old keys too long; old keys accepted indefinitely | Manage versions, cryptoperiods, retirement times, and migration plans |
| **Revocation/disablement** | IAM policies/grants not withdrawn; apps still using caches or key copies | Revoke permissions at the right layer; handle material outside KMS; verify closure |
| **Destruction** | Key copies remaining in backups/logs; or destroying keys while data still needs decryption | Inventory copies, destruction schedules, proper deletion evidence, and recoverability checks |

**Cryptoperiod** is the span during which a key is authorized for a defined purpose, such as creating new ciphertexts. Usage duration for **decrypting old data** can exceed duration for **encrypting new data**. Hence, a key "retired from new encryption" cannot necessarily be destroyed immediately.

## 4. What Signs Indicate a Need to Investigate Compromise?

Key compromise does not always raise obvious alarms. Signal groups should be combined with system context:

### 4.1. Evidence of Key Material Exposure

- Discovery of a private key, symmetric key, or file containing key material in repositories, build artifacts, logs, crash dumps, backup files, or unauthorized sharing channels.
- Evidence an unauthorized process or account read a keystore file, exported a key, or downloaded a backup containing keys.
- Secret scanning, DLP, or endpoint forensics showing key values appearing outside controlled zones.

### 4.2. Signs of KMS/HSM Abuse

- Sudden spikes in `Decrypt`, `UnwrapKey`, `Sign`, or `GenerateDataKey` calls, off-hours, or from identities that never previously used the key.
- Unusual changes to key policies, IAM roles, grants, aliases, disable/delete status, or export permissions where supported by the product.
- Production keys invoked from workloads, accounts, or runtime regions outside approved architecture.
- Signing operations executed outside normal document/token issuance flows; signature counts inconsistent with business volume.

### 4.3. Signs in Dependent Systems

- Tokens with valid signatures issued outside the identity system or carrying anomalous claims.
- Webhooks with valid MACs arriving from improper sources or business states.
- Certificates replaced, public keys/JWKS changed off-schedule, or a service trusting a key not belonging to the owner.

**Auditing limitations:** An exported copy of a key can be used elsewhere **without generating further KMS logs**. Conversely, KMS logs recording operation calls alone may be insufficient to conclude plaintext was exfiltrated: cross-check ciphertext read permissions, applications, network, data access, and command outcomes. Absence of anomalous logs **does not prove a key has not been compromised**.

## 5. Estimating Blast Radius

Before deciding how to replace keys, build a dependency map:

| Affected Key Type | Exploitability | What to Inventory |
|---|---|---|
| **DEK** | Decrypt data under that DEK, if corresponding ciphertext is held | Records/objects/tenants, backups, DEK versions, plaintext distribution paths |
| **KEK/KMS key** | Unwrap many DEKs or execute operations across a broader ciphertext set | List of wrapped DEKs, grants/IAM, dependent services, backups, and key version history |
| **JWT signing private key** | Forge tokens still trusted by verifiers | Public key/JWKS, `kid`, audience, token TTL, issuer, validators, and key caches |
| **TLS certificate private key** | Impersonate endpoints or impact connection security depending on protocol | Certificates, domains, client trust stores, revocation, related sessions/protocols |
| **HMAC/webhook key** | Produce valid forged MACs | Partners, endpoints, message formats, replay protection, and versions |
| **Data/document signing key** | Create forged signatures, undermining signature trustworthiness | Verifiers, documents, timestamps, signing workflows, chain of trust |

To avoid underestimating or exaggerating impact, answer at least seven questions:

1. **Which key** is affected (ID, type, version, alias, owner, and environment)?
2. **What type of compromise** occurred: key material exposure, hijacked operation calls, altered key policy, or swapped trust key?
3. **Since when** might the key no longer be trustworthy? Is there evidence of start time or only a suspected window?
4. **Who could use** that key, from where, and on which data/message types?
5. **What artifacts** may have been taken: ciphertexts, wrapped DEKs, plaintext, tokens, signatures, backups, or public key metadata?
6. **Do other keys** depend on this key, e.g., a KEK wrapping thousands of DEKs?
7. **If disabled immediately**, which services will halt or which data becomes undecryptable? Can abuse be blocked at IAM/application layers before changing key state?

Distinguish **potentially affected scope** from **confirmed exploited scope**. For instance, a compromised KEK puts many wrapped DEKs at risk, yet is insufficient basis to conclude an attacker downloaded every ciphertext without evidence.

## 6. Responding to Key Compromise in Proper Order

### Step 1 — Activate Incident Response and Preserve Evidence

Record key ID/version, owner, environment, usage purpose, discovery context, timestamps, and suspected identities. Preserve audit logs from KMS/HSM, IAM, secrets manager, applications, data stores, and network access within organizational response authority/procedures. Preserve evidence per policy, yet **never copy private keys or sensitive plaintext into tickets/logs** merely to prove the incident.

Clearly separate **observed facts**, **hypotheses**, and **unknowns**. Never assume one key read means all data was decrypted, nor wait to prove every hypothesis before blocking an actively abused account.

### Step 2 — Halt Ongoing Abuse

Depending on the situation:

- Invalidate sessions/credentials of compromised workloads; withdraw IAM permissions, key grants, signing/decryption rights, or block unauthorized access paths.
- Shut down abused signing or token-issuance flows, isolate infected hosts/runners, stop publishing artifacts containing keys.
- If key material was exported/exposed, treat that key as **incapable of regaining secrecy** merely by revoking KMS call permissions. Replace the key and remediate distributed copies.
- With HSM/KMS still serving critical data decryption, disabling requires impact assessment: you may first need to block **unauthorized access paths**, maintain a controlled recovery path, and execute migration.

Do not permanently destroy a key right upon incident discovery if the system still needs it to migrate data, verify old records, or restore backups. **Containment** and **destruction** are two distinct decisions.

### Step 3 — Investigate, Scope, and Prioritize

Correlate operation logs with access permissions to ciphertexts/data objects, policies, grants, key versions, and changes near the suspected timeframe. Determine whether the attacker obtained **key bytes**, only **permission to call key APIs**, or only **altered key mappings**. Check dependencies with signature verification systems and backup storage systems.

Prioritize by ongoing forgery potential, data sensitivity, number of affected tenants/systems, volume of data still needing decryption, and retention mandates. Lack of evidence must not become a conclusion of safety; explicitly note uncertainty levels.

### Step 4 — Generate Replacement Keys and Migrate Safely

Generate new keys using appropriate key generation mechanisms, using cleaned permissions and environments. Never generate new keys on a compromised host or pipeline. Plan transitions by key type:

| Case | Primary Recovery Action |
|---|---|
| **Signing private key** | Generate new key pair, switch issuer to new key, update trust/JWKS/certificates and policy to stop trusting old key |
| **TLS private key** | Generate new key and certificate, deploy, request revocation of old certificate as appropriate; check trust mechanisms and client behavior |
| **HMAC key** | Generate new key, exchange securely with users, switch MAC version, and stop accepting suspected key |
| **Exposed DEK** | Generate new DEK, re-encrypt affected data, update metadata and wrapped DEK; handle copies and backups per policy |
| **Exposed KEK** | Replace KEK and process affected wrapped DEKs; if attacker may have unwrapped/taken DEKs, consider replacing DEKs and re-encrypting data |
| **Compromised KMS permissions** | Revoke/re-architect abused IAM roles, grants, and sessions; assess operations executed, change keys when real risk demands |
| **Swapped public key/JWKS** | Restore authentic distribution channel/key mapping, update trust, verify integrity, and review wrongly accepted messages |

Do not confuse **KMS key rotation** with **reencryption**. In many KMSs, rotation creates new material/versions allowing new encryption while preserving decryption of old data; this aids availability, yet **does not make old data confidential again** if an attacker already took the key and ciphertext.

### Step 5 — Invalidate the Old Key Everywhere It Is Still Accepted

This is often the hardest step: services may still hold keys in memory caches, trust stores, JWKS caches, configs, or backups. You must update **everywhere keys are verified/consumed**, not just change the value in one store.

For digital signatures, decide clearly how to handle messages/tokens signed before the suspected time, during the suspected window, and after discovery. For JWTs, changing only `kid` at the issuer while verifiers still accept the old key allows forged tokens signed with the old key to keep passing. Narrow or stop trusting the old key per risk, and manage issued tokens/sessions.

For digital certificates, revocation workflows in PKI, CRL/OCSP, or other trust mechanisms depend on client systems; never assume every client immediately checks and rejects a newly revoked certificate. For long-term signed documents, evaluating historical signatures may require trusted timestamps and dedicated verification policies.

### Step 6 — Verify, Monitor, and Close the Incident

Verify that new services use the right keys, preserved data remains decryptable, all verifiers are updated, old permissions are genuinely withdrawn, and no unmanaged key copies remain. Watch for anomalous `Decrypt`/`Sign` logs, verification/cutover errors, decryption success rates, and traffic from revoked identities.

Destroy the old key only after confirming zero valid remaining usage, migration completion, and compliance with retention/recovery policies. Then document root cause: how the key/usage path was compromised, why controls failed to block it, and how long detection and remediation took.

## 7. Real-World Example: Compromised Application Identity with KMS Decrypt Permission

Suppose `orders-service` stores order data using envelope encryption. A KEK in KMS wraps multiple DEKs, each protecting a group of records. The application is granted `kms:Decrypt` on the KEK to decrypt DEKs when reading orders.

An attacker exploits an application vulnerability and obtains the workload's active session. They send bulk data read requests, then call `Decrypt` to unwrap accessible DEKs. In this situation:

- **The KEK was not necessarily exported**: the KEK may still reside inside KMS/HSM.
- **It is still an unauthorized key use incident**: `Decrypt` call permission is being abused.
- **Data may be exposed**: the attacker obtained ciphertexts, wrapped DEKs, and unwrap/decryption results within their reachable scope.
- **Rotating the KEK alone is insufficient**: data extracted as plaintext cannot be "revoked"; if plaintext DEKs were copied, newly wrapped DEKs do not protect old ciphertexts from someone holding the DEK.

Logical handling flow:

```mermaid
flowchart TD
    DETECT["Detect anomalous Decrypt"] --> STOP["Isolate workload, revoke abused sessions and permissions"]
    STOP --> SCOPE["Correlate KMS logs + object access + IAM changes"]
    SCOPE --> Q{"Evidence or risk of DEK/KEK exposure?"}
    Q -->|"Yes"| REKEY["Create new DEK/KEK per scope; re-encrypt when needed"]
    Q -->|"Unconfirmed"| POLICY["Restore IAM/KMS policies; evaluate decrypted data"]
    REKEY --> TEST["Verify data, application, and logging"]
    POLICY --> TEST
    TEST --> RETIRE["Retire old permissions/keys once migration completes"]
```

In the incident report, separate three counts:

1. **Objects at risk:** data that the compromised credential *could* access per IAM, policies, and architecture.
2. **Objects observed accessed/decrypted:** based on trustworthy logs and other evidence.
3. **Objects requiring cryptographic transition:** data/DEKs/KEKs that must be replaced and re-encrypted per risk analysis, which may differ from the two groups above.

Never lump these three scopes into one blanket conclusion like "all data was decrypted" or "no logs means no leak."

## 8. Illustrative Technical Workflow When Keys Must Be Replaced

The following is **pseudocode**, used to illustrate orchestration. It is neither a KMS SDK nor directly runnable Java code:

```text
incident = incidentRegistry.open(
    affectedKeyId, suspectedWindow, evidenceReferences
)

// Block unauthorized permissions while planning decryption path for recovery.
identity.revokeCompromisedSession()
kms.revokeUnexpectedGrants(affectedKeyId)
audit.snapshotRelevantEvents(incident.id)  // Metadata only, never log key/DEK

newKEK = kms.createKey(restrictedPolicy)

for record in inventory.recordsProtectedBy(affectedKeyId):
    oldPlainDEK = controlledRecovery.unwrap(
        record.wrappedDEK, record.keyId
    )

    if incident.dekMayBeCompromised(record):
        plaintext = aead.decrypt(
            oldPlainDEK, record.ciphertext, record.nonce,
            record.tag, record.aad
        )
        newPlainDEK = secureRandom.generateDataKey()
        (newCiphertext, newNonce, newTag) = aead.encrypt(
            newPlainDEK, plaintext, record.aad
        )
        newWrappedDEK = kms.wrap(newKEK, newPlainDEK)
        atomicStore.replaceRecordAndKeyMetadata(
            record, newCiphertext, newNonce, newTag,
            record.aad, newWrappedDEK, newKEK.id
        )
        clearSensitiveBuffersAsPossible()
    else:
        // Valid only if risk analysis concludes the DEK remains trustworthy.
        newWrappedDEK = kms.wrap(newKEK, oldPlainDEK)
        atomicStore.replaceWrappedDEKAndKeyId(
            record, newWrappedDEK, newKEK.id
        )

verifyMigrationCoverage()
verifyDecryptAndRecovery()
retireOldKeyOnlyAfterDependenciesAreResolved()
```

**Important constraints in real implementations:**

- Must accurately identify records, backups, sync replicas, and data versions depending on the old key; the loop above assumes a trustworthy inventory.
- Writing new data must be **atomic or have checkpoint/retry/idempotency mechanisms** to avoid ciphertext and metadata pointing to two different key sets; migration implementations must handle concurrent updates.
- Must use standard AEAD APIs, generate nonces never reused with the same DEK, and verify tags/AAD before accepting plaintext. Never invent encryption algorithms.
- Plaintext DEKs and data plaintext pass through memory during recovery; isolate workloads, enforce permissions, limit lifetimes, and avoid logging. In the JVM, wiping every sensitive copy from memory cannot be guaranteed.
- Revoking external permissions and migrating all data can be lengthy work. Systems must manage key states **new / active / decrypt-only / disabled / scheduled-for-destruction** suited to the service, while clearly specifying when policies stop trusting the old key.
- Key replacement cannot erase plaintext/ciphertext/DEK copies an attacker already stole. Parallel handling of investigation and data-breach response obligations is required where warranted.

## 9. Preventive Controls and Impact Reduction

### 9.1. Shrink Where Keys Appear

Prefer keeping long-lived private keys or KEKs in **KMS/HSM**, having applications invoke operations by identifier and policy instead of downloading key material if architecture supports it. Restrict key export, copying through CI/CD, writing to environment variables, temporary files, or logs. When key material distribution is unavoidable (e.g., shared HMAC), encrypt in transit/at rest and track recipients, versions, and key age.

### 9.2. Least Privilege and Separation of Roles

Separate permissions for **Encrypt**, **Decrypt**, **Sign**, **Verify**, **GenerateDataKey**, **CreateKey**, **UpdateKeyPolicy**, **DisableKey**, and **ScheduleKeyDeletion**. A signing-only service does not need Decrypt; an operations account should not automatically have permission to sign every document. Controlling who can edit **IAM policies/grants** is as important as controlling who invokes operations.

Apply workload identity, short-lived tokens, environment/region conditions where appropriate, separation of duties between key admins and applications, and multi-party approval for severe destruction actions if supported.

### 9.3. Limit Key Scope and Usage Duration

Use a clear key hierarchy: KEK separate from DEK, DEK appropriately scoped (by object, tenant, or data group). Never reuse the same key across multiple algorithms/purposes unless cryptographic design allows it. Set cryptoperiods, rotation policies, and retention per data type. Deletion waiting periods and key recovery workflows must account for backups/long-term archives.

### 9.4. Auditing and Anomaly Detection

Collect metadata on key ID, identity, operation type, timestamp, success/failure, policy/grant changes, and related data access. Alert on baseline deviations such as spikes in Sign/Decrypt or unfamiliar workloads. Protect audit logs themselves from unauthorized modification/deletion; never write key bytes, tokens, plaintext DEKs, or customer data into logs.

### 9.5. Maintain a Ready Response Plan

Maintain an inventory mapping key ID → owner → purpose → dependent systems → ciphertext/backup locations → recovery policy. Rehearse revoking IAM/grants, switching key versions, rewrapping, reencrypting, updating certificates/JWKS, and handling client caches. Verify both sides: **stop trusting compromised keys** and **avoid losing valid data from premature key destruction**.

## 10. Misconceptions to Avoid

| False Claim | Correct Understanding |
|---|---|
| "A KMS key is non-exportable, so it cannot be compromised." | Key material may be non-exportable, yet **key usage permissions** or **key policies** can still be hijacked/abused. |
| "Just rotating the KEK makes all old data safe again." | Rotation does not revoke stolen plaintext/DEKs/ciphertexts; you must evaluate rewrap, DEK replacement, reencrypt, and exposure scope. |
| "Public key exposure means secret exposure." | Public keys may be public; protect the authenticity of the public key mapping and the corresponding private key. |
| "Disabling a key equals deleting a key." | Disabling usually blocks service-mediated usage; destroying key material can be irreversible and remove decryption capability. |
| "Seeing no unusual KMS calls means the key is definitely safe." | An exported key copy can be used outside the system without appearing in KMS audits. |
| "Changing the JWT signing private key is enough to stop forged tokens." | Verifiers must update trust/key caches and stop accepting old keys per risk; forged tokens signed by old keys may still be trusted if verifiers have not updated. |
| "Any leaked API key is a cryptographic key compromise." | API keys are usually credentials; distinguish asset types. If an API key/credential permits calling KMS, it also creates **unauthorized key use** risk. |

## 11. Self-Check Questions

**1. If an attacker gains `kms:Sign` permission without exporting the private key, has key compromise occurred?**  
**Unauthorized key use** may have occurred if that permission was hijacked or misused. You must investigate generated signatures, revoke permissions, and replace keys/trust as appropriate; the event does not necessarily prove the private key was copied.

**2. When a DEK is exposed, is changing the KEK and rewrapping that DEK sufficient?**  
No. An attacker knowing the old DEK can still decrypt old ciphertexts within that DEK's scope. Evaluate replacing the DEK and re-encrypting at-risk data, while addressing copies the attacker may have collected.

**3. Is a public key published on a public website compromised?**  
No, if it is merely intentional publication of a public key. Compromise involves private keys, unauthorized alteration/swapping of the public key, or loss of authenticity binding the key to its subject.

**4. When a KEK is suspected of compromise, should it be permanently deleted immediately?**  
Do not destroy blindly. Stop abuse immediately, preserve evidence, identify dependent data, orchestrate migration/recovery, and only then destroy per policy. Deleting prior to migration can make valid data undecryptable.

**5. How to distinguish KEK material exposure from KMS API abuse?**  
Check export capability/files containing keys, grant/IAM history, operation call logs, and wrapped DEK/ciphertext access. With a copy of raw key bytes, an attacker can operate outside KMS; with API abuse only, service permission scope/access paths/logs can help narrow it down, though evidence must be verified.

## 12. Remember

**Key compromise is the loss or suspected loss of secure control over key material, key usage permissions, or trust in a key.** Impact differs across symmetric keys, signing/decryption private keys, HMACs, DEKs, and KEKs; hence no single "rotate key" action automatically fixes every incident.

In a secure key management model, **KMS/HSM** houses key material and enforces operations, **envelope encryption** limits and organizes DEK/KEK scope, **IAM** restricts identities allowed to use keys, and **audits** supply forensic evidence. These mechanisms must tie into the lifecycle **generation → provisioning → storage → usage → rotation → revocation → destruction**. When compromise is suspected, **halt abuse early, measure blast radius, restore trust and availability verifiably**, and only then safely retire the old key.
