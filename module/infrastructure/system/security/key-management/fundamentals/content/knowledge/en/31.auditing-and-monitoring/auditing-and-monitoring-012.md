# Audit retention

**Audit retention** is the policy and process defining how long audit records must be kept, where they are stored, at what protection level, who may access them, and when they may be destroyed. In cryptographic key management, audit retention preserves evidence of key creation, usage, permission changes, rotation, backup, recovery, revocation, and destruction so organizations can investigate incidents, prove compliance, and reconstruct security decisions.

Audit logs are valuable when an organization can trust that records are complete, accurately timed, free from unauthorized edits, and still readable throughout the required period. Retaining logs indefinitely does not automatically make a system more secure: log data can expose system architecture, identities, key IDs, tenant relationships, and business behavior. Retention must balance evidentiary needs, legal/contractual obligations, investigative capability, privacy, costs, and the risk of storing data too long.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, audit retention connects to the key lifecycle, KMS/HSM, IAM, key access control, backup/recovery, revocation, and destruction. This lesson focuses on classifying records, designing retention periods, protecting integrity, handling legal holds, long-term archiving, and controlled destruction.

## 1. Why is audit retention important?

A cryptographic event may execute in milliseconds while its consequences require investigation months or years later. For instance, an abused signing key, an erroneously granted `Decrypt` permission, a modified key policy, or a backup restored with the wrong key might only be discovered long after data was accessed.

Audit retention helps answer:

- Who or which workload invoked an operation on which key ID/version?
- When did `Encrypt`, `Decrypt`, `Sign`, `Export`, `Disable`, or `Destroy` occur, and what was the outcome?
- Which policy, grant, role, or ABAC attributes were effective at that time?
- Who created, modified, approved, or revoked permissions?
- Which keys were backed up, restored, rotated, or migrated to another provider?
- Were events fully delivered to monitoring systems, or were there log gaps?
- Was evidence altered, deleted, replaced, or recorded late?
- Can the organization prove records were retained and purged according to policy?

If logs were overwritten before an incident was detected, investigations may fail to determine impact scope. If logs are kept without integrity controls, attackers can erase traces or falsify timelines. If logs retain excessive sensitive data, the log repository itself becomes a new leakage source.

## 2. Distinguishing audit logs, application logs, and security telemetry

These data sources complement one another yet carry distinct purposes and retention requirements.

| Data type | Content | Key management examples | Primary objective |
|---|---|---|---|
| Audit log | Records of actions with identity, resource, operation, timestamp, and outcome | KMS `Decrypt`, grant creation, key policy change, HSM login, key rotation | Accountability and evidence |
| Application log | Internal application processing events | Keystore load errors, secret refresh failures, provider error codes | Diagnostics and operations |
| Security telemetry | Signals supporting detection and response | Decrypt volume spikes, access from unfamiliar networks, admin privilege usage | Detection and response |
| Configuration/change history | Configuration state and change history | Policy versions, providers, HSM firmware, retention policies | Reconstructing system state |
| Evidence package | Curated collection of records, snapshots, approvals, and test results | Key compromise investigation dossier or destruction confirmation | Auditing and proof |

An event may be replicated to a SIEM or analytics system, yet the analytics copy does not necessarily replace the authoritative source record. Clearly identify the system of record, synchronization method, and where immutable originals reside.

## 3. Scope of events to retain for key management

Do not log only encryption and decryption operations. Changes capable of altering key usability or trustworthiness must also be covered.

| Event group | Events to record | Crucial info fields |
|---|---|---|
| Key lifecycle | Create, generate, import, enable, disable, rotate, schedule deletion, destroy | Key ID, version, algorithm, purpose, actor, before/after states |
| Cryptographic operation | Encrypt, decrypt, sign, verify, wrap, unwrap, derive | Principal, operation, key reference, context reference, outcome, request ID |
| Access control | Grant, revoke grant, policy update, IAM role change, ABAC attribute change | Actor, affected principal, policy version, scope, and approval |
| Authentication | KMS/HSM login, token issue, failed authentication, session termination | Identity reference, source, assurance, outcome, and reason code |
| Provider/HSM | Token login, partition change, firmware/config update, slot state, provider registration | Device/partition, provider version, operator, change reference |
| Backup/recovery | Backup creation, export package, restore, quorum ceremony, recovery test | Backup ID, key version, participants, approval, outcome |
| Incident/revocation | Key compromise, emergency disable, certificate revocation, access containment | Incident ID, affected key, decision, timeline, and action |
| Audit administration | Logging config change, sink failure, retention change, hold/release, purge | Actor, policy version, scope, approval, and evidence |

