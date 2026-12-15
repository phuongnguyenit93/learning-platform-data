# Audit integrity

## 1. Audit integrity protects IAM evidence

**Audit integrity** is the ability to protect and verify that audit data has not been unauthorizedly altered within a defined scope. In IAM, history of logins, permission grants, privilege usage, and access revocations can be primary evidence when explaining an incident.

For example, a compromised admin account created credentials for a privileged application. If that same account can edit the event to look like someone else's action or delete all related history, the organization may fail to identify remaining access paths.

A trustworthy audit system must make altering evidence difficult and provide ways to detect unauthorized modifications. It must also indicate observation limits: validly signed data does not prove every real-world activity was recorded.

Audit integrity is more than a file checksum. It involves event-producing sources, transport, collectors, storage, administrative permissions, cryptographic keys, verification tools, and data usage processes.

## 2. Distinguishing properties often lumped together

| Property | Question to answer | What is not guaranteed by that property alone |
|---|---|---|
| Content integrity | Was the event altered after the protection milestone? | Did the original event accurately reflect reality? |
| Source authentication | Can the event be bound to an accepted source? | Was that source compromised or misreporting? |
| Completeness | Are events missing within the expected scope? | Were all activity types requiring logging configured properly? |
| Continuity and order | Are there gaps, duplicates, or reordering in the stream? | Is ingestion order the system-wide business order? |
| Availability | Can evidence be retrieved and read when needed? | Is the data accurate or unaltered? |
| Confidentiality | Can unauthorized parties read the logs? | Are authorized readers permitted to edit or delete? |

An encrypted file can still be swapped with another file. An event signed by a valid source may have been wrong from the moment the emitter created it. An append-only store can preserve every event it received yet remain unaware of events dropped before sending.

Verification conclusions must therefore be specific, such as "the files in this manifest match verified digests", rather than "all IAM activities were recorded accurately and completely".

## 3. Identifying who could falsify evidence and where

A simple threat model:

| Touchpoint | What could happen | Controls to consider |
|---|---|---|
| Event-producing app | Suppress events, attach wrong actor, hide actions | Log at execution boundary, reconcile sources, and protect deployment paths |
| Transport | Spoof source, alter, replay, or drop events | Connection authentication, payload protection, event IDs, and delivery mechanisms |
| Collector | Alter tenant, drop events, or mis-normalize | Scoped ingest permissions, preserve provenance, monitor transformations |
| Storage | Overwrite, delete a segment, or swap entire batch | Restrict permissions, immutable storage, and separated verification evidence |
| Signing keys | Sign fake data or fake manifests | Key management, restrict signers, and monitor usage |
| Verification tools | Trust wrong key or falsely report `PASS` | Managed trust store, verifier testing, and configuration protection |
| Audit viewers or exporters | Select incomplete scope or edit export | Log query scope, protect copies, and keep handover trails |

An attacker does not necessarily possess all capabilities above. Design must identify which permissions are genuinely separated and which administrative rights can still affect multiple layers simultaneously.

If an application administrator can also alter logs, signing keys, verification anchors, and backups, adding signatures does not create a strong protective boundary against that account itself.

## 4. Architecture with clear trust boundaries

```mermaid
flowchart LR
    A[IAM source controlling operations] --> B[Durable write and event emission]
    B --> C[Collector verifying source and scope]
    C --> D[Protected audit store]
    D --> E[Verifier and reconciliation]
    D --> F[Search and investigation]
    C --> G[Protected manifest or checkpoint]
    G --> E
    H[Source inventory and pipeline monitoring] --> E
```

Each arrow needs a contract: who may send, what data is accepted, when durable persistence is confirmed, and what happens on error. TLS connections protect transit, yet do not stop a legitimate collector from altering content after receipt.

At ingress, bind producer identity to permitted tenants and event types. A `producerId` or `tenantId` field inside the payload does not by itself prove the source is authorized to assert that information.

Separate event emission, investigative reading, retention administration, and key management per operational model. Application accounts usually need append, not history overwrite. Modifying pipeline config, trust stores, or storage policies are also actions requiring auditing.

Search stores can be convenient projections rather than primary evidence copies. When indexes are rebuilt or parsers upgraded, one must still trace back to protected data and describe transformations.

## 5. Reducing gaps before events are protected

Signatures cannot recover events that were never created. Thus, the starting point of audit integrity is the recording contract at the source.

For an IAM change in a database, writing the event or outbox in the same transaction reduces the risk of a change committing while the event is lost due to an immediate process crash. This mechanism only has meaning when both the change and event emission record genuinely share the atomic scope.

Denials or transaction rollbacks need appropriate logging paths. If an error event sits inside a rolled-back transaction, the trail of the failure itself can disappear.

Shipping paths must handle retries without creating false evidence of multiple operations. Event IDs should remain stable for the same event on resends, bound to verified source namespaces, and not arbitrarily chosen by callers to mask other events.

