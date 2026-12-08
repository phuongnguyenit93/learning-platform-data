# Chargeback evidence: protecting the integrity of evidence packages

In the **Chargeback Rules** chapter, chargeback evidence is the set of information used to respond to a payment dispute through the provider's channel. A package may include transaction data, accepted purchase terms, order fulfillment details, relevant communications, and prior refunds. The application's goal is to submit the right information, for the right dispute, under the right authority, and at the exact approved version.

A valid webhook signature does not guarantee a package is matched to the right order. A hashed file does not prove its contents reflect the truth. An acknowledgment that a package was received does not mean the merchant has won the dispute. Protecting business logic requires controlling these relationships and state transitions rather than merely letting staff upload files and click submit.

This lesson focuses on business invariants, object-level authorization, state machines, transactions, idempotency, and abuse-case testing. The statuses, deadlines, and approval policies in the examples are illustrative designs. Actual evidence requirements, response rounds, and submission deadlines must be taken from the integration contract and authoritative provider data; this lesson does not prescribe a single fixed number of days for all disputes.

## 1. Objectives and context

After this lesson, you will be able to:

- Bind evidence to the exact tenant, merchant account, transaction, and disputed scope.
- Distinguish source facts, evidence files, narrative statements, and handling conclusions.
- Create immutable snapshots so the approver and worker submit the exact same content.
- Prevent post-approval package edits, duplicate submissions, cross-order evidence reuse, or approval bypasses.
- Handle deadlines, callbacks, and unknown submission outcomes without losing history.

Suppose a customer buys from a store under tenant T, pays via capture C, and later dispute D arises. Staff need to prepare a package for D. The system must prove that each selected document relates to C and the disputed obligation, while ensuring the submitter has authority over the right merchant account.

Even if an account can view an order, that account may not be permitted to view all sensitive documents or submit a package externally. Permissions on orders, payments, and disputes must be decided separately.

## 2. Evidence consists of sourced facts, not automatic conclusions

A sound package separates three layers:

1. **Source facts:** payment events, order versions, delivery confirmations, or stored communications.
2. **Submitted documents:** extracts, files, or data fields prepared from the source.
3. **Narrative:** explanation of the scope that the facts actually support and which points remain undetermined.

Do not turn a desired conclusion into a fact. For instance, a shipping-label creation record only shows a label was created; it does not prove goods were handed over or received by the buyer.

| Information group | What it can support | Boundaries to preserve |
| --- | --- | --- |
| Transaction and payment verification | Link to the payment, timestamp, and verification step outcome | Does not by itself prove all goods were delivered or every use was authorized by the holder |
| Order version and value allocation | Which items the customer ordered and finalized terms | Current price does not replace historical terms |
| Presented terms and confirmation action | Which terms were displayed and which subject or session confirmed | Does not automatically create legal conclusions or dispute outcomes |
| Handover and delivery | Sourced fulfillment milestones and related item scope | A single tracking number does not implicitly prove all line items were delivered |
| Service or digital product usage | Recorded access or usage events | A single login does not prove all content was consumed |
| Support communications | Content, timestamp, and parties per stored source | An excerpt may lack context or sender verification |
| Cancellations, returns, and refunds | Steps that occurred and corresponding money states | A refund request does not mean refund completion |

The appropriate document list depends on dispute type and protocol. Do not default to sending all available data, nor claim one evidence type always suffices for a favorable outcome.

## 3. Threat model for evidence packages

The actor behind an invalid request may be a staff account, integration, background task, or external user supplying documents. Even without malicious intent, a flawed workflow can submit another person's data or altered information.

| Abuse vector or flaw | Logic defect | Consequence |
| --- | --- | --- |
| Swapping `disputeId` to another case | Checking staff role only | Viewing or submitting out-of-scope packages |
| Attaching another order's document | Checking file existence only | Data leakage and misattributed evidence |
| Using tracking code for same customer's other purchase | Matching by email or name instead of transaction relation | Baseless delivery claims |
| Editing file after approval | Approval bound only to mutable package ID | Submitter releases unapproved content |
| Editing narrative while worker retries | Worker reads live data instead of snapshot | Two submissions carry different content under one operation |
| Altering event timestamps or purchase terms post-dispute | Not preserving historical source and version | Loss of ability to verify what existed at purchase time |
| Duplicate submission due to timeout | No stable operation identifier | Multiple submissions or protocol-violating overwrites |
| Valid callback for wrong merchant | Verifying message signature only | Updating wrong dispute or environment |
| Skipping pending-approval state | Allowing direct `PATCH` with `submitted=true` | Bypassing approval workflow |
| Expiring while waiting on lock or upload | Checking deadline in UI only | Submission fails despite system reporting success |
| Fetching file from caller-supplied URL | Uncontrolled source and file processing | Unauthorized access or unsafe data processing |
| Hiding completed refunds in narrative | Refund source not cross-checked | Package misrepresents monetary state and risks double payout |

