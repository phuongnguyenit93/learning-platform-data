# Revoke Key

## 1. What is Revoke Key?

**Revoke key** is the act of **withdrawing one or more authorizations associated with a cryptographic key**—for example, barring a principal from continuing to use a key, barring a key from creating new ciphertexts or signatures, ceasing to trust a public verification key, or completely blocking cryptographic operations on a key resource. The exact scope and effect must be defined according to **key type, protocol, provider, data state, and security objective**.

There is no single `Revoke` button with the same meaning across an **AES DEK, KMS KEK, RSA/Ed25519 signing key, HMAC secret, X.509 certificate, JWT access token, and workload credential**. Even the same “key leaked” event can demand different actions:

- Revoking a **KMS grant** can stop a principal from calling `Decrypt`, yet does not erase raw DEKs already in memory.
- Disabling a **KMS key** can block provider crypto APIs, yet does not transform existing ciphertexts into new ones.
- Revoking an **X.509 certificate** can cause relying parties to reject it per policy and the revocation information they actually check; the certificate still exists as bytes.
- If a **private signing key** leaks, an attacker can forge signatures; destroying the HSM copy does not delete key bytes the attacker copied, nor does it make earlier signatures mathematically invalid.
- If an **AES KEK** leaks, wrapped DEKs under that KEK may be at risk; merely switching an alias or revoking one IAM principal cannot revoke exfiltrated material.

This lesson belongs to the **Revocation and compromise** chapter in module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The module spans the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction**, together with symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing to protect keys in real systems.

### 1.1. Opening scenario

An invoicing system stores:

```text
Invoice A:
  AES-GCM payload ciphertext
  + wrapped DEK encrypted under KEK v3
  + key reference/version
  + nonce/tag/AAD context

Key registry:
  KEK v3 = ACTIVE
  KEK v4 = prepared, not yet active

Incident:
  invoice-reader credential compromised;
  attacker can call KMS Unwrap with v3.
```

Operations says “**revoke v3 now**.” Yet we must specify what is being revoked:

1. **Compromised principal:** revoke its credentials and grants, without necessarily destroying KEK v3.
2. **New-use capability:** stop v3 for new `Wrap` and cut writers over to v4.
3. **Historical data:** if v3's key material remains safe and policy allows, trusted readers may still need `Unwrap` on v3 for old invoices.
4. **If raw KEK v3 leaked:** the risk scope differs; assess wrapped DEKs, ciphertexts, backups, and potential rewrap/re-encryption.
5. **If a raw DEK leaked:** rewrapping under v4 does not recover confidentiality of the old DEK.

**Proper revocation** starts by classifying *what lost trust*, not by issuing a random delete-key command.

### 1.2. Learning objectives

After this lesson, you can:

1. Distinguish **revoke grant, deny operation, disable key, rotate key, revoke certificate/trust, destroy material, and crypto-erasure**.
2. Scope incidents across **raw key exfiltration, credential compromise, API capability abuse, policy misconfiguration, algorithm weakness, and key/issuer distrust**.
3. Design a state machine and **fail-closed** policy when a key is revoked; separate **originator-use** from **recipient-use**.
4. Execute **KMS/HSM key** revocation respecting IAM, versions, tenants, purposes, approvals, and DR obligations.
5. Understand revocation effects on **AES DEKs/KEKs, envelope encryption, HMAC, signing keys, JWT/JWS, X.509/PKI, KEM, and workload credentials**.
6. Manage effective revocation time, propagation delays, key caches, active sessions, distributed services, and race conditions.
7. Plan **rotation, rewrap, re-encrypt, trust rollover, token/session revocation, backup/restore, data retention, and destruction**.
8. Write a **Java 17** example simulating a registry with `ACTIVE`/`DECRYPT_ONLY`/`REVOKED` keys and AES-GCM encryption, including pre/post-revoke negative tests.
9. Collect **audit evidence**, detect post-revocation key usage, and avoid leaking key existence to attackers.
10. Apply a **test matrix, incident runbook, and production checklist** for safe, demonstrable revocation.

## 2. Precise language: revoke what, where, and by whom?

Separate five targets commonly lumped together as “key.”

| Target | Example | Appropriate “revoke” action | What that action does **not** guarantee |
| --- | --- | --- | --- |
| **Key-use permission** | `invoice-reader` has `kms:Decrypt` | Remove/deny grant/IAM, revoke access token/session | Raw keys or plaintexts already taken do not vanish |
| **Key resource/operation** | KMS KEK `invoice-kek:v3` | Disable key, deny Wrap/Unwrap/Sign at provider, change state/policy | All material copies outside provider are deleted |
| **Trust in public verification material** | CA cert, signer public key, `kid` | Revoke certificate, distrust issuer/key, update trust store/JWKS | Old signatures become mathematically invalid |
| **Secret material** | Raw AES DEK, HMAC secret, exported private key | Rotate, cease use, zeroize/destroy controlled copies | Copies taken by attacker disappear |
| **Encrypted data dependency** | Wrapped DEK and ciphertext using v3 | Rewrap/re-encrypt/migrate, or conditionally retain legacy decrypt | Changing one metadata field turns into fresh encryption |

### 2.1. Revoke differs from rotate, disable, delete, and destroy

- **Revoke access:** withdraws a principal's permissions; can take effect rapidly at IAM/broker subject to propagation limits.
- **Retire for new use:** key may no longer create new ciphertexts, MACs, or signatures, while historical reads/verifications may remain permitted.
- **Disable key:** blocks operations at the provider per its API/state; often re-enableable if permissions allow.
- **Rotate key:** provisions new material/version and switches new-use; does not automatically replace old ciphertexts/signatures.
- **Revoke trust:** verifiers stop accepting a credential/certificate/issuer/key per policy.
- **Schedule delete/destroy:** initiates destruction workflow; may have a waiting period and controlled cancellation rights.
- **Destroy/zeroize:** removes material within a given scope; can make data permanently undecryptable.
- **Crypto-erasure:** expectation that ciphertexts become undecryptable because **every path to obtain required key material within the evaluated scope** has been eliminated; this requires far more evidence than deleting an alias.

Do not use these terms interchangeably in tickets or audits, because each **changes risk and recoverability differently**.

### 2.2. Access permissions, material, and trust are three independent axes

```mermaid
flowchart TD
    I["Authenticated principal"] --> P["IAM / key policy / grant"]
    P --> K["KMS / HSM key operation"]
    K --> M["Material under provider custody"]
    O["Stored ciphertext / wrapped DEK"] --> K
    T["Verifier / trust store / PKI"] --> V["Accept signature / credential?"]
    R1["Revoke principal"] -.-> P
    R2["Disable key operation"] -.-> K
    R3["Distrust signing public key"] -.-> T
    R4["Destroy key material"] -.-> M
    R5["Migrate encrypted data"] -.-> O
```

A system may **block IAM permissions** yet still need to **trust historical signatures**, or **distrust a public signer** without touching a KEK protecting the database. Revocation actions must state the exact **enforcement path**.

## 3. Threat model: which events require revocation?

Start with evidence and scope rather than guessing the entire key leaked.

### 3.1. Compromise categories

| Event | Attacker capability | Initial response | Additional investigation |
| --- | --- | --- | --- |
| **IAM/service-account token leaked** | Call APIs permitted to the principal | Revoke credential/session, tighten IAM | Operation logs, accessed data, long-lived grants |
| **mTLS client private key leaked** | Impersonate workload if other conditions hold | Revoke/replace cert or identity mapping | Active connections, backend authorization |
| **Raw DEK leaked** | Decrypt corresponding ciphertexts if data obtained | Isolate use, generate fresh DEK, assess re-encrypt | Object/batch/backup scope, data exfiltration |
| **Raw KEK leaked** | Unwrap matching DEKs if wrapped blobs obtained | Stop new use, provision clean KEK | Wrapped DEK inventory, DEK exposure, copies |
| **HSM Sign API abused** | Create valid signatures without exporting private key | Revoke Sign grant/credential, block content | Signed artifacts/tokens, trust/revocation |
| **HMAC shared secret leaked** | Create valid MACs, forge webhooks/tokens | Rotate secret, revoke verifier acceptance | Replays, forged messages, overlap window |
| **Private signing key exfiltrated** | Forge signatures outside HSM | Stop signing, distrust/revoke per trust model | Issued signatures, timestamps, relying parties |
| **Public-key registry substituted** | Redirect Encrypt/Verify to wrong key | Restore trust anchor, revoke untrusted mapping | Mis-encrypted ciphertexts, forged verifications |
| **KMS policy wrong scope** | Principal uses another tenant's key | Deny grant/fix broker, audit | Cross-tenant objects, provider logs |
| **Key algorithm/strength broken** | Mathematical security degraded | Stop using key/suite, migrate | Exposure model, data retention |
| **Orphaned/unowned key** | Unmonitored key / overly broad grants | Temporarily block new use per policy | Owner, dependencies, approvals |

### 3.2. Compromise does not automatically mean material exfiltration

An attacker authorized to call `KMS Decrypt` does not necessarily know the **raw KEK**. Yet they may have received **plaintext DEKs** from the API and decrypted data.

Conversely, an **exposed raw KEK** allows unwrapping DEKs outside KMS if the attacker has sufficient data, even after all IAM grants are revoked. Therefore distinguish:

```text
A. Unauthorized capability / grant abuse
B. Raw material exfiltration
C. Algorithm/protocol compromise
D. Trust decision compromise
E. Accidental key loss / unavailable key
```

Each branch differs in **recovery, revocation effectiveness, incident severity, and data requiring migration**.

### 3.3. Mandatory scoping questions

1. Which key ID/version, tenant/environment/purpose?
2. Was material actually copied, or is there only evidence of API calls?
3. Which **ciphertexts/wrapped DEKs/plaintexts** did the attacker obtain?
4. Which principal was compromised, and did it hold `Sign/Decrypt/Unwrap/Export/Destroy` permissions?
5. Across how many systems/regions is the key used; are there BYOK/imported/escrow copies?
6. Are there cold backups, archives, queues, offline clients, and external partners depending on it?
7. Are other keys **derived from the same master**, reusing material, or used across protocols?
8. What legal, customer, partner notifications or trust revocations are required on what timeline?
9. Is audit evidence complete, or are there log gaps?
10. Which operations can stop **immediately without data loss** and which must wait for approved recovery?

## 4. Designing a state machine for key revocation

Not every KMS has a native `REVOKED` state. Separate **logical policy state in the application** from **provider key state**.

### 4.1. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Active: Provision + approve
    Active --> DecryptOnly: Planned new-use retirement
    Active --> Revoked: Emergency revoke
    DecryptOnly --> Revoked: Compromise / trust revoked
    Active --> Suspended: Operational hold
    Suspended --> Active: Approved re-enable
    Suspended --> Revoked: Incident confirms compromise
    DecryptOnly --> PendingDestroy: Dependencies cleared
    Revoked --> PendingDestroy: Approved destruction preflight
    PendingDestroy --> Destroyed: Provider completes deletion
    Destroyed --> [*]
