# Compromised state — The compromised cryptographic key state

## 1. What is the compromised state?

**Compromised state** is a state in the cryptographic key lifecycle indicating that **the key or the capability to use the key no longer meets original trust assumptions because it has been violated**. Depending on the key type and event, the cause may be **exposure of secret key material**, unauthorized replacement/modification, or an attacker **seizing permission to execute cryptographic operations with the key** without exporting the key outward.

For example, an AES-256 key used to encrypt customer records is written into logs and the logs are copied by an unauthorized person. That key must be considered **compromised**: keeping the same key and continuing encryption no longer satisfies the security objective, even though AES-256 remains a strong algorithm. Another case: a private signing key sits inside an HSM in non-exportable mode, yet an application account with **Sign** permission is hijacked. The attacker can produce valid signatures without reading the private key; this is still a **key misuse incident** requiring remediation, even though conclusions on whether physical key material was extracted may differ.

In the **Key lifecycle** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the compromised state is a decision point in the lifecycle of **generation, provisioning, storage, usage, rotation, revocation, and destruction**. When a key is compromised, the objective is not just flipping a state flag: you must **halt or restrict dangerous operations, assess dependent keys/data, transition to new trusted keys, handle copies, and audit the incident**.

> **Core rule:** An exposed key **never becomes secret again** merely by changing an alias, disabling it in KMS, or deleting one copy. The compromised state must be tied to **risk remediation decisions** and a traceable incident history.

## 2. When is a key considered compromised?

Not every key-usage error proves key material was exposed. However, a lack of extraction evidence **is not enough** to claim the system remains safe.

| Scenario | Initial assessment | Response principle |
| --- | --- | --- |
| Raw DEK, MAC key, or private key appears in unauthorized data store/logs | Grounds for **key material exposure** | Mark compromised per procedure, block new use, scope dependent ciphertexts/signatures |
| HSM reports private signing key usage from an unfamiliar identity | Grounds for **usage permission abuse**; not certain private key was exported | Block identity and permissions, isolate Sign behavior, investigate issued signatures |
| A KMS admin account suspected hijacked with no key-usage commands seen yet | **Suspected compromise / under investigation** | May temporarily suspend sensitive permissions, preserve evidence, check logs and access scope |
| DEK generated from a predictable random source | Key secrecy may be guessed even without observed exfiltration | Assess key recovery feasibility, replace key, re-encrypt dependent data |
| Public verification key in key registry replaced with attacker's key | **Compromised public key authenticity/trust** | Restore trust source, stop accepting forged signatures, review Verify decisions |
| Certificate expires on schedule, private key shows no sign of exposure | **Expired**, not automatically compromised | Stop using outside policy; rotate or renew per procedure |
| Key reaches usage end and is normally retired from creating new ciphertexts | **Deactivated/retired**, not automatically compromised | Retain historical read/verification permissions if permitted |

**Key distinction:** The **compromised** state can reflect loss of confidentiality, loss of integrity, or loss of usage-permission control. Record clearly the **incident type and evidence confidence level**, because technical actions and impact scopes differ.

### 2.1. Confirmed, suspected, and exposed

Three useful labels during investigation:

- **Suspected:** Alerts or suspicious indicators exist, requiring evidence preservation and containment. Emergency measures may be applied before incident confirmation.
- **Confirmed compromise:** Sufficient grounds exist under organizational procedure to conclude the key/key material or usage rights were violated.
- **Exposure:** Key appeared in a policy-violating location (repository, log, crash dump, backup…). Exposure is a major risk indicator, though who read it and during what window may require further investigation.

These names are **illustrative operational labels**, not a mandatory state set for every KMS. **Technical state** (e.g., disabled) should be separated from **security conclusion** (compromised confirmed) to avoid losing meaning during investigation.

## 3. How does Compromised differ from deactivated, revoked, and destroyed?

These terms are related but not interchangeable.

| State / action | Primary meaning | Does it restore exposed secrecy? |
| --- | --- | --- |
| **Active** | Key is currently permitted per purpose and policy | Not applicable |
| **Suspended / disabled** | Temporarily or actively blocks certain usage operations | **No**; only restricts current usage paths |
| **Deactivated / retired** | Stopped from new operations on schedule; may permit legacy operations | **No** |
| **Compromised** | Key or key usage capability lost a critical trust property | **No**; this is an incident finding |
| **Revoked** | Withdraws trust/authorization validity, e.g., certificate or key usage rights | **No**; helps systems stop trusting or using the key |
| **Destroyed** | Destroys usable key material inside a controlled boundary | **No**, if copies exist outside control |

