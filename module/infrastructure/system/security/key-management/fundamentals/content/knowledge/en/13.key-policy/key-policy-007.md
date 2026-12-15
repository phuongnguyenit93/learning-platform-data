# Rotation policy — Cryptographic key rotation policies

## 1. What is a rotation policy?

**Rotation policy** specifies **when, why, how, and by whom existing cryptographic key material may be replaced with fresh key material**. The policy must cover preparation, switching to the new key (*cutover*), handling old data and signatures, post-cutover verification, revoking permissions, and destroying keys once dependencies clear.

For example, the Billing system uses a **KEK (Key Encryption Key)** in KMS to wrap **DEKs (Data Encryption Keys)** that encrypt invoices. Policy sets a periodic review cycle, yet replacing a KEK does not mean simply creating `kek-v2`, flipping an alias, and deleting `kek-v1`: DEKs wrapped under `kek-v1` must still be unwrapped or safely migrated. Deleting the old key version before clearing dependencies can cost the application its data even when ciphertexts remain intact.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, rotation policy is part of **key policy** and ties into the entire lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. Policy must also connect to symmetric and asymmetric cryptography, digital signatures, KMS/HSM, **envelope encryption**, usage governance, and auditing.

> **Principle:** Key rotation is not merely **swapping a key name or running a scheduled cron job**. Successful rotation requires generating **fresh key material securely**, routing new operations to the right version, preserving policy-compliant handling of historical data, and proving old permissions and usage paths are controlled.

### Questions policy must answer

1. **What:** Which key types and data scopes fall under the policy?
2. **When:** When must rotation be evaluated or executed—by time, usage count, incident, or changing risk?
3. **Who:** Who proposes, approves, executes, verifies, and audits?
4. **How:** Where are new keys generated; how are distribution, cutover, rewrap, re-encrypt, and rollback handled?
5. **After:** How long may the old key still `Decrypt`, `Verify`, or `Unwrap`; when is it revoked/destroyed?
6. **Evidence:** What proof establishes that migration succeeded without breaking data recoverability?

## 2. Distinguishing rotation from related concepts

| Concept | What actually changes | Example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Rotation / rekey** | Replaces **key material** within a defined scope | Generate AES key v2 to replace v1 | Changing an alias alone does not guarantee material changed |
| **Key version change** | Advances to a new material version or logical key version | `kek-v1` -> `kek-v2` | Provider versions/aliases carry vendor-specific semantics |
| **Rewrap** | Re-wraps a DEK under a different KEK or new version | DEK stays unchanged, wrapped DEK changes | Does not restore secrecy if the DEK itself leaked |
| **Re-encrypt** | Re-encrypts data under a different DEK | AES-GCM DEK v1 -> DEK v2 | Requires fresh nonce/AAD/tag and controlled migration |
| **Cryptoperiod** | Time window a key may be used for a specific purpose | Caps new signing/encryption period | Not necessarily identical to evidence retention period |
| **Deactivate** | Stops using key to protect/create new data | Halt `Sign` with signing-v1 | Historical `Decrypt` or verification may still be needed |
| **Suspend / disable** | Temporarily blocks operations per risk/policy | Block KEK on suspected abuse | Does not inherently replace key material |
| **Revoke certificate** | Alters PKI trust status of a certificate | Revoke cert of a leaked signing key | Does not erase copies of the private key |
| **Destroy** | Destroys key material via an accepted mechanism | Destroy KEK once dependencies clear | Potentially irreversible; verify backups first |
| **Renew certificate** | Issues a new certificate, with same or new key | TLS certificate renewal | **Does not ensure key rotation** if the old private key is reused |

### Rotation vs. activation

A new key normally passes through **pre-activation**: generated and configured, yet not serving production writes. Once checks pass and approvals land, the system activates permissions/routing for the new key. **Rotation** is the broader workflow, including draining dependencies and retiring the old key.

### Not every operation shares the same lifecycle

A **digital signing** private key typically stops signing new items while its public key keeps verifying historical signatures. A **KEK** may stop wrapping new DEKs while still unwrapping old DEKs. Conversely, a **leaked DEK** may require re-encrypting data rather than only switching new write traffic.

## 3. Security goals of a rotation policy

Rotation policy serves several goals, yet must never be marketed as a cure-all for every cryptographic issue.

### 3.1. Limiting blast radius

If one key encrypts vast amounts of data forever, compromising that key puts a huge **dependent data scope** at risk. Partitioning by version, tenant, service, and cryptoperiod bounds exposure and narrows which ciphertexts/signatures require investigation.

### 3.2. Reducing lifetime of keys under risk

Over time, keys can accumulate too many consuming services, leak into unintended environments, or rely on aging algorithms/products. Periodic evaluation and rotation encourage reviewing IAM, algorithms, entropy sources, and dependencies.

### 3.3. Meeting business and compliance obligations

Standards, industries, and organizations may mandate **cryptoperiods**, approvals, key-replacement procedures, evidence retention, or emergency actions. **No single fixed cadence applies safely to all key types.** Consult actual policies, data classification, algorithms, assurance levels, traffic volumes, and current legal obligations.

### 3.4. Preparing algorithm and provider transitions

Rotation is also an opportunity to upgrade algorithms, curves, key sizes, KMS/HSM providers, or deployment models (e.g., moving older signing keys into an HSM). Changing **algorithms** is usually harder than rotating material under the same algorithm because formats, libraries, and verifiers must migrate together.

### Crucial limitation

If an adversary already **copied a plaintext DEK** or **private signing key**, rotating the key today **does not un-copy what was stolen** and does not invalidate previously forged outputs. Combine rotation with incident response, historical impact assessment, trust updates, and sometimes **re-encryption**.

## 4. Building risk-based policies, not schedule-only rules

A strong rotation policy combines **multiple trigger types** with **priority levels**, instead of putting every key on one blind cron schedule.

### 4.1. Scheduled rotation

Set review milestones or new-use cutoffs based on purpose, sensitivity, usage volume, origin, and cryptoperiod. **Illustrative examples, not universal standards:**

~~~text
Group A keys: periodic quarterly review
Group B keys: evaluated for replacement after an approved usage period
Private signing keys: replacement tied to certificates and verifier rollout schedules
Ephemeral agreement keys: generated per session/handshake instead of quarterly cron
~~~

