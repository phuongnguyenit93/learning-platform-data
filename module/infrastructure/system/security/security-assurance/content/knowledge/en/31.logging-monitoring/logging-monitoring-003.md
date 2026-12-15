# Log Integrity: Ensuring the Integrity of Security Logs and Evidence

In modern systems, logs are essential data for detecting attacks, investigating incidents, auditing administrative actions, reconstructing event timelines, and proving that a security control is operating effectively. However, seeing a record in a dashboard is not sufficient to conclude that the data is trustworthy. Logs can be altered, forged, deleted, truncated, timestamped inaccurately, or lost between the source and the storage system.

**Log integrity** is the capability to protect against or detect unauthorized modifications to log contents within a defined scope, together with evidence enabling verification of that claim. For logs to serve reliably in investigations, provenance, completeness, ordering, timing, accessibility, and evidence-custody protection must also be considered.

This lesson belongs to the **Logging and Monitoring** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module aims for evidence-based evaluation showing that a system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation—within a continuous security assurance program. Accordingly, each log protection mechanism in this lesson must be translated into concrete criteria, checks, and assessment evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish integrity, authenticity, completeness, ordering, timeliness, availability, and confidentiality of logs.
2. Model risks of log modification, deletion, forgery, loss, duplication, and delay.
3. Design a multi-layered log collection, transport, processing, retention, and verification chain.
4. Explain the proper role and limitations of hashes, HMAC, digital signatures, hash chains, Merkle trees, and immutable storage.
5. Establish controls, pass criteria, evidence, and negative tests to verify log integrity.
6. Build processes for chain of custody, finding handling, and post-remediation retesting.

## 2. Log Integrity and Related Properties

### 2.1. When Can Logs Be Used as Evidence?

A security log record typically requires these fields:

| Field | Meaning | Example |
|---|---|---|
| event_id, source_id | Identifies the event and emitting source | evt-184, payments-api/prod |
| event_time | Time the source recorded the event | 2026-11-28T07:15:20Z |
| receive_time, ingest_time | Time the agent/collector received and the system stored it | 2026-11-28T07:15:21Z |
| actor_id, action, outcome | Who did what, with what result | principal-219, permission.update, DENY |
| resource_id, request_id | Target object and cross-system correlation | merchant-708, req-44b7 |
| sequence, epoch | Sequence within a source/partition | 184, instance-3 |
| schema_version, integrity_ref | Format and verification reference point | v2, batch-07 |

These values are only examples. Not every event needs every field, but each **critical event class** needs a defined schema and data precision level. Do not put passwords, private keys, bearer tokens, or unnecessary personal data into logs for auditing purposes.

### 2.2. Non-Identical Properties

| Property | Question | Example Deviation |
|---|---|---|
| **Integrity** | Has content been altered without authorization relative to the original or trusted commitment point? | A DENY event changed to ALLOW |
| **Authenticity** | Is there evidence of the declared origin or signing system? | A rogue collector emits events under another app's name |
| **Completeness** | Were all events within the mandatory scope recorded and collected? | 10 minutes of logs lost when a queue filled up |
| **Ordering** | Can the necessary order among events be determined? | A batch arrives late or is replayed |
| **Timeliness** | Did logs reach the monitoring system within the allowed timeframe? | Critical events delayed by several hours |
| **Availability** | Can evidence be accessed when needed for investigation? | Log store cannot be queried after an incident |
| **Confidentiality** | Who is permitted to view log data and sensitive metadata? | Logs accidentally contain access keys |

A file's hash can match completely while the file is still **missing events** due to collection failures. A valid signature can be produced over false records by a compromised source. Therefore, do not use integrity as a substitute for completeness or authenticity.

### 2.3. Do Not Equate Integrity with Encryption

- **TLS** protects confidentiality and integrity over a connection per the configured authentication mechanism; after decryption at the endpoint, logs can still be altered.
- **Encryption at rest** protects stored content per the key/permission model; enabling it alone does not prove nobody can delete or replace files.
- **Checksum/hash** compares bytes against a reference value; if the reference is modified alongside the file, verification can be fooled.
- **HMAC/digital signatures** provide verification based on keys and a trust model; they do not prove the source recorded every event.
- **WORM/immutable retention** protects already-written objects during the retention window per actual platform features and permissions; it does not prevent log loss prior to writing.

A sound evaluation must state **which objects are protected, from what point in time, against which threat actors, and for what duration**.

## 3. Threat Model for Log Integrity

Critical assets include source logs, buffered data, segments/batches, normalized logs, manifests, hashes/checkpoints, signing keys, retention policies, store admin accounts, audit logs of the pipeline itself, and investigative records.

### 3.1. Risk Scenarios

| Attack/Failure Point | Scenario | Consequence |
|---|---|---|
| Compromised application | Attacker disables logging or emits fake events | Loss of truth at the source |
| Log injection | Input contains newlines or structures that break parsers | Forges or alters event meaning |
| Agent/collector | Agent crash, disk full, buffer overflow, drop configuration | Lost or delayed events |
| Transport channel | Spoofed endpoint, data tampering, flawed retry/replay | Wrong origin, duplicate or missing batches |
| Parser/normalizer | Drops key fields, discards events failing schema | Downstream evidence does not reflect source |
| Log store | Modification, deletion, truncation, or loss of old records | Loss of history and investigative trails |
| Privileged access | Same admin controls app, logs, checkpoints, and keys | Can alter evidence simultaneously |
| Signing keys | Keys exposed or rotation unmanaged | Attacker forges authentication tags |
| Time | Clock drift, reset, altering `event_time` | Distorted timeline reconstruction |
| Evidence export/transfer | Modified copies, lost metadata, unrecorded handoffs | Unclear chain of custody |

