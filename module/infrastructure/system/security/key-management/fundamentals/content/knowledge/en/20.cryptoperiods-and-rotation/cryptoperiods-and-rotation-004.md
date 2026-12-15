# Rotation on Suspected Compromise — Rotating Keys Upon Indicators of Exposure or Abuse

## 1. What is Rotation on Suspected Compromise?

**Rotation on suspected compromise** is the process of **assessing risk, isolating potentially unsafe key-usage paths, generating new key material from a trusted source, transitioning systems to the new key, handling data and trust dependent on the old key, and revoking or destroying the old key under verifiable conditions**.

An incident may not yet prove that **raw key material was copied**, yet evidence such as **stolen IAM credentials, anomalous `Decrypt` calls, HSM tamper alerts, a DEK appearing in logs, unauthorized signatures, or an RNG flaw** is sufficient to trigger incident response and consider early rotation.

In the **Cryptoperiods and rotation** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this is a special case of the **cryptographic key lifecycle**: an active key may need to halt *new-use* before its planned cryptoperiod expires. This topic connects symmetric and asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, auditing, revocation, and key destruction.

Example:

- The Billing service uses `KEK-v3` in KMS to wrap invoice DEKs.
- Credentials for `billing-reader-prod` are suspected stolen.
- Audit logs show repeated `Unwrap` requests with no corresponding business activity.
- The incident team does not yet know whether the adversary retrieved plaintext DEKs or only hit failed calls.

**Do not immediately conclude "the KEK is compromised,"** yet do not let the old credential continue operating normally either. **Isolate permissions**, identify potentially affected keys and DEKs, prepare replacement keys, and decide between **rewrap or re-encrypt** based on which secret is actually at risk of exposure.

> **Principle:** **Suspicion does not mean confirmation; rotation does not mean containment; and rotating a key today does not erase data or keys copied yesterday.**

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish scheduled rotation from **incident-driven/emergency rotation**.
2. Analyze indicators of **suspected material exposure**, **key API abuse**, and **credential compromise**.
3. Select the proper order of **contain → preserve evidence → assess → rotate → cutover → remediate → retire**.
4. Decide actions for **DEKs, KEKs, signing keys, HMAC keys, KDF masters, and agreement keys**.
5. Understand blind spots of **KMS/HSM**, RAM/cache key copies, and historical data.
6. Design **versioning, dual-read/single-write, IAM, auditing, DR, and key-destruction conditions**.
7. Build runbooks, negative tests, and a Java example illustrating a policy gate during an incident.

## 2. How Do Scheduled Cryptoperiods Differ from Incident Rotation?

A **cryptoperiod** is the time span during which a key is authorized for operations defined by policy and lifecycle governance. In practice, distinguish the **protection period / window allowed to generate new outputs** from **how long old material must be retained to decrypt/verify historical data**.

| Criterion | Scheduled Rotation | Rotation on Suspected Compromise |
| --- | --- | --- |
| **Trigger** | Cryptoperiod, policy, usage limit, operational plan | Indicators of key leak, API abuse, RNG/IAM flaw, tamper |
| **Urgency** | Time available for prep/canary | May require immediate isolation even before root cause is clear |
| **Trust in old key** | Managed as legacy key while uncompromised | Must be re-evaluated; all new-use may be halted |
| **Data plan** | New-write cutover then scheduled migration | Prioritize high-risk objects; emergency re-encrypt possible |
| **Approvals** | Routine workflow | Incident commander/owner/security per emergency procedure |
| **Rollback ability** | Approved rollback may exist | **Never silently revert to using a suspected compromised key** |
| **Audit** | Track progress/compliance | Preserve evidence, build timeline, determine blast radius |
| **Completion criteria** | Dependencies cleared per rotation goal | Root cause contained; new key trusted; trust/data/backup/incident handled |

**No "90-day" cadence or fixed response time fits every key.** Cryptoperiods and incident thresholds depend on algorithm, asset sensitivity, usage count, threat model, regulations, and approved policy.

### Two Timestamps That Must Be Recorded Clearly

- **Incident observation time:** when suspicious indicators were identified.
- **Earliest plausible exposure time:** earliest time exposure could have occurred per evidence—**which may be unknown**.

The earliest plausible time is critical for evaluating **ciphertexts, DEKs, signatures, tokens, and backups** that existed during the exposure window; never assume impact started only when the alert fired.

## 3. What Types of Events Count as "Suspected Compromise"?

**Compromise** is not limited to exfiltrating raw key bytes. A key can stay inside an HSM and still suffer **unauthorized use** via an authorized API.

| Type | What May Have Happened | Example | Investigation Questions |
| --- | --- | --- | --- |
| **Raw key exposure** | Secret/private material left its boundary | DEK printed in logs, private key in snapshot | Which copies still exist? |
| **Authorized API misuse** | Adversary used valid credentials to invoke ops | `Sign` on unapproved artifact | Which unauthorized outputs were produced? |
| **Credential compromise** | Role/token/PIN/service account may be stolen | IAM key leaked | Which permissions were used and were secrets returned? |
| **Policy compromise** | IAM/grant/role trust widened without authorization | Admin added `Decrypt` grant | Who altered policy, when, and what bypass paths remain? |
| **Implementation compromise** | Nonce, KDF, RNG, or code/firmware bug | AES-GCM nonce repeated or predictable RNG | Which material and ciphertexts may be weak? |
| **Physical HSM event** | Tamper alarm or hardware anomaly | HSM tamper/self-test alert | Per docs, were keys zeroized/blocked? |
| **Trust-material compromise** | Certificate, recipient public key, or trust distribution altered | JWKS endpoint tampered | Which keys do verifiers currently trust? |
| **Backup/restore exposure** | Key backup read or restored | HSM recovery media missing | Can raw secret be reconstructed or API invoked? |

### Suspected vs. Confirmed

- **Suspected:** indicators exist without conclusive proof. Appropriate actions may include **isolating credentials, temporarily suspending new-use, opening an investigation, and preparing a clean key**.
- **Confirmed:** strong evidence shows raw key exposure or unauthorized operations occurred. Must **identify dependencies, replace material, and remediate historical data/trust** per incident type.
- **Ruled out with evidence:** signals are plausibly explained; still reconcile policy, audit coverage, and formally decide whether to resume the old key.

Never claim **"no logs seen means not compromised."** Especially when applications cache plaintext DEKs, the HSM/KMS cannot see offline local operations.

## 4. Which Signals Should Trigger an Assessment?

Common triggers:

1. **Raw key / private key / DEK appears** in logs, core dumps, CI artifacts, public files, or out-of-policy secret managers.
2. IAM credentials of a workload with `Decrypt`, `Unwrap`, `Sign`, or `GenerateDataKey` are suspected lost.
3. **Spike in Sign/Decrypt/Unwrap** outside business schedules, for wrong tenant/environment, or from an unknown principal.
4. **`CreateGrant`/`ChangePolicy` activity** immediately preceding unapproved API usage.
5. Private signing key suspected of issuing unauthorized signatures, JWTs, or release artifacts.
6. HSM reports **tamper, entropy failure, DRBG health failure, firmware integrity alert**, or loss of control.
7. **Duplicate AES-GCM nonce under the same DEK** or key generation from a predictable source detected.
8. Backups holding KEKs/DEKs/CA private keys accessed or copied outside procedure.
9. A shared multi-partner HMAC secret suspected leaked at one partner.
10. KDF master/root secret or seed exposed in an untrusted location.
11. Deployment pipeline points production to a **staging key/alias** or imports wrong raw material.
12. Administrator suspected of **modifying policies and deleting key-related logs**.

**Not every alert proves compromise.** Yet for high-risk keys such as root CA/signing keys or KEKs protecting many DEKs, a minor indicator may demand earlier isolation than a test key.

## 5. Response Goals: Reduce Risk Without Destroying Recoverability

An incident rotation decision must balance:

- **Confidentiality:** prevent the adversary from further decrypting or obtaining key material.
- **Integrity/authenticity:** stop unauthorized signing, MAC generation, or ciphertext creation.
- **Availability:** keep business services running within safe bounds.
- **Recoverability:** preserve paths to read required historical data and backups.
- **Forensics:** do not destroy evidence before preservation.
- **Containment:** stop abuse of credentials, sessions, grants, and cached DEKs.
- **Compliance:** adhere to retention, approvals, audits, and applicable notification duties.

### Do Not Treat Key Deletion as the First Reflex

Immediately deleting a KEK can render millions of wrapped DEKs **un-unwrappable**. Deleting a private signing key does not stop already-issued signatures from verifying; conversely, it can break a valid recovery process.