Sequences can help detect missing segments, provided scope is clearly defined:

```text
stream = producer + defined tenant/scope + epoch
sequence = order within that stream
eventId = identifier of a specific event
```

In distributed systems, do not assume all sources share a global sequence. Restarts, leader switches, or new epochs need trails so verifiers do not mistake legitimate resets for deleting the start of history.

Source inventories, heartbeats, and state reconciliation help detect a stream vanishing completely. Checking only that sequences of surviving files are contiguous will miss a source that stopped sending without leaving a single file.

## 6. Hashes, MACs, signatures, and encryption solve different problems

| Mechanism | Primary value | Limitations |
|---|---|---|
| Content hash | Detect data differing from known digest | If attacker can modify both content and digest, they can replace both |
| MAC or HMAC | Check content using a shared secret key | Any party holding verification key can also forge MACs |
| Digital signature | Bind content to signing key, verifiable with public key | Must trust public key source and protect private key |
| Encryption | Restrict who can read content | Does not by itself prove complete history or honest emitters |
| Immutable storage | Restrict overwrite or deletion under configured conditions | Does not verify pre-write content or detect dropped events at source |

A digest sitting next to a file is not independent proof if the same credential can edit both. Similarly, never take a public key supplied by an unverified log bundle itself and treat its signature as trustworthy.

