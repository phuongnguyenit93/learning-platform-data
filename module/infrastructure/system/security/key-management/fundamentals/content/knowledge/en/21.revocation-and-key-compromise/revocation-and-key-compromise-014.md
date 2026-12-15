# Updating Inventory After Revocation

When a cryptographic key undergoes *revocation*, the system must update its inventory so every relevant component knows which operations the key is still permitted to perform, starting from when, and for what reason. Disabling a key solely in KMS without updating the inventory leaves applications holding stale references, caches enforcing prior policies, and operations teams struggling to determine which data still depends on the revoked key. Conversely, changing status only in the inventory while the key remains usable in KMS/HSM creates a false sense of security in administrative records.

A key inventory is a controlled catalog tracking the identity, status, owner, purpose, management location, and dependencies of each key or key version. Inventory is not a store for key material. Private keys, symmetric keys, DEKs, seeds, passphrases, or secrets capable of reconstructing a key must never be recorded in inventory entries.

## 1. What Does Revocation Change?

Revocation is the act of stopping a key from continuing to be trusted or used under a defined policy. The revocation scope must be explicit: an entire logical key, a specific version, a certificate bound to a public key, a single usage purpose, or an authorized caller identity. For instance, revoking KEK version `v7` does not imply revoking `v8` if `v8` was generated independently and was unaffected.

Revocation can stem from multiple causes:

- The key reached expiration or scheduled replacement under its cryptoperiod.
- The key is no longer needed because the service or data has been decommissioned.
- The key was leaked, suspected leaked, copied without authorization, or key access permissions were compromised.
- The key was generated, provisioned, or configured improperly; its algorithm or parameters no longer meet policy.
- The associated subject, certificate, or trust relationship is no longer valid.

Do not lump every cause into a single generic state without recording the reason. Scheduled revocation typically permits planned transition and may retain controlled decryption rights for historical data. Compromise-driven revocation demands urgent response; depending on key type and blast radius, encryption, decryption, signing, or verification may all require blocking or reassessment. A compromised key does not automatically become safe just because the inventory marks it `REVOKED`.

Revoked status also does not mean key deletion. Previously encrypted ciphertexts may persist in databases, backups, archives, or user devices. A revoked certificate does not erase already-created signatures; whether older signatures remain accepted depends on signing time, time evidence, certificate status at that time, and verification policy. Thus inventory must record lifecycle status, operation permissions, and key-material state separately.

## 2. Information Requiring Updates in Inventory

Each record should carry a stable identifier for the logical key and a distinct identifier for each version. Never rely on a mutable alias as the sole identifier, since an alias can point to a different version after rotation. For asymmetric keys or certificates, store fingerprints, key identifiers, subjects, or certificate serial numbers for reconciliation; never store private keys.

Commonly required field groups include:

| Group | Fields to Manage | Purpose |
|---|---|---|
| Identity | `key_id`, `version`, fingerprint, or certificate serial | Precisely identify the key and revocation scope |
| Classification | Algorithm, size/parameters, key type, intended purpose | Know whether the key encrypts, signs, verifies, or derives keys |
| Governance | Owner, custodian, responsible application/service | Identify handlers and approvers |
| Location | KMS/HSM, cloud account, region, key store, or CA | Identify where enforcement commands must apply |
| Lifecycle | Created, activated, cryptoperiod, revoked, destroyed timestamps | Track milestones and lifecycle states |
| Usage permissions | Allow/deny for encrypt, decrypt, sign, verify, wrap, or unwrap | Represent post-revocation usage policy |
| Events | Event ID, reason, actor, effective time, ticket/incident | Explain and audit changes |
| Dependencies | Replacement key, wrapped DEKs, certificates, workloads, and datasets | Plan migrations and assess blast radius |
| Controls | Record version, event source, last sync time, provider confirmation | Detect stale data or incomplete updates |

Not every system needs every field in one table. Inventory can be normalized into keys, versions, certificates, lifecycle events, and dependency links. What matters is querying forward from a revoked key to impacted workloads and data, and tracing backward from a protected object to the exact key version used.

States must be clearly defined in organizational conventions. An illustrative state vocabulary:

| State | Meaning |
|---|---|
| `ACTIVE` | Permitted for use under current policy |
| `REVOCATION_PENDING` | Revocation request received, but enforcement and synchronization steps are incomplete |
| `DECRYPT_ONLY` | Prohibited from encrypting new data; permitted to decrypt legacy data under approved authorization |
| `REVOKED` | Revoked per policy; prohibited operations blocked at enforcement points |
| `COMPROMISED` | Credible evidence or suspicion that key secrecy or key control was breached |
| `DESTROY_PENDING` | Waiting for retention/dependency prerequisites before destroying key material |
| `DESTROYED` | Key material destroyed with appropriate confirmation evidence |

This is an example vocabulary, not a mandatory state machine for every platform. Some systems should maintain `lifecycle_state`, `compromise_status`, `material_status`, and `usage_policy` separately. Splitting them avoids forcing one label to convey multiple independent facts. For example, a key may be revoked for encrypting new data yet retain controlled decryption permissions during data migration.

## 3. Post-Revocation Update Workflow

### Step 1: Record the Event and Identify Scope

Receive the request from rotation workflows, key owners, monitoring systems, KMS/HSM, PKI, or incident response. Each request needs a unique event ID, initiating user or system, reason, detection time, and effective time. For compromise incidents, also record detection confidence and incident ID to link investigation evidence.

Before modifying inventory, confirm the exact `key_id` and `version`, managing provider, aliases pointing to the key, related certificates, and workload scope. Never infer version solely from alias name. When an event applies to one version, revoking all versions can cause needless outage; when scope is unclear, treat it as an unclassified event and escalate for authorized confirmation.

### Step 2: Block Operations at Enforcement Points

Issue disable, revoke, or policy-deny commands at KMS/HSM, CA/PKI, key management services, and enforcing authorization layers. In compromise incidents, prioritize curbing further key usage and revoking associated access rights or credentials. Updating inventory alone will not stop applications calling the provider directly.

Specify permissions per operation. For symmetric encryption keys, evaluate `encrypt`, `decrypt`, `wrap`, and `unwrap`. For signing keys, block `sign`; `verify` permissions for historical signatures must follow trust policy and timestamp evidence. For asymmetric encryption keys, blocking encryption under a replaced public key differs from keeping decryption under the old private key. When a private key is compromised, allowing ongoing decryption may heighten risk and requires an explicit incident response decision.

If the provider does not respond or cannot confirm the block, the record must show an incomplete state such as `REVOCATION_PENDING`, alongside the error and last attempt timestamp. Never mark `REVOKED` as though blocking succeeded before receiving confirmation. While enforcement state remains unconfirmed, calling systems need fail-closed behavior aligned to risk level.

### Step 3: Update Inventory via Auditable Events

After sending the blocking command, update the specific version record. Store before/after states, effective timestamp, reason, actor, event ID, provider response or confirmation reference, and link to ticket/incident. Keep an immutable or append-only change history; never erase prior state traces via uncontrolled overwrites.

Example inventory entry for a KEK version revoked due to suspected compromise:

```yaml
key_id: customer-data-kek
version: "v7"
key_type: symmetric
algorithm: AES-256
purpose: envelope-encryption
provider:
  type: cloud-kms
  key_reference: customer-data-kek-v7
lifecycle_state: COMPROMISED
usage_policy:
  encrypt: DENY
  decrypt: DENY
  wrap: DENY
  unwrap: DENY
revocation:
  event_id: INC-2026-0418-KEY-02
  reason: suspected-key-compromise
  effective_at: "2026-11-28T02:15:00Z"
  actor: security-incident-response
  provider_confirmation: "disable-operation-accepted"
replacement:
  key_id: customer-data-kek
  version: "v8"
dependencies:
  wrapped_dek_inventory: customer-data-dek-references
  migration_status: investigation-required
```

These values illustrate structure only and do not represent a real system. `key_reference` must be a non-secret provider-issued identifier. Never place key material, credentials, access tokens, or sensitive payloads in YAML or logs. If provider status is only "request accepted," record that exact confirmation level and continue polling actual state.

### Step 4: Update Dependent Systems

Inventory is typically a governance store, whereas enforcement happens across multiple places: KMS/HSM, certificate issuance services, policy engines, secret/config services, workloads, caches, and signature verifiers. Broadcast revocation events to consumers needing sync, track acknowledgments per consumer, and follow up on unconfirmed targets.

If systems cache key metadata or authorization decisions, establish cache TTLs, invalidation mechanisms, and fallback handling when events are missed. A cache still holding `ACTIVE` may allow key-usage requests to be sent. For sensitive operations, the provider must serve as the final control point; applications must never treat stale inventory copies as permanent permission.

### Step 5: Map Blast Radius and Migrate Data

