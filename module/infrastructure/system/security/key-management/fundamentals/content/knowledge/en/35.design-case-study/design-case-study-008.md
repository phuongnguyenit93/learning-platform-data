# Designing Multi-Tenant Keys

In the **Design Case Study** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson develops a key management design for a multi-tenant B2B SaaS platform. Each tenant owns separate business data and may require different levels of isolation, storage residency, retention periods, and key control capabilities. The design must protect data against cross-tenant access, limit impact if a key or workload is compromised, and support rotation, backup, recovery, and offboarding at scale.

The lesson moves from requirements and threat modeling through key hierarchy architecture, envelope encryption, authorization, lifecycle, operations, and testing. Service names and numbers in the case study are illustrative assumptions; when implementing, map them to actual KMS/HSM services, cloud accounts, regions, and organizational policies.

## 1. Case Study Context

Suppose a company operates a SaaS platform managing orders, invoices, and documents for enterprises. A deployment serves thousands of tenants; each tenant has multiple users, projects, and data stored across databases and object storage. Certain tenants have contractual obligations around data residency, key ownership, or long retention periods.

Business assumptions:

- Every tenant's data must be isolated at both the application and cryptographic layers.
- A user may access only tenants authorized by their identity and authorization context.
- Stored data is encrypted using authenticated encryption.
- Key material is generated and protected by KMS/HSM; applications never store master keys in the database.
- Each tenant can be upgraded to dedicated keys or customer-managed keys.
- The system supports rotation without losing the ability to read historical data.
- Backups and disaster recovery must preserve mappings among ciphertext, wrapped DEKs, and key versions.
- Tenant deletion must comply with retention, legal hold, and destruction policies.

This is the core multi-tenant key management problem: the key architecture must balance isolation, cost, operational complexity, and recoverability.

## 2. Functional and Non-Functional Requirements

| Area | Requirement |
|---|---|
| Confidentiality | Tenant A cannot decrypt Tenant B's data |
| Integrity | Tampering with ciphertext, wrapped DEKs, or critical metadata must be detected |
| Authorization | Every key operation is bound to principal, tenant, action, and purpose |
| Isolation | A single misconfiguration or compromise does not automatically grant access across all tenants |
| Lifecycle | Supports create, activate, rotate, retire, revoke, recover, and destroy |
| Availability | KMS/HSM outages do not cause key loss or unplanned unrecoverable data loss |
| Scalability | Provisioning, encryption, and rotation scale as tenant counts grow |
| Auditability | Traceable who used which key, for which tenant, and why |
| Residency | Keys and data stay within committed storage regions |
| Customer control | Supports choosing platform-managed keys or customer-managed keys |
| Portability | Supports migrating tenants, regions, or key providers without data loss |

Requirements must be quantified in real designs—for example, KMS call latency budgets, RTO/RPO, tenants per partition, cryptoperiods, retention, and minimum isolation levels.

## 3. Threat Model for Multi-Tenant Environments

Assets to protect include plaintext, ciphertext, DEKs, KEKs, key metadata, tenant-to-key mappings, KMS policies, workload identities, backups, and audit records.

Adversaries or faults that create risk:

- Attacker steals a user token belonging to one tenant.
- Tenant administrator attempts to access another tenant's data by changing the tenant ID in requests.
- An authorization bug causes a service to trust a client-supplied tenant ID without verifying membership.
- SQL injection or a database snapshot leaks ciphertext and metadata.
- A compromised application workload calls KMS with overly broad permissions.
- An insider with database or KMS administration privileges attempts to decrypt data.
- A bug in caches or key resolvers picks another tenant's key.
- KMS policies use wildcards or context conditions missing tenant binding.
- Backup/restore executes into the wrong tenant or region.
- A shared key is exposed, impacting multiple tenants simultaneously.
- A tenant offboards, yet keys are deleted before retention or legal holds expire.

The design must assume database metadata can be read or tampered with unauthorizedly, requests can carry forged tenant IDs, and events can arrive late or duplicated. Never treat a client-supplied tenant ID as proof of authorization.

## 4. Trust Boundaries and Isolation Principles

A multi-tenant platform spans multiple boundaries:

1. Identity boundary: user/service identities and tenant memberships.
2. Application boundary: APIs, services, background workers, and tenant context.
3. Data boundary: database rows, object prefixes, partitions, and backups.
4. Cryptographic boundary: keys, key versions, wrapping operations, and encryption contexts.
5. Administrative boundary: operators, key owners, security approvers, and customer administrators.
6. Recovery boundary: accounts, regions, backup vaults, and recovery identities.

Encrypting with dedicated keys does not replace API/database authorization. Conversely, row-level security does not replace cryptographic context binding. Multiple layers are required so no single bug causes cross-tenant disclosure.

Foundational principles:

- Derive tenant context from verified identities and authorization services.
- Key resolvers return only key references belonging to the verified tenant.
- KMS/HSM authorization validates tenant scope and action.
- Ciphertext is authenticated against tenant/object context via AAD.
- DEKs are created per object or appropriate data unit.
- Key material does not leave KMS/HSM unnecessarily.
- Key administration, data administration, and auditing privileges are separated.
- All tenant-to-key mapping changes are audited and concurrency-controlled.

## 5. Key Isolation Models

No single model fits every tenant. Multiple tiers can be offered:

