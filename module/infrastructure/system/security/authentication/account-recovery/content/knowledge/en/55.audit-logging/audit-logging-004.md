# Audit event integrity — Integrity of audit events in account recovery

## 1. What does integrity need to protect?

**Audit event integrity** is the ability to protect and verify that audit events within a defined scope have not been unauthorizedly modified, swapped across targets, forged, deleted, or reordered undetected under the chosen trust model.

In account recovery, audit may record request creation, token verification, evidence review, password reset authorization, MFA replacement, passkey enrollment, or session revocation. If history is altered from "denied" to "allowed", or an event showing staff replacing an authentication factor goes missing, an investigation can reach the wrong conclusion.

A byte-intact record does not by itself prove its content is truthful. Properties must be separated:

| Property | Question to answer |
| --- | --- |
| Content integrity | Was the protected content modified after the trust milestone? |
| Source authentication | Which component is confirmed to have generated or signed the data? |
| Completeness within scope | Are all events required by the verification scope present? |
| Ordering | Are events in a stream still in their established order? |
| Freshness | Was the viewed history replaced by an older, once-valid copy? |
| Business semantic accuracy | Does the event actually reflect the operation and transaction outcome? |
| Confidentiality | Who is authorized to read the audit data? |

Hashing or signing supports some of the properties above, not all. A compromised service can sign a false statement; a validly signed stale copy can still omit the latest activity.

This article presents an illustrative design for account recovery audit. The fields, streams, and sealing methods below must be adapted to real architectures; they are not a new cryptographic protocol to hand-roll in place of vetted libraries and mechanisms.

## 2. Starting from the threat model and trust boundaries

Before choosing hashes or signatures, identify which components an adversary might control:

- An unauthenticated person may send inputs to spoof log content or cause overload.
- An application account may be compromised and used to inject invalid events.
- Someone with database write access may modify both the payload and the hash column.
- A storage administrator may delete data, swap copies, or alter retention configurations.
- An event-emitting service may be compromised before data reaches the collector.
- An investigator may receive only a subset of history and mistake it for the entire history.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) addresses protecting logs in transit and at rest, detecting unauthorized modification or deletion, and monitoring for logging stoppage. In this article, those requirements are concretized into multiple defensive layers with distinct boundaries.

One separation of responsibilities:

| Component | Responsibility | Permissions to restrict |
| --- | --- | --- |
| Recovery Service | Generate semantically accurate events from processing outcomes | Cannot directly edit already-ingested history |
| Collector | Authenticate sources, validate contracts, and ingest | Cannot self-grant recovery privileges |
| Audit store | Store data and integrity evidence | Routine writers must not have history deletion privileges |
| Sealing service | Sign defined data ranges | Do not share signing keys with storage admin accounts |
| Independent anchor holder | Store evidence that a range existed | Do not share all modification privileges with the primary store |
| Verifier | Verify data and state conclusion limits | Does not need to hold secret signing keys |

If the same principal can modify data, recompute the hash chain, re-sign the endpoint, and replace the reference copy, that mechanism does not protect against that principal.

## 3. Events must be accurate before being sealed

Cryptography only protects data that has been fed into the protection mechanism. Therefore, the first step is generating accurate events.

For example, a `PASSWORD_REPLACEMENT_COMPLETED` event must correspond to a password change that committed successfully. Do not log "completed" just because execution reached the line before the update call, or because a provider accepted a background job.

An illustrative transaction when business state and local audit share a database:

~~~text
BEGIN
  Validate operation authorization, expiry, scope, and request state
  Execute credential change or protected state transition
  Consume one-time grant using appropriate concurrency control
  Persist local audit event for the success outcome
  Persist forwarding job if needed
COMMIT
~~~

If mandatory durable trails cannot be saved, sensitive operations should not silently commit while hoping remote logs show up later. However, it is not always necessary to wait for the analytics store to finish receiving before committing: a local audit trail together with a durable forwarding job can serve as the initial transaction boundary.