```

This is a **logical state machine, not a provider API**. Here “Revoked” means **forbidding all key operations on the normal path**; a recovery path may only open through a **separate process**. Another state like `DECRYPT_ONLY` fits **planned retirement of new use**, not an emergency compromise.

### 4.2. Operation matrix by state

| Logical state | New Encrypt/Wrap/Sign | Historical Decrypt/Unwrap | Verify signature / trust | Behavior |
| --- | --- | --- | --- | --- |
| `ACTIVE` | ALLOW per IAM | ALLOW per IAM and business authorization | Per trusted issuer/key policy | Normal operation |
| `DECRYPT_ONLY` | **DENY** | Conditionally ALLOW | Can continue Verify | Planned rotation |
| `SUSPENDED` | DENY | DENY on normal path | Policy-dependent | Paused, investigating |
| `REVOKED` | **DENY** | **DENY normal path** | Typically distrusted or handled separately per incident | Emergency security event |
| `PENDING_DESTROY` | DENY | Provider-dependent, may DENY | Policy-dependent | Awaiting destruction |
| `DESTROYED` | DENY | Impossible if material truly lost | Public verification material may still remain | Post-destruction |

### 4.3. Revocation effective time and propagation

A revocation event must record:

- `requestedAt`: when requested.
- `approvedAt`: when approved by an authorized party.
- `effectiveAt`: when policy begins denying **under the ideal model**.
- `enforcedAt` per service/provider: when execution actually took effect.
- `observedLastUse`: last key use observed in logs.
- `propagationDeadline`/`maxStaleness`: acceptable synchronization lag.
- `revocationEpoch`: monotonically increasing generation for checking stale writers/permissions.
- `evidenceRefs`: links to tickets/operations/audits without secrets.

**A timestamp in a database does not block key usage** if processes still cache policies, tokens, sessions, or raw DEKs. Enforce at operation execution points and verify effectiveness.

### 4.4. Never automatically roll back from REVOKED to ACTIVE

If a key was revoked for **suspected compromise**, recovery requires the incident owner, evidence review, multi-party approval, and verification that material did not leak.

If raw key exfiltration is confirmed, **never reuse that key for new cryptographic protections** merely because an `enable` command succeeds. Provision a fresh key and migrate per scope. Restoring availability from backups must follow policy, never reactivating a compromised secret as a silent fallback.

## 5. Operation-scoped revocation: key-use restrictions must be enforced for real

### 5.1. Revoke `Encrypt/Wrap` while continuing `Decrypt/Unwrap`

This is **planned retirement**, often called `DECRYPT_ONLY` or `recipient-use only`. Example:

```text
KEK v3:
  2026-01 ... 2026-11-28: Wrap + Unwrap
  after cutover:             Historical Unwrap permitted
  after retention clearance: consider Destroy

KEK v4:
  after cutover:             New Wrap + permitted Unwrap
```

- New writers must not create wrapped DEKs under v3.
- Readers can open historical wrapped DEKs under v3 when properly authorized.
- Do not delete v3 immediately just because v4 is active.
- Only encrypt new data with keys authorized for originator use.
- If v3 is actually compromised, **recipient-use policy must be reassessed**: never leave it broadly open just to avoid an outage.

### 5.2. Revoke `Decrypt/Unwrap`

Revoking Decrypt can apply when:

- A reader principal is compromised.
- A tenant revokes SaaS permission to use a CMEK.
- A key is suspected leaked or misused.
- A legal/business policy requires halting data access.

Distinguish:

1. **Revoke one principal:** key remains intact and other trusted principals can Unwrap.
2. **Revoke all grants on resource:** blocks most provider usage, yet check key policies/admin/cross-account grants.
3. **Disable key resource:** blocks operations per provider contract.
4. **Destroy key material:** can render data permanently undecryptable; should never be the first reflex action.

Never delete backups or old keys before clarifying **data retention, disaster recovery, and obligations**.

### 5.3. Revoke `Sign`

If signing credentials or private keys leak:

- Stop issuing new signatures with that signer.
- Revoke grants/certificates/trust per protocol.
- Assess issued signatures, JWTs, release artifacts, and consumer caches.
- Rotate the signer and distribute the new public verification key via a trusted source.
- Never merely change `kid` or delete the private key file from a repository.

### 5.4. Revoke `GenerateMac` / HMAC shared secret

With HMAC, any party knowing the raw shared secret can **generate MACs** even if the application intended Verify-only. Therefore:

- Revoking an API permission is only strongly meaningful when the key is **non-exportable and the provider enforces operation restrictions**.
- If the raw secret reached multiple services, revocation must include **secret rotation and updating verification acceptance** at consumers.
- If an overlap window exists for in-flight webhooks, bound its duration, `kid`/version, replay protection, and audit.
- A valid HMAC does not prove a message is fresh; use timestamps/nonces/event IDs/idempotency where protocol requires.

### 5.5. Revoke private KEM/decapsulation key

If a private decapsulation key leaks, wrapped/encapsulated shared secrets and protocol ciphertexts may be at risk. Stop new use, provision a fresh key pair, distribute authenticated public keys, assess legacy encapsulated data/handshakes, and review the protocol key schedule.

**Successful KEM decapsulation does not authenticate the sender**, and revocation cannot fix an unauthenticated protocol.

## 6. Controls when revoking at KMS/HSM

### 6.1. Distinguish grant, key policy, and key state

KMS/HSMs may provide multiple layers:

- **Identity policy:** which API actions may a principal invoke?
- **Key resource policy/grants:** who has permissions on a specific key resource?
- **Key type/usage attributes:** key dedicated to Encrypt/Decrypt/Sign/Unwrap per provider capabilities.
- **Provider key state:** Enabled/Disabled/PendingDeletion or custom state.
- **Workload authentication:** credentials, tokens, mTLS identities.
- **Broker policy:** maps caller/tenant/object → exact key/operation.

Never assume revoking one **IAM role attachment** closes all access paths: grants, key-policy delegations, cached sessions, other service principals, cross-account capabilities, or direct SDK calls may exist.

### 6.2. Provider-agnostic KMS workflow

```mermaid
sequenceDiagram
    participant IR as Incident owner
    participant IAM as IAM/control plane
    participant R as Trusted key registry
    participant K as KMS/HSM
    participant S as Application/broker
    IR->>IAM: Revoke compromised grants/credentials
    IAM-->>IR: Operation IDs + response
    IR->>R: Mark affected key/usage REVOKED + epoch
    R-->>S: Invalidate/update key policy
    IR->>K: Disable/deny key operations if approved
    K-->>IR: Authoritative provider state/result
    S->>S: Fail closed, fence stale crypto attempts
    IR->>IR: Correlate logs and enumerate dependencies
    IR->>IR: Plan safe rotation/recovery/migration
```

The diagram shows a **workflow**, not method names portable across every cloud. Exact ordering can shift during urgent containment, but **intent and scope must be backed by evidence**.

### 6.3. KMS-native key state is not deletion

`Disable` may be reversible, `ScheduleDeletion` has a waiting period, and `DeleteKey` has provider-specific semantics. Before destructive operations:

1. Identify the **exact resource ID** and owner; never act on an ambiguous alias.
2. Verify **region/account/project/HSM partition** and real key references.
3. Check historical ciphertexts, wrapped DEKs, backups, and offline clients/data.
4. Confirm legal holds, data retention, and approvals.
5. Check imported/exported material/copies outside the provider.
6. Test restores per appropriate plan and keep an approved recovery path.
7. Log provider operation ID, requested/enforced state, and actor.
8. Avoid granting broad `Destroy` permission to the investigator themselves.

### 6.4. Non-exportable does not mean non-abusable

Even if a KEK cannot be exported, an attacker who hijacked credentials with `Decrypt/Unwrap` can send wrapped DEKs to KMS and receive DEKs/plaintext depending on the API.

Even if a signing key is non-exportable, an attacker with `Sign` can sign malware manifests if the signing service fails to enforce **artifact authorization**. Revocation must block the **API capability** and inspect signed outputs—not just confirm zero `ExportKey` events.

### 6.5. KMS key version references must be exact

Some providers auto-rotate internal backing material under a single logical key ID without exposing app-level `v1/v2` per material generation. Never invent versions or assume revoking the logical key targets only one internal generation.

If an application uses distinct **KMS key resources** such as `invoice-kek-2026-a` and `invoice-kek-2026-b`, inventory needs exact references, aliases, and wrapped-key dependencies to avoid disabling the wrong key.

## 7. Envelope encryption: how revoking KEK/DEK affects data

**Envelope encryption** typically uses:

- A **DEK** (Data Encryption Key) for AES-GCM payload encryption.
- A **KEK** (Key Encryption Key) in KMS/HSM to wrap/encrypt the DEK.
- A **Wrapped DEK** stored beside the ciphertext.
- **Key ID/version**, nonce, tag, and **AAD** to select the right key and authenticate context.
- **IAM/object authorization** to decide who may Unwrap/Decrypt.

```mermaid
flowchart TD
    P["Invoice plaintext"] --> E["AES-GCM with DEK"]
    DEK["Per-object DEK"] --> E
    DEK --> W["KMS/HSM Wrap DEK under KEK"]
    KEK["Tenant/purpose KEK"] --> W
    E --> C["Ciphertext + nonce/tag + AAD schema"]
    W --> WD["Wrapped DEK + KEK ref/version"]
    C --> STORE["Encrypted envelope in storage"]
    WD --> STORE
    R["Revoke KEK capability / key state"] -.-> KEK
    D["Revoke leaked DEK / re-encrypt"] -.-> DEK
```

### 7.1. Revoking KEK usage

If a KMS KEK is disabled:

- New Wrap/Unwrap operations may fail per provider contract.
- Ciphertexts **still exist**.
- Wrapped DEKs still exist; they do not become plaintext or rewrap themselves.
- Anyone already holding raw DEKs can still decrypt locally.
- Readers/DR may lose availability without an alternate authorized recovery path.
- Turning off a KEK shared across tenants can impact every dependent tenant.

A revoke action can **block normal access** without proving **crypto-erasure**.

### 7.2. Revoking/rotating a DEK

When a raw DEK leaks or policy forbids its continued use:

1. Stop using the old DEK for new Encrypt.
2. Investigate ciphertexts/objects encrypted under that DEK.
3. Generate a fresh DEK from CSPRNG/KMS.
4. **Decrypt/verify validly using the old DEK in an approved recovery workflow**, if policy permits; restrict raw material strictly.
5. **Re-encrypt payloads with the new DEK**, fresh nonce, and proper AAD/context.
6. Wrap the new DEK under an allowed KEK and store the envelope atomically.
7. Handle copies/caches/exports/backups and revoke old references per policy.
8. Never claim historical data was never exposed.

If a raw DEK **was copied by an attacker**, no revoke API can force the attacker to forget the raw bytes. Rotation ensures future data no longer depends on the old DEK and reduces current storage risk; it **cannot retroactively erase ciphertexts/plaintexts the attacker already captured**.

### 7.3. Is KEK rewrap enough?

| Context | Rewrap DEK under new KEK | What else is needed? |
| --- | --- | --- |
| KEK v1 new-use cryptoperiod ends, no leak signs | Often appropriate if policy requires migration | Registry/IAM, audit, backup/DR, atomic metadata update |
| An IAM principal held overly broad Unwrap, no raw-key exfiltration | May be needed, incident-dependent | Revoke grants, identify DEKs ever unwrapped |
| Raw KEK v1 leaked, attacker may hold wrapped DEKs | Rewrap **does not guarantee** historical data safety | Assess DEK/ciphertext exposure; possibly re-encrypt |
| Raw DEK leaked | **Insufficient** | Re-encrypt with fresh DEK, investigate exfiltration |
| AEAD algorithm/nonce strategy broken | Insufficient | Change suite, nonce strategy, generate new keys, migrate |
| Customer revokes CMEK due to offboarding | Auto-rewrapping may **not be permitted** | Consent, retention, contractual revocation semantics |

### 7.4. Rewrap and AAD

If payload AAD embeds a mutable KEK ref/version, changing KEKs during rewrap causes payload tag mismatches. Design options:

- **Full-header AAD:** KEK metadata sits inside payload AAD; migration must properly re-authenticate the payload.
- **Stable payload AAD + independently authenticated wrap context:** preserves payload ciphertext/tag during DEK rewrap, provided the wrapping header and tenant/object/key reference are authenticated separately.

Never merely update `kekVersion` and `wrappedDek` if authenticated bindings need updating too. **Changing metadata does not replace cryptographic operations.**

### 7.5. Never let records arbitrarily choose KMS keys

`kekReference` inside an envelope is only an **untrusted routing hint**. The backend must:

- Check the authenticated principal and object/tenant authorization.
- Resolve the exact reference via a trusted registry/allowlist.
- Validate algorithm/purpose/key state/version.
- Enforce KMS IAM/encryption context per policy.
- Verify wrapped DEK and payload AEAD tag.
- Fail closed if the key is revoked; never brute-force all keys or fall back to `current`.

## 8. Revoking asymmetric keys and digital signatures

### 8.1. Private Sign and public Verify are two sides

For Ed25519/RSA-PSS/ECDSA:

- The **private signing key** creates signatures.
- The **public verification key** lets verifiers check signatures.
- Key ID/`kid` selects a public key; it **is not a trust root**.
- Key metadata/certificates/PKI/trust policy decide whether to **accept** a signature after mathematical verification.

If the private key is compromised, an attacker can forge new signatures with the same private key. **No cryptographic check can distinguish a valid signature made by the issuer from a valid signature made by an attacker** holding the same private key, apart from protocol evidence, trusted timestamps, logs, and other constraints.

### 8.2. Why does revocation not make old signatures mathematically false?

The check:

```text
Verify(publicKey, message, signature) -> valid / invalid
```

is a mathematical computation. Revocation changes **trust/policy acceptance**, not the bytes of the public key or signature.

```text
Cryptographic verification:
  valid signature under public key K