| Model | How It Works | Pros | Limitations |
|---|---|---|---|
| Shared platform key | Multiple tenants share one KEK; separate DEKs per object | Low cost and key count, simple operations | Larger blast radius; isolation leans heavily on policies and context |
| Per-tenant logical key | Each tenant has a separate key in the same KMS account/project | Smaller blast radius, clear mapping, per-tenant rotation | Increases key count, quotas, policies, and operational overhead |
| Per-tenant account/project | Tenant keys reside in a separate administrative boundary | Stronger isolation and audit boundary | Provisioning, networking, quotas, and DR are complex |
| Dedicated HSM partition/cluster | Large or regulated tenants use a separate HSM boundary | Stronger hardware and administrative isolation | High cost, capacity limits, and operational effort |
| Customer-managed key (CMK) | Customer owns the key in their KMS and grants access to SaaS | Customer controls disable/revoke and key audits | Cross-account IAM dependencies, availability, and support coordination |
| Hold-your-own-key (HYOK) | Customer keeps keys in their own system; SaaS calls remote operations or integrations | High control over key material | Latency, availability, integration, and support complexity |

A shared platform key can still satisfy certain requirements if the threat model accepts it and tenant binding is properly enforced. However, if the commitment is that compromising one tenant does not affect decryptability of other tenants, a per-tenant key boundary or stronger is usually more appropriate.

## 6. Model Selected for the Case Study

The platform offers three tiers:

- **Standard:** each tenant has a dedicated logical KEK in KMS; DEKs are generated per object or data unit.
- **Isolated:** each tenant has a dedicated KMS key resource and policy boundary, optionally separated by account/project or region.
- **Customer-managed:** the tenant supplies a key reference in their own KMS; SaaS receives only granted operation permissions.

New tenants default to Standard. Tenants with contractual mandates, heightened data sensitivity, or stricter blast-radius requirements move to Isolated. Customer-managed is enabled only after verifying cross-account authorization, key availability, auditing, and recovery responsibilities.

Never market the Standard tier as hardware-isolated if it actually uses only logical key separation inside a shared KMS account. Isolation guarantees must be described accurately in service documentation and contracts.

## 7. Key Hierarchy and Envelope Encryption

A common design uses envelope encryption:

- **DEK (Data Encryption Key):** encrypts the actual data.
- **KEK (Key Encryption Key):** wraps/unwraps DEKs.
- **KMS/HSM protected root:** protects KEKs or executes key operations via the provider's internal mechanisms.

In the per-tenant model, each tenant has a separate KEK. Each object or data unit has a separate DEK. Ciphertext and wrapped DEKs are stored alongside non-secret metadata.

~~~mermaid
flowchart TD
    R[KMS/HSM protected root] --> T1[Tenant A KEK]
    R --> T2[Tenant B KEK]
    T1 --> A1[Wrap DEK A-Object-1]
    T1 --> A2[Wrap DEK A-Object-2]
    T2 --> B1[Wrap DEK B-Object-1]
    A1 --> DA[DEK A-Object-1]
    A2 --> DB[DEK A-Object-2]
    B1 --> DC[DEK B-Object-1]
    DA --> CA[Encrypt Tenant A data]
    DB --> CB[Encrypt Tenant A data]
    DC --> CC[Encrypt Tenant B data]
~~~

This diagram is a logical model. With KMS-managed keys, the root/master key may be fully managed by the provider and never exposed as an application-readable key resource. With BYOK, customer-managed keys, or HSM hierarchies, actual boundaries vary by provider.

Never store root keys in the database or configuration files. Applications store only key references and KMS-returned ciphertext blobs.

## 8. Per-Tenant KEK and Per-Object DEK

Per-tenant KEKs establish an administrative boundary per tenant. A KEK can wrap many tenant DEKs, but should not be used directly as the data encryption key for every object.

Per-object DEKs help:

- Reduce the volume of ciphertext directly dependent on the same DEK.
- Allow re-encrypting one object without touching the entire tenant.
- Contain blast radius when a DEK is exposed.
- Bind metadata, AAD, and lifecycle per object.
- Support per-object data deletion when retention policies permit.

Generating one DEK per object increases wrapped key counts and KMS calls. DEKs can alternatively be scoped per record group, file, backup set, or data partition depending on volume and threat model. When scoping DEKs per batch, explicitly document data scope and blast radius.

Never use one global DEK across all tenants. Also never reuse the same key for encryption, HMAC, signing, and TLS; maintain strict purpose separation.

## 9. Metadata for Ciphertext Envelopes

Each encrypted object needs sufficient metadata to resolve the right key and parameters on decryption:

| Field | Meaning |
|---|---|
| format_version | Envelope format version |
| tenant_ref | Canonical/opaque tenant identifier |
| object_ref | Object or data unit ID |
| key_ref | Logical key reference or KMS resource ID |
| key_version | Explicit version if provided by the provider |
| algorithm | Allowlisted algorithm and mode |
| nonce | Data encryption nonce/IV |
| ciphertext | Encrypted data and tag per format |
| wrapped_dek | DEK wrapped by the KEK |
| wrapping_key_ref | Key used to wrap the DEK |
| wrapping_key_version | Wrapping key version if applicable |
| aad_version | Canonical AAD schema version |
| created_at | Metadata creation timestamp |

Metadata is not secret, yet can be sensitive regarding topology and tenants. Restrict read permissions and avoid exposing internal key references in public logs.

Never trust metadata merely because it sits next to ciphertext in the database. Use AEAD AAD to bind critical fields and KMS encryption context to bind tenant/purpose inside key operations.

## 10. Tenant Identity and Authorization Context

Tenant IDs must come from verified security contexts, such as validated claims or membership lookups. Never take a tenant ID from query parameters or request bodies and use it directly to select keys.