A key may undergo **quarterly reviews** while **rotating only when its cryptoperiod ends or a risk trigger fires**. Never conflate review frequency with key material replacement frequency.

### 4.2. Event-driven rotation

Events that can require early evaluation or replacement:

- Suspected or confirmed **key material exposure**.
- Compromised KMS/HSM credentials, abused IAM/grants, or off-purpose key use.
- Change in owner/custodian, organization, HMAC partner, or tenant boundary when risk model dictates.
- Discovered flaws in RNG, KDF, nonces, cryptographic libraries, devices, or key import processes.
- Algorithm, key length, certificate, or config falling out of policy compliance.
- Reaching protocol/algorithmic usage, message, or nonce ceilings.
- Lost/replaced devices holding private keys, revoked access, or suspected backup copy leak.

**Suspected compromise events** generally require **isolation first**, followed by scoping key replacement and affected data. Never wait for the next scheduled rotation window to react.

### 4.3. Usage-driven rotation

Some algorithms/modes enforce **limits on invocations, data volume, or nonces**. For example, AES-GCM forbids repeating a nonce under the same key; nonce allocation strategies and per-key ciphertext limits must follow specifications and system topology.

**Never infer** that annual key rotation guarantees nonce safety if one instance can wrap around or repeat nonces in minutes. Rotation policy must integrate **usage counts**, **nonce allocation**, and **limit detection**.

### 4.4. Risk decision table

| Signal | Typical priority | Initial action | Follow-up decision |
| --- | --- | --- | --- |
| Scheduled review due, key still within cryptoperiod | Scheduled | Review purpose/IAM/algorithm | Retain, schedule replacement, or adjust policy |
| Approaching new-signing/cryptoperiod expiry | High per lead time | Prepare new key and client readiness | Cut over before deadline |
| Protocol nonce/message ceiling reached | High/urgent per limit | Halt new operations as needed | Replace key, fix nonce allocation |
| Suspected private signing key leak | Urgent | Suspend `Sign`, isolate principal | Investigate, replace key/trust, audit signatures |
| Confirmed DEK exposure | Urgent | Block new use, inventory ciphertexts | Replace DEK, evaluate re-encryption and response |
| Suspected KEK or grant compromise | Urgent | Isolate permissions, assess availability | Rotate KEK/rewrap, assess DEKs |
| Algorithm deprecated by policy | Per risk deadline | Stop issuing new uses as appropriate | Migrate algorithm, formats, certificates |

**Policy must specify who holds emergency decision authority and remediation deadlines.** The table above provides a reasoning framework, not automatic SLAs for every organization.

## 5. Classifying by purpose, key type, and scope

**Purpose** from the key inventory is a primary input to rotation policy. Never manage all assets under a generic `MASTER_KEY` label.

| Key type | Purpose | Replacement strategy | Capability to preserve |
| --- | --- | --- | --- |
| **DEK** | Encrypt data with AES-GCM | Issue fresh DEK for new writes; migrate/re-encrypt old data as required | Decrypt ciphertexts tied to older versions |
| **KEK** | Wrap/unwrap DEKs | Rotate KEK, migrate DEK wraps via rewrap or KMS semantics | Unwrap unmigrated DEKs |
| **Private signing key** | Sign invoices, manifests, certificates | Generate new pair, update public keys/certs and verifiers, halt new signing on old key | Verify historical signatures |
| **HMAC key** | Authenticate webhooks, messages, or tokens | Issue fresh secret to parties, tag key version, switch MAC create/verify | Verify old tags within approved window |
| **Static ECDH key** | Establish peer secrets | Replace EC/X25519 pair, distribute public key and authenticate peers | Impact on old sessions depends on protocol |
| **Ephemeral ECDHE key** | Key agreement in a single handshake | Generate per session/handshake and destroy when no longer needed | Never retain ephemeral private keys just for rotation |
| **TLS authentication key** | Authenticate endpoint/peer | Replace private key/certificate and deploy to endpoints | Trust new TLS path; old sessions per protocol |
| **JWT signing key** | Sign access tokens | Publish new key in JWKS/registry before cutover, switch `kid` | Verify older tokens until expiry/revocation |
| **Recovery KEK** | Recover DEKs per policy | Rotate separately, update recovery wraps and permissions | Recover old data within scope |
| **CA/TSA private key** | Sign certificates or timestamps | Dedicated PKI/TSA policy with long-term planning | Verify certificates and historical evidence |

### Two overarching principles

1. **Key material and operations must match Purpose.** Never rotate a private signing key with an AES key, and never treat renewing a certificate without generating a new key pair as private-key rotation.
2. **Choose the right rotation scope.** Sharing one HMAC key across multiple partners means a breach at one partner forces secret rotation across all of them; partition keys by tenant/partner where appropriate to bound impact.

## 6. Rotation policy and cryptoperiods

A **cryptoperiod** is the window a key may serve a designated purpose. Many systems distinguish:

- **New-use period:** permitted to create new ciphertexts, signatures, or MACs.
- **Legacy-processing period:** still needed to decrypt, unwrap, or verify pre-existing items.
- **Retention period:** business/legal evidence preservation horizon, which does not automatically require keeping every private key.
- **Destruction eligibility:** conditions permitting key material destruction once dependencies end.

Example KEK policy timeline:

~~~text
2030-01-01: KEK-v2 created and tested in pre-activation
2030-01-10: KEK-v2 activated to Wrap new DEKs
2030-01-10: KEK-v1 stops new Wraps yet serves Unwrap per policy
2030-02-10: Complete rewrapping of DEKs requiring migration
2030-03-01: Verify zero remaining wraps depend on KEK-v1
After approval: KEK-v1 becomes eligible for destruction per retention/backup
~~~

These dates are **examples only**. Organizations must set actual deadlines according to availability goals, risk tolerance, data scale, and retention rules.

### Never use key age as the sole metric

A non-exportable HSM private key carries a different risk profile than a secret copied across environments. A DEK encrypting billions of records daily experiences different exposure than a DEK for a small dataset. Therefore **invocation count, distribution breadth, algorithm, and exposure likelihood** weigh alongside elapsed time.

## 7. End-to-end rotation workflow