Application trust evaluation:
  trusted issuer?
  intended purpose/algorithm?
  certificate/key revoked?
  trustworthy signing time?
  issuer/audience/claims/expiry?
  policy allows acceptance?

Only if all required checks pass:
  accept signed artifact / token / document.
```

### 8.3. Signing time and revocation effective time

For long-term signatures, you may need:

- Time-stamping authority or evidence of trustworthy signing time.
- Certificate validity and revocation status at the relevant time per profile.
- Signed attributes, document integrity, trust anchors.
- Application retention and validation policies.
- Substantiated compromise date/effective revocation date.

Never trust a timestamp **self-recorded by an untrusted signer** to prove a signature was made before key exposure. Neither “all signatures before revocation remain valid” nor “all old signatures are invalid” holds universally across all PKI profiles.

### 8.4. HSM signing capability abuse

If the private key is non-exportable yet the `Sign` API was abused:

1. Revoke signer credentials/grants.
2. Block new signature issuance through the signing service.
3. Collect exact signed artifact/request IDs, hashes, and approvals.
4. Determine whether trusted signed outputs can be distinguished via workflows/audits.
5. Rotate signer, roll out trust store/JWKS and consumer updates.
6. Decide on distrust/revocation of the old signer per incident scope.
7. Monitor feedback from relying parties and caches.

A non-exportable private key does not stop an attacker with `Sign` permission from signing arbitrary payloads if the application fails to enforce **message/purpose authorization**.

## 9. X.509/PKI: certificate revocation differs from key deletion

An **X.509 certificate** binds a **public key to an identity** via a CA's signature. When a CA revokes a certificate, it typically publishes status via a **Certificate Revocation List (CRL)**, **Online Certificate Status Protocol (OCSP)**, or related mechanisms/profiles.

### 9.1. What is actually revoked?

A certificate may be revoked because:

- The subject's private key was compromised.
- The CA or issuance pipeline had an issue.
- The certificate was issued to the wrong identity/purpose.
- The subject is no longer authorized for the identity/service.
- Organizational changes, withdrawn privileges, policy violations.

A revoked certificate **does not destroy the private key**, force endpoints to stop using the material, or guarantee all clients learn the status immediately.

### 9.2. CRL and OCSP

| Mechanism | Summary | Notes |
| --- | --- | --- |
| **CRL** | List of certificate serials revoked by CA | Clients must fetch/cache/check freshness, distribution, and updates |
| **OCSP** | Queries responder for certificate status | Involves caching, availability, responder trust, soft/hard fail policy |
| **OCSP stapling** | Server sends OCSP response in handshake when supported | Clients must still validate the response and policy |
| **Short-lived certificates** | Shortens credential usage window | Does not replace IAM/content authorization; needs automated renewal |
| **Direct truststore/allowlist change** | Removes CA/certificate/public key from trusted set | Must roll out to all relying parties and caches |

**Do not assume every TLS client checks CRL/OCSP or fails closed.** Status checking depends on the TLS stack, trust profile, policy, and actual configuration. A certificate with a future expiration date may still be untrusted if revoked.

### 9.3. Revocation freshness and availability

If a responder is unreachable, some systems **soft-fail** to preserve availability while others **hard-fail** per policy. For key-management infrastructure or sensitive threat models, clearly define:

- Which relying parties must check revocation.
- How long status may be cached.
- Whether missing fresh info denies or uses an approved emergency path.
- Whether identity can be revoked faster at backend IAM/trust stores than PKI propagation.
- How active TLS/mTLS sessions opened prior to revocation are handled.

A revoked certificate does not necessarily **immediately terminate established TLS connections**, unless the system actively closes and reauthorizes sessions.

### 9.4. X.509 KeyUsage/EKU are not revocation policies

**KeyUsage** and **ExtendedKeyUsage** fields describe intended purposes like `digitalSignature`, `serverAuth`, or `clientAuth`—**not revoked status**. Certificate profiles/validators must check purpose, chain, identity, expiry, and revocation per policy.

A private key can still be used outside its certificate if an attacker holds raw bytes, regardless of what EKU says.

## 10. JWT/JWS: revoking a signing key can affect the whole token pool

### 10.1. `kid` is only a key-selection hint

A JWT/JWS may carry `kid` in its protected header. The verifier selects a **public verification key** from the trusted issuer/JWKS/PKI and validates signature and claims. Never fetch `jku`/`x5u` from arbitrary attacker-supplied URLs, never accept algorithms outside an allowlist, and never treat “signature valid” as sufficient authorization.

### 10.2. Three commonly confused revocation levels

| Level | Action | Consequence |
| --- | --- | --- |
| **Revoke one access token** | Server-side `jti` denylist, revocation/introspection, or app-specific mechanism | Blocks the specific token if all resource servers enforce it |
| **Revoke a user/session/refresh token** | Session/token-store revocation, refresh rotation, account disable | Prevents issuing new tokens; issued access tokens may remain valid until expiry unless revoked state is checked |
| **Revoke signing key/issuer trust** | Remove old public key from trusted JWKS or distrust per policy | Can affect **every token** signed by that key, not just the attacker's tokens |

**There is no mechanism to revoke all self-contained JWTs instantaneously just by flipping one value at the issuer** if resource servers hold cached verification keys, skip denylist/introspection checks, and tokens have not expired.

### 10.3. Normal key rollover sequence

```mermaid
sequenceDiagram
    participant I as Token issuer
    participant J as Trusted JWKS registry
    participant R as Resource server
    I->>J: Publish new public key v4
    R->>J: Refresh/validate trusted JWKS
    I->>I: Sign new tokens with private v4
    R->>R: Verify v4 and permitted unexpired v3
    Note over I,R: Approved overlap under normal rotation
    I->>J: Retire v3 after expiry/retention plan
    R->>R: Stop accepting v3 according to policy