Flow for determining tenant context:

1. Authenticate the user/service token.
2. Verify issuer, audience, expiry, and token integrity.
3. Verify the principal holds membership and permission for the action in that tenant.
4. Build an immutable request context containing canonical tenant ID, principal, purpose, and correlation ID.
5. Pass this context to data access and key services.
6. The key service validates mapping and policy before returning key references or calling KMS.

When a service receives internal requests from another service, authenticate workload identity and pass tenant context under a protected contract. Never trust client-settable tenant headers.

## 11. KMS Encryption Context and AEAD AAD

These two mechanisms serve related purposes at different layers:

- **KMS encryption context:** metadata sent with KMS operations that policies can use to constrain operations and providers typically authenticate alongside the ciphertext blob.
- **AEAD AAD:** additional unencrypted data authenticated together with ciphertext by an AEAD algorithm such as AES-GCM.

Logical context example:

~~~json
{
  "tenant_id": "tenant-7f31",
  "purpose": "invoice-document",
  "object_id": "invoice-2026-00128",
  "environment": "production"
}
~~~

These fields must be built from trusted server-side context using canonical serialization. Never let clients choose tenant or purpose arbitrarily. Because providers treat encryption context as plaintext metadata, exclude PII and secrets.

KMS context does not replace payload AEAD AAD. If a wrapped DEK is bound to a tenant while ciphertext data is not bound to the object/tenant, an application-layer mapping bug could still pair the wrong ciphertext. Authenticate both the wrapped DEK operation and payload metadata.

## 12. Canonical AAD and Tamper/Swap Resistance

AAD must be serialized deterministically. If the same object has multiple JSON representations, altering field order, encoding, or normalization can break decryption or cause inconsistent bindings.

Design rules:

- Choose an explicit schema version.
- Standardize UTF-8, field names, types, and encoding.
- Reject duplicate fields.
- Use the server-derived canonical tenant ID.
- Include object ID, purpose, and data format version.
- Exclude fields that mutate after encryption unless an update strategy exists.
- Persist enough metadata to reconstruct AAD identically on decryption.

AAD is not secret and does not encrypt content; it binds integrity only. If tenant/object metadata must be hidden from database readers, enforce separate data controls or encrypt metadata.

## 13. Encryption Flow for an Object

With an authenticated tenant:

1. Authorization service verifies the principal may write objects in the tenant.
2. Data service creates the object ID and immutable tenant context.
3. Key service looks up the tenant-to-key mapping in the trusted registry.
4. KMS/HSM generates a DEK or issues a test/production DEK per policy.
5. The DEK encrypts the payload using AEAD.
6. Tenant/object/purpose context is passed into both KMS encryption context and payload AAD.
7. Plaintext DEK is cleared from memory as soon as runtime capabilities allow.
8. Ciphertext, wrapped DEK, and metadata are persisted consistently.
9. Audit event logs key reference, tenant reference, operation, and outcome.

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Application API
    participant AUTH as Authorization
    participant KS as Key Service
    participant KMS as KMS/HSM
    participant DB as Storage
    U->>API: Create object
    API->>AUTH: Verify tenant membership and action
    AUTH-->>API: Trusted tenant context
    API->>KS: Encrypt request + tenant/object context
    KS->>KMS: Generate/wrap DEK with tenant KEK
    KMS-->>KS: Plaintext DEK + wrapped DEK
    KS->>KS: AEAD encrypt using canonical AAD
    KS->>DB: Store ciphertext + wrapped DEK + metadata
    KS-->>API: Object reference
~~~

In production, specific KMS APIs may return plaintext DEKs alongside encrypted DEKs, or offer alternate operations. Constrain where plaintext DEKs reside and never write them to logs, traces, heap dumps, or queues.

## 14. Decryption Flow for an Object

Decryption is the most sensitive point for cross-tenant access:

1. Authenticate the principal and derive tenant context server-side.
2. Verify read permission for the object inside the tenant.
3. Load the encrypted envelope and validate format version.
4. Compare tenant/object references in metadata against trusted context.
5. Look up active key mapping and confirm the key belongs to that tenant.
6. Call KMS unwrap with the exact key reference and encryption context.
7. Use the DEK to AEAD-decrypt with canonical AAD.
8. Return plaintext only after authentication tag validation succeeds.
9. Record success/failure audits with correlation ID.
10. Clear plaintext DEKs and sensitive buffers where possible.

If tenant metadata mismatches, fail closed before calling decrypt. Never iterate across other tenants' KEKs until one succeeds.

## 15. Key Registry and Tenant-to-Key Mapping

The key registry stores mappings between tenants and key references. It never stores raw key material.

A logical record may include:

| Field | Example |
|---|---|
| tenant_id | tenant-7f31 |
| key_profile | standard |
| key_ref | kms://region-a/keys/tenant-7f31 |
| active_version | version-12 |
| region | region-a |
| key_status | active |
| owner | tenant-platform-security |
| created_at | timestamp |
| rotation_due_at | timestamp |
| policy_version | 4 |

Registry requirements:

- Constrain writes using a dedicated service identity.
- Enforce authorization and tenant scoping on read paths.
- Audit all changes to `key_ref`, profile, version, and status.
- Protect against race conditions during rotation or migration.
- Maintain backups/recovery and integrity protection.
- Enforce unique constraints ensuring one active mapping per policy.
- Prevent tenant admins from repointing mappings arbitrarily without approval.

Never let applications read key references from an integrity-unprotected config table and call KMS blindly. The key registry is a critical control-plane asset.

## 16. Authorization at KMS/HSM

