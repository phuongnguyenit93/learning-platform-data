# Preserving recovery evidence

## 1. What problem does preserving evidence solve?

Account recovery happens when users can no longer use their password, MFA, passkey, or authentication device normally. The system may have to rely on additional verification results, organizational confirmations, or administrator decisions. If these bases are altered, lost, or no longer linkable to the decision made, it becomes very hard to explain why someone was granted access to an account.

**Preserving recovery evidence** is the capture, retention, and management of evidence so that required data remains intact, has a recorded provenance, and can be retrieved under proper authority within a defined time period.

For `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, evidence preservation must support identity verification, risk assessment, abuse prevention, and decision auditing. At the same time, it must not create an uncontrolled store of passwords, single-use codes, or personal identity documents.

Three goals must be considered together:

1. **Integrity:** knowing what data was captured and detecting unexpected modifications.
2. **Traceability:** linking evidence to its source, verification method, request, and the decision that used it.
3. **Data protection:** storing, reading, and retaining data only within necessary scope, with appropriate access controls and retention periods.

A file kept forever that anyone can read is not a secure preservation outcome. Conversely, a well-encrypted store that cannot identify which version a reviewer actually inspected also fails the traceability goal.

## 2. Distinguishing artifacts, verification results, and decisions

Not all data in a recovery case should be called the same kind of evidence.

| Data type | Examples | What needs to be preserved |
|---|---|---|
| Requester-submitted artifacts | Documents or information submitted via support portal | Capture source, version, and actual received content if policy permits storing |
| Backend verification results | Completing a challenge on a registered channel | Method, context, timestamp, outcome, and link to the request |
| Results from external verifiers | Check result from a provider or organization | Authenticated source, reference, version, and limitations of the result |
| Risk signals | Alert of a recent contact-channel change | Data necessary to explain the assessment at that time |
| Review conclusions | Reviewer accepting a set of evidence | Specific evidence set, reviewer, policy, and scope of conclusion |
| Authorization decisions | Allowing MFA re-enrollment | Basis, expiration, scope, and outcome of using the grant |

Preserving a screenshot does not turn the image content into an authoritative verification result. Integrity of stored data and truthfulness of what that data claims are two different issues.

For example, the system can prove a file has not been modified since intake. That does not prove the sender is the account owner or that the document was not forged prior to submission. The record should capture this limitation rather than using a generic `trusted = true` label.

## 3. Determining what data must be stored before collecting

You should not start by storing everything and decide later what is needed. Preservation policy must be defined by evidence type and intended use.

Questions that must be answered include:

- Should the original content be stored, or only the verification result with inspectable references?
- Is the data used for the current decision, dispute resolution, or abuse investigation?
- Who has access and under what conditions?
- How long must it be kept, and what event starts the retention clock?
- If the external source no longer allows retrieval, is the remaining data sufficient to explain the decision?
- When original content is not stored, how should reconstruction limits be recorded?

### Do not preserve secrets that can be used to sign in

Do not store passwords, raw OTPs, recovery codes, password reset tokens, session cookies, or passkey private keys in the evidence record merely to prove the user completed a verification step.

For a single-use challenge, appropriate evidence is usually the challenge identifier, method type, verification timestamp, consumption state, and related context. Keeping the secret value is unnecessary to know the challenge completed.

A hash of a short code also does not automatically make storing the code safe, because the guess space may be small. If the secret is not needed for preservation purposes, the preferred solution is not to write it into the record.

If a user accidentally sends a secret in support content, handle it through appropriate sensitive-data and security procedures. Do not copy that secret into multiple logs to "keep complete evidence."

## 4. Metadata model for an evidence item

An illustrative model:

```text
evidenceId
tenantId
recoveryRequestId
requestVersion
evidenceType
sourceType
sourceReference
collectorIdentity
collectionMethod
occurredAt
collectedAt
preservedAt
storageObjectId
storageObjectVersion
contentLength
contentDigestAlgorithm
contentDigest
verificationResultReference
derivedFromEvidenceId
retentionPolicyId
retentionDeadline
preservationState
```

Not every type of evidence needs a file. An internal verification result may be stored as a structured record, while documents are stored in object storage. Non-applicable fields need explicit conventions rather than filling fake values to make records look complete.

### Meaning of timestamps

- `occurredAt` is when the source event happened if known and substantiated.
- `collectedAt` is when the system received the data.
- `preservedAt` is when the preservation step completed per system contract.

Do not use a timestamp declared by the sender's device as the authoritative time of a verified event. If the source timestamp is unknown, keep an undetermined state and record the timestamp source.

### Stable identifiers differ from access paths

`evidenceId` is used to reference evidence in decisions. Download paths or temporary URLs should not serve as the sole identifier, as they can expire, change, or contain sensitive access credentials.

Storage details must be sufficient to locate the exact object and version. Do not use a name like `latest-document.pdf` and overwrite it every time the user resubmits, because an old decision could then point to newer content.

## 5. Intake and preservation through a clear workflow

An illustrative sequence:

```text
Intake through a controlled channel
    → validate input scope and limits
    → record capture source and evidence identifier
    → store content to preserve in an appropriate quarantined state
    → confirm exact version and content stored
    → perform safe processing or required verification
    → generate derived artifacts if needed for reviewers
    → publish record as eligible for use
