# Designing Multi-Region Keys

Multi-region key design is the organization of keys, policies, workload identities, encrypted data, and recovery procedures so a system can continue protecting and accessing data when a region fails. A sound design must answer three questions simultaneously: which key is used in each region, how data in the standby region can be decrypted, and who is authorized to fail the system over to another region.

Multi-region is not merely creating a copy of a key in a second region. You must distinguish key material replication, key object/metadata replication, policy replication, data replication, and application failover. These layers can differ in consistency, latency, and administrative authority. A KMS supporting multi-region keys does not automatically mean data, grants, aliases, audits, workload identities, or application configurations are ready for disaster recovery.

This case study designs transaction data encryption across two regions. The core focus is choosing between shared key material across regions and independent regional KEKs, then designing envelope encryption, failover/failback, rotation, residency, access control, auditing, and testing. Region names, RTO/RPO figures, and rules below are scenario assumptions; actual implementations must substitute verified capabilities and semantics of the deployed KMS/HSM.

## 1. Case Study Context

A hypothetical company, **Orchid Commerce**, operates an order and payment platform across two regions:

- **Region A:** primary region serving the majority of current traffic.
- **Region B:** standby region that also serves partial traffic and receives replicated encrypted data.

The system stores order data, customer details, payment states, and audit metadata. Each region runs its own application cluster, database/storage, KMS endpoint, and workload identities. Data is encrypted via envelope encryption: applications encrypt payloads with Data Encryption Keys (DEKs), while Key Encryption Keys (KEKs) inside KMS protect the DEKs.

The scenario to address is prolonged connectivity loss or complete unavailability of Region A. Region B must take over reads and writes within target timelines without needing direct access to Region A's KMS.

## 2. Business Requirements and Recovery Objectives

Sample objectives agreed upon with service owners and data owners:

| Requirement | Case Study Target | Design Implication |
|---|---|---|
| Availability | Region A or B can serve independently | No online dependency on a single KMS endpoint |
| RTO | 30 minutes for critical order flows | Keys, policies, identities, and apps in B must be ready pre-incident |
| RPO | Up to 5 minutes for replicated-acknowledged data | Ciphertext copies and key metadata must follow commit semantics |
| Confidentiality | No plaintext DEKs or raw KEKs in databases/logs | Only KMS/HSM and approved memory boundaries handle key material |
| Integrity | Detect tampered ciphertext/context | Use AEAD and bind AAD/encryption context |
| Isolation | Region A workloads do not use Region B keys by default, and vice versa | Regional IAM, key policies, and network scoping |
| Auditability | Operations traceable in both regions | Audit events shipped to an independent log destination |
| Recovery | Failover does not rely on operators manually extracting raw keys | Pre-provisioned keys, policies, wrapped DEKs, and runbooks |
| Rotation | Rotate KEKs without losing readability of older data | Persist key references/versions and support rewrapping |

The RTO/RPO above are design targets, not automatic guarantees from KMS. Measure real failover durations and confirm database replication, application recovery, quotas, identity federation, and key services all meet targets.

## 3. Distinguishing Replication Layers

Before choosing an architecture, clarify which layer "multi-region" refers to.

| Layer | What Is Replicated | Questions to Verify |
|---|---|---|
| Key material | Same material present across regions | Same cryptographic identity? Who administers replicas? |
| Key object/metadata | ID, algorithm, purpose, state, labels, and version | Are IDs identical or region-specific? |
| Policy/grants | Usage and administration permissions | Do policies auto-sync or deploy independently? |
| Alias/reference | Logical name pointing to a key | Are aliases global or regional? Can they point cross-region by mistake? |
| Ciphertext/data | Databases, objects, and backups | Does replication keep transactions and metadata consistent? |
| Wrapped DEKs | DEKs protected by KEKs | Can the target region unwrap this envelope? |
| Identity/configuration | Roles, workload identities, endpoints, and trusts | Do target-region identities hold proper scopes and permissions? |
| Audit/telemetry | Events from KMS/HSM and applications | Are events delivered independently if one region goes down? |

A design that replicates key material without replicating policies or workload identities can still fail during failover. Likewise, a replicated database whose wrapped DEKs work only in Region A is not ready for recovery in Region B.

## 4. Two Main Choices for Key Material

There are two common architectural approaches. Exact naming and capabilities vary by vendor; verify semantics rather than assuming every KMS behaves alike.

### 4.1. Multi-Region Keys Sharing Key Material

One logical key has resources/replicas across multiple regions, and replicas share the same key material per service capability. Applications call the nearest regional KMS endpoint to perform operations on the corresponding key.

Pros:

- Ciphertext or wrapped DEKs created in one region can be processed in another if the service confirms replica compatibility.
- Reduces the need to rewrap data during failover.
- Simplifies maintaining one logical cryptographic identity for some use cases.
- Can reduce transition steps when shifting traffic between regions.

Trade-offs:

- Having identical key material in multiple regions widens the blast radius of a key compromise.
- Rotation, disablement, or deletion may affect all replicas per service semantics.
- Policies, grants, aliases, states, and audits may still require regional configuration/management.
- Data residency or sovereignty rules may forbid replicating material to certain regions.
- Support for key types, imports, asymmetric operations, and HSM modes may vary.

### 4.2. Independent Regional KEKs

Each region has its own KEK with independent material and lifecycle. DEKs are wrapped with the corresponding KEK. To read data in another region, either a wrapped DEK matching the destination region's KEK must exist, or an approved conversion process is required.

Pros:

- Limits the blast radius of compromise or misconfigured policies to a single region.
- Better aligns with separation of administrative privileges, tenants, environments, and residency.
- Allows rotating/disabling one KEK with minimal direct impact on the other region.
- Simplifies defining separate owners and approvals by region or data domain.

Trade-offs:

- Requires managing more key references, policies, versions, and rotation schedules.
- Requires dual wrapping, rewrapping, or re-encryption for replicated data to be readable in the target region.
- Synchronization of wrapped DEKs and metadata is more complex.
- Failover can fail if DEKs were not wrapped for the standby region.

## 5. Architecture Comparison and Decision for the Case Study

| Criterion | Shared Material Across Regions | Independent Regional KEKs |
|---|---|---|
| Cross-region decrypt | Simpler if provider supports replica semantics | Requires target envelope or rewrap/re-encryption |
| Blast radius | Potentially wider due to shared material | Stronger isolation by region |
| Residency | Must accept material replication within provider scope | Easier to keep material within regional bounds |
| Rotation | Must understand impact on all replicas | Independent rotation, though more versions to track |
| Policy management | Resources/policies may still be regional | Independent policies with clearer boundaries |
| Operational complexity | Fewer key material lifecycles | More keys and envelope workflows |
| Disaster recovery | Fewer rewrap steps | Must guarantee target-region wrapped DEKs are ready |
| Compromise containment | May require replacing material across regions | Can isolate one region if keys are not shared |

**Orchid Commerce's decision:** use independent regional KEKs for production transaction data combined with dual-wrapped DEKs for records authorized to replicate to the peer region. This prioritizes blast-radius isolation and separated governance while pre-staging standby-region envelopes so failover never calls the failed region's KMS.

This decision assumes both regions are approved to store data and wrapped DEKs. If residency rules prohibit moving plaintext DEKs, ciphertext, wrapped DEKs, or metadata out of a region, design regional isolation and data replication differently; never assume dual wrapping is allowed by default.

## 6. Target Architecture

Each region has its own application workloads, database replicas, KMS endpoints, and KEKs. When creating a record, the application generates a DEK in memory, encrypts the payload with AEAD, and produces wrapped DEKs for both regions before acknowledging cross-region durability.

```mermaid
flowchart TB
    subgraph RA[Region A]
      AA[Orders API A]
      KA[KMS A / KEK-A]
      DA[Database A]
      AA -->|Generate DEK / Wrap| KA
      AA -->|Ciphertext + envelope A| DA
    end
    subgraph RB[Region B]
      AB[Orders API B]
      KB[KMS B / KEK-B]
      DB[Database B]
      AB -->|Wrap / Unwrap| KB
      AB -->|Ciphertext + envelope B| DB
    end
    AA -->|Wrap DEK-B request| KB
    DA -->|Replicate ciphertext + both envelopes| DB
    DB -->|Replicate acknowledged state| DA
    KA -->|Regional audit| LA[Independent audit account]
    KB -->|Regional audit| LA
    AA -->|Application audit| LA
    AB -->|Application audit| LA
```

This diagram shows logical architecture. Cross-region KMS calls to wrap DEKs must be approved across networking, data residency, latency, and policy. Provider-supported re-encryption/rewrap mechanisms can replace direct wrapping if their semantics meet requirements; never assume such mechanisms exist without verifying.

## 7. Key Hierarchy and Scope of Each Key

The design uses a straightforward hierarchy:

| Key | Location | Purpose | Scope |
|---|---|---|---|
| KEK-A | KMS/HSM Region A | Wrap/unwrap DEKs for Region A data | Production data domain A |
| KEK-B | KMS/HSM Region B | Wrap/unwrap DEKs for Region B data | Production data domain B |
| DEK | Workload memory as briefly as needed | Encrypt one object/record or small batch | One record or defined scope |
| Signing keys A/B | Regional HSM/KMS or signing service | Sign artifacts/transactions if required | Dedicated purpose and issuer |
| Audit signing/integrity key | Security account or audit service | Protect audit archive integrity | Separated from workload data keys |

Never reuse a single KEK across data encryption, signing, HMAC, and certificate authorities. Keys must have explicit purposes, matching algorithms/usages, and separate policies. CA root keys or long-lived signing keys should not automatically replicate via the same mechanism as data KEKs; they carry distinct trust impact and ceremonies.

## 8. Envelope Encryption and Dual-Wrapped DEKs

When the application creates a record in Region A:

1. Call KMS-A to generate a DEK via supported APIs.
2. Receive plaintext DEK in memory and wrapped DEK-A.
3. Encrypt payload via AEAD such as AES-256-GCM with a key-unique nonce.
4. Send the plaintext DEK to KMS-B's approved wrap mechanism to produce wrapped DEK-B, or use a provider-supported rewrap operation.
5. Persist ciphertext, nonce, tag, AAD metadata, wrapped DEK-A, and wrapped DEK-B.
6. Perform best-effort clearing of the plaintext DEK immediately after the operation.
7. Acknowledge multi-region durability only after envelopes and ciphertext commit per the transaction protocol.

```mermaid
sequenceDiagram
    participant App as Orders API A
    participant KA as KMS A
    participant KB as KMS B
    participant DB as Replicated DB
    App->>KA: GenerateDataKey(KEK-A, context)
    KA-->>App: plaintext DEK + wrapped DEK-A
    App->>App: AEAD encrypt payload
    App->>KB: Wrap/Encrypt DEK under KEK-B
    KB-->>App: wrapped DEK-B
    App->>DB: Commit ciphertext + envelopes + metadata
    DB-->>App: Replication/durability acknowledgement
    App->>App: Best-effort clear plaintext DEK
```

This is a conceptual flow. APIs like `GenerateDataKey`, `Encrypt`, `ReEncrypt`, or HSM wrapping differ across products. When calling KMS-B to wrap a plaintext DEK, the DEK traverses application memory and the network to Region B; TLS, workload identity, memory handling, and residency must all be evaluated. If moving DEKs across regions is prohibited, this form of dual wrapping is unsuitable.

For records created in Region B, the flow mirrors symmetrically: generate the DEK under KEK-B, encrypt the payload in B, and create the wrapped envelope for KEK-A before marking the record replicate-complete. Both directions require separate policies, quotas, and residency checks; never grant a replication role permission to wrap arbitrary keys.

## 9. Metadata Stored Alongside Ciphertext

Encrypted records require enough metadata to decrypt under the right version in the future. Metadata must never contain plaintext keys.

| Field | Purpose |
|---|---|
| `format_version` | Envelope/ciphertext schema version |
| `algorithm` | AEAD algorithm/mode |
| `nonce` | Nonce/IV used for encryption |
| `tag` | Authentication tag if stored separately by format |
| `aad_version` | Additional authenticated data schema version |
| `tenant_ref` | Verified/pseudonymized tenant reference |
| `object_ref` | Immutable object/record ID |
| `purpose` | Encryption purpose |
| `wrapped_dek_a` | DEK wrapped under KEK-A |
| `kek_ref_a` | Key ID/version/region of KEK-A |
| `wrapped_dek_b` | DEK wrapped under KEK-B |
| `kek_ref_b` | Key ID/version/region of KEK-B |
| `created_region` | Originating region |
| `created_at` | Creation UTC timestamp |
| `ciphertext_checksum` | Metadata integrity/reference if needed |

AAD may include tenant, object ID, data classification, and format version to prevent swapping ciphertext across records. AAD must be built from trusted metadata and reconstructed identically on decryption. Never place passwords, unnecessary PII, or key material into AAD or logs.

## 10. Active-Active vs. Active-Passive

**Active-active** allows both regions to accept writes. Each write needs transaction/replication semantics ensuring ciphertext and both wrapped DEKs persist consistently. Handle concurrent updates, duplicate requests, conflict resolution, and idempotency. If one region cannot wrap the DEK for the peer region, the system must explicitly decide whether to reject the write, record a non-DR-protected state, or enter degraded mode.

**Active-passive** routes normal writes to one region while the other receives replication and activates on failover. Consistency is easier to manage, though keys, policies, identities, quotas, and endpoints must still be maintained in the passive region. "Passive" does not mean keys there can go untested.

| Criterion | Active-Active | Active-Passive |
|---|---|---|
| Write availability | Both regions | Primarily one region |
| Conflict handling | More complex | Simpler with single writer |
| Key readiness | Both regions exercise keys continuously | Passive keys must be tested periodically |
| Replication lag | Must monitor bidirectionally | Primarily unidirectional |
| Operational complexity | High | Lower, though failover needs orchestration |
| Suitable use cases | Global traffic, latency-sensitive services | Workloads needing clear DR and single writer |

Orchid selects active-active for stateless APIs, while enforcing database write ownership by partition/tenant to prevent conflicts. Records are marked replicated only once ciphertext and both wrapped DEKs are committed. When that condition cannot be satisfied, the service returns a retryable error or writes only under an approved degraded policy.

## 11. Rules When a Region Becomes Unavailable

When Region A loses connectivity:

1. Health controllers verify the outage across multiple signals rather than a single timeout.
2. The incident commander or authorized failover automation approves shifting traffic.
3. Region B receives new traffic and uses KEK-B to unwrap `wrapped_dek_b`.
4. The application validates tenant/object/purpose context and verifies the AEAD tag before returning plaintext.
5. Reads/writes in B proceed according to database replication state and published RPO.
6. KMS-A is no longer a dependency on the failed-over read/write path.
7. Audits record failover event, actor, key references, region, and policy version.

