# Preserving audit history

## 1. Why must recovery preserve history?

Account recovery can change passwords, MFA, passkeys, contact channels, and active sessions. After those changes, the system still needs to answer: who requested it, who verified it, what decision was made, what change actually completed, and what data was kept or transferred.

**Preserving audit history** means maintaining audit-meaningful event history across the entire recovery lifecycle, even when accounts are merged, re-identified, closed, or restored from backup. Preservation is not just "the logs are still there": events must retain the right subjects, context, explainable ordering, and trustworthiness of the recording source.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, history supports investigating forged requests, resolving disputes, detecting handling errors, and proving the chain of actions that occurred. It does not replace identity verification or automatically grant recovery authority.

For example: an account has its MFA changed through support and is later merged into another account. If the system rewrites all old events to the target account's name, investigators may no longer distinguish the original requester, the affected account, and the staff member who approved it. The data still exists, but its historical meaning is lost.

## 2. Audit history differs from operational logs

Different types of data serve different purposes:

| Type | Primary purpose | Example |
|---|---|---|
| Audit event | Record accountable actions and outcomes | Recovery request rejected by an authorized principal |
| Operational log | Diagnose software behavior | Notification service call timed out |
| Security telemetry | Detect behaviors or risk | Multiple invalid token attempts within a time window |
| Verification evidence | Support recovery eligibility evaluation | Evaluation result or document in a dedicated store |

Not every debug line needs to be stored as audit, and you should not dump all evidence into logs and call it "complete." Audit usually stores conclusions alongside versioned evidence references; original sensitive data is protected in an appropriate location.

Audit is also not necessarily the source for replaying all business state. If the system uses event sourcing, a separate contract is needed for events that reconstruct state. Do not take every audit event and replay password changes or token issuance.

## 3. Events that must be preserved in recovery

The event catalog must follow the product model. A typical sequence might include:

```text
RECOVERY_CASE_CREATED
RECOVERY_EVIDENCE_SUBMITTED
RECOVERY_ASSESSMENT_RECORDED
RECOVERY_APPROVAL_REQUEST_CREATED
RECOVERY_DECISION_RECORDED
RECOVERY_GRANT_ISSUED
RECOVERY_GRANT_CONSUMED
AUTHENTICATION_FACTOR_CHANGED
SESSION_REVOCATION_REQUESTED
SESSION_REVOCATION_COMPLETED
RECOVERY_CASE_CLOSED
```

Names are illustrative; each event must have clear semantics.

In particular, separate:

- Proposing a change and a completed change.
- Approving recovery and issuing a recovery execution grant.
- Issuing a token and the token being successfully redeemed.
- Requesting session revocation and the session service confirming revocation.
- Enqueuing a notification and successfully delivering the notification.

Do not record `AUTHENTICATION_FACTOR_CHANGED` before the transaction changing the authentication factor takes effect. If the operation fails, history must reflect the failure or contain only the proposal event, rather than giving the impression that the account changed successfully.

Rejected, canceled, or expired requests also need appropriate trails. Keeping only successful cases loses critical data about abuse and decision-making processes.

## 4. Preserving accurate identities of involved parties

A recovery event often involves multiple principals:

| Conceptual field | Meaning |
|---|---|
| `actor` | Person or service performing the operation |
| `subject` | Account or object affected |
| `initiator` | Principal that initiated the request chain, if different from actor |
| `reviewer` | Principal that made the review decision, if any |
| `executor` | Service executing the change, if separate from reviewer |

For example: a staff member approves a proposal, while the recovery service executes the authentication method change. The decision event has the staff member as actor; the execution event has the service as actor and links to the authorizing decision. Do not collapse both into a single "user" field.

Use stable internal identifiers that are not reassigned to another account after deletion. Email, display name, and phone number can change or be reused; they are unsuitable as sole historical keys.

Role and scope information at the time of decision should be stored or referenced via an inspectable version. The fact that a staff member has administrative privileges today does not prove they held those privileges when handling a past case.