~~~mermaid
flowchart TD
    Trigger[Scheduled, usage, or incident trigger] --> Scope[Inventory keys, versions, and dependencies]
    Scope --> Review[Risk review + approval + rollout plan]
    Review --> Create[Generate new key material in target boundary]
    Create --> Prepare[Pre-activation: IAM, metadata, verifier/client readiness]
    Prepare --> Check{Preflight and negative tests pass?}
    Check -->|No| Stop[Halt, fix, and retain old key if still safe]
    Check -->|Yes| Activate[Activate and switch new-use routing]
    Activate --> Observe[Monitor, reconcile key versions, errors, audits]
    Observe --> Migrate[Rewrap/re-encrypt or maintain legacy read/verify]
    Migrate --> Retire[Stop creating new data with old key]
    Retire --> Dependency{Dependencies & retention cleared?}
    Dependency -->|No| Legacy[Maintain minimal legacy ops + periodic review]
    Legacy --> Dependency
    Dependency -->|Yes| Destroy[Approve destruction and verify backups]
~~~

The diagram presents the **planned standard flow**. On suspected compromise, the first step may be **immediate suspension/isolation** rather than waiting for full preflight checks; maintain a dedicated emergency branch.

### Phase 1 — Inventory and dependency mapping

Identify precisely:

- Key ID/version, key type, algorithm, KMS/HSM location, owner/custodian, purpose, environment, tenant.
- Which applications, batch jobs, clients, partners, certificates, and regions use it.
- Dependent datasets, ciphertexts, wrapped DEKs, signatures, MACs, tokens, or sessions.
- How versions are identified in data: key ID in envelopes/manifests/headers, `kid` in JWTs, certificate identifiers, key fingerprints.
- Backups, archives, disaster recovery, and any copies of key material.

**Never delete an old key without a dependency inventory** merely because no recent API calls appeared: an archive or backup might not be opened for a long time.

### Phase 2 — Preparation and testing

Generate the new key using CSPRNG/KMS/HSM matching the purpose. Verify permissions, parameters, certificates, compatibility, public-key/secret distribution channels, rollback, and timing bounds. Keep the new key **pre-activated in policy** until ready.

### Phase 3 — Cutover

Switch **new operations** to the new key version in an auditable step using explicit key IDs/versions. Depending on topology, roll out by region/canary, ensuring both writers and readers understand the new format.

### Phase 4 — Migration and retirement

Depending on key type, run **DEK rewrap**, **ciphertext re-encryption**, JWKS/certificate updates, HMAC secret handoffs, or legacy read/verify maintenance. Never destroy the old version while dependencies remain.

### Phase 5 — Verification and closure

Reconcile KMS logs, metadata, and stored data. Check traffic ratio on the new key version, historical read success, performance, cross-node/region skew, and relying-party status. Record verification outcomes and closing approver.

## 8. KMS automatic rotation vs. application key rotation

**Automatic rotation** is an attractive feature, yet its **semantics depend on vendor, key type, config, imported material, and supported operations**.

### 8.1. Resource-level automatic rotation

Some KMS platforms periodically rotate **backing key material** on a schedule inside one **logical key resource** while applications keep calling the same key ID/ARN/URI. The service may retain prior material internally to decrypt ciphertexts produced by older versions.

This **does not mean**:

- Automatically re-encrypting all external ciphertexts/DEKs outside KMS.
- Automatically replacing signing private keys, certificates, or JWT JWKS for all key types.
- Automatically revoking already-issued plaintext DEK copies.
- Automatically rotating partner HMAC secrets outside KMS.
- Automatically changing algorithm, key usage, IAM/grants, or key owner.
- Automatically resolving backups and data outside the provider's system.

Never claim a single automatic rotation API covers **every AES, HMAC, RSA, EC, imported material, or multi-region key**. Verify product documentation and live behavior.

### 8.2. Manual rotation or resource replacement

For certain keys—especially asymmetric keys, imported keys, certificate-backed keys, partner keys, or unsupported key types—rotation may require **creating a new key resource**, distributing public keys/secrets, and updating application references.

Repointing an alias from `signing-current` to `signing-v2` is only **routing**; verify that the **underlying key material changed** and verifiers know the right new public key.

### 8.3. Distinguishing three versioning layers

| Layer | Example | Must handle |
| --- | --- | --- |
| **Logical key resource** | KMS resource ID | IAM, aliases, state, auditing |
| **Material version** | AES backing material inside logical resource | Decrypting old ciphertexts per KMS semantics |
| **Application key version** | `kek-v2`, `invoice-sign-v5`, `kid` | Routing, metadata, protocol, client compatibility |

These three layers may align or diverge. **Never rely on an alias alone to decide whether historical data remains decryptable.** Rely on ciphertext format, version metadata, and provider specs.

## 9. Case study: rotating a KEK in envelope encryption

Suppose Billing encrypts invoices with **AES-GCM using random DEKs**. Each DEK is wrapped by a KMS KEK. The system wants to rotate from `KEK-v1` to `KEK-v2`.

~~~mermaid
sequenceDiagram
    participant Owner as Key owner
    participant KMS as KMS/HSM
    participant App as Billing encryption service
    participant DB as Data + key metadata
    Owner->>KMS: Approve and create KEK-v2
    Note over KMS: KEK-v2 pre-activation, policy verified
    Owner->>App: Approve cutover to KEK-v2
    App->>KMS: Wrap new DEK with KEK-v2
    KMS-->>App: Wrapped DEK v2
    App->>DB: Store ciphertext + wrapped DEK + key version
    Note over App,DB: Old DEKs may remain wrapped by KEK-v1
    App->>DB: Read wrapped DEK v1 needing rewrap
    App->>KMS: Rewrap via API or authorized Unwrap + Wrap with v2
    KMS-->>App: Verified wrapped DEK v2
    App->>DB: Atomically update wrapped key and key version
    Note over Owner,DB: Retire/destroy KEK-v1 only after checking all dependencies
~~~

### 9.1. Why does rewrapping usually avoid full re-encryption?

In envelope encryption:

~~~text
Ciphertext = AES-GCM-Encrypt(DEK, plaintext, nonce, AAD)
wrappedDEK_v1 = Wrap(KEK_v1, DEK)

After KEK rotation:
wrappedDEK_v2 = Wrap(KEK_v2, DEK)

The DEK is unchanged during rewrap;
ciphertext can stay intact if DEK, nonce, AAD, and tag remain valid.
~~~