Application authorization and KMS authorization must both be enforced. A request authorized to read an object does not mean the workload should be allowed to decrypt every key.

KMS policies should constrain:

- Allowed principals/workload identities.
- Specific key resources or tenant key sets.
- Actions such as `GenerateDataKey`, `Encrypt`, `Decrypt`, `ReEncrypt`, or `Sign`.
- Encryption context such as tenant ID, purpose, and environment where conditions are supported.
- Account/project/region and network endpoints.
- Credential and session lifetimes.

Logical policy example:

~~~yaml
policy_name: tenant-data-decrypt
effect: allow
principal: workload:invoice-reader
resource: tenant-key-reference-from-registry
actions:
  - decrypt
conditions:
  tenant_id: trusted-request-context
  purpose: invoice-document
  environment: production
default_effect: deny
explicit_denies:
  - export_key_material
  - update_key_policy
  - schedule_key_deletion
~~~

This is pseudo-policy, not directly loadable syntax for a specific KMS. Real policies must use the provider's identity and condition semantics. If one workload holds permission to decrypt all tenant keys, application layers may still isolate normally, yet compromising that workload creates a massive blast radius.

## 17. Separation of Duties and Responsibilities

A responsibility model may include:

- Tenant user: operates on data within the tenant.
- Tenant administrator: manages users and tenant settings; holds no default direct key usage rights.
- Application workload: performs encrypt/decrypt under authorization context.
- Key service: validates mappings, purposes, and policies.
- Key administrator: manages key resources and lifecycles.
- Security approver: approves high-risk operations.
- Auditor: reads audit evidence without key usage permissions.
- Customer key administrator: manages customer-managed keys within the customer's boundary.

Whoever modifies key policies should not self-approve those changes. Database administrators should not by default hold KMS decrypt permissions. Separation of duties reduces the chance a single insider or compromised credential can both alter data and decrypt it.

## 18. Tenant Provisioning and Key Onboarding

When creating a tenant:

1. Generate a canonical tenant ID and set status to Pending.
2. Select key profile per contract and region.
3. Provision or link the tenant KEK inside KMS/HSM.
4. Configure policies, grants, and audit routing.
5. Persist key mapping in the registry using a transaction or idempotent saga.
6. Test an encrypt/decrypt operation under workload identity.
7. Verify backup/replica and recovery paths if required.
8. Transition tenant to Active once all preconditions pass.

Do not allow tenant data writes before key mappings and policies are ready. If provisioning fails after creating the key but before committing the registry, workflows must recover the resource by provisioning job ID rather than leaking unbounded orphan keys.

For customer-managed keys, onboarding also requires verifying cross-account permissions, key policies, region, key state, audit visibility, emergency contacts, and procedures when a customer revokes access.

## 19. Rotation for Per-Tenant KEKs

Rotation can be executed independently per tenant:

1. Identify tenant, key owner, and rotation trigger.
2. Check dependencies, backups, and current key state.
3. Create a new key version or key resource per provider semantics.
4. Verify policy and attributes of the new version.
5. Activate the new version for wrap operations.
6. If needed, rewrap DEKs from the old KEK to the new KEK.
7. Verify unwrap and decryption on sample data.
8. Monitor operations still referencing the old KEK.
9. Retain the old KEK for backups/archives per retention.
10. Retire/destroy only when dependency reviews and approvals pass.

~~~mermaid
flowchart TD
    A[Rotation due for tenant] --> B[Preflight: owner, policy, dependency]
    B --> C{Checks pass?}
    C -->|No| X[Pause and alert]
    C -->|Yes| D[Create KEK version v2]
    D --> E[Activate v2 for new wraps]
    E --> F[Rewrap DEKs if provider requires]
    F --> G[Verify unwrap and data decrypt]
    G --> H[Monitor old version use]
    H --> I[Retire old version when safe]
    I --> J[Destroy only after retention and approval]
~~~

If KMS manages versions under a single logical key and automatically picks prior versions on unwrap, rewrapping may be unnecessary. If replacing the key resource itself, wrapped DEKs may require rewrapping. Never apply a rigid process without understanding provider semantics.

## 20. How Rewrap and Re-Encryption Differ

| Operation | What Changes | Ciphertext Payload |
|---|---|---|
| Internal KMS KEK rotation | Key material version of the KEK | Can remain unchanged |
| DEK rewrap | Wrapped DEK and wrapping key reference | Usually unchanged |
| DEK rotation | New DEK | Must re-encrypt payload or write new object version |
| Data format migration | Envelope/metadata schema | May require reading and rewriting |
| Tenant migration | Tenant key mapping and potentially KEK | Depends on policy and isolation tier |

Rewrapping keeps DEKs and payload ciphertext unchanged; it replaces only how the DEK is protected. Re-encryption uses a new DEK to re-encrypt the data. Rewrapping is lighter weight, but does not remediate plaintext DEK compromise.

If a DEK is exposed, rewrapping the old DEK under a new KEK does not make the exposed DEK safe. Generate a fresh DEK and re-encrypt affected data.

## 21. Customer-Managed Keys, BYOK, and HYOK

Distinguish customer key models carefully:

- **BYOK (Bring Your Own Key):** customer supplies key material or imports a key into the platform's KMS via supported mechanisms. Post-import, key operations may be managed by the platform KMS.
- **Customer-managed key:** customer owns the key resource inside their own KMS and grants permissions to SaaS workloads.
- **HYOK (Hold Your Own Key):** customer retains key control inside their own system; SaaS may invoke remote key operations or integrations.

Questions to clarify:

- Who controls key material and who can disable/destroy it?
- Are KMS APIs in the same region/account?
- Which cross-account principals are granted permissions?
- If the customer revokes access, how does the application handle existing data?
- Are there SLAs and availability agreements for key operations?
- Who owns backup/recovery and incident response?
- Can keys be exported/ported by contract?
- Which audit events are visible to both customer and SaaS?

Never treat BYOK, CMK, and HYOK as identical models. Ownership, key material location, and operational responsibilities differ substantially.

## 22. Backups, Multi-Region, and Disaster Recovery

Multi-tenant key design must ensure ciphertexts and key dependencies recover together.

Backups must preserve:

- Ciphertext and envelope metadata.
- Wrapped DEKs.
- Key references/versions and provider/region mappings.
- AAD schema versions and encryption contexts needed to reconstruct operations.
- Manifests, checksums/signatures, and backup timestamps.
- Tenant ownership and retention/legal hold metadata.

Key recovery requires:

- Well-understood KMS/HSM replication or backup semantics.
- Dedicated recovery roles, least privilege, and dual control where needed.
- Tested region failovers.
- Integrity-protected backups of tenant-to-key mappings.
- Customer-managed key availability factored into RTO/RPO.
- Old key versions remaining available throughout retention.

~~~mermaid
flowchart LR
    subgraph RegionA[Primary region]
        A1[Tenant registry]
        A2[KMS/HSM tenant KEKs]
        A3[Encrypted data + wrapped DEKs]
    end
    subgraph RegionB[Recovery region]
        B1[Replicated registry]
        B2[Replica/recovery key boundary]
        B3[Backup data + manifest]
    end
    A1 --> B1
    A2 --> B2
    A3 --> B3
    B1 --> R[Recovery workflow]
    B2 --> R
    B3 --> R
~~~

Never assume KMS key replicas automatically inherit key policies, grants, aliases, audit subscriptions, and application configurations. Recovery tests must verify every dependency.

## 23. Migrating Tenants Across Regions or Key Profiles

A tenant may move regions or upgrade from Standard to Isolated. The process must preserve data and audit lineage:

1. Confirm migration request, residency, and approvals.
2. Create the destination key boundary.
3. Configure policies and workload identities.
4. Test encrypt/decrypt in the destination.
5. Copy ciphertext and metadata within authorized bounds.
6. If the destination cannot use old wrapped DEKs, unwrap/rewrap across the two approved boundaries.
7. Verify integrity and object counts.
8. Cut over routing/registry via compare-and-set.
9. Monitor reads/writes post-cutover.
10. Retain source keys for rollback/retention until dependency review completes.
11. Retire source keys after approvals and legal hold checks.

Never change tenant IDs or object IDs inside AAD without a migration plan. If AAD binds the old tenant, altering metadata alone invalidates authentication tags.

## 24. Tenant Offboarding and Crypto-Erasure

When a tenant terminates service, do not destroy keys the instant the account closes. Check:

- Contractual obligations and retention periods.
- Legal holds, disputes, or investigations.
- Backups/archives still holding ciphertext.
- Customer-requested data exports.
- Wrapped DEKs lingering in replicas or other regions.
- Whether customer-managed keys are still held or already revoked by the customer.
- Whether crypto-erasure or logical deletion is required.

Workflow:

1. Transition tenant to Offboarding and block new writes.
2. Verify owner, contracts, retention, and legal holds.
3. Export/return data per agreement.
4. Build a dependency inventory for keys and wrapped DEKs.
5. Delete data per policy, keeping tombstones against unintended restore.
6. Wait for retention expiry or obtain crypto-erasure approval.
7. Disable/revoke key operations at the right milestone.
8. Destroy keys once eligible and evidenced.
9. Inspect backups, replicas, escrow, and audits.
10. Archive destruction evidence containing no key material.

Crypto-erasure is effective only if all copies of key material or required wrapping paths become unrecoverable. If plaintext DEKs, raw keys, or other copies persist, destroying a single KEK alone may not eliminate decryptability.

## 25. Per-Tenant Auditing and Monitoring

Audit events should carry sufficient metadata for investigation:

- Tenant reference and object reference.
- Key ID/version and purpose.
- Principal/workload identity.
- Action: `generate`, `wrap`, `unwrap`, `encrypt`, `decrypt`, `rotate`, `disable`, or `destroy`.
- Request/correlation ID and timestamp.
- KMS/HSM source, region, and policy decision.
- Success/failure and error category.
- Approval/incident/change reference where applicable.

Never log plaintext DEKs, KEK bytes, private keys, passwords, plaintext, or tokens.

Monitoring should detect:

- A workload invoking a key belonging to an out-of-scope tenant.
- A tenant showing abnormal spikes in decrypt/unwrap calls.
- Multiple tenants rotated simultaneously outside change windows.
- Keys disabled/revoked while workloads still hold dependencies.
- Unapproved modifications to tenant key mappings.
- Rising KMS context or AAD mismatches.
- Backup restore failures due to missing key versions.
- Revoked or unavailable customer-managed keys.

Audit platforms should separate privileges from key administrators and database administrators. Tenant customers may receive scoped audit views for their own tenant without seeing other tenants' metadata.

## 26. Containing Blast Radius

Blast radius depends on more than key count. Evaluate:

- How many tenant keys can a single principal invoke?
- How many DEKs does a single KEK protect?
- How many objects does a single DEK encrypt?
- Do key policies use wildcards?
- How many tenants are affected by one region/account failure?
- How many requests can a key resolver bug misroute?
- How many tenants' mappings or policies can one administrator alter?