```

**Emergency compromise differs from normal rollover.** If private v3 genuinely leaked, extending trust in v3 just to avoid logouts lets an attacker keep minting forged tokens. Evaluate denylists/issuer disable/forced reauthentication/short token TTLs and communications based on risk level.

### 10.4. Caches and JWKS propagation

- JWKS responses may be cached by proxies/resource servers.
- Removing `kid=v3` from the issuer's endpoint **does not force every running verifier to stop trusting v3 instantly**.
- Define maximum cache age, refresh triggers, failure behavior, and emergency purging.
- If tokens lack `jti` or server-side state, revoking an individual token may not be enforceable immediately across all verifiers.
- Distinguish `NotBefore/issuedAt/expiry` from **server-trusted revocation time**.

### 10.5. Token revocation and key compromise

If the signing key leaks, you cannot simply “revoke the attacker's user account,” because the attacker can sign tokens for any subject. Address **signer trust** and review all relying parties, caches, and issued artifacts.

## 11. HMAC, API keys, and workload credentials

### 11.1. HMAC keys differ from asymmetric signers

HMAC uses a shared secret. Anyone holding the raw key can **both generate and verify MACs**. If the secret leaks:

1. Provision an independent new HMAC secret.
2. New producers use the new secret version.
3. Verifiers transition trust policies per schedule/incident.
4. If the old version is permitted during overlap, bound TTL, rates, and replay checks.
5. Revoke old static credentials/distribution paths.
6. Assess forged messages/webhooks and downstream data.

Changing `keyId` in a message without changing the secret and verifier trust **is not meaningful rotation**.

### 11.2. Customer API keys are not cryptographic DEKs

An API key is usually a **bearer credential** authenticating a caller. Revoking it means the server **stops accepting that credential** at the authentication layer; it is unrelated to AES keys or ciphertexts, even though both products use the word “key.”

Do not store API keys in plaintext when a proper verifier can be stored; support creation, scopes, expiry, rotation, hashed token storage, revocation, and auditing. A revoked credential may still appear in logs, yet must be rejected by the API.

### 11.3. Workload identities and mTLS client certificates

If a KMS broker uses mTLS, revoking an identity may include:

- Revoking/expiring the certificate, updating CA/trust/identity mappings.
- Revoking corresponding IAM principals/grants/tokens.
- Actively draining/closing sessions and refreshing authorized connections as needed.
- Restricting service account permissions and enforcing least privilege.
- Checking queue jobs and scheduled tasks still running with cached identities.

**mTLS authenticates the channel**, not tenant/object authorization. Even with a revoked client certificate, a process retaining a **raw DEK cache** can keep decrypting locally; address key caches/secret lifetimes per the incident model.

## 12. Effective revocation in distributed systems

Revocation is not just a database state transition. Systems may involve:

- Multiple API pods, batch workers, cron jobs, DLQ replayers.
- Multi-region KMS/replicas or key registries.
- Caches in services, SDKs, service meshes, sidecars, gateways.
- IAM sessions/tokens with TTLs.
- Offline clients holding encrypted blobs or raw keys.
- HSM sessions, local key handles, plaintext DEK caches.
- Long-lived TLS/mTLS sessions.
- External partners that have not received the revocation signal.

### 12.1. Recorded event vs actual effectiveness

```text
t0: Incident team requests revoke
t1: IAM/token/session grant disabled at provider
t2: Registry state REVOKED, epoch=88
t3: Service A refreshes policy
t4: Service B still holds cached ACTIVE (stale)
t5: Service B attempts Decrypt under stale policy
t6: Provider/broker denies, or call succeeds if no central enforcement
t7: Team verifies no accepted operations after enforcement deadline
```

Distinguish **request time, control-plane confirmation, and when all request paths actually stop operating**. A `revoke_requested` event alone does not prove operations are blocked.

### 12.2. Cache TTLs do not guarantee hard revocation

Lowering policy cache TTLs to a few seconds only **shrinks the stale window**; it does not promise “zero key uses after t2.” You may need:

- A centralized crypto broker checking policy **on every operation**.
- Provider-level deny/disable when the contract allows.
- Revocation epochs or fencing tokens issued by authoritative state.
- Graceful cancellation/draining of in-flight operations.
- Commit-time checks preventing publication of data produced under an old key after the effective barrier.
- Revocation event fan-out with acknowledgement/health reporting.
- Fail-closed circuit breakers when revoked state cannot be checked.
- Endpoint/session cache invalidation and credential revocation.

### 12.3. Two sensitive moments: key usage and data commit

A writer may **Encrypt with the old key before revocation** yet **commit the ciphertext after revocation**. If policy forbids successful new writes under a revoked key after cutover, enforce commit-time fencing/epochs and handle retries.

A reader may **Unwrap a DEK before revocation**, then use the cached DEK to decrypt after revocation. If policy requires halting plaintext access, investigate/control **both raw DEK caches and application session authorization**, not just KMS call logs.

### 12.4. Revocation epochs and anti-replay/rollback

A pattern:

```yaml
keyRef: billing/prod/invoice-kek:v3
logicalState: REVOKED
revocationEpoch: 88
revokedAt: "2026-11-28T09:00:00Z"
normalOperationsAllowed: []
policyOwner: security-operations
evidenceRef: incident-2026-042
```

Applications must check `revocationEpoch` against an authoritative source. A number `88` inside an attacker-modifiable envelope **does not prove freshness**. If policy anti-rollback is required, use monotonic state/versions and optimistic transactions/signed configs with stale-cache handling.

### 12.5. Fail closed and availability

If a service cannot reach the policy registry or KMS is having an outage:

- Never enable trust-all or fall back to a hardcoded raw KEK.
- Never skip revocation checks and continue Decrypting.
- Return errors per service contract; log request IDs and status.
- Maintain an approved HA/DR path with equivalent policy, never “DR = unrestricted admin.”
- For read-only historical data, if the business defines a special exception it requires approval/time limits/auditing—never make it the default.

**High availability and fast revocation are a trade-off that must be engineered with evidence**, never “solved” by turning off security during network failures.

## 13. Tenant-scoped and object-scoped revocation

A multi-tenant platform must scope revocation across layers:

1. Which **authenticated principal** is authorized to represent which tenant?
2. Which tenant owns the ciphertext's **object ownership**?
3. To which exact KMS key does the **key registry** map the tenant/purpose?
4. Are **IAM/grants** for the principal scoped by key/tenant?
5. Does **AAD/encryption context** bind ciphertext/wrapped DEK to tenant/object?
6. Does **auditing** separate upstream callers from broker principals?
7. Is the **dependency inventory** per tenant complete across live/backup/export?

### 13.1. Revoking principal A should not disable tenant B

If tenant A reports a credential leak, you can revoke `reader-A` immediately without disabling **a KEK shared across all tenants**, depending on threat model and IAM isolation. Conversely, if a raw **shared KEK** leaks, multiple tenants may be impacted together.

### 13.2. Key-per-tenant aids blast-radius reduction

A useful pattern is **per-tenant KEK + per-object/batch DEK**. Revoking tenant A's KEK may not affect tenant B's data material-wise, **provided** keys are independent, broker/IAM are sound, and no shared root/master is compromised.

**Never assume different key IDs mean independent key material.** Aliases/imports/derivations from one master can share a single failure domain.

### 13.3. Never let clients choose which key to revoke

Administrative revocation APIs must verify:

- The caller holds administrative authority over that **specific tenant/key**.
- Key ID is resolved via a trusted registry, not an arbitrary URI.
- The operation falls within **allowed administrative scope** with required approvals.
- Revocation does not target a `current` alias after it shifted without checking the actual target.
- Target key resource/tenant/version and policy rationale are audited.

An administrative error can accidentally disable a **root/shared KEK**, breaking recovery for unrelated tenants.

## 14. Planned revocation / retirement workflow without compromise

Normal rotation does not require emergency incident measures.

### 14.1. Standard workflow

```mermaid
flowchart TD
    A["Inventory key + recipients/dependencies"] --> B["Provision new key v4/credentials"]
    B --> C["Publish trusted refs, enable read/verify compatibility"]
    C --> D["Canary new writes/signatures under v4"]
    D --> E["Cut over new-use policy to v4"]
    E --> F["Retire v3 for originator use"]
    F --> G["Verify no new v3 Wrap/Sign"]
    G --> H["Migrate historical data if policy requires"]
    H --> I["Backup/DR + third-party dependency verification"]
    I --> J["Approved disable/destroy when dependencies clear"]
```

These steps are **a lifecycle workflow, not generic KMS commands**. `DECRYPT_ONLY` can be enforced at the broker if the provider lacks a native state.

### 14.2. When is planned revocation complete?

**New-use revocation** can be considered complete when:

- The new key is active for writers/issuers.
- Writers/issuers no longer succeed using v3 to create new data/signatures.
- Readers/verifiers continue handling history per policy.
- Audits track actual key resource/version, principal, and operation.
- Legacy dependency inventory and destruction plan are clear.

Never treat “v3 is Destroyed” as a mandatory milestone for **new-use retirement**.

### 14.3. Blocking old-key new writes in distributed systems

A cron/queue worker might retain `current=v3` from before cutover. Flipping an alias alone does not stop in-flight writes. Use **central epochs/fencing**, provider IAM/broker operation policies, and committed-write evidence when a hard barrier is required.

Do not naively treat **every v3 Unwrap after cutover** as a violation: it may be legitimate historical recipient use.

## 15. Emergency revocation on suspected or confirmed compromise

When compromise indicators appear, action ordering differs from planned rotation. **Containment takes priority**, yet avoid mistakenly destroying key material needed for forensics/retention before evaluation.

### 15.1. P0–P8 runbook

| Phase | Actions | Evidence to retain |
| --- | --- | --- |
| **P0 — Detect/triage** | Identify key/principal/tenant, leak or abuse indicators | Alerts, timestamps, request IDs, provenance |
| **P1 — Contain** | Revoke compromised credentials/grants, block new key use, restrict network/routing | IAM changes, provider receipts |
| **P2 — Protect evidence** | Preserve audit logs, key inventory, affected ciphertext metadata, approvals | Immutable/tamper-aware evidence refs |
| **P3 — Assess exposure** | Raw material leaked? API abuse? Ciphertexts/plaintexts accessed? | KMS usage, data access, device/log reviews |
| **P4 — Establish clean trust** | Provision fresh keys/certs/tokens/trust anchors securely | Key origin, new resources, policy reviews |
| **P5 — Cutover** | New writes/Sign/MAC use new key; old key fails closed | Epoch/grant tests, committed event logs |
| **P6 — Migrate/respond** | Rewrap, re-encrypt, trust rollover, revoke tokens/certs per evidence | Migration proofs, affected records |
| **P7 — Recover/verify** | Restore/negative tests, monitor residual old-key use | DR evidence, replay tests, coverage |
| **P8 — Close** | Approved retirement/destruction, lessons learned, notifications | Owners, approvals, final provider state |

### 15.2. Avoid an unscoped “kill switch”

Disabling a KMS root/shared KEK can halt databases, backups, and multiple tenants. If only one service credential leaked, **scoped credential/grant revocation** is usually a reasonable first containment step; if a raw KEK leaked or provider policy was hijacked, disabling the resource may be required.

Base decisions on **exposure level, data dependencies, and ongoing abuse potential**, not habit.

### 15.3. Do not wait for full investigation to block an actively abused credential

If evidence shows a principal is hijacked and making unauthorized Decrypt/Sign calls, urgently **revoke that capability** and continue investigating. Destructive/irreversible changes require approval workflows and evidentiary integrity safeguards.

### 15.4. Runbooks vary by key type

- **AES DEK:** assess objects/data, re-encrypt with fresh DEK.
- **KMS KEK:** block new Wrap, narrow Unwrap/Decrypt, assess wrapped DEKs and rewrap/re-encrypt.
- **Signing key:** block Sign, update verifier trust/JWKS/PKI; review signed artifacts.
- **HMAC:** rotate shared secret and verifier acceptance; check replays.
- **Certificate:** revoke/reissue and enforce relying-party status/mTLS identity.
- **API credential:** server-side revoke, rotate, and disable sessions.
- **KEM private key:** replace key pair and protocol recipients; assess archives/shared secrets.
- **Master/derived-key root:** assess **all derived keys and tenants**, not only the key discovered first.

## 16. Pre-destruction investigation: dependencies and recoverability

A key no longer permitted for new use may still be **mandatory to retain** to recover encrypted data under retention rules, or to verify historical signatures per trust policy. Whether to permit legacy decryption during an incident is a **security decision**, not a default.

### 16.1. KEK dependency inventory

```yaml
keyReference: billing/prod/invoice-kek
applicationVersion: v3
logicalState: REVOKED
newWriteAllowed: false
normalDecryptAllowed: false
incidentRef: INC-2026-042
dependencies:
  liveWrappedDekRecords: 21000
  archiveObjects: 430000
  backupSets:
    - monthly-2026-09
    - monthly-2026-10
  externalConsumers:
    - invoice-audit-export
recovery:
  requiresSeparateApproval: true
  lastVerifiedRestore: "2026-11-20"
deletion:
  authorized: false
  reason: "Backup and legal retention dependencies remain"