Query dependency links to identify data, workloads, certificates, backups, regional replicas, offline devices, and batch jobs using the revoked version. Under envelope encryption, inventory should pinpoint which DEKs are wrapped by which KEKs. If only the KEK is replaced while DEKs remain uncompromised, consider unwrapping DEKs under the old KEK in a controlled environment and rewrapping them under the new KEK. If DEKs are leaked or suspected leaked, KEK rewrapping alone is insufficient; data should be re-encrypted with fresh DEKs per the response plan.

For data encrypted directly under the old key, decrypt and re-encrypt using the new key if policy and key health allow. Do not assume all data migrates immediately: long-term backups, disconnected devices, or retention mandates may need an approved, time-bounded, audited exception process. When a key is compromised, reusing the old key for decryption must be evaluated as an incident-response risk decision.

### Step 6: Verify and Close the Event

Verify the provider blocked the right version, workloads stopped issuing prohibited calls, policies and caches reflect the new state, inventory holds sufficient evidence, and every dependency has an assigned owner. When replacing keys, link old and new versions and track rewrap or re-encryption progress per data group.

Transition to `DESTROY_PENDING` only after assessing retention requirements, recoverability, backups, and remaining dependencies. Record `DESTROYED` only upon receiving key-material destruction evidence from the provider or controlled destruction workflow. Destroying keys too early can render valid data unrecoverable; retaining compromised keys too long prolongs exposure. Decisions must reflect key classification, data sensitivity, and retention policy.

## 4. Synchronizing Inventory Across Distributed Systems

A single revocation often updates multiple services. Do not assume a single database transaction spans KMS, PKI, applications, and inventory. Design event-driven, retryable updates:

1. Generate a unique event ID and log the revocation request.
2. Send the blocking command to the provider; persist the response and reference ID.
3. Update inventory using the same event ID.
4. Publish events to consumers requiring synchronization.
5. Record each consumer acknowledgment and retry failed consumers.
6. Run reconciliation to compare expected state against actual state.

Consumers must be idempotent: re-receiving the same event must neither duplicate state transitions nor overwrite a newer state. Store processed `event_id`s, record version numbers, or monotonically increasing sequences. Timestamps aid auditing, yet should never serve as the sole ordering mechanism because system clocks drift.

With a transactional outbox, the system persists inventory changes and outbound messages within one local transaction; a separate worker dispatches messages to the broker and marks them sent. Without an outbox, build detection for committed events not yet published. Either way, implement bounded retries, dead-letter or error queues, overdue alerts, and manual intervention runbooks.

Inventory should distinguish at least three timestamps: when revocation was requested, when the provider confirmed blocking, and when all dependent systems confirmed sync. These three moments do not necessarily coincide. The `revoked_at` field should follow one agreed definition — such as when the provider enforced the block — rather than one timestamp masking distribution lag.

## 5. Periodic Reconciliation and Drift Detection

After updates, reconcile inventory against enforcement sources. Useful checks include:

- Inventory says `REVOKED` or `COMPROMISED`, yet KMS/HSM still allows prohibited operations.
- Provider disabled the key, yet inventory still reads `ACTIVE` or lacks a matching event.
- Certificate revoked, yet PKI catalog or verification services remain out of sync.
- An application still references an old alias or calls a revoked key version.
- Keys lack an owner, clear purpose, or legitimate activity over extended periods.
- Key is `DESTROYED`, yet still referenced as usable; or material still exists while inventory claims destroyed.
- Backups or offline workloads omitted from the dependency map.

Reconciliation should produce tracked discrepancies with owners, priorities, remediation deadlines, and closure evidence. Never auto-remediate every mismatch by picking one source as absolute truth. Provider state reflects actual enforcement capability, whereas inventory may capture rationale, approvals, and business scope unknown to the provider. Define authoritative sources per field and resolve conflicts procedurally.

## 6. Two Scenarios Requiring Different Handling

| Scenario | Inventory Update | Remaining Permissions & Next Steps |
|---|---|---|
| Scheduled rotation | Record old version stopped accepting new data, link replacement version, record timing and migration progress | May allow `DECRYPT_ONLY` during transition if uncompromised and policy permits; evaluate destruction once dependencies clear |
| Compromised key | Record `COMPROMISED`, blast radius, incident, detection/effective timestamps, provider confirmation, and blocked operations | Block risky operations immediately; assess DEKs/KEKs, encrypted data, signatures/certificates, and credentials; decrypt exceptions require approval and audit |