Denied or failed events need appropriate recording. Inserting a denial event and then rolling back the entire transaction will lose that event itself. It can be recorded in a separate transaction after rollback, with accurate semantics about what was observed.

Do not assign the actor as the account ID merely because the sender entered the right email. Requester identification, affected account, and executing component must be separated. A valid signature over a misattributed actor is still well-protected false data.

## 4. Source authentication and anti-forgery

The collector must recognize which producer is allowed to send which event types for which account or tenant scope. Transport encryption alone is insufficient if every service is allowed to declare any event type.

For example:

- The notification service can emit `DELIVERY_ACCEPTED`.
- It cannot unilaterally emit `MFA_REPLACEMENT_COMPLETED`.
- A support tool can only record decisions within the job permissions of an authenticated actor.
- Clients must not supply actor type, success outcome, and policy version and expect the collector to trust that raw data.

Connection source identity must be cross-checked against `producer` in the payload. If the payload claims `sourceService` is a different service, treat it as a contract violation rather than trusting that string as proof of origin.

Each event needs a stable event ID. When resending the same event, keep the ID and protected content unchanged. If the ID already exists with a different payload, that is a conflict to handle; do not overwrite with an arbitrary UPSERT.

Inputs must be structured, size-limited, and properly encoded upon display. A string containing a newline like `"invalid code\nADMIN APPROVED"` must not turn into two valid records. Hashing that string does not make dangerous rendering safe.

## 5. Only well-defined content can be protected

Before hashing or signing, define the exact set of fields belonging to the protected content. If only `message` is hashed while omitting account ID, outcome, or actor, someone with write access can alter the semantically decisive fields while hash checks still pass.

An illustrative payload:

~~~json
{
  "schemaVersion": 1,
  "eventId": "06c18212-fc93-4d98-8ead-4be830a0ccaa",
  "tenantId": "tenant-17",
  "subjectAccountId": "account-42",
  "requestId": "recovery-request-91",
  "eventType": "RECOVERY_ACTION_COMPLETED",
  "outcome": "SUCCESS",
  "purpose": "REPLACE_MFA",
  "actorType": "SERVICE",
  "actorRef": "account-recovery",
  "sourceService": "account-recovery",
  "occurredAt": "2026-11-24T10:00:00Z",
  "policyVersion": "recovery-policy-v3",
  "metadata": {
    "operation": "MFA_REPLACED"
  }
}
~~~

The IDs and timestamps above are illustrative data. The payload contains no OTPs, tokens, private keys, cookies, passwords, or verification dossiers.

A practical rule is to keep the protected event separate from mutable operational state:

- Number of worker delivery attempts.
- Latest export timestamp.
- Indexing status.
- Supplemental investigation notes.
- Archive or replica restoration status.

Changing these states should not require modifying the historical payload. Correction notes should be appended records with links, actor, and reason, rather than silently editing the original event.

## 6. Canonicalization: same data must yield same bytes

Two JSON strings can represent the same object while differing in whitespace or property ordering. If producer and verifier hash strings serialized differently, results may mismatch even when intended semantics match.

A clear contract must be chosen:

1. Protect the exact original bytes and store them verbatim; or
2. Transform the valid object into bytes via a defined canonicalization mechanism and protect those bytes.

[RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785.html) describes a method to produce a stable JSON representation for hashing and signing. If JCS is chosen, an implementation compliant with that specification must be used; merely sorting keys is not enough to claim JCS compliance.

The event contract must still define business-level distinctions:

- Whether missing fields and null-valued fields have the same meaning.
- Which representation timestamps must use.
- Which enum values are accepted.
- Which data type is used for large sequence numbers.
- Which fields each event type's metadata contains.

For instance, UTC timestamps can be specified in a fixed format and sequences as decimal strings. These are schema decisions made prior to canonicalization, not for the verifier to rewrite historical data to look "pretty".