```mermaid
flowchart TD
    A[Region A outage detected] --> B{Outage confirmed and failover approved?}
    B -->|No| C[Keep traffic / investigate]
    B -->|Yes| D[Route traffic to Region B]
    D --> E[Use KEK-B and wrapped_dek_b]
    E --> F{Key, context and AEAD validation pass?}
    F -->|No| G[Stop affected operation and escalate]
    F -->|Yes| H[Serve read/write under B policy]
    H --> I[Monitor RPO, KMS quota, latency and audit]
    I --> J[Keep A isolated until recovery validation]
```

Never automatically switch to KEK-B if a record lacks `wrapped_dek_b`. Missing envelopes must go through a controlled recovery/re-wrap workflow or return an error; never try arbitrary keys.

## 12. Consistency Between Ciphertext and Key Metadata

A severe failure mode occurs when the database replicates ciphertext before `wrapped_dek_b`, or when metadata points to a key version not yet present in the target region.

Design requirements:

- Write ciphertext and envelope metadata within the same transaction or commit protocol.
- Use record states like `PREPARING`, `REGION_ENVELOPES_READY`, `REPLICATED`, and `COMMITTED` if replication is non-atomic.
- Never mark a record DR-ready until the target region's wrapped DEK is verified.
- Persist immutable key references/versions rather than relying solely on mutable aliases.
- Use idempotency keys when retrying envelope creation.
- Run a reconciliation job to detect records missing envelopes or referencing nonexistent keys.
- Never delete old envelopes until new ones are tested and consumer migration completes.

KMS key replication and database replication are separate systems. Maintain dedicated readiness checks for key versions and wrapped DEK coverage.

## 13. Data Residency and Sovereignty

Multi-region architectures can conflict with regulations requiring data to be processed or stored within a specific jurisdiction. Evaluate the entire data flow, not just KMS placement.

Questions to answer:

- Is ciphertext allowed to replicate to Region B?
- Is a wrapped DEK considered sensitive cryptographic data, and is cross-region transfer allowed?
- Do plaintext DEKs traverse networks or memory in another region?
- Where does the KMS/HSM provider store key material, backups, and metadata?
- Can audit logs, telemetry, support snapshots, and backups leave the region?
- Who can access the control plane and support plane across borders?
- Which regulations mandate customer-managed keys, external key stores, or specific key residency?

If residency forbids moving wrapped DEKs or plaintext DEKs, keep data and keys strictly regional, use approved data replication that permits decryption only in the home region, or establish controlled conversion workflows inside permitted boundaries. Never claim "ciphertext is not sensitive data" without legal review and data classification.

## 14. Regional IAM and Key Policies

Each workload may use only keys within its assigned region and purpose. Policies must separate:

- Workload roles calling `GenerateDataKey`/`Decrypt` on local KEKs.
- Replication/rewrap roles holding minimal permissions to produce wrapped envelopes in the target region.
- Key administrators managing policies/rotation without default data decryption rights.
- Auditors reading only required audits/metadata.
- Recovery operators exercising time-bound break-glass access under approval.
- Security services managing alerts/containment separately from workload roles.

Policies should bind principal, action, resource, region, environment, and encryption context. Explicit denies should block cross-environment calls or off-purpose actions where supported by the policy engine. Never apply account-wide wildcards to resolve failover failures.

```yaml
# Illustrative pseudo-policy, not directly importable KMS syntax.
default_effect: DENY
rules:
  - id: region-a-orders-use
    effect: ALLOW
    principal: workload:orders-api-a
    actions: [GenerateDataKey, Decrypt]
    resource: key:orders-kek-a
    conditions:
      region: region-a
      environment: production
      purpose: order-record-encryption

  - id: region-b-orders-use
    effect: ALLOW
    principal: workload:orders-api-b
    actions: [GenerateDataKey, Decrypt]
    resource: key:orders-kek-b
    conditions:
      region: region-b
      environment: production
      purpose: order-record-encryption

  - id: replication-wrap
    effect: ALLOW
    principal: workload:envelope-replication
    actions: [Encrypt]
    resource: key:orders-kek-b
    conditions:
      source_region: region-a
      approved_replication_job: true
```

Deploy and test policies independently in each region. Never assume grants or identity bindings synchronize automatically alongside key material.

## 15. Networking and Service Dependencies

KMS calls must traverse approved endpoints and network paths. Design requirements:

- Private endpoints or connectivity suited to the threat model.
- TLS and certificate validation on all connections.
- DNS/endpoint mappings capable of shifting to the standby region.
- Egress policies limiting workloads to approved KMS endpoints.
- Timeouts, retries, exponential backoff, and jitter to prevent retry storms.
- Circuit breakers and bounded concurrency during KMS throttling.
- Quotas sized for failover peak load, not just steady-state traffic.
- Health checks validating authorization/operations with a test key, not just TCP connectivity.

When Region A goes down, Region B may absorb double traffic. Load-test KMS-B and HSM partitions at failover peak. Never retry indefinitely or fall back to plaintext/local keys when KMS is unavailable.