**Containment usually happens first via permissions, states, networks, key APIs, and incident workflows**, before deciding when to destroy material.

### Do Not Use Availability as an Excuse to Fail Open

If a signing key is suspected compromised, the system must not **silently fall back** to the old key when the new key or KMS fails. When an exception is needed, require **documented risk acceptance, scope, expiry, dual control where appropriate, and audit**—never a `try/catch` bypassing policy.

## 6. Overall Workflow: Contain, Assess, Rotate, Recover

~~~mermaid
flowchart TD
    Alert[Key compromise indicator] --> Triage[Verify signal, key ID, principal, scope]
    Triage --> Contain[Isolate credential/grant/operation; preserve evidence]
    Contain --> Type{Risk type?}
    Type -->|Raw secret exposed| Material[Replace material, assess ciphertexts/backups]
    Type -->|API misuse| Api[Block oracle, check unauthorized outputs]
    Type -->|Policy/RNG flaw| Root[Fix root cause, identify dependent keys]
    Material --> NewKey[Generate new key from trusted source and boundary]
    Api --> NewKey
    Root --> NewKey
    NewKey --> Preflight[Pre-activation: IAM, readers, DR, trust, audit]
    Preflight --> Cutover[Cut over new-use to new version]
    Cutover --> Migrate[Rewrap / re-encrypt / trust distribution per key type]
    Migrate --> Check{Unresolved dependencies and risks remain?}
    Check -->|Yes| Migrate
    Check -->|No| Retire[Revoke and destroy old key per policy]
    Retire --> Review[Audit, postmortem, improve controls]
~~~

**This is a conceptual decision flow, not strictly sequential mandatory steps.** Under high risk, **containment and new key generation** can proceed in parallel; log preservation must start early. Depending on the service, placing the system into **read-only or halting signing** during preparation may be required.

### Explicit Role Assignments

- **Incident commander:** prioritizes response, risk level, and coordinates remediation.
- **Key owner:** approves purpose, cryptoperiod, key replacement, and dependency handling.
- **Key custodian/KMS admin:** isolates/rotates/backs up within technical permissions.
- **Application/data owner:** controls writers/readers, business workflows, and data migration.
- **Security reviewer:** evaluates threat model, IAM, root cause, and evidence.
- **Auditor/forensics:** preserves and reconciles logs and change history.
- **Partner/trust owner:** updates certificates/JWKS/HMAC secrets/recipient public keys.

Separation of duties must account for **self-escalation**: an admin lacking direct `Decrypt` who can alter grants/IAM also requires control.

## 7. Step 1 — Confirm Assets and Suspected Window

Before deciding which keys to change, establish:

~~~text
incidentId: INC-2030-042
keyResourceId: billing-kek-v3
materialVersion: v3
keyPurpose: WRAP_BILLING_DEKS
stateAtDetection: ACTIVE
environment: production
tenantOrDataScope: billing-tenants
owner: billing-data-owner
custodian: kms-platform-team
firstObservedUtc: 2030-05-12T09:30:00Z
earliestPossibleExposureUtc: UNKNOWN
suspectedMode: CREDENTIAL_AND_UNWRAP_API_MISUSE
confidence: INVESTIGATING
~~~

This is an **example record**, not a vendor-standard conclusion or schema.

### Connect to the Key Inventory

- How does the material version differ from the **logical KMS resource ID/alias**?
- Was the key **generated inside the HSM/KMS**, imported, or derived from a master?
- Are there dependent **wrapped DEKs, ciphertexts, signing artifacts, HMAC peers, or backups**?
- Are there copies or wrapped exports/imports to another **region, account, or HSM partition**?
- At the suspected time, what were the **cryptoperiod, key state, and grants**?
- Which users/partners trust the corresponding **public key/certificate**?
- Which workloads hold **cached plaintext DEKs**?

**Never change an alias and conclude the key material changed.** Record the actual key ID/version used at the provider and in data envelopes.

## 8. Step 2 — Isolate Abuse Paths Before Replacing Keys

### 8.1. Revoke Potentially Compromised Principals/Credentials

- Disable/rotate risky API credentials, workload identities, or tokens.
- Revoke grants, trust relationships, and overly broad IAM policies.
- Remove suspected compromised services/instances/containers from production traffic.
- Block out-of-scope calls to `Sign`, `Decrypt`, `Unwrap`, and `DeriveKey`.
- Monitor remaining API activity; never rely on a revocation request until **actual enforcement is verified**.

### 8.2. Suspend Keys Per Provider Capabilities

You may transition the **logical lifecycle state** to `SUSPENDED` or **disable the key in KMS**, while knowing:

- A provider may block **both Encrypt and Decrypt** when `Disabled`.
- Blocking **new-use** while keeping **controlled legacy decrypt** sometimes requires app gateway / key-version routing rather than a single provider toggle.
- KMS/HSM tokens/sessions/cached plaintext keys have specific semantics; never assume all operations halt instantaneously.
- A revoked grant may leave live sessions or caches requiring product-specific invalidation.

### 8.3. Do Not Delete Evidence

Before altering the environment, preserve **KMS/HSM event IDs, application logs, IAM policy history, approval records, key inventory, CI/CD deployment revisions, timestamps, and host/backup logs** per forensics procedures.

Never write raw keys or plaintext into logs as "evidence preservation." If sensitive material must be handled for investigation, use a separate protected channel and scope.

### 8.4. Do Not Probe by Attempting to Export Keys

Forcing `ExportRawKey` or dumping JVM/HSM memory just to verify whether a key was leaked can **create a new incident**. Rely on provider attributes/evidence, audits, test keys, and approved forensic methods.

## 9. Step 3 — Classify Impact by Key Type

There is no single `rotate()` call safe for every key class. Know the **operation**, **key purpose**, and **protected assets**.

| Key or Asset | When Compromise Is Suspected | Primary Action | Mistake to Avoid |
| --- | --- | --- | --- |
| **AES DEK** | Raw bytes may be stolen, or nonce/integrity flawed | Replace DEK; assess re-encrypting historical data/ciphertexts | Only rewrapping the old DEK |
| **KEK** | Control over wrap/unwrap may be lost | Replace KEK, audit wrapped DEKs, rewrap; check DEK exposure | Thinking a new KEK protects already-stolen DEKs |
| **HMAC key** | Shared secret may be exposed at one party | New key for all parties, tight dual verification window, anti-replay | Rotating only on the sender side |
| **Signing private key** | May be copied or used for unauthorized signatures | Replace key pair, distribute new public trust, investigate past outputs | Thinking deleting the private key invalidates issued signatures |
| **CA private key** | Root/intermediate trust may be lost | PKI incident process, certificate revocation/reissuance/trust updates | Installing a new cert file without handling the chain |
| **KDF master/root** | Many subkeys depend on same source | Replace master from trusted source, enumerate descendants, migrate | Running HKDF again from the compromised master |
| **Static ECDH key** | Private agreement material may be stolen | Replace pair and evaluate dependent sessions/key schedules | Thinking ECDH automatically authenticates peers |
| **Ephemeral session key** | May be exposed locally within session | Close/renew session, assess exposed transcript/secrets | Reusing an ephemeral private key across other sessions |
| **KMS credential** | API permissions exposed, raw key not necessarily leaked | Revoke permissions, audit outputs/cached secrets, decide rotation | Concluding every key leaked or no key leaked |
| **Public key/certificate** | Publicly distributed normally | Verify trust/binding; do not treat visibility as secret leak | Rotating private key just because the public key was viewed |

**Principle:** Confidentiality protection and output-creation authority (**authenticity/integrity**) are affected differently. You may need to remediate both, but **each remediation type must match the impact**.

## 10. Key Hierarchy and Blast Radius When a Root Is Suspected Compromised

A single secret is often the **ancestor of many other secrets**:

~~~mermaid
flowchart TD
    Root[Root/Master or KDF IKM] --> KEK[Old KEK version]
    Root --> MAC[HMAC subkey]
    Root --> AGREE[Agreement/traffic subkey]
    KEK --> DEK1[Wrapped DEK dataset A]
    KEK --> DEK2[Wrapped DEK dataset B]
    DEK1 --> C1[(Ciphertext dataset A)]
    DEK2 --> C2[(Ciphertext dataset B)]
    MAC --> W[Webhook messages]
    AGREE --> S[Sessions]
~~~

**This diagram illustrates dependency relationships only**; it does not claim every system derives KEKs, HMACs, and agreement keys from the same master—in practice, separate key purposes and trust domains as required.

### When a Master / Key-Derivation Source Is Suspected Compromised