Do not build a threat model solely for external hackers. Highly privileged insiders, misconfigurations, storage failures, and pipeline upgrades also create integrity risks.

### 3.2. Trust Boundaries

~~~mermaid
flowchart LR
    APP["Application / OS / DB / Cloud audit"] --> AG["Agent + local buffer"]
    AG --> BROKER["Collector / broker"]
    BROKER --> NORMAL["Parser / normalizer"]
    NORMAL --> SEARCH["SIEM / Search"]
    NORMAL --> VAULT["Evidence store"]
    BROKER --> CHECK["Signer + checkpoint"]
    CHECK --> ROOT["Independent checkpoint store"]
    VAULT --> VER["Verifier / Auditor"]
    ROOT --> VER
~~~

At each hop, answer: who creates, who can edit, who can delete, who authenticates, and who monitors loss. **Trust anchor placement** matters greatly. If hashes are computed only at the collector, they prove data did not change after the collector committed it; they do not prove the upstream source was unaltered. For critical logs, collect from independent audit sources when available: identity systems, API gateways, DB audits, or cloud control planes.

### 3.3. Sample Security Objectives

Suppose a payment service must track every permission change in production:

1. Every successful or failed permission change operation is recorded under a unified schema.
2. Logs are transferred from application nodes to the central store within approved latency, with outage alerts.
3. Application administrators cannot alter or delete data already committed to the evidence store.
4. Any unauthorized modification to bytes of a committed segment causes verification to fail.
5. Missing events, segments, or checkpoints are detected after the defined late-arrival window.
6. Evidence can be exported, verifying keys, digests, timestamps, scope, and handoff history.

These criteria must align with the risk assessment, owners, risk levels, and regulations rather than applying a single retention threshold to all log types.

## 4. Reliable Log Collection and Storage Pipelines

### 4.1. Structured Logging

Free-form logs are prone to injection, inconsistent timestamps, and hard to search. An illustrative structured event:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-000184",
  "source_id": "payments-api/prod",
  "instance_epoch": "pod-7d9a",
  "sequence": 184,
  "event_time": "2026-11-28T07:15:20.130Z",
  "action": "permission.change",
  "actor_id": "principal-219",
  "resource_id": "merchant-708",
  "outcome": "DENY",
  "request_id": "req-44b7"
}
~~~

The schema must specify required/optional fields, data types, escaping, lengths, and valid values. Parsers must safely handle anomalous input: newlines, Unicode, duplicate JSON keys, invalid timestamps, and oversized payloads. Never concatenate user input directly into log lines in ways that permit forging prefixes, severities, or events.

### 4.2. Distinguishing Timestamps

- **event_time:** when the source reports the event occurred.
- **receive_time:** when the agent/collector received it.
- **ingest_time:** when the system stored or indexed the event.

Store these timestamps in UTC with explicit timezone notation and monitor source clocks. An event with an old `event_time` is not necessarily an attack: it may result from clock drift or backfill. Recognizing this avoids false detections and distinguishes pipeline latency from the actual time of behavior.

### 4.3. Delivery with Loss Control

Agent/broker design should define:

- **Acknowledgement:** confirm when the receiver has durably accepted data per contract, avoiding mistaking a successful API call for durable storage.
- **Buffer/queue:** hold data temporarily when network or broker fails; manage disk exhaustion and overload policies.
- **Retry/backoff:** appropriately bounded; monitor prolonged failures.
- **Event ID and idempotency:** handle duplicates under at-least-once delivery.
- **Sequence:** detect gaps within a source/partition.
- **Dead-letter:** store parse-failed events for investigation instead of silently discarding them.
- **Metrics:** `dropped_events`, `queue_lag`, `ingest_delay`, `retry_errors`, `bytes_sent`, and `agent_health`.
- **Heartbeat:** detect when a source or checkpoint stops sending, even when no business events occur.

Do not claim “zero log loss” without testing failure conditions within the committed scope. A pipeline cannot protect events the application never generated.

### 4.4. Raw and Normalized Data

A normalizer may mask personal data, rename fields, convert timestamp formats, or enrich metadata. This can be legitimate, provided you distinguish:

- **Raw event:** the pre-transformation record, if policy allows retention.
- **Normalized event:** the event after applying processing rules.
- **Transformation record:** parser version, timestamp, rules, and mappings.
- **Integrity reference:** hash/signature/batch of the committed object.
- **Linkage:** how to trace the same event across systems.

Do not expect the hash of a raw event to equal the hash of a normalized event. Assurance must verify both **byte-level integrity** and **processing/semantic integrity** at transformation stages.

## 5. Hash, HMAC, and Digital Signatures

### 5.1. Hash and Trust Anchor

SHA-256 computes a digest over exact bytes:

~~~text
digest = SHA-256(exact_bytes_of_log_segment)
~~~

If content changes, the new digest will almost certainly differ from the old digest. However, if an attacker can alter **both the log and the reference digest**, verification can still PASS.