**Compromised is a security state; disable/revoke/destroy are related operational measures or states.** A key can simultaneously be recorded as **compromised** and **disabled**, or even have its key material in KMS **destroyed**. The system must not delete incident records when the key is deleted.

### 3.1. A conceptual state machine

~~~mermaid
stateDiagram-v2
    [*] --> PRE_ACTIVE: Create and verify
    PRE_ACTIVE --> ACTIVE: Activate
    ACTIVE --> SUSPENDED: Suspicion or policy
    SUSPENDED --> ACTIVE: Investigation concludes safe, approved
    ACTIVE --> DEACTIVATED: Rotate / normal retirement
    SUSPENDED --> COMPROMISED: Compromise confirmed
    ACTIVE --> COMPROMISED: Exposure or abuse detected
    DEACTIVATED --> COMPROMISED: Old key copy leaked
    ACTIVE --> DESTROYED: Destroy per procedure
    DEACTIVATED --> DESTROYED: Dependencies and retention ended
    COMPROMISED --> DESTROYED: Post-response, dispose remaining material
~~~

The diagram is illustrative only; **no single state machine applies to every provider**. Once a key is marked compromised, treat it as a **security state that does not automatically return to active**. If investigation shows the alert was a false positive, record the conclusion and approval per policy; never silently rewrite history.

### 3.2. Blocking new usage vs. handling old data

Example of a compromised DEK:

- **New Encrypt:** Immediately stop creating new ciphertexts with that DEK.
- **Historical Decrypt:** Normal APIs may need to be blocked; in some recovery scenarios, a specially controlled workflow may need to read old data to re-encrypt it.
- **Rewrap:** Rewrapping the same exposed DEK under a new KEK **does not restore confidentiality of the DEK**; replace the DEK and evaluate re-encryption.
- **Destroy:** Destroy only after addressing reading/migration needs and legal/retention obligations, via an approved procedure. Security urgency and availability can conflict; document the decision clearly.

## 4. Impact scope depends on key type

**A compromise incident does not have identical consequences for every key type**. Map dependency relationships before deciding remediation.

| Affected key type | Potential damage | Priority actions |
| --- | --- | --- |
| **DEK (Data Encryption Key)** | Ciphertexts encrypted with the DEK can be decrypted; with AEAD, an attacker with the key and data access can forge valid ciphertexts/tags | Stop new encrypts, create new DEK, identify and re-encrypt necessary data |
| **KEK (Key Encryption Key)** | Anyone holding the KEK plus corresponding wrapped DEKs can unwrap child keys | Inventory wrapped DEKs, replace KEK, evaluate replacing DEKs and re-encrypting data; do not blindly rewrap only |
| **Secret root/master key** | Many child keys or dependent data domains can be affected | Trigger high-severity response, evaluate the entire key tree and admin permissions |
| **Private signing key** | Forged signatures or forged certificates possible depending on permissions and purpose | Stop Sign, revoke trust/certificates appropriately, investigate issued signatures, distribute new key |
| **MAC/HMAC key** | Forged message authentication tags possible | Stop accepting/creating tags under old key per urgency, provision new key, review transactions |
| **Root CA private key** | Can cause loss of trust across the entire issued/dependent certificate chain | PKI emergency procedure, trust anchors, child certificates, client updates, and historical checks |
| **Long-term TLS authentication private key** | Attacker can impersonate endpoints under matching conditions | Revoke and replace cert/key, check abused sessions; assess FS of old sessions |
| **Ephemeral DH private / traffic key** | May expose one or a few sessions rather than all long-term assets | Isolate sessions, re-establish with new keys, investigate caches/logs and session data |
| **Pepper for password hashing** | If adversaries also hold password hashes, they can test guesses against the full formula | Rotate pepper, handle hash/account leakage, migrate/reset passwords, keep Argon2id/salt |

### 4.1. DEK–KEK–root key hierarchy

In **envelope encryption**, the DEK directly encrypts data. The KEK protects wrapped DEKs, and a root key may protect KEKs at a higher tier.

~~~mermaid
flowchart TD
    R["Root key<br/>High-level trust point"] --> K1["KEK tenant A"]
    R --> K2["KEK tenant B"]
    K1 --> D1["Wrapped DEK A1"]
    K1 --> D2["Wrapped DEK A2"]
    K2 --> D3["Wrapped DEK B1"]
    D1 --> C1["Ciphertext record A1"]
    D2 --> C2["Ciphertext record A2"]
    D3 --> C3["Ciphertext record B1"]
    INCIDENT["Root/KEK incident?"] -.->|"Evaluate all dependent branches"| R
~~~