Conversely, permission to view history today must be checked under current policy. Being named in an old event does not mean permanent permission to read the account's entire history.

## 5. A minimal event structure

Example of an event recording a decision:

```json
{
  "eventId": "ae_example_173",
  "schemaVersion": 2,
  "eventType": "RECOVERY_DECISION_RECORDED",
  "tenantRef": "tenant_example_28",
  "subjectRef": "account_example_490",
  "actorRef": "staff_example_61",
  "actorKind": "SUPPORT_REVIEWER",
  "caseRef": "rc_example_327",
  "requestRef": "ar_example_820",
  "proposalRevision": 4,
  "operationRef": "op_example_916",
  "outcome": "REJECTED",
  "reasonCode": "EVIDENCE_REQUIREMENTS_NOT_MET",
  "policyVersion": "recovery-policy-example-v7",
  "assessmentVersionRef": "assessment_example_79_v3",
  "occurredAt": "2030-02-15T09:12:00Z",
  "recordedAt": "2030-02-15T09:12:01Z",
  "streamRef": "stream_example_94",
  "streamSequence": 842
}
```

Values are illustrative. Reference IDs are not tokens and do not themselves grant access to data.

Key fields should be interpreted consistently:

- `eventId` identifies a logical event for deduplication.
- `operationRef` links events belonging to the same operation or processing attempt.
- `schemaVersion` indicates how to interpret the data, not the account version.
- `proposalRevision` binds the decision to the exact content reviewed.
- `occurredAt` and `recordedAt` separate when the event was established from when the store received it.
- `streamSequence` provides ordering within a defined stream, not automatically global system order.

Some information can be turned into references to protected snapshots to reduce data inside the event. However, references must remain meaningful and lifecycle-managed; a pointer to an overwritten record does not preserve historical context.

## 6. Preserving history when accounts change or merge

When account A is merged into B, do not rewrite `subjectRef=A` on all old events to B. Those events occurred for A and this fact must be preserved.

Instead, record a separate linking event:

```text
ACCOUNT_MERGE_COMPLETED
source_subject_ref = A
target_subject_ref = B
merge_operation_ref = M
policy_version = P
completed_at = T
```

The query layer can display related history across the merge relationship, but must distinguish "original events of A" from "original events of B." Do not simply concatenate lists and erase the source.

Link relationships must also have read-access scoping. After a merge, the owner of account B is not automatically allowed to view all internal notes, organizational information, or third-party data that appeared in A's history. Merging business data and authorizing history viewing are separate decisions.

When an account is closed or deleted per policy, avoid `ON DELETE CASCADE` foreign keys that accidentally wipe all required audit history. A subject registry or minimal reference record can be used to preserve historical identity within permitted scope.

Reference records should not become full profile copies stored indefinitely. They only need to be sufficient to interpret events under applicable data policy. Do not use "keeping audit" as a default excuse to retain every original email, document, and personal record.

Changing an email or display name also should not cause the history UI to claim that the current value existed at the old timestamp. If current information is displayed for lookup convenience, it must be clearly labeled and not confused with a historical snapshot.

## 7. Writing audit within the transaction boundary

A common risk is that business data changes while the audit event is lost because the process stops between two steps.

Example of a loss-prone design:

```text
1. Commit MFA change.
2. Send audit over network.
3. Process crashes before step 2 completes.
```

A durable audit record or outbox can be used in the same transaction as the authoritative change:

```mermaid
sequenceDiagram
    participant R as Recovery service
    participant D as Database
    participant W as Outbox worker
    participant A as Audit archive
    R->>D: Begin transaction
    R->>D: Mutate business state
    R->>D: Write audit event and outbox
    R->>D: Commit
    D-->>R: Success
    W->>D: Read undelivered events
    W->>A: Send with stable eventId
    A-->>W: Confirm durable storage
    W->>D: Mark delivery succeeded
```