Do not trim strings, change case, normalize Unicode, or alter numeric types after signing and expect signatures to verify. Any transformation rules must be defined in the contract before generating the protected bytes.

When changing schemas or canonicalization mechanisms, store sufficient version information so verifiers know which method to apply. Do not reinterpret all old events under new rules without a distinguishing marker.

## 7. What do hashes, MACs, and signatures protect?

| Mechanism | What it can support | Limitations to remember |
| --- | --- | --- |
| Payload hash | Compare content against a trusted digest | Anyone able to edit both payload and digest can recompute the hash |
| HMAC | Verify content with a shared secret key | Parties holding the verification key can also forge new MACs |
| Digital signature | Parties with trusted public key verify data signed by corresponding key | Does not prove business content is truthful or the signing key was never abused |
| Hash chain | Bind content and order within a stream | Needs a trusted anchor to resist recomputation or tail truncation |
| Write/delete-restricted store | Reduce ability to alter history within configured scope | Does not prove producers recorded completely and accurately from the start |

A SHA-256 column sitting right next to the payload is only useful evidence if the reference value is protected from the same modification capabilities. It does not automatically make a table immutable.

With HMAC, do not distribute the key to every investigative tool just so they can self-verify. If multiple independent verifiers are needed without granting signing capability, asymmetric signatures may be more suitable. Signing keys must be protected, and permission to call the signing service must also be restricted.

Encryption at rest protects confidentiality under its corresponding model. Do not assume "encrypted" means "tamper-proof" or "completely logged". Even authenticated encryption does not solve deleting entire records or replacing them with a valid older version.

## 8. Hash chaining within a clearly scoped stream

An illustrative chain can protect collector ingestion order. Streams can be partitioned by tenant and appropriate operational shards. A single global ordering across the entire system is not strictly required.

For the i-th event:

~~~text
eventBytes_i = Canonicalize(event_i)
eventHash_i  = SHA256(eventBytes_i)

protectedEnvelope_i = Canonicalize({
  integrityFormatVersion,
  hashAlgorithm,
  streamId,
  streamEpoch,
  sequence,
  receivedAt,
  previousHash,
  eventHash
})

chainHash_i = SHA256(
  EncodeFields(
    "account-recovery-audit-chain-v1",
    protectedEnvelope_i
  )
)
~~~

In the example:

- `sequence` is the ingestion order within the stream, represented per the defined schema.
- `previousHash` equals `chainHash` of the preceding record.
- The first record links to an initial seed value contained in the protected stream descriptor.
- `streamEpoch` distinguishes newly opened stream segments per procedure.
- `EncodeFields` must provide unambiguous framing, such as length-prefixed field encoding per contract.
- `chainHash` and signatures are excluded from the very data used to compute them.

Do not concatenate arbitrary-length strings without framing. Two different sets of fields can produce the identical input string when field boundaries are ambiguous.

Appending records and updating the stream head must be atomic under suitable concurrency controls. If two workers simultaneously read the same `previousHash` and write the next event, a fork can occur.

~~~text
Read stream head with exclusive update lock or equivalent mechanism
Check stream head version
Allocate next sequence
Persist event, envelope, and chainHash
Update stream head
Commit
~~~

This pseudocode describes one write unit, not advice to use a single global lock across all accounts. When sharding is needed, each stream needs its own identity and scope.

If the contract demands contiguous sequences, do not use a sequence generator that skips numbers on rollback and then treat every gap as deleted data. The sequence allocation mechanism and meaning of gaps must align. Ingestion order at the collector also does not by itself prove causal order across producers.

## 9. Independent anchors enable detection of history truncation

Suppose a stream has 100 events. Someone with administrative privileges deletes events 96–100 and resets the stream head to the hash of event 95. The remaining records still chain together cleanly.