**The diagram is a conceptual model only**; a real KMS might not expose or let users control internal root keys. When a root or KEK is exposed, do not assume the attacker captured every DEK; verify **whether the adversary holds ciphertexts, wrapped DEKs, Unwrap rights, and which copies**. Yet do not downplay risk simply because data exfiltration has not been observed.

### 4.2. Signing key compromise and historical signatures

An exposed signing key enables **forging new signatures**; key/certificate revocation must propagate to verifiers. For signatures created before the compromise time, you cannot simply conclude **all are valid** or **all are forged**. Consider trusted signing time, certificate/trust anchor, revocation status, timestamp evidence, and application policy.

A public verification key needs no secrecy, yet if the **key registry/truststore is tampered with**, Verify software may accept attacker signatures even though the real signing private key was never leaked. That scenario also requires handling **a trust-domain compromise**.

### 4.3. Forward secrecy has limits

When a server's long-term signing private key is leaked, a **TLS 1.3 session properly using ephemeral (EC)DHE** can provide **forward secrecy**: subsequent compromise of the signing key alone is insufficient to decrypt recorded past traffic. However, if **traffic keys/session secrets** were leaked, if the endpoint was compromised during the session, or if the protocol lacked FS in that configuration, the impact differs.

Therefore, never cite "TLS has FS" to skip investigation. Identify the **exact protocol, configuration, timeframe, and compromised key type**.

## 5. Detection signals and evidence sources

Typical indicators:

1. **Secret scanning** finds a key in Git, CI/CD artifacts, container images, config files, tickets, or logs.
2. **KMS/HSM audit logs** record Decrypt/Unwrap/Sign operations from unfamiliar principals, unusual hours, or sudden spikes.
3. **IAM changes:** key permissions expanded, policy edited, or roles unexpectedly granted export/import or deletion rights.
4. **Endpoint/workload compromise:** malware, credential theft, compromised containers, or memory/crash dumps copied.
5. **Ciphertext/nonce incidents:** GCM nonce reuse under the same key or weak RNG, breaking security properties even without reading key bytes.
6. **Anomalous trust chains:** unapproved certificates, modified JWKS or truststores, signer ID suddenly mapping to a different public key.
7. **External reports:** partner notifies of key leak, revoked certificate, database dump, or secret appearing in public systems.

### 5.1. Collecting evidence without further exposing the key

During investigation, preserve:

- **Key ID, key version, key type, and purpose** instead of copying the raw key.
- Access principal, permissions, timestamps, APIs called, environment/tenant, and outcomes.
- Configuration evidence, policy change history, KEK–DEK relationships, and affected ciphertexts.
- Detection time, earliest plausible exposure time, response decisions, and approvers.

**Never paste private keys/DEKs into tickets or logs as proof of incident.** "Preserving evidence" must maintain security boundaries. If a key material sample is required for forensics, procedures must specify storage, permissions, access, and secure deletion.

### 5.2. Do not confuse missing logs with no compromise

Many systems do not log every operation at every moment. Seeing no **Decrypt** event in KMS logs does not prove an attacker lacks the raw DEK obtained via Git, memory, backups, or another system.

When scope is uncertain, state clearly **the confidence level and unchecked data sources**, then apply temporary risk-based protections.

## 6. Response workflow when a key enters the compromised state

A workflow can consist of six activity groups, prioritized based on key type and incident scale.

### Step 1 — Detect, classify, and open incident

Clearly identify **key ID/version, owner, algorithm, trust domain, purpose, and current state**. Record whether suspected or confirmed and the **incident ID**. Determine whether this is **key material exposure**, **API abuse**, **loss of public-key trust source**, or a combination.

Do not wait for every single piece of evidence if an emergency action like blocking Sign or Unwrap can stop ongoing damage.

### Step 2 — Contain and block unauthorized use

- Revoke suspected compromised credentials/sessions and block invalid principals.
- Halt **Encrypt/Wrap/Sign/GenerateMac** with the affected key if there is risk of creating untrusted assets.
- Mark the state in **key registry, KMS policy, secret manager, or application** per actual mechanisms.
- If KMS supports **disable** or **suspend**, use with control; never assume that automatically invalidates distributed raw key copies.
- Preserve audits and evidence before deleting copies or modifying systems in ways that erase traces.

**Fail closed** on paths suspected compromised: never auto-fallback to a default key, skip signature checks, enable plaintext, or reuse the old key when KMS/HSM is unavailable.

### Step 3 — Assess dependencies and data scope

Inventory by:

- **Keys:** Root → KEK → wrapped DEKs, or signer → certificates → relying parties.
- **Data:** Ciphertexts, backups, snapshots, signed messages, issued tokens, webhooks, TLS sessions, and historical data.
- **Permissions:** Workloads, IAM roles, service accounts, tenants, and endpoints/APIs capable of executing operations with the key.
- **Time:** Span from earliest grounded exposure time to usage cutoff and new key deployment.
- **Copies:** Files, configs, memory/caches, CI/CD artifacts, standby systems, regions, test environments, and backups.

**Do not just count keys:** one key can protect millions of records, and one signing private key can authenticate multiple services.

### Step 4 — Replace key material and transition dependencies

Generate new keys via **trusted CSPRNG/KMS/HSM**, with new key ID/version and least-privilege permissions. Test usage paths, update workloads, and migrate according to key type:

- **Exposed DEK:** Generate a new DEK, verify ability to read old data, and **re-encrypt** ciphertexts needing migration. Do not keep the old DEK for new writes.
- **Exposed KEK:** Replace the KEK, inventory every dependent wrapped DEK, and evaluate whether **replacing DEKs** and re-encrypting is needed. Rewrap alone is insufficient if the attacker already knows DEKs or holds old ciphertexts and old wrapped DEKs.
- **Exposed root key:** Plan migration of dependent branches per actual architecture and provider policies; this may be a wide organizational incident.
- **Exposed signing key:** Create a new key pair, distribute the trusted public verification key, revoke certificates/keys via application PKI/JWKS mechanisms; handle active tokens and signatures.
- **Exposed MAC key or pepper:** Provision a new secret; for MAC, coordinate acceptance timing of new/old keys; for pepper, migration requires password input on login/reset because password hashes are one-way.

### Step 5 — Verify security and recover

Test that:

1. No new ciphertexts/signatures are created using the compromised key.
2. Relying parties no longer trust the revoked key/kid/cert outside permitted historical policy.
3. Valid data remains readable using the **new key version** or an approved migration path.
4. Caches, replicas, regions, and deployment pipelines do not replay old state or key material.
5. Auditing, alerts, backups, and restore tests continue working without downgrading verification.

### Step 6 — Close, destroy, and improve

Execute **destruction** only after evaluating data retention, recovery, and legal obligations. Record **destroyed copies, unrecoverable/irrevocable external copies, completion time, residual risk**, and fix root causes such as secret logging, overly broad IAM, or bad nonce management.

Retain **compromised state records and incident ID** per retention policy; never delete history merely because key material was destroyed.

~~~mermaid
flowchart TD
    ALERT["Key leak or abuse alert"] --> TRIAGE["Classify suspected/confirmed<br/>Record incident ID and key ID"]
    TRIAGE --> CONTAIN["Isolate permissions and dangerous ops<br/>Preserve evidence"]
    CONTAIN --> SCOPE["Inventory keys, data, signatures,<br/>tenants, copies, timeframes"]
    SCOPE --> REPLACE["Generate and activate new trusted key"]
    REPLACE --> MIGRATE["Re-encrypt / rewrap / distribute trust<br/>per key type and incident scope"]
    MIGRATE --> TEST{"Tested and free of<br/>unauthorized dependencies?"}
    TEST -->|"No"| SCOPE
    TEST -->|"Yes"| RETIRE["Revoke/destroy per policy<br/>Retain investigation and audit records"]
~~~

## 7. Compromised keys and envelope encryption: rewrap or re-encrypt?

This is an easy decision to get wrong because **changing the wrapping key** and **changing the data encryption key** are two distinct operations.

| Event | What can be done? | When is it insufficient? |
| --- | --- | --- |
| Routine KEK rotation, no exposure incident | Can **unwrap/rewrap DEKs** with new KEK inside a protected boundary, keeping ciphertexts untouched | If policy requires rotating DEKs or changing mode/algorithm |
| KEK exposed, child data/wrapped DEKs uncertain whether accessed | Rotate KEK, evaluate access logs, scope of wrapped DEKs, backups, and risk decisions | **Rewrapping alone** does not eliminate decryption of copied old wrapped DEKs |
| DEK exposed in plaintext | **Replace DEK and re-encrypt** relevant data to protect new ciphertexts | Rewrapping the old DEK alone does not restore secrecy; copied old plaintext/ciphertext may still be read |
| Root key exposed, protecting multiple KEKs/DEKs | Evaluate **the entire tree**, migrating child keys and usage permissions in a multi-phase plan | Changing only an alias or a single KEK is insufficient if other branches depend on it |
| Only **Decrypt/Unwrap** permission abused, raw key not exported | Isolate principal, monitor and assess returned content, replace key per risk | Revoking IAM does not recall already-read plaintext or DEKs returned by APIs |

**Never automatically conclude rewrap or re-encrypt is always enough:** the decision depends on what the attacker obtained, how many ciphertext/wrapped-key versions remain, and how long data must remain confidential.

