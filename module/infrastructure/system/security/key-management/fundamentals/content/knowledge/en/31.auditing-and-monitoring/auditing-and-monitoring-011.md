# Audit record integrity

Audit logs are valuable only when an organization can trust that records accurately reflect what the system recorded and were not modified without authorization afterward. **Audit record integrity** is the ability to protect and verify the integrity of individual records as well as the entire sequence of events: detecting content modification, forged record insertion, record deletion, reordering, or log tail truncation.

In cryptographic key management, audit records typically log who created, accessed, used, exported, rotated, disabled, or destroyed keys. If personnel with KMS/HSM administrative privileges can also edit or delete logs without leaving a trace, the organization will struggle to detect abuse and investigate incidents. Therefore, logs need cryptographic verification mechanisms, tamper-resistant storage, separation of duties, and evidence copies held in an independent trust domain.

No single mechanism makes an audit log "tamper-proof" in every scenario. Hash chains, digital signatures, HMACs, WORM storage, and checkpoints address different risks; they must be combined according to the threat model while understanding each mechanism's limitations.

## 1. What does Audit record integrity protect against?

Audit record integrity focuses on detecting or preventing the following actions:

- **Modification:** altering principal, key ID, action, outcome, timestamp, or metadata after an event was recorded.
- **Insertion:** inserting a forged event, such as fabricating a success record for an operation never permitted.
- **Deletion:** deleting an incriminating event or a time range from logs.
- **Reordering:** swapping event order to distort the timeline.
- **Replay/duplication:** replaying old events or writing the same event multiple times to mislead.
- **Truncation:** cutting off the tail of logs to hide the most recent operations.
- **Source substitution:** changing the log-emitting source or spoofing the identity of a workload sending events.

Integrity differs from other security properties:

| Property | Question to answer | Common controls |
|---|---|---|
| Integrity | Was the record altered, inserted, deleted, or reordered? | Digital signatures, HMAC, hash chains, immutable storage |
| Authenticity | Which source or identity did the record come from? | mTLS, workload identity, digital signatures, agent authentication |
| Confidentiality | Who is permitted to read log contents? | Encryption in transit/at rest, least-privilege read access |
| Availability | Can logs still be retrieved during investigations? | Replication, backups, retention, and recovery tests |
| Completeness | Were any events lost before reaching the log store? | Sequence numbers, gap detection, durable queues, reconciliation |

A valid signature proves the data was signed by the holder of the corresponding signing key and has not changed since signing; it does not by itself prove the event is truthful if the event source was compromised prior to signing. You must protect the event source, transport path, signing keys, and storage repository.

## 2. Threat model for audit logs

Before selecting mechanisms, identify which components an attacker might control:

| Threat actor | Risk | Controls to consider |
|---|---|---|
| Application user | Generating malicious requests or flooding event volume | Source authentication, rate limiting, logging both allow and deny |
| Compromised workload | Forging business context or bypassing application loggers | Independent auditing at KMS/HSM and policy engines |
| System operator | Editing log files, deleting events, or changing collector config | Separation of duties, least privilege, immutable archive |
| Log platform administrator | Editing/deleting centralized data | WORM/Object Lock, external checkpoints, auditing admin privileges |
| Host-compromising attacker | Editing local logs before forwarding | Forward logs early to independent domain, sign events at trusted source |
| Pipeline-compromising attacker | Intercepting, replaying, reordering, or altering events | mTLS, sequences, event IDs, hash chains, and reconciliation |
| Audit signing key custodian | Producing valid signatures for forged events | HSM, dual control, signing policies, monitoring signing operations |

If an attacker controls the event source, signing key, pipeline, and log store, they can fabricate a false history that is very hard to distinguish. Designs must separate trust domains: event producer, signing system, storage system, and the independent holder of checkpoints/evidence.

## 3. Canonicalizing records before integrity checks