Each organization must build an event catalog matching its actual services and providers. A KMS may emit operation-level events, whereas an HSM or provider may emit only logins, administrative actions, or device states. Do not assume every device offers identical granularity; gaps must be supplemented by logs at API gateways, application PEPs, or orchestration layers.

## 4. Determining retention periods

No single retention number fits every audit log. Duration depends on event type, data sensitivity, incident detection lag, legal/contractual duties, business data retention, and investigative capability.

Factors to consider:

1. **Legal and regulatory requirements:** identify applicable laws, industry standards, privacy statutes, financial rules, electronic evidence rules, and storage mandates for the organization, jurisdiction, and data class.
2. **Contracts and customer commitments:** SLAs, data processing agreements, audit clauses, or evidentiary obligations.
3. **Threat model:** how long an attacker could dwell inside the system before discovery; logs must span the window preceding detection.
4. **Cryptoperiod and data lifecycle:** a key may be retired while related ciphertexts, backups, or signatures still require verification.
5. **Investigation and incident response:** time needed to detect, analyze, scope, and resolve disputes.
6. **Privacy and data minimization:** avoid retaining identifiers or sensitive metadata longer than authorized purposes permit.
7. **Readability:** formats, schemas, signatures, certificates, and verification tools must remain usable throughout retention.
8. **Cost and recoverability:** storage volume, queries, egress, archive restores, replication, and periodic testing.

Specific periods must be approved by legal/compliance, security, data owners, and records management. Never assume all logs must be kept for 1 year, 7 years, or forever. Where requirements conflict, document the decision basis, owner, and legal hold handling.

## 5. Log classification and retention schedules

Classify logs by evidentiary value and risk, then attach distinct retention schedules. The table below is a design framework; durations are placeholders for organizations to populate after reviewing applicable obligations.

| Group | Examples | Retention class | Duration requiring approval |
|---|---|---|---|
| Key administration | Create/import/disable/destroy, policy updates | `KEY_ADMIN_AUDIT` | Per investigative, compliance, and key lifecycle needs |
| Key usage | Encrypt/decrypt/sign/unwrap/export | `KEY_OPERATION_AUDIT` | Per data sensitivity and required traceability window |
| Privileged access | HSM admin, root/break-glass, policy/grant changes | `PRIVILEGED_AUDIT` | Generally requires higher protection and longer retention than routine operational logs |
| Authentication | Login, failed login, token issue/revoke | `IDENTITY_AUDIT` | Per identity/security and privacy requirements |
| Provider/device | HSM state, firmware, slot, provider config | `CRYPTO_PLATFORM_AUDIT` | Per device lifecycle and change investigation needs |
| Backup/recovery | Backup, restore, quorum, recovery drill | `KEY_RECOVERY_AUDIT` | Per backup retention and recovery proof obligations |
| Monitoring/diagnostic | Latency, errors, health checks | `OPERATIONAL_TELEMETRY` | Per operational needs; normally differs from audit evidence |
| Review evidence | Access reviews, approvals, remediation | `CONTROL_EVIDENCE` | Per audit cycles and control documentation |

Each retention class needs an owner, purpose, start trigger, duration, storage location, integrity level, access controls, legal hold behavior, and purge workflow. Avoid applying a single retention rule to every event simply because they land in the same SIEM.

## 6. Audit storage pipeline architecture

A pipeline can separate ingestion, normalization, hot storage, long-term archiving, and controlled purging.

