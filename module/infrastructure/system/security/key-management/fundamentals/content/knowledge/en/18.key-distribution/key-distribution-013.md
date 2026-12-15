# Revocation After Misdistribution – Handling Misissued Cryptographic Keys and Access Rights

**Revocation after misdistribution** is the process of **isolating, invalidating, and replacing keys or key usage permissions** when a system has issued **key material, wrapped keys, public keys/trust bindings, credentials, or KMS/HSM permissions** to the wrong recipient, wrong tenant, wrong system, wrong environment, or wrong purpose. The objective is not merely to block subsequent operations, but also to **assess impact that has already occurred, restore a trusted state, preserve data availability, and produce audit evidence**.

This lesson belongs to the **Key distribution** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module and connects across the entire lifecycle: **generation → distribution → storage → usage → rotation → revocation → destruction**. It ties together symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, PKI, auditing, and incident recovery.

> **Non-negotiable principle:** **You can revoke KMS key permissions, but you cannot force someone who already read a secret key to “forget” those bytes.** Once a **plaintext DEK, KEK, private key, HMAC key, or PSK** has left the trust boundary, you must assume the secret may have been copied unless evidence proves otherwise. Changing IAM policies or deleting an email/ticket **does not make an exposed key secret again**.

## 1. What Is Misdistribution?

Common scenarios include:

1. **Wrong recipient:** the system sends a plaintext DEK to an unauthorized service account.
2. **Wrong tenant:** ciphertexts and wrapped DEKs belonging to tenant A are returned to tenant B when KMS permissions are insufficiently isolated.
3. **Wrong environment:** production keys or credentials accessing production KMS are placed into CI or staging.
4. **Wrong public key:** Ledger Service is given an attacker's public key labeled as “Payment Service.”
5. **Wrong purpose:** a signing key with release `Sign` capability is provisioned to a workload that only needs `Verify`.
6. **Wrong version:** the system redistributes retired/revoked key S1 after S2 was published.
7. **Wrong exportability:** a private key or KEK meant to remain non-exportable is exported into a file or log.
8. **Wrong permission scope:** a KMS grant/role permits `Decrypt`/`Sign` across an entire key family instead of a single key/tenant.
9. **Wrong channel:** keys are sent through tickets, chat messages, URLs, artifacts, or tracing visible to unauthorized readers.
10. **Wrong recovery path:** a DR region receives wrapped DEKs without a valid KEK or context, rendering data unreadable.

**Misdistribution does not automatically mean plaintext key exposure.** If only a **public key** was misdirected, the issue is typically **authenticity/trust mapping**, not secret exposure. If only a **wrapped DEK** was misdirected, actual impact depends on the **wrapping mechanism, unwrap permissions, encryption context, and accompanying data**. Triage must classify the exposure before deciding on rotation.

### 1.1. Distinguishing Three Distinct Problems

| Problem | Example | Primary investigation direction |
|---|---|---|
| **Secret key material exposure** | Raw DEK, KEK, HMAC key, private signing key, or seed issued to an unauthorized party. | Key rotation/re-encryption/revocation; affected data and signatures. |
| **Improper key capability exposure** | KMS IAM grant allows workload B to call `Sign` or `Decrypt` using non-exportable key A. | Revoke grants/sessions, reconcile operation logs, assess whether abuse occurred. |
| **Trust/distribution misbinding** | Publishing another issuer's public key Sx under the name Payment S2. | Fix trust registry, prevent rollback, inspect previously accepted events/signatures. |

A single incident can span **multiple categories**. For example, a misissued credential could be used to **unwrap a raw DEK**, turning an IAM incident into key material compromise.

## 2. What Does Revocation Mean – and What Does It Not Mean?

“Revocation” encompasses very different actions:

| Action | What can it block? | What does it NOT fix by itself? |
|---|---|---|
| **Revoke IAM grant/session/token** | Stops a principal from making future API calls once revocation takes effect. | Does not erase secrets or plaintext already retrieved earlier. |
| **Disable key object** | Blocks selected KMS/HSM operations on the key according to provider capabilities. | Does not revoke external copies of raw keys; may disrupt legitimate apps. |
| **Rotate KEK** | Uses a new KEK for future wraps and migrations. | Does not replace existing DEKs; does not protect an already-exposed DEK. |
| **Re-wrap DEK** | Moves the same DEK under a new KEK wrapping layer. | Does not change ciphertexts or the DEK; does not cure DEK compromise. |
| **Rotate DEK + re-encrypt** | Protects data still requiring confidentiality with a fresh DEK. | Does not erase plaintext/ciphertext an attacker already read before replacement. |
| **Revoke signing key/trust** | Stops verifiers from accepting signatures under updated policy. | Does not erase previously issued signatures; hard to distinguish historical signatures without trusted timestamps. |
| **Revoke certificate/identity** | Blocks future identity authentication where revocation is properly checked. | Does not immediately cut all live sessions or fix clients ignoring revocation checks. |
| **Delete files/tickets/logs holding secrets** | Reduces accessible copies within systems the organization controls. | Cannot ensure downloaded or backed-up copies are deleted. |
| **Destroy key material** | Eliminates a path to use or recover the key per provider semantics. | May cause permanent data loss and does not prove all external copies are gone. |

**Never execute irreversible actions before mapping dependencies.** Calling `ScheduleKeyDeletion` on KEK v3 while archives still hold DEKs wrapped under v3 can permanently destroy data recovery, even while an external leaked copy of the key **may still exist outside KMS**.

### 2.1. Distinguishing Future Confidentiality from Past Data Exposure

Suppose an attacker learns DEK-D at time T1. At T2, the system generates DEK-E and re-encrypts the data.

- Data encrypted **after T2 using DEK-E** is protected against an attacker knowing only DEK-D, assuming other controls hold.
- Data **prior to T2** encrypted under DEK-D **could already have been read** if the attacker also accessed the corresponding ciphertexts.
- Replacing the DEK at T2 **does not erase what the attacker already learned**, recall exported copies, scrub logs containing plaintext, or automatically purge old backups.

Therefore, separate **containment and restoring future protection** from **historical exposure assessment**. Never claim “no exposure remains” simply because rotation ran.

## 3. Threat Model After Misissuance

Start from **what the attacker received and what they can do with it**.

| Asset / Exposure Path | Potential abuse | Evidence sources to inspect |
|---|---|---|
| **Plaintext AES DEK** | Decrypt ciphertexts protected by that DEK. | Key inventory, encryption records, where the DEK was issued/logged, ciphertext access. |
| **Plaintext KEK** | Unwrap numerous DEKs if wrapped blobs and matching scheme are accessible. | KEK hierarchy, wrapped DEK catalog, backups, blob storage locations. |
| **Private signing key** | Forge cryptographically valid signatures. | Signing audits, signed events/artifacts, trust registry, validity/revocation timeline. |
| **HMAC key / PSK** | Forge messages or impersonate sessions using the shared secret. | Parties sharing the secret, MAC verification logs, active sessions. |
| **Seed / recovery material** | Reconstruct derived keys or open recovery paths. | Key derivation graph, HSM backup/escrow, authorized principals. |
| **KMS principal/grant/token** | Call Sign/Decrypt/Unwrap while permissions remain effective. | IAM changes, provider audit logs, token expiry/sessions, key policy. |
| **Wrapped DEK** | Could aid DEK recovery if paired with KEK/access; increases copies of wrapped key material. | Wrap integrity/context, IAM, key refs, tenant mappings. |
| **Wrong public key / trust entry** | Accept attacker-signed payloads; encrypt secrets to the wrong recipient. | Registry mutations, client caches, key pinning, trust paths. |
| **Wrong TLS certificate/identity** | MITM/impersonation if clients trust the wrong identity. | PKI issuance, mTLS connection logs, client trust stores, session state. |
| **Key ID / alias only** | Typically metadata exposure; grants no key usage rights on its own. | Sensitivity of naming/architecture and exposure policies. |