For security operations requiring audit, if the mandatory durable audit portion cannot be written in the transaction, the operation should not report completion. Do not silently drop audit simply because the remote archive is failing.

The remote archive may be temporarily unreachable while the source outbox remains durable. The system needs backlog limits, alerting, and a handling policy when durable storage guarantees can no longer be met. That operational decision must be explicit rather than defaulting to dropping old events when a queue fills up.

If a change spans multiple services, each service records the facts it has authority to confirm and links them via an operation reference. A "requested" event in the recovery service must not substitute for a "completed" confirmation in the session management service.

## 8. Preventing loss, duplication, and out-of-order events

Event transport can often redeliver after a timeout. The audit store must deduplicate by `eventId` or an equivalent identifier, rather than deduplicating by timestamp and similar content.

| Situation | Required handling |
|---|---|
| Same eventId, same verified content | Acknowledge stored, do not add a new logical event |
| Same eventId, different content | Report integrity conflict; do not overwrite |
| Missing sequence number in stream | Flag a gap and inspect source or backlog |
| Late-arriving event | Preserve receipt time and stream order; do not pretend it arrived on time |
| Two different streams | Use causal relationships if present; do not infer absolute order solely from machine clocks |

Timestamps help searching but are not sole proof of order. Clocks can skew; a delayed event may reach the store after an event that occurred later.

Sequence numbers are only meaningful when assigned by a consistent process. If multiple writers write to the same stream, number assignment and writes must be coordinated with an appropriate mechanism. Do not let two writers both read "current number plus one" without concurrency control.

Streams can be partitioned by tenant or object to reduce contention, but a way to trace operations spanning multiple streams must be defined. Contiguous sequence numbers do not prove that every business action was recorded: the source may have skipped an event before assigning a sequence.

## 9. Append-only and tamper detection

Audit history is typically stored under an append-only model: do not directly edit old conclusions when new information arrives. When a correction is needed, write an additional event linking to the prior event, stating what is corrected and on what basis.

For example: a rejection decision is later reconsidered. Keep the original rejection event and add a reopen or new decision event. Do not change the old record from `REJECTED` to `APPROVED` and erase the trail of the process.

Application-layer append-only is insufficient if the application account still has `UPDATE` and `DELETE` privileges on the entire audit table. Storage permissions, separation of operational duties, administrative task controls, and retention mechanisms suited to actual requirements are needed.

A hash or MAC chain can be used to assist tamper detection. A general form:

```text
tag[n] = HMAC(
    key,
    domain || tag[n-1] || sequence[n] || length(event[n]) || event[n]
)
```

Where `event[n]` is the bytes of the envelope canonicalized according to schema; the envelope must bind to the stream, event identifier, and version information to be protected. Length framing and defined encoding prevent two different representations from being interpreted as the same concatenated byte string.

This chain is only useful when the verifier has a trusted anchor and protected keys. If an attacker controls the data, the key, and all final anchors, they can recompute the chain. A valid chain also does not prove an event is truthful if the writing source was compromised.

## 10. Illustrating chained MAC generation in Java