Blast-radius reduction controls:

- Dedicated per-tenant key resources for high-isolation tenants.
- Per-object DEKs or narrow DEK scopes.
- Workload identities separated by service and purpose.
- KMS context conditions and default deny.
- Account/project/region partitioning for appropriate tiers.
- Per-tenant/key rate limiting and anomaly detection.
- Dual control for sensitive policies, imports, restores, and destruction.
- Canary rotation and bounded batches.

A single shared application role authorized to decrypt every tenant's keys remains a concentrated risk. Where strong isolation is required, consider tenant-group workload identities, broker services with dedicated authorization, or separated key boundaries.

## 27. Performance, Quotas, and Cost

Per-tenant keys improve isolation yet increase key resources, policies, audit events, rotation jobs, and quota consumption. Per-object DEKs increase wrapped key metadata and may raise KMS calls.

Optimizations:

- Use native `GenerateDataKey`/envelope encryption to avoid managing raw keys manually.
- Cache metadata/key references rather than caching raw DEKs longer than necessary.
- Use bounded concurrency for KMS operations.
- Batch-rewrap per tenant with checkpoints.
- Match key profiles to risk levels instead of provisioning dedicated HSMs for every tenant.
- Monitor quotas, latency, throttling, and cost per tenant.
- Avoid calling KMS for every byte or every database field if encrypting by reasonable data units is viable.

Caching plaintext DEKs lowers latency at the expense of longer key material lifetime and wider blast radius. When caching, enforce short TTLs, memory protection, tenant-bound cache keys, eviction, best-effort zeroization, and auditing. Never use shared caches lacking tenant namespaces.

## 28. Failure Modes and Handling

| Failure | Impact | Handling Approach |
|---|---|---|
| Unknown tenant context | Risk of choosing wrong key | Fail closed before calling KMS |
| Key registry unavailable | Cannot resolve key | Use integrity/consistency-checked replica; never guess keys |
| KMS throttling | Slow or failing encrypt/decrypt | Backoff, bounded concurrency, and queuing |
| KMS outage | Unable to unwrap DEKs | Fail closed; trigger rehearsed DR |
| Wrong encryption context | KMS denies decryption | Inspect tenant/purpose/object mappings |
| AEAD tag failure | Ciphertext/AAD/key wrong or tampered | Halt, preserve original data, and investigate |
| Tenant key disabled | Tenant data unreadable | Verify reason, owner, and compromise state before re-enabling |
| Rotation timeout | Unclear if version was created | Reconcile via request/idempotency reference |
| Customer revokes CMK | SaaS can no longer decrypt | Follow customer key outage/offboarding contract |
| Region failover | Keys/metadata out of sync | Execute recovery workflow and verify key versions |
| Registry mapping tampering | Could route to wrong key | Verify integrity, audits, and CAS |
| Tenant offboarding restore race | Data/key resurrected unintentionally | Tombstones, anti-resurrection, and restore guards |

Never automatically re-enable a key disabled due to compromise. Also never create a new key with the same ID assuming older ciphertexts can be decrypted by the new key.

## 29. Java Example: Tenant-Aware Envelope Service

The example below illustrates boundaries among authorization context, key resolver, and cryptographic operations. KMS interfaces are application-defined abstractions, not specific cloud provider APIs.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

record TenantContext(String tenantId, String principalId, String purpose) {}

record KeyReference(String tenantId, String keyId, String version) {}

record EncryptedEnvelope(
        String tenantId,
        String objectId,
        String keyId,
        String keyVersion,
        byte[] wrappedDek,
        byte[] nonce,
        byte[] ciphertextAndTag,
        int formatVersion) {}

interface TenantAuthorizer {
    void requireWrite(TenantContext context, String objectId);
    void requireRead(TenantContext context, String objectId);
}

interface TenantKeyResolver {
    KeyReference resolveActiveKey(String trustedTenantId, String purpose);
    SecretKey unwrapDek(
            KeyReference key,
            byte[] wrappedDek,
            String trustedTenantId,
            String purpose) throws GeneralSecurityException;
    WrappedDek generateAndWrapDek(
            KeyReference key,
            String trustedTenantId,
            String purpose) throws GeneralSecurityException;
}

record WrappedDek(SecretKey plaintextDek, byte[] wrappedDek) {}

public final class TenantEnvelopeService {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_BITS = 128;

    private final TenantAuthorizer authorizer;
    private final TenantKeyResolver keyResolver;
    private final SecureRandom random = new SecureRandom();

    public TenantEnvelopeService(
            TenantAuthorizer authorizer,
            TenantKeyResolver keyResolver) {
        this.authorizer = authorizer;
        this.keyResolver = keyResolver;
    }