**Do not treat all compromises identically.** A public key is not a secret requiring rotation merely because someone saw it; however, a public key **bound to the wrong identity** can cause the system to accept forged data or encrypt payloads for an attacker.

### 3.1. Three Questions About the Attacker

1. **Which bytes did they observe?** Raw secret, wrapped blob, token, metadata, or only a public key?
2. **Which operations could they perform?** KMS Sign/Decrypt, reading ciphertexts, modifying the registry, adding principals, or changing trust?
3. **What persists after permissions are revoked?** Plaintext copies, raw keys, forged signatures, live sessions, cached data, or backups?

The answers dictate whether you must **revoke permissions**, **rotate secrets**, **re-encrypt data**, **reissue certificates**, **invalidate sessions**, **repair trust**, or combine several steps.

## 4. Incident Response Requires Authorized Governance

**Never let whoever discovered the incident panic-delete keys on their own.** Misdistribution response demands clear incident ownership and scoped authority.

| Role | Responsibility |
|---|---|
| **Incident commander** | Determine severity, scope, priorities, communication channels, and service-halt decisions when needed. |
| **Security/cryptography owner** | Classify compromise, recommend blocking key usage, revoke/rotate/re-encrypt policies, and approve exceptions. |
| **KMS/HSM operator** | Execute approved IAM/key state changes, key generation, and secure rewrap/backups. |
| **IAM/identity team** | Revoke credentials/grants/sessions, verify role propagation, update certificate trust, and issue new identities. |
| **Application owner/developer** | Verify tenant/object bindings, data flows, key reference configs, migrations, and negative tests. |
| **Data owner** | Identify data classification, retention rules, stakeholder notifications, and business impact. |
| **SRE/DR team** | Maintain service health, rollouts/canaries, backup/restore, and RPO/RTO targets. |
| **Auditor/SOC** | Preserve evidence, cross-check independent logs, detect abuse, and conduct post-incident review. |

High-impact keys such as root KEKs, release signing keys, or HSM recovery material may require **dual control/quorum**. Emergency approvals must use a **pre-established break-glass path**, never creating an unbounded root credential mid-incident.

## 5. General Response Workflow

~~~mermaid
flowchart TD
    DETECT["Detect misdistribution"] --> TRIAGE["Verify key/permission kind, recipient, and scope"]
    TRIAGE --> STOP["Block further issuance, isolate faulty recipient/path"]
    STOP --> EVIDENCE["Preserve audit + inventory + timeline"]
    EVIDENCE --> DECIDE{"Was a raw secret exposed (or possibly exposed)?"}
    DECIDE -->|Yes| MATERIAL["Plan material rotation/revocation and data/signature remediation"]
    DECIDE -->|No evidence| RIGHTS["Revoke capability/credentials and investigate invoked operations"]
    MATERIAL --> SWITCH["Provision new key and switch application flows safely"]
    RIGHTS --> SWITCH
    SWITCH --> RECON["Reconcile ciphertexts, trust, consumers, and backups"]
    RECON --> VERIFY["Verify authorization, cryptography, and restore"]
    VERIFY --> CLOSE["Revoke temporary privileges, postmortem, fix root cause"]
~~~

This diagram is an **orchestration framework**. When a real secret leaks, assess broader compromise. When a KMS principal was misgranted, investigating **executed Sign/Decrypt/Unwrap calls** is central to determining whether key material or plaintext actually left the trust boundary.

### 5.1. Step 1 – Stop Creating Further Damage

Containment actions may include:

- Disabling the endpoint or job issuing keys to the wrong tenant.
- Updating registry/config so new requests no longer emit erroneous key/recipient mappings.
- Revoking IAM grants, workload credentials, sessions, or tokens susceptible to abuse.
- Restricting access to logs, CI artifacts, buckets, or queues holding exposed secrets.
- Temporarily pausing Sign/Unwrap/GenerateDataKey for the specific key/principal where policy permits.
- Removing the wrong public key or certificate from consumers' trust lists.

**Do not blindly disable every KEK** if live services must decrypt critical data before a recovery path is ready. Balance continued exposure risk against availability and approved recovery plans.

### 5.2. Step 2 – Preserve Evidence Without Spreading the Secret

Under proper authorization, collect:

- Incident ID, probable start/end window, related deployment or configuration changes.
- Issuer, recipient, tenant, application/workload identity, and environment.
- Key IDs/material versions, algorithms, key usage, and lifecycle states.
- KMS permissions and IAM/PKI/trust registry modifications.
- Event IDs, request/correlation IDs, and outcomes of Sign/Decrypt/Unwrap operations.
- Distribution copies and channels: message queues, log collectors, CI/CD, tickets, caches, backups, and recipients.

**Never paste raw DEKs, KEKs, or private keys into an incident ticket “for evidence.”** Store **approved identifiers, KMS events, and protected evidence**, rather than redistributing the leaked secret.

### 5.3. Step 3 – Identify Affected Keys and Scope

A useful key inventory must answer:

~~~text
KEY MATERIAL / KEY ID / VERSION
  |-- HAS_OWNER --> team / policy
  |-- ALLOWED_FOR --> purpose / operation / tenant
  |-- WRAPS --> DEK -> ENCRYPTS --> object / dataset / backup
  |-- SIGNS --> events / artifacts -> VERIFIED_BY --> consumers
  |-- ACCESSED_BY --> principals / grants / sessions
  |-- REPLICATED_TO --> regions / archives / recovery locations
  |-- PREDECESSOR/SUCCESSOR --> old/new key version
~~~

This is a **dependency graph**, not a flat table of key names. Knowing only “KEK X leaked” without knowing **which DEKs it wrapped** makes impact estimation and verifiable replacement nearly impossible.

### 5.4. Step 4 – Recover with Successors and Update Consumers

After containment:

1. Generate new key material using an **approved CSPRNG/KMS/HSM**.
2. Record owner, purpose, algorithm, key version/successor, and state.
3. Grant permissions to the **exact intended principals, operations, and key family** for recovery.
4. Cut over **new writes / new Signs** to the new key in an order ensuring consumers are ready.
5. Migrate DEKs/ciphertexts/trust registries according to the **compromise class**, rather than applying identical actions to every key.
6. Verify IAM/KMS/provider audits, application authorization, cryptographic tags/signatures, and backup restores.
7. Revoke temporary privileges and reconcile any remaining distribution paths.

**Application rollback must never equal key-security rollback.** If an old key was compromised, never re-enable it simply because a new deployment hit a bug. Fix forward **without reactivating the compromised key**.

## 6. Response Matrix by Misdistribution Type