## 16. Rotation for Multi-Region KEKs

With independent KEKs, rotation executes per region while maintaining envelope compatibility across both regions.

Recommended workflow:

1. Provision new versions of KEK-A and KEK-B under the same change plan or separate approved schedules.
2. Configure policies and replication/rewrap roles for the new versions.
3. Direct new writes to the new KEK versions in each region.
4. Rewrap legacy DEKs from old KEK versions to new versions within each region; payloads need no re-encryption if DEKs remain safe.
5. Update key reference/version metadata transactionally.
6. Run canary decrypt tests in both A and B.
7. Verify consumer coverage and zero remaining wrapped DEKs on old versions before retirement.
8. Retain old key versions as decrypt-only throughout approved retention.
9. Disable/destroy old versions per lifecycle and evidence policies.

If the provider supports automatic rotation, verify how key versions are chosen for encrypt/decrypt and how replicas behave. Automatic rotation does not automatically rewrap external DEKs, update application metadata, or prove all consumers transitioned.

## 17. Compromise and Blast Radius

When sharing key material across regions, compromising one replica can expose usage of that material in peer regions. With independent KEKs, a KEK-A compromise can be contained in Region A if policies, data flows, and DEK wrapping are genuinely isolated.

When compromise is suspected:

- Revoke affected workload identities/sessions/grants.
- Block operations per incident policy and preserve audit evidence.
- Determine whether key material was exported or only usage rights were hijacked.
- If KEK-A is compromised, never rewrap DEKs with KEK-A as remediation; create a fresh KEK-A and assess DEKs/payloads.
- If a DEK is compromised, rewrapping with a new KEK is insufficient; generate a fresh DEK and re-encrypt data.
- Inspect replicas, backups, wrapped DEKs, and audits across both regions.
- Never automatically promote old keys/backups to the peer region if doing so propagates compromise.
- Perform certificate revocation or signing trust updates if asymmetric keys are impacted.

## 18. Key Backup and Disaster Recovery

KMS/HSM backups depend on the provider and key class. Some services manage durability/replication internally; some HSMs require backup sets and security domains; imported keys follow specific workflows. Never assume every key can be file-exported or restored.

Runbooks must specify:

- Which key classes are backed up, replicated, or non-backupable per service semantics.
- Backup locations, encryption boundaries, retention, and access controls.
- Security domain/quorum/custodians needed for HSM restores.
- How policies, grants, aliases, and key references are restored.
- How to verify fingerprints/public keys or test operations post-restore.
- Realistic RTO/RPO and approving owners.
- How backups of compromised keys are quarantined for forensics.

Multi-region replicas do not replace independent backups if deletions or compromises can propagate to replicas. Run restore tests in isolated environments without replacing live production keys.

## 19. Multi-Region Auditing and Monitoring

Audits must capture both data-plane operations and control-plane changes in each region.

Critical events:

- `GenerateDataKey`, `Encrypt`, `Decrypt`, `ReEncrypt`, `WrapKey`, `UnwrapKey`.
- `CreateKey`, `ReplicateKey`, `RotateKey`, `DisableKey`, `ScheduleDeletion`.
- Policy/grant/alias/role changes.
- Failover/failback, regional health, and KMS endpoint switches.
- Access denials, throttling, latency, and quota exhaustion.
- Restore/backup ceremonies, quorum events, and break-glass usage.
- Rewrap progress, envelope coverage, and key version migrations.

Ship audits to a destination independent of the serving region, with integrity protection and retention. Each event should carry actor, action, key ID/version, region, request ID, outcome, and timestamp. Never log plaintext DEKs, raw keys, passwords, PINs, or payloads.

Monitoring must detect a region ceasing to emit events, delayed event ingestion, key policy drift, replica/version drift, and low wrapped DEK coverage. Never treat an empty dashboard as "no incidents" if the audit pipeline is disconnected.

## 20. Detailed Failover Procedure

### 20.1. Pre-Failover

- Verify Region B has KEKs enabled and policies accurate.
- Verify Region B workload identities are valid and authorized on KEK-B.
- Check database replica lag and count of records in `REPLICATED` state.
- Check percentage of records carrying `wrapped_dek_b` and valid key references.
- Check KMS-B quotas, latency, and HSM capacity for failover peak load.
- Verify Region B's audit pipeline is operational.
- Confirm owners/approvers and traffic-shift criteria.

### 20.2. During Failover

1. Record incident ID and decision timestamp.
2. Fence Region A to prevent split-brain or unintended concurrent writers.
3. Shift traffic per routing policy.
4. Use Region B endpoints and workload identities.
5. Decrypt a canary record using `wrapped_dek_b` and verify AEAD tag/AAD.
6. Verify test reads/writes, audit events, and business invariants.
7. Ramp traffic in stages while monitoring RPO, error rates, latency, and KMS quotas.

### 20.3. Post-Failover

- Identify unreplicated records and handle per RPO/business recovery.
- Never call KMS-A while Region A remains isolated.
- Continue writing using active KEK-B/version.
- Monitor envelope metadata and avoid marking A-only envelope records as DR-ready.
- Update incident timeline, key usage, and audits.