A signature or MAC protects only the exact bytes fed into the algorithm. If the same event can serialize into multiple byte strings, or two distinct events serialize to the same byte string due to ambiguous field boundaries, verification becomes unreliable.

A canonical format must specify:

- Schema version and fixed field order.
- Consistent encoding, typically UTF-8.
- Rules for formatting timestamps, numbers, booleans, nulls, and Unicode values.
- Rules for handling absent fields, null fields, and default values.
- Representation of byte arrays, enums, and identifiers.
- Rules for stripping or rejecting duplicate JSON keys.
- Rules for handling extension fields and newer schema versions.

You can use a standardized canonical format or define a versioned binary serialization with explicit length prefixes. Avoid naive string concatenation like `principal + keyId + action` because field boundaries can be ambiguous—for example, `ab` + `c` and `a` + `bc` both produce `abc`.

Fields affecting security semantics must be included in the signed/MACed payload: event ID, sequence, timestamps, principal, key ID/version, action, authorization decision, outcome, source, and previous hash. If any field is left unprotected, an attacker can alter that field while the signature remains valid.

## 4. Hashes and hash chains

A hash function such as SHA-256 takes input data and produces a fixed-length digest. If an event is modified, the recomputed digest normally differs from the stored digest. However, simply storing `SHA-256(event)` next to the event in the same store does not stop an attacker with write access: they can edit the event and recompute the digest.

A **hash chain** links each record to the preceding record:

\[
H_0 = H(\text{genesis})
\]

\[
H_i = H(H_{i-1} \parallel C_i)
\]

Where:

- `H` is the chosen hash function, such as SHA-256.
- `H(i-1)` is the digest of the previous record.
- `C(i)` is the canonical representation of the current record.
- `||` denotes byte concatenation according to the specified format.

If a record in the middle is altered or deleted, the next record's digest no longer matches. If events are reordered, the previous-hash link also breaks. Each record should have a monotonically increasing sequence number within a stream/partition to detect gaps and duplicates.

Hash chains have an important limitation: someone with permission to rewrite the entire chain from the start can recompute all digests. An attacker can also truncate the tail if no independent evidence records the latest digest. Hence, hash chains must be anchored using checkpoints sent to another trust domain.

## 5. HMAC and digital signatures

Hash chains link records; HMACs or digital signatures authenticate integrity and signing origin.

| Mechanism | How it works | Advantages | Limitations |
|---|---|---|---|
| SHA-256 digest | Hashes event content | Fast, detects edits when digest is protected | Digest stored alongside events can be recomputed by attackers |
| HMAC-SHA-256 | Uses shared secret key to compute MAC | Good performance, authenticates events to secret holders | Any party holding the verification key can also forge MACs |
| Digital signature | Private key signs, public key verifies | Separates signing rights from verification rights; verifiers need no private key | Must protect private key, manage certificate/key versions, and check key state |

For critical audit logs, asymmetric digital signatures are typically advantageous because storage systems and auditors need only the public key to verify without gaining signing privileges. The private signing key can stay inside an HSM/KMS, with signing rights restricted by workload and event type.

HMAC fits when writer and verifier share the same trust domain or when the system accepts that the verifier can also produce MACs. If using HMAC, do not distribute the verification key broadly to every auditor; keep MAC creation inside a dedicated service and restrict secret access.

## 6. Digital signatures for audit records

An event signing workflow may include:

1. Construct event with schema version, event ID, sequence, and timestamp.
2. Canonicalize protected fields into a deterministic byte array.
3. Sign the byte array using the private signing key.
4. Attach signature, signing key ID, and signature algorithm to the event envelope.
5. Send event and signature to the collector over an authenticated channel.
6. Collector verifies signature using a trusted public key before accepting the event.
7. Store event, signature, key ID, and verification status per retention policy.

The Java example below illustrates signing and verifying a canonicalized byte array. Canonicalization must follow a fixed schema; never sign arbitrarily serialized JSON directly.