| Misdistribution type | Immediate isolation | Replace / recover | Special considerations |
|---|---|---|---|
| **Plaintext DEK sent to wrong recipient** | Block DEK issuance path and ciphertext access. | Generate new DEK, assess re-encrypting related data. | Rewrapping the same DEK does not fix compromise. |
| **Plaintext KEK exposed** | Restrict wrap/unwrap and affected copies. | Provision successor KEK, check unwrapped DEKs; rewrap and **re-encrypt if DEKs are at risk**. | Old KEK may protect numerous DEKs/backups. |
| **Plaintext private signing key exposed** | Block Sign, stop trusting old key per policy. | Create S2, update trusted public key, investigate historical signatures. | Previously issued signatures cannot be “mathematically revoked.” |
| **HMAC key / PSK sent to wrong party** | Block wrong party, invalidate related sessions/tokens. | Rotate shared secret across all legitimate parties. | Dual-key acceptance windows must be bounded and reviewed. |
| **KMS credential/grant misissued** | Revoke role/grant/token/session and principal if needed. | Reissue least-privilege identity/permissions, audit API usage. | Key material may still be safe **if never exported/unwrapped**. |
| **Wrapped DEK misdirected** | Revoke object access and relevant KMS rights. | Check context, wrap integrity, key permissions; rewrap/rotate per risk. | Do not automatically equate a wrapped blob to a plaintext DEK. |
| **Public key bound to wrong issuer/trust** | Reject faulty mapping, block further updates. | Restore trust anchor/registry, publish correct key with anti-rollback. | Audit events/tokens/signatures previously accepted. |
| **Wrong TLS certificate/key trust** | Block compromised identity/session and connection paths. | Reissue/revoke certificate, fix trust store/identity bindings. | Check for clients skipping hostname or revocation verification. |
| **Revoked key version replayed** | Isolate source/feed/cache and stop trusting old key. | Enforce monotonic versions and revocation propagation. | Old signed manifests may still pass mathematical `Verify`. |
| **Only key ID/alias leaked** | Assess metadata leakage severity. | Rotation may be unnecessary; tighten permissions/naming if needed. | Knowing a key ID grants no cryptographic usage right. |

**One incident can span multiple rows.** Sending a raw DEK alongside ciphertext to another tenant is simultaneously a **data breach** and a **key material compromise**.

## 7. Case: Misdistributed DEK

In **envelope encryption**, a DEK encrypts data while a KMS/HSM KEK protects the DEK as a **wrapped DEK**. Once a plaintext DEK reaches the wrong recipient, **revoking KMS grants cannot erase the DEK from that recipient's memory or local copies**.

### 7.1. Impact on AES-GCM

If DEK-A encrypted invoices A1, A2, ... with valid nonces/AAD and an attacker obtains both DEK-A and those ciphertexts, they can decrypt every accessible ciphertext under DEK-A.

Not every record in the system is necessarily exposed: the scope depends on **DEK granularity**, tenant/partition boundaries, reuse frequency, key derivation, and where ciphertexts reside.

**Never reuse a compromised DEK for new encryption.** Invalidate relevant data-key caches and check every instance holding DEK copies in RAM.

### 7.2. Re-Wrapping Is Not Rotating a DEK

~~~text
Before the incident:
  Ciphertext = AES-GCM-Encrypt(DEK-A, invoice)
  W3 = Wrap(KEK-v3, DEK-A)

After re-wrap only:
  Ciphertext UNCHANGED
  W4 = Wrap(KEK-v4, DEK-A)
  DEK-A is still DEK-A and may already be in attacker hands

When DEK replacement is needed:
  DEK-B = GenerateFreshDataKey()
  Ciphertext-B = AES-GCM-Encrypt(DEK-B, invoice, new nonce, valid AAD)
  W4-B = Wrap(KEK-v4, DEK-B)
~~~

**Never edit only the `dekVersion` metadata and claim data was rekeyed.** Rotating a DEK requires **genuinely new DEK material**; existing data must be re-encrypted or addressed via an explicitly evaluated mitigation.

### 7.3. Safe DEK Replacement Procedure

1. Identify the exact set of ciphertexts via **DEK ID/version and inventory**.
2. Generate a **fresh DEK** in KMS or an approved trusted generator.
3. Stop new writes under the old DEK; support **controlled reads of the old version** while migration runs.
4. Read old data in an authorized environment, verifying **AEAD tags and authorization**.
5. Encrypt under the new DEK with a **key-unique nonce**, proper contextual AAD, and matching schema version.
6. Atomically persist **ciphertext/tag, nonce, new wrapped DEK, key references/versions, and revision**.
7. Use CAS/idempotency to prevent concurrent workers from overwriting records or mismatching ciphertexts and DEKs.
8. Verify read paths and backup/restore before considering retiring or destroying the old DEK.
9. Assess ciphertext/DEK copies lingering in snapshots or logs.

**Note:** If data AAD embeds KEK references or mutable wrapping metadata, a “rewrap-only” migration will cause **GCM tag verification to fail**. Design stable AAD or run controlled re-encryption.

## 8. Case: Misdistributed KEK

A **KEK** often wraps **many DEKs**. If raw KEK v3 is exposed, the blast radius depends on which wrapped DEKs and ciphertexts the unauthorized party can access.

~~~mermaid
flowchart LR
    KEK["Exposed KEK v3"] --> W1["Wrapped DEK-A"]
    KEK --> W2["Wrapped DEK-B"]
    KEK --> W3["Wrapped DEK-C / backups"]
    W1 --> DEKA["DEK-A"] --> DATAA["Invoices tenant A"]
    W2 --> DEKB["DEK-B"] --> DATAB["Invoices tenant B"]
    W3 --> DEKC["DEK-C"] --> DATAC["Archives"]
~~~

**Distinctions:**

- If only an **IAM grant** on the KEK leaked and was revoked, inspect `Decrypt/Unwrap` audit logs; key bytes may never have left KMS.
- If the **raw KEK** left KMS, assume the attacker can unwrap any DEK whose wrapped blob they hold, regardless of later IAM changes.
- For a **non-exportable** KEK, exposed IAM credentials do not automatically prove raw KEK theft, though **`Unwrap` API abuse** can still leak DEKs.
- Sharing **one KEK across multiple tenants** widens potential exposure compared to per-tenant KEKs, though actual reachability must be verified.

### 8.1. KEK Cutover and DEK Reconciliation

A remediation plan may include:

1. Isolate usage of KEK v3 and apply the security decision on temporarily disabling or restricting its APIs.
2. Create KEK v4 in KMS/HSM, linking successor/predecessor in the registry.
3. Direct **new wraps and new writes** to v4.
4. **Re-wrap uncompromised DEKs** via approved KMS/HSM APIs, avoiding bringing raw DEKs into worker memory when possible.
5. For DEKs **known or assessed as potentially exposed**, generate fresh DEKs and **re-encrypt data**, rather than just rewrapping.
6. Reconcile live databases, archives, snapshots, caches, and DR regions.
7. Test RPO/RTO and restores; **do not destroy KEK v3 while it is still needed to read live/archived data** or satisfy an active legal hold.
8. Revoke temporary grants, audit actions, and notify stakeholders per scope.

**Re-wrapping does not strip an attacker of access if they already hold both old raw KEK and old wrapped DEK blobs.** Treat affected data as potentially exposed even after blobs are rewrapped under v4.

### 8.2. Why Not Destroy the KEK Immediately?

KMS `DisableKey` and `ScheduleKeyDeletion` can block legitimate decryption before migration finishes. An **older backup** may still contain DEKs wrapped under v3; destroying KEK v3 permanently breaks snapshot restoration, while **copied KEK bytes outside KMS are unaffected**.

In severe compromises, rapid containment may warrant accepting downtime. That decision belongs to the **incident commander, security, and data owners** based on **recoverability**, not an automated rule of “key exposed → delete immediately.”

## 9. Case: Misdistributed Private Signing Key

An Ed25519, ECDSA, or RSA-PSS private signing key can generate **mathematically valid signatures**. If an attacker captures the private key, they can forge events or artifacts within that trust scope.

### 9.1. Both Signer and Verifier Must Be Updated