```

### Intake through a controlled channel

Use a portal or API designed for evidence rather than asking staff to download documents to personal machines and send them over chat. Bind data to the exact request and tenant from the start, and apply appropriate input controls.

Filenames, extensions, self-declared content types, and document contents are untrusted data. They must not control arbitrary storage paths or become directives altering the recovery workflow.

### Do not actively process an uncontrolled file

Documents may contain malware, overload payloads, or external links. Preservation does not mean opening files directly on a support agent's machine. Isolation, size limits, file-processing controls, and safe viewing mechanisms suited to the system are required.

If policy requires keeping the received original, scanning or conversion must not silently replace that original. Store processing results and derived versions with clear links. If a certain content type is not permitted to be stored, a corresponding handling workflow is needed rather than claiming all inputs must be kept verbatim forever.

### Confirm preservation before marking ready

An accepted upload operation does not by itself prove that both the file and metadata were saved consistently. You must confirm the object exists at the exact version, with matching length and integrity value against the received data.

Do not mark evidence ready for decision if the record points to an incomplete or missing file. Conversely, a stored file not yet linked to a case must be managed as an incomplete object rather than left outside retention policies.

## 6. Integrity and the limits of hash functions

The system can compute a digest, such as SHA-256, over the exact byte sequence to be preserved. Upon retrieval, recompute the digest to detect differences from the reference value.

```text
digest at intake
    == digest of exact stored version
    == digest on retrieval for verification
```

This model is useful when the reference value and metadata are appropriately protected. If an attacker can modify both the file and the digest in the same uncontrolled store, the comparison may still match after tampering.

Additional safeguards may include separation of administrative privileges, object versioning, append-only records, replicas in independently protected zones, and key-managed authentication tags. Choose safeguards based on the threat model; do not call a storage feature "tamper-proof" without considering administrator privileges and reference sources.

Hash functions do not prove:

- The sender has authority to recover the account.
- The document was authentic before intake.
- The statements inside the document are true.
- The data was collected completely without omitting important parts.
- The data was never copied out by someone with read access.

If structured JSON content must be compared, explicitly define whether source bytes or a canonical representation are hashed. Two documents with the same meaning may differ in bytes due to field order or formatting; conversely, a canonicalized version may not preserve how original data was presented. Choose the goal and document the corresponding method and version.

## 7. Originals, redacted copies, and derived artifacts

Reviewers do not always need to see the entire document. The system can generate redacted copies, preview images, or extraction outputs to reduce exposure of sensitive information.

Each derived artifact must link to the exact source version:

```text
evidence-original-21, version=1
    → evidence-redacted-22, transform=redaction-policy-v3
    → evidence-preview-23, transform=preview-pipeline-v2