```mermaid
flowchart TD
    A[KMS / HSM / IAM / Application PEP] --> B[Collector / secure forwarder]
    B --> C[Durable queue / buffer]
    C --> D[Validate, timestamp, deduplicate]
    D --> E[Normalize + preserve source reference]
    E --> F[Hot searchable store]
    E --> G[Immutable archive]
    F --> H[SIEM / alerting / investigation]
    G --> I[Periodic integrity verification]
    I --> J[Retention / legal hold engine]
    J --> K[Approved purge + evidence]
```

Layers should be separated in permissions and failure domains:

- **Producers:** KMS, HSM, IAM, secret managers, application gateways, and approval systems.
- **Collector:** receives events over authenticated channels, verifies sources, adds transport metadata, and resists tampering.
- **Durable buffer:** holds events during downstream pauses; supports retries, backpressure, and queue-lag alerts.
- **Validation/normalization:** verifies schemas, timestamps, event IDs, sources, and required fields; preserves references to original records.
- **Hot store:** supports fast queries and alerting during active investigative windows.
- **Archive:** long-term storage with deletion controls, encryption, and integrity verification.
- **Retention engine:** evaluates expiry, legal holds, purge eligibility, and records purge evidence.

If logs reside in the same account, under the same admin rights, or within the same failure domain as the KMS, an attacker gaining admin access can delete both keys and evidence. Separate accounts/projects, identities, roles, network boundaries, and audit administration; ship logs to an independent protection domain.

## 7. Ensuring completeness and preventing log loss

An immutable log store is still unhelpful if producers fail to emit events or the pipeline drops records before writing. Both completeness and integrity must be ensured.

Essential controls:

- Enable audit sources per baseline and monitor logging configuration changes.
- Track sequences, event counters, or watermarks where sources support them.
- Record event occurrence time, collector receipt time, and archive confirmation time.
- Use durable queues, backoff retries, and monitored dead-letter queues.
- Design idempotent ingestion using event IDs or deduplication keys.
- Alert on silent producers, growing queue lag, rejected events, or unconfirmed archive writes.
- Audit the pipeline itself: who altered collectors, routes, filters, retention, or sinks.
- Periodically test with synthetic events and reconcile counts across source, collector, hot store, and archive.
- Preserve raw events or controlled source payloads when normalization schemas evolve.

Never equate "no anomalous logs" with "no activity occurred". A producer may have disabled logging, credentials may lack monitoring, the pipeline may be broken, or events may be misfiltered. Investigation reports must note telemetry gaps and confidence levels.

## 8. Timestamps, clock synchronization, and event ordering

Investigations rely on trustworthy timelines. Store at least:

- `eventTime`: when the source reported the event occurred.
- `observedTime`: when the collector received the event.
- `ingestedTime`: when the event was written to target storage.
- `sourceClockStatus` or equivalent metadata if clock trustworthiness can be assessed.
- `sequenceNumber` or `eventId` to handle duplicates and ordering within the same source.

Hosts must synchronize clocks via trusted time sources and be monitored for drift. Store UTC timestamps in timezone-explicit formats; preserve original source timestamps if the source has specific precision or semantics. Do not sort cross-system events solely by a single timestamp when clock drift or ingest latency is significant.

When clock skew occurs, `observedTime` reveals delayed events; `eventTime` remains necessary to capture source-recorded timing. Investigation reports should distinguish occurrence time, detection time, and recording time.

## 9. Protecting integrity and preventing log tampering

Audit records require evidence detecting edits or deletions. Multiple layers can be combined:

- Append-only or immutable storage with appropriate retention locks.
- Write permissions restricted solely to collectors; read, retention administration, and delete permissions separated.
- Encryption in transit and at rest, with log-protection keys independent or partitioned from business keys.
- Per-object/batch hashes and manifests recording counts, time ranges, and digests.
- Digital signatures on manifests or checkpoints using dedicated audit signing keys.
- Hash chains or Merkle trees to detect edits, deletions, or reordering within record sets.
- Periodically anchoring checkpoints/digests into an independent domain or WORM store to prevent rewriting the full chain.
- Verifying integrity on ingestion, archiving, restoration, and before presenting evidence.