```java
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.Signature;

public final class AuditRecordSigner {
    public static byte[] sign(byte[] canonicalRecord, PrivateKey signingKey)
            throws Exception {
        Signature signature = Signature.getInstance("SHA256withRSA");
        signature.initSign(signingKey);
        signature.update(canonicalRecord);
        return signature.sign();
    }

    public static boolean verify(
            byte[] canonicalRecord,
            byte[] signatureBytes,
            PublicKey verificationKey) throws Exception {
        Signature signature = Signature.getInstance("SHA256withRSA");
        signature.initVerify(verificationKey);
        signature.update(canonicalRecord);
        return signature.verify(signatureBytes);
    }
}
```

In production, `signingKey` should be a key handle managed by a provider/HSM if high assurance is needed. Applications must verify the actual provider, algorithm, and key size against current policy. Never export the private key just to sign logs; pass the key object to the provider so signing executes inside the protected boundary where supported.

Verifiers must know which public key was valid at signing time. Events should carry `signingKeyId` and algorithm version; a trusted metadata store maps the ID to public keys and validity windows. Never trust a public key attached inside the event itself unless its origin is independently authenticated.

## 7. Combining signatures with hash chains

Per-record signatures protect individual record contents. Hash chains add ordering relationships across records. An event envelope might contain:

```json
{
  "streamId": "kms-audit-prod-01",
  "sequence": 4821,
  "eventId": "evt-4821",
  "eventTime": "2026-11-28T04:30:00.125Z",
  "keyId": "kms/prod/customer-data-kek",
  "principalId": "workload:customer-api",
  "action": "Decrypt",
  "outcome": "SUCCESS",
  "previousRecordDigest": "base64url(...)",
  "signingKeyId": "audit-signing-key-v4",
  "signatureAlgorithm": "SHA256withRSA",
  "signature": "base64url(...)"
}
```

In this example, `previousRecordDigest` is the digest of the preceding record envelope in a specified format, covering both the canonical content and signature of the prior record. The current signature covers `previousRecordDigest`, `streamId`, `sequence`, and event fields. Consequently, modifying or deleting a mid-chain record breaks verification of the subsequent record.

With concurrent writers, never let independent processes increment sequences and update previous hashes without synchronization. Partition streams by source or workload, use a sequencer/append service, or use transactional appends guaranteeing a single total order within each partition. Each stream needs a genesis record and defined restart behavior for writers.

## 8. Canonicalization and preventing data ambiguity

Canonicalization is essential yet frequently overlooked. For instance, these two JSON strings have identical meaning to many parsers yet different bytes:

```json
{"action":"Decrypt","keyId":"key-1"}
```

```json
{
  "keyId": "key-1",
  "action": "Decrypt"
}
```

If signing raw JSON strings directly, those two forms yield different signatures. That causes no problem if signer and verifier operate on the exact same byte sequence; issues arise whenever either side parses and re-serializes under different rules.

Options:

- Use canonical JSON per a specified standard and test interoperability.
- Use canonical CBOR or a binary format with a fixed schema.
- Use length-prefixing per field, explicit encoding, and versioned formats.
- Normalize timestamps, Unicode, numeric representations, and null handling.
- Reject duplicate key names, invalid fields, or structures disallowed by schema.

Never sign only a subset of fields while letting unsigned fields influence security decisions. If `authorizationDecision`, `keyVersion`, or `principalId` is omitted from canonicalization, an attacker can alter the event's meaning while the signature stays valid.

## 9. Checkpoints and preventing log truncation

Hash chains detect mid-stream tampering, yet cannot by themselves detect tail deletion if the verifier does not know how long the chain ought to be. **Checkpoints** solve this by periodically or batch-wise writing the latest digest, sequence, and stream ID to an independent trust domain.

Checkpoints can be:

- Sent to a storage account separate from the log-administration account.
- Written into a transparency log service or other append-only system.
- Signed with an audit private key and delivered to independent auditors or monitoring systems.
- Placed into storage with retention lock and trusted timestamps.
- Periodically reconciled across producers, collectors, and archives.