This is a **conceptual model**. A KMS may expose re-encrypt/wrap APIs with vendor-specific semantics; never assume every provider permits exporting raw DEKs or rewrapping in this exact manner.

### 9.2. What does safe rewrapping require?

- **Valid input wrap:** check key ID/version, algorithm, tenant, and AAD/context if used.
- **Authentication and integrity:** never overwrite the old wrapped key until the new output is verified unwrappable per policy.
- **Retry safety:** operations and metadata updates need idempotency/revisions so process crashes never lose wrapped keys.
- **Plaintext DEK minimization:** if APIs return raw DEKs, minimize memory lifetime, never log, never queue outside protected boundaries.
- **Migration progress:** track how many wrapped DEKs still use KEK-v1, including archives and backups.
- **Retain v1 while needed:** keep controlled legacy unwrap active until migration finishes, unless incident response demands isolation.

### 9.3. What if the DEK itself leaked?

**Rewrapping alone is insufficient.** An adversary holding the DEK can still decrypt captured old ciphertexts. Evaluate replacing the DEK, **re-encrypting data**, updating wrapped keys, auditing access, and handling incident notifications. Rotating the KEK also does not erase DEK copies residing in caches, snapshots, or backups.

## 10. Case study: DEK rotation and re-encryption strategies

Unlike KEKs, **DEKs encrypt data directly**. DEK rotation offers several options:

1. **New-write-only rotation:** new DEKs encrypt new records; older records keep older DEKs. Fits when policy permits older data versions and the old key remains safe.
2. **Lazy re-encryption:** upon reading/updating a record, migrate it to the new DEK in a controlled way. May need a background job for cold records.
3. **Bulk re-encryption:** migrate all dependent data to the new DEK via planned batching, validation, and resumability.
4. **Emergency re-encryption:** when a DEK leaks, prioritize access restriction and historical scoping; tune migration jobs by sensitivity and exposure scope.

### Mandatory requirements

- Every ciphertext must identify the exact **DEK version** and **nonce/IV**, plus AAD for AEAD.
- When re-encrypting with **AES-GCM**, generate fresh nonces per rules; never reuse a nonce under the same key.
- Decryption of the old record must verify its tag before writing the new record. Never let integrity-corrupted data get "re-signed/re-encrypted into validity."
- Update ciphertext, tag, nonce, and key ID via **transaction or versioned/atomic mechanism**; avoid mismatched state where new ciphertext pairs with an old key ID.
- Plan for backups: deleting DEK-v1 too early can make older backups unrecoverable.
- Re-encryption consumes I/O and CPU and can impact latency and consistency; throttle and verify batches.

**A rotation schedule does not automatically mean re-encrypting petabytes overnight.** Policy must state explicit **objectives, migration deadlines, exceptions, and completion criteria**.

## 11. Signing-key rotation, certificates, and historical signature checks

A **private signing key** for invoices, software, or certificates requires policy attentive to **verifier trust**. Never treat KMS creating key v2 as sufficient by itself.

### 11.1. Typical steps

1. Generate a **new private/public key pair** of the right algorithm inside HSM/KMS or an approved boundary.
2. Verify `Sign` policy, non-exportability, key usage, and randomness source.
3. Issue/register the **public verification key/certificate** if required by the PKI profile.
4. Distribute the trust chain, `kid`, JWKS, or new identifier to verifiers **before starting new signatures**.
5. Switch signing workloads to **key v2**; record which version signed each artifact.
6. Block new signatures with v1, while retaining **public keys/certificates and evidence** to verify historical signatures.
7. Handle private key v1 per retention/cryptoperiod and destruction policy; never erase verification evidence needed for long-lived signatures.

~~~mermaid
sequenceDiagram
    participant KM as Key custodian
    participant HSM as HSM/KMS
    participant Issuer as Signing service
    participant Verifier as Verifier/partner
    KM->>HSM: Create signing key v2 (inactive)
    HSM-->>KM: Public key/certificate reference
    KM->>Verifier: Distribute public key or trust metadata v2
    Verifier-->>KM: Ready to verify
    KM->>Issuer: Cutover new signatures to v2
    Issuer->>HSM: Sign with key v2 per policy
    HSM-->>Issuer: Signature v2
    Issuer-->>Verifier: Data + signature + key/cert identity
    Note over Verifier: Continue verifying v1 signatures per historical evidence
~~~

### 11.2. JWTs and `kid`

In JWT issuers, a common strategy is **publish-before-use**:

- Publish the new public key in the trusted JWKS and let verifiers refresh caches.
- Only after compatibility is ready, mint new tokens with `kid` pointing to the new key.
- Keep the old public key for valid unexpired tokens unless emergency incident policy mandates early revocation.
- Remove the old public key from the allowed set once no valid tokens depend on it.

**Never trust an arbitrary token-sent `kid` to fetch a public key from an attacker-controlled URL.** Verifiers must pin issuer, audience, allowed algorithms, trust source, and key ID bindings.

### 11.3. Certificate renewal vs. key rotation

Replacing a TLS/PKI certificate **with the same private key** is not key rotation in the sense of replacing key material. Policy must state the intent clearly: **renew certificate** vs. **generate a new key pair and reissue certificate**.

### 11.4. Historical signatures and trusted timestamps

Old digital signatures may require verification years after the signing key retired. Keeping **public keys, certificates, CRL/OCSP, or LTV/TSA evidence** (per profile) differs from keeping the private key able to sign new items. If private key v1 is determined compromised, evaluate historical signature trust using timestamps and evidence rather than treating mathematical `Verify` success as sufficient.

## 12. HMAC, webhooks, and rotating shared secrets

An **HMAC key** is a shared secret held by both MAC creator and verifier. Rotating HMAC keys is harder than rotating public verification keys because **both parties must receive and protect the new secret**.

### Controlled transition pattern

| Phase | Sender | Receiver | Risk to control |
| --- | --- | --- | --- |
| **Prepare** | Holds key v1, securely receives key v2 without using it yet | Configures verification for v1/v2 by key ID | Secret distribution path, logs |
| **Cutover** | Generates new HMACs with v2 | Verifies by allowed version | Version confusion or key lookup bugs |
| **Grace window** | Only generates v2 tags | Temporarily verifies v1 for in-flight retries | Replay, prolonging v1 trust |
| **Closure** | Stops using v1 | Stops verifying v1 once valid messages finish | Forgotten consumers/queues |
| **Compromise** | Halts leaked key immediately where feasible | Stops trusting tags from leaked key | Blindly using normal grace window |