A hash chain alone does not prevent an administrator with sufficient rights from rewriting the whole log and recomputing hashes. Protect checkpoints, signing keys, manifests, and admin rights in an independent domain. Digital signatures likewise do not prove event content was truthful if the original producer was compromised; they prove the signing source issued that content and it remained unaltered after signing.

## 10. Immutable storage and WORM

WORM (Write Once, Read Many) or object lock can block object modification/deletion during locked retention windows. However, distinguish governance vs. compliance modes per platform, as well as exact retention-lock semantics.

When designing immutable archives, determine:

- Who can create objects, read objects, and modify retention metadata.
- Whether retention can be shortened or bypassed, and who holds that permission.
- Whether retention locks apply per object, bucket, container, or account.
- Whether legal holds operate independently of expiration dates.
- Whether versioning retains overwritten object versions.
- Whether replication preserves object locks, legal holds, and metadata.
- Whether delete markers or lifecycle rules can make objects harder to reach even while originals persist.
- How to verify archive copies in other failure domains share identical integrity.

Do not assume turning on object lock is sufficient. Account admin permissions, archive encryption keys, replication policies, and audit controls on the log store itself must all be reviewed. Test deletion, overwriting, shortening retention, and restoration in a test environment matching vendor semantics.

## 11. Encrypting audit logs and managing log protection keys

Audit logs often contain sensitive metadata such as principal IDs, key IDs, tenants, IPs, policy names, resource paths, and access times. Encrypt logs in transit and at rest, and keep log-protection keys separate from the keys logs record.

Design principles:

- Use TLS with certificate and hostname verification for log transport.
- Encrypt archives with appropriate DEKs; wrap DEKs with KEKs managed in KMS/HSM.
- Use dedicated key purposes for audit storage; avoid reusing business keys.
- Restrict archive decrypt rights to forensic/audit roles and approved procedures.
- Separate key administrators from log readers and audit administrators.
- Plan KEK rotation, DEK rewrapping, and historical archive readability.
- Back up metadata, wrapped DEKs, key references, and policies required for recovery.
- Never destroy keys protecting audit archives while records remain within retention or under legal hold.

If using crypto-erasure to destroy logs, prove no copies of decryption keys, wrapped DEKs, or recoverable replicas remain. Crypto-erasure does not replace deleting objects or metadata when mandated by law/contracts, and must never be used to destroy evidence under legal hold.

## 12. Data minimization and privacy

Audit logs must suffice for traceability without becoming stores of secrets or unnecessary personal data.

Never log the following in routine audit events:

- Raw key material, private keys, plaintext DEKs, or secret shares.
- Passwords, PINs, bearer tokens, API secrets, session cookies, or full credentials.
- Plaintext customer data or contents of signed/encrypted documents.
- Full requests/responses if they may hold secrets or personal data.
- Encryption context/AAD containing unnecessary sensitive information.

Instead, use key IDs, versions, operations, outcomes, reason codes, correlation IDs, and controlled references. Principals or tenants can be pseudonymized in analytics stores while preserving investigative capability via a separately protected mapping. Do not naively hash low-entropy identifiers that are easily guessed; use tokenization or keyed HMAC under an appropriate privacy design.

Evaluate data residency, cross-border access, personal data retention, and deletion mandates. If an audit record contains personal data, apply matching classification and retention; never assume all audit logs are exempt from privacy rules.

## 13. Retention lifecycle: hot, warm, cold, and archive

Logs can move across storage tiers as query frequency drops over time.

| Tier | Purpose | Requirements |
|---|---|---|
| Hot | Near-real-time investigation and alerting | Fast queries, indexing, access control, shorter duration |
| Warm | Periodic investigation and trend analysis | Lower cost, still queryable within acceptable latency |
| Cold/archive | Long-term evidence, compliance, and rare incidents | Immutable/integrity-protected, encrypted, cataloged, with restore procedures |
| Expired/purge | Records past expiry with no active holds | Eligibility check, approval if needed, deleting all copies per policy |

Tier transitions must not strip event IDs, timestamps, sources, schema versions, integrity manifests, or legal hold metadata. Record archive object IDs and mappings from event ranges to objects so evidence remains locatable.