Checkpoint example:

```json
{
  "streamId": "kms-audit-prod-01",
  "lastSequence": 5000,
  "lastRecordDigest": "base64url(...)",
  "checkpointTime": "2026-11-28T04:35:00Z",
  "signingKeyId": "audit-checkpoint-key-v2",
  "signature": "base64url(...)"
}
```

If the log store later contains records only up to sequence 4990 while an independent checkpoint recorded 5000, the system has proof that at least the last 10 records were lost or truncated. Checkpoints must be generated and shipped outside any domain controllable by the same attacker as the primary log.

## 10. WORM storage and immutable retention

WORM (Write Once, Read Many) or immutable object storage prevents object modification or deletion during the locked retention period. This complements signatures and hash chains:

- Signatures verify who signed and whether contents changed.
- Hash chains verify links and record ordering.
- Checkpoints detect tail truncation.
- WORM/retention locks prevent or restrict altering/deleting stored objects during configured retention.

When configuring immutable storage, define retention periods, legal holds, object creation rights, read rights, retention administration rights, and expiration workflows. Storage account administrators must not simultaneously be able to shorten retention or delete audit evidence without independent controls.

WORM does not prove original events were truthful. If a source sends forged events before an object is locked, WORM only protects the forged record from subsequent edits. Therefore, authenticate sources, sign events, and protect pipelines prior to immutable storage.

## 11. Trusted timestamps and event ordering

Timestamps help reconstruct timelines yet do not independently protect integrity. A compromised host can skew its clock or emit events with arbitrary timestamps. Store all of:

- `eventTime`: when the source recorded the operation.
- `ingestTime`: when the collector received the event.
- `sequence`: order within a stream/partition.
- `checkpointTime`: when the chain digest was independently anchored.

Synchronize clocks using trusted time sources and monitor clock drift. For systems needing stronger time proof, a standards-compliant timestamp authority may be used. However, timestamp tokens themselves require signature and trust-chain verification.

Never order logs solely by timestamp during investigations. Clock skew, network latency, and out-of-order arrivals can make display order differ from execution order. Sequences and correlation IDs reconstruct relationships more accurately within guaranteed scopes.

## 12. Protecting audit signing keys

An audit signing key is a high-value cryptographic asset: if exposed, an attacker can forge events with valid signatures. Therefore:

- Create dedicated audit signing keys; never reuse application signing keys or data keys.
- Prefer non-exportable private keys in HSM/KMS where suitable.
- Grant signing rights only to controlled audit agents or signing services.
- Separate signing rights from verification rights; auditors need only public keys.
- Audit usage, export, rotation, and policy changes of audit signing keys separately.
- Protect public keys, certificate chains, key IDs, and validity metadata so verifiers select the right key.
- Maintain appropriate backup/recovery plans; never create plaintext copies outside protection boundaries.
- Rotate signing keys with overlap so verifiers can still validate older records.

When a signing key is compromised, determine the time window and records that might have been forged. Revoking the current signing key does not automatically invalidate old signatures; verifiers must know the key's trust status at signing time, discovery time of the compromise, and pre-incident anchored checkpoints.

## 13. Audit record verification workflow

A verifier may follow these steps:

1. Validate schema version and parse event under strict rules.
2. Verify sender identity and authenticated transport channel.
3. Reconstruct canonical bytes from designated fields.
4. Locate trusted public key by `signingKeyId` and validity window.
5. Verify digital signature or HMAC.
6. Verify `streamId`, sequence, and `previousRecordDigest` against the prior record.
7. Compare latest digest against independent checkpoints.
8. Check for duplicate event IDs, sequence gaps, delayed events, and replays.
9. Quarantine invalid records; never silently ignore errors or overwrite with newer copies.
10. Record verification results and alert when discrepancies appear.