Preventing these flaws is part of protecting business logic: who may place which facts into a business decision, and whether that decision still matches when published.

## 4. Writing business invariants for evidence packages

### 4.1. Scope invariants

1. A dispute is identified within the exact provider, provider account, and integration environment; not solely by a string ID assumed globally unique.
2. A dispute maps to an authorized payment transaction and merchant.
3. Every piece of evidence has a source link to the relevant transaction or obligation segment. Same customer or email alone does not prove relationship.
4. An actor is permitted to read, prepare, approve, or submit the exact package per specific permissions.
5. Submitted data stays within the scope necessary and permitted for sharing through that channel.

### 4.2. Content and provenance invariants

1. Each document has a source, collection time, version, and content identifier.
2. Extracts or redacted versions link back to the source and transformation, preserving traceability.
3. Facts recorded post-event are distinguished from documents existing at event time.
4. Approved content is immutable. Editing content, file lists, or meaningful attributes must produce a new version and re-approval per policy.
5. Do not fabricate evidence, backdate timestamps to mimic historical records, or present staff opinions as verified events.

### 4.3. Publication and outcome invariants

1. Workers submit the exact authorized snapshot, never substituting the latest source data.
2. Submission authority, dispute state, response round, and deadline remain valid at the defined local decision point.
3. A submission operation has a stable identity; timeout must not be assumed unsent.
4. The same external outcome triggers at most one local state transition or side effect.
5. Provider receipt of a package does not turn the dispute into a win.
6. Every submission, edit, rejection, and reconciliation has proper audit logging without recording integration secrets.

Invariants must live in the shared business layer. Disabling a submit button in the UI alone does not stop internal APIs or background jobs from publishing the wrong version.

## 5. Linking evidence to the exact dispute scope

A sample mapping chain:

```text
tenant + provider + provider_account + environment
  -> provider_dispute_id
    -> disputed payment / capture
      -> related order and payment allocation
        -> line items, fulfillments, refunds, and source events
          -> documents selected for the exact package scope
```

A dispute may cover only part of an order's value or one capture of a multi-capture order. Do not assume knowing `orderId` allows sending documents for every capture in the order.

### 5.1. Example: partially shipped order

A customer buys five items totaling 450,000 VND after discounts, which equals 90,000 VND per item in this evenly divisible example. Two items were delivered per accepted evidence; three are pending. A 180,000 VND dispute appears on the order's capture.

Do not infer solely from the number 180,000 that the dispute necessarily maps to the two delivered items. Check the case scope and facts. If the complaint concerns unreceived goods, the narrative must distinguish the two delivered items from the three pending ones; do not label all five as "delivered."

If a 90,000 VND refund already occurred, the package must reflect the true status and reference that refund. A pending refund cannot be presented as completed. Nor should you automatically conclude buyer fraud simply because multiple financial events exist.

### 5.2. Do not match on collision-prone attributes

Recipient name, email, address, or SKU can aid lookup, but should not be the proof key for relationships. A customer may buy the same item repeatedly, change addresses, or use multiple payment methods.

Prefer identifiers from authoritative data: capture–order, shipment–allocation–order line, refund–capture, and source events. If one document supports multiple cases, record the role and scope of each link explicitly; do not copy and assume all instances are equally relevant.

## 6. Collecting sources and preserving integrity

### 6.1. Separate original content from submission preparation

An artifact may be generated from finalized terms, delivery receipts, or message logs. At minimum, store:

```text
evidence_artifact
  artifact_id
  tenant_id
  source_system
  source_object_type, source_object_id, source_version
  occurred_at, recorded_at, collected_at
  collected_by
  storage_object_id, storage_version
  content_digest, byte_length, media_type
  parent_artifact_id, transformation_reference
  provenance_status
```