Embed **key ID/version** plus timestamp/event ID in the protocol message format. Security-relevant fields must be **bound into the MAC-authenticated payload** via unambiguous serialization. **Nonces/event IDs and time windows** may be needed for anti-replay; HMAC alone authenticates a message under a secret without preventing replay.

**Never issue the same HMAC key to every partner without clear justification.** Isolating keys by partner/tenant limits blast radius and simplifies rotation when one partner loses its secret.

## 13. ECDH, TLS, and differences between long-term and ephemeral keys

### 13.1. Static agreement keys

**Static ECDH/X25519 keys** may be registered across devices or services. Rotation generates a new pair, distributes the public key, and ensures the protocol authenticates peers/trust before new session establishment. If a static key leaks, analyze old-session impact per protocol.

### 13.2. Ephemeral ECDHE keys

Ephemeral agreement private keys created per session/handshake **should not wait for quarterly cron jobs** to rotate. Generating and destroying ephemeral keys belongs inside the **protocol state machine**. Forward secrecy depends on peer authentication, wiping ephemeral secrets, and protecting derived traffic secrets.

In TLS 1.3, distinguish **long-term authentication private keys** (e.g., for certificates) from **ephemeral (EC)DHE key shares**. They differ in lifecycle, rotation mechanism, and compromise impact.

### 13.3. TLS certificate rotation

Server certificate/private-key rotation plans must also consider:

- Trust chains, SAN/hostnames, key usage, and approved algorithms.
- Consistency of certificate bundles across instances, load balancers, and regions.
- Whether active client connection pools and open TLS sessions keep using established session keys.
- Restart/hot-reload behavior, handshake error monitoring, and verifying no instance serves expired certs.
- If a private authentication key leaks, revoke trust/credentials and assess sessions rather than waiting for certificate expiry.

### 13.4. Switching HSM/KMS providers

Migrating providers is a special transition: **non-exportable** private keys may force creating fresh key pairs, reissuing certificates/identities, and updating all relying parties. Never assume "copying an alias to the new KMS" transfers the underlying key material.

## 14. Approvals, separation of duties, and IAM

Rotation policy must define **roles and decision authority**. If one principal can create a new key, grant `Decrypt`, flip an alias, and delete the old key unchecked, rotation schedules add little assurance.

| Role | Responsibility | Should not hold by default |
| --- | --- | --- |
| **Key owner** | Approves purpose, cryptoperiod, triggers, deadlines, scope changes, risk | Exporting raw key material or altering KMS permissions directly |
| **Key custodian** | Generates/configures keys, KMS/HSM, versions, backup/DR, cutover ops | Arbitrarily signing/decrypting data outside duties |
| **Application owner** | Ensures key-version readiness, integration, cutover, data handling, rollback | Changing state unilaterally to skip review |
| **Security reviewer** | Checks entropy, algorithms, least privilege, compromise risk, test evidence | Self-approving changes they execute when independence is needed |
| **Incident responder** | Emergency suspension/isolation and impact analysis | Permanently deleting keys before dependencies are known |
| **Auditor** | Reconciles plans, approvals, actual actions, historical data, outcomes | Editing logs or using key material |

### Access control

- Separate `CreateKey/GenerateDataKey`, `Sign`, `Decrypt`, `GenerateMac`, `DeriveKey`, `Wrap/Unwrap`, and policy/alias edits by need.
- Create new keys under **pre-activation** policy: unusable in production before approval.
- Block unauthorized direct KMS/HSM calls, not merely checks at an application gateway.
- If break-glass exists for legacy data recovery, bound principal, scope, duration, invocation count, and audit; revoke afterward.
- Never put raw DEKs/KEKs, private keys, HMAC secrets, or reset tokens into audits or ticketing tools.

### Scheduled vs. incident rotation approvals differ

Scheduled rotation can follow change requests and deployment windows. During a compromise, the security team may need to **suspend immediately** under emergency authority, followed by post-action review per policy. **Resume** or permanent deletion permissions should carry stricter gates to prevent re-enabling a leaked key.

## 15. Sample rotation policy — auditable metadata

Below is an **illustrative policy declaration**, not a cloud KMS config file, and timelines are illustrative only.

~~~yaml
policyId: "billing-kek-rotation-v1"
policyVersion: "1.0"
appliesTo:
  environment: "production"
  service: "billing-platform"
  keyPurpose: "DEK_KEY_WRAPPING"
  keyType: "SYMMETRIC_KEK"
  keyInventorySelector: "purpose-and-service"

governance:
  keyOwner: "billing-data-protection-owner"
  keyCustodian: "platform-kms-team"
  reviewer: "security-architecture"
  changeApprovalRequired: true
  emergencySuspensionRole: "security-incident-responder"

rotationTriggers:
  scheduledReview: "every-quarter"
  newUseCryptoperiod: "according-to-approved-cryptoperiod"
  eventDriven:
    - "SUSPECTED_KEY_COMPROMISE"
    - "UNAUTHORIZED_KEY_USE"
    - "ALGORITHM_OR_PROVIDER_RISK"
    - "POLICY_OR_DATA_SCOPE_CHANGE_REQUIRING_NEW_KEY"

preflight:
  verifyKeyMaterialProvenance: true
  verifyKmsPolicyAndIam: true
  testNewKeyInApprovedScope: true
  verifyReadersSupportKeyVersion: true
  verifyRestoreAndBackupDependencies: true

cutover:
  requireExplicitApproval: true
  activateNewKeyBeforeNewWrites: true
  forbidUnapprovedFallback: true
  requireKeyVersionInWrappedDekMetadata: true
  requireAuditForKeyRoutingChange: true

legacy:
  stopOldKeyForNewWrap: true
  permitControlledOldUnwrapUntilMigrationComplete: true
  rewrapRequired: "per-risk-and-retention-plan"
  destroyOnlyAfterDependencyCheck: true

incidentResponse:
  failClosedOnCompromise: true
  evaluateDekExposure: true
  requireDataImpactAssessment: true
  revokeAffectedGrantsAndSessions: true

