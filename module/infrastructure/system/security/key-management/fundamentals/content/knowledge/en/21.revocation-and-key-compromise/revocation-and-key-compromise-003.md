# Emergency Revocation (Urgent Revocation of Cryptographic Key Permissions and Usage Capabilities)

## 1. What is emergency revocation?

**Emergency revocation** is the procedure for **urgently invalidating untrusted access permissions, credentials, or key-usage capabilities**, typically triggered upon detecting **key exposure, account takeover, KMS/HSM abuse, signature forgery, loss of a device containing secrets, or anomalous activity**.

Unlike scheduled rotation, the primary goal of emergency revocation is **containment**: immediately stopping further harm. Replacing key material, re-encrypting data, updating trust, and destroying keys may follow, yet they **are not the same operation**.

For example, a workload identity is compromised and holds permission to call KMS Decrypt on a payment service's KEK. The security team may need to **revoke sessions, revoke KMS grants, and block the principal** immediately. However, deleting the KEK right away could render millions of encrypted DEKs unwrappable, impacting data and backups. You must **block the attacker without destroying legitimate recovery paths**.

Within the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Revocation and compromise** chapter, connecting knowledge of **symmetric/asymmetric keys, digital signatures, KMS/HSM, envelope encryption, IAM, cryptoperiods, auditing, and the full key lifecycle**.

**Principle:** Emergency revocation is a **multi-layered process** that must clearly specify **which permissions are revoked, for whom, for which material or operation, as of what time, and verified by what evidence**.

## 2. Four goals of an emergency revocation

| Goal | Question to answer | Example actions |
|---|---|---|
| **Containment** | How do we stop the attacker from continuing to use permissions/keys? | Revoke sessions, deny grants, disable key use, lock down compromised workloads |
| **Preserve evidence** | Can we investigate who used the key, when, and on which data? | Preserve KMS/IAM/audit events, time correlation, snapshots per procedure |
| **Safe replacement** | How do we issue new material/trust without re-exposing it? | Rotate HMAC/DEK/KEK/signing keys; change credentials, roll out consumers |
| **Recover & validate** | Does the system operate securely and still read valid data? | End-to-end deny tests, decrypt/verify tests, DR restores, audit review |

### 2.1. Emergency revocation does not equal DestroyKey

**Disable/revoke** typically invalidates permissions or operations within the control domain. **Destroy** removes key material and can be irreversible. During an incident, **DisableKey or denying KMS access can block new operations**, whereas **DestroyKey at the wrong time can cause permanent data loss**.

In particular, when an attacker already holds a **plaintext key copy** outside KMS, calling DisableKey in KMS **cannot erase that copy**.

### 2.2. Timely revocation without blind action

Emergency workflows may include **break-glass** permissions and pre-defined streamlined approvals. However, maintain **traceability, accurate scope, and safeguards against irreversible changes**. Never use an emergency as an excuse to paste raw KEKs into chat or turn off auditing.

## 3. Distinguishing revoke, disable, rotate, retire, and destroy

| Concept | Meaning | Changes key bytes? | Danger if misunderstood |
|---|---|---|---|
| **Revoke user/session/token** | Blocks an identity or credential from further use | Replaces/revokes credential, not necessarily data key | Token caches or old sessions may persist |
| **Revoke KMS grant/IAM** | Blocks a principal from calling APIs on a key | No | Principal may use another role/grant path |
| **Disable key** | KMS/HSM rejects new operations per provider semantics | No | Plaintext DEK caches and exported copies remain usable |
| **Rotate KEK** | Replaces the key protecting DEKs | Yes for KEK | Old DEKs may remain unchanged |
| **Rewrap DEK** | Re-wraps existing DEK under a different KEK | No for DEK | Does not remediate an exposed plaintext DEK |
| **Rotate DEK** | Creates a new data key | Yes | Ciphertext/nonce/tag must update to actually change the key |
| **Re-encrypt** | Encrypts plaintext again with a new DEK | Yes for key/ciphertext | Migration/data consistency risks |
| **Revoke signing trust** | Verifiers stop accepting a key/certificate per policy | Not automatically | Verifier caches may still accept forged signatures |
| **Retire key** | Halts some key usages, may retain historical Decrypt/Verify | Not necessarily | Confused with destruction |
| **Destroy key** | Destroys material in managed domain after inventory | Material gone at provider | Cannot recover dependent data; does not erase attacker copies |

### 3.1. Three questions to keep separate

1. **Which entry path was compromised?** Credentials, workload IAM, KMS policy, secret manager, device, private key file.
2. **Which material could be exposed?** Plaintext DEK, KEK, HMAC secret, private signing key, recovery share, or only keyRef.
3. **Which capabilities does the attacker retain after revocation?** API access, offline decryption, off-HSM signing, MAC forgery, reading downloaded backups.

A compromised account **does not automatically mean every KEK was exported**. Conversely, if a plaintext private key was stolen, merely changing an IdP password **does not eliminate** off-system signing capability.

## 4. When should emergency revocation be triggered?

Typical triggers:

- KMS/HSM audits reveal **anomalous Decrypt, Sign, Unwrap, CreateGrant, or key policy changes**.
- A **plaintext DEK/KEK/HMAC secret/private signing key** appears in a repository, log, ticket, email, or external storage.
- Exposure of **cloud credentials, service account tokens, CI secrets, or signing credentials** able to invoke crypto APIs.
- Loss of a device containing private keys, SSH identities, recovery shares, or potentially unprotected credentials.
- Key-administration account suspected hijacked or insider misuse.
- Certificate/issuer/trust anchor compromised or signing key suspected forged.
- Detection of **AES-GCM nonce reuse**, key usage beyond cryptoperiod, or loss of control over key origin/material.
- HSM/custodian quorum compromised or key material imported/exported outside policy.
- Valid **revocation request from owner/CA/partner** with supporting evidence.
- A partner in a collaboration is no longer authorized to hold a key or know a shared secret.

### 4.1. Do not equate a trigger with confirmed theft

A detector alerting “anomalous KMS Decrypt” is an **indicator requiring investigation**, not proof the raw KEK leaked. Conversely, a secret committed to a public repo can be treated as **potentially compromised** even without evidence of who read it.

### 4.2. Urgency depends on scope

A shared HMAC key covering all webhooks has a different impact than a DEK for a single document. **Key scope, sensitivity, consumer count, distribution method, trust exposure, investigability, and business impact** determine priority.

## 5. Threat model: who still holds permissions or key copies?

~~~mermaid
flowchart TD
    A["Incident signal"] --> B{"What could be exposed?"}
    B -->|IAM/session/token| I["Revoke identity + grants + sessions"]
    B -->|Raw DEK| D["Stop DEK Encrypt + replace/re-encrypt assessment"]
    B -->|Raw KEK| K["Stop new Wrap + KEK rotation + assess DEKs"]
    B -->|Signing private key| S["Stop Sign + new key pair + verifier trust update"]
    B -->|HMAC/PSK| H["New secret + consumer rollout + reject old"]
    B -->|Recovery shares| R["Secure quorum + re-share/reconstitute"]
    B -->|Unknown| U["Contain broad access, preserve evidence, scope investigation"]
    I --> V["Verify controls + impact + recovery"]
    D --> V
    K --> V
    S --> V
    H --> V
    R --> V
    U --> V
~~~

| What does the attacker have? | Capability remaining after KMS/IAM revoke | What to consider |
|---|---|---|
| Only active access token | Token/session may remain valid in caches | Revoke credential, verify propagation |
| Role able to self-grant CreateGrant | Can recreate Decrypt permissions | Check effective permissions and deny privilege escalation |
| Plaintext DEK | Decrypt captured ciphertexts **offline** | Replace DEK, re-encrypt, assess exposed data |
| Plaintext KEK | Can unwrap captured encrypted DEKs | New KEK, assess DEK exposure and re-encryption |
| Private signing key | Can create valid signatures outside HSM | Revoke verifier trust, rotate key pair |
| Shared HMAC/PSK | Can forge MACs/requests | Replace secret, reject old key per policy |
| Only key ID and ciphertext | Does not automatically hold Decrypt access | Protect context/IAM/metadata; assess sensitive data |
| Database backup + IAM credentials | Can access both ciphertexts and KMS | Contain both storage and key permissions |

### 5.1. Non-exportable does not mean non-abusable

A **non-exportable** KEK or private signing key inside HSM/KMS lowers raw-bytes theft risk, yet an attacker holding **Decrypt/Sign** rights can still use KMS as an **oracle**. Revoke permissions and assess which operations ran.