For instance, when KEK `v7` ends its cryptoperiod, an organization creates `v8`, migrates DEKs to `v8`, keeps `v7` decrypt-only for an approved transition window, and later destroys it. However, if `v7` leaked, leaving unwrap enabled for convenience lets attackers continue exploiting it. Then evaluate migration using clean copies, tight restrictions, isolated environments, and heightened monitoring — never blindly applying routine rotation workflows.

## 7. Common Mistakes When Updating Inventory

- **Editing only one status field:** omitting event ID, reason, actor, effective time, or provider evidence impairs auditing.
- **Revoking an alias instead of a version:** aliases may already point to new keys; verify actual identifiers before acting.
- **Marking revoked before provider confirmation:** misaligns inventory and real enforcement, hiding an active key.
- **Allowing decryption by default:** `DECRYPT_ONLY` fits only when risk and policy allow; never apply blindly to compromised keys.
- **Omitting backups and offline systems:** dependent records may still require old keys after primary services cut over.
- **Deleting records after key destruction:** erasing history breaks lifecycle proof. Retain tombstones and destruction evidence per retention schedules.
- **Skipping retries and reconciliation:** one failed consumer can hold stale permissions indefinitely undetected.
- **Writing secrets into inventory or logs:** metadata exists to identify and govern keys, never becoming a key-material leak vector itself.

## 8. Post-Revocation Verification Example

Suppose a payment platform revokes signing key `payment-signing-v3` after signs that the signing workload's admin credentials were exposed. The incident team must confirm the affected version, block `sign` in the HSM, revoke certificates via PKI workflows, invalidate related credentials, and log the compromise event in inventory. Next, the team audits workloads, queues, audit logs, and signature verifiers to determine which signatures were created within the exposure window.

Inventory must link old and replacement signing keys, old and new certificates, the incident with provider evidence, and signature analysis results. Historical signature verification must follow policy: a signature carrying a trusted timestamp predating compromise may be evaluated differently from one lacking timestamp proof or produced while the key was potentially controlled without authorization. Never classify all historical signatures automatically as valid or invalid solely from current certificate state.

A simplified flow can be represented in pseudocode:

```text
function processRevocation(event):
    assert event.event_id is unique
    target = inventory.find(event.key_id, event.version)
    assert target exists

    if inventory.hasProcessed(event.event_id):
        return previousResult(event.event_id)

    inventory.appendEvent(event, state="REVOCATION_PENDING")

    providerResult = keyProvider.blockOperations(
        target.providerReference,
        operations = policyFor(event.reason, target.purpose)
    )

    if not providerResult.confirmed:
        inventory.recordFailure(event.event_id, providerResult.error)
        alertOwnerAndIncidentTeam(event)
        return "PENDING_PROVIDER_CONFIRMATION"

    inventory.updateVersion(
        target,
        state = stateFor(event.reason),
        providerConfirmation = providerResult.reference,
        eventId = event.event_id
    )

    publishRevocationEvent(event)
    startDependencyAssessment(target, event)
    return "REVOCATION_RECORDED"
```

This is a flow model, not a runnable production API. Real implementations must authenticate callers, validate scope and current state, guard idempotency, handle race conditions against rotation or concurrent revocations, and persist every outcome to audit logs. `policyFor` must consult key type, purpose, cause, and response decisions; no fixed operation list fits every case.

## 9. Operational Checklist

Before closing a revocation event, responsible owners should verify:

- [ ] Correct `key_id`, version, provider, and scope revoked.
- [ ] Event ID, reason, actor, detection time, and effective time recorded.
- [ ] Provider confirmed blocking all required operations.
- [ ] Inventory accurately reflects state, remaining permissions, and provider evidence.
- [ ] Dependent aliases, workloads, certificates, caches, and policies updated or clearly tracked pending.
- [ ] Impacted data, DEKs, backups, and offline systems identified.
- [ ] Replacement keys and rewrap/re-encryption plans linked to old versions.
- [ ] Any legacy-key usage exceptions approved, scoped, time-bounded, and monitored.
- [ ] Reconciliation reports zero unresolved high-severity unassigned drift.
- [ ] Destruction evidence recorded only once key-material destruction is confirmed; historical records retained per policy.

Well-maintained inventories enable an organization to answer four questions after every revocation: which key was affected, which operations were blocked, which data and systems remain dependent, and what evidence proves remediation steps succeeded. When those answers are traceable and reconcilable, revocation becomes a controlled lifecycle workflow rather than isolated status toggling.