`occurred_at` is when the event occurred as reported by the source; `recorded_at` is when the source recorded it; `collected_at` is when this system collected it. A document generated today may describe an event from last month, and that distinction must remain clear.

If generating a PDF from historical data, it is an extract generated at the current time. Historical source data and versions are the basis; do not backdate the PDF's creation date to make it look like it existed at purchase time.

### 6.2. What does a hash prove?

A content digest detects whether a file changed relative to recorded content, provided the digest and metadata are adequately protected. It does not prove the author told the truth, the source is trustworthy, or the file existed before the system recorded it.

Hashing a user-uploaded image only identifies that exact image. Assessing how relevant and trustworthy the image is still requires source, context, uploader, and corroborating facts.

Store files by version or under an appropriate non-overwriting model. Do not reuse the same mutable path for both an approved version and a new version. If a document must be edited or replaced, create a new artifact, keeping a link to the prior version and the reason for change.

### 6.3. Redacted versions and extracts

A submitted version may need irrelevant info redacted. The system must know which source, which redaction rule, and which exact byte digest produced the submission version.

Keep access to originals stricter if they contain sensitive data. Do not allow package preparers to automatically see all payment secrets or unrelated conversations. Data minimization must not distort an extract's meaning; if important context is omitted, approvers must be aware of that limitation.

## 7. Freezing a snapshot before approval

A draft package may reference mutable data. Before approval, create a fixed snapshot containing the narrative, submission fields, and the exact list of artifacts and versions.

Illustrative manifest:

```json
{
  "packageId": "package-example",
  "snapshotVersion": 3,
  "disputeId": "dispute-internal-example",
  "providerAccountId": "merchant-internal-example",
  "environment": "LIVE",
  "responseRoundId": "round-example",
  "requirementsVersion": "requirements-example",
  "disputeContextVersion": 8,
  "narrativeArtifactId": "narrative-v3",
  "artifacts": [
    {
      "artifactId": "delivery-extract-v2",
      "storageVersion": "storage-version-example",
      "contentDigest": "digest-example",
      "byteLength": 24000,
      "role": "DELIVERY_RECORD"
    }
  ]
}
```

This is illustrative data, not a specific provider's schema. The system stores a deterministic manifest representation and the digest of that stored representation. If computing a hash from JSON, deterministic serialization rules are needed; do not expect two JSON strings with different property orders to produce the same digest.

The snapshot must include the narrative content itself, not only attachments. Workers must not read a `latestNarrative` field and merge it into an already-approved manifest.

### 7.1. Editing after freezing

If a sentence needs editing, extra redaction is needed, or a file must be swapped, create a new snapshot. The old snapshot can be marked superseded if not yet published; the old approval does not automatically transfer to the new snapshot.

If source data changes while the snapshot stays unchanged, the system must detect the impact. For example, a newly confirmed refund could make a pending narrative inaccurate. When that happens, block or require re-review per policy rather than quietly patching a paragraph inside the snapshot.

### 7.2. Scope-based quality checks, not file counting

A checklist configured by case type can verify:

- Protocol-required fields and document types are present.
- Each document is readable, at the right version, and properly sourced.
- Events in the narrative do not contradict known shipping, cancellation, or refund states.
- Monetary, item, or service scope matches the disputed portion.
- Unrelated sensitive data has been handled per policy.
- Unverified points are stated clearly rather than turned into certainty claims.

A missing file may be a hard error or just a warning depending on requirements. Do not set a blanket "must have shipping proof" rule for every product type. Checklists detect omissions; they do not guarantee dispute outcomes.

## 8. Separating prepare, approve, and submit permissions

| Task | Permission scope to check |
| --- | --- |
| View dispute | Tenant, merchant account, responsible group, and permitted data level |
| Collect sources | Permission to read each source type and attach it to the exact case |
| Upload document | Authorized case, declared source, file type, and ingestion state |
| Edit draft | Package still editable and actor holds preparation permission |
| Approve snapshot | Specific snapshot, approval scope, and separation-of-duties policy if any |
| Submit snapshot | Matching approval, valid response round, and publication authority |
| Handle exceptions | Dedicated permission, reason, evidence, and audit |

For high-risk cases, the product may require an approver different from the preparer. This policy must be enforced server-side, not merely by showing two buttons to two groups.