- Identify `parentKeyId`, `childKeyId`, `info`/domain, version, and scope.
- If the master is compromised, **changing the HKDF label** and deriving from **the same old master** does not restore secrecy.
- Generate a **genuinely new master** via a CSPRNG/KMS/HSM with the required assurance level.
- Migrate descendant keys and protected data/trust per key type.
- Never treat subkeys from the same master as **completely independent**; they share the same root dependency.

### If RNG/DRBG or Seed Is Suspected Compromised

Rotating with **the same weak generation source** can produce another predictable key. Fix or replace the **entropy source, provider, host, firmware, or provisioning workflow** before trusting new keys.

### If Raw Secret Was Copied Outside KMS

HSM non-exportability after import cannot erase **pre-import copies**. Examine provenance, backups, application memory, old secret stores, and everywhere the material ever resided.

## 11. Step 4 — Generate a New Key in a Trusted Boundary

The replacement key must have **fresh material**, and the right **key type, algorithm, key usage, and source trust**.

### New Key Preflight

1. **Key owner** confirms purpose, assets, and new cryptoperiod.
2. **Incident team** verifies whether the old key-generation system/RNG/KMS remains trustworthy.
3. Generate the key in a **fresh HSM/KMS or verified partition/identity**, if the old boundary is suspect.
4. Assign a **new key ID and material version**; never just swap an alias.
5. Configure **non-exportable/sensitive**, usage attributes, and proper IAM/grants.
6. Partition keys by **tenant/service/environment/purpose** if the compromise revealed an overly wide blast radius.
7. For signing, prepare **public key/certificate/JWKS** with trust metadata.
8. For DEK/KEK, prepare **wrapped DEKs, encryption context/AAD, and key version routing**.
9. Test **negative operations**, prevent self-escalation, and verify provider audits.
10. Verify **HA/backup/DR** so you do not deploy an unrecoverable new key.

**Never encrypt production data with a new key before readers/verifiers are ready.** `PRE_ACTIVATION` is a convenient logical state to validate all checks before cutover.

### Do Not Reuse the Same Raw Material

~~~text
key-v1 (material = X, suspected compromised)
alias key-v2 -> same material X       # NOT a rotation

key-v2 (material = Y, generated securely)
new key resource / material version   # Genuine rotation
~~~

The independence/strength of Y comes from its **generation source and key management**, not checking that a few bytes differ from X.

## 12. Step 5 — Safe Cutover: Reader-First, Single-Write

For data needing historical read/verification, normally ensure **readers/verifiers support both old and new key versions** before cutting writers/signers over to the new key.

~~~mermaid
sequenceDiagram
    participant IC as Incident team
    participant KMS as KMS/HSM
    participant App as App readers/writers
    participant Data as Storage
    participant Audit as Audit
    IC->>KMS: Create key v2, restricted policy, and test
    IC->>App: Readers/verifiers support v1/v2 via metadata
    IC->>App: Writers/signers use v2 only for new-use
    App->>KMS: Encrypt/Sign with v2 per permissions
    KMS-->>App: Ciphertext/signature or response
    App->>Data: Save output with key ID/version v2
    App-->>Audit: Key version + approval + result
    IC->>KMS: Block new-use on v1, isolate old grants
    IC->>Data: Plan legacy migration/verification
~~~

### Mandatory Rules

- **Reader-first:** every reader/verifier must understand v2 metadata and hold corresponding trust/keys.
- **Single-write:** post-cutover, new ciphertexts/signatures must use **v2**, never emitting new outputs from v1.
- **Writer fencing:** block un-upgraded instances/services/regions and stale jobs still using v1.
- **Versioned metadata:** ciphertexts, wrapped DEKs, JWT `kid`, certificates, or signature envelopes must bind **actual key ID/version**.
- **Controlled rollback:** if code rolls back, it must still read/verify v2 outputs; never re-enable new-use on suspected compromised v1 for convenience.

### When Service Must Be Halted

If no trusted new key exists yet or signing/decryption oracles cannot be blocked via permissions, **temporarily pausing the sensitive function** may be safer than continuing to emit abusable outputs. That decision belongs to the owner and incident commander per runbook, never an automatic fallback.

## 13. KEK Rotation: Rewrapping DEKs and Evaluating Re-Encryption

Suppose an application uses **envelope encryption**:

~~~text
ciphertext = AES-GCM(DEK-v1, plaintext, nonce, AAD)
wrappedDEK = Wrap(KEK-v1, DEK-v1)
~~~

If **only the KEK must change**, a plan might be:

~~~text
wrappedDEK_v2 = Rewrap(KEK-v1 -> KEK-v2, DEK-v1)
data ciphertext remains unchanged
DEK-v1 remains the original DEK
~~~

In many architectures, **rewrapping DEKs** avoids decrypting/re-encrypting all payload data. However, use **valid APIs**, proper wrapping mechanisms, and protect plaintext DEKs when the provider lacks internal re-encryption.

### When Rewrap May Suffice

- KEK reached scheduled rotation.
- DEK material is still assessed secret, with no evidence plaintext DEKs were extracted.
- Policy only requires changing the KEK's wrapping layer and trust boundary.

### When Rewrap Is **Insufficient**

- The raw **DEK was exposed**.
- An attacker called `Unwrap` to obtain the plaintext DEK and holds matching ciphertexts.
- The KEK leaked while the adversary likely possesses **wrapped DEKs**; assess whether DEKs were or can be unwrapped.
- The DEK generation source is suspected weak or exposed.
- New policy requires **different DEK material**, not just a new KEK.

### Checklist of What Changes

| Component | On Rewrap |
| --- | --- |
| DEK material | Usually **unchanged** |
| Data ciphertext/nonce/tag | Usually **unchanged** |
| Wrapped DEK blob | **Changes** |
| KEK ID/material version | **Changes** |
| Key inventory and grants | Must be updated |
| Backups holding old wrapped DEKs | Must be evaluated |
| Cached plaintext DEKs | **Do not vanish automatically** |
| KMS Unwrap audit | Shows provider calls only, not all local decrypts |

**Disabling KEK-v1 does not revoke raw DEKs** already returned to workloads. This is a critical limitation when responding to credential compromises.

## 14. DEK Rotation: Re-Encrypting Data When Raw DEK Is Suspected Exposed

When the **DEK directly protecting data** risks having been copied, rewrapping the old DEK misses the point. The system must **replace the DEK** and evaluate **re-encrypting** affected data.

### Single AES-GCM Record Procedure

1. Read ciphertext-v1 along with **nonce, tag, AAD profile, and DEK ID/version** in a consistent snapshot.
2. Verify migration permissions and `Unwrap/Decrypt` scope; forbid out-of-scope bulk operations.
3. Decrypt using DEK-v1 and **verify the authentication tag** before accepting plaintext.
4. Generate/obtain a **new DEK-v2** from a trusted source.
5. Generate a **fresh nonce per non-repeating-under-key design**, and fresh AAD binding tenant, record, and version.
6. AES-GCM Encrypt plaintext with DEK-v2, yielding ciphertext-v2 and tag-v2.
7. Wrap DEK-v2 under the policy-approved KEK or use the corresponding key handle.
8. **Atomically/conditionally commit** ciphertext, nonce, tag, AAD metadata, wrapped DEK, and key version.
9. Emit audit logs **free of plaintext/DEKs**.
10. Retire DEK-v1 only after dependencies and retention are handled.

### Two Especially Severe Bugs

**Bad GCM tag:** never skip verification or stream unauthenticated plaintext into the new record. Some streaming APIs emit plaintext before checking the trailing tag; stage/commit safely or use a standard chunked AEAD design.

**Concurrent updates:** a migration worker reads an old revision while a business request updates the record. If the worker overwrites without checking **revision/ETag/CAS**, updates are lost. Rotation must not corrupt business consistency.

### An Irreversible Boundary

**Re-encryption does not erase ciphertext-v1 or DEK-v1 already held by an attacker.** Investigate old backups, object versions, external shares, and plaintexts that may have been accessed.

## 15. When AES-GCM Nonces Were Misused, Rotation Is Not Just Changing Keys

An incident can occur even when the **raw DEK was never stolen**: the application **reused a nonce under the same AES-GCM key**.

### Why Is It Dangerous?

GCM requires **nonce uniqueness under a given key**. Repeated nonces can break **confidentiality and integrity** guarantees. Detecting a nonce bug is a valid trigger for an incident rotation.

### Response Steps

1. Stop writers using the **broken key/nonce strategy**.
2. Replace the key and fix **nonce allocation / RNG / counter management** before re-enabling.
3. Identify ciphertexts that shared duplicate nonces and potentially impacted data.
4. Assess whether **confidentiality/integrity of old ciphertexts** lost assurance.
5. Re-encrypt from a **trusted data source** where possible; never assume old ciphertexts remain authentically intact if security guarantees were broken.
6. Inspect multi-node, VM snapshot/restart, DR, and per-key usage limits.
7. Record audits, review findings, and handle historical data.