    public EncryptedEnvelope encrypt(
            TenantContext trustedContext,
            String objectId,
            byte[] plaintext) throws GeneralSecurityException {

        authorizer.requireWrite(trustedContext, objectId);
        KeyReference key = keyResolver.resolveActiveKey(
                trustedContext.tenantId(),
                trustedContext.purpose());

        if (!key.tenantId().equals(trustedContext.tenantId())) {
            throw new SecurityException("Tenant/key mapping mismatch");
        }

        WrappedDek generated = keyResolver.generateAndWrapDek(
                key,
                trustedContext.tenantId(),
                trustedContext.purpose());

        byte[] nonce = new byte[NONCE_LENGTH];
        random.nextBytes(nonce);
        byte[] aad = canonicalAad(
                trustedContext.tenantId(), objectId, 1);

        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    generated.plaintextDek(),
                    new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(aad);
            byte[] ciphertext = cipher.doFinal(plaintext);

            return new EncryptedEnvelope(
                    trustedContext.tenantId(),
                    objectId,
                    key.keyId(),
                    key.version(),
                    generated.wrappedDek(),
                    nonce,
                    ciphertext,
                    1);
        } finally {
            // Best-effort only: provider/JVM may retain internal key copies.
            Arrays.fill(aad, (byte) 0);
            // The DEK SecretKey lifecycle must be handled by the KMS/provider
            // abstraction; do not assume this reference can be zeroized here.
        }
    }

    public byte[] decrypt(
            TenantContext trustedContext,
            EncryptedEnvelope envelope) throws GeneralSecurityException {

        authorizer.requireRead(trustedContext, envelope.objectId());

        if (!trustedContext.tenantId().equals(envelope.tenantId())) {
            throw new SecurityException("Cross-tenant envelope access denied");
        }
        if (envelope.formatVersion() != 1) {
            throw new SecurityException("Unsupported envelope format");
        }

        KeyReference key = new KeyReference(
                trustedContext.tenantId(),
                envelope.keyId(),
                envelope.keyVersion());

        SecretKey dek = keyResolver.unwrapDek(
                key,
                envelope.wrappedDek(),
                trustedContext.tenantId(),
                trustedContext.purpose());

        byte[] aad = canonicalAad(
                trustedContext.tenantId(),
                envelope.objectId(),
                envelope.formatVersion());
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    dek,
                    new GCMParameterSpec(TAG_BITS, envelope.nonce()));
            cipher.updateAAD(aad);
            // Plaintext is returned only after GCM tag verification succeeds.
            return cipher.doFinal(envelope.ciphertextAndTag());
        } finally {
            Arrays.fill(aad, (byte) 0);
        }
    }

    private static byte[] canonicalAad(
            String tenantId,
            String objectId,
            int formatVersion) {
        // Production code should use a versioned, unambiguous canonical
        // encoding with length prefixes or a rigorously defined serialization.
        String value = "tenant=" + tenantId
                + "|object=" + objectId
                + "|format=" + formatVersion;
        return value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}
~~~

This is an architectural example, not a complete production implementation. Add input validation, unambiguous canonical serialization, plaintext DEK lifecycle handling per provider API, error mapping, auditing, storage transactions, volume-appropriate nonce strategies, and KMS/HSM integration tests. The example also assumes `keyResolver` enforces tenant binding and KMS encryption context on every operation.

Never build `TenantContext` directly from request bodies. Construct it only after authentication and authorization. In production, prefer having KMS/HSM generate DEKs and bring plaintext DEKs into the process only as briefly as required; if the provider supports suitable operations, keep key material out of the application altogether.

## 30. Test Matrix for Multi-Tenant Key Isolation

| Test | Scenario | Expected Result |
|---|---|---|
| Same-tenant decrypt | Tenant A reads object A | Allow; exact plaintext |
| Cross-tenant ID tampering | User A submits Tenant B's ID | Deny before calling KMS |
| Envelope tenant mismatch | Envelope B submitted under context A | Deny |
| Wrong KMS context | Incorrect tenant/purpose context | KMS denies |
| Wrong AAD | Tenant/object AAD differs from encryption time | AEAD authentication failure |
| Registry tampering | Mapping A repointed to Key B | Integrity/authorization failure |
| Workload overprivilege | Workload A tries calling Key B | KMS denies |
| Wrapped DEK substitution | Swap wrapped DEKs between two tenants | Unwrap/decrypt fails |
| Object substitution | Supply ciphertext from another object | AAD/tag failure |
| Retired key version | Read historical data under retained version | Allow per policy |
| Destroyed key version | Ciphertext still depends on missing key | Test detects recovery failure; never assumes success |
| Rotation timeout | Version creation request receives no response | Reconciles without creating duplicates |
| Partial rewrap | Subset of DEKs migrated | Resumes from checkpoint |
| KMS outage | Decrypt cannot reach KMS | Fails closed and alerts |
| Customer key revoked | CMK grant removed | Denies and triggers contract/runbook |
| Backup restore | Restore Tenant A into recovery region | Data/key mappings match Tenant A |
| Tenant offboarding | Tenant under legal hold | Key is not destroyed |
| Audit isolation | Tenant A queries Tenant B audits | Deny |
| Rate abuse | Tenant generates excessive KMS operations | Throttled/rate-limited per policy |
| Cache isolation | Tenant A cached key accessed by request B | Zero cross-tenant cache hits |

Negative tests must verify zero plaintext is returned and zero unintended KMS operations occur. Checking only HTTP 403 is insufficient if the backend successfully called decrypt before denying the response.

## 31. Practical Scenario: A Tenant Requests a Dedicated Key

Tenant Northwind uses the Standard tier and requests upgrading to Isolated due to a new contract. Existing data is already encrypted with per-object DEKs wrapped under its current tenant KEK.

Plan:

1. Verify requirements and regional residency.
2. Provision an isolated KMS key resource inside the new account/project boundary.
3. Configure policy granting access only to approved service workloads.
4. Validate the new key resource via test encrypt/decrypt.
5. Enumerate wrapped DEKs and backups depending on the old key.
6. Batch-rewrap each DEK under the new key with checkpoints.
7. Verify payload decryption using the new wrapped DEK and existing AAD.
8. Cut over the tenant registry to the new key reference via compare-and-set.
9. Monitor operations and errors during cutover.
10. Retain the old key for backups and rollback throughout approved retention.
11. After dependency review, retire and destroy the old key per policy.