RFC 5848 describes a signing mechanism for syslog supporting source authentication, message integrity, replay protection, ordering, and missing-message detection within protocol scope. This illustrates designing multiple properties together rather than merely adding a hash field. [RFC 5848: Signed Syslog Messages](https://www.rfc-editor.org/info/rfc5848/).

When implementing, prefer mechanisms and libraries evaluated for the appropriate protocol. Formulas in this article only explain concepts, not a complete cryptographic protocol to self-implement for production.

## 7. Hash chains and independent anchors

A hash chain can bind each record to the previous record. Conceptually:

```text
B_i = event bytes per fixed serialization contract

h_i = H(encode(
    domainSeparator,
    streamId,
    sequence_i,
    h_previous,
    B_i
))
```

`encode` must be unambiguous regarding type and length of every component. Do not concatenate strings arbitrarily and assume every tuple has a distinct representation. Fix version, algorithm, encoding, and stream scope.

If an event in the middle is altered, subsequent links no longer match the protected endpoint. However, two important limitations exist:

1. If an attacker can alter the entire chain and final digest without a trusted reference point, they can recompute a new chain.
2. If the tail is deleted leaving only a valid prefix, checking remaining links is insufficient to detect the missing tail.

To reduce those gaps, a **protected checkpoint or anchor** is needed containing stream ID, finalized sequence, and corresponding digest. The anchor can be signed and stored in a separated administrative domain or appropriate protective mechanism. Independence must be evaluated by actual permissions, not merely residing in another folder.

Intervals between anchors still have observation limits. If an unanchored tail disappears, receipts, inventories, source sequences, or other reconciliations may be needed to detect data loss. Do not claim a periodic-checkpoint chain perfectly protects all latest events.

Batch signing or Merkle trees also require manifests, batch IDs, and trusted anchors. An inclusion proof can show an event belongs to a committed set; it does not prove the source included every event that ought to be in that set.

## 8. Fixing protected bytes and key management

JSON can vary field order or whitespace while carrying the same meaning to a parser. If signing raw bytes, parsing and re-serializing before verification can break signature matches. If signing a canonical form, specific canonicalization rules must be consistent between signer and verifier.

A contract must answer:

- Which content is signed or hashed, and which fields lie outside the protection scope?
- Is data redacted before or after signing?
- How are format, encoding, canonicalization, and version identified?
- Do batches bind source, tenant, sequence range, and previous batch link?
- From which source do verifiers fetch trusted keys and handle key rotations?

Secrets should be stripped right during event creation per approved schema, before protecting evidence. Do not store raw passwords or tokens merely to keep an "intact original". Audit integrity does not require collecting unnecessary secrets.

Collectors can add ingestion metadata, yet must not silently alter signed content while keeping the old verification status. Keep the producer-protected part and a separate ingest envelope, or create a derived record clearly linked to the original.

Signing keys need owners, usage scopes, protection mechanisms, rotation, and compromise procedures. Retain sufficient info to verify history; do not default to deleting old verification keys when rotating active keys.

A valid signature from a compromised key has limited evidentiary value. Identify the suspected time window, provenance, and related anchors. A source self-declaring a timestamp does not prove an event was signed before the key was compromised.

## 9. Immutable storage and verification must operate together

WORM-style storage can restrict modifying or deleting objects for a configured duration. Azure Blob immutable storage is an example supporting policies protecting data from overwrite and deletion per policy scope, state, and duration. Do not assume all blobs in an account are already immutable simply because the service offers that feature. [Microsoft Learn: Immutable storage overview](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview).

Check permissions to change policies, policy locking capability, object versioning, replicas, and related administrative paths. Copies within the same privilege domain may not protect against an account holding permissions across all of them.

Encryption keys also affect evidence availability. An object that cannot be deleted yet can no longer be decrypted is unusable for investigation. Key management and recovery policies must align with the duration audits must remain readable.

AWS CloudTrail uses signed digests to support checking log files after delivery. Documentation clearly distinguishes: enabling digest generation does not mean files have been verified; the validation step must be run. This is the difference between having an evidence mechanism and actually using it. [AWS CloudTrail: Validating log file integrity](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html).

Do not treat a configuration flag like `integrityEnabled=true` as a `PASS` result. Systems must know the latest verification run, verified scope, missing evidence, and any unhandled errors.

## 10. Verification workflow and reporting results

A general verification workflow might include:

```text
1. Identify source, stream, epoch, and range to verify.
2. Fetch manifests/checkpoints and keys from configured trusted sources.
3. Verify signatures, source identifiers, and links between manifests.
4. Cross-reference listed files or events against actual available data.
5. Check digests, sequences, duplicate events, and missing gaps.
6. Reconcile source inventory alongside relevant operational data.
7. Emit results with clear scope, timestamp, and limitations.
```

If keys are missing, checkpoints are missing, or format versions are unsupported, the result may be **unverifiable**, distinct from proving data was tampered with. A bad signature, a missing file, and a delayed digest delivery pipeline are also states requiring separate classification.

Illustrative report example:

```yaml
verificationRunId: verification-2027-14
streamId: iam-source-minh-an-epoch-8
requestedSequenceRange:
  first: 12000
  last: 12099
status: INCOMPLETE
findings:
  - type: MISSING_EVENT
    sequence: 12043
checkpointReference: checkpoint-619
conclusion: Unable to confirm the entire requested range is complete and intact
```

Field names are application examples, not schemas of the mentioned products. Reports must not turn into `PASS` merely because the remaining data is readable.

Verifiers should record tool version, trust configuration, and verification time. Do not pick an older checkpoint just to make alerts about a missing tail disappear; if changing scope, explicitly state it is a different scope.

For verification results on exported logs, preserve mapping to originals and related manifests. A CSV with changed timezones, trimmed fields, or reordered rows may still aid reading, yet does not carry the same byte-level proof as the signed original.

## 11. Data corrections, retention, and handling suspected tampering

If an emitted event contains wrong business details, do not silently overwrite and recompute hashes as if no error occurred. Emit a corrective event referencing the original event, stating verification source and rationale; handle the original per defined data policies.

Legitimate transformation workflows must be separated from unauthorized tampering. Re-indexing, re-encrypting data, or converting formats require manifests and corresponding verification methods. A legitimate operation can also destroy evidence if required bytes, keys, or metadata are not preserved.

Deletion after retention expiration can be an authorized operation. Completeness must be evaluated within the scope still under retention contracts, without requiring indefinite retention of all data. Record policies, versions, and deletion operations properly to distinguish them from unplanned data loss.

When discovering a mismatch or gap:

1. Preserve existing data and evidence within authorized scope.
2. Verify tool errors, keys, formats, and delivery latency before concluding.
3. Reconcile sources, copies, manifests, and related administrative changes.
4. Determine impact on investigations or alerts that used that data.
5. Handle suspected permissions, keys, or components per incident procedures.

Do not edit logs to make validation `PASS` or fabricate historical events to fill a gap. If evidence cannot be recovered, keep the missing-data conclusion along with limits on subsequent inferences.

## 12. Practical scenarios to verify

| Scenario | What must be proven |
|---|---|
| Alter actor or tenant in a protected event | Verifier detects content mismatch against evidence |
| Delete event in middle of stream | Capable of detecting gap per sequence/manifest contract |
| Delete tail or entire stream | Independent anchors and inventories identify unobservable range |
| Recompute hashes after editing whole file | Unable to also swap trusted reference points using the same compromised privilege |
| Replay valid event | Not treated as new activity or distorting reports |
| Swap public key inside log bundle | Verifier does not trust keys outside trust configuration |
| Rotate signing keys or re-encrypt storage | Still verifies and reads history per policy |
| Parser reorders JSON or trims fields | Distinguishes protected original from derived copy |
| Collector or pipeline loses connection | Indicators exist for latency, backlog, and unconfirmed durable data |
| App account tries to edit or delete history | Storage permissions and immutability block per chosen model |
| Restore or export audits for investigation | Preserves full manifests, scope, and verification metadata |

Track verification coverage, age of latest checkpoint, unreconciled sequence ranges, signature/digest errors, silent sources, and audit admin permission changes. Counting file numbers or storage volume alone does not show whether evidence is trustworthy.

Effective audit integrity combines permission boundaries, durable recording, cryptographic evidence, protected storage, and observable verification processes. What matters is stating accurately what was proven: which content remained intact, which source was authenticated, which scope is complete, and which parts still lack sufficient evidence.