Periodically test archive readability. A compressed file with a valid checksum yet missing schema, codec, certificate chain, or decryption key may be unusable years later. Store format documentation, schema versions, and compatible verification tools alongside archives.

## 14. Retention start timing and late-arriving events

Policies must specify when the retention clock starts. This may be event time, ingestion time, or another milestone depending on legal mandates and source semantics.

Examples:

- For audit events, retention often starts on event occurrence date or record closure date per approved policy.
- For incident evidence, retention may start upon incident closure or per legal/records schedules.
- For operational telemetry, retention may start on ingestion date.
- For access review evidence, retention may tie to the review cycle or control attestation date.

Late-arriving events must not be deleted immediately simply because `eventTime` already passed expiry before ingestion. Define late-arrival windows, handling for events under investigation, and how expiry applies when late events appear. Records may need extended retention if linked to an incident, legal hold, or evidentiary obligation.

Never automatically extend retention indefinitely merely because an event arrived late. Record the cause, source, and receipt time, and apply the approved schedule.

## 15. Legal holds and investigation holds

A legal hold is a directive suspending destruction or modification of a set of records due to litigation, investigation, regulatory request, or evidence-preservation duties. An investigation hold may be applied under internal procedures during security incidents.

A hold record must define:

- Hold ID, requester, approver, and basis.
- Scope: event ranges, key IDs, principals, tenants, incidents, accounts, or archive objects.
- Start timestamp, status, and release conditions.
- Owner responsible for reviewing the hold.
- Affected copies, replicas, exports, and backups.
- Access restrictions and integrity preservation mandates.
- Hold release evidence and subsequent retention disposition.

Holds must apply uniformly across hot stores, archives, replicas, exports, backups, and investigative copies within control scope. Never just tag a record in a dashboard while letting storage lifecycle rules delete underlying replicas.

Only authorized personnel may create or release holds. Never auto-release holds upon incident closure without legal/compliance confirmation. Once released, recalculate expiry per schedule and store evidence of the decision.

## 16. Purging and destruction upon expiration

When records reach expiration, the system must verify whether active legal holds, investigation holds, retention extensions, or dependencies remain. Purge only when eligible.

A purge workflow should include:

1. Identify record/object sets reaching expiry under the right retention class.
2. Check legal holds, investigation holds, incidents, disputes, and retention extensions.
3. Identify all copies: hot indexes, warm stores, archives, replicas, exports, backups, and caches.
4. Verify requester and approver per policy.
5. Execute deletion according to the semantics of each storage tier and vendor.
6. Verify objects, versions, replicas, and indexes are no longer accessible as required.
7. Record purge evidence including scope, policy version, timestamp, actor, outcome, and exceptions.
8. Retain purge evidence under its own schedule to prove policy execution.

Purge evidence should never contain the deleted log contents. It needs only enough metadata to prove which dataset was processed, under which policy, and what verification showed.

Deleting logical objects does not necessarily overwrite physical media immediately. For cloud object storage, backups, and immutable media, state exact deletion semantics, propagation times, and vendor-documented limits. Never claim "physically wiped" if only a reference or delete marker was created.

## 17. Retention of audits tied to the key lifecycle

Audit logs must be retained long enough to explain a key's entire lifecycle and key dependencies.

| Lifecycle event | Why evidence is needed | What to keep |
|---|---|---|
| Key generation/import | Prove origin, executor, and configuration | Key ID/version, algorithm, purpose, source type, actor, approval |
| Key distribution/grant | Identify who was authorized to use it | Principal, action, scope, policy/grant version |
| Key usage | Investigate data access or unauthorized signing | Operation, key reference, principal, outcome, correlation ID |
| Rotation/rewrap | Reconstruct relationship between key versions and data | Old/new key version, operation ID, migration outcome |
| Backup/restore | Prove recoverability and custody | Backup ID, key version, participants, approval, restore outcome |
| Disable/revocation | Establish when usage ceased being permitted | State transition, actor, reason, propagation evidence |
| Destruction | Prove key was destroyed under approval | Key reference, destruction request, approval, provider result, verification |
| Access review | Prove permissions were recertified | Snapshot, reviewer, decision, remediation, and exceptions |