### 7.1. Old ciphertexts remain assets to protect

Suppose an attacker downloaded a copy of ciphertexts and DEK v1. The next day, the system re-encrypts the entire database to DEK v2. Data **currently in the database** may be protected by v2, yet the attacker can still decrypt the **stolen v1 copy**. Rotating keys **cannot undo past leakage**.

Therefore, incident response must determine **the degree of data exposure**, notification obligations, and protective actions for affected accounts/customers rather than just verifying the new key works.

### 7.2. Rotating a key alias is not replacing key material

An **alias** in KMS can point to another key ID or version, yet changing an alias does not re-encrypt all old ciphertexts. Conversely, some KMS services offer internal **automatic rotation** where applications continue seeing one logical key ID. Exact behavior must be verified against the **active KMS/service**, never guessed from API names.

Storing **key ID/version and algorithm metadata** with data is an essential requirement to identify ciphertexts needing migration after an incident.

## 8. Digital signing keys, certificates, and trust revocation

A compromised private signing key can forge valid signatures for fake messages. For a **Root CA** or Intermediate CA, the impact can spread to certificates and services trusting that CA chain.

### 8.1. Different remediation layers

1. **Private signing key:** Block **Sign**, revoke workload permissions, investigate unauthorized signing operations, and replace key material.
2. **X.509 certificate:** Execute revocation procedures (e.g., CRL/OCSP) and reissue certificates per PKI/policy. Marking a key disabled in KMS **does not automatically update** client trust state.
3. **JWT/JWKS:** Distribute the new public verification key via a trusted issuer, stop accepting the old kid when needed, and control caches and already-issued token policies. Removing a key from JWKS can break verification of old tokens without always flushing every cache immediately.
4. **Trust anchor:** When a root of trust is compromised, prepare a plan to update truststores/clients, potentially rotating multiple certificates and managing devices unable to update.
5. **Historical signatures:** Preserve timestamp evidence, certificates, and revocation events per policy before deciding acceptance of past signatures.

### 8.2. Mathematically valid signature is not the final decision

**Verify(signature, publicKey) = true** states that the cryptographic check passes for the signed bytes and input public key. If the private key was exposed, an attacker can create identical signatures. Thus, the verifier must also check **signer identity, purpose, validity, compromised/revoked status, timestamp, and business permissions**.

For long-lived signatures, never decide mechanically with a rule like "certificate is currently revoked so all past signatures are fake." A clear policy is needed for **signing time, key compromise time, and trusted timestamp evidence**.

## 9. KMS/HSM: blocks abuse yet does not guarantee no compromise

**KMS (Key Management Service)** and **HSM (Hardware Security Module)** can generate, store, and use keys within a protective boundary. They support policies, logging, rotation, and sometimes non-exportable private keys. Still, two distinct risks remain:

- **Key material compromise:** Attacker holds the raw key or can reconstruct it; disabling KMS does not neutralize copies outside KMS.
- **Authorized API abuse:** Attacker hijacks an IAM principal permitted to call **Decrypt, Unwrap, Sign, or GenerateMac**, requesting KMS/HSM to perform valid operations without exporting the underlying key.

### 9.1. Permissions to separate

| Permission / role | Risk if hijacked | Mitigations |
| --- | --- | --- |
| **Encrypt / GenerateDataKey** | Creates unintended ciphertexts or DEKs | Scope by workload, environment, tenant, purpose |
| **Decrypt / Unwrap** | Retrieves plaintext/DEKs from accessible ciphertexts | Enforce business authorization, limit context, and monitor |
| **Sign / GenerateMac** | Creates valid signatures or auth tags for forged messages | Restrict message types/issuer, require approvals where needed, anomaly detection |
| **Admin/Change policy** | Expands permissions or changes key state | Separation of duties, two-person approval for sensitive actions when appropriate |
| **Export/Import/Backup** | Moves key material out or injects bad keys | Restrict maximally, controlled workflow, and audit trails |
| **Disable/Delete/Destroy** | Causes outage or loss of decryption capability | Restrict roles, verify dependencies, guard against accidental deletion |

**Non-exportable** does not stop all abuse. **Both key material and permission to request operations** must be protected.

### 9.2. KMS states may not match the application model

A provider may support **Enabled, Disabled, Pending deletion**, or other state names without a **Compromised** field. In that case, the system can:

1. Store **incident/security status** in an application-managed **key registry**.
2. Execute Disable, revoke grants, and block IAM and API paths per the platform.
3. Update metadata/aliases and pipelines so applications stop using the affected key.
4. Actually test that **Encrypt/Decrypt/Sign** paths no longer work in violation of policy.