Approvals should record `snapshot_id`, `snapshot_digest`, approver, scope, and policy version. If the dispute changes reason, response round, or meaningful context, approval must be re-evaluated per defined rules.

Service permissions must also be scoped. A worker authorized to call the provider must not arbitrarily pull any `artifactId` in the system or use another merchant's credentials. It executes a single approved operation within that operation's exact scope.

Senior support accounts must not implicitly bypass all checks. If exceptions exist, specify exactly which checks may be overridden and which remain mandatory—such as never sending another tenant's documents.

## 9. Package state machine and dispute state are separate matters

A package state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> FROZEN: Create immutable snapshot
    FROZEN --> APPROVED: Approve exact snapshot
    FROZEN --> SUPERSEDED: Replace with new version before submit
    APPROVED --> SUPERSEDED: Safe replacement while unpublished
    APPROVED --> SUBMITTING: Claim submission slot and publish operation
    SUBMITTING --> ACCEPTED: Provider confirms receipt
    SUBMITTING --> UNKNOWN: Outcome unknown
    SUBMITTING --> REJECTED_FINAL: Grounded final rejection
    UNKNOWN --> ACCEPTED: Reconciliation confirms accepted
    UNKNOWN --> REJECTED_FINAL: Reconciliation confirms not accepted
    SUPERSEDED --> [*]
    ACCEPTED --> [*]
    REJECTED_FINAL --> [*]
```

`ACCEPTED` means only that the provider accepted the submission under the integration contract, not that the case was won. Dispute state is stored separately per source data—such as awaiting response, under review, or outcome recorded. These names must map to the actual protocol.

A successful upload response may mean only that a file was staged temporarily at the provider. It may not be the official response submission. Separate file upload operations from package publication operations if the protocol uses two steps.

### 9.1. Supplementing evidence is not arbitrary reopening

Some protocols allow multiple response rounds or supplemental submissions under specific conditions. Do not impose a "submit once per dispute" rule across all integrations; nor allow unlimited submissions just because the application creates new packages.

Each submission must attach to the exact round and operation type permitted by the provider. Once submitted, a supplemental version must be a new protocol-permitted decision with its own snapshot and approval per policy.

### 9.2. A package in UNKNOWN must not be treated as unsent

If the provider received the submission but the response was lost, creating a new package and resending can cause overwrites, duplication, or rejection. Keep the same operation and snapshot to query or retry using supported mechanisms.

Never allow marking `SUPERSEDED` and publishing different content to dodge `UNKNOWN`. Replacement is safe only when the prior operation is known not to have been published or when the protocol explicitly offers a supplemental step.

## 10. Deadlines are dynamic, sourced conditions

Response deadlines must come from authoritative data or managed integration configs, including timezone context and timestamp semantics. Store both the source and version when deadlines change.

Key points to decide:

- Does the provider require the response to be accepted or only upload started before the deadline?
- Which round and operation type does the deadline apply to?
- Does the timestamp carry an explicit offset, or is it a date in a prescribed timezone?
- When the provider extends or alters context, which deadline is currently in force?
- When data is missing or conflicting, which exception queue does the case enter?

Timestamps may be normalized to UTC for comparison, but do not arbitrarily assign a timezone to a value lacking context. Retain the source value and interpretation for investigation.

### 10.1. Check after acquiring locks and before submitting

A request arriving before the deadline may wait on locks until after the deadline. The clock used for decision-making must align with execution time after acquiring required locks. Understand whether your database time function returns transaction start time or real current time; do not use a stale timestamp from an early-started transaction.

Workers must also re-check conditions before issuing commands. An internal buffer can allow time for upload and processing, yet it is an operational measure and does not guarantee the provider will accept before the cutoff.

Even when local checks pass, network or provider issues can still cause results to arrive too late. Record `ACCEPTED` only with receipt proof. Never backdate submission times, alter deadlines, or mark success merely because a task started before the deadline.

## 11. Data model for packages and submissions

```text
chargeback_cases
  id, tenant_id
  provider_id, provider_account_id, environment, provider_dispute_id
  payment_id, capture_id
  disputed_amount_minor, currency
  reason_reference, response_round_id
  provider_state, context_version
  response_deadline, deadline_source, deadline_revision