When a key is destroyed, audit records about that key may still require retention to prove history. Do not equate destroying a key with destroying logs describing the key. Conversely, never keep raw keys or secrets in audits "for future investigation"; metadata and references suffice in nearly all cases.

## 18. KMS and HSM: points of attention

### 18.1. KMS

KMS platforms typically provide audit events for key operations and policy edits, yet details vary by service, region, account, key type, and logging configuration. Confirm:

- Which events are logged by default and which require explicit opt-in?
- Do logs include principal, key ID, operation, region, request ID, and error results?
- Are changes to key policies, grants, aliases, tags, rotation schedules, and deletion schedules logged?
- Can events arrive delayed, duplicated, or missing during service disruptions?
- How are logs shipped to an independent account or storage?
- Who holds permissions to disable trails, alter destinations, or alter retention?
- Do audit logs cover cross-account usage and service-to-service calls?

Do not assume every KMS logs complete plaintext context or all internal actions. Check service documentation, test actual emitted events, and supplement with application/API gateway audits where needed.

### 18.2. HSM

HSMs can log internal audits covering logins, roles, sessions, key objects, and administrative actions. Some appliances have finite audit buffers or require explicit export/forwarding setup. Determine:

- Where do audit logs reside: inside the HSM, host, appliance manager, or SIEM?
- When the buffer fills, does the device block operations, drop events, or overwrite?
- Who can clear logs, reset devices, or alter audit configuration?
- Are logs signed or integrity-protected?
- How is the HSM clock synchronized and how is drift monitored?
- Are there events per cryptographic operation or only administrative events?
- Which IDs link logs across cluster nodes/partitions/replicas?

If an HSM does not emit granular events for every operation, the PKCS#11/provider integration layer or service gateway must log request metadata and outcomes. Avoid logging PINs, key material, or sensitive inputs.

## 19. Schema management and long-term readability

Audit records may be stored for years while producers and schemas evolve. Version schemas and preserve field semantics.

An event envelope might contain:

```json
{
  "schemaVersion": "2.1",
  "eventId": "evt-01J9EXAMPLE",
  "eventType": "kms.key.decrypt",
  "eventTime": "2026-11-28T03:15:21.481Z",
  "observedTime": "2026-11-28T03:15:22.006Z",
  "source": {
    "system": "payments-kms-gateway",
    "region": "ap-southeast-1",
    "instance": "gateway-17"
  },
  "actor": {
    "principalRef": "workload://billing-api-prod",
    "principalType": "WORKLOAD"
  },
  "resource": {
    "keyId": "key-ref-7f31",
    "keyVersion": "v5",
    "purpose": "payment-data"
  },
  "operation": "Decrypt",
  "result": "DENY",
  "reasonCode": "TENANT_CONTEXT_MISMATCH",
  "requestId": "req-82a1",
  "policyVersion": "key-policy-31"
}
```

This is an illustrative schema, not a specific KMS standard. It contains no ciphertext, plaintext, secrets, or key bytes. If raw events must be retained, protect them separately and clearly link raw payloads to normalized records.

When schemas evolve, never reinterpret legacy records under a new schema without retaining version info. Archives must preserve schema definitions, enum mappings, timezone semantics, field dictionaries, and verification tools. Avoid reusing field names with new meanings, as that corrupts historical reports.

## 20. Java: checking eligibility before purging

Applications can model retention decisions prior to calling storage APIs. The example below checks eligibility only; it performs no deletion.