Never record **"key revoked"** merely by updating a database field if legacy systems still hold API permissions to use the key.

## 10. Java: operation-control model by key state

The code below illustrates a **policy gate** for a Java service. It **does not touch key material**: it only demonstrates checking **key ID, version, purpose, and state** before calling KMS/HSM.

For simplicity, the example policy **fails closed**: keys in **SUSPENDED, COMPROMISED, or DESTROYED** cannot be used automatically; **DEACTIVATED** keys may only Verify historical signatures if permitted by purpose. A real system may have a separate approved **recovery/re-encryption** path, which must never be opened to arbitrary requests.

~~~java
import java.util.Set;

public final class CompromisedKeyPolicyDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum Operation {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, SIGN, VERIFY, GENERATE_MAC
    }

    record KeyRecord(
            String keyId,
            int version,
            State state,
            Set<Operation> permittedPurposes
    ) {}

    static boolean isOperationAllowed(
            KeyRecord key, Operation operation
    ) {
        if (key == null || operation == null) {
            return false;
        }
        if (!key.permittedPurposes().contains(operation)) {
            return false; // Verify purpose/key usage first.
        }

        return switch (key.state()) {
            case ACTIVE -> true;
            case DEACTIVATED -> operation == Operation.VERIFY;
            case PRE_ACTIVE, SUSPENDED, COMPROMISED, DESTROYED -> false;
        };
    }

    static void requireAllowed(
            KeyRecord key, Operation operation
    ) {
        if (!isOperationAllowed(key, operation)) {
            throw new SecurityException(
                    "Key operation denied by lifecycle policy");
        }
    }

    public static void main(String[] args) {
        KeyRecord active = new KeyRecord(
                "invoice-signer", 2, State.ACTIVE,
                Set.of(Operation.SIGN, Operation.VERIFY)
        );

        KeyRecord compromised = new KeyRecord(
                "invoice-signer", 1, State.COMPROMISED,
                Set.of(Operation.SIGN, Operation.VERIFY)
        );

        System.out.println("Sign with active key: " +
                isOperationAllowed(active, Operation.SIGN));
        System.out.println("Sign with compromised key: " +
                isOperationAllowed(compromised, Operation.SIGN));
        System.out.println("Verify with compromised key: " +
                isOperationAllowed(compromised, Operation.VERIFY));

        // In a real application:
        // 1. Read metadata from a trusted registry.
        // 2. Check user/workload permissions and authenticated version.
        // 3. Call requireAllowed(key, operation).
        // 4. Only then call the KMS/HSM API.
    }
}
~~~

Expected output:

~~~text
Sign with active key: true
Sign with compromised key: false
Verify with compromised key: false
~~~

### 10.1. Why must a policy gate accompany IAM and trusted data?

Checking **state** alone is insufficient. For example:

- A user could modify a **keyId** field in a request to select another key if the API does not bind tenant and resource.
- The registry state could be tampered back to ACTIVE; write permissions, change history, and data integrity must be protected.
- New state might not have propagated to all instances due to caching; **invalidation/versioning** and urgency-matched fail-closed behavior are needed.
- KMS might still accept Decrypt or Sign if IAM/KMS policy is not updated; **defense in depth** must be applied.
- **Historical VERIFY** may be permitted under a dedicated legal/forensic workflow; the example denies by default to avoid automatically trusting a compromised key.

**KeyRecord is a policy illustration**, not a standard KMS schema. For production, the system needs durable state control, atomic updates or version conflict resolution when needed, auditing, and race-condition testing.

### 10.2. How should an application flow handle an incident?

~~~text
Incident event:
    keyId = dek-invoices-v7
    reason = plaintext key found in exposed artifact

Security control plane:
    recordIncident(keyId, evidenceRef, timestamp)
    setSecurityStatus(keyId, COMPROMISED)
    revokePrincipalAccess(...)
    disableNewEncryptOrSign(keyId)
    scheduleMigrationToNewKey(...)

Data plane:
    rejectNewWriteUsingCompromisedKey()
    permitOnlyApprovedRecoveryPathWhenNeeded()
    logKeyIdOperationAndDecisionWithoutSecretMaterial()

Post-incident:
    verifyMigrationAndBackupCoverage()
    retireAndDestroyWhenApproved()
    retainIncidentMetadataForAudit()
~~~

This is **workflow pseudocode**, not specific KMS API calls. Never execute a procedure that risks destroying data without inventorying dependencies and recovery plans.

## 11. Real-world scenario: KEK exposure in a multi-tenant system

Suppose an e-commerce service uses **KMS** to protect a **KEK**; each tenant has a DEK to encrypt orders using **AES-GCM**. During a deployment, a credential with Unwrap permission on the KEK was leaked in the CI/CD system; logs recorded several anomalous Unwrap calls.