evidence:
  recordApproval: true
  recordKeyIdsAndVersions: true
  recordNegativeTests: true
  recordMigrationCoverage: true
  recordDestructionAfterRetention: true
~~~

### What implementations must fill in

1. **Concrete timing parameters**: approved review cadence and cryptoperiod per key type—never leave generic strings in production.
2. **Policy hierarchy**: global minimums, service-specific overrides, and exception/waiver rules.
3. **IAM bindings**: who can actually invoke KMS by key ID, operation, region, and tenant.
4. **Availability targets**: read/write SLAs, rollback paths, retry queues, latency, and recovery goals.
5. **Historical dependencies**: counts of unmigrated DEKs/backups/signatures/tags, cost, and deadlines.
6. **Auditing mechanics**: trusted log sources, retention, live-state verification, and review cadence.

**Never store private keys, secrets, plaintext DEKs, or passwords in policy files.** IDs like `approvalRef`, `policyVersion`, and `keyId` must link to authoritative systems rather than self-asserted text.

## 16. Java 11+ example: evaluating rotation triggers without mutating keys

The snippet below only decides **whether rotation handling is needed** from metadata and risk signals. It **neither creates keys nor mutates KMS/HSM state**; it represents the control-plane evaluation step preceding approvals and technical workflows.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;

public final class RotationPolicyDemo {
    enum KeyState {
        PRE_ACTIVATION, ACTIVE, SUSPENDED,
        DEACTIVATED, COMPROMISED, DESTROYED
    }

    enum RiskSignal {
        NONE, SUSPECTED_EXPOSURE, ALGORITHM_DEPRECATED
    }

    enum Decision {
        NO_ACTION, PLAN_ROTATION, INCIDENT_RESPONSE, REVIEW_STATE
    }

    static final class RotationPolicy {
        final Duration maximumNewUseAge;
        final long maximumNewUseOperations;

        RotationPolicy(Duration maximumNewUseAge, long maximumNewUseOperations) {
            if (maximumNewUseAge == null || maximumNewUseAge.isZero()
                    || maximumNewUseAge.isNegative()
                    || maximumNewUseOperations < 1) {
                throw new IllegalArgumentException("Invalid rotation policy");
            }
            this.maximumNewUseAge = maximumNewUseAge;
            this.maximumNewUseOperations = maximumNewUseOperations;
        }
    }

    static final class KeyRecord {
        final String keyId;
        final String purpose;
        final KeyState state;
        final Instant activatedAt;
        final long newUseOperations;

        KeyRecord(String keyId, String purpose, KeyState state,
                  Instant activatedAt, long newUseOperations) {
            if (keyId == null || keyId.isEmpty()
                    || purpose == null || purpose.isEmpty()
                    || state == null || activatedAt == null
                    || newUseOperations < 0) {
                throw new IllegalArgumentException("Invalid key record");
            }
            this.keyId = keyId;
            this.purpose = purpose;
            this.state = state;
            this.activatedAt = activatedAt;
            this.newUseOperations = newUseOperations;
        }
    }

    static Decision evaluate(
            RotationPolicy policy, KeyRecord key,
            RiskSignal signal, Clock clock) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(signal, "signal");
        Objects.requireNonNull(clock, "clock");

        // Urgent risks must take priority over schedules.
        if (signal == RiskSignal.SUSPECTED_EXPOSURE
                || key.state == KeyState.COMPROMISED) {
            return Decision.INCIDENT_RESPONSE;
        }
        if (signal == RiskSignal.ALGORITHM_DEPRECATED) {
            return Decision.PLAN_ROTATION;
        }

        // Never auto-reactivate suspended/deactivated keys.
        if (key.state != KeyState.ACTIVE) {
            return Decision.REVIEW_STATE;
        }

        Instant now = clock.instant();
        if (now.isBefore(key.activatedAt)) {
            return Decision.REVIEW_STATE;
        }

        boolean ageLimitReached = !now.isBefore(
                key.activatedAt.plus(policy.maximumNewUseAge));
        boolean useLimitReached =
                key.newUseOperations >= policy.maximumNewUseOperations;

        return ageLimitReached || useLimitReached
                ? Decision.PLAN_ROTATION
                : Decision.NO_ACTION;
    }

    public static void main(String[] args) {
        // DEMO ONLY: 90 days is a hypothetical value, NOT a
        // universal recommendation for all key types.
        RotationPolicy demoPolicy =
                new RotationPolicy(Duration.ofDays(90), 1_000_000L);

        Clock now = Clock.fixed(
                Instant.parse("2030-04-15T00:00:00Z"), ZoneOffset.UTC);

        KeyRecord activeKek = new KeyRecord(
                "billing-kek-v2", "DEK_KEY_WRAPPING",
                KeyState.ACTIVE, Instant.parse("2030-01-01T00:00:00Z"),
                200_000L);

        System.out.println("Scheduled: "
                + evaluate(demoPolicy, activeKek,
                        RiskSignal.NONE, now));
        System.out.println("Suspected exposure: "
                + evaluate(demoPolicy, activeKek,
                        RiskSignal.SUSPECTED_EXPOSURE, now));

        KeyRecord suspended = new KeyRecord(
                "billing-kek-v2", "DEK_KEY_WRAPPING",
                KeyState.SUSPENDED, Instant.parse("2030-01-01T00:00:00Z"),
                200_000L);
        System.out.println("Suspended: "
                + evaluate(demoPolicy, suspended,
                        RiskSignal.NONE, now));
    }
}
~~~

**Expected output:**

~~~text
Scheduled: PLAN_ROTATION
Suspected exposure: INCIDENT_RESPONSE
Suspended: REVIEW_STATE
~~~

### What the example illustrates

- **Age and usage** can both act as triggers.
- **Suspected exposure** routes to a dedicated incident response path without waiting for schedules.
- A `SUSPENDED` key is never auto-reactivated merely because a rotation milestone arrives.
- `Duration.ofDays(90)` is demo data, **not a universally applicable cryptoperiod**.

### What is missing for a real system?