### 5.2. Logs do not mean every action is observable

If auditing was disabled, deleted, or recorded only selected APIs, seeing “no ExportKey” **does not prove material was not exposed**. Reports must explicitly note **coverage** and **remaining uncertainty**.

## 6. Overall workflow: Detect → Contain → Assess → Replace → Verify

~~~mermaid
sequenceDiagram
    participant D as Detector/SOC
    participant C as Incident commander
    participant I as IAM/IdP
    participant K as KMS/HSM
    participant A as App/Key owner
    participant V as Verification/Audit
    D->>C: Alert + evidence refs
    C->>I: Revoke sessions/credentials/roles per scope
    I-->>C: Effective access readback
    C->>K: Deny grants/operations or disable per runbook
    K-->>C: Provider observed key state + audit
    C->>A: Inventory impacted keys/data/consumers
    A-->>C: Exposure assessment + recovery dependencies
    C->>A: Approve replacement/cutover plan
    A->>K: Create new material / rewrap per key type
    A->>V: Verify consumer deny/allow, decrypt, trust, backup
    V-->>C: Evidence + residual risk
~~~

### 6.1. Containment does not wait for all forensic conclusions

If a compromised credential is actively calling KMS, **stop further harm** via an approved path. The investigative team can continue scoping material and affected data after blocking access.

### 6.2. Replace material only within the identified scope

An emergency action should not blindly re-encrypt every dataset if the scope is a single tenant, one DEK, or one shared token. However, if **key scope is overly broad** or inventory is missing, the risk scope may be wider than initially observed.

### 6.3. Readback is mandatory

An API returning success only confirms the request under provider semantics. You must verify **effective IAM, KMS observed state, token/session TTLs, application caches, active workers, and verifiers**.

## 7. Command roles and Separation of Duties

| Role | Responsibility in emergency revocation | Should not do by default |
|---|---|---|
| **Incident commander** | Decides severity, priorities, scope, notifications | Fetch raw KEK for debugging |
| **Security analyst** | Investigates alerts, audits, affected principals | Alter/delete evidence |
| **IAM/IdP executor** | Revokes credentials, sessions, roles, and grants | Destroy all data keys |
| **Key owner/custodian** | Decides material scope, lifecycle, recovery | Bypass approval for irreversible actions |
| **KMS/HSM operator** | Disables/rotates/wraps per policy and audit | Decrypt business data outside authority |
| **Application/data owner** | Halts producers, checks consumers and data impact | Bypass AEAD verification |
| **DR/backup owner** | Verifies dependencies and restores | Create ad-hoc plaintext KEK backups |
| **Independent approver/auditor** | Approves exceptions and safeguards evidence | Unilaterally grant self-access and delete logs |

### 7.1. Break-glass must be prepared before an incident

Break-glass is a **controlled emergency path**: dedicated identities, appropriate approval or dual control, TTL/JIT privileges, auditing, and periodic testing. Never use a shared master password passed via chat to “unlock.”

### 7.2. Never let a suspected party self-approve

If a key owner/administrator may themselves be compromised, the emergency workflow must allow an **independent authorized party** to review and execute revocation while preserving evidence chain of custody.

### 7.3. Protecting availability

Before disabling a system-wide KEK, assess impact on decrypt services, business continuity, payment flows, backups, and retention rules. You may choose to **revoke a principal or lock a specific grant** before choosing a full DisableKey, depending on containment capability.

## 8. First actions in priority order

This is a **reference sequence**, not a fixed SLA. Organizations must set time targets based on severity, data, and operational requirements.

1. **Validate signal:** incident type, time window, affected identity/keyRef, evidence source.
2. **Control access:** revoke compromised sessions/credentials, temporarily deny IAM/grants, isolate workloads or endpoints.
3. **Close re-grant paths:** check AssumeRole, CreateGrant, ChangeKeyPolicy, PassRole, and CI/CD deployments.
4. **Stop further misuse:** disable Sign/Encrypt or key-specific operations per runbook as needed while weighing impact.
5. **Preserve evidence:** save audit/KMS/IdP logs, correlation IDs, and key policy revisions in an independent domain.
6. **Scope exposure:** which material could be exposed, which ciphertexts/data relate, which consumers cache keys.
7. **Select replacement:** credentials, HMAC, DEK, KEK, signing key, certificate, or recovery shares.
8. **Roll out safely:** generate fresh material from a trusted source, assign proper permissions and key references, update consumers.
9. **Verify:** negative access tests, end-to-end crypto operations, trust propagation, backup restore.
10. **Close or monitor:** document actions taken, exceptions, residual exposure, owners, and post-incident corrections.

### 8.1. Freeze new use, while possibly retaining historical use

For example, an **old DEK** must not continue new Encrypt after compromise, yet old decrypts may still be needed for an authorized migration. Restrict **principals and operations** during transition rather than leaving KMS Decrypt open broadly.

### 8.2. What must you never do?

- Paste raw KEK/DEK into chat, tickets, or audits for multiple people to “inspect.”
- Bypass TLS/mTLS or certificate validation when deploying key replacements.
- Disable auditing or delete events to reduce noise.
- Manually edit ciphertexts/nonces/tags instead of properly re-encrypting.
- Automatically call DeleteKey immediately on an unscoped alert.
- Create a hardcoded “fallback master key” for KMS outages.
- Return unverified plaintext without AEAD verification to recover quickly.

## 9. Emergency revocation of IAM, sessions, and KMS grants

**Identity compromise** is a more frequent cause than raw KEK export. Close **all effective paths**, not just DisableUser in the IdP.

### 9.1. Permission layers to check

| Layer | Examples | What to verify |
|---|---|---|
| **Human identity** | SSO/MFA, VPN, cloud console | Are sessions and refresh tokens still usable? |
| **Workload identity** | Pod role, service account, instance profile | Can tokens/credentials be re-issued? |
| **Assumable roles** | Role chaining, PassRole, federation | Can the attacker pivot back via another role? |
| **KMS permissions** | Decrypt, Encrypt, GenerateDataKey, Sign, CreateGrant | Are there grants or key policies outside main IAM? |
| **Key administration** | ScheduleDeletion, ChangeKeyPolicy | Are there self-escalation or key-destruction rights? |
| **Secret manager** | GetSecretValue, update grants | Were other plaintext secrets read or copied? |
| **App business layer** | Tenant/object authorization | Is there a decryption oracle even with a valid IAM role? |
| **Audit/config** | Cloud logging, CI/CD, event sinks | Can evidence be deleted or permissions redeployed? |

### 9.2. Disabling an identity is insufficient while cached tokens persist

Some sessions have TTLs, offline validity, or require refreshes across multiple components. Check provider revocation mechanisms, **effective policy propagation**, and runtime status. Never claim “instant revocation everywhere” if the system lacks that guarantee.

### 9.3. Scoped negative testing

Use **test environments, canary principals, or approved harmless operations** to confirm the compromised principal can no longer Decrypt/Sign/AssumeRole. Never test arbitrarily against production keys or sensitive data.

### 9.4. Credential replacement may be needed even without rotating DEKs/KEKs

If a cloud access key or OAuth token leaks, **revoke/rotate that credential**. Then investigate whether the credential was used to call KMS or export plaintext DEKs; base data-key rotation decisions on **evidence and risk**, not solely on the existence of an exposed IAM key.

## 10. KMS/HSM key state: Disable is not Destroy

Depending on the provider, keys have states like **Enabled, Disabled, PendingDeletion, Deleted/Destroyed**, but **names, API capabilities, and propagation behavior** vary. Do not apply a single state model to all KMS/HSMs.

### 10.1. How does DisableKey/deny grants take effect?

- Can block certain **new KMS cryptographic operations** on that key per provider policy.
- Does not erase **plaintext DEKs already issued or cached** in applications.
- Does not erase **exported KEK copies** if export was ever permitted.
- Can cause many consumers' Decrypt/Unwrap calls to fail if the same KEK is widely shared.
- Can affect **backup recovery capability** while disabled.
- Must be audited with timestamp and actor.

### 10.2. When might DisableKey be too broad?

If only one service role was compromised yet a KEK is shared across multiple tenants, DisableKey could cut off Unwrap for every tenant. One containment option is **denying the compromised principal/grants, locking down the workload, halting credential issuance**, and then evaluating whether full DisableKey is needed.