```

Record the tool or processing rule version when needed to explain how the derived artifact was produced. Do not edit the original while retaining the old identifier and digest.

Redaction must also be verified in a format-appropriate manner. Drawing a shape overlay on top of text does not always mean the underlying data was removed from the file. Therefore, do not assume a version with black boxes on screen is safely redacted.

If a decision relies on a redacted or extracted version, store a reference to the exact version the reviewer inspected and the associated verification result. When a derivation bug is discovered, the system must be able to identify which decisions may be affected.

Do not store originals solely because derived versions can be created if the policy for that evidence type prohibits or does not require keeping the original. The workflow must clearly state what is preserved and the explainability limits arising from that choice.

## 8. Provenance and evidence chain-of-custody history

Custody history must show what steps the evidence went through since intake: who or which service collected, processed, verified, accessed, or changed its state.

An illustrative event:

```json
{
  "eventType": "RECOVERY_EVIDENCE_PRESERVED",
  "eventId": "event-demo-301",
  "evidenceId": "evidence-demo-21",
  "tenantId": "tenant-demo-12",
  "recoveryRequestId": "recovery-demo-742",
  "requestVersion": 2,
  "objectVersion": "object-version-demo-1",
  "collector": "recovery-portal",
  "collectedAt": "2026-11-24T04:10:00Z",
  "preservedAt": "2026-11-24T04:10:02Z",
  "retentionPolicyId": "recovery-evidence-demo-v2"
}
```

The values above merely illustrate structure. The event does not contain original documents, authentication codes, or privileged access URLs.

History starts from the moment observable by the system. If a document previously existed on the user's device, do not assume the system knows the document's entire history prior to intake.

A complete event chain can help explain how evidence was managed, but does not by itself guarantee all data in the chain is truthful. Service accounts, callback sources, and operators must still be authenticated and access-controlled.

## 9. Preserving the exact evidence set used

A request may receive additional submissions over multiple rounds. If a reviewer inspects evidence set version 2 while the decision only points to "the latest set," later additions can distort the understanding of the old decision.

Create versioned reference sets:

```text
evidenceSetId = set-demo-66
evidenceSetVersion = 2
members = [
    evidence-demo-21@version-1,
    verification-demo-44@version-3,
    organization-confirmation-demo-8@version-1
]
```

The approval decision references this exact set, request version, policy, and risk assessment used. New evidence creates a new set version rather than rewriting the contents of the old set.

If a result is revoked or determined to be no longer trustworthy, keep the change event and reference the affected version. Do not silently delete old results so history looks as though the reviewer never relied on them.

However, keeping old evidence in history does not mean continuing to accept it to grant authority. Presence in the store and validity for a new decision must be checked separately.

## 10. Consistency between object storage and database

Many systems store files in object storage and metadata in a database. These two stores do not automatically belong to the same transaction.

A workflow can use illustrative states:

```text
PENDING_CAPTURE
    → STAGED
    → PRESERVED
    → RETENTION_REVIEW or DELETION_PENDING
    → DELETED