## 21. Failback Procedure

Failback must be treated as a controlled migration. Once Region A recovers:

1. Verify infrastructure, KMS-A, KEK-A, policies, identities, and audits are clean/healthy.
2. Confirm Region A has the latest key versions and zero policy/grant drift.
3. Replicate data created in B back to A per database consistency protocols.
4. For new records holding only `wrapped_dek_b`, create `wrapped_dek_a` before A is allowed to read them.
5. Verify all DR-ready records possess valid Region A envelopes.
6. Run canary decrypts in A and verify audits.
7. Shift traffic via canary without allowing dual-region writes outside ownership policy.
8. Monitor errors, latency, and key version usage.
9. Retire temporary routing/config only after failback completes.

Never fail back solely because Region A passes a basic health check. Verify keys, policies, data, identities, and audits are synchronized.

## 22. Handling Records Missing Target-Region Wrapped DEKs

If a record holds ciphertext and `wrapped_dek_a` yet lacks `wrapped_dek_b`, Region B cannot decrypt it with KEK-B. Options:

- **Pre-failover rewrap:** a background job uses KEK-A to unwrap the DEK and KEK-B to wrap it, committing envelope B.
- **Dual-wrap on write:** new records are marked replicate-complete only after both envelopes exist.
- **On-demand migration:** usable only while Region A remains available and policy allows; invalid as a Region A outage assumption.
- **Skip replicating that record:** if residency or policy forbids dual envelopes, keep the record in its home region and accept bounded recovery scope.

Nothing can automatically recover decryptability if KEK-A and all valid backups/envelopes are lost. Capture such data loss/availability constraints in risk acceptances and business continuity plans.

## 23. Managing Aliases and Key References

Aliases are convenient for deployment, yet must not serve as the sole identifier inside ciphertext metadata. Aliases can be repointed to different versions or keys.

Recommendations:

- Store immutable key IDs and versions in envelope metadata.
- Store aliases as lookup convenience metadata only, not replacing key IDs.
- Give each region an explicit alias namespace, e.g., `orders-kek-active-a` and `orders-kek-active-b`.
- Restrict who can update alias targets.
- Audit all alias changes and check for drift between inventory and KMS.
- Update aliases during rotation only after testing the new version.
- Never use a Region A alias from a Region B workload without an explicit mapping.

## 24. Signing Keys and Asymmetric Operations in Multi-Region

Do not blindly apply dual-wrapped DEK designs to signing keys. For signing:

- If both regions share the same private signing key, compromising one region undermines trust in both.
- If using independent regional signing keys, consumers must trust the public keys/certificates of both issuers/key identities.
- Signature verification must resolve the right key ID, certificate, algorithm, and timestamp.
- Certificate chains, revocation data, and key usage must be distributed to consumers before failover.
- CA root/private keys require dedicated governance and HSM ceremonies; do not replicate them via standard data-KEK flows.
- If signatures require one global identity, a central signing service or dedicated HSM cluster can be used, introducing a central availability dependency that the threat model must address.

Choose based on identity semantics, non-repudiation, certificate policy, and consumer ability to verify multiple public keys. Never let failover silently switch signer identity without consumer awareness.

## 25. Failover and Chaos Testing

Multi-region testing must prove both happy paths and fail-closed conditions.

| Test | Scenario | Expected Result |
|---|---|---|
| Region outage | KMS-A and Application A unavailable | B reads records carrying envelope B |
| KMS-B unavailable | B cannot reach KMS | Sensitive decrypt/write fails closed; alerts fire |
| Missing envelope | Record lacks `wrapped_dek_b` | B fails cleanly without trying other keys |
| Wrong key reference | Metadata points to wrong KEK/version | Operation fails and is audited |
| Context mismatch | Tenant/object AAD mismatch | AEAD validation fails; no plaintext returned |
| Policy drift | B lacks permission or holds extra grants | Readiness check catches before cutover |
| Replication lag | Ciphertext arrives before envelope | Record not marked DR-ready |
| Quota exhaustion | Failover traffic exceeds KMS-B quotas | Backpressure/alerts; no plaintext fallback |
| Key rotation | KEK-B rotates version while B is active | Old envelopes remain readable; new writes use new version |
| Compromise | KEK-A suspected exposed | A isolated/rotated; B never promotes compromised material |
| Audit outage | Event sink unavailable | Buffers/alerts per policy; no silent loss |
| Failback | A recovers after B was active | A receives new data and envelopes before serving traffic |

Chaos tests must use test keys, test data, and approved environments. Never disable or delete production KEKs to simulate an outage. Tests must document fault injections, expected behaviors, stop conditions, and recovery owners.

## 26. Metrics and Readiness Gates

Metrics to monitor per region:

- KMS operation success/deny/error/throttle rates.
- KMS latency p50/p95/p99 and quota utilization.
- Key states, key versions, and policy drift.
- Wrapped DEK coverage by region and key version.
- Replication lag of ciphertext and envelope metadata.
- Count of `REPLICATED` records missing target envelopes (target: 0).
- Failover/failback duration versus RTO.
- Data loss/replication gap versus RPO.
- Audit ingestion delay and event coverage.
- Rotation progress and counts of consumers still using prior versions.

Readiness gates before permitting automated failover:

- Target-region KEKs enabled and policies tested.
- Target-region workload identities operational.
- Wrapped DEK coverage meets threshold for critical datasets.
- Database replica lag within RPO.
- KMS quotas sized for failover peak.
- Audit pipelines and alerting operational.
- Canary decrypt and business health checks PASS.

If a critical gate fails, do not fail over on a "best effort" basis without surfacing limitations. The incident commander may authorize degraded mode per pre-defined risk acceptance.

## 27. Cost and Operations

Multi-region cost spans more than key counts. Account for:

- KMS/HSM key versions and request volumes per region.
- One extra wrap or rewrap per DEK under dual envelopes.
- Cross-region networking and data transfer.
- Audit storage, retention, and SIEM ingestion.
- Backups, restore drills, HSM partitions, and support.
- Engineering effort for metadata schemas, migrations, reconciliation, and runbooks.
- Headroom capacity for failover peaks, not merely steady-state traffic.

Dual wrapping increases KMS requests and can raise write latency. DEKs can be batched/reused per data partition if threat models allow, though overly broad reuse increases blast radius and demands strict nonce discipline. Never optimize cost by sharing one global KEK across all tenants/regions if doing so breaks isolation requirements.

## 28. Alternatives and When to Choose Them

| Approach | Suitable When | Limitations |
|---|---|---|
| Provider multi-region key with shared material | Simple cross-region decrypt needed and provider guarantees semantics | Shared blast radius, residency, and policy nuances |
| Independent regional KEKs + dual wrapping | Isolation needed and failover must not depend on source region | Extra KMS calls, metadata, and consistency logic |
| Regional KEKs + pre-DR rewrap | Data can be migrated beforehand without dual-wrapping every write | Source region must remain available during rewrap |
| Strict regional isolation, no cross-region decrypt | Strict residency/sovereignty requirements | DR limited to recovery inside permitted boundaries |
| Central signing service | Single shared signer identity needed across regions | Central dependency requiring dedicated HA |

No single architecture suits every system. Decisions depend on data residency, threat model, provider capabilities, RTO/RPO, workload patterns, key types, and operational cost.

## 29. Pseudo-Configuration for Record Envelopes

```yaml
record_encryption:
  format_version: 2
  algorithm: AES-256-GCM
  aad_fields:
    - tenant_ref
    - object_ref
    - purpose
    - format_version
  dek_scope: one-record
  regional_envelopes:
    region-a:
      kek_ref: orders-kek-a
      key_version_required: true
    region-b:
      kek_ref: orders-kek-b
      key_version_required: true
  commit_rule:
    replicated_state_requires:
      - ciphertext_committed
      - wrapped_dek_region_a_committed
      - wrapped_dek_region_b_committed
  plaintext_dek:
    persistence: forbidden
    logging: forbidden
    memory_lifetime: minimum_required
```

This is an illustrative application schema, not importable KMS configuration. `kek_ref` in production metadata must resolve to immutable key ID/version and region, not aliases alone.

## 30. Pseudocode for Reading Data in the Target Region

```java
// Pseudocode: interfaces and provider calls are intentionally abstract.
Envelope envelope = repository.load(objectId);
RegionalKeyRef keyRef = envelope.keyFor(currentRegion);

if (keyRef == null || envelope.wrappedDekFor(currentRegion) == null) {
    throw new RecoveryNotReadyException("No envelope for this region");
}

byte[] dek = kms.unwrap(
    keyRef,
    envelope.wrappedDekFor(currentRegion),
    trustedContext(envelope)
);

try {
    byte[] plaintext = aead.decrypt(
        dek,
        envelope.nonce(),
        envelope.ciphertext(),
        envelope.aad()
    );
    return plaintext;
} finally {
    Arrays.fill(dek, (byte) 0); // best-effort memory clearing
}
```

Pseudocode illustrates flow only. Actual implementations must build AAD from verified metadata, verify tags before returning plaintext, handle exceptions, and clear all controllable DEK copies. Never log DEKs or plaintext. Zeroing byte arrays in managed runtimes is best-effort because providers/JVMs may retain internal copies.

## 31. RACI and Approval Authority

| Activity | Service Owner | Key Admin | Security | Data Owner | Recovery Operator |
|---|---|---|---|---|---|
| Choose multi-region architecture | A/R | C | C | C | I |
| Provision KEK | C | R | A | I | I |
| Grant workload permissions | R | R | A | C | I |
| Dual-wrap/rewrap workflow | R | R | C | A | I |
| Failover | R | C | A/C | C | R |
| Rotation | R | R | A/C | C | I |
| HSM restore/quorum | I | C | A | I | R |
| Destroy/retire key | C | R | A | A/C | I |
| Audit review | C | C | A/R | I | I |