```java
import java.time.Instant;
import java.util.Objects;

enum HoldState {
    NONE, LEGAL_HOLD, INVESTIGATION_HOLD
}

record AuditRecordRef(
        String eventId,
        String retentionClass,
        Instant retentionStart,
        Instant expiresAt,
        HoldState holdState,
        String archiveObjectId) {}

record PurgeDecision(
        boolean eligible,
        String reason,
        Instant evaluatedAt) {}

final class AuditRetentionPolicy {
    private AuditRetentionPolicy() {}

    static PurgeDecision evaluate(AuditRecordRef record, Instant now) {
        Objects.requireNonNull(record, "record");
        Objects.requireNonNull(now, "now");

        if (isBlank(record.eventId())
                || isBlank(record.retentionClass())
                || record.retentionStart() == null
                || record.expiresAt() == null
                || record.holdState() == null) {
            return new PurgeDecision(false, "INCOMPLETE_RETENTION_METADATA", now);
        }
        if (record.expiresAt().isBefore(record.retentionStart())) {
            return new PurgeDecision(false, "INVALID_RETENTION_WINDOW", now);
        }
        if (record.holdState() != HoldState.NONE) {
            return new PurgeDecision(false, "ACTIVE_HOLD", now);
        }
        if (now.isBefore(record.expiresAt())) {
            return new PurgeDecision(false, "RETENTION_NOT_EXPIRED", now);
        }
        if (isBlank(record.archiveObjectId())) {
            return new PurgeDecision(false, "ARCHIVE_REFERENCE_MISSING", now);
        }
        return new PurgeDecision(true, "RETENTION_EXPIRED_NO_HOLD", now);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

This snippet demonstrates failing closed when metadata is missing or a hold is active. In production, decisions must query holds from the authoritative source, check replicas, incident states, legal schedules, approval rights, and archive status. Guard against TOCTOU races: a hold may be placed after evaluation but before purge execution. Consequently, recheck holds and expiration at execution time using locks/versions/CAS or appropriate transactions, and audit both decision and result.

`record` types require Java 16 or newer. On older JDKs, replace with ordinary immutable classes. `PurgeDecision.eligible=true` merely permits downstream review; it is neither a delete command nor a substitute for approval workflows.

## 21. Legal holds and purging in distributed systems

An audit event may have multiple copies: hot index, archive, replicas, investigative exports, backup storage, SIEM, and data lake. A single retention controller cannot assume every copy was deleted.

Distributed design requires:

- An authoritative hold registry with stable IDs.
- Mappings from event IDs/ranges to objects, partitions, indexes, and replicas.
- Hold/release propagation across every tier and copy-holding consumer.
- Versions or generations preventing purge workers from acting on stale snapshots.
- Idempotent purge operations and controlled retries.
- Tombstone/purge markers containing none of the deleted data yet detecting resurrected copies.
- Reconciliation jobs comparing inventory against actual state in each storage tier.
- Per-location evidence and aggregated outcomes, including unconfirmed locations.

If a replica is offline, explicitly record an incomplete state and resume once the replica returns. Never mark a system-wide purge complete merely because the primary object was deleted.

## 22. Testing retention and integrity

Retention policies must be tested on synthetic data before applying to live logs. Key test groups:

| Test | Scenario | Expected result |
|---|---|---|
| Expiry boundary | `now` before, equal to, and after `expiresAt` | Decisions follow defined boundary rules; no premature deletion |
| Active legal hold | Record expired yet legal hold active | No purge |
| Investigation hold | Open incident | No purge |
| Missing metadata | Missing class, expiry, or archive reference | Fail closed, route to investigation queue |
| Late arrival | Old event ingested late | Apply late-arrival policy and record receipt time |
| Duplicate event | Same event ID arrives repeatedly | Deduplicate without losing source evidence |
| Clock drift | `eventTime` diverges widely from `observedTime` | Alert and preserve both timestamps |
| Integrity tamper | Modified bytes, deleted object, or reordered records | Hash/signature/checkpoint verification fails |
| Key rotation | Archive KEK rotates version | Older archives remain readable via valid key version |
| Restore | Restore archive and old schema | Integrity verified and parsed under old schema |
| Replica outage | A replica missed hold or purge | State marked incomplete, reconciliation triggered |
| Hold race | Hold added after eligibility check | Recheck blocks purge |
| Purge verification | Delete objects, versions, and indexes | Per-tier evidence generated |

Beyond functional tests, run drills for legal holds, archive restores, key recovery, log pipeline outages, and incident investigations. Tests must prove both allow and deny paths.

## 23. Monitoring metrics for audit retention

Tracking metrics catches pipeline gaps and drift:

- Event volume by producer, event type, and retention class.
- Rate of rejected, malformed, duplicate, or dead-lettered events.
- Ingest lag across `eventTime`, `observedTime`, and `ingestedTime`.
- Producer heartbeats and time since last event for critical sources.
- Queue depth, retry counts, archive write latency, and failed uploads.
- Integrity verification failures, signature failures, and missing checkpoints.
- Rate of events missing required metadata or using unsupported schema versions.
- Counts of records nearing expiry, under legal hold, past expiry unpurged, and failed purges.
- Archive restore drill success rate and evidence retrieval latency.
- Counts of changes to retention policies, hold registries, collectors, or sinks.

Alert on changes capable of destroying evidence—such as disabling audit sources, changing destinations, shortening retention, deleting archive protection keys, or disabling integrity verification. Route these alerts to a system independent of the monitored control plane.

## 24. Common mistakes

| Mistake | Consequence | Control |
|---|---|---|
| One retention period for all logs | Drops vital evidence or keeps excess data | Classify by event and purpose |
| Retaining logs indefinitely | Inflates cost, privacy risk, and attack surface | Retention schedules and controlled purging |
| Storing only in the same account as KMS | Attackers delete keys and logs together | Separate accounts, identities, and failure domains |
| Enabling WORM without completeness checks | Unemitted events are still lost silently | Monitor producers, queues, watermarks, and synthetic events |
| Hash chain without independent checkpoints | Attackers can rewrite the full chain | Sign checkpoints and anchor in an independent domain |
| Logging raw requests/responses | Tokens, keys, or plaintext leak | Data minimization and structured events |
| Unversioned schemas | Historical logs become uninterpretable | Schema registry and archive metadata |
| Arbitrarily starting retention from ingest | Legal or investigative windows misalign | Define retention start per class |
| Ignoring legal holds on replicas | Evidence copies deleted inadvertently | Hold registry and propagation/reconciliation |
| Deleting objects without versions/indexes/replicas | Data remains accessible elsewhere | Purge inventory and per-tier verification |
| Destroying archive KEK too early | Historical logs become unreadable | Bind key lifecycle to archive retention |
| Not keeping purge evidence | Cannot prove policy-compliant destruction | Store purge metadata independently |

## 25. Audit retention implementation checklist

Before putting policies into production, confirm:

- [ ] Event catalog covers KMS, HSM, IAM, providers, backup/recovery, and application PEPs.
- [ ] System of record and analytical copies are clearly distinguished.
- [ ] Each retention class defines owner, purpose, start trigger, expiry, and legal hold behavior.
- [ ] Durations approved by legal/compliance, security, and data owners.
- [ ] Pipeline has durable buffering, retries, deduplication, dead-letter queue, and log-loss alerts.
- [ ] Events preserve `eventTime`, `observedTime`, `ingestTime`, source, and schema version.
- [ ] Integrity combines immutable storage and appropriate manifests/hashes/signatures/checkpoints.
- [ ] Collector, reader, retention admin, key admin, and purge operator permissions are separated.
- [ ] Logs are encrypted; archive protection keys have dedicated purpose and lifecycle.
- [ ] Logs exclude raw keys, passwords, tokens, PINs, or sensitive plaintext.
- [ ] Data residency, privacy, pseudonymization, and access reviews are defined.
- [ ] Hot/warm/archive transitions preserve metadata, integrity, and holds.
- [ ] Legal/investigation holds cover every replica, export, and backup in scope.
- [ ] Purging includes eligibility checks, approvals, TOCTOU rechecks, and per-tier verification.
- [ ] Purge evidence is retained separately under its approved retention class.
- [ ] Archive restores, integrity checks, schema compatibility, and key recovery are rehearsed.
- [ ] Monitoring detects pipeline gaps, retention changes, hold failures, and purge failures.
- [ ] Runbooks exist for investigating, preserving evidence, and responding to compromised log sources or archives.

Audit retention enables organizations to retain timely, verifiable evidence of key management activity. A sound design specifies which events to log, when retention starts, who may read or alter records, how tampering/deletion is detected, how legal holds are enforced, and how purges are proven. By combining complete pipelines, immutable archives, independent log-protection keys, data minimization, and restore drills, audit logs can serve investigations and audits without becoming an uncontrolled repository of secrets.