~~~mermaid
sequenceDiagram
    participant SOC as Security/Incident
    participant KMS as KMS/HSM
    participant Signer as Payment Service
    participant Registry as Trusted key registry/PKI
    participant Verifier as Ledger Service
    SOC->>KMS: Block Sign S1 / revoke principal per policy
    SOC->>KMS: Create new signing key S2
    KMS-->>Registry: Public key/certificate S2 via approved process
    Registry-->>Verifier: Signed/trusted key metadata S2
    Verifier->>Verifier: Verify trust, issuer, purpose, version, revoke S1
    SOC->>Signer: Switch new Sign calls to S2
    Signer->>Verifier: Event signed with S2
    Verifier->>Verifier: Verify signature + authorization + replay protection
~~~

**The incident cannot be fixed on the signer side alone.** If Ledger still accepts S1 as a valid key for new signatures, the attacker can continue submitting forged events signed with S1.

### 9.2. Historical Signatures Must Be Evaluated by Timeline

Bytes of a signature on an event or artifact **do not change after its key is revoked**. `Verify` may still return mathematically valid for S1, so **business trustworthiness** requires assessing:

- When might the private key have been exposed?
- Does independent trusted time or append-only audit evidence establish signing time?
- Does the system accept S1 for **historical records** or still for **live transactions**?
- Do key usage, issuer, audience, tenant, and event ID match expectations?
- Were **replay protection and idempotency** enforced?
- Do signatures on release artifacts align with valid digests, provenance, and release approvals?

**Never assume all historical signatures are invalid**, nor trust them solely because `Verify` returns true. Decisions rely on **revocation policy, timelines, and corroborating evidence**.

### 9.3. Misdistributed Public Key vs Compromised Private Key

If only a **wrong public key** entered a trust store, no legitimate private key was necessarily exposed. The failure is that verifiers may **trust the wrong signer**. Fix and revoke the trust binding, prevent rollback, and audit events accepted under the rogue key.

If a **real private key** was exposed, rotate the signing key, block old signing operations, and update verifier trust. Both conditions can co-occur, but never conflate them in incident reports.

## 10. Case: Misissued PSK, HMAC Keys, and Session Keys

### 10.1. HMAC/PSK – Shared Secrets

A secret shared between A and B lets either party produce MACs or authenticate sessions. If misissued to C:

- **C can impersonate A or B** within that authentication model, not merely read traffic.
- Provision a **new secret** to the legitimate parties and retire the old shared secret.
- Bound any **dual-key acceptance window** during rollout; never leave the old secret valid indefinitely.
- Audit messages/tokens authenticated under the old secret and enforce anti-replay.
- Never transmit the replacement secret over the **unfixed distribution path**.

**Never use an unkeyed hash as a MAC**; use HMAC/KMAC with proper APIs and key usage. Never reuse an HMAC secret for AES encryption, password peppering, or unrelated trust domains.

### 10.2. TLS/mTLS and Session Keys

If a **session secret** is exposed, identify **which sessions, timeframe, and channels** are affected. Terminate live sessions/connections and invalidate resumption tickets or associated credentials per protocol and implementation.

- **TLS 1.3** derives traffic secrets via its handshake key schedule; peers should never pass raw traffic keys as standalone messages.
- **mTLS** authenticates peer identity at the transport layer, not per-tenant or per-object business authorization.
- **Forward secrecy** limits future impact from later compromise of a long-term identity key, but **does not protect a directly exposed session key**.
- When certificates or private identity keys are misdistributed, manage **PKI revocation, session lifetimes, credentials, and trust propagation**.

**Never try to restore security by inventing a homegrown “X25519 + checksum” protocol.** Use vetted TLS/mTLS or standardized authenticated key agreement protecting peer identities and transcript binding.

## 11. KMS/HSM: Revoking Permissions and Blocking Further Use

When the incident is **permission misissuance** rather than raw key export, focus on policy enforcement and investigating **which permissions were exercised**.

### 11.1. Permissions to Review

| Permission or Action | Why dangerous if misgranted? |
|---|---|
| **GenerateDataKey / Encrypt** | Creates DEKs or wrapped DEKs under unauthorized keys or tenants. |
| **Decrypt / Unwrap** | Yields plaintext DEKs or data to unauthorized workloads. |
| **Sign** | Produces valid signatures under a trusted identity. |
| **Verify / GetPublicKey** | Lower risk directly, yet trust and key metadata still require control. |
| **CreateGrant / ChangeKeyPolicy** | Enables privilege escalation or persistent unauthorized access. |
| **ExportKey / ExportPrivateKey** | Extracts raw keys out of KMS/HSM if supported by the provider. |
| **Disable / Enable / Delete / ScheduleDeletion** | Causes service outages or permanent data loss. |
| **Import / BYOK / Restore** | Alters provenance or restores invalid key/trust states. |

Exact API names **depend on the provider**. Never assume every KMS supports `ExportKey` or shares identical API semantics.

### 11.2. Revocation Must Be Verified Effective

Standard steps:

1. Revoke grants and update IAM/key policies at the true source of authority.
2. Revoke or rotate misissued workload credentials or tokens.
3. Invalidate active **sessions and caches** per platform mechanisms; closing a ticket does not sever live sessions.
4. Audit permission changes and retain **provider request IDs** for reconciliation.
5. Run **negative authorization tests** from the wrong principal against the target key/resource.
6. Account for **grant propagation and eventual consistency** delays in the provider.
7. Audit grant-creation and IAM-edit permissions so the principal cannot re-grant itself access.

**A successful `RevokeGrant` call does not prove every live session ended immediately.** Verify enforcement from the actual principal's perspective accounting for provider propagation behavior.

### 11.3. Avoid Unbounded “Break-Glass Admin”

Emergency incidents may require a privileged recovery path, but break-glass access must have:

- A specific Incident ID and narrow purpose.
- Independent requester/approver or quorum per policy.
- Strongly authenticated identities.
- Strict scoping of **Key IDs, operations, tenants, environments, and TTL**.
- Near-real-time monitoring and audit logs outside the operator's delete permissions.
- Prompt revocation of sessions/grants and post-incident review afterward.

**Never use “revocation after misdistribution” as an excuse to grant wildcard `kms:*` for a quick fix**; that only triggers another misdistribution event.

## 12. Trust Misbinding: Public Keys, Certificates, JWKS, and Anti-Rollback

Authenticated key distribution binds a public key to **issuer, recipient/audience, algorithm, key usage, tenant, and version**.

### 12.1. Key Substitution Example

Ledger fetches a JWKS from a URL provided inside a token and matches `kid=S1`. An attacker generates their own key pair, signs a forged event, and points `jku` to an attacker-controlled JWKS. If Ledger trusts that URL without issuer pinning/policy, **the signature is mathematically valid yet false in identity**.

Upon detection:

1. Stop accepting key sources outside an allowlist/trust policy.
2. Remove the bad entry from the registry and push the **verified trusted mapping**.
3. Invalidate or refresh verifier caches per policy.
4. Prevent rollback so stale mappings cannot be replayed.
5. Audit events/tokens verified under the rogue entry.
6. Reconcile logs verifying issuer, audience, tenant, and event IDs.

### 12.2. Should You Use Signed Manifests?

A **signed public-key manifest** helps detect tampering if the verifier **already holds an independent trust anchor** to check the manifest signature. However, a signed manifest cannot mitigate:

- A compromised **issuer/distributor signing key**.
- A trust anchor installed from an untrusted source.
- Replay of an older signed manifest after key revocation.
- Missing checks on the issuer's business authorization.

Therefore, verifiers must enforce **current revocation state, monotonic versions, key usage, and validity windows** beyond signature validation alone. For PKI/TLS, verify certificate chains, identity/hostname, and policy—never bypass with trust-all handlers.

### 12.3. Trust State Must Update Atomically

A trust record might look like:

~~~yaml
issuerRef: "payment-service"
keyFamily: "payment-event-signing"
activeVersion: 4
acceptedKeyRefs:
  - "payment-signing-s4"