**What is known for sure:** KEK usage permissions are suspected abused. **What is unknown:** Did the adversary receive raw DEKs or only call non-exporting APIs? Which wrapped DEKs or ciphertexts were copied? How far back does the exposure window reach?

### 11.1. Triage and remediation

1. **Preserve logs**, record incident ID, key ID/version, account/role, time window, and API outcomes.
2. **Revoke leaked credentials/grants**; pause unnecessary Unwrap paths and allocate replacement permissions for verified business flows.
3. **Assess scope**: which partners/tenants use the KEK, how many DEKs were wrapped, and backups/copies created during the exposure window.
4. **Create a new KEK** and update policies; never reuse the compromised credential.
5. Decide **rewrap** vs. **replace DEK and re-encrypt** based on likelihood of DEK exposure and required assurance.
6. Test access to new and old data per permissions; block paths using the old KEK; handle instance caches and key aliases.
7. Investigate queries and records that may have been read; review data risk and notify where policies/regulations apply.
8. Document incident conclusion, remediation cost, root cause, and improvements to IAM, secret scanning, pipeline config, and logging.

### 11.2. What should NOT be done?

- **Do not** merely swap a KMS alias and claim the entire incident fixed.
- **Do not** delete the old KEK immediately while data still needs migration, unless an emergency decision accepting lost readability has been approved.
- **Do not** assume that because the HSM is non-exportable, every Unwrap call was harmless.
- **Do not** copy raw DEKs into local files to "debug" the investigation.
- **Do not** keep all tenants sharing the same Unwrap permission just to reduce administrative effort.

### 11.3. Quick decision table

| Question | If the answer is yes | Impact on decision |
| --- | --- | --- |
| Does the attacker have the raw KEK or can they unwrap from copies? | Collected wrapped DEKs are at risk | Must evaluate all child data and old copies, not just rewrap |
| Does the attacker have the raw DEK? | DEK is compromised | Prioritize replacing DEK/re-encrypting and assessing old plaintexts |
| Was only Unwrap permission abused? | KEK bytes not necessarily exposed | Revoke principal, inspect API outputs, scope, logs, and policies |
| Do multiple tenants share the KEK? | Large blast radius | Partition keys and permissions to shrink blast radius |
| Do backups contain old wrapped DEKs? | Old copies can still be copied/unwrapped | Check retention, restore capability, and backup protection |
| Does the KMS API still allow calls from the old principal? | Containment is incomplete | Block permissions and test real invocation paths |

## 12. Auditing, alerting, and operational objectives

A secure key management system must **see and respond** to incidents. Events that should be audited, depending on platform capabilities:

- Key creation/import, key policy edits, grant creation and revocation, key export (if supported).
- Encrypt/Decrypt, Wrap/Unwrap, Sign/GenerateMac from specific workloads and key IDs.
- Active/Suspended/Compromised state transitions, certificate revocations, disable, and scheduled deletion.
- Alias changes, truststore/JWKS changes, DEK/KEK rotations and migrations.
- Authentication errors, anomalous usage spikes, operations from new roles or mismatched tenants.

### 12.1. Metrics to track

| Metric | Why is it useful? |
| --- | --- |
| **Time to detect** | Time from when compromise could begin to detection |
| **Time to contain** | Time to block credentials and key-abuse paths |
| **Affected key versions** | Number of key versions within incident scope |
| **Dependent assets** | Dependent ciphertexts, wrapped DEKs, signatures, tokens, or systems |
| **Migration coverage** | Percentage of assets migrated to new keys and verified |
| **Residual legacy usage** | Old key invocations still occurring after the block milestone |
| **Recovery success** | Ability to recover valid data after key replacement |

Never log **secret material, plaintext DEKs, private keys, or sensitive customer data** just to increase observability.

### 12.2. Distinguishing cryptographic logs from business logs

KMS can log a successful Decrypt call, yet does not know whether that call matched **permission to view an invoice**. Correlate:

**KMS logs** (principal, key ID, operation) + **application logs** (user, tenant, record, authorization decision) + **incident timeline**.

Correlation identifies unauthorized data access without putting raw keys into analytics systems.

## 13. Common mistakes when handling the compromised state