~~~bash
sha256sum events.ndjson
sha256sum --check evidence.sha256
~~~

The second command assumes the `evidence.sha256` manifest has already been authenticated and independently managed. A checksum file placed next to logs with the same write permissions is insufficient as tamper-resistance evidence.

### 5.2. HMAC

HMAC uses a secret key and the data to authenticate:

~~~text
tag = HMAC-SHA-256(key, canonical(segment))
verify(key, segment, tag) -> PASS or FAIL
~~~

HMAC protects against parties who do not possess the key. **Every party holding the key can generate a valid new HMAC**, so sharing one key across multiple teams does not provide independent proof of which party actually signed. Control key access, rotation, compromise handling, key IDs, and key lifetimes.

### 5.3. Digital Signatures

A system signs manifests or segments with a private key, and verifiers use a trusted public key. To conclude verification passes, evaluate:

1. Approved algorithm, parameters, signature format, and signed payload.
2. Signer identity, public key/certificate, and trust policy.
3. Validity, rotation, and point-in-time key compromise or revocation events.
4. Signing time, segment scope, and timestamp proof capability.
5. Private key protection policies, access restrictions, and signing audits.

**A valid signature does not prove an honest source** if an attacker compromised the source before signing. Signatures also do not prove missing segments did not exist.

### 5.4. Canonicalization for Signing

The two JSON objects below have equivalent field content but different bytes:

~~~json
{"action":"login","outcome":"DENY"}
~~~

~~~json
{"outcome":"DENY","action":"login"}
~~~

Direct byte hashes differ. If the system requires signatures over semantic structures, define canonicalization covering field ordering, UTF-8, Unicode, numbers, timestamps, escaping, duplicate keys, schema version, and absent fields. Serialization changes must create a new version; retain historical versions to re-verify old data.

## 6. Hash Chains and Independent Checkpoints

### 6.1. Hash Chain Principle

Events within a stream can be linked:

~~~text
h_0 = trusted_genesis_hash
h_i = SHA-256(
  encode(h_(i-1), source_id, epoch, sequence_i, canonical(event_i))
)
~~~

The `encode` function must delimit types and lengths unambiguously. Modifying an event mid-chain alters that event's hash and all subsequent hashes when compared against a trusted hash/commitment.

**Limitation:** an attacker can rewrite the entire chain if they can also replace the reference value; tail truncation is hard to detect without an expected anchor. **Periodic checkpoints** are needed, preferably signed and stored where administrative privileges are independent, paired with expected event counts or heartbeats.

### 6.2. Merkle Trees

A Merkle tree builds leaf hashes from events/batches and combines them into a root hash. A Merkle inclusion proof verifies a record belongs to a committed batch without transmitting the whole batch.

A Merkle root only binds **the dataset actually placed into the tree**. If events were dropped before tree construction, a valid root can still represent an incomplete batch. Source, sequence, count, and checkpoint anchors must still be checked.

### 6.3. Reference Checkpoint

~~~yaml
checkpoint_id: "payments-2026-11-28T07:20Z"
source_id: "payments-api/prod"
epoch: "pod-7d9a"
sequence_from: 150001
sequence_to: 150487
event_count: 487
period_start: "2026-11-28T07:15:00Z"
period_end: "2026-11-28T07:20:00Z"
canonicalization_version: "v2"
hash_algorithm: "SHA-256"
root_hash: "EXAMPLE_ROOT_HASH"
signer_key_id: "signer-v4"
signature_ref: "signatures/checkpoint-0720.sig"
~~~

All values are purely hypothetical. Presence of a `signature_ref` field is not enough: a real signature and verification against a trusted key are required. Checkpoints should be sent to an independent store, recording receive times, monitoring missing checkpoints, and protecting them throughout retention.

### 6.4. Latency, Sequence Gaps, and Tail Truncation

In distributed systems, events may arrive late or out of order. Checks must define:

- Late-arrival windows and period-closing conditions.
- Handling of retries, duplicates, backfills, and sequence restarts.
- Epoch identifiers when an instance restarts.
- Alert thresholds for missing checkpoints and lost log sources.
- Expected end anchors from independent sources, rather than inspecting only remaining files.

A sequence gap before period close may merely reflect late arrivals. After the defined wait threshold, however, a suspect status and finding must be raised if reconciliation fails.

## 7. Immutable Storage and Separation of Duties

### 7.1. WORM and Retention Lock

Write Once Read Many (WORM) and immutable retention features aim to prevent or restrict editing/deleting written objects during the retention period. Capabilities to consider by service include:

- **AWS S3 Object Lock:** configured retention and legal hold; requires understanding versioning and governance/compliance modes.
- **Azure Blob immutable storage:** time-based retention policies and legal holds where appropriate.
- **Google Cloud Storage Bucket Lock:** retention policies locked via platform mechanisms.

These services have distinct semantics, permissions, and limitations. Never claim “logging is enabled so logs are immutable”. Also distinguish the phase **before commit to the store** from the phase after the store applies the policy.

### 7.2. Role-Based Separation of Duties