**Generating a new key and reusing a fixed nonce with that new key** only postpones the next incident; fix the root cause.

## 16. Rotating Private Signing Keys: JWTs, Certificates, and Historical Signatures

For a **signing key**, what must be protected is not just the private key material, but also **the authority to create valid signatures** and **verifier trust**.

### When the Private Key May Have Been Copied

- Generate a **new signing key pair** inside a trusted boundary.
- Block new-sign under the old key and related grants/credentials.
- Publish the new **public verification key/certificate/JWKS** via a trusted source.
- Identify outputs created during the suspected exposure window: JWTs, release artifacts, invoices, documents, certificates.
- Assess **issued tokens/signatures** and whether revocations/denylists, expiry reductions, trust policy updates, or recipient notifications are needed.
- Preserve metadata needed for **validating legitimate historical signatures**, per policy and time evidence.

### Signing Oracle: Unexported Key Still Abused

If an HSM holds a **non-exportable** private key yet an attacker holds IAM `Sign`, the adversary can still make the HSM sign forged artifacts. In that case:

- Private key bytes **may not have leaked**.
- Emitted signatures are **cryptographically valid** yet business-unauthorized.
- Block the **`Sign` API path**, bind **approved digests/manifests**, and investigate created signatures.
- Rotating the signing key can help restore trust, yet **it does not replace fixing business authorization**.

### JWT/JWKS

For JWTs signed by a suspected compromised key:

- Check **`kid`, issuer, audience, algorithm, expiry, token type**, and trust source.
- Update JWKS/public keys and verifiers per plan; **removing an old public key from trust** can reject valid unexpired tokens.
- If the attacker possesses the private signing key, they can mint tokens with **forged expirations/claims**; never just wait for normal tokens to expire without analysis.
- Session revocation, denylists, shorter TTLs, new-issuer keys, and downstream trust updates may be needed depending on design.

**Never trust a `kid` or JWKS URL specified by an untrusted token** without a trust policy.

### X.509/PKI

When a certificate's private key risks compromise:

- Per PKI/CA workflows, evaluate **certificate revocation (CRL/OCSP), reissuance, trust updates**, and dissemination.
- Evaluate **timestamps, signing times, LTV**, and historical signatures per requirements.
- For a **CA private key**, impact may span many issued certificates; activate a dedicated PKI runbook.
- Never assert **all past signatures are automatically invalid** or **all signatures remain trustworthy**. Conclusions depend on timestamp evidence, chain/policy, and compromise scope.

## 17. HMAC/Shared Secrets: Rotation Requires Coordinating Both Ends

With **HMAC**, both MAC generator and verifier normally share the secret. If a partner leaks the HMAC secret, you cannot simply change the server key and assume the client knows the new key.

### Plan

1. Identify the **partner/tenant and version** using the at-risk key.
2. Generate a **dedicated new HMAC key** for that partner.
3. Provision the new key over an **authenticated provisioning channel**; never send raw secrets via unapproved chat/email.
4. Prepare the **key version identifier** and cutover time.
5. Where required, use a very short **verification window** for the old key per risk assessment; never silently accept a suspected compromised key indefinitely.
6. Prevent **replay** with timestamps/nonces/message IDs per protocol and retention.
7. Reject new-use under the old key; verify both sides switched.
8. Revoke/destroy the old key when conditions allow and investigate potentially forged messages.

### A Complication

If the **same raw HMAC secret** is shared across multiple partners, **an incident at one partner can force rotating all of them**. Isolate secrets per partner from the start to bound blast radius.

### HMAC Does Not Replace Digital Signatures

An HMAC receiver knows the secret and can generate valid MACs. Thus HMAC has a different accountability model from **asymmetric digital signatures**; never expect HMAC to provide non-repudiation of signer identity in the same way.

## 18. Agreement Keys, TLS, and Forward Secrecy

### Static ECDH/X25519

If a long-term private agreement key is suspected compromised:

- Replace the key pair and distribute an **authenticated public key**.
- Verify peer trust and KDF/key schedule.
- Evaluate sessions/shared secrets derived from that private key.
- Block reuse of the old agreement key out of policy.

**Plain ECDH does not authenticate peers**, so rotation does not fix MITM flaws without fixing authentication in the protocol.

### TLS Server Authentication Private Key

A TLS certificate private key suspected of compromise requires **a new certificate/key pair, revocation/trust updates, server rollout**, and evaluating related session tickets/credentials per implementation.

**A TLS 1.3 handshake using proper ephemeral key agreement typically provides forward secrecy against later compromise of the authentication key alone**, within protocol assumptions and proper secret handling. Yet do not deduce that **all TLS sessions/tickets and historical data are safe**:

- Session secrets, ticket encryption keys, and 0-RTT carry separate risks.
- Host compromise can capture plaintext or traffic secrets directly.
- Other applications/protocols may not use ephemeral agreement properly.
- Old data may have been accessed directly rather than by breaking TLS.

### Ephemeral Key Compromise

If a temporary session key is exposed, handling typically includes **closing or renegotiating/establishing a fresh session per protocol** and assessing exposed traffic. Never reuse a private ephemeral key across sessions out of design just to cut costs.

## 19. KMS/HSM: Non-Exportable Reduces Risk but Does Not Replace IAM

A key in an HSM can be marked `non-exportable` and restricted to specific operations. That blocks certain raw-material leak paths, yet **does not ensure every sign/decrypt call is business-authorized**.

### Three Layers to Control

~~~mermaid
flowchart TD
    Request[Business request] --> Business[Business auth: purpose, tenant, content approval]
    Business -->|Allow| IAM[IAM/control plane: principal, grant, key state]
    IAM -->|Allow| HSM[KMS/HSM key operation]
    HSM --> Output[Ciphertext, signature, plaintext DEK per API]
    Business -->|Deny| Deny[Deny and audit]
    IAM -->|Deny| Deny
    HSM --> ProviderLog[Provider audit]
    Business --> AppLog[Application audit]
    IAM --> IAMLog[Policy audit]
    ProviderLog --> Join[Incident correlation]
    AppLog --> Join
    IAMLog --> Join
~~~

### Key Operations Become "Oracles" When IAM or Business Auth Fails

- **Signing oracle:** caller signs arbitrary digests with the protected private key.
- **Decrypt oracle:** caller submits out-of-scope ciphertexts to retrieve plaintext.
- **Unwrap oracle:** caller obtains plaintext DEKs for unauthorized wrapped keys.
- **Derivation oracle:** caller supplies another context to derive out-of-purpose subkeys.

**Not every service names APIs this way**, yet the same risk exists whenever operations have overly broad scope.

### Actions When IAM Credentials Are Suspected Exposed

1. Block calls from the old principal; revoke grants/role tokens and verify enforcement.
2. Audit which operations **returned raw DEKs, plaintexts, signatures, or derived keys**.
3. If key material is non-exportable and evidence shows only `Sign` abuse, classify impact as **unauthorized signatures** rather than claiming raw private key bytes definitely leaked.
4. If an API returned plaintext DEKs, evaluate those returned DEKs **even while the KEK remains non-exportable**.
5. Fix IAM conditions and business authorization; do not merely rotate keys while keeping broken credentials.
6. Replace material/key pairs when policy or risk assessment requires.

### `CKA_EXTRACTABLE` and Import Provenance

In PKCS#11, `CKA_EXTRACTABLE`, `CKA_SENSITIVE`, `CKA_SIGN`, `CKA_DECRYPT`, `CKA_WRAP`, etc. have token-specific meanings. Never infer a key "was never exposed" purely from current `CKA_EXTRACTABLE=false`; the key could have been **imported from an external source**.

## 20. Blind Spots: Plaintext DEKs, Caches, and Key Copies

In envelope encryption, a KMS may keep the KEK non-exportable while returning **temporary plaintext DEKs** so the application performs AES-GCM on the host.

~~~text
KMS:
    Unwrap(KEK, wrappedDEK) -> plaintext DEK to client, if API permits

Application:
    caches DEK in RAM
    AES-GCM Decrypts/Encrypts many records
    does not call KMS per record
~~~

### Why This Matters During Incident Response

- **Zero new `Decrypt`/`Unwrap` calls at KMS** does not prove **zero local decryptions**.
- **`Disable KEK`** does not erase plaintext DEKs sitting in RAM.
- An attacker compromising the host can read DEKs from **heap, crash dumps, telemetry, or temp files**.
- If a DEK is shared across a tenant/dataset, one leak impacts many ciphertexts.
- A multi-region system may hold cached DEKs across many nodes.