**Do not treat this as a mandatory priority rule:** if key material itself is exposed or policy requires it, apply stronger containment driven by the incident.

### 10.3. ScheduleDeletion is not an emergency off-switch

Scheduling key deletion does not necessarily mean immediate material destruction and can create availability risks. Each provider has its own **waiting period, cancelability, and semantics**. Emergency workflows must distinguish **disable/deny operations** from **verified destruction**.

### 10.4. HSM emergency operations

With HSMs, there may be **key attributes, activation state, usage flags, operator roles, quorum, or tamper responses**. Changing flags/permissions can block operations inside the HSM, yet **does not erase already-exported private keys** or previously issued Sign/Decrypt outputs.

## 11. Emergency revocation when a DEK is exposed

A **DEK (Data Encryption Key)** directly encrypts data; in envelope encryption, it is typically wrapped by a KEK and stored as an **encrypted DEK** alongside the ciphertext.

If a plaintext DEK leaks, an attacker can decrypt **ciphertexts captured under that DEK** without accessing KMS again. Therefore, **merely revoking a KMS principal or rewrapping the DEK under a new KEK is insufficient** to protect affected ciphertexts.

### 11.1. Actions to evaluate

1. **Scope actual DEK material**, not just key aliases or record IDs.
2. Identify objects/tenants/archives/backups encrypted under that material.
3. Block producers from continuing **new Encrypt** with the at-risk DEK.
4. Create a fresh DEK via CSPRNG/KMS with proper key usage and scope.
5. Move producers to the new DEK; avoid causing **AES-GCM nonce reuse** during replay or state recovery.
6. Evaluate **re-encrypting** data needing protection, via Decrypt/Verify of old ciphertexts followed by re-encryption under a fresh DEK/nonce.
7. Update encrypted DEKs, nonces, tags, keyRefs, and format versions consistently.
8. Audit copies of data/DEKs in endpoints, caches, logs, object versions, and backups.
9. Report **data potentially exposed prior to migration**, as re-encryption cannot revoke knowledge the attacker already obtained.
10. Retire/revoke old material per policy; do not Destroy before valid recoverable data has been handled.

### 11.2. Envelope before and after example

~~~text
Before incident:
  ciphertext = AES-GCM(DEK-A, nonce-A, plaintext, aad)
  encryptedDek = Wrap(KEK-1, DEK-A)

After DEK-A may have leaked:
  DEK-B = GenerateFreshDataKey()
  plaintext = VerifyAndDecrypt(DEK-A, ciphertext, nonce-A, aad)
  newCiphertext = AES-GCM(DEK-B, freshNonce-B, plaintext, aadNew)
  newEncryptedDek = Wrap(KEK-2, DEK-B)
~~~

This is a conceptual flow, not runnable code; production requires **transactions/CAS, idempotency, authz, memory handling, integrity checks, quotas, and a recovery plan**.

### 11.3. Never edit nonces in the database to “fix” ciphertext

The nonce is an input to the encryption that produced the ciphertext/tag. Modifying nonce bytes without proper re-encryption typically breaks tag validation. Nor can you fix **prior AES-GCM nonce reuse** by changing the KEK.

## 12. Emergency revocation when a KEK is exposed

A **KEK (Key Encryption Key)** usually protects multiple DEKs. A plaintext copy of a KEK lets an attacker **unwrap captured encrypted DEKs**, even after their KMS account is locked.

### 12.1. Triage table

| Situation | Risk | Response |
|---|---|---|
| KEK non-exportable, only IAM role compromised | Attacker may have called KMS APIs, raw KEK uncertain | Revoke permissions, audit API usage; assess data exposure |
| KEK capable of plaintext export | Attacker could unwrap offline | Create new KEK, assess captured encrypted DEKs |
| KEK raw bytes confirmed exposed | All associated wrapped DEKs may be at risk | Containment, KEK replacement, DEK triage, and re-encrypt as needed |
| KEK shared across multiple tenants | Large blast radius | Identify all dependent encrypted DEKs, clients, and backups |
| KEK only disabled in KMS | New operations may be blocked | External KEK copies, if any, are not erased |

### 12.2. KEK rotation and DEK rewrap

If the KEK has not leaked and there is no evidence related DEKs were unwrapped without authorization, a **rewrap** workflow can place DEKs under a new KEK to reduce dependence on the old KEK.

However, when the plaintext KEK may have been taken alongside encrypted DEK blobs, **rewrapping today does not change the attacker's ability to have opened old DEKs earlier**. Evaluate **DEK rotation/re-encryption** according to risk.

### 12.3. Never Destroy a KEK before inventorying dependencies

~~~mermaid
flowchart TD
    K["KEK-v1 suspected compromise"] --> A["Encrypted DEKs for tenant A"]
    K --> B["Encrypted DEKs for tenant B"]
    K --> C["Archive/backup versions"]
    K --> D["DR replicas and offline consumers"]
    A --> E["Inventory + rewrap/re-encrypt plan"]
    B --> E
    C --> E
    D --> E
    E --> V["Readback + restore/decrypt verification"]
    V --> R["Retire/revoke/destroy per policy"]
~~~

**Disabling** a KEK may be a necessary containment step, but **Destroy** should only be considered after dependency graphs, retention, legal holds, and recovery paths have been reviewed.

### 12.4. KEK rotation does not reset a DEK's nonce state

If DEK-A is rewrapped from KEK-v1 to KEK-v2, **DEK material does not change**. With AES-GCM, any writer still using DEK-A must continue guaranteeing **nonce uniqueness under DEK-A**, never resetting counters due to a keyRef change.

## 13. Emergency revocation of private signing keys and signing capability

When a **private signing key** leaks, an attacker can forge valid signatures **outside the signing system**, even after HSM/KMS reports Disabled. Blocking KMS Sign stops only the **in-KMS usage path**, not external raw key copies.

### 13.1. Separate actions that must be coordinated

- **Stop signing:** block principals/workloads issuing new signatures under the suspected material.
- **Generate replacement:** create a new key pair from a trusted source in HSM/KMS if appropriate.
- **Update trust:** distribute the new public verification key/certificate/JWKS and policy to verifiers.
- **Revoke old trust:** cause verifiers to reject unauthorized signatures under the old key per incident policy.
- **Handle existing signatures:** distinguish valid historical signatures, temporal evidence, active tokens, and potentially forged signatures.
- **Audit affected content:** identify exposure window, issued signatures, approvals, and suspect records.

### 13.2. Non-exportable HSM yet Sign API abused

If the private key is non-exportable, the attacker may lack raw material yet have submitted **arbitrary data for the HSM to sign** due to missing business approval. Revoke Sign privileges, investigate **signed message digests/documents**, and secure the approval workflow. **Never assume business forgery can be ignored merely because key material remained safe.**

### 13.3. JWT/JWS and JWKS caches

For a JWT signing issuer:

1. Create a new signing key pair and new key identifier per issuer policy.
2. Cut over the signer to the new material.
3. Distribute the new public key via a **trusted JWKS endpoint**, never relying on a self-asserted URL inside a token.
4. Check **cache lifetimes, token TTLs, and trust propagation** across verifiers.
5. If the old key is compromised, evaluate **rejecting the old kid/tokens**, active sessions, and potential attacker forgeries.
6. Ensure verifiers validate issuer, audience, algorithm allowlist, expiry, and domain policy.

**Changing `kid` without changing private key bytes is not a real rotation.** **Removing the JWKS entry** also does not guarantee all verifiers have evicted the cached old key.

### 13.4. Historical signatures and temporal evidence

Revoking trust today does not mean every signature from years ago is forged. Establish rules distinguishing **proven signing time, certificate status at that time, timestamps, archive validation, and legal policy**. Do not delete public key/certificate history arbitrarily if valid historical signatures still need verification.

## 14. Emergency revocation of HMAC, PSK, and shared secrets

**HMAC keys/PSKs** typically exist at **multiple endpoints**. If one party holding the secret is compromised, MAC generation/forgery cannot be revoked merely by disabling one account.

### 14.1. Playbook

1. Scope **all producers, verifiers, and consumers** knowing the old key.
2. Block the compromised endpoint/credential.
3. Generate a **new shared secret version** using an appropriate randomness source.
4. Provision to legitimate parties via an authenticated channel or secret manager—never via email/chat/logs.
5. Switch producers to the new version; verify verifiers are ready.
6. **Stop accepting the old key** per incident severity and policy; do not maintain dual-verify indefinitely.
7. Review webhook/API requests with anomalous MACs and check replay/nonce/sequence protections.
8. Audit old-key usage, key ID/version, consumer cutover, and residual risk.