revokedKeyRefs:
  - "payment-signing-s3"
policyVersion: "payment-trust-v9"
revision: 108
~~~

This is a **metadata example**, not a key secret. Updating `activeVersion` while unconditionally leaving revoked keys in the accepted list allows verifiers to continue trusting compromised keys. Across multiple consumers, use **controlled publication, cutover, acknowledgement, and anti-rollback** suited to your deployment topology.

## 13. Multi-Tenant Applications and Misdirected Wrapped DEKs

Suppose tenant A's `invoice-123` is encrypted with DEK-A, wrapped under a shared `KEK-Billing`. Due to an authorization bug, an API returns to tenant B:

~~~text
ciphertext(invoice-123)
nonce / tag
wrapped(DEK-A)
keyRef / metadata
~~~

**Tenant B has not necessarily obtained plaintext DEK-A.** Yet if B's workload holds `DecryptDataKey` on the shared KEK and KMS context or application checks fail to bind the tenant, cross-tenant data disclosure can occur.

### 13.1. Layers That Must Be Checked

| Layer | Question |
|---|---|
| **Application authorization** | Was the caller authorized for that invoice and tenant based on verified identity? |
| **Database isolation** | Did queries enforce tenant/owner filters and block IDOR? |
| **KMS IAM/key policy** | Which workloads can unwrap via the KEK? Are context conditions enforced? |
| **Encryption context** | Are tenant, object, and purpose bound if supported by the provider? |
| **AES-GCM AAD** | Is the ciphertext authenticated against immutable contextual metadata? |
| **Key material custody** | Did plaintext DEKs reach tenant B, logs, or traces? |
| **Audit** | Can app requests be correlated with KMS `Decrypt`/`Unwrap` calls? |

**KMS permission bugs and application authorization bugs often co-exist.** Fixing KMS policy while leaving an IDOR open still leaks ciphertexts/metadata; fixing the IDOR while leaving excessive KMS access intact leaves an independent privilege hazard.

### 13.2. Do Not Blindly Re-Encrypt Everything Before Triage

If only **wrapped DEKs and ciphertexts** were misdirected while the wrong principal could not unwrap them and **no plaintext DEK exposure occurred**, remediation can focus on **revoking access, verifying wrap integrity/context, auditing, rate limiting, and assessing exposed metadata/ciphertexts**. Security and data owners then decide if rotation is warranted by residual risk.

Conversely, if evidence shows the principal **unwrapped the plaintext DEK** or accessed plaintext data, escalate under the **DEK compromise** runbook above. Avoid one-size-fits-all responses.

## 14. Java 17 Example: Policy Planner for Misdistribution Incidents

Incident response must start with **trustworthy metadata**, never ingesting raw key bytes into logging pipelines. The Java 17 snippet below illustrates a **policy planner** generating required assessments by **type of misdistributed asset**.

Technical goals:

- Distinguish **raw DEK, raw KEK, private signing key, shared MAC/PSK, wrapped DEK, public key mapping, and KMS credentials**.
- Avoid confusing **IAM revocation** with **remediating exposed secret material**.
- Never trigger `DeleteKey`/`DisableKey` automatically from a naive rule.
- Require **approvals and inventory scoping** before irreversible steps.
- Output **plan metadata and action enums only**, handling no real DEKs or KEKs.

> **Limitations:** This is a **training example of incident classification logic**, not a production response engine. It makes **no real KMS/IAM calls**, performs no identity or approval verification, and does not satisfy legal or compliance obligations on its own. Real execution must be approved by Security, key owners, data owners, and operations per the threat model.

~~~java
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class WrongKeyDistributionResponseDemo {
    enum ExposureKind {
        RAW_DEK,
        RAW_KEK,
        PRIVATE_SIGNING_KEY,
        HMAC_OR_PSK,
        KMS_CREDENTIAL,
        WRAPPED_DEK_ONLY,
        WRONG_PUBLIC_KEY_TRUST
    }

    enum Action {
        STOP_DISTRIBUTION,
        PRESERVE_EVIDENCE,
        REVOKE_ACCESS,
        INVESTIGATE_KMS_USAGE,
        ROTATE_KEY_MATERIAL,
        ASSESS_DEK_REENCRYPTION,
        ASSESS_WRAPPED_DEK_DEPENDENCIES,
        REISSUE_SIGNING_IDENTITY,
        REBUILD_TRUST_REGISTRY,
        INVALIDATE_SESSIONS_AND_CACHES,
        VERIFY_BACKUP_AND_RESTORE,
        INDEPENDENT_APPROVAL_REQUIRED
    }

    // Contains approved references only; NEVER hold raw key bytes,
    // tokens, ciphertexts, private keys, or raw KMS responses.
    record Incident(
            String incidentRef,
            String keyRef,
            String tenantRef,
            ExposureKind kind,
            boolean confirmedPlaintextExposure) {}

    record ResponsePlan(
            String incidentRef,
            String keyRef,
            Set<Action> requiredAssessments) {}

    static ResponsePlan plan(Incident incident) {
        Objects.requireNonNull(incident);
        if (incident.incidentRef() == null
                || incident.incidentRef().isBlank()
                || incident.keyRef() == null
                || incident.keyRef().isBlank()
                || incident.tenantRef() == null
                || incident.tenantRef().isBlank()
                || incident.kind() == null) {
            throw new IllegalArgumentException("Invalid incident metadata");
        }

        EnumSet<Action> steps = EnumSet.of(
                Action.STOP_DISTRIBUTION,
                Action.PRESERVE_EVIDENCE,
                Action.REVOKE_ACCESS,
                Action.INDEPENDENT_APPROVAL_REQUIRED);

        switch (incident.kind()) {
            case RAW_DEK -> {
                steps.add(Action.ROTATE_KEY_MATERIAL);
                steps.add(Action.ASSESS_DEK_REENCRYPTION);
                steps.add(Action.ASSESS_WRAPPED_DEK_DEPENDENCIES);
                steps.add(Action.VERIFY_BACKUP_AND_RESTORE);
            }
            case RAW_KEK -> {
                steps.add(Action.ROTATE_KEY_MATERIAL);
                steps.add(Action.ASSESS_WRAPPED_DEK_DEPENDENCIES);
                steps.add(Action.ASSESS_DEK_REENCRYPTION);
                steps.add(Action.INVESTIGATE_KMS_USAGE);
                steps.add(Action.VERIFY_BACKUP_AND_RESTORE);
            }
            case PRIVATE_SIGNING_KEY -> {
                steps.add(Action.ROTATE_KEY_MATERIAL);
                steps.add(Action.REISSUE_SIGNING_IDENTITY);
                steps.add(Action.REBUILD_TRUST_REGISTRY);
                steps.add(Action.INVESTIGATE_KMS_USAGE);
            }
            case HMAC_OR_PSK -> {
                steps.add(Action.ROTATE_KEY_MATERIAL);
                steps.add(Action.INVALIDATE_SESSIONS_AND_CACHES);
            }
            case KMS_CREDENTIAL -> {
                steps.add(Action.INVESTIGATE_KMS_USAGE);
                steps.add(Action.INVALIDATE_SESSIONS_AND_CACHES);
            }
            case WRAPPED_DEK_ONLY -> {
                steps.add(Action.ASSESS_WRAPPED_DEK_DEPENDENCIES);
                steps.add(Action.INVESTIGATE_KMS_USAGE);
            }
            case WRONG_PUBLIC_KEY_TRUST -> {
                steps.add(Action.REBUILD_TRUST_REGISTRY);
                steps.add(Action.INVALIDATE_SESSIONS_AND_CACHES);
            }
        }

        // If investigation confirms plaintext key material may have left
        // custody, escalate to evaluate DEK re-encryption scope.
        // Never infer data classification or invoke crypto automatically.
        if (incident.confirmedPlaintextExposure()
                && (incident.kind() == ExposureKind.KMS_CREDENTIAL
                    || incident.kind() == ExposureKind.WRAPPED_DEK_ONLY)) {
            steps.add(Action.ROTATE_KEY_MATERIAL);
            steps.add(Action.ASSESS_DEK_REENCRYPTION);
            steps.add(Action.ASSESS_WRAPPED_DEK_DEPENDENCIES);
        }

        return new ResponsePlan(
                incident.incidentRef(),
                incident.keyRef(),
                Set.copyOf(steps));
    }

    public static void main(String[] args) {
        Incident exposedDek = new Incident(
                "INC-2026-KEY-041",
                "billing-dek-family-A",
                "tenant-A",
                ExposureKind.RAW_DEK,
                true);

        Incident wrongJwks = new Incident(
                "INC-2026-KEY-042",
                "payment-signing-public-s2",
                "payments",
                ExposureKind.WRONG_PUBLIC_KEY_TRUST,
                false);

        System.out.println(plan(exposedDek));
        System.out.println(plan(wrongJwks));

        // Prints references and action enums only. In production:
        // mapping to automation must validate roles, scope, policy
        // version, key state, dependencies, and real approvals.
    }

    private WrongKeyDistributionResponseDemo() {}
}
~~~