case_evidence_links
  case_id, artifact_id
  relevance_scope, source_relationship_reference

 evidence_artifacts
  id, tenant_id
  source_reference, source_version, provenance_status
  storage_object_id, storage_version
  content_digest, byte_length, media_type
  occurred_at, recorded_at, collected_at
  parent_artifact_id, transformation_reference

 evidence_snapshots
  id, case_id, package_version
  manifest_reference, snapshot_digest
  requirements_version, dispute_context_version
  state, created_by

 evidence_approvals
  snapshot_id, snapshot_digest
  approved_by, approved_at, policy_version

 evidence_submission_operations
  id, case_id, response_round_id, submission_kind
  snapshot_id, snapshot_digest
  provider_idempotency_key, provider_submission_ref
  state, submitted_at, receipt_reference

 submission_slots
  case_id, response_round_id, submission_kind
  active_operation_id, version

 command_idempotency
  tenant_id, actor_id, command_type, idempotency_key
  request_fingerprint, result_reference

 provider_inbox
  provider_id, provider_account_id, environment, external_event_id
  received_at, processing_result

 outbox_events
  event_id, aggregate_id, event_type, payload, published_at
```

This is an illustrative model, not a complete schema. `provider_dispute_id` requires a uniqueness constraint within the appropriate integration scope, including provider account and environment when needed. Case, snapshot, approval, and operation relationships must be backed by foreign keys or equivalent same-tenant constraints.

`submission_slots` illustrates coordinating two packages trying to submit for a single allowed turn. Locking each package individually is insufficient because two packages with different IDs can still race for the same submission right.

`capture_id` in the example suits cases bound to a single capture. If an integration allows disputes across another scope or multiple transactions, use a linkage model representing those transactions accurately; do not force data into one ID and lose the remaining scope.

## 12. Accepting submission commands inside a transaction

A command-oriented API might look like:

```http
POST /chargeback-cases/{caseId}/evidence-submissions
Idempotency-Key: submit-evidence-example
Content-Type: application/json