Because DEKs and payload ciphertexts do not change during rewrapping, migration avoids reprocessing bulk data. However, if DEKs were exposed or policy mandates rotating data keys, generate fresh DEKs and re-encrypt payloads.

## 32. Practical Scenario: Suspected Workload Compromise

A service account holds permission to decrypt multiple tenant keys due to a wildcard configuration. SIEM detects the service calling decrypt for tenants outside the request context.

Response:

1. Isolate workload identity and revoke suspected sessions/credentials.
2. Halt non-essential decryption jobs.
3. Identify accessed keys, tenants, objects, and time window.
4. Preserve KMS audits, application logs, and network evidence.
5. Narrow policies to tenant scope and purpose allowlists.
6. Verify no raw DEKs or plaintext were persisted in logs/caches/dumps.
7. Assess key/DEK compromise; if key material may have leaked, re-encrypt affected data.
8. Provision a fresh workload identity and roll out via canary.
9. Test cross-tenant denial and monitor for anomalous operations.
10. Complete incident review and update the threat model.

Rotating KEKs alone is insufficient if the attacker captured plaintext DEKs or plaintext data. Pinpoint the exact material exposed.

## 33. Trade-Offs and Architecture Decisions

| Decision | Cost-Efficient Choice | High-Isolation Choice | Decision Question |
|---|---|---|---|
| KEK scope | Shared platform key | Per-tenant key resource | What blast radius is acceptable? |
| Account boundary | Single account/project | Per-tenant or tenant group | What do contracts/regulations require? |
| DEK scope | Per batch/data partition | Per object | Data volume vs. compromise scope? |
| Customer keys | Platform-managed | CMK/HYOK | Who owns availability and recovery? |
| KMS calls | Controlled caching/batching | Direct operation every time | Latency vs. key lifetime? |
| Rotation | Native KMS rotation | Orchestrated per-tenant migration | Does the provider preserve old version semantics? |
| DR | Replication in same boundary | Independent recovery boundary | Required resilience against ransomware/insiders? |

No single tier is automatically best. The architecture should allow upgrading a tenant to a higher isolation tier without rewriting every encryption envelope or application data model.

## 34. Common Mistakes

- **Using one KEK for all tenants without context:** a single policy bug widens blast radius across the whole platform.
- **Trusting client-supplied tenant IDs:** attackers can select another tenant's key.
- **Relying solely on tenant ID in database queries:** ciphertext lacks tenant/object binding via AAD.
- **Granting workloads permission to decrypt all tenant keys:** compromising one service impacts every customer.
- **Sharing DEKs across tenants:** introduces cross-tenant cryptographic coupling.
- **Omitting key version/format version:** makes historical data undecryptable after migrations.
- **Treating KMS encryption context as a substitute for payload AAD:** the two layers protect different scopes.
- **Assuming non-exportable keys are sufficient:** `Decrypt`/`Sign` APIs can still be abused.
- **Rewrapping after DEK compromise:** exposed key material remains valid.
- **Destroying KEKs immediately post-cutover:** backups or archives may become unrestorable.
- **Using caches without tenant namespaces:** risks returning the wrong DEK across requests.
- **Conflating BYOK, CMK, and HYOK:** misrepresents ownership and control responsibilities.
- **Skipping region failover tests:** key replicas and registries may be out of sync.
- **Deleting a tenant before clearing legal holds:** violates retention and destroys evidence.
- **Testing only API HTTP responses:** the backend may still execute out-of-scope decrypts.

## 35. Multi-Tenant Key Design Checklist

- [ ] Threat model and data classification exist per tenant tier.
- [ ] Tenant identity is authenticated and authorized before resolving keys.
- [ ] Tenant-to-key registry has integrity, audits, backups, and race protection.
- [ ] Key isolation tier is described accurately against the actual boundary.
- [ ] Per-tenant KEKs or stronger boundaries exist where risk/contracts demand.
- [ ] DEKs are narrowly scoped with purpose separation.
- [ ] Envelopes persist key reference/version, algorithm, and format version.
- [ ] KMS encryption context binds tenant and purpose.
- [ ] AEAD AAD binds tenant/object/format via canonical schema.
- [ ] KMS/HSM policies use least privilege, default deny, and proper conditions.
- [ ] Zero raw key material in databases, logs, source code, or queues.
- [ ] Rotation supports native version semantics or checkpointed rewrap/re-encrypt.
- [ ] Old keys are retained per dependencies, backups, and retention.
- [ ] Customer-managed keys have contracts covering revocation, availability, and recovery.
- [ ] Backups/DR preserve ciphertext, wrapped DEKs, and key mappings consistently.
- [ ] Tenant migration and offboarding enforce approvals, tombstones, and anti-resurrection.
- [ ] Audits/monitoring are tenant-scoped and detect cross-tenant operations.
- [ ] Caches, batches, and concurrency are partitioned by tenant/key scope.
- [ ] Negative tests cover cross-tenant, wrong context/AAD, and registry tampering.
- [ ] Drills cover KMS outages, rotation failures, compromises, and restores.

Secure multi-tenant key design must combine identity, authorization, key isolation, envelope encryption, and metadata integrity. Tenant context must be derived from server-side identity and bound into both KMS operations and AEAD AAD; key registries need integrity and auditing; DEKs/KEKs need blast-radius-appropriate scoping. Combined with rotation, backups, customer-managed keys, offboarding, and cross-tenant testing, a platform can scale tenant count while preserving isolation, recoverability, and operational accountability.