```

**Numbers and refs are illustrative only.** A `REVOKED` status does not replace inventory/restore evidence.

### 16.2. Mandatory questions before destruction

1. Which live/archived ciphertexts still need the material?
2. Which wrapped DEKs in backups/queues/object versioning depend on it?
3. Are there legal holds, retention, or financial record obligations?
4. Are there imported/exported/BYOK copies outside KMS?
5. Are there provider multi-region replicas or approved escrow/recovery paths?
6. Is rewrap/re-encryption verified complete **and data still readable**?
7. When an old backup restores, can it be read **under the post-destruction key ring and policy**?
8. Do API clients/offline signed artifacts need old public verification material?
9. Have impacts on other tenants and shared root dependencies been checked?
10. Are destruction approval and the authoritative provider completion event recorded?

### 16.3. Revoke does not equal crypto-erasure

**Cryptographic erasure** is grounded only when **the material required for decryption is no longer available within a verified scope**, data was encrypted with a strong enough primitive/scheme, and no plaintext/DEK copies were missed outside scope.

Never treat any of the following as sufficient proof of crypto-erasure:

- The `current` alias changed.
- `status: REVOKED` in a database.
- One IAM grant was deleted.
- The KMS key is `Disabled`.
- One storage bucket was deleted while other snapshots remain.
- The KEK changed while old raw DEKs remain cached/exported.
- Provider `Destroy` ran while BYOK raw source material still exists.

## 17. Planned retirement and emergency revocation must be handled differently

| Attribute | Planned retirement | Emergency revoke |
| --- | --- | --- |
| **Reason** | Originator cryptoperiod ended or scheduled rotation | Compromise, key misuse, unauthorized grant |
| **Goal** | Transition new-use to new key | Stop ongoing harmful behavior |
| **New Encrypt/Wrap/Sign** | Transition at cutover | Immediately DENY per enforcement scope |
| **Historical Decrypt/Verify** | Can continue per retention/trust | May require DENY on normal path; recovery requires separate approval |
| **Overlap** | Permitted when planned | Not permitted by default when old key is untrusted |
| **Rollback** | Possible within risk-approved window | Never re-enable an exposed key solely due to outage |
| **Destruction** | After dependencies clear | Per evidence/forensics/retention and approvals |
| **Evidence** | Cutover/legacy-read tests, inventory | Containment timeline, signed audit, impact assessment |

### 17.1. What does fail closed mean when a key is REVOKED?

On normal processing paths:

- Never create new ciphertexts/wrapped DEKs/signatures/MACs with a revoked key.
- Never allow `Decrypt/Unwrap/Decapsulate` if emergency policy blocked it.
- Never try other keys, fall back to `current`, or skip AEAD tag validation.
- Never allow clients to pass `force=true` or forge `tenantId` to bypass.
- Never disclose key existence/version outside authorized scope.
- When policy/KMS is unreachable, never assume the key is active.

Any needed **recovery path** must be a separate workflow with **identity/approval/time limits/auditing**—not silently flipping `REVOKED→ACTIVE` without trace.

### 17.2. Revoking key-use does not erase leaked key material

Enforcement in KMS/HSM/crypto brokers only controls operations **crossing boundaries you manage**. If an attacker holds the raw key, they can run an AES/HMAC/Ed25519 library offline. Hence **revocation is containment**, while **rotation and remediating affected data/trust** address the remaining risk.

## 18. Java 17: ACTIVE/DECRYPT_ONLY/REVOKED keys with AES-GCM

This standalone runnable example demonstrates:

- **KEK v1** protects a DEK for an older record.
- **KEK v2** becomes the active key, transitioning v1 to `DECRYPT_ONLY`.
- Readers can decrypt v1 records while policy permits legacy reads.
- After `revoke(v1)`, the **normal path rejects** v1 while v2 remains readable.
- Negative tests block **cross-tenant access, revoked versions, and ciphertext tampering**.
- Per-object DEKs, wrapped DEKs, and payload ciphertexts are authenticated with **two independent AAD contexts**.

**Note:** a local registry only demonstrates policy rules; **it cannot replace KMS/HSM/IAM**. Anyone who obtains raw keys or compromises the JVM can bypass a Java adapter. Production must enforce policy at a trusted boundary, not just the controller layer.

### 18.1. Source: `RevokeKeyDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class RevokeKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final String DATA_ALG = "AES-256-GCM";
    private static final String WRAP_ALG = "AES-GCM-DEK-WRAP-DEMO";
    private static final String KEK_ID = "billing/prod/invoice-kek";

    enum KeyState { ACTIVE, DECRYPT_ONLY, REVOKED, DISABLED }

    record KeyRef(String id, String version) {}

    // Identity is valid only when verified by authentication layer.
    record Principal(
        String name, String tenantId, Set<String> roles
    ) {}

    // Demo: byte[] is mutable; production DTOs must defensive-copy.
    record Envelope(
        int formatVersion,
        String tenantId,
        String objectId,
        String contentAlgorithm,
        String wrapAlgorithm,
        KeyRef kekRef,
        byte[] wrapNonce,
        byte[] wrappedDek,
        byte[] dataNonce,
        byte[] ciphertextAndTag
    ) {}

    static final class KeySlot {
        final KeyRef ref;
        final SecretKey material;
        KeyState state;

        KeySlot(KeyRef ref, SecretKey material, KeyState state) {
            this.ref = ref;
            this.material = material;
            this.state = state;
        }
    }

    static final class TrustedRegistry {
        private final Map<KeyRef, KeySlot> slots = new HashMap<>();
        private KeyRef current;
        private long policyEpoch;

        synchronized void addPrepared(KeyRef ref, SecretKey kek) {
            if (slots.containsKey(ref)) {
                throw new SecurityException("Duplicate key reference");
            }
            slots.put(ref, new KeySlot(
                ref, kek, KeyState.DECRYPT_ONLY
            ));
            policyEpoch++;
        }

        synchronized void activate(KeyRef ref) {
            KeySlot next = slots.get(ref);
            if (next == null || next.state == KeyState.REVOKED
                    || next.state == KeyState.DISABLED) {
                throw new SecurityException("Cannot activate key");
            }
            if (current != null) {
                KeySlot previous = slots.get(current);
                if (previous != null
                        && previous.state == KeyState.ACTIVE) {
                    previous.state = KeyState.DECRYPT_ONLY;
                }
            }
            current = ref;
            next.state = KeyState.ACTIVE;
            policyEpoch++;
        }

        synchronized void revoke(KeyRef ref) {
            KeySlot slot = slots.get(ref);
            if (slot == null) {
                throw new SecurityException("Unknown key");
            }
            slot.state = KeyState.REVOKED;
            if (ref.equals(current)) {
                current = null; // No automatic fallback.
            }
            policyEpoch++;
        }

        synchronized KeySlot forNewWrite() {
            KeySlot slot = slots.get(current);
            if (slot == null || slot.state != KeyState.ACTIVE) {
                throw new SecurityException("No active write key");
            }
            return slot;
        }

        synchronized KeySlot forNormalRead(KeyRef ref) {
            KeySlot slot = slots.get(ref);
            if (slot == null || slot.state == KeyState.REVOKED
                    || slot.state == KeyState.DISABLED) {
                throw new SecurityException("Key revoked/unavailable");
            }
            return slot;
        }

        synchronized long epoch() {
            return policyEpoch;
        }
    }

    static SecretKey newAes256() throws GeneralSecurityException {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    static byte[] newNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        return nonce;
    }

    static void field(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    // Stable payload AAD without mutable KEK version.
    static byte[] payloadAad(Envelope e) throws IOException {
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buf)) {
            field(out, "invoice-payload/aead/v1");
            out.writeInt(e.formatVersion());
            field(out, e.contentAlgorithm());
            field(out, e.tenantId());
            field(out, e.objectId());
        }
        return buf.toByteArray();
    }

    // Wrap AAD binds exact KEK ID/version to prevent header swapping.
    static byte[] wrapAad(Envelope e) throws IOException {
        ByteArrayOutputStream buf = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buf)) {
            field(out, "invoice-dek-wrap/v1");
            out.writeInt(e.formatVersion());
            field(out, e.wrapAlgorithm());
            field(out, e.tenantId());
            field(out, e.objectId());
            field(out, e.kekRef().id());
            field(out, e.kekRef().version());
        }
        return buf.toByteArray();
    }

    static byte[] aead(
        int mode, SecretKey key, byte[] nonce,
        byte[] input, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            mode, key, new GCMParameterSpec(GCM_TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static void authorize(
        Principal caller, String expectedTenant, String role
    ) {
        if (caller == null || caller.name() == null
                || caller.name().isBlank()
                || caller.roles() == null
                || !Objects.equals(
                    caller.tenantId(), expectedTenant)
                || !caller.roles().contains(role)) {
            throw new SecurityException("Principal/tenant/role denied");
        }
    }

    static Envelope encrypt(
        TrustedRegistry registry,
        Principal writer,
        String trustedTenant,
        String trustedObject,
        byte[] plaintext
    ) throws Exception {
        authorize(writer, trustedTenant, "invoice-writer");
        if (trustedObject == null || trustedObject.isBlank()
                || plaintext == null) {
            throw new SecurityException("Invalid object");
        }

        // Protects single instance/JVM only in this demo.
        synchronized (registry) {
            KeySlot slot = registry.forNewWrite();
            SecretKey dek = newAes256();
            byte[] rawDek = dek.getEncoded();
            if (rawDek == null || rawDek.length != 32) {
                throw new GeneralSecurityException("Invalid demo DEK");
            }

            byte[] wrapIv = newNonce();
            byte[] dataIv = newNonce();
            Envelope header = new Envelope(
                FORMAT_VERSION, trustedTenant, trustedObject,
                DATA_ALG, WRAP_ALG, slot.ref,
                wrapIv, null, dataIv, null
            );

            try {
                byte[] wrappedDek = aead(
                    Cipher.ENCRYPT_MODE,
                    slot.material, wrapIv, rawDek,
                    wrapAad(header)
                );
                byte[] ciphertext = aead(
                    Cipher.ENCRYPT_MODE,
                    dek, dataIv, plaintext, payloadAad(header)
                );
                return new Envelope(
                    FORMAT_VERSION, trustedTenant, trustedObject,
                    DATA_ALG, WRAP_ALG, slot.ref,
                    wrapIv, wrappedDek, dataIv, ciphertext
                );
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    static byte[] decryptNormal(
        TrustedRegistry registry,
        Principal reader,
        Envelope e,
        String trustedTenant,
        String trustedObject
    ) throws Exception {
        authorize(reader, trustedTenant, "invoice-reader");
        if (e == null || e.kekRef() == null
                || e.formatVersion() != FORMAT_VERSION
                || !DATA_ALG.equals(e.contentAlgorithm())
                || !WRAP_ALG.equals(e.wrapAlgorithm())
                || !KEK_ID.equals(e.kekRef().id())
                || !Objects.equals(e.tenantId(), trustedTenant)
                || !Objects.equals(e.objectId(), trustedObject)
                || e.wrapNonce() == null
                || e.wrapNonce().length != NONCE_BYTES
                || e.wrappedDek() == null
                || e.wrappedDek().length < 16
                || e.dataNonce() == null
                || e.dataNonce().length != NONCE_BYTES
                || e.ciphertextAndTag() == null
                || e.ciphertextAndTag().length < 16) {
            throw new SecurityException("Envelope/context invalid");
        }

        synchronized (registry) {
            KeySlot slot = registry.forNormalRead(e.kekRef());
            byte[] rawDek = aead(
                Cipher.DECRYPT_MODE, slot.material,
                e.wrapNonce(), e.wrappedDek(), wrapAad(e)
            );
            try {
                if (rawDek.length != 32) {
                    throw new GeneralSecurityException(
                        "Invalid unwrapped DEK"
                    );
                }
                SecretKey dek = new SecretKeySpec(rawDek, "AES");
                return aead(
                    Cipher.DECRYPT_MODE, dek,
                    e.dataNonce(), e.ciphertextAndTag(),
                    payloadAad(e)
                );
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    static Envelope withVersion(Envelope e, String version) {
        return new Envelope(
            e.formatVersion(), e.tenantId(), e.objectId(),
            e.contentAlgorithm(), e.wrapAlgorithm(),
            new KeyRef(e.kekRef().id(), version),
            e.wrapNonce(), e.wrappedDek(),
            e.dataNonce(), e.ciphertextAndTag()
        );
    }

    public static void main(String[] args) throws Exception {
        TrustedRegistry registry = new TrustedRegistry();
        KeyRef v1 = new KeyRef(KEK_ID, "v1");
        KeyRef v2 = new KeyRef(KEK_ID, "v2");

        Principal writer = new Principal(
            "service://invoice-writer", "tenant-01",
            Set.of("invoice-writer")
        );
        Principal reader = new Principal(
            "service://invoice-reader", "tenant-01",
            Set.of("invoice-reader")
        );
        Principal otherReader = new Principal(
            "service://other-reader", "tenant-02",
            Set.of("invoice-reader")
        );

        registry.addPrepared(v1, newAes256());
        registry.activate(v1);

        byte[] legacyText = "invoice=OLD-42;amount=100"
            .getBytes(StandardCharsets.UTF_8);
        Envelope old = encrypt(
            registry, writer, "tenant-01",
            "OLD-42", legacyText
        );

        registry.addPrepared(v2, newAes256());
        registry.activate(v2);

        byte[] freshText = "invoice=NEW-43;amount=200"
            .getBytes(StandardCharsets.UTF_8);
        Envelope fresh = encrypt(
            registry, writer, "tenant-01",
            "NEW-43", freshText
        );

        byte[] legacyRead = decryptNormal(
            registry, reader, old, "tenant-01", "OLD-42"
        );
        System.out.println(
            "Legacy read before revoke: "
            + MessageDigest.isEqual(legacyText, legacyRead)
        );

        byte[] freshRead = decryptNormal(
            registry, reader, fresh, "tenant-01", "NEW-43"
        );
        System.out.println(
            "New read with v2: "
            + MessageDigest.isEqual(freshText, freshRead)
        );

        registry.revoke(v1); // Emergency revoke: deny normal read.
        boolean revokedReadDenied = false;
        try {
            decryptNormal(
                registry, reader, old, "tenant-01", "OLD-42"
            );
        } catch (SecurityException expected) {
            revokedReadDenied = true;
        }
        System.out.println(
            "Revoked v1 read denied: " + revokedReadDenied
        );

        byte[] stillReadable = decryptNormal(
            registry, reader, fresh, "tenant-01", "NEW-43"
        );
        System.out.println(
            "Unaffected v2 read: "
            + MessageDigest.isEqual(freshText, stillReadable)
        );

        boolean wrongTenantDenied = false;
        try {
            decryptNormal(
                registry, otherReader, fresh,
                "tenant-01", "NEW-43"
            );
        } catch (SecurityException expected) {
            wrongTenantDenied = true;
        }
        System.out.println(
            "Cross-tenant denied: " + wrongTenantDenied
        );

        boolean revokedVersionDenied = false;
        try {
            decryptNormal(
                registry, reader, withVersion(fresh, "v1"),
                "tenant-01", "NEW-43"
            );
        } catch (SecurityException expected) {
            revokedVersionDenied = true;
        }
        System.out.println(
            "Revoked version rejected: " + revokedVersionDenied
        );

        byte[] modified = fresh.ciphertextAndTag().clone();
        modified[0] ^= 1;
        Envelope tampered = new Envelope(
            fresh.formatVersion(), fresh.tenantId(),
            fresh.objectId(), fresh.contentAlgorithm(),
            fresh.wrapAlgorithm(), fresh.kekRef(),
            fresh.wrapNonce(), fresh.wrappedDek(),
            fresh.dataNonce(), modified
        );

        boolean tamperRejected = false;
        try {
            decryptNormal(
                registry, reader, tampered,
                "tenant-01", "NEW-43"
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
            "Tampered payload rejected: " + tamperRejected
        );
        System.out.println(
            "Policy epoch after revoke: " + registry.epoch()
        );

        Arrays.fill(legacyText, (byte) 0);
        Arrays.fill(freshText, (byte) 0);
        Arrays.fill(legacyRead, (byte) 0);
        Arrays.fill(freshRead, (byte) 0);
        Arrays.fill(stillReadable, (byte) 0);
        Arrays.fill(modified, (byte) 0);
    }
}
```

### 18.2. Running with Java 17+

```bash
javac RevokeKeyDemo.java
java RevokeKeyDemo
```

Expected output:

```text
Legacy read before revoke: true
New read with v2: true
Revoked v1 read denied: true
Unaffected v2 read: true
Cross-tenant denied: true
Revoked version rejected: true
Tampered payload rejected: true
Policy epoch after revoke: 5
```

### 18.3. Why is this example useful?

- **v1 DECRYPT_ONLY** after normal rotation remains readable within permitted scope.
- **v1 REVOKED** under emergency policy **cannot decrypt via normal path**, even while local key material still exists.
- **v2 unaffected**: revoking v1 is scoped and does not automatically block other keys.
- **No implicit fallback**: does not try every KEK or default to current alias during decryption.
- **AAD with domain separation**: payload binds tenant/object; wrapping additionally binds KEK ID/version.
- **Authorization**: callers from another tenant are blocked prior to Unwrap.
- **AEAD authentication**: modified payloads are rejected.
- **No hardcoded secret keys**: key material is generated via JCA.

### 18.4. Demo limitations and production requirements

1. **Local policy can be bypassed:** anyone compromising the process can call `Cipher` directly with raw keys. KMS/HSM/crypto brokers must protect key boundaries.
2. **No real IAM/mTLS/provider:** must enforce principal, operation, tenant, and key state at their respective layers.
3. **No distributed revocation:** `synchronized` controls only one JVM, not stale caches across pods/regions.
4. **No commit-time fencing/DB transaction:** if a write encrypted before revocation commits afterward, a separate pre-commit gate is needed.
5. **No persistence/backup:** restarting the demo generates different KEKs and cannot restore historical ciphertexts.
6. **No real object ownership model:** expected tenant/object must come from an authenticated domain layer.
7. **Mutable `byte[]` in records:** production needs defensive copies, length validation, and TOCTOU protection.
8. **AES-GCM used for wrapping in demo:** production uses KMS-native wrapping, AES-KW/KWP, or approved AEAD schemes with proper nonce/usage bounds.
9. **Random 96-bit nonces have collision probabilities**: apply usage bounds/strategies rather than assuming absolute uniqueness.
10. **Arrays.fill does not erase all copies in JVM**; especially if `SecretKeySpec` or providers copied bytes.
11. **No approved recovery path** for emergency-revoked v1. Forensic migration needs a dedicated workflow, not controller bypasses.
12. **Does not prove FIPS/compliance** just because it uses JCA/AES-256; verify modules/providers and policies where required.

## 19. Policy-as-code for key revocation

The following **business policy** example is not runnable verbatim as cloud IAM/KMS config:

```yaml
policyId: revoke-key-policy-v2
environment: production
defaultDecision: DENY
target:
  tenantId: tenant-01
  purpose: invoice-dek-wrapping
  keyReference: billing/prod/invoice-kek
  applicationKeyVersion: v3
revocation:
  incidentRef: INC-2026-042
  reason: SUSPECTED_COMPROMISE
  requestedAt: "2026-11-28T08:58:00Z"
  approvedAt: "2026-11-28T09:00:00Z"
  effectiveEpoch: 88
  logicalState: REVOKED
  allowedNormalOperations: []
  stalePolicyTreatment: FAIL_CLOSED
  invalidateCachedCredentials: true
  invalidateKeyPolicyCache: true
recovery:
  separateIdentityRequired: true
  separateApprovalRequired: true
  timeBoundGrantRequired: true
  dataOwnershipCheckRequired: true
  rawKeyExportPermitted: false
audit:
  include:
    - actor
    - approvalRef
    - keyReference
    - principal
    - operation
    - providerOperationRef
    - enforcementTime
    - policyEpoch
    - result
  exclude:
    - rawDek
    - rawKek
    - privateKey
    - bearerToken
    - plaintext
```

For the policy to take effect, automation/brokers must **translate it into IAM grants/provider key states and test actual operations**. A YAML file stating `REVOKED` does not by itself make cloud KMS reject Decrypt.

### 19.1. Declared, configured, observed

| Layer | Question | Evidence |
| --- | --- | --- |
| **Declared** | Is there an approved revocation policy/ticket? | Version, owner, reason, epoch |
| **Configured** | Did IAM/key policy/provider state actually change? | Describe/policy snapshots, API operation IDs |
| **Observed** | Do revoked principals/keys still record successful operations? | KMS/HSM/broker logs and committed data records |
| **Residual** | Do raw DEK/KEK caches, sessions, tokens, or copies remain? | Forensic inventory, revocation acknowledgements |
| **Recovery** | Were live/archive/backups and retention addressed? | Restore tests, migration/destruction evidence |

Never report **revocation fully completed** when only a `revoke_requested` event exists while the DR region has not received the epoch or cached DEKs remain usable.

## 20. Auditing and monitoring after revocation

### 20.1. Illustrative event schema

```yaml
event: crypto.key.revocation
eventTime: "2026-11-28T09:00:00Z"
incidentRef: INC-2026-042
requestId: revoke-req-042
actor: principal://prod/security/incident-operator
approvalRef: approval-042
tenantScope: tenant-01
keyReference: billing/prod/invoice-kek
keyVersion: v3
reason: SUSPECTED_COMPROMISE
previousLogicalState: DECRYPT_ONLY
newLogicalState: REVOKED
policyEpoch: 88
providerOperation: DisableKey
providerOperationRef: kms-op-042
providerStatusObserved: disabled
result: success
materialDestroyed: false
```

**This is an illustrative schema**, not a standard provider format. `providerStatusObserved: disabled` does not prove all caches/raw copies have vanished.

### 20.2. Alert signals

| Signal | Risk |
| --- | --- |
| `Decrypt/Unwrap` succeeds after revocation enforcement deadline | Stale IAM/broker, provider policy bypass |
| `Sign` using a distrusted signer | Unauthorized artifact/token issuance |
| `GenerateMac` under a retired shared secret | Producer unrotated, secret reuse |
| Unknown principal calls revoked key | Key enumeration/probing, credential compromise |
| Pods running with `policyEpoch` lower than target | Stale registry cache or missed events |
| JWKS verifier still accepts revoked `kid` | Missing cache/trust rollout |
| CRL/OCSP skipped when policy requires it | PKI revocation enforcement gap |
| Retrying decrypt across all key versions | Oracle/DoS and missing exact key routing |
| Backup restore fails after disabling key | Missing approved recovery path |
| Key destroyed while archive dependencies remain | Permanent data loss risk |
| Raw key appears in audit/trace/log | New secret exposure |

### 20.3. Reconciling logs across layers

```text
authenticated upstream caller
 + tenant/object authorization
 + broker request ID/operation
 + key ID/version + revocation epoch
 + KMS provider principal/operation ID/result
 + successful committed read/write result
 + policy decision and enforcement time
```

KMS audits see the broker's direct principal, not necessarily the upstream user. If raw keys were exported and used locally by an app, the provider **sees none of those operations**. Check coverage and log ingestion lag rather than concluding from a single chart.

### 20.4. Audits must never contain raw secrets

Never record DEKs, KEKs, private keys, HMAC secrets, plaintexts, passwords, bearer tokens, session traffic keys, or heap dumps. Key IDs and tenant/object IDs can also be sensitive; restrict viewers, retention, and exports. Audit **integrity** matters, yet **completeness** of logs across all accounts/regions matters just as much.

## 21. Response decision tree when revocation is needed

```mermaid
flowchart TD
    A["Suspected key abuse / compromise"] --> B{"Exposure type?"}
    B --> C["Credential or KMS grant abuse"]
    B --> D["Raw DEK/KEK/private key leaked"]
    B --> E["Public-key/issuer/cert trust compromised"]
    C --> F["Revoke credential/grants, inspect sessions"]
    F --> G["Audit KMS/broker operations + data scope"]
    D --> H["Fence/disable affected key operations"]
    H --> I{"Raw DEK or ciphertext exposed?"}
    I --> J["Re-encrypt with clean DEK when required"]
    I --> K["Rewrap/rotate if exposure permits"]
    E --> L["Revoke cert/JWKS/issuer trust"]
    L --> M["Propagate to relying parties; assess signatures"]
    G --> N["Forensics, restore + negative tests"]
    J --> N
    K --> N
    M --> N
    N --> O["Retention/dependency/approval checks"]
    O --> P["Controlled retirement/destruction"]
```

This is a **decision framework**, not an algorithm automatically deciding whether to destroy keys. Branches like `DEK exposed?` may remain uncertain during investigation; record **unknown** explicitly rather than converting it to `no`.

### 21.1. When containment conflicts with data availability

For example, a KEK is suspected compromised yet transactional data is needed to operate. Options can include:

1. Block the compromised principal and halt new use of the old key.
2. Close/restrict normal decryption under the old KEK per risk scope.
3. Generate a clean key to serve new writes.
4. Design a **separate approved recovery channel** for indispensable data, with time-bound grants, auditing, and approvers.
5. Migrate ciphertexts if policy/evidence allow, verifying AEAD and business integrity.
6. Never open a permanent fallback path to the old raw key for operational convenience.

**A blanket “revoke everything immediately” can cause data loss**, while “keep using the old key” prolongs exposure. Policy and incident owners must make an evidence-based call.

## 22. Case study 1: revoking an exposed KMS grant while KEK remains non-exportable

### 22.1. Context

`invoice-platform` uses a KMS KEK to wrap per-object DEKs. `invoice-reader` holds `Unwrap` permissions under a service account. The reader-A credential unexpectedly appears in a public log. KMS keeps the KEK non-exportable; the broker also holds broad multi-tenant grants.

### 22.2. Common wrong decisions

- **Destroy KEK immediately:** backups/archives may lose Unwrap capability while raw DEKs the attacker took remain usable.
- **Only swap KEK alias:** the credential can still call Decrypt via its old permissions.
- **Only delete credential from Git:** active copies remain unrevoked.
- **Assume non-exportable means zero data risk:** APIs can return plaintext DEKs.
- **Ignore cross-tenant scope:** the broker uses broad permissions on callers' behalf.

### 22.3. Recommended handling

1. Revoke affected credentials/tokens, sessions, and grants at IAM/broker.
2. Inspect KMS logs by principal, time range, key reference, API operation, and result.
3. Join with storage access logs to learn which ciphertexts/wrapped DEKs could have been taken.
4. Verify whether the broker validates authenticated tenant/object mappings before calling KMS.
5. Investigate plaintext DEK/response body caches/logs/proxies; separate **API misuse** from **raw KEK exfiltration**.
6. Provision a new identity with restricted `Unwrap`, rate limits, and separation of duties.
7. Decide rewrap/re-encrypt based on data/DEK exposure rather than assuming “rewrap suffices.”
8. Run negative IAM tests and restore drills; monitor residual operations after effective revocation.
9. Do not destroy the KEK until backups/legal holds and evidence are evaluated.

### 22.4. Takeaway

**Revoking credentials** is containment. **Disabling/destroying a KEK** has different availability and dependency consequences. Good **key custody** does not stop `Decrypt` abuse when a principal holds permission.

## 23. Case study 2: JWT issuer private signing key compromised

### 23.1. Context

An auth issuer signs JWTs with `Ed25519 privateKey:v6` in an HSM. Multiple resource servers cache JWKS. Security sees a service account holding `Sign` permissions was used by an attacker; unclear whether the raw private key was exportable.

### 23.2. Response

- Block compromised Sign grants/credentials and issuance paths.
- Collect key operation logs, token IDs, timestamps, subjects, audiences, claims, source identities, and artifacts.
- Provision `privateKey:v7` in HSM and publish **public verification key v7** from trusted JWKS/issuer.
- Decide whether to **distrust public v6 immediately** or apply time conditions and strong evidence per policy.
- Update resource servers and purge/invalidate JWKS caches as supported.
- Where protocol allows, apply server-side session revocation, token denylists/introspection, and forced reauthentication.
- Investigate forged tokens/artifacts; inspect authorizations and accessed targets.
- After containment, review whether the old verification key/evidence must be retained for legal/historical validation.

### 23.3. Why doesn't `Destroy private v6` solve everything?

A token already signed by the attacker with v6 can be **mathematically valid**. Resource servers still trusting public v6 can keep accepting it if policies/claims match. You must handle **trust at relying parties**, not merely HSM state.

### 23.4. Consequences for historical signatures

Document or firmware signatures may require proof of trusted signing time, revocation status at the relevant time, provenance, and retention. Never simply purge public v6 everywhere if **historical verification** duties remain, yet never leave it broadly trusted after compromise.

## 24. Case study 3: HMAC webhook secret leaked

### 24.1. Context

A payment system uses `webhook-signing-secret:v2` with HMAC-SHA256. The sender computes HMAC; the receiver holds the same raw secret to Verify. The secret was accidentally printed into an integration-test log.

### 24.2. Mistakes

- Changing only `secretName` while keeping raw key v2.
- Changing `kid` in webhook payloads while the verifier keeps trusting v2 indefinitely.
- Sending raw v3 secret over email or a public ticket.
- Lacking replay protection: attacker replays a v2 webhook with a valid tag.
- Distributing shared secret v2 into analytics and support tools as well.

### 24.3. Plan

1. Revoke access to logs, reduce permissions, and investigate who viewed the secret.
2. Generate **independent v3** via CSPRNG/secret manager and distribute over an authenticated channel.
3. New producer calls `GenerateMac(v3)`; verifier accepts v3 per trusted version mapping.
4. If business requires overlap, keep v2 only for a **very narrow window with an owner and clear cutoff**, matching incident severity.
5. Check canonical message format, timestamps, nonces/event IDs, and idempotency.
6. Remove v2 from verifier trust/secret stores upon window expiry and clear cached copies.
7. Investigate forged/replayed webhooks, reconcile business transactions, and audit clients.

**An HMAC secret cannot be “verify-only” wherever raw bytes exist**: anyone knowing raw v2 can generate valid tags, so effective revocation must include **replacing the secret and stopping acceptance of tags under the old secret**.

## 25. Case study 4: tenant revokes Customer-Managed Key

### 25.1. Context

A SaaS platform offers customer-managed encryption keys (CMEK). Customer `tenant-A` disables the key in their KMS and demands “stop all data readability immediately.” The SaaS holds wrapped DEKs in storage and runs background/DR jobs.

### 25.2. Clarifying what actually happened

- Did KMS reject new `Unwrap` calls for tenant-A's key?
- Are plaintext DEKs still alive in worker memory/caches?
- Does previously decrypted data sit in databases/caches/logs/exports?
- Are there separate backups holding key material or DEKs?
- Is `tenant-B`'s service affected?
- Did in-flight KMS requests prior to disable already return DEKs?
- Does the contract promise **immediate revocation** or “effective within a maximum window”?
- Do data retention/legal holds permit or require approved recovery?

### 25.3. Safe response

1. Receive verified customer request and confirm tenant ownership.
2. Reject new Wrap/Unwrap per key policy/provider.
3. Invalidate plaintext DEK caches per SLA/revocation requirement.
4. Block/restrict active sessions and background jobs using tenant-A's key.
5. Never fall back to a shared KEK in violation of contract.
6. Preserve ciphertexts/envelopes/metadata and audits per retention.
7. Communicate availability impacts, support/recovery terms, and execution evidence.
8. Verify tenant-B is unaffected and no shared admin/cross-tenant API bypass exists.

**Disabling a CMEK does not erase previously issued plaintexts or raw DEKs.** Contractual promises about cutting access must be verified against architecture, not just API responses.

## 26. Backup/DR, legal holds, and key destruction after revocation

### 26.1. Backups without key continuity can become useless backups

A snapshot holding ciphertext/tag/nonce/wrapped DEK and key ID whose KEK was destroyed may **never be decryptable again** without valid recovery material. Ensure:

- Ability to identify the **exact key resource/version or provider blob**.
- Original tenant/object/AAD schema and wrapping context.
- Approved IAM and DR identities.
- Key retention/recovery plan matching data retention.
- Verification of backups across regions, offsite locations, and external processors.
- Restore drills after key rotations/permission changes.

### 26.2. When is recovery permitted to use a revoked key?

There is no fixed answer. Examples:

- **Planned retirement:** legacy decryption can be the normal path.
- **Credential compromise:** after revoking the leaked credential, a healthy principal may still be allowed to use the key if material did not leak, per policy.
- **Raw KEK compromise:** may require an approved migration/recovery path to process historical ciphertexts; strictly restrict and audit.
- **Confirmed DEK exfiltration:** forensic decryption may still run in an investigative environment, while assessing the data breach and replacing the DEK.
- **Crypto-erasure/offboarding:** do not maintain a secret recovery backdoor violating contractual and legal deletion obligations.

Common rule: **normal paths and recovery paths must separate policies and identities**, preventing accidental bypass of `REVOKED`.

### 26.3. Minimum recovery rehearsal

1. Pick a known encrypted backup tied to an old key/version.
2. Verify owner/tenant and recovery policy.
3. Grant scoped, time-bound DR approval/capability.
4. Validate key blob/AAD/AEAD tag or signature/trust.
5. Reconcile object integrity/data counts.
6. Revoke grants and close channels/credentials after the drill.
7. Never write raw DEKs/KEKs/plaintext into evidence.
8. Check side effects on other tenants and policy epochs.

If a key has truly been Destroyed with no valid material/restore path, **the key ID metadata cannot recreate the secret**. Report the limitation plainly; never attempt to “derive a key from the resource name.”

## 27. Common misconceptions

| Misconception | Reality |
| --- | --- |
| “Revoke and destroy are the same.” | Revoking rights/trust differs from deleting material; destruction carries permanent data-loss risk. |
| “Changing the alias revokes the old key.” | Principals with the exact old ref/grant can still invoke it. |
| “Setting `status=REVOKED` in DB means KMS blocks it.” | Requires provider/IAM/broker enforcement and negative tests. |
| “Destroying the KMS key makes the attacker lose their raw copy.” | Exfiltrated raw bytes cannot be remotely revoked. |
| “Non-exportable KMS keys cannot be abused.” | `Decrypt/Sign/Unwrap` APIs can still be called without authorization. |
| “Rewrapping a leaked KEK restores past security.” | Attacker may have unwrapped DEKs/held ciphertexts; scope assessment is needed. |
| “DEK leaked, so rewrapping under a new KEK is enough.” | The leaked raw DEK still decrypts data encrypted under it. |
| “Turning off a key deletes ciphertexts automatically.” | Ciphertexts/backups remain; normal decryption may fail. |
| “Revoking credentials clears plaintext DEK caches.” | Existing memory/caches do not automatically invalidate. |
| “Revoking an X.509 certificate makes all TLS clients stop trusting immediately.” | CRL/OCSP/status checks/caches/active sessions depend on configuration. |
| “If OCSP responder is silent, all clients fail closed.” | Soft/hard fail is policy/stack-specific. |
| “Revoking a private signing key makes old signatures mathematically invalid.” | Verification math does not change; trust acceptance changes. |
| “Removing old `kid` from JWKS cuts off JWTs instantly.” | Verifiers may cache keys, and tokens stay valid until expiry unless revocation is checked. |
| “A JWT with a valid signature is definitely accepted.” | Requires issuer, audience, expiry, algorithms, claims, trust/revocation. |
| “Revoking one token = revoking the entire signing key.” | Scopes differ completely; signing keys affect many tokens. |
| “HMAC keys can be verify-only even when verifiers hold raw bytes.” | Anyone with the shared secret can create MACs. |
| “An API key is the same type as an AES DEK.” | API keys are usually bearer credentials revoked at the auth layer. |
| “mTLS proves the caller has access to every object.” | Peer authentication differs from tenant/object authorization. |
| “A Key ID is a secret/password.” | A Key ID is a reference; IAM/policy governs permissions. |
| “Revoking tenant A always affects only A.” | Shared KEKs/admins/masters/credentials can create a common failure domain. |
| “A small cache TTL guarantees immediate revocation.” | Stale in-flight requests/caches and local raw keys can still persist. |
| “KMS disable success means all regions/pods enforced it.” | Must verify propagation and negative tests. |
| “No KMS logs after revocation means no key usage.” | Local raw material/third-party tools and log gaps may be missed. |
| “Once new-use cryptoperiod ends, destroy the old key.” | Recipient-use and backup/retention may require longer retention. |
| “KMS `Decrypt` success proves the caller owns the data.” | Requires business authorization and authenticated context. |
| “Re-enabling a compromised key is normal rollback.” | Can continue exposure; use incident-approved recovery or a clean key. |
| “Crypto-erasure is just deleting a database row.” | Must prove key copies/DEKs/backups/plaintext dependencies are addressed. |

## 28. Revoke key test matrix

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| **Revoke principal** | Revoked credential calls `Unwrap` | DENY per IAM/broker. |
| **Different principal** | Healthy identity with valid scope | ALLOW only per current policy/key state. |
| **Key REVOKED** | Normal `Encrypt/Wrap` | DENY, no fallback to another key. |
| **Key REVOKED** | Normal `Decrypt/Unwrap` | DENY if emergency policy blocks all normal use. |
| **Key DECRYPT_ONLY** | New `Encrypt/Wrap` | DENY. |
| **Key DECRYPT_ONLY** | Historical decrypt within retention | ALLOW per business/IAM/AEAD policy. |
| **Wrong tenant** | Tenant A specifies KEK B | DENY before KMS. |
| **Wrong key ID** | Envelope points outside trusted registry | DENY, no key enumeration. |
| **Wrong version** | Wrapped DEK v2 claims v1 | Registry/wrapping authentication fails. |
| **Tampered ciphertext** | Payload/tag/nonce modified | AEAD decrypt fails. |
| **Tampered AAD** | Tenant/object/purpose modified | Context/AEAD fails. |
| **Revocation epoch** | Pod holds stale epoch | Fail closed, fence, or block operation. |
| **In-flight write** | Encrypted before revoke, committed after hard barrier | Commit-time gate rejects/retries per policy. |
| **KMS policy outage** | Unable to check revoked state | Fail closed; only approved DR path allowed. |
| **Raw DEK cache** | Raw DEK persists after revoke | Cache invalidation/incident finding. |
| **Other key** | Revoke KEK v1 unrelated to v2 | v2 continues operating per policy. |
| **Shared KEK** | Revoke a KEK shared across tenants | Impact review; never claim single-tenant only. |
| **Client certificate** | Revoked cert used for mTLS | Backend rejects per revocation/trust policy; active sessions handled. |
| **OCSP/CRL** | Status stale/unavailable | Behavior matches documented hard/soft fail policy, monitored. |
| **Signing key** | `Sign` after revoke | DENY at issuer/HSM/broker. |
| **Signature trust** | Verifier receives signature from distrusted key | Application trust evaluation DENYs. |
| **JWT key** | Old `kid` distrusted yet cached by verifier | Cache invalidation/negative test detects unauthorized acceptance. |
| **JWT token** | Token `jti` on denylist | DENY across all in-scope resource servers. |
| **HMAC rotation** | Producer uses old secret after hard cutover | DENY/alert, no new MAC accepted. |
| **HMAC replay** | Valid webhook replayed | Timestamp/idempotency checks reject per policy. |
| **Key wrapping** | Raw DEK leaked yet only rewrapped | Test/incident review flags insufficient mitigation. |
| **Legacy restore** | Backup uses old KEK | Recovery decision/test completed prior to destruction. |
| **BYOK copies** | KMS destroyed while imported key source remains | Do not report crypto-erasure complete. |
| **Multi-region** | DR region has not received revocation | Alert and deny prior to declaring effective completion. |
| **Audit** | Revoke event missing principal/evidence | Fails closure; fill coverage gap. |
| **Logging** | Debug prints raw DEK/KEK | Violation, handle as exposure. |
| **Re-enable** | Operator tries to re-enable compromised key | Deny/default change-control approval, no auto-rollback. |
| **Destruction** | Archive still depends on version | Prevent destroy per dependency/retention checklist. |
| **Negative client feedback** | Error reveals key exists though user lacks rights | Response minimizes enumeration; details stay in secure audit. |

## 29. Production checklist: safe key revocation

1. **Classify:** Is the target an IAM grant, API token, cert, key-use, signer trust, KEK, DEK, or raw material?
2. **Incident/context:** Are reason, owner, target key ID/version, tenant/environment/purpose, and case ID clear?
3. **Evidence:** Are raw material leaks distinguished from API capability abuse, with certainty level and timeframe?
4. **Business scope:** Is caller/tenant/object authorization enforced independently of KMS?
5. **Provider semantics:** What do KMS/HSM states/operations actually block, and on which resource?
6. **No false equivalence:** Are revoke, rotate, disable, delete, destroy, and crypto-erasure kept distinct?
7. **Key versions:** Are logical key resources vs app versions vs internal KMS backing material separated?
8. **AuthN/AuthZ:** Are credentials, IAM grants, key policies, cross-account access, and broker principals checked?
9. **Normal path:** Does `REVOKED` block the right operations without falling back or trying all keys?
10. **Historical policy:** Is v3 `DECRYPT_ONLY` distinguished from emergency `REVOKED` per incident goal?
11. **Trusted registry:** Are key reference/tenant/purpose verified, avoiding untrusted URIs/key IDs?
12. **Envelope:** Are wrapped DEK, nonce/tag/AAD/version stored to evaluate dependencies?
13. **Data compromise:** Does DEK/KEK/ciphertext exposure require rewrapping or re-encrypting?
14. **Cryptographic semantics:** Rewrap does not change DEK; editing metadata does not replace AEAD authentication?
15. **Public trust:** Is signing key/cert/JWKS revocation enforced by relying parties?
16. **Tokens/sessions:** Are API credentials, JWT `jti`/refresh tokens, and long-lived sessions handled?
17. **CRL/OCSP:** Are policies, caching, and failure behavior verified against real clients?
18. **HMAC:** Are leaked raw shared secrets rotated, verifier overlaps bounded, and replays blocked?
19. **KEM/DH:** Are public-key authenticity and private-key compromise scope assessed?
20. **Distributed enforcement:** Are policy epochs, propagation, stale caches, in-flight requests, regions, and DLQs checked?
21. **Hard barrier:** Are new writes under a revoked key blocked at operation/commit within SLA?
22. **Raw key caches:** Do distributed DEKs/secrets have TTLs, eviction, and memory controls?
23. **No insecure fallback:** Does KMS outage avoid hardcoded KEKs or trust-all TLS?
24. **Least privilege:** Are writer/reader/signer/auditor/admin separated, with time-bound break-glass?
25. **SoD:** Are requester, approver, executor of revocation, and destroyer separated appropriately?
26. **Provider acknowledgement:** Is there an authoritative state/result/operation ID for the updated scope?
27. **Observed denial:** Do negative tests prove revoked principals/keys cannot be used?
28. **Audit correlation:** Can upstream caller → broker → KMS → object/result be traced?
29. **Log security:** Are raw KEKs/DEKs/private signing keys, passwords, tokens, and plaintexts absent from logs?
30. **Dependency inventory:** Are live/archive/backup/queue/external copies and consumers listed?
31. **Retention/legal:** Have legal holds and data recovery obligations been approved?
32. **Backup/DR:** Were restore tests run prior to destructive actions with a key continuity plan?
33. **CMEK/BYOK:** Are customer-controlled keys/imported copies/escrow included in destruction scope?
34. **Multi-tenant:** Does revoking one tenant avoid unintentionally breaking keys for other tenants?
35. **Compromise impact:** Is previously accessed historical data assessed separately from future confidentiality?
36. **Revocation freshness:** Are requested/approved/enforced times and max propagation lag recorded?
37. **Unknowns:** Do uncertainties around exfiltration/caches/trust have assigned owners for follow-up?
38. **Communication:** Are security, SRE, data owners, and customers/relying parties notified per policy?
39. **Recovery:** Do any exceptions using a revoked key have dedicated identity/approval/time limits/auditing?
40. **Final destruction:** Declared only after verifying copies, dependencies, provider state, and evidence; no accidental deletion.
41. **Regression tests:** Post-revoke, do new keys/other tenants keep working with zero bypass via retries/backfills?
42. **Closure:** Do conclusions specify containment scope, residual risk, open migrations, and deadlines?

## 30. Self-check questions

**1. If KMS `DisableKey` returns success, can we conclude the attacker can no longer read data?** No. If the attacker holds raw DEKs, KEKs, plaintexts, or cached sessions, they can still use them outside KMS. Assess data/caches/copies.

**2. In a planned rotation from v3 to v4, should v3 be destroyed right away?** No. v3 may still be needed for recipient-use on historical data/backups within retention, unless incident policy forbids use. New writes must use v4.

**3. If a raw DEK leaks, is rewrapping under a new KEK enough?** No. The old DEK still decrypts ciphertexts created under it. Assess re-encrypting with a fresh DEK and exposure of old data.

**4. When a private signing key is revoked, do old signatures automatically become mathematically invalid?** No. Trust evaluation may reject signatures based on timing/revocation profiles; mathematical verification can still succeed.

**5. Why might removing `kid` from JWKS not revoke all tokens immediately?** Verifiers may cache public keys or skip per-token revocation checks. Check propagation, token lifetimes, and trust/session policies.

**6. Why is “verify-only” hard to enforce on a shared HMAC secret?** Because anyone holding the raw secret can forge MACs. Restricting capability requires a non-exportable provider API enforcing operation policies, or asymmetric signatures where appropriate.

**7. How do you prove revocation is complete?** Correlate approved policy, actual IAM/provider state, operation denials, distributed propagation, cached material, logs, and tests across the full scope; record residual issues.

**8. When may a revoked key be destroyed?** Only after retention/legal holds, live/archive/backup/external dependencies, recovery requirements, imported copies, and approvals are resolved; revoked status alone is insufficient proof.

## 31. Conclusion

**Revoke key** is not a single command replacing every step of the cryptographic lifecycle. To revoke properly, clarify whether you are **withdrawing key-usage rights, blocking a key resource, distrusting a certificate/signing key, replacing exposed material, or preparing key destruction**. These actions can be coordinated yet carry distinct impacts on **confidentiality, integrity, availability, trust, and recoverability**.

In **KMS/HSM + envelope encryption** systems, revoking IAM/grants blocks API calls yet **does not revoke copied raw DEKs/KEKs**; rotating a KEK and rewrapping DEKs does not by itself resolve an **exposed DEK**. In **JWT/PKI/digital signature** systems, revocation changes **trust policy and issuance/verification authority**, not prior mathematical signature verification. With **HMAC**, generation rights cannot truly be restricted when recipients hold the raw shared secret. In distributed systems, verify **revocation propagation, sessions/caches, IAM grants, and commit-time fencing** rather than trusting a database state alone.

A complete workflow combines **properly scoped containment, key/purpose authorization, trusted registries, KMS/HSM enforcement, rotation/migration, auditing, dependency inventories, backup/DR, legal retention, and evidence-backed destruction**. **Revoke to stop ongoing risk, but declare a compromise resolved only once dependent data, key copies, and verifiers have also been assessed and addressed.**