| Role | Required Permissions | Restrictions to Verify |
|---|---|---|
| Application/producer | Emit events and send to permitted endpoint | Cannot delete history or alter checkpoints |
| Agent/collector | Forward, append new batches, view metrics | Cannot delete old records or alter retention |
| Service operations team | Observe in-scope logs and troubleshoot errors | Cannot delete evidence of their own actions |
| Monitoring/SOC team | Read, search, create alerts, manage cases | Cannot directly alter committed raw data |
| Storage admin | Manage platform per procedure | Privileged actions require approval/audit and independent controls |
| Audit team | Read evidence, checkpoints, and run verification | Does not alter originals during analysis |
| Key admin | Manage/rotate/revoke keys per policy | Cannot unilaterally alter logs and related evidence |

Assurance must inspect **effective permissions**, including inherited organization/tenant permissions, IAM roles, admin groups, encryption keys, backups, and high-level roles, rather than checking only a single bucket ACL.

### 7.3. Separating Search Store and Evidence Store

SIEMs typically optimize for search, enrichment, indexing, retention efficiency, and performance. Evidence stores prioritize protecting raw segments, manifests, and checkpoints for the full audit duration.

~~~mermaid
flowchart LR
    SOURCE["Log source"] --> AG["Agent/collector"]
    AG --> SIEM["Search/SIEM"]
    AG --> EVIDENCE["Evidence store with retention"]
    AG --> SIGN["Signer/checkpoint"]
    SIGN --> INDEPENDENT["Independent checkpoint store"]
    EVIDENCE --> VERIFY["Verifier"]
    INDEPENDENT --> VERIFY
~~~

If the collector is compromised before sending to the evidence store, WORM storage may still preserve forged data. That is why identity, source auditing, and independent reconciliation are needed.

### 7.4. Retention and Personal Data

Logs may contain customer information or intellectual property. Keeping data immutable longer than necessary can conflict with data policies or applicable laws. Classify data, minimize collected fields, mask at appropriate stages, restrict read access, and set retention per log type. Irreversible lock policies in certain modes must be evaluated before adoption, especially with sensitive data.

## 8. Time Synchronization and Completeness Reconciliation

### 8.1. Clocks and Timestamps

In multi-system investigations, timelines across applications, IdPs, databases, networks, and cloud control planes may diverge. Monitor time synchronization, record clock resets/drift, and do not assume ascending `event_time` represents true causal order.

A timestamp generated by a compromised machine does not prove absolute time. For high-assurance requirements, independent checkpoints with trusted timestamps and multi-source correlation may be required.

### 8.2. Heartbeats and Outage Checks

A heartbeat from a source shows the signaling path is alive; it does not confirm every security event was generated. To verify completeness:

- Compare generated versus received event/sequence counts.
- Look for gaps, duplicates, delayed batches, and dropped counts.
- Reconcile with independent sources such as API gateways, IdP audits, or database audits.
- Distinguish legitimately quiet sources from sources that stopped logging.
- Set a late-arrival wait window before concluding FAIL.
- Check the logging system's own logs to detect tampering or disabled monitoring.

No universal mechanism proves full event completeness once a source is completely compromised. Reports must state that assumption and limitation explicitly.

## 9. Baseline Controls and Assurance Evidence

| ID | Control | Evaluation Condition | Evidence / Verification Check |
|---|---|---|---|
| **LI-01** | Source inventory | Every mandatory log source has ID, owner, environment, and classification | Match service inventory against active sources |
| **LI-02** | Event recording | Critical events have required schema and fields; logging changes audited | Emit test events, check configs and logs |
| **LI-03** | Source authentication | Producers and collectors authenticate; unauthorized sources blocked | TLS/mTLS/identity config and deny tests |
| **LI-04** | Durable transport | Buffering, acks, retries, and monitoring aligned with failure model | Disconnect/collector crash tests, count reconciliation |
| **LI-05** | Loss/duplicate detection | Sequences, event IDs, or counters; detect gaps, replays, duplicates | Simulate batch loss, replay, and check alerts |
| **LI-06** | Cryptographic integrity | Logs/segments have hash/MAC/signature and trust anchor | Verify intact sample and byte-modified sample |
| **LI-07** | Checkpoints | Commitment anchors stored independently with missing-checkpoint alerts | Checkpoint list, tail-truncation test |
| **LI-08** | Immutable storage | Evidence store restricts edits/deletions for retention period | Effective policy, delete/overwrite deny tests |
| **LI-09** | Separation of duties | Source operators cannot alter logs, keys, or checkpoints | Effective IAM/RBAC permissions and deny tests |
| **LI-10** | Time | `event`/`receive`/`ingest` times recorded and clock drift monitored | Sync config, telemetry, timeline test |
| **LI-11** | Tamper detection | Changes to logging config, retention, keys, and collectors trigger alerts | Change audit, alerts, and tamper test |
| **LI-12** | Retention and privacy | Retained for required period, sensitive data controlled | Policy, masking samples, retention audit |
| **LI-13** | Chain of custody | Exporting, transferring, and verifying logs maintain custody history | Export manifest, digests, access audit |
| **LI-14** | Restore and continuity | Restored evidence packages verify within committed scope | Restore drill, checksum/signature results |
| **LI-15** | Continuous assurance | Findings have owners, deadlines, fixes, and retests | Dashboard with denominators, tickets, and retest results |

A critical control generally requires **configuration evidence** plus **effectiveness testing**. For instance, LI-08 cannot rely solely on a screenshot saying “retention enabled”: verify exact objects/versions, effective deletion permissions, enforcement time, policy-change alerts, and deny test results with appropriate identities.