### Controls

- Cache TTL and scope matching the risk tier.
- Invalidation/restart/instance isolation upon suspected exposure.
- Never log raw DEKs, KEKs, private keys, HSM PINs, or plaintext.
- Restrict host/debug/backup privileges and process dump access.
- Use **per-object DEKs or purpose scoping** when blast-radius reduction is needed.
- Consider an **encryption gateway / HSM operation** if raw DEKs on hosts are unacceptable.

**Java `Arrays.fill` does not guarantee zeroizing every secret copy in heap/native memory**; zeroization must respect actual boundaries and providers.

## 21. Java 11+: Policy Gate When a Key Is Suspected Compromised

The following example simulates a **key lifecycle gate** inside a service. It shows:

- An `ACTIVE` key with no incident is permitted **new encrypt** for the valid principal/purpose.
- Upon transitioning to `SUSPECTED` or `CONFIRMED`, **new-use is blocked**.
- Legacy decryption may be granted only to an **incident recovery worker** under **separate, narrowly scoped approval**.
- `DESTROY` is never executed via normal key-usage APIs.
- Every decision produces **audit metadata free of raw keys**.

**This is policy logic only—it calls no KMS/HSM and cannot replace IAM/provider enforcement.** Suspected/confirmed states are an application governance model, not a universal key state across all KMSs.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class SuspectedKeyCompromiseGateDemo {

    enum KeyState {
        PRE_ACTIVATION, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum IncidentConfidence {
        NONE, SUSPECTED, CONFIRMED
    }

    enum Operation {
        NEW_ENCRYPT, NEW_SIGN, LEGACY_DECRYPT, DESTROY
    }

    enum Principal {
        BILLING_WRITER, SIGNING_GATEWAY,
        BILLING_READER, INCIDENT_RECOVERY
    }

    enum Purpose {
        BILLING_DATA, INVOICE_SIGNATURE
    }

    static final class KeyRecord {
        final String id;
        final String materialVersion;
        final Purpose purpose;
        final KeyState state;
        final IncidentConfidence incident;
        final long policyRevision;

        KeyRecord(String id, String materialVersion, Purpose purpose,
                  KeyState state, IncidentConfidence incident,
                  long policyRevision) {
            this.id = Objects.requireNonNull(id);
            this.materialVersion = Objects.requireNonNull(materialVersion);
            this.purpose = Objects.requireNonNull(purpose);
            this.state = Objects.requireNonNull(state);
            this.incident = Objects.requireNonNull(incident);
            this.policyRevision = policyRevision;
        }
    }

    static final class Request {
        final String requestId;
        final Principal principal;
        final Operation operation;
        final Purpose requestedPurpose;
        final boolean recoveryApprovalVerified;

        Request(String requestId, Principal principal,
                Operation operation, Purpose requestedPurpose,
                boolean recoveryApprovalVerified) {
            this.requestId = Objects.requireNonNull(requestId);
            this.principal = Objects.requireNonNull(principal);
            this.operation = Objects.requireNonNull(operation);
            this.requestedPurpose = Objects.requireNonNull(requestedPurpose);
            this.recoveryApprovalVerified = recoveryApprovalVerified;
        }
    }

    static boolean allow(KeyRecord key, Request request) {
        if (key.purpose != request.requestedPurpose
                || key.state == KeyState.DESTROYED
                || key.state == KeyState.PRE_ACTIVATION) {
            return false;
        }

        // Key destruction belongs to a dedicated workflow, not regular use API.
        if (request.operation == Operation.DESTROY) {
            return false;
        }

        // Incident: forbid generating new ciphertexts/signatures with old key.
        boolean incidentOpen = key.incident != IncidentConfidence.NONE;
        if (incidentOpen) {
            return request.operation == Operation.LEGACY_DECRYPT
                    && key.purpose == Purpose.BILLING_DATA
                    && request.principal == Principal.INCIDENT_RECOVERY
                    && request.recoveryApprovalVerified
                    && (key.state == KeyState.SUSPENDED
                        || key.state == KeyState.COMPROMISED);
            // Production requires scope, TTL, independent approval,
            // KMS enforcement, audit, and real isolation of recovery workers.
        }

        if (key.state != KeyState.ACTIVE) {
            return false;
        }

        return (request.operation == Operation.NEW_ENCRYPT
                   && key.purpose == Purpose.BILLING_DATA
                   && request.principal == Principal.BILLING_WRITER)
                || (request.operation == Operation.NEW_SIGN
                   && key.purpose == Purpose.INVOICE_SIGNATURE
                   && request.principal == Principal.SIGNING_GATEWAY)
                || (request.operation == Operation.LEGACY_DECRYPT
                   && key.purpose == Purpose.BILLING_DATA
                   && request.principal == Principal.BILLING_READER);
    }

    static void process(KeyRecord key, Request request, Clock clock) {
        boolean permitted = allow(key, request);

        // Print only metadata IDs and decision; NEVER print secrets/payloads.
        Instant time = clock.instant();
        System.out.printf(
                "time=%s req=%s key=%s version=%s incident=%s"
                + " state=%s op=%s actor=%s decision=%s policyRev=%d%n",
                time, request.requestId, key.id, key.materialVersion,
                key.incident, key.state, request.operation,
                request.principal, permitted ? "ALLOW" : "DENY",
                key.policyRevision);

        if (!permitted) {
            throw new SecurityException("Key use denied");
        }

        // Demo does not execute crypto ops: ALLOW != provider success.
    }

    public static void main(String[] args) {
        Clock clock = Clock.systemUTC();

        KeyRecord normal = new KeyRecord(
                "billing-dek-v1", "v1", Purpose.BILLING_DATA,
                KeyState.ACTIVE, IncidentConfidence.NONE, 18L);

        KeyRecord suspected = new KeyRecord(
                "billing-dek-v1", "v1", Purpose.BILLING_DATA,
                KeyState.SUSPENDED, IncidentConfidence.SUSPECTED, 19L);

        Request newEncrypt = new Request(
                "req-new-write", Principal.BILLING_WRITER,
                Operation.NEW_ENCRYPT, Purpose.BILLING_DATA, false);

        process(normal, newEncrypt, clock); // Allowed by demo policy.

        try {
            process(suspected, newEncrypt, clock);
            throw new AssertionError("Suspected key accepted for new use");
        } catch (SecurityException expected) {
            System.out.println("Suspected key new-use: blocked");
        }

        Request recovery = new Request(
                "req-incident-recovery", Principal.INCIDENT_RECOVERY,
                Operation.LEGACY_DECRYPT, Purpose.BILLING_DATA, true);
        process(suspected, recovery, clock);
        System.out.println("Recovery policy gate passed; provider not called");

        Request unapprovedRecovery = new Request(
                "req-without-approval", Principal.INCIDENT_RECOVERY,
                Operation.LEGACY_DECRYPT, Purpose.BILLING_DATA, false);
        try {
            process(suspected, unapprovedRecovery, clock);
            throw new AssertionError("Unapproved recovery accepted");
        } catch (SecurityException expected) {
            System.out.println("Unapproved recovery: blocked");
        }
    }
}
~~~

### Limitations Explained

1. `recoveryApprovalVerified=true` is a **demo assumption**. Production must never trust a client-sent boolean: verify **approval source, identity, scope, TTL, key ID/version, and ticket**.
2. If **KMS completely disabled the key**, a local `ALLOW` will not make `Decrypt` succeed; use a **recovery path actually supported and approved by the provider**.
3. In many confirmed incidents, legacy decrypt may be too risky. Real procedures may **block it completely** instead of allowing recovery; the demo simply models a monitored exception path.
4. The code does not implement **business authorization, tenant isolation, rate limiting, provider audits, or WORM logs**.
5. Policy allowance is only an **authorization decision**; emit separate `SUCCESS/FAILURE` execution events.
6. **Never use an in-JVM gate** to replace IAM/PKCS#11/HSM controls. If the app is compromised, an attacker can bypass the gate.
7. There is no logic to resume a key after suspicion is ruled out; that is a **separate approval workflow**, not automatic `incident=NONE`.
8. **Never use a compromised key to generate new outputs** and never destroy keys via ordinary usage APIs.

## 22. Java 11+: Demonstrating Re-Encryption When DEK-v1 Is Suspected Exposed

The second example illustrates the cryptographic essence of replacing a **DEK**. It uses:

- Two **distinct AES-256 DEKs** generated with `KeyGenerator`.
- AES-GCM with a **fresh 96-bit nonce** and 128-bit tag.
- **AAD** binding tenant, record ID, DEK version, and revision via length-prefixing.
- `Decrypt.doFinal()` verifying the tag before using plaintext as the re-encryption input.
- `AtomicReference.compareAndSet` simulating a revision-checked commit.
- A negative test changing the tenant to trigger tag verification failure.

**This example lacks a real KMS/HSM/wrapped DEK; keys live in the JVM solely for educational purposes.**

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class SuspectedDekReencryptDemo {

    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    static final class EncryptedRecord {
        final String tenant;
        final String id;
        final String dekVersion;
        final long revision;
        final byte[] nonce;
        final byte[] ciphertextAndTag;

        EncryptedRecord(String tenant, String id, String dekVersion,
                        long revision, byte[] nonce,
                        byte[] ciphertextAndTag) {
            this.tenant = tenant;
            this.id = id;
            this.dekVersion = dekVersion;
            this.revision = revision;
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }
    }

    static SecretKey freshAes256Key()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static void field(DataOutputStream out, String text)
            throws java.io.IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] aad(EncryptedRecord record)
            throws java.io.IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        field(out, "billing/aes-gcm-record/v1");
        field(out, record.tenant);
        field(out, record.id);
        field(out, record.dekVersion);
        out.writeLong(record.revision);
        out.flush();
        return bytes.toByteArray();
    }

    static EncryptedRecord encrypt(
            String tenant, String id, String version, long revision,
            byte[] plaintext, SecretKey dek) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        EncryptedRecord ctx = new EncryptedRecord(
                tenant, id, version, revision, nonce, new byte[0]);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(ctx));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(
                tenant, id, version, revision,
                nonce, ciphertextAndTag);
    }

    static byte[] decrypt(EncryptedRecord record, SecretKey dek)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, record.nonce));
        cipher.updateAAD(aad(record));
        return cipher.doFinal(record.ciphertextAndTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey dekV1 = freshAes256Key();
        SecretKey dekV2 = freshAes256Key();
        byte[] original = "training-invoice-data"
                .getBytes(StandardCharsets.UTF_8);

        try {
            EncryptedRecord old = encrypt(
                    "tenant-a", "invoice-42", "dek-v1",
                    7L, original, dekV1);

            AtomicReference<EncryptedRecord> slot =
                    new AtomicReference<>(old);
            EncryptedRecord snapshot = slot.get();

            // Incident condition handled in policy/IAM outside demo:
            // DEK-v1 must not be used to create new ciphertexts.
            byte[] recovered = decrypt(snapshot, dekV1);
            EncryptedRecord next;
            try {
                next = encrypt(
                        snapshot.tenant, snapshot.id, "dek-v2",
                        snapshot.revision + 1, recovered, dekV2);
            } finally {
                Arrays.fill(recovered, (byte) 0);
            }

            // Simulated CAS: do not overwrite if record changed during migration.
            if (!slot.compareAndSet(snapshot, next)) {
                throw new IllegalStateException(
                        "Concurrent modification; reread before retry");
            }

            byte[] checked = decrypt(slot.get(), dekV2);
            try {
                System.out.println("Content preserved: "
                        + MessageDigest.isEqual(original, checked));
                System.out.println("New key version: "
                        + slot.get().dekVersion);
            } finally {
                Arrays.fill(checked, (byte) 0);
            }

            // Changing tenant in AAD must cause GCM authentication to fail.
            EncryptedRecord tampered = new EncryptedRecord(
                    "tenant-b", next.id, next.dekVersion,
                    next.revision, next.nonce, next.ciphertextAndTag);

            try {
                decrypt(tampered, dekV2);
                throw new AssertionError("Wrong tenant AAD accepted");
            } catch (AEADBadTagException expected) {
                System.out.println("Wrong tenant AAD: rejected");
            }
        } finally {
            Arrays.fill(original, (byte) 0);
        }

        // Never print DEK, plaintext, HSM PIN, secrets, or ciphertexts.
        // Production needs KMS/HSM, wrapped DEKs, transactions,
        // approvals, incident audit, backup/DR, and IAM.
    }
}
~~~