- Key inventory verification, trusted `newUseOperations` metering, meter-failure alerts, and per-algorithm ceilings.
- Policies approved per **purpose, risk tier, and key type**, rather than one shared policy object for every key.
- KMS/HSM IAM/key policies, approvals/dual control, and signed or verified inputs.
- State machine with **idempotency, compare-and-swap/revisions**, distributed execution, and race safety.
- Workflows for generating material, client readiness, canaries, cutover, migration/rewrap/re-encryption.
- Emergency suspension, rollback, legacy data retention, logging, and destruction evidence.
- **Fail closed** on unknown provider states without falling back to weak RNGs or unapproved old keys.

## 17. Cutover, rollback, and distributed system failure modes

Rotation must account for multiple services, regions, caches, and in-flight requests.

### 17.1. Publish-before-use, dual-read/single-write

A helpful transition pattern:

- **Prepare:** Key v2 exists in KMS and policies; readers/verifiers are deployed to accept **v1 + v2** per permissions.
- **Cutover:** Writers/signers emit **v2 only** for new outputs; never fall back to v1 automatically if v2 errors.
- **Grace/legacy:** Readers/verifiers handle v1 outputs within approved windows and scopes.
- **Retire:** Once dependencies clear, stop new-use v1 permissions and destroy per procedure.

**Dual-read does not always require keeping every private key active.** Digital signatures need only the old public key to verify; DEKs/KEKs, however, need private/symmetric secrets for decrypt/unwrap until migrated.

### 17.2. Aliases and caching

`currentKey` or `activeKeyId` may be cached inside service instances. If the control plane updates an alias while older apps haven't refreshed, requests keep using the old key. Ensure:

- Clear cutover milestones and **policy revisions**.
- Usage-condition checks at execution time, not only at startup.
- Monitoring output ratios by **actual key ID/version**.
- Cache invalidation, multi-region sync management, and bounded transition windows.
- Blocking v1 new-use at policy enforcement even if stale aliases lag behind.

### 17.3. Rollback does not mean deleting v2

If key v2 has already encrypted real records or signed real documents, rolling routing back to v1 **does not remove new dependencies on v2**. Retain v2 to decrypt/verify those outputs or execute a valid migration plan.

Never delete v2 just because a deployment rolled back. If v2 is suspected compromised, follow **incident response** rather than using rollback to legitimize an unsafe key.

### 17.4. Transactions and idempotency

For encrypted data, **ciphertext + key ID + nonce + tag/AAD metadata** must stay consistent. For rewrap, **wrapped DEK + KEK version** must update together via recoverable transactions/atomic state changes.

Workflows need idempotency tokens, checkpoints, retries/backoff, crash-recovery tests, and random data verification. Never let a restarted job rewrap a DEK multiple times leaving mismatched metadata.

## 18. Testing and rotation completion criteria

Creating a new key alone never proves rotation succeeded.

### Phased tests

| Phase | Required test | Expected result |
| --- | --- | --- |
| Preflight | Verify algorithm, entropy, key type, IAM, and export controls | No mis-purposed key enters use |
| Pre-activation | Attempt production operation with inactive key | **Rejected** per policy |
| Reader readiness | Decrypt/verify v1 and v2 outputs in permitted environment | Both versions handled accurately |
| Cutover | Create new outputs and inspect key ID/version | All new outputs use v2 per plan |
| Negative testing | Use wrong tenant, principal, purpose, operation | Rejected |
| Migration | Test batch rewrap/re-encrypt; simulate crashes/retries | No lost wraps; consistent metadata |
| Multi-region | Check caches/aliases/replicas in all regions | No writer uses the wrong key |
| Legacy validation | Restore backups or verify v1 signatures | Retention processing remains intact |
| Retirement | Attempt new-use operation on v1 | Rejected |
| Destruction readiness | Enumerate all dependent data and backups | Zero paths require the key slated for destruction |

### Metrics to track

- Percentage of new outputs tagged with key version `v2` vs. `v1`.
- Count of wrapped DEKs still bound to the old KEK.
- Count of ciphertexts needing re-encryption, completed counts, and integrity errors.
- Count of clients/verifiers updated with the new public key.
- Count of unexpected `Sign/Decrypt/Unwrap` denials.
- Requests hitting old keys post-cutover, broken down by principal/region.
- Approval evidence, negative test logs, IAM/policy edit timestamps, and final states.

Never watch only `success rate`: if an app still signs with v1 while receivers still accept v1, requests succeed even while **rotation policy is being violated**.

## 19. Emergency rotation on key compromise

**Compromise** is not merely a sped-up scheduled rotation. Address **threat model and historical impact**.

### Conceptual runbook

1. **Isolate:** Suspend/disable the key or revoke principals/grants; block signing/encryption/unwrapping per risk.
2. **Preserve evidence:** Key ID, event logs, timestamps, callers, APIs, copies of key material, issued artifacts, and policy state.
3. **Determine what actually leaked:** Only KMS access credentials, or raw KEK/DEK/private signing key bytes? Which ciphertexts/public keys/tags did the adversary see?
4. **Scope:** Enumerate affected ciphertexts, wrapped DEKs, signatures, JWTs, HMAC webhooks, key agreements, and backups.
5. **Generate fresh keys from trusted sources:** If weak entropy/RNG caused the issue, fix the source before creating new material.
6. **Switch permissions and trust:** IAM, key policies, certificates/JWKS/public keys, partner secrets, and usage paths.
7. **Handle historical data:** Re-encrypt if DEKs leaked; evaluate prior data exfiltration, issued signatures/tokens, and forgery risk.
8. **Monitor and notify:** Per organizational/legal obligations, update owners, partners, auditors, and recurrence-prevention plans.
9. **Retire/destroy:** Destroy only after clearing dependencies, retention evidence, and risks; compromised private keys should not return to normal active use.

### Distinguishing compromise cases

| Leaked asset | Does changing KEK alone suffice? | What must be evaluated |
| --- | --- | --- |
| **KMS API credential** without confirmed material leak | Inconclusive | Abused `Decrypt/Sign/Unwrap` calls, IAM, grants, and key usage |
| **Plaintext KEK** | **Not by itself** | Wrapped DEKs/ciphertexts reachable by adversary, risk of DEK exposure |
| **Plaintext DEK** | **No** | Data re-encryption, historical ciphertexts, backups, and plaintext leaks |
| **Private signing key** | Unrelated to KEK alone | Issued signatures, forgeries, certificates/JWKS/trust, key replacement |
| **HMAC key** | No | Potential forged tags, partner secrets, anti-replay, key versioning |
| **Static ECDH private key** | No | Affected sessions, shared secrets, public key pinning, protocol, forward secrecy |