### 14.2. Compatibility windows require approval

In planned rotation, verifiers may temporarily support two versions for a bounded period. **In a confirmed compromise**, continuing to accept the old secret allows the attacker to keep forging MACs. Never automatically enable a long compatibility window just because one legacy consumer has not upgraded.

### 14.3. HMAC rotation does not cure replay by itself

A valid MAC can still be replayed if the protocol lacks **timestamps, sequences, operation IDs, or challenge state**. Replacements must bind version/purpose, resist replay, and prevent attackers from injecting old messages after cutover.

## 15. Emergency revocation of certificates and PKI trust

Certificate revocation belongs to the **public-key identity authentication** domain. It differs from deleting or rotating a data-encryption KEK.

### 15.1. Components to distinguish

| Component | Where is it revoked? | Limitations |
|---|---|---|
| **End-entity TLS certificate** | CA/PKI policy, CRL/OCSP/trust configuration per ecosystem | Clients may skip checks or cache status |
| **Certificate private key** | New key pair generated; block usage path at HSM/endpoint | Attacker copies may persist |
| **Intermediate/Root CA** | Trust stores, PKI incident process | Very large blast radius; requires wide coordination |
| **mTLS client identity** | CA policy, workload registry, and server authorization | Existing sessions may stay active |
| **JWT issuer signing certificate/key** | JWKS/issuer trust and token policy | JWKS cache/token lifetime must be addressed |

### 15.2. Established TLS connections may persist

Revoking a client certificate does not necessarily terminate **all previously established connections**. Evaluate session termination, credential propagation, reverse proxies, service meshes, and caches per design.

### 15.3. Never trust revocation status just because a request was sent

CRL/OCSP/CA responses can exhibit **publication lag, TTL/caching**, or clients not configured for mandatory revocation checks in some environments. Testing must verify that **verifiers actually reject the revoked identity**, not merely that the CA returned success.

### 15.4. Trust-anchor compromise requires a dedicated plan

If a CA or public-key distribution channel is compromised, replacing one end-entity certificate may be insufficient. Plan for **trust-store rollouts, signer identity revalidation, client compatibility, and incident coordination**. This can be a major emergency aimed at preventing multi-system spoofing.

## 16. Emergency revocation for nonce or AEAD usage errors

Not every compromise starts with raw key theft. For instance, **AES-GCM nonce reuse** under the same DEK can undermine confidentiality and integrity even while the key remains secret.

### 16.1. Responding to nonce reuse

- Block **new Encrypt** under the affected DEK.
- Confirm the **DEK material + nonce** pair was actually repeated across distinct Encrypt operations.
- Distinguish duplicate event logging from two independent encryptions.
- Identify potentially affected data/ciphertexts/backups.
- Create a **fresh DEK** and migrate producers.
- Assess **re-encrypting** old ciphertexts and potential data disclosure/forgery.
- Fix counter allocators, retries, multi-writer/snapshot restores, and test failover.

**Rewrapping the DEK under another KEK or editing the nonce in metadata does not fix reuse that already happened.**

### 16.2. AEAD tag failure does not by itself prove nonce reuse

Tag failures may stem from wrong key, nonce, AAD, ciphertext, format, or deliberate tampering. Conversely, **GCM ciphertext pairs suffering nonce reuse can still verify their own tags successfully**. Investigation must rely on key/nonce usage evidence, not Decrypt failure counts alone.

### 16.3. Never skip authentication to recover

Never allow Decrypt to return unauthenticated plaintext or drop AAD simply because KMS/key metadata changed during an incident. Recovery procedures must preserve data **integrity/authenticity**.

## 17. Application caches, open sessions, and asynchronous revocation

A major source of misunderstanding: **the provider reports the key Disabled**, yet applications keep using **previously retrieved plaintext DEKs** or active KMS sessions/credentials.

### 17.1. Copies that may exist

- Plaintext DEKs in JVM heap, native crypto buffers, and data-key caches.
- HMACs/PSKs in memory across multiple verifiers.
- Signing keys on disk, HSM sessions, or signing agents.
- API tokens/JWTs in browsers and worker queues.
- Secret manager response caches, sidecars, service-mesh proxies.
- Snapshots, heap dumps, error logs, and temporary files.
- Offline devices/batch jobs that have not received the revocation event.

### 17.2. Cache invalidation is part of emergency revocation

If policy requires halting Decrypt immediately, not only must the KMS grant be revoked, you must also **invalidate local DEK caches and restrict workloads holding plaintext DEKs**. You may need to **terminate/restart** processes, replace session credentials, or isolate instances.

However, a **restart** does not erase persistent caches or attacker-copied secrets, and **Arrays.fill** on a Java byte array is only best-effort for arrays controlled by your code.

### 17.3. A revocation event may arrive late

In multi-region/queued systems:

- An offline consumer can keep using an old key upon reconnecting if epoch checks are missing.
- IAM policy changes can take time to propagate.
- JWT verifiers may cache JWKS.
- Secret manager clients may retain old plaintext copies.
- Backup restores may boot containers with **old configuration or credentials**.

Define **key epochs/material versions/permission revisions** and enforce **fail closed on old material** where policy requires.

### 17.4. Revocation does not eliminate offline capability

If an attacker already downloaded a raw DEK/KEK/private key earlier, no cache-invalidation event deletes copies outside your control. This is why **material rotation and data/trust remediation** may be needed even after successfully revoking permissions.

## 18. Backup, DR, and conditions for retiring old keys

A system holding only ciphertexts/encrypted DEKs with no remaining key material to unwrap them can suffer **permanent data loss**. Emergency revocation must balance confidentiality with availability and retention.

### 18.1. Dependency graph

~~~text
KEK-v1
  |
  +-- Encrypted DEKs of Orders dataset
  |      +-- Ciphertext + nonce/tag/AAD
  |      +-- Archived object versions
  |
  +-- Encrypted DEKs of Billing dataset
  |
  +-- Snapshots / backups / replicas
  |
  +-- DR sites / offline recovery procedures
~~~

If KEK-v1 is compromised and slated for destruction, identify **every dependent DEK** and ensure they are rewrapped/re-encrypted as appropriate.

### 18.2. Recovery tests must actually Decrypt

Meaningful DR test steps:

1. Restore format metadata, encrypted DEKs, and ciphertexts.
2. Verify trusted tenant/object bindings, AAD, nonce, tag.
3. Use the exact KMS/HSM key reference/material version and an approved recovery principal.
4. Unwrap and **Decrypt/Verify** sample data.
5. Verify applications use the right version/cryptoperiod without reverting to old keys.
6. Verify audits are recorded and no out-of-policy plaintext KEK/DEK copies are created.

### 18.3. Retire, disable, and destroy require separate criteria

- **Retire:** stop using the key to generate new ciphertexts/signatures.
- **Disable:** provider blocks operations according to state.
- **Destroy:** key material destroyed via provider mechanism with confirmation.
- **Crypto-shredding:** aimed at rendering ciphertexts undecryptable once no valid key material/recovery path remains.

**Deleting a key reference from a database is not proof of crypto-shredding.** And if an attacker holds a raw key copy, Destroy at KMS cannot erase their copy.

## 19. Evidence, auditing, and post-incident review

Emergency revocation is a security change capable of disrupting systems if **who, what, when, and why** are not clearly logged.

### 19.1. Illustrative audit event

~~~json
{
  "incidentId": "sec-ir-2026-118",
  "actionId": "revocation-004",
  "action": "REVOKE_KMS_GRANT",
  "principalRef": "workload-orders-prod",
  "keyRef": "kms/prod/orders-kek",
  "grantRef": "grant-219",
  "reasonCode": "SUSPECTED_CREDENTIAL_COMPROMISE",
  "requestedBy": "incident-commander-role",
  "approvedBy": "security-approver-role",
  "providerResult": "SUCCESS",
  "effectiveStateVerified": true,
  "observedAt": "2026-11-28T03:00:00Z"
}
~~~

This is an **illustrative schema**, not a standard payload of any single provider. Real deployments must include evidence references and state-readback timestamps. **Never log raw DEKs/KEKs, private keys, HMAC secrets, bearer tokens, or sensitive plaintext.**

### 19.2. Which questions must be answerable?