| Mistake | Why is it dangerous? | Remediation |
| --- | --- | --- |
| Only setting **status=COMPROMISED** in a database | KMS/APIs, caches, or other services can still use the key | Synchronize policies, revoke grants, disable usage paths, and test |
| Assuming non-exportable keys cannot be abused | Compromised workloads can still make valid Sign/Unwrap calls | Control APIs, contextual authorization, monitor, and investigate |
| Only rewrapping an exposed DEK | Old DEK still decrypts old ciphertexts | Replace DEK and re-encrypt when risk demands |
| Only rotating KEK when root key is compromised | Other key branches still depend on compromised root | Inventory entire key tree and design migration |
| Destroying key immediately on detection | May lose ability to read data/backups and destroy evidence | Contain first; destroy after incident assessment, migration, and retention |
| Keeping old key forever for compatibility | Widens abuse window, especially after exposure | Set deadlines, special recovery paths, and retirement criteria |
| Letting systems auto-fallback to old key | Compromised key keeps producing new ciphertexts/signatures | Fail closed; never let fallback reduce security |
| Thinking updating a server cert makes all clients stop trusting | JWKS/truststore caches may still hold the old key | Distribute and verify recipient state, timeouts/refresh |
| Treating Verify=true as absolute validity | Signer key may be leaked, signed at wrong time or wrong purpose | Check trust state, timing, identity, and business permissions |
| Investigating only key ID without checking version/alias | Misses ciphertexts and dependent branches | Maintain version metadata, DEK/KEK relationships, and asset inventory |
| Treating absence of logs as absence of incident | Logs may be incomplete or key copied elsewhere | Assess evidence sources, note uncertainty, and mitigate risk |
| Forgetting backups and standby environments | Restores bring old keys and old policies back to production | Inspect/adjust backups, regions, and recovery procedures |
| Recording raw key in investigation tickets | Amplifies the key exposure incident itself | Use key ID, appropriate fingerprint, evidence reference, and secure vault |
| Deleting records once key is destroyed | Loses traceability, response proof, and lessons learned | Store incident records independently of key material |

## 14. Checklist for handling a compromised key

Before closing the incident, answer:

1. **Identification:** Which key, ID/version, type and algorithm, purpose, and trust domain?
2. **Evidence:** Suspected or confirmed? Exposed bytes, API abuse, or swapped public trust? What timeframe?
3. **Containment:** Stopped dangerous Encrypt/Sign/Wrap/Unwrap, revoked principals, and prevented fallback to the old key?
4. **Dependencies:** Inventoried root–KEK–DEK, ciphertexts, message signatures, tokens, tenants, regions, and related backups?
5. **Data protection:** Assessed whether the attacker obtained raw keys, wrapped keys, ciphertexts, or plaintexts?
6. **Key replacement:** Was the new key generated from a trusted source with least-privilege policy?
7. **Migration:** Selected the right action among rewrap/re-encrypt, signer/MAC key rotation, truststore/JWKS update, or password reset per key type?
8. **Compatibility:** Checked key ID/version, historical data readability, and un-updated systems?
9. **Trust:** Have verifiers stopped trusting revoked keys per timeframe and policy?
10. **Readiness:** Is there a safe data recovery, backup, and rollback plan without reviving the compromised key?
11. **Auditing:** Is there evidence of who changed policies, who used the key, which data/partners were affected, and migration outcomes?
12. **Destruction:** Have destruction criteria, copy handling, and retention obligations been approved?
13. **Root cause:** Fixed the IAM, logging, source code, CI/CD, RNG, nonce, or process flaw that caused the incident?
14. **Residual risk:** Explicitly recorded irrevocable copies and data that may have been exposed?

## 15. Key takeaways

- **Compromised state** indicates a key or key usage rights lost an essential trust property; causes may be **key material exposure**, **API abuse**, or **substituted trust sources**.
- **Compromised is not synonymous with deactivated, revoked, or destroyed.** The latter are operational measures or states; they do not make an exposed secret secret again.
- **Consequence scope depends on key type.** DEKs affect ciphertexts, KEKs/roots affect child keys, signing/MAC keys affect authenticity, and peppers affect password guessing when hashes exist.
- **Rewrap differs from re-encrypt.** If a DEK is exposed, merely wrapping the old DEK with a new KEK is not enough to restore security.
- **KMS/HSM reduces raw key exposure risk yet does not eliminate permission abuse** on Decrypt/Unwrap/Sign when workloads are compromised.
- **Incident response is a complete handling lifecycle:** detect → contain → scope → replace key → migrate dependencies → test → revoke/destroy → preserve records and improve.
- **There is no way to "erase" copied data or signatures merely by rotating.** Business and compliance impacts must be investigated and handled accordingly.

When a key enters the **compromised state**, the three questions governing the response are: **"What did the attacker already obtain?", "Which keys, ciphertexts, signatures, and services depend on that key?", and "Which assets must be replaced and migrated to restore trust without losing valid data?"** Answering those three questions turns a state in a key registry into real system protection.