RACI is illustrative; organizations must establish a single Accountable person per decision and emergency approval paths. Never let one principal create keys, grant permissions, use keys, and delete audit evidence.

## 32. Common Pitfalls in Multi-Region Key Design

- **Replicating only the database:** ciphertext reaches the target region, yet wrapped DEKs are unusable.
- **Assuming multi-region keys sync all metadata automatically:** policies, grants, aliases, and audits have distinct semantics.
- **Sharing material without assessing blast radius:** compromising one region impacts the whole system.
- **Using independent KEKs without dual wrapping:** failover requires the source region to rewrap.
- **Marking replicated too early:** ciphertext and envelopes have not committed together.
- **Using aliases as key identities:** repointing aliases can cause decryption with the wrong key/version.
- **Not load-testing target-region quotas:** failover traffic triggers throttling and secondary outages.
- **Ignoring residency:** plaintext DEKs or wrapped envelopes cross prohibited borders.
- **Sharing one key for data encryption and signing:** breaks purpose separation and blast-radius boundaries.
- **Lacking a failback plan:** the old region recovers with drifted key versions/policies/data.
- **Not retaining old key versions for decrypt:** historical data becomes unreadable post-rotation.
- **Automatically falling back to another key:** can mask corruption or context mismatches.
- **Lacking independent audits:** a primary-region outage wipes out operational evidence too.
- **Treating replicas as backups:** deletions/compromises can propagate to replicas.
- **Never rehearsing:** RTO/RPO remain paper assumptions only.

## 33. Deployment Checklist

- [ ] RTO/RPO and data residency approved by data/business owners.
- [ ] Choice between shared-material multi-region keys and independent regional KEKs documented with trade-offs.
- [ ] Actual KMS/HSM semantics verified: key material, replicas, policies, grants, aliases, rotation, and deletion.
- [ ] Each key has purpose, owner, algorithm, region, version, and lifecycle state.
- [ ] Data KEKs, signing keys, HMAC keys, and CA keys separated by purpose.
- [ ] Envelope metadata stores immutable key IDs/versions and regions.
- [ ] Ciphertext, nonces, tags, AAD, and wrapped DEKs commit consistently.
- [ ] Records marked DR-ready only when valid target-region envelopes exist.
- [ ] Plaintext DEKs never persisted/logged; memory lifetime minimized.
- [ ] IAM, key policies, workload identities, and network endpoints configured per region.
- [ ] Cross-region wrap/rewrap approved for residency and security boundaries.
- [ ] KMS quotas/latency sized for failover peak load.
- [ ] Audits shipped to an independent destination with integrity and retention.
- [ ] Rotation supports rewrapping and retains prior key versions as needed.
- [ ] Compromise procedures distinguish KEK compromise from DEK compromise.
- [ ] Backups/restores, quorum, and recovery credentials tested.
- [ ] Failover/failback runbooks define approvals, fencing, canary, and stop conditions.
- [ ] Negative tests cover missing envelopes, wrong keys, wrong contexts, and cross-region denials.
- [ ] Chaos tests use test keys/data without disrupting production keys.
- [ ] Metrics cover envelope coverage, replication lag, key drift, KMS quotas, and audit delay.
- [ ] RACI, owners, and approvals documented for rotation, failover, restore, disablement, and destruction.

## 34. Self-Check Questions

1. How do multi-region keys differ from key replication and data replication?
2. Why is replicating ciphertext alone insufficient for the target region to read data?
3. What are the pros and risks of shared-material multi-region keys?
4. How do independent regional KEKs limit blast radius?
5. Why did Orchid choose regional KEKs combined with dual-wrapped DEKs?
6. How does dual wrapping affect latency, cost, and residency?
7. Which metadata must be stored beside ciphertext to decrypt with the right version?
8. Why must ciphertext and wrapped DEKs commit under the same durability rule?
9. How do active-active and active-passive differ in consistency and failover?
10. How should Region B handle records missing `wrapped_dek_b`?
11. Why do KMS replicas not guarantee policies/grants/identities are synchronized?
12. Which data flows beyond ciphertext must data residency evaluate?
13. How should IAM and key policies separate workloads, replication, administrators, and auditors?
14. How does KEK rotation differ from DEK rotation?
15. During a KEK compromise, why must a fresh KEK be created and DEKs/payloads assessed?
16. During a DEK compromise, why is rewrapping insufficient?
17. What identity and trust factors must multi-region signing keys consider?
18. Which readiness gates must pass prior to failover?
19. How must failback handle records holding only Region B envelopes?
20. Which tests prove actual RTO/RPO and key readiness?

Multi-region key design is complete only when keys, wrapped DEKs, policies, identities, data, audits, and operational workflows are all ready in the standby region. Orchid chose independent regional KEKs and dual-wrapped DEKs to balance isolation against recoverability; that decision holds only when cross-region envelopes are permitted, consistency is guaranteed, and failover/failback are rehearsed. For every system, select architecture from residency, blast radius, provider semantics, and measured RTO/RPO—never from a KMS "multi-region" label alone.