If the verifier is only given data up to event 95 and has no proof that event 100 ever existed, it cannot tell on its own that the tail was truncated.

A sealed anchor can contain:

~~~text
streamId
streamEpoch
firstSequence
lastSequence
eventCount
lastChainHash
previousSealDigest
closedAt
integrityFormatVersion
signatureAlgorithm
signingKeyId
~~~

The signature protects the defined representation of those fields. Algorithm and key selection metadata must reside inside the protected portion and be checked by the verifier against a trusted list. Do not trust a public key merely because it is bundled inside the data package under inspection.

The seal must be delivered to a location independent in modification privileges or backed by a reliable reconciliation mechanism. If the verifier knows of a valid anchor with `lastSequence = 100` but only receives up to 95, it has grounds to conclude the supplied dataset does not cover that scope.

Chaining seals helps detect historical segments being swapped, but it is still necessary to know which seal is expected to be the latest. An old seal with a valid signature does not prove no newer segments exist.

There is a window before the next independent anchor. During that window, new data may not yet be protected against all deletion or rollback capabilities in the primary store. Sealing and reconciliation frequency must reflect this limitation.

[AWS CloudTrail — Log file integrity validation](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/cloudtrail-log-file-validation-intro.html) is a practical example using log hashes and signed digests to support detecting modifications after delivery. The documentation also distinguishes creating the proof from actually running validation; having digests does not mean all files have been verified.

## 10. Detecting missing events before the collector and replay attacks

A contiguous ingestion chain can still miss business events if the producer never forwarded them to the collector. Collector sequences only describe what it ingested.

Appropriate supplementary signals are needed:

- Pending queues or backlogged outboxes.
- Committed sensitive transaction trails not yet acknowledged as ingested.
- Reconciling source scope with collector scope.
- Events changing logging configuration or event emission permissions.
- Alerts when producers stop emitting during expected activity.

Do not conclude "no recovery events occurred" simply because an audit query returns zero rows. It could be a period of inactivity, collection failure, indexing delay, or a wrong query scope.

Replaying an already-ingested event must be recognized by matching event ID and content. If ID and content match, it can be acknowledged again rather than adding a new business occurrence. If they mismatch, preserve conflict evidence and handle per policy.

Replaying an old historical snapshot is a different issue. To detect it, the verifier needs the expected range, evidence of the stream head, or the latest seal from a trusted source. A valid signature on an old copy only proves that old copy was once signed.

Producer-declared timestamps are not themselves a trusted clock. A signature protects the recorded timestamp value; it does not prove real-world wall time accuracy or that all clocks were synchronized.

## 11. Verifiers must return scoped conclusions

The verification process needs to know whether it is checking an entire stream, a segment, or a single event. An export filtered by account ID typically lacks the intervening records needed to verify the full chain of a shared stream.

Pseudocode for a segment with appropriate start and end evidence:

~~~text
Obtain expected range and trust material from trusted sources
Check allowed format version and algorithms
Verify seal signature and required seal links
Determine expected start point, end point, and count

For each record in the defined order:
  Verify stream, epoch, and sequence
  Reconstruct canonical bytes of the event
  Compare eventHash
  Verify previousHash and recompute chainHash
  Verify envelope contents match protected scope

Compare final hash, count, and range boundaries against trusted evidence
Return result along with what could not be concluded
~~~

Do not return only a generic `valid` boolean. Outcomes can be distinguished:

| Result | Meaning |
| --- | --- |
| VERIFIED_FOR_RANGE | Data passed checks for the stated scope and trust sources |
| CONTENT_MISMATCH | Content does not match protected digest |
| CHAIN_LINK_MISMATCH | Link or order does not match contract |
| MISSING_EXPECTED_RECORD | Missing data required by range proof |
| SIGNATURE_INVALID | Signature fails verification under valid key and algorithm |
| TRUST_MATERIAL_UNAVAILABLE | Insufficient keys or trusted anchors available |
| RANGE_INCOMPLETE | Supplied dataset is insufficient to verify the requested range |