1. Which identity/credential was suspected exposed, and in which domains was it revoked?
2. Are any AssumeRole/CreateGrant/ChangeKeyPolicy paths still open?
3. Which key material was involved, and what are its origin/exportability?
4. Which data/ciphertexts/DEKs/signatures are at risk?
5. Who approved DisableKey, rotation, re-encryption, or trust changes?
6. Which KMS operations occurred in the time window and what is the audit coverage?
7. Are any consumers/regions/caches still using the old key?
8. Which historical data/backups still require old material?
9. Which tests prove the revoked principal no longer holds permitted access?
10. Which residual risks/data exposures cannot yet be ruled out?

### 19.3. Logs must be protected independently

If a compromised KeyAdmin can **alter policies, grant themselves access, and delete audits**, an investigation may lose all evidence. Enforce separation of duties, retention, append-only/immutable audit controls per system capability, and appropriate access restrictions.

### 19.4. Criteria for closing the incident

Closure is not just “revoke API returned success.” Check:

- Containment proven effective.
- Replacement material/trust cutover completed.
- Old-key acceptance/usage blocked at all required points.
- Consumer paths and offline workers addressed.
- Data integrity and DR restoration verified.
- Complete evidence, or logging coverage gaps explicitly stated.
- Risk owner accepts remaining exceptions.

## 20. State workflow and idempotency in emergency revocation

Alerts may be re-delivered multiple times by SIEMs, queues, or webhooks. If every alert delivery creates a new KEK or calls ScheduleDeletion, the system can trigger severe availability outages. Manage **incidentId, actionId, state transitions, evidence, and reconciliation**.

~~~mermaid
stateDiagram-v2
    [*] --> TRIAGED: Alert received
    TRIAGED --> CONTAINING: Initial scope verified
    CONTAINING --> CONTAINED: Effective deny/readback
    CONTAINED --> SCOPING: Inventory/evidence
    SCOPING --> REPLACEMENT_APPROVED: New material/trust needed
    SCOPING --> MONITORING: Access-only incident
    REPLACEMENT_APPROVED --> CUTTING_OVER: Generate and roll out material
    CUTTING_OVER --> VERIFIED: End-to-end tests and DR
    VERIFIED --> MONITORING: Old use blocked
    MONITORING --> CLOSED: Risk owner accepts residual risk
    CLOSED --> [*]
~~~

### 20.1. Workflow guards

1. Every action must carry **incident ID + action ID + provider resource ID + desired state**.
2. Before acting, read **key material/reference, resource policy, current state**.
3. Retries must be **idempotent** per actual API semantics; on timeout, **readback** rather than guessing success or failure.
4. Never let a duplicate event rotate/revoke the wrong resource because an alias shifted versions.
5. Never let a raw alert automatically invoke **DestroyKey, delete a trust anchor, or re-encrypt organization-wide data**.
6. Log **request, approval, provider outcome, and effective verification** with timestamps and actors.
7. Provide a mechanism to **stop/pause** the workflow before irreversible actions.

### 20.2. Rollback of a compromised key is abnormal

If an old HMAC/private signing key is confirmed exposed, reverting to the old material merely to restore service can **reopen forgery capability**. Fixing consumer configs/IAM for the **valid new material** is usually preferable to re-enabling the old key. Exceptions require explicit scope, time limits, and approval.

## 21. Java 17: emergency revocation planning model

The Java snippet below only **suggests action categories to evaluate**. It does not invoke KMS SDKs, revoke real credentials, generate material, or execute DeleteKey. Production requires an **executor with least-privilege IAM, independent approval, key inventory, and provider readback**.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class EmergencyRevocationPlanner {
    public enum Asset {
        CLOUD_CREDENTIAL,
        DEK,
        KEK,
        PRIVATE_SIGNING_KEY,
        SHARED_HMAC_OR_PSK,
        NON_EXPORTABLE_HSM_KEY,
        RECOVERY_SHARE
    }

    public enum Exposure {
        ACCESS_MISUSE_SUSPECTED,
        MATERIAL_POSSIBLY_EXPOSED,
        MATERIAL_CONFIRMED_EXPOSED
    }

    public enum Review {
        REVOKE_SESSIONS_AND_TOKENS,
        REVOKE_IAM_ROLES_AND_KMS_GRANTS,
        CHECK_EFFECTIVE_PERMISSIONS,
        PRESERVE_EVIDENCE_AND_AUDIT,
        INVENTORY_DEPENDENCIES,
        CHECK_CACHED_KEY_MATERIAL,
        VERIFY_REVOKED_ACCESS,
        ROTATE_COMPROMISED_CREDENTIAL,
        ASSESS_NEW_DEK_AND_REENCRYPT,
        ASSESS_NEW_KEK_AND_REWRAP,
        ASSESS_AFFECTED_DEKS,
        ASSESS_SIGNING_KEY_AND_VERIFIER_TRUST,
        ASSESS_NEW_SHARED_SECRET,
        ASSESS_RECOVERY_SHARE_CHANGE,
        VERIFY_CONSUMER_CUTOVER,
        VERIFY_BACKUP_RESTORE,
        REQUIRE_INDEPENDENT_APPROVAL
    }

    public record Incident(
        String incidentId,
        Asset asset,
        Exposure exposure
    ) {}

    public record Plan(
        String incidentId,
        Set<Review> actions,
        boolean securityApprovalRequired
    ) {}

    public static Plan plan(Incident incident) {
        Objects.requireNonNull(incident);
        Objects.requireNonNull(incident.incidentId());
        Objects.requireNonNull(incident.asset());
        Objects.requireNonNull(incident.exposure());
        if (incident.incidentId().isBlank()) {
            throw new IllegalArgumentException("Missing incident ID");
        }

        EnumSet<Review> a = EnumSet.of(
            Review.REVOKE_SESSIONS_AND_TOKENS,
            Review.REVOKE_IAM_ROLES_AND_KMS_GRANTS,
            Review.CHECK_EFFECTIVE_PERMISSIONS,
            Review.PRESERVE_EVIDENCE_AND_AUDIT,
            Review.INVENTORY_DEPENDENCIES,
            Review.CHECK_CACHED_KEY_MATERIAL,
            Review.VERIFY_REVOKED_ACCESS,
            Review.VERIFY_CONSUMER_CUTOVER
        );

        boolean materialRisk =
            incident.exposure() != Exposure.ACCESS_MISUSE_SUSPECTED;

        switch (incident.asset()) {
            case CLOUD_CREDENTIAL ->
                a.add(Review.ROTATE_COMPROMISED_CREDENTIAL);

            case DEK -> {
                if (materialRisk) {
                    a.add(Review.ASSESS_NEW_DEK_AND_REENCRYPT);
                    a.add(Review.VERIFY_BACKUP_RESTORE);
                }
            }
            case KEK -> {
                if (materialRisk) {
                    a.add(Review.ASSESS_NEW_KEK_AND_REWRAP);
                    a.add(Review.ASSESS_AFFECTED_DEKS);
                    a.add(Review.VERIFY_BACKUP_RESTORE);
                }
            }
            case PRIVATE_SIGNING_KEY -> {
                if (materialRisk) {
                    a.add(Review.ASSESS_SIGNING_KEY_AND_VERIFIER_TRUST);
                }
            }
            case SHARED_HMAC_OR_PSK -> {
                if (materialRisk) {
                    a.add(Review.ASSESS_NEW_SHARED_SECRET);
                }
            }
            case NON_EXPORTABLE_HSM_KEY -> {
                // Do not conclude raw material leaked merely because
                // a principal held permission to call Sign/Decrypt.
                a.add(Review.CHECK_EFFECTIVE_PERMISSIONS);
            }
            case RECOVERY_SHARE -> {
                if (materialRisk) {
                    a.add(Review.ASSESS_RECOVERY_SHARE_CHANGE);
                    a.add(Review.VERIFY_BACKUP_RESTORE);
                }
            }
        }

        if (materialRisk) {
            a.add(Review.REQUIRE_INDEPENDENT_APPROVAL);
        }

        return new Plan(
            incident.incidentId(),
            Set.copyOf(a),
            materialRisk
        );
    }

    public static void main(String[] args) {
        Incident incident = new Incident(
            "sec-ir-118",
            Asset.DEK,
            Exposure.MATERIAL_POSSIBLY_EXPOSED
        );
        Plan p = plan(incident);
        System.out.println(p.incidentId());
        System.out.println(p.actions());
        // Never print plaintext DEKs, KEKs, or bearer tokens.
    }
}
~~~

### 21.1. Examples illustrating decision boundaries