The following snippet illustrates the MAC calculation part for an event. It does not itself store audit, assign sequences, or manage keys.

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class AuditChainMac {
    private static final byte[] DOMAIN =
        "RECOVERY_AUDIT_CHAIN_V1".getBytes(StandardCharsets.UTF_8);

    public byte[] calculate(
            SecretKey key,
            byte[] previousTag,
            long sequence,
            byte[] canonicalEnvelope) throws GeneralSecurityException {
        Objects.requireNonNull(key);
        Objects.requireNonNull(previousTag);
        Objects.requireNonNull(canonicalEnvelope);

        if (previousTag.length != 32
                || sequence < 1
                || canonicalEnvelope.length == 0) {
            throw new IllegalArgumentException("Invalid audit chain input");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        mac.update(DOMAIN);
        mac.update(previousTag);
        mac.update(ByteBuffer.allocate(Long.BYTES).putLong(sequence).array());
        mac.update(ByteBuffer.allocate(Integer.BYTES)
            .putInt(canonicalEnvelope.length).array());
        return mac.doFinal(canonicalEnvelope);
    }
}
```

External conditions beyond the snippet must be specified:

- `canonicalEnvelope` has consistent encoding, ordering, and field types; do not rely on random key ordering of a serializer.
- The envelope contains `streamRef`, `eventId`, sequence, schema version, and corresponding key reference; the sequence inside the envelope must match the MAC calculation parameter.
- The envelope does not include the tag being computed. Tags and transport metadata are stored separately according to the defined format.
- The stream initial value, stream identifier, and segment-linking rules are established via trusted metadata. An all-zero array does not by itself prove where valid history begins.
- Sequences are assigned and chains are linked in consistent order, protected against concurrent writes.
- Keys must not be hardcoded, logged, or stored under the same access permissions as the data they protect.

HMAC uses a symmetric key: a party holding the verification key can also compute a MAC. Therefore it does not provide non-repudiation of a single author among parties sharing the key. If independent verification is needed, a signature mechanism and independent anchor storage suited to the trust model can be used.

During key rotation, key references and verification rules across each era must be stored. Do not delete verification keys that are still needed before the corresponding data's retention period expires, unless an explicit alternative storage and verification design is in place.

## 11. Trust anchors and verification limits

Someone could delete the tail of the chain, leaving a prefix that still verifies. Without knowing how many events once existed, a verifier might not detect truncation.

Therefore, checkpoints containing the stream, last sequence, and last tag can be periodically stored in an independent location or in a protected manifest. When verifying, compare data against the known anchor rather than checking only the rows still present.

Anchors must also be protected from rollback. Restoring both the audit store and the checkpoint to the same old copy can hide recent events if there is no independent reference source.

Chain integrity does not prove completeness of all business activity. Decisions and sensitive operations must be reconciled against source records, outbox, delivery status, and operational controls. An action performed outside audited code paths might not appear in the chain even if every existing tag is valid.

Verification also requires readers compatible with old schemas. Do not modify historical data to fit a new schema and recompute tags as if nothing ever changed. Derived representations can be created for search, while keeping the protected original alongside its interpretation rules.

## 12. Protecting sensitive data in history

Keeping complete audit does not mean keeping every secret. Do not place the following data into audit payloads or general logs:

- Passwords, password hashes, OTP codes, or recovery codes.
- Full recovery tokens, session cookies, or bearer tokens.
- MFA secrets, private keys, or data that can reconstruct sign-in authority.
- Document images and raw verification content when only a reference is needed.
- Free-form notes containing personal data unnecessary for audit purposes.

To link a token to an action, use a non-authorizing token reference instead of storing the token. To link evidence, use an access-controlled evidence reference and evaluation version.

A hash of sensitive data does not automatically become anonymous data. Values with a small guess space can be brute-forced for matching; identifiers can still link back to users via other sources. Purpose, reader scope, and appropriate protection mechanisms must be determined.

Storage encryption, role-based access, and key separation help reduce risk. However, encryption does not replace minimizing collected content: someone authorized to decrypt can still read unnecessary data written there.

Access to and exports of audit also need their own trail. Support staff permitted to view case status might not be allowed to download full history or evidence; investigators need scoped access rather than read rights across all tenants.

## 13. Retention, controlled deletion, and long-term archival

Append-only is a principle for preserving event progression during the valid retention period, not a commitment to keep all data forever. Retention periods for audit, evidence, operational logs, and backups can differ under applicable policy.

For each group, define:

- Retention purpose and accountable owner.
- Retention period, renewal conditions, or permitted special holds.
- Authorized readers and export conditions.
- How to delete, anonymize, or minimize data at end of lifecycle.
- How replicas, search indexes, caches, and backups are handled.

If an integrity chain is used, deleting a payload in the middle of the chain can prevent verification from running as before. The design must plan ahead—for example, splitting into lifecycle segments, maintaining a protected manifest, or recording policy-compliant data destruction without pretending the payload remains intact.

Metadata retained after deletion must also be evaluated for personal data and purpose. Do not keep a fingerprint or stable identifier indefinitely simply because it is smaller than the payload.

If encrypting by data group and destroying keys to end readability, key copies and impacts on verification must also be addressed. This is a conditional design choice, not proof that every copy of the data has automatically disappeared.

Any special deletion operation requires proper authorization, scope, and trail. Do not allow staff to alter or delete an unfavorable decision merely through a ticket-closing function.

## 14. Backup, restore, and migration of the audit store

Backups are useful when data can be restored together with the context needed to read and verify it: schemas, required keys or verification material, stream metadata, and reference anchors.

When migrating stores, preserve `eventId`, original subjects, timestamps, sequences, and protected original data. The time of import into the new store is migration metadata, not an overwrite of old event timestamps.

A reconciliation plan can use per-segment manifests, event counts, sequence ranges, tags, or appropriate checksums. Comparing total row counts alone is insufficient: two stores can have the same row count while differing in events or subjects.

Restoring audit must not replay events as business commands. An old `RECOVERY_GRANT_ISSUED` event must not make an expired token valid again, and an MFA change event must not re-run an account modification.

If simultaneously restoring the business database from an old snapshot, security states at risk of rollback must be reconciled: consumed grants, revoked tokens, invalidated sessions, closed accounts, and merge links. History helps identify what needs restoration, while re-establishing state must go through a separate authoritative workflow.

Do not allow a merged source account to become active again simply because a backup was taken before the merge. Identifiers, closure state, and link relationships must be considered together during restoration.

## 15. End-to-end scenario

An loses her MFA device, submits a support request, is reviewed, and completes MFA replacement. Later, old account A is merged into account B, which has been verified as eligible.

1. The recovery case records the initiating actor, account A, and versioned assessments.
2. A staff member makes a decision; audit records the deciding principal, authority, and applied policy.
3. The service issues a scoped grant. The issuance event contains only a grant reference, not the token.
4. When the MFA change actually commits, the authoritative source writes the completion event along with the related operation reference.
5. The outbox delivers the event to the audit store. A retry is recognized by the same `eventId`, rather than becoming two MFA changes.
6. Upon merge, A's history keeps `subjectRef=A`; a separate event links A to B.
7. An views the security history permitted by the product, while sensitive internal notes retain separate access restrictions.
8. When an investigation is needed, authorized personnel trace the case, decision, grant, and execution events rather than relying only on B's current display name.
9. When restoring the audit store from backup, events are restored for lookup without resurrecting consumed grants or the old MFA method.

If a decision is later found to be wrong, the system records the investigation conclusion and new remediation action. The old event continues to reflect the decision that actually happened, rather than being edited to make history look like it was always right.

## 16. Mistakes that make history lose value

- **Overwriting source account with target account:** loses the original subject of actions prior to a merge.
- **Cascading deletes with profile:** causes audit to vanish when an account is closed or deleted.
- **Writing success events before commit:** history says a change happened even though the transaction failed.
- **Sending audit without durable source persistence:** risks losing events after a security operation completed.
- **Counting retries as new events:** inflates the count of decisions or executions.
- **Sorting solely by timestamp:** infers wrong order across services and delayed events.
- **Trusting a hash chain without trust anchors:** fails to detect certain rewrites or tail truncation.
- **Storing tokens for investigation convenience:** turns the audit store into a place where recovery authority can be extracted.
- **Editing old events when new decisions occur:** loses timeline and point-in-time accountability.
- **Replaying audit as commands after restore:** can recreate expired privileges or already-completed actions.

Recovery history is preserved when events keep accurate origin, semantics, and links across account changes. Durable writing, integrity protection, access control, and data lifecycle management enable audit to serve traceability without becoming a secret-leak channel or unintentionally restoring permissions.