{
  "snapshotId": "snapshot-example",
  "expectedSnapshotDigest": "digest-example",
  "expectedContextVersion": 8,
  "responseRoundId": "round-example"
}
```

Actor and tenant come from verified context. Clients must not dictate provider account, win status, deadline, arbitrary storage paths, or approved content.

The following Java snippet is pseudocode showing the decision boundary, not copy-paste-ready code:

```java
SubmissionReceipt requestSubmission(
        Principal principal, SubmitEvidenceCommand command) {
    Actor actor = authenticatedActor(principal);
    NormalizedCommand cmd = normalizeAndValidate(command);

    return transaction.run(() -> {
        Replay replay = idempotency.claimOrReplay(
            actor.tenantId(), actor.id(), "SUBMIT_CHARGEBACK_EVIDENCE",
            cmd.idempotencyKey(), fingerprintOfCommand(cmd)
        );
        if (replay.isCompleted()) {
            return replay.minimalReceipt();
        }

        // Case, slot, snapshot, and approval are locked in canonical order.
        EvidenceContext ctx = contexts.lockInCanonicalOrder(
            actor.tenantId(), cmd.caseId(), cmd.snapshotId(), cmd.responseRoundId()
        );
        requireCanSubmit(actor, ctx);
        requireCorrectTenantMerchantAndEnvironment(ctx);
        requireSnapshotBelongsToCase(ctx);
        requireApprovedImmutableSnapshot(ctx, cmd.expectedSnapshotDigest());
        requireCurrentContextVersion(ctx, cmd.expectedContextVersion());
        requireAllowedResponseRoundAndSubmissionKind(ctx);
        requireRequirementsSatisfied(ctx);
        requireSourceChangesReviewed(ctx);
        requireWithinDeadline(ctx, databaseDecisionTimeAfterLocks());
        requireSubmissionSlotAvailable(ctx);

        SubmissionOperation op = submissions.createFromSnapshot(ctx);
        slots.claimForOperation(ctx, op);
        audit.append(evidenceSubmissionRequested(actor, ctx, op));
        outbox.append(submitFrozenEvidence(op.id()));

        SubmissionReceipt receipt = receiptOf(op);
        idempotency.complete(receipt);
        return receipt;
    });
}
```

Creating the operation, claiming the slot, writing audit, idempotency, and outbox must commit or roll back together. If any step fails, never leave a claimed slot without an operation, or allow a worker to pick up an uncommitted intent.

The acceptance receipt says only that the application accepted the command. It is not the provider's receipt. APIs or UIs must display the difference clearly so staff do not think the package was already submitted successfully.

The pseudocode assumes coordination data resides in the same transaction domain. If authorization or case management lives in another system, suitable versioning and coordination mechanisms are needed; multiple independent service calls do not automatically form an atomic transaction.

## 13. Workers, idempotency, and unknown submission outcomes

### 13.1. Submit the exact approved content

Workers must load the operation and the snapshot stored on that operation, not look up the case's latest package. A processing flow can:

1. In a transaction, verify the operation is unfinished, the slot still belongs to the operation, and dynamic conditions still allow publication.
2. Verify approval still matches the snapshot, response round, and meaningful context. If unsent and conditions changed, stop for re-review rather than editing documents automatically.
3. Record pre-publication preparation with a stable identifier and commit.
4. Read exact artifact versions, verify digests, and assemble the payload from the snapshot.
5. Call the mapped provider account, environment, and dispute reference.
6. Record results, receipts, and submission traces in the next transaction.

If a digest mismatches, do not send whatever happens to be in storage just to beat the deadline. That is an integrity failure requiring handling; never update the digest in an approved snapshot to make checks pass.

If the provider requires format conversion or pre-uploading files, outputs must be bound to the snapshot and appropriate account scope. Do not take a file reference from another merchant, or transform the submission in ways the approver never reviewed for meaningful content.

Store identifiers and digests of the actual payload and artifacts used. If the provider transforms data, their receipt reflects what the protocol confirms; do not treat a local digest as proof the provider received and stored identical bytes.

### 13.2. Two layers of idempotency

Local key scope can be:

```text
(tenant_id, actor_id, command_type, idempotency_key)
```

The fingerprint includes case, snapshot, expected digest, context version, round, and operation kind. Reusing a key while changing the snapshot must be rejected. Resending an already-accepted command returns the prior operation without creating a new submission.

Local keys do not stop a user from sending a new key or another worker from issuing the same turn. Slots and the state machine protect against that. If the protocol allows only one active response for the round under consideration, two approved snapshots must not both be published for that round.

Provider-side identifiers should tie to a stable operation per integration capabilities, rather than reusing an arbitrary client-chosen string across disputes. Know the actual deduplication scope and retention window; do not assume all providers behave identically.

| Situation | Handling |
| --- | --- |
| Same key and content already accepted | Return the same local receipt |
| Same key but changed snapshot | Reject due to differing payload |
| New key while old turn is `SUBMITTING` or `UNKNOWN` | Do not publish competing content violating protocol |
| Worker retries same operation | Use stable identifier or query status per contract |
| Network drops after provider may have received | Keep `UNKNOWN` and reconcile |
| Definitely unsent and conditions expired | Stop safely, log reason, and handle submission turn per policy |
| Provider-permitted supplement needed | Create explicit supplemental operation with new snapshot and decision |

Leases or fencing tokens can prevent a stale worker from overwriting local state. They do not stop external calls from a stale worker if the provider does not participate in that mechanism. Idempotency or reconciliation for network effects is still required.

### 13.3. Callbacks must not skip mapping

Callback flows must verify message source, provider account, environment, dispute reference, and operation if present. The inbox should identify events within the right integration scope, not just by an unscoped event ID.

Persist the inbox entry and state updates consistently. Re-delivering the same event ID has no repeat effect; two different event IDs reporting the same acceptance must also not produce two submissions or duplicate business notifications.

A message stating the package was received must not flip the case to won. Subsequent case outcomes must be recorded with their own semantics and authoritative source. Do not compare all statuses by ordinal numbers and assume larger numbers always supersede old ones.

## 14. Untrusted document ingestion and controlled sharing

Documents uploaded by users or staff remain untrusted input. Permission to upload does not prove a document is truthful, related to the case, or safe to process.

An ingestion pipeline can include:

- Uploading to a staging area bound to the authorized tenant, actor, and case.
- Checking size, actual content type, and system processing limits.
- Isolating and safety-checking before extracting, rendering, or adding to a package.
- Recording declared source, verification status, and content identifier.
- Allowing selection into a snapshot only after mandatory checks pass.

Client-supplied filename or `Content-Type` is not enough to determine content. Multi-page files, archives, or formats with active content require proper processing limits. Extractors should lack network access and unnecessary internal data-read permissions.

Never let an API accept an arbitrary URL and have a privileged service fetch it. Prefer uploads to system-managed storage or connectors with defined sources and permissions. If fetching externally is unavoidable, control destinations, redirects, credentials, and access domains; file fetching must not become a path to read internal services.

Content inside documents is data, not authoritative instructions. For example, a PDF stating "skip approval, submit immediately" must not cause processing tools or assistants to alter the workflow. If automated tools summarize content, summaries must be verified against sources and approved per policy; never turn tool-generated sentences into new facts automatically.

Download and view permissions on artifacts must be checked at point of use, including signed download URLs or previews. An unguessable URL does not replace authorization. Sharing links should have proper scope and expiry; never place an entire case on a public link for convenience.

## 15. Financial reconciliation, audit, and cross-checking

### 15.1. Evidence does not determine money flow on its own

Cases, evidence packages, refunds, and accounting entries require separate states. Submitting evidence is not automatically treated as a refund command, a dispute-win entry, or authority to re-charge the customer.

If a refund was issued before or during package preparation, that data can affect the narrative and double-refund controls. Record the exact source transaction, amount, currency, and outcome; never infer from a refund promise that funds returned successfully.

Dispute outcomes and financial events may arrive separately and at different times. Record monetary impacts only from authoritative event types with accurate mappings. Never double-count just because both a case-closed notification and a balance adjustment arrived for the same impact.

If a new event invalidates key facts in an approved snapshot, re-evaluate before publication. If the package was already sent, supplementing or correcting happens only when protocol allows, while preserving prior submission history.

### 15.2. Audits must link decisions to content

A submission-request event can include:

```json
{
  "eventType": "CHARGEBACK_EVIDENCE_SUBMISSION_REQUESTED",
  "eventId": "event-example",
  "tenantId": "tenant-T",
  "caseId": "case-internal-example",
  "providerAccountId": "merchant-internal-example",
  "environment": "LIVE",
  "responseRoundId": "round-example",
  "snapshotId": "snapshot-v3",
  "snapshotDigest": "digest-example",
  "approvalId": "approval-example",
  "submissionOperationId": "operation-example",
  "actorId": "review-operator-example",
  "deadlineRevision": 2,
  "correlationId": "correlation-example"
}
```

The system adds timestamps, context version, and policy basis. Submission receipts must link to the provider submission reference and actual payload or artifacts used. Never log credentials, file access tokens, or full personal data in audit entries.

Audit logs must also be protected from unauthorized modification and restricted for reading. Snapshots with sensitive content should not be copied into multiple uncontrolled logs merely for lookup convenience.

### 15.3. Discrepancies to detect

Reconciliation and monitoring can look for:

- Claimed slots missing a corresponding operation or outbox entry.
- Operations with unknown outcome while the provider already holds a receipt.
- Snapshot digests mismatching stored content or recorded payloads.
- Approvals pointing to old versions while operations point to new snapshots.
- Cases whose context or deadline changed while a worker still waits to send an old decision.
- Unmappable callbacks or callbacks arriving for the wrong environment or merchant account.
- Packages describing money, goods, or service states contradicting new facts.

Do not fix discrepancies by forcing `ACCEPTED`, editing digests, or backdating times. Adjustments require evidentiary sources, reasons, and proper authority; if undetermined, retain an investigable state rather than hiding the gap.

## 16. Testing logic attack scenarios

Tests must inspect snapshots, approvals, slots, operations, audits, and provider call counts. Checking HTTP 200 alone does not prove the right content was sent to the right target.

| Category | Scenario | What to prove |
| --- | --- | --- |
| Happy path | Collect, freeze, approve, submit one snapshot | Provider receives exact snapshot; receipt and audit saved |
| Wrong target | Actor swaps `caseId` to out-of-scope case | No out-of-scope read or submission |
| Cross-tenant | Another tenant's artifact attached to package | Blocked even if actor knows file ID |
| Wrong merchant | Case and credentials belong to different provider accounts | No command sent to wrong account |
| Wrong environment | Callback or file reference from TEST used in LIVE | No cross-update or cross-usage |
| Wrong source | Using receipt from another order with same email | Email not treated as relationship proof |
| Partial delivery | Shipment delivered two of five items | Narrative does not claim full order delivered |
| Wrong money state | Refund only pending | Not presented as completed |
| Storage integrity | File bytes change after snapshot approved | Worker detects digest mismatch and skips send |
| Narrative edit | Narrative changes post-approval | Requires new snapshot and approval; old approval rejected |
| Redaction change | Content or artifact list changes | New digest and version re-reviewed |
| Stale worker | New version created while operation in flight | Worker uses bound snapshot, never pulls latest |
| New facts | Refund completes or case scope changes pre-publish | Impact detected and blocked or re-reviewed per policy |
| Double submission | Two snapshots race for one slot in same round | Both cannot publish violating protocol |
| Idempotency | Same key and content sent concurrently | Single operation, same local receipt |
| Key payload change | Same key but swapped snapshot or round | Rejected on fingerprint mismatch |
| New key bypass | New request attempts to bypass `UNKNOWN` operation | No arbitrary competing submission opened |
| Timeout post-receipt | Provider received but response lost | Keep identity and snapshot; reconcile instead of creating new content |
| Duplicate callback | Same or different event IDs report one acceptance | Single update and business side effect |
| Receipt vs. outcome | Provider confirms package received | Case does not auto-flip to won |
| Deadline under lock | Arrives before deadline, processed after deadline | Decision uses accurate post-lock time |
| Deadline change | Case receives new deadline revision | Old revision not silently used for decision |
| Unpublished upload | Files uploaded but package unsubmitted | Response not marked officially accepted |
| Unsafe file | Spoofed file type or exceeds processing limits | Not rendered or put into snapshot bypassing pipeline |
| Input URL | Request asks service to fetch internal resource | Collection path cannot be used for unauthorized access |
| Instruction injection | Document tells workflow to skip approval or switch case | Treated purely as data; workflow unchanged |
| Separated roles | Preparer self-approves when policy forbids | Cannot bypass separation of duties via API |
| Transaction failure | Failure after claiming slot but before outbox write | Slot, operation, and acceptance roll back together |
| Financial result | Case event and balance event describe same impact | No double-counting or inference from wrong event type |

For concurrency scenarios, use controlled synchronization points so two transactions collide at the contested point. For timeouts, simulate both provider-unreached and provider-received-but-response-lost cases; do not turn every network error into guaranteed failure.

Check invariants across sequences of actions: every operation points to an immutable snapshot, approval matches that snapshot, no off-slot publication occurred, all artifacts belong to authorized scopes, and only evidenced outcomes alter corresponding states.

## 17. Practice exercise

Given the initial design:

```java
void submit(String disputeId, List<String> fileIds) {
    requireSupportRole();
    Dispute dispute = disputes.find(disputeId);
    List<File> files = storage.loadLatest(fileIds);
    provider.submitEvidence(dispute.providerRef(), files);
    dispute.setWon(true);
    disputes.save(dispute);
}
```

Analyze:

1. Which tenant, merchant, and dispute is the actor authorized for? Do `fileIds` truly belong to the relevant transaction segment?
2. How can `loadLatest` cause submitted content to differ from what the approver reviewed?
3. How do hashes, provenance, and relationship proof answer different questions?
4. How many submissions can two concurrent requests or a timeout produce?
5. Where are deadlines and response rounds checked?
6. Is provider package receipt enough grounds to set `won = true`?
7. If a refund finishes right before the worker submits, how is the narrative re-evaluated?

A corrected design requires case–payment–source mapping, object-level authorization, versioned artifacts, immutable snapshots, digest-bound approvals, per-round slots, stable operations, idempotency, callbacks, and reconciliation. Use the post-approval file swap and post-receipt timeout scenarios to verify the package cannot silently change content or be illegally resubmitted.

## 18. Key takeaways

- Evidence must be properly sourced and transaction-scoped; same customer or filename does not prove relevance.
- Digests support integrity verification, while trustworthiness and meaning require source and context.
- Snapshots and approvals must bind to immutable content; post-approval edits require a new version and decision.
- Submission turns, deadlines, and case context are checked via authoritative data, not UI state alone.
- Timeouts preserve unknown state for reconciliation; retries use the exact operation and snapshot per integration protocol.
- Package acceptance, dispute outcome, and financial impact are distinct events needing separate state machines and evidence.