### Expected Output

~~~text
Content preserved: true
New key version: dek-v2
Wrong tenant AAD: rejected
~~~

### What the Example Does Not Prove

- In a real incident, raw DEK-v1 may not remain accessible where expected; migration may require controlled **break-glass recovery**.
- `AtomicReference` protects only **one object inside one JVM**, not multi-instance DB CAS/transactions.
- Both secrets were generated inside the same JVM, proving nothing about HSM protection of key material.
- **Random 96-bit nonces** do not guarantee zero collisions at massive scale; an appropriate nonce/usage-limit strategy is needed.
- The demo omits **wrapped DEKs, KEK versions, data scope, tenant authorization, backups, or incident notifications**.
- `Arrays.fill` is **best effort**, not guaranteed zeroization of every copy in native/JVM memory.
- Re-encryption does not erase old ciphertexts/DEKs already copied by an attacker.
- For old ciphertexts that lost integrity assurances, verify the data source per runbook rather than assuming all decrypted plaintexts are trustworthy.

## 23. Backups, Archives, HA, and DR After Incident Rotation

One of the worst mistakes is **destroying an old key before knowing all dependent data**.

### Where to Search

- Wrapped DEKs in databases/object stores.
- Ciphertext-v1 in **database snapshots, point-in-time recovery, and cold archives**.
- Previous object versions and cross-region replications.
- HSM/KMS protected backups, key replicas, and recovery media.
- Plaintext DEKs/keys in application memory, caches, or dumps.
- Legitimate exports to partners, escrow, or legal holds.
- Certificates/public keys and **signature history**.
- Event/incident evidence with separate retention rules.

### HA Is Not Backup

An HSM/KMS cluster provides **availability**, yet policy bugs or accidental deletions can replicate across members. Run controlled **restore drills** validating both key material/attributes and usage permissions—not just that nodes are online.

### Two Conflicting Needs to Resolve

- **Security:** wants to disable the suspected compromised key as soon as possible.
- **Recovery:** historical backups remain encrypted under that key and carry mandatory retention.

You may need to keep **legacy decrypt-only inside an isolated boundary** solely with incident approval, monitoring, and an expiration deadline until migrated/cleared. Yet if a raw key is confirmed compromised, maintaining any usage path requires a **dedicated risk assessment**; there is no rule forcing legacy decrypt to stay enabled.

### Never Claim "Zeroized Everywhere" from One API Call

`Disable`, `ScheduleDeletion`, alias removal, and `DestroyKey` have distinct semantics per provider. Require **evidence of actual key state**, replicas, backups, and retention; never assume deleting from KMS erases copies outside KMS.

## 24. Multi-Region, Caches, and Rollback During an Incident

An emergency rotation can fail when verified only in the **primary region**.

### Common Races

1. Region A switches new writes to key-v2 while region B still uses key-v1 due to config caching.
2. Readers in region C do not yet know key-v2 and fail to open new ciphertexts.
3. Migration workers read an old revision and overwrite data a user just updated.
4. Alias points to v2, yet an old job **already cached a v1 handle/material**.
5. KMS disables key-v1, yet services hold cached plaintext DEK-v1.
6. Replication lag restores an old object version after cutover.
7. A code rollback accidentally resumes signing/encrypting with v1.

### Controls

- Reader/verifier readiness across regions.
- **Writer fencing** and server-side versioned authorization.
- Key-version metadata attached to every ciphertext/signature.
- **CAS/ETags/transactions** when migration mutates records.
- Telemetry counting **v1 new-use** after cutover.
- Blocking automatic fallback to suspected compromised keys.
- Cache TTL/invalidation, session revocation, and restarting/isolating suspect workloads.
- Replication/DR drills before declaring completion.

**Application rollback is not rollback of compromise status.** Once the system has written data with v2, rollback must still **read v2**, never re-authorizing v1 new-use outside an evaluated procedure.

## 25. Auditing: Separate Evidence, Decision, and Execution

An incident-driven rotation needs a **reconstructible timeline**: who detected it, who decided, what the provider did, and how far data migration progressed.

### Illustrative Event Schema

~~~yaml
schemaVersion: "1"
incidentId: "INC-2030-042"
eventType: "KEY_INCIDENT_ROTATION_CUTOVER"
eventId: "evt-2030-1010"
occurredAtUtc: "2030-05-12T10:10:00Z"
actor: "security-incident-controller"
key:
  oldKeyId: "billing-kek-v3"
  oldMaterialVersion: "v3"
  newKeyId: "billing-kek-v4"
  newMaterialVersion: "v4"
  purpose: "DEK_KEY_WRAPPING"