```

`STAGED` indicates the object was received but does not yet qualify to be published as preserved evidence. `PRESERVED` is set only once required storage and linkage conditions are confirmed.

When handling errors, distinguish:

| Failure state | Required handling |
|---|---|
| Incomplete upload | Do not allow use as basis; abort or resume per contract |
| File stored but metadata write failed | Look up by operation ID and manage unlinked object |
| Metadata exists but object is missing | Block usage, detect inconsistency, and investigate |
| Response lost after successful store | Retry by idempotency key, avoid unintended duplicate records |
| Same retry key with different content | Reject conflict or create a new version per explicit contract |

Use an idempotency key only when bound to the caller, tenant, request, and appropriate content. Do not allow a client-chosen key to reference files of another account.

If using an outbox to emit preservation events, it helps bind source state and event emission within the same database. It does not by itself confirm that the external object was properly stored; that condition must be handled before publishing the corresponding state.

## 11. Access control and encryption

Recovery evidence can contain information that helps an attacker further impersonate a user. Therefore, read access to cases must be restricted by duty, not merely granted because a user holds a generic support role.

Checks must include exact tenant, exact request, accessor role, and operation purpose. An object with a hard-to-guess name does not replace authorization checks.

If providing temporary download URLs, control URL issuance, expiration, and access scope. An expired URL does not mean the object was deleted; conversely, an active URL can be a data-read path that must be addressed when revoking access.

Encryption in transit and at rest helps protect data against corresponding risks. Encryption keys must be managed with appropriate separation; do not place keys or decryption details in the same document access logs.

Monitor sensitive actions such as viewing originals, bulk downloads, case exports, or granting special read access. Access logs should also avoid containing evidence content or access secrets.

If the evidence store is compromised, merely changing read permissions in the support UI may not suffice. Real access paths such as active URLs, service accounts, keys, and exported copies must be reviewed per incident response procedures.

## 12. Retention period differs from evidence validity period

A verification result may no longer be fresh enough to grant authority while still being kept to explain a prior decision. Conversely, the fact that data remains in the store does not permit using it for any new request.

| Limit | Question answered |
|---|---|
| Evidence validity period | Is the evidence still acceptable for a current decision? |
| Approval expiration | Can an approved decision still grant authority? |
| Token or recovery grant expiration | Can the user still execute the recovery step? |
| Data retention period | How long may the system keep the data for the defined purpose? |

Do not extend tokens just to preserve evidence. When a token expires or is consumed, the outcome record can be kept for the allowed period while keeping the token invalid.

Retention policy must specify start triggers, durations by data type, review responsibilities, and handling of copies. Cases requiring longer retention for investigation or dispute resolution must have clear scope, justification, authority, and termination conditions. Do not apply an indefinite hold flag to the entire account by default.

Extending storage retention does not automatically extend evidence freshness or decision authority. The system must enforce those limits with separate rules.

## 13. Controlled deletion and backup restoration

At expiration, deletion must cover the original object, versions, derived artifacts, exports, and related storage locations within system-managed scope. Deleting only a metadata row can leave untracked files behind.

A workflow can transition to `DELETION_PENDING`, verify deletion eligibility conditions, process related copies, and record minimal outcomes per policy. If a step fails, keep clear status and cause; do not report full deletion while managed copies remain unprocessed.

Decision history may need to retain a minimal reference to explain that evidence once existed while its content reached retention expiration. That historical portion must also be reviewed for personal data and its own retention period, rather than assuming it needs no management.

Backups serve operational recovery, not arbitrary retrieval of expired evidence. Rules are needed for backup lifecycles, restore permissions, and re-applying deletion states or retention limits upon restore.

Restoring data from backup must not resurrect consumed tokens, revoked sessions, or expired approvals. Evidence data and current security state are related, but cannot be rewound wholesale while ignoring events that already occurred.

## 14. Example: preserving a lost MFA device case

A request `recovery-demo-742` goes through these steps:

1. The requester submits document E1 via the support portal.
2. The system records the intake source, stores the exact version of E1, and confirms integrity.
3. A workflow generates redacted version D1 from E1 for reviewer inspection.
4. The backend records verification result V1, linked to request version 2.
5. The reviewer approves a scope based on set `[D1, V1]` and corresponding source references.
6. The requester submits replacement document E2 and asks to change the result delivery target.

At step 6, the system must not overwrite E1 with E2 and leave the old decision pointing to "the current document." A new evidence item and set version must be created; changing the result delivery target is evaluated under request version rules and approval scope.

If E1 is later found to have an issue, history must show which decisions relied on E1 or D1. From there, it can be determined which recovery grants, MFA changes, or sessions need review. Recording that E1 is no longer accepted does not automatically revoke all resulting privileges; those security actions must be executed and recorded separately.

When retention expires, E1 and D1 are handled per applicable policy. If content has been deleted, a later report must explicitly state which references and results remain, rather than claiming the investigator re-inspected the full original document.

## 15. Scenarios that must be explicitly designed

The following scenarios describe expected behavior, not reports of executed system tests:

| Scenario | Appropriate behavior |
|---|---|
| User resubmits a different document | Create a new version, do not replace content referenced by old decisions |
| Digest matches but source is unverified | Confirm integrity only within comparison scope, do not conclude source is authentic |
| File contains dangerous content | Quarantine and process via safe mechanisms, do not open directly for inspection |
| Reviewer only needs verification results | Do not grant read permission for full original documents by default |
| File stored but metadata not yet written | Manage incomplete state and retry with identifier |
| Metadata points to missing object | Block use as basis and handle inconsistency |
| Evidence too old yet within retention period | Retain for permitted purpose, do not automatically accept for new decisions |
| Token expired yet case must be retained | Keep necessary results, do not restore token validity |
| Retention expires under an approved hold | Apply defined hold scope and duration, do not extend all data unconditionally |
| Backup is restored | Re-apply lifecycle constraints and current security state |
| Original content deleted per policy | Report reconstruction limits, do not use empty references to claim re-verification |

Common mistakes are keeping all data indefinitely, storing authentication secrets as artifacts, treating a hash as proof of identity, and letting old decisions point to an overwritable file.

Good evidence preservation ensures knowing accurately what data was received, processed, and used for a recovery decision. That outcome must come with minimal data, controlled access, stable versioning, and clear retention lifecycles, while validity of tokens, approvals, and sessions remains governed by separate security constraints.