## 10. Practical Verification on Log Packages

### 10.1. Reference Evidence Package

~~~text
evidence/
  2026-11-28T07/
    events.ndjson
    manifest.json
    manifest.sig
    signer-chain.pem
    verify-result.json
~~~

Contents:

- **events.ndjson:** events belonging to a segment following the schema.
- **manifest.json:** `source_id`, time range, sequence range, record count, file digest.
- **manifest.sig:** signature over the canonical representation of the manifest.
- **signer-chain.pem:** public key/certificate details and trust chain, if using PKI.
- **verify-result.json:** independent verification output.

~~~json
{
  "manifest_version": "1",
  "source_id": "payments-api/prod",
  "segment_id": "2026-11-28T07",
  "from_sequence": 150001,
  "to_sequence": 150487,
  "event_count": 487,
  "payload_encoding": "UTF-8 NDJSON",
  "digest_algorithm": "SHA-256",
  "payload_digest": "EXAMPLE_HEX_DIGEST",
  "signer_key_id": "signer-prod-v4",
  "signature_algorithm": "EXAMPLE_APPROVED_ALGORITHM",
  "checkpoint_ref": "checkpoints/2026-11-28T07.json"
}
~~~

Placeholder digest and algorithm values do not represent valid signatures. Production manifests must use approved values and algorithms.

### 10.2. Verification Sequence

1. **Determine scope:** source, segment ID, period, timeframe, schema, and collector identity.
2. **Verify manifest signature:** verify key, trust chain, algorithm, signed payload, and key rotation/revocation policy.
3. **Compute log file digest:** compare exact bytes against the digest inside the authenticated manifest.
4. **Verify record count/sequence:** verify range, duplicates/gaps, and late-arrival handling.
5. **Reconcile independent checkpoint:** commitment anchor received on schedule; alert if checkpoint is missing.
6. **Reconcile independent source data:** check for potential event loss before segment creation.
7. **Store results:** tool/version, assessor, timestamp, PASS/FAIL/INCONCLUSIVE result, and all limitations.

Illustrative local hash command:

~~~bash
sha256sum events.ndjson
~~~

This command only hashes the current file. Do not treat it as integrity evidence without an authenticated manifest or checkpoint proof.

### 10.3. Negative Test: Single-Byte Modification

On a **copy in a test environment**:

1. Modify one byte of `events.ndjson`, keeping manifest/signature unchanged.
2. Re-run the verifier.
3. Expect integrity verification to **FAIL**, identifying the segment and mismatch.
4. Confirm an alert is routed to assurance operations and a finding is created.

If modifying both events and an unsigned manifest still PASSES, the design lacks an independent trust anchor.

### 10.4. Negative Test: Segment Deletion or Tail Truncation

- Remove a committed segment or simulate loss of the final period's checkpoint.
- Verify missing sequence/missing checkpoint alerts fire after the allowed latency window.
- If all remaining files have valid hashes yet the system fails to detect the missing segment, **the completeness control fails**.

### 10.5. Access Permission Test

Using an approved operator/collector identity on test resources:

- Attempt to delete/overwrite an object under retention lock.
- Attempt unauthorized edits to policies or checkpoints.
- Verify denial, audit logging, timestamp, and context.
- Review effective permissions of privileged roles, not only the test identity.

A PASS result must accurately state the tested role and actions, avoiding claims that all principals are restricted when that scope was not tested.

## 11. Verifying Log Integrity in Cloud and Kubernetes

### 11.1. Cloud Audit Logs

In cloud environments, log sources and storage destinations may be managed by different services with distinct protections and responsibilities.

**AWS:** CloudTrail can be used for portions of management and audit activity. When **CloudTrail log file integrity validation** is enabled and configured properly, the system provides digest files to help verify whether delivered log files were altered or deleted per the feature's model. Assurance must still verify the trail covers the right accounts, regions, required events, and delivery paths. A valid digest does not mean applications emitted enough audit events or all data events are enabled.

**Microsoft Azure:** verify Azure Activity Log, diagnostic settings, export destinations, and covered subscriptions/resources. If using Azure Blob immutable storage for evidence, verify time-based retention/legal hold policies on the right resources, check permissions to modify diagnostic settings, and confirm export actually operates.

**Google Cloud:** assess Cloud Audit Logs, log sink/log bucket or Cloud Storage destination configs, required event types, filters/exclusions, and permissions to alter sinks. If using destination retention locks, verify lock timing and scope, as well as modification/deletion abilities of organization-level identities.

In every case, distinguish:
- **Provider-generated logs** versus application-generated logs.
- **Collection enabled** versus **delivered to the evidence store**.
- **Retention policy present** versus **cannot be altered/deleted under the threat model**.
- **Valid hash/signature** versus **event completeness**.

### 11.2. Containers and Kubernetes

Applications typically log to stdout/stderr, collected by node agents or platform logging services. Specific risks include: containers deleted before flushing buffers, rapid log rotation, node loss, host log file permissions, agent crashes, and multi-container pods.

An assessment in an authorized test namespace can perform:

1. Generate an event with a unique `request_id` and record the timestamp at the source.
2. Verify the agent captures the event, the collector receives it, and the evidence store commits the segment.
3. Match `source_id`, pod/container identity, epoch, `request_id`, and batch hash/checkpoint.
4. Simulate network disconnect or pod restart to test buffering, retries, duplicates, and detection.
5. Inspect permissions capable of disabling log agents, altering collector configs, or deleting stored logs.
6. Verify the event is queryable in SIEM and the separate evidence copy, documenting differences from parsing/masking.

For **Kubernetes audit** or control-plane logs, understand the API server audit policy, destinations, retention, and configured limits. Application pod logs cannot substitute for control-plane auditing.

### 11.3. Testing Logging Configuration Changes

A system may log properly today yet become disabled after a deployment. Monitor:
- Changes to logging levels, audit event types, sinks/filters/exclusions.
- Edits to pipeline, parser, agent, or destination configs.
- IAM/RBAC changes on the log store, checkpoint store, and signing keys.
- Changes to retention, lifecycle, legal holds, or immutability policies.
- Disabling alerts or changing monitoring thresholds.

Maintain change records (actor, timestamp, old/new policy, approvals if required) and generate alerts on out-of-process changes. Even an approved change requires checking its impact on evidence quality.

## 12. Chain of Custody: Managing Evidence During Investigations

**Chain of custody** is the history of collecting, copying, transferring, analyzing, transforming, accessing, or storing evidence. It does not replace cryptographic verification, but explains trustworthiness and accountability for each action.

### 12.1. Evidence Handling Sequence

1. **Identification:** record incident ID, source, timeframe, segment ID, paths, and relevant data.
2. **Collection:** use authorized tools and identities; preserve raw data untouched and record collection timestamp.
3. **Compute/verify hashes and signatures:** verify raw data, manifest, signer policy, and checkpoints per procedure.
4. **Preservation:** move originals or forensic copies into protected, access-controlled storage under retention.
5. **Work on copies:** when filtering, masking, normalizing, or exporting, preserve linkage to originals and transformation metadata.
6. **Record handoffs:** who transferred to whom, when, why, which data, and before/after digests.
7. **Independent verification:** re-run verification before using results for audit or investigative conclusions.

Example record:

~~~yaml
evidence_id: "INC-2026-118/log-segment-07"
incident_id: "INC-2026-118"
source_id: "payments-api/prod"
collected_at: "2026-11-28T08:42:00Z"
collector_identity: "incident-response-service"
original_reference: "evidence-store/segment-07"
byte_count: 148320
digest_algorithm: "SHA-256"
digest_value: "EXAMPLE_DIGEST"
custody:
  - action: "copy-for-analysis"
    actor: "ir-analyst-01"
    timestamp: "2026-11-28T08:47:00Z"
    destination: "forensic-workspace/copy-07"
verify_result: "PASS_WITH_SCOPE"
limitations:
  - "Hash only compares the copy against the trusted digest at collection time"
~~~

These values are hypothetical. Where special legal requirements apply, procedures may require witnesses, signed attestations, sealing, or organization-mandated preservation methods.

### 12.2. Limitations That Must Be Stated Clearly

- A matching hash proves **the checked copy matches the reference anchor**, not that the source was always honest.
- An export system's signature only attests to data at export time, not the prior collection path.
- SIEM copies and originals may differ byte-for-byte due to normalization or masking; retain transformation descriptions.
- If the source system was compromised, corroborate information using independent sources.
- Do not embed credentials, tokens, or unnecessary secrets into analysis reports and create new exposure risks.

## 13. Case Study: 12 Minutes of Missing Permission Change Logs

An organization runs a payment service that emits application audit logs alongside identity provider and database audits. Security requirements mandate that all production permission changes be recorded and queryable for 180 days.

**Finding:** after a suspected privilege-escalation incident, investigators discover the central store is missing application logs from **09:12 to 09:24 UTC**. Files before and after this window have valid SHA-256 digests matching their manifests.

Concluding “logs are completely intact” would be wrong because **integrity of existing files** must be separated from **completeness of the event stream**.

### 13.1. Layered Analysis

**At the source:** inspect application version, deployments, logging config, event counters, sequences, health, and permission-change events from IdP/DB. Determine whether logs were never created or created but failed to transfer.

**At agent and broker:** check restarts, local buffers, disk usage, queue lag, retries, `dropped_events`, dead-letter queues, and acknowledgements.

**At the store:** reconcile segment lists against manifests/checkpoints, object edit/delete audits, retention, and privileged access.

**At the timeline:** compare `event_time`, `receive_time`, and `ingest_time`, check clock drift, and avoid mistaking late arrivals for lost events.

Assume evidence shows the collector restarted at 09:12, the node buffer filled up, sequences 31001–31126 are missing, and the 09:15 checkpoint is absent. A missing-checkpoint alert had fired but remained unaddressed.

### 13.2. Control Evaluation

| Control | Illustrative Result | Reason |
|---|---|---|
| LI-06 — Per-file integrity | **PASS for tested files** | Hashes/signatures of remaining files are valid |
| LI-05 — Loss/duplicate detection | **PASS within test scope** | Gap and missing checkpoint were detected |
| LI-04 — Durable log transport | **FAIL** | Full buffer caused loss prior to storage |
| LI-07 — Checkpoints | **FAIL or INCONCLUSIVE depending on assertion** | Checkpoint missing; evaluate alerting and commitment interval |
| LI-15 — Finding handling | **FAIL if SLA breached** | Alert fired but was not handled within SLA |
| Permission change timeline | **INCONCLUSIVE for missing window** | Insufficient application evidence; reconcile with IdP/DB |