incident:
  suspectedMode: "CREDENTIAL_AND_UNWRAP_API_MISUSE"
  confidence: "SUSPECTED"
  earliestPossibleExposureUtc: "UNKNOWN"
decision:
  oldKeyNewUse: "BLOCK"
  legacyDecryptPolicy: "INCIDENT_APPROVAL_ONLY"
  approvalRef: "incident-approval-52"
  keyPolicyRevision: "policy-r31"
execution:
  writerCutoverConfirmed: true
  kmsChangeEventRef: "provider-event-id"
  dataMigrationStatus: "IN_PROGRESS"
audit:
  correlationId: "corr-incident-042"
  containsRawKeyMaterial: false
~~~

**This is an example schema**, not a standard KMS/HSM log format. `writerCutoverConfirmed` must come from **actual operation/data version evidence**, not merely a deployment success notification.

### Key Events

| Source | Event | Meaning |
| --- | --- | --- |
| IAM | Credential disabled, grants revoked, policy changed | Access containment |
| KMS/HSM | `Sign`, `Decrypt`, `Unwrap`, key disable/rotate | Actual provider activity where logging is enabled |
| Application | Business approval, data access, output key version | Data/signature semantics |
| Migration worker | Batch commit, conflicts, errors, quarantine | Real progress |
| DB/object store | Row revision/ETag, object version | Prevent data loss |
| PKI/JWKS | Certificate published/revoked, trust updated | Trust cutover |
| Backup/DR | Restore drill, dependency scan | Recoverability |
| Security operations | Incident decision, approval, exception, close | Accountability and postmortem |

### Do Not Log Raw Secrets

**Never put DEKs, KEKs, private keys, masters, HSM PINs, access tokens, plaintexts, sensitive signed payloads, or memory dumps into audit events.** Use key ID/version, event ID, principal, operation, scope, result, policy revision, and correlation ID.

### Logs Are Not Complete Proof of Coverage

- HSMs may **not log every `C_Sign`** depending on configuration.
- KMS typically cannot see **local AES-GCM Decrypts** using a cached DEK.
- Application logs can be forged or disabled if a process is compromised.
- Distributed clocks have **clock skew / ingest lag**.

Protect logs with independent permissions and integrity/WORM where needed, correlate **application/control-plane/provider** events, and monitor the log collector itself.

## 26. Case Study A — Billing KMS Credential Suspected Exposed

### Context

`billing-platform` encrypts invoices with per-record **AES-GCM DEKs**, wrapped by a KEK in a managed KMS. Credentials for `billing-reader-prod` surfaced in an out-of-policy environment.

The system detected `Unwrap` calls with no corresponding business request. **There is no evidence the raw KEK left the KMS.**

### Hypothetical Timeline

| UTC Time | Observation | Action |
| --- | --- | --- |
| 09:30 | Security receives credential exposure signal | Open incident and preserve logs |
| 09:33 | IAM/KMS shows anomalous `Unwrap` calls | Revoke affected credentials/grants |
| 09:38 | Inspect provider event IDs and key/resource scope | Triage which DEKs may have been returned |
| 09:45 | Create clean identity and KEK-v4 per policy | Prepare readers and tests |
| 10:10 | Writers wrap new DEKs with KEK-v4 | Block v3 new-use and audit cutover |
| 10:30 | Rewrap migration starts | Reconcile wrapped DEKs and dependencies |
| Thereafter | Evaluate which DEKs may have leaked plaintext | Decide record re-encryption scope |

Timestamps are illustrative only, **not a standard SLA**.

### Two Investigation Branches

**Branch 1 — No evidence plaintext DEKs were returned, though certainty is incomplete**

- Credential isolation is top priority.
- May rotate KEK and **rewrap** per policy.
- Keep monitoring apps/caches and verify log coverage.
- Apply extra safeguards per risk tier.

**Branch 2 — Some `Unwrap` calls succeeded and returned plaintext DEKs**

- Identify affected **wrapped DEKs/key IDs and ciphertexts**.
- Merely rewrapping the KEK is insufficient for **potentially exposed DEKs**.
- Generate new DEKs, **re-encrypt** affected data, and assess old copies/backups.
- Combine with data-access audits, since the attacker can decrypt offline once holding the DEK.

### Lesson

**A credential compromise does not prove the raw KEK leaked**, yet it can expose **plaintext DEKs** or data via authorized APIs. Proper rotation hinges on **what outputs could have left the boundary**, not only which key resource was invoked.

## 27. Case Study B — HSM Signing Key Used to Sign Unauthorized Releases

### Context

Private key `release-signing-v5` was generated in an HSM as **non-exportable**. The CI pipeline suffered compromise of a service account holding `Sign` permission. Attackers called the API directly and generated signatures on manifests never approved by the release owner.

### Crucial Distinctions

- The private signing key **may never have left the HSM**.
- Signatures emitted by the HSM remain **cryptographically valid**.
- The system lacks sufficient evidence that those outputs are business-authorized.
- If artifacts were published, consumers will trust the signatures under the old trust policy.

### Response Procedure

1. Revoke the service credential, grants, and block direct `Sign` paths.
2. Preserve HSM audits, CI logs, manifest/digest references, and release approvals.
3. Enumerate outputs signed outside the workflow; identify whether any artifact shipped.
4. Generate signing key v6 in a clean boundary and review key usage.
5. Restrict the signing service to **exact digest/manifest approvals** with least-privilege IAM.
6. Distribute verifier trust/public key v6; handle public trust v5 and unauthorized signed artifacts.
7. Do not destroy forensic evidence/material needed for investigation before a retention plan exists.
8. Monitor for any new `Sign` under key-v5 and direct API bypasses.

### Lesson

**Rotating the private key establishes fresh trust**, yet if the service keeps letting callers `Sign` arbitrary inputs, **v6 can be abused the same way**. Fix both authorization and the release workflow.

## 28. Case Study C — Shared HMAC Key Exposed at One Partner

### Context

Three partners share one HMAC key to send webhooks to the enterprise API. One partner reports committing the secret to a public repository.

### Why Is the Blast Radius Wide?

- The same secret can forge valid MACs for **all three partners**, if the API fails to bind identity/context properly.
- Previously accepted messages may include forgeries, replays, or altered payloads.
- Unilaterally rotating the shared secret breaks webhooks for unmigrated partners.

### Remediation Design

1. Revoke/block the old key at the gateway where risk permits; use an approved temporary policy if service continuity is mandatory.
2. Generate **distinct per-partner HMAC keys** with separate versioning and trust distribution.
3. Add **partner identity binding, timestamp/nonce/message ID, and anti-replay**.
4. Deliver new keys through authenticated provisioning.
5. Cut off old-key new-use; monitor failed verifications and replay abuse.
6. Investigate historical forged webhooks and notification obligations.
7. Update key inventory so one raw secret never spans multiple trust domains again.

**Lesson:** Sharing a key across multiple parties widens the blast radius; compromise rotation is the opportunity to fix **key granularity and purpose separation**, not just swap bytes.

## 29. When Suspicion Is Ruled Out, Can the Old Key Be Resumed?

There is no universal answer. **Concluding no compromise occurred** requires evidence: log coverage, identity investigation, timeline, HSM/key provenance, operation outputs, and formal risk acceptance.

### Decision Rules

- **If merely a misconfiguration with zero signs of raw-key leak:** resuming the key may be considered via an approved workflow.
- **If raw-key exposure cannot be ruled out:** prefer fresh material, especially for high-risk assets.
- **If cutover already occurred and outputs were created under the new key:** avoid re-enabling old-key new-use just for rollback convenience.
- **If the old key shows signs of unauthorized signature creation:** evaluate trust and outputs even if unexported.
- **If the HSM reported tamper/entropy failure:** follow vendor documentation and assurance procedures; never resume merely after a reboot.
- **If a key is marked `COMPROMISED` with confirmed material leak:** never treat fixing IAM as restoring secrecy.

### Record Three Independent Decisions

1. **Incident status:** suspected / confirmed / ruled out.
2. **Key lifecycle state:** suspended / deactivated / compromised / destroyed.
3. **Operation authorization:** new-use, legacy decrypt, historical verify, and recovery exceptions.