- **CLOUD_CREDENTIAL:** must consider credential rotation/revocation; investigate KMS usage before concluding DEKs/KEKs need replacement.
- **DEK exposed:** requires DEK replacement/re-encryption review and data exposure assessment.
- **KEK exposed:** requires KEK replacement/rewrap review and assessing DEKs an attacker may have unwrapped.
- **PRIVATE_SIGNING_KEY exposed:** requires trust/JWKS/certificate updates, not just DisableSign.
- **HMAC secret exposed:** requires switching secret versions and stopping verifier acceptance of the old key.
- **HSM non-exportable:** do not automatically assume material leaked, yet investigate Sign/Decrypt misuse.
- **RECOVERY_SHARE exposed:** requires quorum/custody review, potential share reconstitution, or secret rotation.

### 21.2. What the code does not yet implement

This code does not connect to IdP/IAM/KMS/HSM, authenticate principals, analyze multiple key assets simultaneously, safeguard exposed data, implement provider-specific state machines, or enforce timing.

A production executor requires:

1. **Identity and approval from an independent trust boundary**, never trusting caller-supplied fields.
2. **Key inventory and dependency graph** with owners/versions.
3. Least-privilege operations preventing self-escalation.
4. **Immutable auditing, idempotency, retries, error handling, and readback**.
5. Checking **rollback, DR, archived ciphertexts, and verifier trust** before key destruction.
6. Running scoped negative tests or canaries where permitted.
7. Human approval for irreversible/high-blast-radius changes.

**The Planner's output is a plan for review, not an automatic mandate to run every rotation.**

## 22. Multi-region, offline workers, and revocation propagation

A KMS state change in one region does not mean every component immediately stops using key material. A workload may already hold a **plaintext DEK/HMAC secret**, or verifiers may be caching an old public key.

| Component | Risk | Control |
|---|---|---|
| **Multi-region KMS** | Policy/grants/material states diverge | Regional readback per provider semantics |
| **Offline producer** | Continues Encrypting with old DEK upon reconnect | Material version, key epoch, and cryptoperiod checks |
| **Secret manager cache** | App still holds old HMAC/DEK | Invalidation, bounded TTL, and workload isolation |
| **JWKS verifier** | Still trusts revoked signing key | Cache policy, explicit deny, and token expiry handling |
| **mTLS session** | Old session stays active | Session termination and identity policy |
| **Queue/DLQ** | Replayed old activation events | Idempotency, monotonic epochs, and event-version guards |
| **DR snapshot** | Restores old configs/credentials | Post-restore validation, deny controls, and key inventory |
| **Archived encrypted DEKs** | Still depend on disabled KEK | KMS recovery plan and restore tests |

### 22.1. Key version and alias

Pointing an alias to key v2 does not erase **plaintext material v1 in RAM** or KMS key references already recorded in objects. Monitor **old-key-use metrics, consumer activation state, grants, and backup dependencies**.

### 22.2. Distributing new keys must not cause a new incident

Never send raw DEK/KEK/HMAC keys over plaintext HTTP, URLs, chat, or debug logs to cut over quickly. Use KMS/HSM APIs, wrapped DEKs, authenticated workload identities, and appropriate channels.

## 23. Three dimensions of impact: confidentiality, integrity, and availability

Emergency revocation can have distinct impacts across three axes:

- **Confidentiality:** did an attacker decrypt or obtain copies of key material?
- **Integrity/authenticity:** can an attacker forge signatures/MACs or alter valid data?
- **Availability:** can revoke/disable/destroy halt production or prevent restores?

### 23.1. Replacing keys does not erase a historical data breach

If plaintext was taken prior to the incident, re-encrypting today does not make the holder of that plaintext “forget” it. Assess **data exposure, notification obligations, and forensic limitations** per policy.

### 23.2. Revoked trust does not propagate magically

A partner verifier may still cache a JWKS/certificate and continue accepting signatures under the old key. Coordinate **revocation propagation, cache lifetimes, and contract-specific validation**.

### 23.3. Availability does not justify keeping a compromised old key open indefinitely

If keeping an old key for historical Decrypt or migration is necessary, that does not justify permitting **new Sign/Encrypt/MAC** with compromised material. Separate usage policies and enforce **deadlines, auditing, and approved exceptions**.

## 24. Emergency revocation during personnel or device changes

A Leaver/Mover event might only require revoking permissions. Yet if that person ever **knew a shared HMAC key, held a raw private signing key, or held an HSM recovery share**, the organization must evaluate material/trust rotation.

### 24.1. Paths to review

- IdP sessions, refresh tokens, cloud accounts, and AssumeRole.
- KMS grants, Sign/Decrypt/Unwrap/CreateGrant/ChangeKeyPolicy.
- SSH keys, PATs, CI/CD credentials, and code repositories.
- Local vaults/caches, endpoints, lost devices, and browser sessions.
- HSM operator cards, recovery quorum, and secret shares.
- Public trust/certificate management and signer approvals.

### 24.2. Do not equate operational access with having copied the key

An operator administering a **non-exportable HSM** did not necessarily learn the raw KEK; however, they may have invoked unauthorized Decrypt/Sign or altered grants. Verify effective permissions and audits before deciding on material rotation.

### 24.3. Revoking recovery shares

Custodian changes must include **revoking smartcards/credentials, checking threshold/quorum, re-sharing/reconstituting as appropriate, and rehearsing recovery**. Never export a raw master key onto a wiki for an “emergency handover.”

## 25. Case study A: compromised workload identity abusing KMS Decrypt

A payment service uses KMS Unwrap to fetch temporary plaintext DEKs and encrypt/decrypt invoices with AES-GCM. An attacker steals a **workload credential** and calls KMS Decrypt on batches of encrypted DEKs.

### 25.1. What was exposed?

KMS may disallow exporting the raw KEK, yet the Decrypt API **returned plaintext DEKs** to the caller by design. Hence, you cannot rely on the **non-exportable KEK** label to claim data remained confidential.

### 25.2. Response

1. Revoke the compromised credential, sessions, assume-role capability, and KMS grants.
2. Block self-escalation paths such as CreateGrant/ChangeKeyPolicy and CI/CD jobs impersonating the workload.
3. Preserve KMS audits and correlated data-access events.
4. Identify which DEKs were unwrapped or potentially accessed in the incident window.
5. Locate corresponding ciphertexts/tenants/objects and backups.
6. Evaluate **replacing affected DEKs/re-encrypting**, while reviewing KEK policies and grants.
7. Roll out a new workload identity with least privilege and strict KMS context.
8. Verify negative permissions on the old principal and positive decryption for the legitimate workload.
9. Document residual risk since plaintext DEKs/data may have left the system.

### 25.3. What must not be claimed

- “The raw KEK wasn't exported so there was no data breach.”
- “We rotated the KEK, so every DEK the attacker obtained earlier is automatically invalidated.”
- “KMS returned success on grant revocation so all worker DEK caches are blocked.”

**Lesson:** Revoking IAM/KMS grants is **containment**; handling **plaintext DEKs that may have been taken** requires a separate plan.

## 26. Case study B: plaintext DEK appears in CI logs

A debug pipeline accidentally printed a DEK as base64 in CI logs. That DEK protects a backed-up dataset; the KEK wrapping the DEK remains safe in KMS.

### 26.1. Why is DisableKey alone insufficient?

Anyone who read the log can base64-decode it and possess the **plaintext DEK**. They can decrypt captured ciphertexts **offline** without KMS. Thus **revoking CI credentials, disabling the KEK, or rewrapping the DEK** does not eliminate the exposed DEK copy.

### 26.2. Playbook

1. Stop the code path logging keys, isolate anomalous access, and preserve evidence.
2. Inventory log replicas, exports, snapshots, build artifacts, and users with access.
3. Identify the DEK material, encrypted records, key scope, key version, and data classification.
4. Block new Encrypt under the old DEK.
5. Generate a **fresh DEK** via KMS/CSPRNG and update producers.
6. Evaluate **Decrypt/Verify then Re-encrypt** of affected ciphertexts under a fresh DEK/nonce/tag.
7. Check AAD/tenant bindings and backup restores.
8. Assess potential data exfiltration, notification duties, and residual risk.
9. Add secret scanning, log redaction, and negative tests to pipelines.

**Lesson:** A secret leaked in logs can be a material compromise, not merely an access compromise.

## 27. Case study C: stolen private JWT signing key