Verification results should distinguish `VALID`, `INVALID_SIGNATURE`, `CHAIN_MISMATCH`, `SEQUENCE_GAP`, `CHECKPOINT_MISMATCH`, `UNKNOWN_SIGNING_KEY`, and `SCHEMA_ERROR`. Avoid collapsing all failures into "invalid log" because handling and severity differ.

## 14. Handling duplicate, missing, and out-of-order events

Distributed pipelines may retry on collector timeouts, causing an event to be sent multiple times. Use unique `eventId` values and idempotent ingestion so one event does not produce multiple business records. If delivery retries must be tracked, log delivery attempts separately rather than duplicating the original event.

Sequence numbers should be assigned at a source with clear ordering. Across multiple partitions, sequences apply only per partition; do not assume a global total order unless the architecture provides one. When gaps appear, request resends or flag missing ranges for investigation.

Never automatically reorder records and re-sign to "repair" a chain. Recovery must preserve original evidence, log pipeline repair actions, and establish a new checkpoint under approved procedures.

## 15. Limitations of integrity mechanisms

| Mechanism | Detects well | Does not solve alone |
|---|---|---|
| Single hash | Content edits when digest is trusted | Attackers can recompute digest if able to edit both event and digest |
| Hash chain | Mid-chain edits, deletions, reordering | Rewriting entire chain or tail truncation without checkpoints |
| HMAC | Content edits by parties lacking MAC key | Parties holding MAC key can forge events; cannot separate verify from sign |
| Digital signature | Content edits and forged signatures if private key protected | Compromised source can sign false events; private key leak breaks trust |
| WORM storage | Object edits/deletions during retention period | False events written initially; misconfigured retention or admin permissions |
| External checkpoint | Tail truncation past checkpoint | Events forged prior to checkpoint; infrequent checkpoints widen exposure window |
| Trusted timestamp | Time proof bound to signed data | Truthfulness of event content and source completeness |

Do not describe a system as "tamper-proof" merely because it uses hash chains or WORM. A more accurate statement is that the system can detect or prevent specific tampering classes under a defined threat model.

## 16. Audit record integrity implementation checklist

- Define threat model and trust domains: event source, signing service, pipeline, storage, and checkpoints.
- Standardize schema, encoding, and canonicalization; sign all fields affecting security semantics.
- Use event IDs, sequences, and stream/partition IDs to detect duplicates, gaps, and reordering.
- Link records via hash chains or Merkle structures tailored to scale and requirements.
- Use HMAC or digital signatures; clarify who can sign/MAC and who can only verify.
- Protect signing keys in KMS/HSM; separate audit keys from application and data keys.
- Anchor checkpoints periodically to an independent storage domain to detect truncation.
- Use WORM/immutable retention for audit archives and protect retention administration rights.
- Authenticate event sources via workload identity/mTLS and protect agents/collectors.
- Synchronize clocks, retain `eventTime`/`ingestTime`, and monitor clock drift.
- Handle duplicates, out-of-order events, gaps, retries, and dropped events safely.
- Maintain procedures to verify, quarantine, alert, and investigate signature/chain/checkpoint mismatches.
- Test detection of modification, insertion, deletion, reordering, replay, and truncation.
- Practice key compromise, key rotation, recovery, and historical signature verification.

Audit record integrity must protect individual event contents, relationships across events, and proof of log existence over time. Canonicalization ensures all parties verify identical bytes; signatures or HMACs authenticate contents; hash chains detect ordering changes; checkpoints and immutable storage detect or prevent truncation and tampering. When signing keys, producers, pipelines, and log stores are separated and audited, organizations can place greater trust in evidence supporting monitoring, investigation, and key lifecycle governance.

## References

- [NIST SP 800-92: Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [RFC 9162: Certificate Transparency Version 2.0](https://www.rfc-editor.org/rfc/rfc9162)
- [RFC 8785: JSON Canonicalization Scheme (JCS)](https://www.rfc-editor.org/rfc/rfc8785)
- [Java SE API: `java.security.Signature`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Signature.html)
- [Java SE API: `java.security.MessageDigest`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