### 14.1. What the Example Demonstrates

1. **Classification precedes action:** `RAW_DEK` triggers re-encryption evaluation, whereas `WRONG_PUBLIC_KEY_TRUST` triggers rebuilding the trust registry.
2. **Access revocation does not substitute for rotation:** a plan including `REVOKE_ACCESS` does not imply an exposed secret is safe again.
3. **No automatic irreversible calls:** the code never invokes KMS `Delete` or exports key material.
4. **Zero secret logging:** output prints only incident/key/tenant references and action enums.
5. **Independent approval required:** the response plan is a **proposal for review**, not an autonomous command.
6. **No over-reaction on wrapped DEKs:** DEK re-encryption is escalated only when investigation confirms plaintext exposure.
7. **Testable logic:** each exposure kind produces a deterministic action set verifiable against policy.

### 14.2. Important Limitations

- `Incident` does not authenticate its caller; **an attacker must never be able to submit payloads that auto-disable keys**.
- `confirmedPlaintextExposure` is merely illustrative metadata and must come from **verified evidence and authorized responders**.
- **DEKs, KEKs, and signing keys** vary in actual usage; this taxonomy cannot replace a full key inventory.
- Contains no real token/session revocation, KMS adapters, transactions, retries, durable audits, concurrency, or recovery drills.
- `Set.copyOf` preserves no execution order; **runbooks must define dependencies and sequencing**.
- Implements no **quorum, approval signatures, RBAC, least privilege**, or incident severity tiering.
- No single enum can decide breach-notification or legal-hold requirements.
- Never log key IDs or tenant IDs unchecked if they contain PII; use **opaque references** as shown.

**Important:** Never implement cryptographic operations inside an incident planner. Key rotation and re-encryption must use **KMS/HSM and standard AEAD libraries** under an independently tested workflow.

## 15. Reversible Migration Without Re-Trusting Compromised Keys

A key replacement plan needs **read compatibility** and **atomic metadata updates**, while preventing **security rollback**.

### 15.1. For Envelope-Encrypted Data

~~~mermaid
flowchart TD
    PLAN["Verify DEK/KEK and affected data"] --> NEW["Create successor DEK/KEK per policy"]
    NEW --> SWITCH["Route new writes to new key"]
    SWITCH --> MIGRATE["Migrate/re-encrypt/re-wrap per compromise kind"]
    MIGRATE --> CAS["Atomically CAS ciphertext + wrapped DEK + references"]
    CAS --> VERIFY["Verify AEAD tags, tenant permissions, consistency"]
    VERIFY --> BACKUP["Reconcile snapshots, archives, and DR"]
    BACKUP --> DECIDE{"Old key still has dependencies/retention?"}
    DECIDE -->|Yes| PROTECT["Restrict old read path, block writes, manage recovery"]
    DECIDE -->|No| RETIRE["Retire/disable with approval"]
    RETIRE --> DESTROY["Destroy per policy and evidence"]
~~~

If the **DEK was exposed**, migration must **re-encrypt with a new DEK**. If only the KEK changed and the DEK is verified uncompromised, re-wrapping may suffice. If a signing key was compromised, the core work is **trust and signatures**, not ciphertexts.

### 15.2. Why Is CAS Needed?

When online writers and migration workers update the same record concurrently, a worker might:

- Read an old ciphertext encrypted under DEK-A.
- Meanwhile, another writer updates the record to DEK-B and ciphertext-B.
- The first worker overwrites the wrapped DEK back to DEK-A without checking the record revision.

Result: metadata, wrapped DEK, and ciphertext become **inconsistent**, causing decryption failures. Use **compare-and-swap** (revision/version), update the exact field group atomically, and retry idempotently against current state.

### 15.3. Never Blindly Retry KMS Errors

| Error | Correct handling |
|---|---|
| **AccessDenied** | Check IAM/policy; never fall back to a hard-coded key. |
| **Context mismatch** | Verify tenant/object/purpose and original encryption context; never brute-force keys. |
| **GCM tag invalid** | Reject plaintext, investigate integrity failure, never bypass tag verification. |
| **KMS timeout/throttling** | Bounded retry with backoff and idempotency. |
| **Old key disabled** | Consult recovery/trust policy; never silently re-enable a compromised key. |
| **DB conflict** | Re-read revision and key lineage; never overwrite blindly. |
| **Missing key material** | Locate provider recovery/backup path; never generate a random key expecting it to decrypt old data. |

**Never buy “uptime” by disabling security controls.** Availability must rest on pre-engineered, controlled DR and caching mechanisms, never hard-coded fallback secrets.

## 16. Backup/DR and Key Lifecycle After Misdistribution

Backups may hold:

- Wrapped DEKs under old KEKs.
- Old ciphertexts and AEAD nonces/tags.
- Pre-revocation certificate or public-key trust stores.
- Stale key registry or alias state.
- KMS/HSM backup/recovery blobs.
- Misconfigured application settings or IAM policies.
- Logs containing leaked raw keys.

**Restoring an older snapshot can reintroduce the exact flaw you just fixed.** Recovery runbooks must **reconcile against current revocation state and current IAM/trust policies**, never restoring verbatim a trust store that accepted an attacker key.

### 16.1. RPO/RTO and Dependency Versions

- **RPO:** acceptable state loss window after an incident.
- **RTO:** target time to restore service operation.
- **Key-version coverage:** do backups at the recovery point retain the wrapped DEKs and decryption path through matching KEKs?
- **Revocation freshness:** post-restore, does the system know which keys/credentials were **revoked after the snapshot**?
- **Cryptographic recovery testing:** test-restore an authorized dataset and verify AES-GCM tags and access control.

**A snapshot containing ciphertexts without a DEK/KEK recovery path does not provide recoverability.** Conversely, restoring revoked key state can reopen acceptance of forged signatures.

### 16.2. Crypto-Shredding: Claims Must Be Conditional

Crypto-shredding is meaningful only when **every decryption path within the defined scope** is eliminated. If a raw DEK was sent to an unauthorized party, **you cannot guarantee the attacker deleted their copy**.

Therefore, never claim “all copies crypto-shredded” solely from calling `DestroyKey` on a KMS object. Distinguish:

- Key destroyed within **organizationally controlled domains** per provider evidence.
- Copies across **backups, escrow, replicas, logs, and caches** remediated per policy.
- Unauthorized recipient **may still hold uncontrolled copies**, documented explicitly as residual risk.

## 17. Incident Auditing and Communication

Audits must be **complete enough to reconstruct timelines without leaking the secret a second time**.

### 17.1. Suggested Event Shape

~~~json
{
  "eventType": "KEY_DISTRIBUTION_INCIDENT",
  "incidentRef": "INC-2026-KEY-041",
  "sourceServiceRef": "billing-service",
  "recipientRef": "unexpected-workload",
  "keyRef": "billing-dek-family-A",
  "keyUsage": "DATA_ENCRYPTION",
  "exposureClass": "RAW_DEK",
  "containmentState": "IN_PROGRESS",
  "policyVersion": "key-distribution-policy-v5",
  "result": "REQUIRES_ROTATION_ASSESSMENT",
  "correlationId": "opaque-event-id"
}
~~~

This is an **illustrative metadata sample**, not real incident evidence. Never log DEKs, KEKs, private keys, credentials, full KMS responses, HSM shares, plaintext data, or secret-bearing ticket contents.

### 17.2. Audit Sources to Reconcile

| Source | Question |
|---|---|
| **Application audit** | Which caller was allowed or denied for which tenant/object? |
| **KMS provider audit** | Which principal invoked Sign/Decrypt/Unwrap/GenerateDataKey on which key? |
| **IAM change history** | Who created roles/grants, altered policies, or expanded trust? |
| **PKI/key registry logs** | Which public keys/certificates were issued, revoked, or remapped? |
| **CI/CD/artifact logs** | Did secrets enter any build job, container image, or release? |
| **Log/APM/SIEM export inventory** | Do copies of keys/credentials sit in log pipelines or archives? |
| **Data access logs** | Which ciphertexts or plaintexts were read, exported, or exfiltrated? |
| **Backup/DR records** | Which snapshots and recovery paths still depend on old keys? |

**Absence of KMS `Decrypt` logs does not prove a key stayed safe** if a raw DEK was copied over another channel. Conversely, a **`KMS Decrypt SUCCESS`** does not prove the end user was authorized for the data; correlate with application authorization logs.

### 17.3. Communication and Approvals

Organizations should define:

- Who may view **key names, tenants, resources, and incident severity**.
- Who approves rotation, revocation, disabling, or destruction per impact tier.
- When data owners, customers, vendors, or legal counsel must be notified under applicable obligations.
- How **incident evidence** is protected and how access to leaked logs/copies is restricted.
- Closure criteria and how **residual risk** is formally recorded.

**Never email or send the leaked key to counterparties so they can “confirm which key it was.”** Share only classified identifiers, evidence references, and required actions.

## 18. Verification Tests Confirming Revocation Took Effect

An incident is not closed just because a ticket reads “rotated successfully.” Execute negative tests and validate **actual runtime paths**.

| Test | Expected result |
|---|---|
| Wrong principal continues calling KMS Sign/Decrypt | Rejected once policy/session revocation takes effect. |
| Revoked token/credential | Cannot open new sessions; existing sessions handled per provider rules. |
| Tenant B service attempts to read tenant A invoice | Application authorization rejects **before calling KMS**. |
| Misdistributed old DEK | New writes no longer use old DEK; scoped data migrated. |
| Tampered wrapped DEK or metadata | KMS integrity/context check or AES-GCM AAD/tag rejects it. |
| Retired KEK v3 | Cannot wrap new DEKs under v3; historical read path obeys policy. |
| Revoked private signing key S1 | Verifiers reject new signatures per trust policy. |
| Attacker public key in old registry | New trust store rejects it; manifest rollback rejected. |
| Verifier cache predating revocation | Cache invalidated or expired per approved strategy. |
| TLS client receives mismatched hostname certificate | Connection rejected; no trust-all fallback. |
| Retired PSK/HMAC secret | Peers accept the new secret and reject old tokens/MACs outside the bounded window. |
| Pre-incident DR snapshot restore | Does not resurrect revoked IAM/trust/key states; legitimate data stays readable. |
| CI/CD and observability | No raw keys or credentials written into logs or artifacts. |
| Concurrent migration | No version mismatch overwriting ciphertext/wrapped DEK; CAS succeeds. |
| Audit trail | Timeline and approvals reconcile completely with zero raw secrets logged. |

### 18.1. Confirming “Done” Across Three Layers

1. **Containment:** the misdistribution path is blocked; erroneous principals, sessions, grants, and trust bindings are empirically verified ineffective.
2. **Recovery:** successor keys/trust are live; legitimate decryption/verification works and meets approved operational targets.
3. **Residual risk:** historical data/signatures, logs, backups, uncontrolled external copies, and notification obligations are assessed and documented.

Until all three layers are satisfied, never declare the incident “has no remaining impact.”

## 19. Practical Scenarios: Payment, Ledger, and Billing

A payment platform operates:

- **Billing Service:** AES-GCM encrypts invoices with DEKs; KMS/HSM holds KEKs.
- **Payment Service:** signs payment events in KMS/HSM using Ed25519.
- **Ledger Service:** verifies signatures via a trusted key registry/JWKS, validating issuer, audience, tenant, and replay protection.

### 19.1. Incident A – Billing Misissues a Raw DEK to Another Tenant

A buggy migration job reads `tenantRef` from an unverified request field, causing **tenant A's DEK** to be returned to tenant B's workload.

Response steps:

1. Block the endpoint/job and isolate the affected principal or cache.
2. Identify **DEK IDs, record IDs, ciphertexts, and backups** protected under that DEK.
3. Inspect KMS/API audits and logs to determine who may have received raw DEKs and ciphertexts.
4. Generate successor DEKs, switch new writes, and migrate/re-encrypt affected records.
5. Reconcile AAD/context metadata, wrapped DEKs, and tenant A/B read permissions.
6. Test that tenant B can no longer retrieve tenant A's DEKs or records; heighten monitoring.
7. Never claim secrecy was restored for plaintexts that could have been read prior to rotation.

**An IAM fix alone is necessary but insufficient** once a raw DEK leaves the application boundary.

### 19.2. Incident B – Payment Private Key S1 Packaged Into a Build Artifact

A release artifact includes **private signing key S1** as an extractable PEM file. Unauthorized groups accessed the artifact.

Response steps:

1. Halt new Sign operations under S1 and apply emergency control policy.
2. Provision S2 inside KMS/HSM, publishing only its **public key** to verifiers over the proper trust path.
3. Update Ledger trust; never unconditionally trust S1 for new events.
4. Inspect signed events within the exposure window and validate business records and idempotency.
5. Audit artifact repositories, caches, and distributed copies.
6. Revoke/manage S1 and remediate root cause so private keys can never enter build artifacts again.

**You cannot recall every downloaded build artifact.** Consequently, **revocation and historical transaction review**—not just deleting the PEM in a new commit—are the core of the response.

### 19.3. Incident C – Ledger Trusts an Attacker's Public Key

A cache or JWKS mapping is altered so `kid=S2` resolves to an attacker's public key. Ledger may have accepted forged events whose signatures verified under that key.

Response steps:

1. Isolate the compromised registry/cache source and block fetching keys from uncontrolled URLs.
2. Restore correct issuer, trust anchor, algorithm, and key usage; enforce monotonic versions and revocation.
3. Audit accepted events by **key fingerprint/trust entry and timestamp**.
4. For financial events, re-verify business authorization, replay protection, and idempotency.
5. Fix the distribution channel and perform security review; do not falsely assume Payment's real private key was compromised.