Depending on the audit question, a control may PASS in a narrow scope while the overall objective remains unmet. Reports should state this limitation plainly.

### 13.3. Remediation and Retest

1. Log a finding with source, event class, time window, gap, impact, owner, and deadline.
2. Adjust buffers/queues, retries, durable writes, and resource limits per the approved failure model.
3. Configure alerts for dropped events, missing checkpoints, and ingest lag with assigned recipients and escalations.
4. Test disconnects and collector restarts in a test environment, confirming events arrive completely or losses are detected per criteria.
5. Re-run segment verification, checkpoint checks, count/sequence reconciliation, and alert response drills.
6. Close the finding after **retest evidence**, while documenting residual risk if all forms of log loss cannot be prevented.

If an architecture cannot guarantee zero loss under every failure mode, assurance must scope conclusions to the failure model and provide corresponding detection and remediation.

## 14. Continuous Assurance and Drift Monitoring

A pipeline assessed as compliant at the start of a quarter may fail after permission changes, collector upgrades, filter edits, or retention policy updates. Integrity checks must therefore run **continuously** across changes and risk cycles.

~~~mermaid
flowchart LR
    R["Risks and requirements"] --> D["Control design"]
    D --> I["Pipeline + policy implementation"]
    I --> V["Evidence verification"]
    V --> P{"Meets criteria?"}
    P -- "Yes" --> M["Monitor drift and checkpoints"]
    P -- "No" --> F["Finding + owner + deadline"]
    M --> T["Change / alert / audit"]
    T --> V
    F --> X["Remediation and retest"]
    X --> V
~~~

### 14.1. Lifecycle Checkpoints

| Stage | Assurance Activity | Evidence Retained |
|---|---|---|
| System design | Threat model, source classification, retention requirements, identity | Approved documentation, control mapping |
| Code change | Verify required events, schema, avoid secrets/log injection | Test results, code review, event samples |
| Config change | Policy-as-code for collector, sink, storage, IAM | Pull request, diff, approval, policy validation |
| Operations | Heartbeats, sequences, checkpoints, drop metrics, permission audits | Metrics, alarms, and snapshots |
| Periodic audit | Verify sample segments, signatures, retention, and restores | Independent report, scope, tool version |
| Post-incident | Chain of custody, determine missing windows, independent sources | Incident report, forensic exports, retest |

### 14.2. KPIs Requiring Clear Denominators and Limits

| KPI | Calculation / Observation | Limitation |
|---|---|---|
| **Source coverage** | Mandatory sources with owner and telemetry / total discovered mandatory sources | Incomplete inventory inflates rates |
| **Integrity verification coverage** | Segments passing verification / total expected segments in scope | Do not count only surviving files |
| **Missing checkpoint rate** | Missing/late checkpoints / expected checkpoints | Must account for late-arrival window |
| **Delivery gap rate** | Unreconciled periods or sequences / total measured periods | Cannot measure accurately without source counters |
| **Detection latency** | From deviation to actionable alert | Distinguish event/ingest/alert timestamps |
| **Immutable coverage** | Evidence logs retaining proper retention / total logs needing protection | Check effective policy and high-privilege roles |
| **Privileged access review** | Privileged principals reviewed / all privileged principals | Include groups, roles, and org-level access |
| **Time to remediate** | From discovery to passing retest | Ticket marked Done is insufficient |
| **Overdue exceptions** | Expired unresolved exceptions / total expired exceptions | Require clear owners and deadlines |

For example, a 100% “checksum verified” KPI may only mean **remaining files** match while deleted logs went unnoticed. For KPIs to reflect true assurance, denominators must derive from inventories, sequences, and checkpoints outside the store under review.

### 14.3. Controlled Exceptions

Some legacy systems lack near-source signing or retention locks. Exceptions must document:

- Which control is unmet and which resources are affected.
- Technical justification, risk, owner, and expiration date.
- Compensating controls such as independent source audits, reduced privileges, immutable backups, and enhanced reconciliation.
- Approver, revocation conditions, and retest schedule.

An approved exception is **conditionally accepted risk**, not a technical PASS. Conclusions must reflect that status accurately.

## 15. Sample Assurance Assessment Record

~~~yaml
assessment_id: "LI-ASSESS-2026-11-028"
control_id: "LI-06"
control_name: "Cryptographic integrity of log segments"
assessed_at: "2026-11-28T10:00:00Z"
scope:
  environment: "production"
  source_id: "payments-api/prod"
  segment_range: "2026-11-28T07:00Z/2026-11-28T08:00Z"
  expected_segments: 12
baseline_version: "log-integrity-baseline-v2"
method:
  - "Verify manifest signature using trusted public key"
  - "Compare SHA-256 digests of segments"
  - "Check independent checkpoints and sequence coverage"
evidence:
  - type: "export"
    reference: "evidence/LI-06/segments-manifest.json"
  - type: "signature-verification"
    reference: "evidence/LI-06/verify-signature.json"
  - type: "sequence-check"
    reference: "evidence/LI-06/sequence-report.json"