Closing an incident **does not automatically** re-authorize the old key to create new outputs.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Waiting for confirmed raw-key leak before blocking credentials | Attacker keeps using key APIs | Isolate permissions per risk tier upon first indicators |
| Treating API misuse as guaranteed raw-key leak | Misclassification causing unnecessary outages | Determine exact outputs and boundary |
| Assuming HSM non-exportable prevents misuse | Signing/decrypt oracles still work | IAM + business authorization |
| Rotating the key without revoking stolen credentials | Key v2 gets abused next | Contain identities and self-escalation paths |
| Repointing alias from v1 to v2 with unchanged material | No real rotation | Generate fresh material and check provenance |
| Generating new key from suspected flawed RNG/seed | Repeats root cause of compromise | Fix entropy source first |
| Rewrapping an exposed DEK with a new KEK | Raw DEK still decrypts data | Replace DEK and re-encrypt per scope |
| Thinking re-encryption erases data attacker already copied | Cannot revoke stolen copies | Assess old ciphertexts, backups, and notifications |
| Deleting KEK-v1 before migration finishes | Loses ability to unwrap old data | Dependency inventory and DR drills |
| Disabling KEK thinking cached DEKs vanished | Local decryption can still happen | Cache invalidation and host isolation |
| Reusing AES-GCM nonces after migration | Can break GCM security | Fresh nonces / non-repeating strategy |
| Ignoring GCM tag to "rescue" data | Accepts unauthenticated plaintext | Quarantine and integrity incident handling |
| Not binding record revision during re-encryption | Loses concurrent user updates | CAS/transactions |
| Rolling writers back to suspected compromised key | Keeps emitting risky ciphertexts/signatures | Fencing and incident-approved decisions |
| Updating only one region | Other regions stay on v1 | Multi-region readiness/monitoring |
| Dropping JWKS old key ignoring active token TTLs | Unintentionally rejects valid tokens | Trust transition and incident policy |
| Keeping old signing trust when key truly leaked | Attacker keeps forging accepted tokens/signatures | Trust revocation/updates as required |
| Treating all historical signatures as automatically invalid | Wrong evidence/trust analysis | Timestamps, certificate status, policy |
| Treating certificate renewal as key-pair rotation | Old private key remains in use | Generate a new key pair when required |
| Rotating HMAC on server side only | Partners out of sync | Provisioning and versioned cutover |
| Continuing HKDF from a compromised master | New subkeys remain derivable | Replace master and descendants |
| Forgetting backups/object versions/DR | Old-key dependencies persist | Inventory/restore drills |
| Deleting before preserving evidence | Loses investigation timeline | Forensics and immutable audits |
| Writing raw DEKs/private keys into incident logs | Causes secondary key compromise | Audit metadata/refs only |
| Claiming 0 KMS calls equals 0 data access | Misses cached DEKs | Application data-access auditing |
| Logging `ALLOW` as Sign/Decrypt success | Confuses decision with execution | Separate provider result events |
| Testing only with mocks, never real IAM | Bypass paths remain hidden | Negative integration tests |
| Failing to audit indirect `CreateGrant` rights | Self-escalation | Separation of duties + policy boundaries |
| Destroying old key at 99% migration rate | Remaining 1% of data can be lost | Verify 100% dependencies within scope |
| Assuming every suspicion demands immediate destruction | Loses data or forensic evidence | Risk-based containment and recovery planning |

## 31. Production Checklist for Rotation on Suspected Compromise

### A. Detection, Triage, and Containment

1. **Incident ID:** Are event, owner, incident commander, detection time, and earliest plausible exposure recorded?
2. **Key inventory:** Are key ID/material version, purpose, origin, parent-child links, tenant/environment, and dependencies known?
3. **Suspicion type:** Raw material, API misuse, credential, IAM, RNG, HSM tamper, or trust compromise?
4. **Evidence:** Are KMS/HSM, IAM, application, CI/CD, and backup logs safely preserved?
5. **Containment:** Were suspect credentials/grants/role trusts and API call paths blocked?
6. **Key state:** Are `SUSPENDED`, provider `Disabled`, `COMPROMISED`, and `DESTROYED` properly distinguished?
7. **Business scope:** Which users, tenants, records, signatures, and partners are affected?
8. **No self-escalation:** Can admins or workloads modify policies or grant themselves Decrypt/Sign?
9. **Cache/secrets:** Were raw DEKs checked in apps/caches/host dumps, protected backups, and secret stores?
10. **Availability:** If disabling the KEK breaks readers, is an approved recovery path defined?

### B. Preparation and Cutover

11. **Trusted generation:** Was the new key generated via trusted CSPRNG/DRBG/KMS/HSM with distinct material?
12. **RNG/root issue:** If generation source/master was suspect, was the root cause fixed before creating the new key?
13. **Key usage:** Do DEKs/KEKs/HMAC/signing/agreement keys have dedicated purposes without misuse?
14. **IAM/SoD:** Do key owner, custodian, approver, and workloads have least privilege and separate audits?
15. **Pre-activation:** Was key v2 tested for algorithm, attributes, grants, backup/DR, and negative cases?
16. **Reader-first:** Were readers/verifiers/partners ready for the new key version before writer/signing cutover?
17. **Single-write:** Do new data/signatures use only key v2 post-cutover?
18. **No fail-open:** Do KMS failures avoid falling back to suspected compromised or test keys?
19. **Multi-region:** Are writer fencing, cache invalidation, region checks, and old-key-use monitoring active?
20. **Metadata:** Do ciphertexts/signatures/JWTs carry exact key IDs/material versions and AAD/trust references?

### C. Historical Data and Trust

21. **KEK:** Is rotate/rewrap distinguished from replacing DEKs?
22. **DEK:** If raw DEKs may be exposed, was data re-encryption assessed rather than rewrap alone?
23. **GCM:** Are nonces non-repeating per key, tags verified, and AAD context-bound?
24. **Concurrent writes:** Does migration use CAS/ETags/transactions to avoid overwriting fresh data?
25. **Large data:** Is plaintext withheld until authenticated decryption finishes?
26. **Signing:** Were signing oracles blocked and unauthorized digests/artifacts/tokens audited?
27. **PKI/JWKS:** Were public trust, certificate revocation, verifier caches, and token expiry handled?
28. **HMAC:** Did partners receive the new key, with anti-replay and an appropriate legacy window?
29. **Agreement/TLS:** Were static private keys, ephemeral sessions, and key schedules evaluated separately?
30. **KDF master:** Were descendants located and replaced if the root risked exposure?
31. **Backup/DR:** Were v1/v2 restores tested and archives, replicas, and legal holds reconciled?
32. **Old key:** Destroyed only once dependencies, retention, incident, and approvals are complete?

### D. Verification and Incident Closure

33. **IAM negative tests:** Confirm old principals can no longer invoke unauthorized `Decrypt`, `Unwrap`, `Sign`, `CreateGrant`?
34. **Key negative tests:** Confirm key v1 emits no new outputs and v2 is restricted to intended purpose/scope?
35. **Data tests:** Did round-trip, AEAD tag, tenant AAD, corrupt ciphertext, and canary migration tests pass?
36. **Reconciliation:** Do app, KMS/HSM, DB, PKI, key inventory, and backups agree on key versions?
37. **Audit completeness:** Are decisions separate from executions, linked to provider refs, and free of raw secrets?
38. **Monitoring:** Alerts for old-key use, grant escalation, signing bursts, unwrap anomalies, and missing logs?
39. **Residual risk:** Documented that old ciphertexts/secrets already copied by an adversary cannot be recalled?
40. **Postmortem:** Root-cause remediation, owner, deadline, and review of cryptoperiods/key granularity?
41. **Closure decision:** Incident closed on evidence; never auto-resume an old key just because alerts cleared?
42. **Rehearsals:** Runbook tested with test keys, backups, and regions in an appropriate environment?

## 32. Summary

**Rotation on suspected compromise** is not renaming an alias or clicking Rotate in a KMS console. It is a **full key-lifecycle incident response workflow**: identify assets and causes, **isolate suspected-abused permissions**, preserve evidence, generate **fresh material from a trusted source**, switch new-use to the new key, and remediate **ciphertexts, wrapped DEKs, signatures, trust, partner secrets, backups, and historical data** before revoking or destroying the old key.

Always distinguish **suspected raw-key exposure** from **authorized API misuse**. Non-exportable HSM keys block raw-material export paths, yet do not prevent signing/decryption oracles when IAM or business policies fail. In **envelope encryption**, **KEK rotation/rewrap** can keep DEKs and ciphertexts unchanged; if **raw DEKs leaked**, assess **replacing DEKs and re-encrypting data**. For **signing keys**, update public trust/JWKS/certificates and audit signed outputs; for **HMAC**, coordinate shared-secret holders; for **KDF masters**, remediate the entire descendant tree. A new key **never erases data copied earlier**.

Real assurance is established through **IAM/KMS/HSM enforcement, versioned cutover, three-layer auditing, negative tests, backup/DR readiness, and verified destruction conditions**. **Never keep using a suspected key for new outputs out of rollback convenience, never destroy an old key while unresolved dependencies remain, and never close an incident simply because a dashboard reports "rotation completed."**