An application signs JWTs using a private key stored in a file. The file is copied without authorization. Multi-region verifiers use JWKS with varying cache TTLs.

### 27.1. Impact

An attacker with the private key can **sign tokens off-system**. Verifiers still trusting the old public key may accept mathematically valid signatures even though the real issuer did not mint the tokens.

### 27.2. Response

1. Isolate the server, revoke compromised credentials, and halt signing with the old material.
2. Generate a new signing key pair inside an HSM/KMS or managed keystore.
3. Update the signer, `kid`, and public JWKS from the trusted issuer source.
4. Evaluate **revoking old public-key trust** and active JWTs per incident severity.
5. Verify **issuer, audience, algorithm allowlist, token expiry, and cache propagation** at verifiers.
6. Monitor old `kid` usage, anomalous tokens, and access from unrefreshed environments.
7. Preserve evidence needed for historical signatures/tokens without letting the compromised old key keep signing.
8. Report invalidation limits: offline/cached verifiers may not have received the revocation yet.

### 27.3. What is insufficient

- Only calling **DisableSign** in KMS/HSM if an external copy of the private key exists.
- Only **changing `kid`** while keeping the same private key bytes.
- Only **deleting the JWKS entry** without verifying effective verifier trust.
- Treating a valid signature alone as proof the token was minted by the legitimate issuer.

**Lesson:** Revoking a signing key requires coordinating **fresh material, verifier trust, token/session invalidation, and historical handling**.

## 28. Case study D: overly broad KEK disable causes outage and DR failure

A compromised IAM role can call Decrypt with a KEK shared across three tenants. Operations disables the entire KEK without a dependency inventory.

### 28.1. Consequences

- Readers cannot Unwrap encrypted DEKs in KMS.
- Business APIs stall, while some instances caching plaintext DEKs continue running.
- Backup restores fail because the KEK is Disabled.
- The emergency team considers Destroying the KEK, risking **permanent loss of decryption** while archives still depend on it.

### 28.2. Properly scoped approach

1. First evaluate **revoking principal-specific IAM/grants/sessions**, isolating the workload, and locking re-grant paths.
2. If DisableKey is mandatory, the incident commander must document **blast radius, approved continuity plan, and safety constraints**.
3. Preserve ciphertexts, encrypted DEKs, keyRefs/material versions, nonces/tags/AAD, and backup metadata.
4. Prepare a new KEK and a **rewrap** or re-encrypt workflow based on exposure.
5. Test authorized readers and **restore via an approved DR role**.
6. Monitor DEK caches, offline consumers, and old-key-use metrics.
7. Never call Destroy prior to dependency clearance, retention review, and provider evidence.
8. Document why full Disable was chosen over principal denial, including observed effectiveness.

**Lesson:** Emergency containment requires **accurate scope and evidence**, not mechanically applying “disable everything” or “only change IAM” to every incident.

## 29. Emergency revocation test matrix

Testing must cover both **positive paths** for legitimate workloads and **negative paths** for revoked principals/keys.

| Scenario | Expected outcome |
|---|---|
| Cloud access token revoked | No longer usable for operations per provider policy |
| SSO disabled yet refresh token still works | Propagation gap detected and remediated |
| No KMS Decrypt yet holds CreateGrant | Effective permission review detects self-escalation |
| IAM principal attempts to edit key policy after revocation | Blocked |
| KMS grant revoked, app still holds cached DEK | Cache/workload controls address stale usage path |
| KMS DisableKey | KMS rejects operations per provider semantics |
| KMS key disabled yet attacker holds raw KEK | Reporting does not claim raw material was revoked |
| Emergency API times out mid-flight | Readback and reconcile instead of guessing state |
| SIEM delivers same alert three times | Workflow is idempotent per incident/action IDs |
| Alias changed before action executes | Resource/material verification prevents acting on wrong key |
| Incident bot attempts ScheduleDeletion without approval | Safety policy rejects |
| Role holds permission to delete audit events | Independent audit/SoD blocks or detects |
| Plaintext DEK exposed in CI log | Replacement/re-encryption review and impact assessment triggered |
| Exposed DEK merely rewrapped | Not marked as completely remediated |
| Raw KEK possibly copied | Inventory wrapped DEKs and potential DEK exposure |
| KEK rotated while DEK stays unchanged | DEK nonce state is not reset |
| AES-GCM nonce reuse | Halt new Encrypt under DEK and investigate affected ciphertexts |
| Raw signing private key exposed | Verifier trust/JWKS/cert policy updated |
| JWT verifier still caches old compromised key | Propagation test reports incomplete |
| JWT contains spoofed alg/kid | Algorithm/issuer/trust allowlist rejects |
| HSM key non-exportable yet Sign API misused | Incident audit reviews issued signatures |
| Shared HMAC secret exposed | Producers/verifiers transition keys; old acceptance terminates |
| Verifier dual-accepts exposed secret indefinitely | Negative policy test catches |
| Certificate revoked by CA | Clients/mesh stop trusting per policy |
| mTLS session persists after revocation | Session controls tested |
| IAM state updated in Region A but not Region B | Cross-region readback detects |
| Offline writer reconnects with old DEK/epoch | Policy blocks new Encrypt as required |
| Replay of activation message for old key | Monotonic version/idempotency blocks resurrection |
| Disabling KEK prevents DR restore | Recovery test catches and handles |
| ScheduleDeletion not yet completed | Key not reported Destroyed |
| Archive still holds encrypted DEKs under old KEK | Dependency guard blocks destruction |
| Crypto-shredding when raw key exists outside KMS | Does not claim all ciphertexts are unreadable |
| Caller swaps tenant/object metadata | Business authorization and AAD/context reject |
| Audit/logs missing critical operations | Closure explicitly documents evidence gaps and residual risk |
| New material rolled out over plaintext HTTP | Security test rejects |
| Break-glass lacks TTL, independent approval, or audit | Policy alerts/blocks |
| Incident CLOSED yet old-key-use reappears | Monitoring reopens or escalates |
| Re-encryption complete yet data was read earlier | Residual data exposure reported honestly |

### 29.1. Do not test only the denied path

Also verify:

- New workloads can Decrypt/Verify legitimate data with the right DEK/KEK/format.
- Payload AEAD tag/AAD verification succeeds and is not bypassed.
- New producers do not Encrypt/Sign under old material.
- JWT verifiers accept valid signatures from the new issuer and reject the old compromised key per policy.
- Backup restores still succeed in the approved DR domain.
- Audits still record actor/keyRef/version/outcome without plaintext secrets.

### 29.2. Safe testing

Negative tests should use **canary identities/test keys and permitted environments**; never use raw production KEKs or delete real keys just to prove a deny. In production, select authorized, monitored, read-only/harmless checks.

## 30. Mistakes to avoid

| Mistake | Consequence | Prevention |
|---|---|---|
| Revoking IAM and assuming raw key is erased | Attacker retains material offline | Separate identity compromise from material exposure |
| Disabling KMS key while ignoring cached DEKs | Some processes keep using the DEK | Cache invalidation/worker isolation |
| Automatically Destroying KEK upon alert | Loss of data and dependent backups | Approval, inventory, restore test |
| Reporting ScheduleDeletion as Destroyed | Status diverges from reality | Provider readback and event evidence |
| Rewrapping exposed plaintext DEK and calling it safe | Old DEK still decrypts ciphertexts | New DEK/re-encrypt assessment |
| Changing alias without changing key bytes | Does not fix material exposure | Generate genuinely new material |
| Manually editing ciphertext/nonce/tag | AEAD authentication fails | Decrypt/Verify and properly re-encrypt |
| Resetting nonce counter on KEK rotation | GCM nonce reuse under old DEK | Scope nonce namespace to DEK material |
| Skipping tag verification to read backups | Accepts unauthenticated plaintext | Fail closed and recovery workflow |
| Assuming non-exportable key cannot be abused | Sign/Decrypt oracle may still work | Effective IAM, business authz, audit |
| Revoking Sign in HSM when raw private key leaked | Attacker still signs offline | New key pair + verifier trust revocation |
| Deleting public key from a single JWKS only | Other verifiers cache old key | Trust rollout/TTL and real testing |
| Deleting all historical public keys | Valid signatures cannot be verified | Archive validation policy |
| Revoking CA cert without testing clients | Clients may not receive status | End-to-end trust revocation test |
| Dual-verifying exposed HMAC indefinitely | Attacker keeps forging MACs | Severity-based cutoff policy |
| Sending new secret via chat for fast cutover | Creates another secret leak | Authenticated provisioning |
| Checking only role name, ignoring CreateGrant/AssumeRole | Self-regrant paths remain | Effective permission graph |
| Not scoping by tenant/application | Broad incident impact | Key separation/least privilege |
| Lacking idempotency | Duplicate alerts cause repeated rotate/disable | Incident/action IDs and state machine |
| Assuming HTTP 200 equals full revocation | May only mean request accepted | State readback, deny tests |
| Forgetting offline consumers/regions | Old material keeps being accepted | Key epochs, propagation monitoring |
| Deleting logs to cut noise | Loss of critical evidence | Independent audit protection |
| Re-encrypting and claiming no data breach | Exposed data cannot be recalled | Exposure/impact assessment |
| Sharing a single emergency password | May already be known to many | Break-glass/JIT/quorum |
| Deleting keyRef and calling it crypto-shredding | Key material/recovery paths may remain | Verify actual destruction |
| Skipping cryptoperiods due to “incident handling” | Old key stays in use past limits | Owner, policy, cutover deadline |