result: "PASS_WITH_SCOPE"
limitations:
  - "Evaluates only payments-api/prod within the stated period"
  - "Does not prove honesty of the source at log generation time"
assessor: "security-assurance-team"
~~~

All values are hypothetical. **PASS_WITH_SCOPE** is an illustrative label; a real system needs consistent definitions of PASS, FAIL, NOT_APPLICABLE, INCONCLUSIVE, and exception statuses. Finding records should contain finding ID, source, control, evidence, risk level, owner, deadline, remediation, and **retest** evidence. Never close a finding solely because a ticket status changed.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “HTTPS is used, so logs cannot be altered.” | TLS protects only transit; endpoints, collectors, or stores can still be compromised. |
| “Matching checksums prove logs are complete.” | Hashes check the present set; sequences/checkpoints help detect missing items. |
| “A checksum next to the log prevents tampering.” | Anyone with write access to both can recompute the checksum. |
| “Signed logs mean events are definitely true.” | Signatures bind to the signer; the source could have been compromised beforehand. |
| “Encryption at rest equals WORM.” | Encryption and edit/delete permissions are separate concerns. |
| “Retention is enabled, so all logs are protected.” | Must verify exact objects, policy enforcement time, high privileges, and collection paths. |
| “Increasing timestamps mean accurate order.” | Clock drift and distributed systems can reorder timestamps. |
| “SIEM receives events, so no data is lost.” | Must monitor buffers, drops, gaps, heartbeats, and checkpoints. |
| “Normalized logs must match the raw hash.” | Byte representations may legitimately change; define which object is signed. |
| “Restoring from backup means intact.” | Must verify hashes/signatures/checkpoints against trusted anchors. |
| “Finding closed because config was fixed.” | Must retest actual runtime state and retain evidence. |

## 17. Self-Check Questions

**Question 1.** `audit.log` and `checksum.sha256` sit in the same directory, editable by the same admin. Do matching hashes prove nobody altered the log?

**Hint:** No. The admin can replace both the file and the checksum. A signed manifest or independently protected hash anchor is required.

**Question 2.** A log batch has a valid digital signature, but the application was compromised prior to signing. Can we confirm the events reflect reality?

**Hint:** No. The signature binds to the signing key/system in the trust model, not honest generation. Independent audit sources are needed.

**Question 3.** Why does a hash chain need periodic independent checkpoints?

**Hint:** If the same party can modify logs and hashes, an attacker can recompute the chain or truncate the tail. Independent checkpoints and heartbeats help detect historical tampering or missing anchors.

**Question 4.** A WORM store holds all received files intact, but the collector dropped 200 events beforehand. Which control failed?

**Hint:** Retention may PASS for stored files, while delivery/completeness fails. Look for drop counters, sequence gaps, and reconciliation sources.

**Question 5.** Why is `event_id` important under at-least-once delivery?

**Hint:** Retries can deliver duplicate events. Event IDs support detection/deduplication and prevent mistaking one logical event for multiple real actions.

**Question 6.** A system places logs containing personal data under a 10-year retention lock. What additional factors must be checked?

**Hint:** Applicable laws and data policies, collection purpose, field minimization, read permissions, sensitive data handling, lawful expiration/deletion, and consequences of hard-to-reverse locks.

## 18. Log Integrity Assurance Implementation Checklist

- [ ] Maintain a complete inventory of log sources, owners, classifications, and required event groups.
- [ ] Enforce event schemas, IDs, sources, timestamps, correlation IDs, and log injection defenses.
- [ ] Authenticate producers/agents/collectors, secure transport, and apply least privilege.
- [ ] Implement buffers, acknowledgements, retries, and loss metrics with alerts routed to owners.
- [ ] Use sequences/event IDs, controlling duplicates, replays, gaps, and missing heartbeats.
- [ ] Apply hashes/HMAC/signatures over clearly defined objects, with canonicalization and key management.
- [ ] Maintain independent checkpoints detecting tail truncation and missing periods.
- [ ] Use immutable evidence storage/retention aligned with data policies.
- [ ] Separate duties among application operators, collectors, auditors, storage admins, and key admins.
- [ ] Synchronize time, record event/receive/ingest times, and monitor clock drift.
- [ ] Run negative tests for byte modification, segment deletion, missing checkpoints, and unauthorized deletion.
- [ ] Reconcile against independent sources to catch unrecorded or untransmitted events.
- [ ] Maintain chain of custody, export records, and post-restore verifiability.
- [ ] Track finding owners, remediation deadlines, time-bound exceptions, and retest evidence.
- [ ] Reports state exact scope, coverage, trust assumptions, and conclusion limitations.

## Conclusion

Log integrity is the ability to detect or prevent unauthorized changes to log data within a defined trust model. For logs to be trustworthy for monitoring, investigation, and auditing, **completeness, source authenticity, timing, ordering, access control, and chain of custody** must also be protected. Hashes, signatures, checkpoints, immutable storage, separation of duties, and independent reconciliation address different links in the chain and do not replace one another.

In the **SECURITY_SECURITY_ASSURANCE** program, concluding “logs are trustworthy” is meaningful only when tied to **specific sources, event types, timeframes, controls, checks, evidence, and clear limitations**. Only when verification becomes continuous operations and every finding is remediated and retested can an organization rely on logs as trustworthy evidence for security decisions.