Missing a public key does not mean tampering is proven. Conversely, seeing no mismatches in a subset does not mean the full history is complete.

If a filtered export must be checked, provide appropriate proofs or limit the conclusion to individual record contents. Do not ignore gaps caused by filtering and call it full-stream verification.

## 12. Key management, write permissions, and valid corrections

Signing or MAC keys should not be stored alongside full administrative privileges for the audit store. Key usage permissions, signing policy changes, and verification tool access must be controlled.

When rotating keys:

- Records or seals clearly identify the key ID and signature format.
- Verifiers have an authenticated source of public keys or trust configuration.
- Preserve the ability to verify older data per retention policy.
- Key transitions have appropriate audit trails and trust linkage.

Do not destroy historical verification capability simply because an old key was retired from signing new events. If a key is compromised, determine the affected time window and scope. A signature may still be mathematically valid while its trusted origin is in doubt.

Re-signing all history with a new key does not by itself restore data correctness after an incident. Independent reconciliation and explicit documentation of what was confirmed are required.

At the storage layer, routine writers can be restricted to append-only permissions, read and maintenance privileges separated, and copies stored under appropriate tamper-resistant policies. Owner privileges, admin privileges, policy modification capabilities, and backup restoration must all be included in the threat model.

Business corrections should append an event referencing the original record. For instance, discovering an `actorRef` was misassigned warrants recording an authoritative correction; do not directly edit the old event and recompute hashes to make history look error-free.

## 13. Retention, deletion, and responding to verification failure

Integrity is no reason to keep secrets or personal data indefinitely. From the moment of event creation, include only what is necessary. Do not store tokens, OTPs, or passwords in plaintext; nor assume hashing a low-entropy code provides safe obfuscation.

If payloads contain sensitive data and get anchored across multiple stores, subsequent handling becomes far more complex. Detailed data with distinct read permissions and lifecycles can be separated from the minimal audit core, though references and digests still need assessment for identifiability.

When deleting per policy:

- Clearly define the scope, timing, and authorized subject.
- Retain minimal proof of the deletion decision if policy permits.
- Distinguish legitimately deleted data from data missing due to error.
- Do not report "verified all content" when the content to check no longer exists.

A signed deletion manifest can help explain the decision, but cannot replace deleted content to re-verify full hashes. Retention of anchors themselves also requires an appropriate retention policy.

When encountering a mismatch, do not fix the chain by recomputing all hashes and clearing alerts. Preserve copies and verification results, determine the scope, cross-check independent sources, and handle the incident under granted permissions.

Do not use suspected audit records as the sole source to grant recovery or conclude someone approved an action. Current business state, transaction evidence, and independent history must be evaluated according to their respective roles.

## 14. Applied scenario

A service completes MFA replacement for an eligible request. The operation, local audit event, and forwarding job are committed together. The collector ingests the event into a stream, after which a segment of history is sealed and anchored independently.

Following an incident, investigators find three signs in the primary store copy:

1. An event's outcome changed from `DENIED` to `SUCCESS`.
2. The last record of the segment disappeared.
3. An export containing only remaining events was presented as the full history.

Appropriate assessment steps:

- Recompute event hashes and verify the chain against the trusted anchor to identify altered content.
- Reconcile segment boundaries and expected counts to detect the missing final record.
- Restrict conclusions drawn from the export if data or range proofs are missing.
- Cross-check with business transactions and local audit sources to determine which operations actually committed.
- Do not treat a valid signature on an older segment as proof that no newer events existed.
- Preserve initial evidence before restoring or replacing the corrupted copy.

A useful integrity design must answer **which data is protected, from what point in time, against which tampering capabilities, and what scope has actually been verified**. Those answers determine the value of audit history when investigating a suspicious account recovery.