## 31. Self-check questions

**Q1. Does emergency revocation mean immediately deleting every related key?**

**Answer:** No. The first goal is containment; Destroy can lose ciphertexts/backups and does not erase raw keys copied by an attacker. Distinguish permission revocation, operation disabling, material rotation, and destruction.

**Q2. Does revoking a KMS grant delete plaintext DEKs already cached by an application?**

**Answer:** No. KMS can block new Unwraps, yet already-returned DEKs can remain in RAM/caches and require consumer-side measures.

**Q3. If an attacker only obtained a cloud access token, is re-encrypting all data mandatory?**

**Answer:** Not automatically. Revoke the credential, investigate permissions/operations, and check whether DEKs/plaintext data were taken; decide key rotation based on exposure and policy.

**Q4. Does a non-exportable KEK eliminate all compromise risks?**

**Answer:** No. An attacker holding KMS Decrypt/Sign rights can still abuse APIs; non-exportability of the raw KEK does not guarantee DEKs or plaintext data were not returned.

**Q5. Why does rewrapping a DEK not fix an exposed DEK?**

**Answer:** Rewrap changes the wrapping layer, not the plaintext DEK bytes. The DEK copy held by the attacker still decrypts old ciphertexts.

**Q6. Can an exposed KEK affect previously stored encrypted DEKs?**

**Answer:** Yes. If the attacker holds both the KEK and old wrapped DEKs, they can unwrap offline. Assess historical data and DEK rotation/re-encryption based on risk.

**Q7. If a private signing key was copied, is DisableSign in the HSM enough?**

**Answer:** No. The attacker can sign off-HSM. You need a new key pair, updated verifier trust/JWKS/certificates, and investigation of issued signatures.

**Q8. Does removing an old kid from one JWKS endpoint make all verifiers stop accepting it immediately?**

**Answer:** Not necessarily. Verifiers may cache JWKS, retain tokens, or have other trust configs. Propagation tests are required.

**Q9. What must be done when a shared HMAC secret leaks?**

**Answer:** Generate a new secret, transition legitimate producers/verifiers, stop accepting the old version per incident policy, and assess replays and forged events.

**Q10. Why should long-term dual-verify not be enabled automatically during an HMAC compromise?**

**Answer:** While verifiers still trust the old key, an attacker holding the old secret can keep forging valid MACs.

**Q11. Does a certificate revoked at the CA automatically close all open TLS sessions?**

**Answer:** Not automatically. Check client/server revocation checking, caches, and session termination.

**Q12. Are ScheduleDeletion and Destroyed the same?**

**Answer:** No. ScheduleDeletion is a provider state/workflow that has not necessarily destroyed material. Verify actual completion.

**Q13. Why check effective IAM permissions rather than just role names?**

**Answer:** A principal can grant itself access or enter another role via AssumeRole/CreateGrant/ChangeKeyPolicy even without direct Decrypt.

**Q14. Why not edit the nonce on old records when AES-GCM nonce reuse is detected?**

**Answer:** The nonce is an encryption input. Editing metadata without valid re-encryption breaks tags; evaluate a replacement DEK and proper re-encryption.

**Q15. Can an old KEK be kept for historical Decrypt while halting new Encrypt/Wrap?**

**Answer:** Possibly, if the system/provider/policy supports separating usage and authorization; strictly monitor access and address if key material itself is compromised.

**Q16. Why can emergency DisableKey cause an outage?**

**Answer:** Many datasets/tenants may rely on that KEK to Unwrap DEKs. Without an appropriate restore path, business operations and DR will fail.

**Q17. When a KMS revoke API times out, should you immediately retry blindly?**

**Answer:** Not by default. Use readback/reconciliation and provider-appropriate idempotency to determine actual state.

**Q18. Once data is re-encrypted, can you declare the attacker no longer knows the old plaintext?**

**Answer:** No. If plaintext was taken, rotation cannot revoke knowledge or existing copies.

**Q19. Can an incident be considered contained simply because a ticket is marked DONE?**

**Answer:** No. Evidence of effective access denial, checks on cached/offline consumers, key/trust cutover, audits, and negative tests are needed.

**Q20. Does crypto-shredding succeed if someone previously copied the raw DEK outside KMS?**

**Answer:** It cannot be proven solely by Destroying the key at the provider, because that external copy can still decrypt the data. Evaluate all material copies and recovery paths.

## 32. Implementation and incident-closure checklist

Before marking **Emergency revocation** complete, verify:

- **Trigger:** incident signal, time window, affected identity/keyRef, severity, and owner identified?
- **Containment:** compromised sessions/tokens, IAM/KMS grants, and self-escalation paths blocked?
- **Key material:** clarified whether raw DEK/KEK/private signing/HMAC/PSK/recovery shares may have leaked?
- **Scope:** key inventory links material, owners, consumers, tenants, datasets, and backups?
- **KMS/HSM:** Disable/revoke/rotate/destroy distinguished per provider semantics?
- **Non-exportable:** checked Sign/Decrypt/GenerateDataKey API misuse, not just exportability?
- **DEK:** when raw DEK is at risk, evaluated new DEK/re-encryption and viewed data?
- **KEK:** when KEK is exposed, evaluated affected wrapped DEKs, rewrap, and possible DEK replacement?
- **Signing:** new private key, JWKS/certificate/trust rollout, and old-token handling tested?
- **HMAC:** new shared secret version, consumer cutover, and old-acceptance cutoff per severity?
- **PKI:** revocation checking, caches, TLS/mTLS sessions, and trust anchors addressed?
- **Nonce/AEAD:** nonce state not wrongly reset on KEK rewrap; tags/AAD always verified?
- **Cache:** plaintext DEKs/secrets/tokens in memory/sidecars/offline workers assessed?
- **Multi-region:** effective deny/readback and trust propagation verified in each required region?
- **Audit:** evidence of actor, approval, operation, keyRef/material version, result protected independently?
- **No secret logging:** no raw keys/tokens/sensitive plaintext in logs, traces, CI, or tickets?
- **Workflows:** idempotency, incident/action IDs, retries, provider timeout reconciliation, and stop controls working?
- **SoD:** irreversible actions have independent approval; break-glass has TTL, scope, and audit?
- **Backup/DR:** encrypted DEKs, key versions, nonce/tag/AAD, and recovery principals tested with real restores?
- **Retirement/Destruction:** no Destroy while dependencies lack clearance; provider state verified rather than guessed?
- **Testing:** negative access, old-key-use, verifier/JWKS, HMAC cutoff, crypto round-trip, and DR all passing?
- **Residual risk:** data/secrets potentially taken prior to containment accurately reported?
- **Closure:** owner, evidence, outstanding exceptions, deadlines, postmortem, and ongoing monitoring in place?

**Key takeaway:** **Emergency revocation** is not a “delete key” button. It is the workflow of **rapidly blocking abused permissions, assessing at-risk material and data, replacing the right compromised keys/credentials or trust, verifying enforcement across all consumers/regions, and safeguarding legitimate data recovery**. **Revoking IAM does not erase raw DEK copies; rewrapping KEK does not change DEK; DisableSign does not stop an exposed private key from signing off-HSM; and premature DestroyKey can permanently lose data.** Combine **KMS/HSM, IAM, envelope encryption, AEAD, digital signatures, cryptoperiods, SoD, auditing, backup/DR, negative tests, and incident response** to resolve incidents proportionately, evidentially, and with controlled consequences.