**Common thread:** All three scenarios involve “misdistribution,” yet **responses diverge** because the affected asset and trust boundary differ in each case.

## 20. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Only revoking IAM after raw DEK exposure | Unauthorized recipient may still hold the DEK. | DEK rotation/re-encryption and past-data impact assessment. |
| Equating a wrapped DEK with a raw DEK | Misjudges severity or triggers unwarranted broad disruption. | Classify the blob, wrap context, unwrap access, and evidence. |
| Assuming non-exportable KMS keys cannot be abused | Principal with Sign/Decrypt rights can still sign or read data. | Revoke rights, investigate provider audits and scope. |
| Re-wrapping a compromised DEK | Old ciphertexts remain decryptable with the exposed DEK. | Replace the DEK when exposed and re-encrypt. |
| Destroying a KEK immediately | Destroys archive/snapshot readability while leaving attacker copies intact. | Dependency inventory, recovery plan, formal approval. |
| Failing to update verifier trust after private key compromise | Attacker keeps producing accepted signatures. | Rotate signer and update/revoke at verifiers. |
| Treating a valid signature as an authorized event | Forged or replayed events pass `Verify`. | Enforce issuer, audience, tenant, authorization, and idempotency. |
| Fetching public keys blindly from token/JWKS URLs | Accepts attacker keys. | Issuer allowlists/trust anchors, strict identity binding. |
| Skipping anti-rollback on trust stores | Old manifests/certs/keys can reappear. | Monotonic versions, revocation state, atomic updates. |
| Fixing one API while ignoring CI, logs, or backups | Raw secrets persist across secondary copies. | Trace the full distribution chain and enforce retention cleanup. |
| Granting `kms:*` for rapid recovery | Introduces excessive privileges, deletion, or tampering risks. | Least privilege, scoped break-glass, and auditing. |
| Forgetting live sessions or tokens | Permissions look revoked on paper while access continues. | Verify policy propagation and invalidate sessions/caches. |
| Using KMS key aliases as material versions | Resolves wrong keys during rotation or restore. | Track immutable key IDs, versions, lineage, and metadata. |
| Updating `keyVersion` metadata without changing ciphertexts | Metadata and key material drift out of sync. | Atomic re-encryption or rewrap matched to the operation. |
| Bypassing AES-GCM tag checks for “temporary reads” | Accepts tampered data, breaking integrity. | Fail closed with proper AAD, nonce, and tag verification. |
| Relying exclusively on KMS logs | Hides whether end users were authorized for the data. | Correlate application authorization with provider audits. |
| Re-enabling revoked signing keys during DR restore | Reopens event forgery vectors. | Reconcile restores against current trust/revocation state. |
| Treating every leaked public key as a secret leak | Confuses priorities and causes unnecessary downtime. | Separate key material confidentiality from trust binding. |
| Failing to test DR before key destruction | Permanently breaks historical data recovery. | Run restore drills using exact key versions. |
| Closing an incident right after rotation | Leaves prior exposed data or forged signatures unaddressed. | Complete residual-risk review and post-incident review. |

## 21. Checklist for Post-Misdistribution Remediation

1. **Identify:** Was the misissued item a secret key, public key, wrapped DEK, credential, or KMS capability?
2. **Scope:** Are key ID/version, usage, tenant, issuer/recipient, and environment verified from trusted sources?
3. **Timeline:** Are the misdistribution window, detection time, and policy update timestamps established?
4. **Containment:** Is the faulty distribution path stopped and further reading/copying blocked?
5. **Credentials:** Were grants, active sessions, caches, and tokens invalidated per provider behavior?
6. **Material exposure:** Did raw DEK, KEK, private key, PSK, or seed bytes leave custody?
7. **Operations:** Have `Sign`/`Decrypt`/`Unwrap`/`GenerateDataKey` audit logs been inspected?
8. **Data dependencies:** Are affected ciphertexts, wrapped DEKs, archives/backups, and consumers inventoried?
9. **DEK compromise:** Is a fresh DEK and re-encryption required instead of a simple re-wrap?
10. **KEK compromise:** Is the set of unwrappable DEKs and exposed backups fully mapped?
11. **Signing compromise:** Is old signing blocked, S2 issued, and verifier trust updated?
12. **Trust misbinding:** Are issuer, audience, key usage, algorithm, revocation, and anti-rollback enforced?
13. **IAM:** Are per-tenant/per-object app authorization and KMS policies independently verified?
14. **Migration:** Are new writes/Signs routed to successors with atomic updates and CAS?
15. **Cryptography:** Do AES-GCM nonces/tags/AAD, signatures, and key schedules remain valid after migration?
16. **Recovery:** Are DR snapshots reconciled against key versions and current revocation state?
17. **Destruction:** Were approvals and dependency checks completed before any irreversible action?
18. **Auditing:** Are timelines, actors, reason codes, policy versions, and correlation IDs recorded without raw secrets?
19. **Negative tests:** Are wrong principals/tenants, old keys, stale trust entries, and revoked credentials rejected?
20. **Residual risk:** Is the scope of potentially read data or forged signatures formally documented?
21. **Prevention:** Is the root cause fixed in code, KMS policy, registry, CI/logging, or distribution workflows?
22. **Ownership:** Have the incident commander, Security, data owners, and consumers signed off on closure criteria?

## 22. Self-Check Questions

1. How does “revoking KMS permissions” differ from “revoking a secret someone has already learned”?
2. Why does deleting a message containing a DEK fail to guarantee the key is secret again?
3. When only a public key is mistakenly added to a trust store, does that imply a real private key was exposed?
4. How do DEKs and KEKs differ in blast radius when misdistributed?
5. Why does re-wrapping a DEK under a new KEK fail to remediate a DEK compromise?
6. If a raw KEK leaks, why must you inspect all associated wrapped DEKs and backups?
7. How can a non-exportable KMS key still be abused without exporting the private key?
8. When a workload calls `DecryptDataKey` without authorization, what evidence identifies the exposed DEKs and plaintext data?
9. Why does an S1 signature still pass mathematical `Verify` after private key S1 is revoked?
10. What must change on the Ledger side when Payment's signing key is compromised?
11. Why is blocking a key on the signer alone insufficient without updating verifier trust?
12. When a JWKS mapping is swapped, why does checking `kid` not prove the issuer?
13. In multi-tenant systems, why does KMS IAM success not prove the end user was allowed to read the data?
14. If a wrapped DEK is sent to the wrong tenant who cannot unwrap it, how should risk be assessed?
15. If a PSK/HMAC secret is misissued, why must both legitimate parties update to a new shared secret?
16. Why must active sessions, resumption tickets, or tokens be invalidated after revoking an identity?
17. What risk does a snapshot created before a revocation date pose during DR restore?
18. Why is CAS critical when re-encryption runs concurrently with live service traffic?
19. If KMS returns `AccessDenied` after revocation, is falling back to a static raw AES key acceptable?
20. Which audit metadata suffices for investigations without logging DEKs, KEKs, or private keys?
21. Why does destroying a KEK not prove every DEK copy was crypto-shredded?
22. What criteria prove containment, recovery, and residual-risk review are complete?

**Remember:** **Revocation after misdistribution** is an **asset- and trust-boundary-driven incident response process**, not a generic `Revoke` button. You must **block the faulty issuance path, preserve evidence, revoke permissions and sessions, evaluate raw key exposure, rotate/re-encrypt or repair trust appropriately, reconcile KMS/HSM and application authorization, verify backups/DR, and maintain audit logs**. Once a secret leaves the trusted domain, an unauthorized recipient cannot be forced to forget it; the realistic goal is to **halt further misuse, reduce future risk, assess historical impact, and restore the key lifecycle with verifiable evidence**.