Never claim rotation **retroactively re-secures previously harvested ciphertexts**. The adversary may already hold copied secrets or decrypted plaintext.

## 20. Common mistakes in rotation policy

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One 90-day schedule for every key | Mismatches purpose, usage, and risk | Set cryptoperiods/triggers by key type and scope |
| Swapping alias without verifying new key material | Believing rotation occurred while reusing old secret | Verify key ID, version, and provenance |
| Assuming automatic KMS rotation re-encrypts DBs | Old ciphertexts or DEKs keep dependencies per semantics | Distinguish logical/material/application rotation |
| Deleting old KEK immediately after cutover | Unmigrated wrapped DEKs become unreadable | Dependency inventory and rewrap/legacy unwrap |
| Only rewrapping after a DEK leaks | Does not stop adversary using captured DEK | Replace DEK, re-encrypt, and assess past data |
| Rotating signing key without distributing public key | Verifiers reject new signatures | Publish-before-use, PKI/JWKS/partner readiness |
| Treating certificate renewal as private-key rotation | Keeps reusing old key material | Generate new pair and reissue cert when rotation is intended |
| Removing old public key too early | Breaks verification of valid historical tokens/signatures | Controlled grace windows/retention |
| Letting HMAC v1 verify forever | Extends forgery window if secret leaks | TTL/retry policy, anti-replay, sunsetting |
| Ignoring nonce/usage limits | GCM nonces can repeat despite recent rotation | Nonce allocation + per-key limits |
| Silent fallback to old key when new key fails | Produces outputs violating policy | Fail closed, approved rollback |
| Ignoring caches/regions | Nodes keep using v1 post-cutover | Revisions, invalidation, negative tests |
| Omitting versions in ciphertexts/tags/manifests | Unknown which key verifies/decrypts | Explicit envelope metadata/key ID |
| Missing owner/custodian | Nobody accountable for decisions and incidents | Key inventory + RACI + approvals |
| Pasting secrets into tickets/logs during rotation | Key material leaks | Use IDs/handles; never expose plaintext keys |
| Destroying keys before testing backup restores | Loss of recoverability | DR tests, retention, and destruction approvals |
| Changing `Sign` rights without checking issued tokens | Old JWTs/signatures remain trusted by receivers | Update trust/revocations and check history |
| Testing only happy paths | Permission errors and stale caches go unnoticed | Negative tests and failure drills |
| Waiting for scheduled cron despite suspected compromise | Compromised secrets remain active | Emergency isolation and event-driven rotation |

## 21. Production rotation policy checklist

1. **Inventory:** Are key ID/version, algorithm, type, purpose, owner, custodian, storage location, and environments/tenants identified?
2. **Threat model:** Are data sensitivity, leak likelihood, key copy count, usage frequency, and compromise impact assessed?
3. **Cryptoperiod:** Are new-use/legacy-processing/retention deadlines clear and tailored per key type and organizational policy?
4. **Triggers:** Beyond schedules, are compromises, IAM abuse, RNG failures, algorithm changes, usage/nonce limits, and partner changes handled?
5. **Lead time:** Is there enough time to generate keys, issue/distribute certs or secrets, test DR, and prepare clients?
6. **Key generation:** Is fresh material generated via suitable CSPRNG/HSM/KMS, without copying old secrets or using predictable seeds?
7. **Pre-activation:** Are new keys blocked from production use prior to approval, with negative tests verified at the provider?
8. **KMS semantics:** Are product behaviors for automatic rotation, material versions, logical keys, imported keys, exportability, and aliases understood?
9. **Separation of duties:** Do key creation, approval, cutover, usage, rotation, destruction, and auditing hold appropriate independent permissions?
10. **DEK/KEK:** Are rewrap vs. re-encrypt and per-version data dependencies distinguished?
11. **AEAD:** For AES-GCM/CTR, are nonce/IV rules and per-key limits enforced rather than relying on calendar rotation to mask nonce bugs?
12. **Signing keys:** Do verifiers hold new public keys/certificates ahead of cutover, with historical verification preserved?
13. **JWT/HMAC:** Are key IDs, caches, grace periods, retries, revocations, and anti-replay handled per purpose?
14. **ECDH/TLS:** Are static/ephemeral agreement keys separated from signing/auth keys, with certs and sessions/trust rotated cleanly?
15. **Cutover:** Do writers/signers choose the right key version, readers/verifiers recognize it, nodes/regions stay consistent, and v1 new-use gets disabled?
16. **Rollback:** Once v2 creates real data/signatures, can the system still decrypt/verify them after a routing rollback?
17. **Migration:** Do rewrap/re-encrypt workflows enforce transactions, idempotency, checkpoints, integrity checks, and progress tracking?
18. **Backup/DR:** Are old backup restores tested, replicas/snapshots evaluated, and destruction blocked while dependencies remain?
19. **Emergency:** On suspected compromise, are immediate isolation, historical impact analysis, and trust/key replacement ready?
20. **Auditing:** Are owner, approver, policy version, key ID, operation, cutover time, negative tests, and migration completion logged without secrets?
21. **Success criteria:** Can you prove zero new outputs use the old key, historical data processes cleanly, and all exceptions are approved?
22. **Destruction:** Destroy only after dependency/retention checks pass, with evidence covering material, grants, and backups per KMS/HSM model?

### Key takeaways

**Rotation policy** must define **triggers, cryptoperiods, responsibilities, new key creation, cutover, dependency handling, rollback, revocation, and destruction**. A single recurring schedule does not fit all keys; implement **purpose- and risk-based policies** with an emergency path for suspected compromises. **KMS automatic rotation** does not automatically replace every key resource or re-encrypt all data. With **envelope encryption**, rotating a **KEK** may only need **DEK rewrapping**, whereas replacing a **DEK** can require **re-encrypting data**; if a DEK leaks, rewrapping does not restore secrecy. For **digital signatures, JWTs, HMAC, and ECDH/TLS**, address verifier distribution, trust, and active data/sessions. Policy only works when **enforced across IAM/KMS/HSM, applications, key inventory, auditing, and lifecycle workflows**; rotation finishes only when evidence proves both new writes and historical dependencies are safely handled.
