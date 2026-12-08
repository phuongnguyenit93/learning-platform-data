# Approval evidence requirements: evidence requirements for approval decisions

## 1. What must an approval decision prove?

A purchase request has an attached invoice, two clicks of the approve button, and a log line saying `APPROVED`. Afterward, the supplier's bank account is changed. The system still authorizes payout because the `approved = true` flag remains set.

The flaw is not merely a missing permission check. The approval decision was detached from the content the reviewer actually accepted. If the invoice file can also be overwritten at the same path, even reopening the record later reveals nothing about what evidence existed at approval time.

**Approval evidence requirements** are the set of rules specifying what evidence must exist, from which source, for which record version, how it is verified, and until when it remains valid for an approval decision to be accepted under business policy.

A design must answer:

- Who decided, under what authority and scope?
- Which object, version, and review round did they decide on?
- Which facts, documents, and verification results served as the basis?
- Is that evidence complete, bound to the right object, still valid, and unreplaced?
- Does the decision satisfy limits, roles, and independent-reviewer rules?
- When executing post-approval actions, does the basis being used still match that decision?

The goal is to protect business invariants against behaviors such as using forged documents, reusing stale verifications, swapping evidence post-approval, spoofing approvers, or applying one record's approval to another record.

## 2. Evidence is more than file attachments

Evidence may be structured data, reconciliation results, authentication data, or documents. Its value depends on the proposition it is used to prove.

| Evidence group | Proposition to support | Example |
|---|---|---|
| Business basis | What exact content is being approved? | Line items, quantity, unit price, tax, total, currency, payee |
| Source and verification | Do facts come from a trusted source and pass required checks? | PO matching result, goods receipt, supplier details |
| Identity and authority | Who acts and do they hold rights on this record? | Authenticated subject, assignment, limit, delegation basis |
| Decision intent | What action did the subject accept on what basis? | Approval command bound to record version and confirmed content |
| Process completeness | Are mandatory conditions and approval tiers met? | Evidence requirement check result, independent decisions |
| Traceability | Can the decision and related changes be reconstructed? | Review round, before/after versions, server timestamp, correlation ID |

An invoice can support cost reconciliation, but does not itself prove the button-clicker has approval authority. A valid login session proves identity under the active authentication mechanism, but does not prove the invoice is genuine. Two log lines do not themselves prove two independent people approved.

### 2.1. Three concepts often conflated

**Input evidence** supports decision-making: records, documents, verification results, and related facts.

**Decision records** capture who accepted or rejected, for what basis, in which review round, and against which requirements.

**Audit trails** record the timeline: record creation, basis changes, added evidence, approvals, rejections, revocations, and execution.

All three complement one another. One cannot rely solely on an "approved" audit entry lacking basis, or solely on attached files lacking a decision record.

### 2.2. Hashes, signatures, and authentication have distinct limits

| Mechanism | What it supports | What it does not prove on its own |
|---|---|---|
| Content hash | Detecting content differing from a trusted stored digest | That content is truthful or originated from the real supplier |
| Cryptographic signature | Verifying data signed with a matching key and unaltered under that scheme | That a human actually read, understood, and willingly accepted the content |
| Step-up authentication | Raising confidence in the acting subject within a context | That the record is business-valid or the subject holds object rights |
| Tamper-resistant storage | Reducing unauthorized alteration or erasure within its protection boundary | That initially written data was correct |

Do not assume every approval requires cryptographic signatures. Assurance levels must match risk and policy. Nor should one claim that adding a hash or OTP establishes non-repudiation under all circumstances.

## 3. Defining evidence requirements via explicit policy

Before writing code, turn "must have sufficient supporting documents" into verifiable conditions.

Example internal policy for a purchase request:

| Condition | Mandatory evidence or check |
|---|---|
| Every request | Versioned purchase basis; server-computed total; identifiable supplier |
| Goods received | Receipt reference matching line items and quantities to reconcile |
| Amount above defined threshold | Sufficient approval roles and independent reviewers per policy |
| Receiving bank account changed | Verification result for the exact new account from an authorized process |
| Delegated approval | Valid delegation record matching action, scope, limit, and time window |
| High-risk action | Step-up authentication evidence bound to the intent to confirm if policy requires |

This is a design illustration, not a default requirement for all organizations.

### 3.1. Each requirement needs full semantics

A requirement should specify:

1. When it applies: record type, amount range, item category, type of change, or risk level.
2. Proposition to prove: goods received, account verified, approver holds sufficient limit.
3. Accepted source types and how sources bind to the object.
4. Completeness, matching, and freshness conditions.
5. Which actor or component may verify the requirement.
6. Whether it is checked at submission, approval, execution, or multiple points.
7. Rules when missing, expired, revoked, or unverifiable.

For instance, "has a PDF file" is too weak. "Has an invoice belonging to the record's supplier, reconciled on reference number, currency, and total per defined rules, referencing an immutable stored content version" carries clear business meaning.

### 3.2. Satisfied prerequisites do not replace an approval decision

A validator reporting `REQUIREMENTS_MET` only proves configured conditions hold for the input data. It does not itself grant approval rights or replace acceptance by an accountable person.

Conversely, an authorized person clicking approve does not allow the system to skip mandatory requirements. The proper flow requires authority, sufficient basis, decision intent, and state-transition conditions.

If business rules allow waiving a requirement, model exceptions explicitly: who may grant waivers, scope, reason, expiration, and compensating evidence. Never let an approver pass `evidenceRequired = false` in a request or use free-text notes to silently disable checks.

## 4. Binding evidence to an immutable basis package

One design pattern is creating an **approval basis package** containing the business snapshot, evidence manifest, and applicable requirement references. Once packaged for review, those components are not overwritten in place.

```mermaid
flowchart TD
    A[Business snapshot] --> D[Frozen approval basis]
    B[Immutable artifact versions] --> C[Evidence manifest]
    C --> D
    D --> F[Evidence evaluation]
    E[Requirement set] --> F
    F --> H[Approval decision]
    G[Actor and authority context] --> H
    H --> I[Quorum evaluation]
    I --> J[Approval result]
    J --> K[Execution with current guards]
```

### 4.1. What should the business snapshot contain?

The snapshot must cover data whose modification could alter the decision, such as:

- Tenant, record ID, requester, and cost center.
- Line items, quantities, unit prices, discounts, taxes, and total amount.
- Currency and relevant calculation/rounding rules.
- Supplier, payee, and receiving account reference when part of the approval basis.
- Purpose, expense type, or attributes used to select policy.

Do not hash only the `total` field and allow editing supplier or bank account while treating the basis as unchanged.

### 4.2. The manifest must identify exact evidence versions

A manifest can reference each artifact by:

```json
{
  "basisPackageId": "basis-812",
  "requestId": "purchase-1042",
  "approvalRoundId": "round-4",
  "basisRevision": 7,
  "requirementSetId": "purchase-evidence",
  "requirementSetVersion": 3,
  "artifacts": [
    {
      "evidenceId": "ev-91",
      "objectVersionId": "object-version-6",
      "contentSha256": "<server-computed-digest>",
      "verificationRecordId": "verification-55",
      "purpose": "SUPPLIER_INVOICE"
    }
  ]
}
```

Values illustrate structure only. A temporary download URL is not a durable identifier for evidence. A filename like `invoice.pdf` likewise does not guarantee subsequent reads see identical content.

`verificationRecordId` should point to a version-specific verification result rather than a mutable row that can flip from "failed" to "passed" and retroactively alter the meaning of past decisions.

### 4.3. Basis package digest

If digests are used, the server must compute them over a defined canonical representation covering the snapshot and relevant version/digest references. Specify formatting for monetary numbers, element ordering, strings, optional fields, and schema version.

Sort an array only if its order carries no business meaning. Never let two semantically equivalent serializations produce uncontrolled results, nor accidentally omit meaningful fields from hashed data.

A digest sent by a client can only be checked against the server-side package. The server must never accept an arbitrary digest and treat it as proof that the underlying content was verified.

## 5. Provenance, verification, and freshness of evidence

### 5.1. Upload source does not equal issuing source

An employee uploading an invoice does not prove the supplier issued it. Uploader-supplied metadata such as `issuer`, `verifiedBy`, or `issuedAt` must be separated from facts provided by an authenticated source or recorded by a verification workflow.

Depending on the requirement, the system may reconcile data against supplier records, purchase orders, receipts, or authorized integration results. Results must retain source references, methods, and verifier versions sufficient to explain the decision.

A file safe to open is not necessarily business-valid. Malware scanning, successful OCR parsing, and invoice reconciliation are three distinct checks; never collapse them into a single `verified` flag implying all three.

### 5.2. Evidence must match object and purpose

A bank account verification result for supplier A must not be used for B. Results for an old account do not apply to a new account. A step-up authentication for changing an email does not authorize a payout.

At minimum, validate the bindings required by the requirement:

```text
tenant + object + evidence type + purpose
+ verified version or attributes
```

For legitimately shared data, maintain explicit sharing models and permissions; never cross tenant boundaries merely because an evidence ID exists.

### 5.3. Freshness depends on evidence type

Do not apply one uniform TTL across all documents. A historical invoice and an active delegation have different time-evaluation rules.

Distinguish these timestamps:

- `sourceOccurredAt` or when the document was issued.
- `receivedAt`: when the system received the data.
- `verifiedAt`: when checks ran.
- `validUntil`: expiration limit if specified by requirement.
- `decisionAt`: when the system recorded the decision.

Client-asserted timestamps do not prove evidence remains valid. Nor may the upload timestamp of an old document be treated as its issue date.

Requirements must specify whether validity is needed at approval, at execution, or both. Evidence expiring later does not erase the fact that it was valid when previously used; however, it can block an unexecuted action if policy mandates re-checking.

### 5.4. Inability to verify is not a pass

When a verification service fails, a document is unprocessed, or a source is revoked, the system must reflect an insufficient-basis or manual-handling state. Never turn exceptions into `true` to avoid blocking users.

Slow checks should run prior to the decision-writing transaction, producing versioned and scoped results. The decision transaction then verifies the exact result, expiration, and required state; never hold database locks across lengthy file parsing or network calls.

## 6. Evidence of the approver and independence

A decision must bind to the server-authenticated subject, never taking `approvedBy`, role, or limit from the request body.

Recorded context may include:

- Acting identity, tenant, and subject type: human user or service identity.
- Assignment or relationship authorizing handling of the record.
- Action permission, limits, and scope effective at decision time.
- Delegation basis if applicable, covering both actual actor and represented principal.
- Step-up authentication reference if required by policy, with corresponding scope and time limit.

Recording authority at approval time serves traceability. It does not mean an old token or authority snapshot remains valid indefinitely to authorize new actions.

### 6.1. No self-approval and no double-counting

If policy forbids self-approval, checking a generic role like `APPROVER` is insufficient. Evaluate the actor's relationship to the record and any representation/delegation context so delegation cannot become a self-approval bypass.

When two independent people are required, two requests or two decision rows do not suffice. Two distinct accounts are likewise not guaranteed to be two distinct people. The system needs a trusted approver identity under the org model, or must acknowledge its identity-resolution limits.

In a model with centrally managed `reviewerIdentityId`, a round can forbid counting the same identity twice. Other rules such as role, tier, and separation of duties still require separate checks.

Independence cannot be inferred merely from two IPs or two browsers. Those signals aid anomaly detection, not replace business rules and identity data.

### 6.2. Meeting headcount does not guarantee meeting quorum

Suppose policy requires one budget manager and one finance member. Two budget managers cannot substitute for those two roles, even if `COUNT(approvals) = 2`.

Quorum must evaluate simultaneously:

```text
exact review round
AND exact basis package
AND accepted decisions
AND sufficient independent identities
AND required roles/tiers/limits per policy
AND no active blocking condition
```

Handling of rejections, decision withdrawals, or change requests must also be defined. Never count every historical row labeled `APPROVE`, including superseded rows or rows from prior rounds.

## 7. Evidence lifecycle and decision validity

### 7.1. From intake to eligibility for use

An artifact lifecycle may include intake, quarantine/processing, verification, acceptance, or rejection. When new findings emerge, evidence may be marked revoked via a new event or record.

Successful upload must not be treated as ready for approval. File presence, content-safety checks, and business checks need distinct states if all participate in requirements.

Publish an artifact for attachment to a basis package only after content is durably stored and required attributes are resolved. With separate object storage and databases, handle incomplete uploads, orphan records, and reference reconciliation; database transactions do not span object storage.

### 7.2. Basis changes after decisions exist

Suppose reviewers accepted `basis-812`, covering total amount and manifest version 3. If a replacement invoice is added or the receiving account changes, that package must not be mutated in place while keeping prior decisions valid.

A straightforward pattern is:

1. Create a new business revision or manifest when basis-affecting content changes.
2. Freeze it into a new basis package.
3. Open a new review round when policy requires re-approval.
4. Keep old decisions in history, marking them uncounted for the new round.

If business rules allow carrying over partial decisions after a change, model the exact scope covered by each decision and dependency rules. Never silently assume a "seemingly minor" edit inherits all prior approvals.

### 7.3. Policy changes and evidence revocation

Record the requirement-set version applied to each review round. When policy changes mid-flight, the organization may finish under the old set, require supplemental checks, or restart the round depending on change type and defined rules.

Never mix votes evaluated under old and new requirement sets without establishing they satisfy the same acceptance criteria. Emergency revocations or current-authority rules must also not be bypassed merely because an old workflow version was pinned.

If evidence is found fraudulent or untrustworthy, record the revocation and identify affected decisions and actions. Unexecuted steps may need blocking and review; already executed steps may require investigation or remediation workflows. Never delete history to pretend the evidence was never used.

## 8. Enforcing evidence checks inside the decision transaction

A new approval flow typically needs to:

1. Authenticate the caller and validate command structure.
2. Load the record/round with appropriate concurrency control.
3. Verify current object-level permission.
4. Match version, review round, and basis package confirmed by the user.
5. Evaluate the requirement set using the exact snapshot and referenced verification results.
6. Persist the evaluation report, decision, and quorum result.
7. Update progress, audit, and events atomically within the same transaction.

### 8.1. Java illustration at the application layer

The example below illustrates service contracts, not a complete application. The idempotency branch has already determined this is a **new command**; dependencies are application-implemented components.

```java
record ApproveCommand(
        long expectedVersion,
        UUID basisPackageId,
        String presentedBasisDigest,
        String note) {}

ApprovalResult approve(UUID requestId, ApproveCommand command) {
    Actor actor = identity.requireAuthenticatedActor();
    validateInput(command);

    return transactions.required(() -> {
        PurchaseRequest request = requests
                .lockByTenantAndId(actor.tenantId(), requestId)
                .orElseThrow(NotFound::new);

        ApprovalRound round = rounds.requireOpenFor(request);
        approvalPolicy.requireCurrentPermission(actor, request, round);

        if (request.version() != command.expectedVersion()) {
            throw new Conflict("STALE_REQUEST_VERSION");
        }

        ApprovalBasis basis = bases.requireFrozen(round.basisPackageId());
        if (!basis.id().equals(command.basisPackageId())
                || !basis.digest().equals(command.presentedBasisDigest())) {
            throw new Conflict("APPROVAL_BASIS_CHANGED");
        }

        EffectiveRequirements rules = requirements.resolveFor(round);
        EvidenceReport report = evidence.evaluate(
                basis, rules, clock.instant());

        if (!report.requirementsMet()) {
            throw new RuleViolation("APPROVAL_EVIDENCE_INSUFFICIENT");
        }

        reports.append(report);
        decisions.appendUniqueApproval(
                actor, request, round, basis, report, command.note());

        QuorumResult quorum = quorumPolicy.evaluate(
                round, basis, rules, decisions.acceptedFor(round.id()));

        ApprovalResult result = requests.advanceReview(
                request, round, basis, quorum, command.expectedVersion());

        audit.appendDecision(actor, request, round, basis, report, result);
        outbox.appendReviewProgressed(request, round, result);
        return result;
    });
}
```

Key contracts:

- `requireOpenFor` verifies both record and round states; never reopen a closed round to accept more votes.
- `requireCurrentPermission` verifies tenant, scope, separation of duties, limits, and required delegations.
- `requireFrozen` returns only a ready immutable package belonging to the right record and round.
- `resolveFor` returns a versioned requirement set per the system's policy-transition rules; mandatory current rules must not be silently skipped.
- `evaluate` verifies manifest, object links, verification results, expirations, and requirement conditions; the report preserves the exact references used.
- `appendUniqueApproval` prevents the same identity from counting multiple times against policy.
- `advanceReview` checks update predicates and increments version even when receiving a single vote short of quorum; never mark `APPROVED` while conditions remain unmet.
- Mandatory writes share the transaction and roll back on failure. If outbox emits only progress notifications, that event must not itself confer execution rights.

`presentedBasisDigest` detects when the user confirmed a version different from what the server is processing. It does not prove they read or understood the content. Confirmation semantics come from the action contract and protected context, not merely a hash string in the request.

### 8.2. Constraints and conditional updates

In a model where one identity may record only one valid decision per round, an appropriate constraint can be used, such as:

```sql
UNIQUE (tenant_id, approval_round_id, reviewer_identity_id)
```

If there are multiple steps or sequential decision amendments, schema and effective-record rules must match that model. Even when constrained per step, quorum must still check independence across roles where policy requires distinct individuals.

When conditions are met, the outcome update can enforce:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_basis_package_id = :checked_basis_package_id,
    approved_round_id = :checked_round_id,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'IN_REVIEW'
  AND current_round_id = :checked_round_id
  AND current_basis_package_id = :checked_basis_package_id
  AND version = :expected_version;
```

Verify the updated row count. This statement does not itself compute quorum or verify evidence; those conditions must be validated against protected data within the same design.

### 8.3. Closing time-of-check to time-of-use gaps

Freezing the basis prevents edits to the package's own content, but does not automatically protect all other data. Evidence can be revoked or approval authority altered while a transaction is running.

If consistency requirements dictate such changes block an in-flight commit, revocation and decision paths must share the same locking protocol or synchronously checked versions. Simply re-reading state once before updating can still leave a gap.

For external verification sources, local transactions do not freeze those sources. Define evaluation timing, acceptance windows, and revocation/reconciliation notifications matching the assurance actually achieved.

## 9. Review experience and evidence of intent

The UI should make clear to reviewers what they are accepting:

- Record, total amount, currency, payee, and material changes.
- Basis version and review round currently viewed.
- Relevant documents and check results, clearly flagging missing or incomplete items.
- What effect the action has and any required reason input.

Never use the UI as a substitute for server checks. Conversely, correct server checks do not excuse a screen that obscures material changes and tricks reviewers into accidental approvals.

### 9.1. Viewing session must bind to decision version

If the record changes after a reviewer opens the page, the approve command must detect that version or digest no longer matches. Never automatically migrate the reviewer onto the new package and record them as having accepted it.

A log entry of "opened file" or "scrolled to bottom" only records UI telemetry per collection mechanism. It does not prove comprehension and does not replace evidence quality requirements.

### 9.2. Step-up authentication must be scoped

If policy mandates step-up authentication, evidence must bind to subject, purpose, expiration, and required transaction basis. Never treat a contextless `mfaPassed = true` flag as sufficient for subsequent approvals.

A validly signed assertion issued for a different object, amount, or purpose still fails current decision requirements. One-time assertion consumption, if used, must participate consistently with command persistence and idempotency.

### 9.3. Retrying commands does not create extra independent evidence

Clients may retry after losing a response. Idempotency must return the exact prior result for the same command per current result-viewing permissions, rather than adding a new vote.

Same key with altered content must be detected. Different keys from the same reviewer/round must likewise not count as an extra person. Idempotency protects command retries; business constraints and quorum protect decision semantics.

## 10. From approval to execution

An approval result is not a blanket permit for arbitrary later actions. When creating orders, disbursing funds, or paying out, the system must verify which decision authorizes execution and which basis it covers.

Example prior to initiating payout:

```text
exact record and tenant
AND approval outcome satisfies policy
AND approvedBasisPackageId matches basis used for payout
AND payee, amount, and currency match approved basis
AND mandatory current conditions still hold
AND no conflicting operation or fulfilled obligation exists
```

Never check `state == APPROVED` alone. If the receiving bank account was altered outside controlled paths, that status may no longer prove the impending action was authorized.

### 10.1. Evidence at approval time vs. execution time

Some requirements only need to hold when recording a decision. Others must be re-verified when the action executes, such as active recipient status or ongoing validity of a policy-mandated condition.

Document the distinction explicitly to avoid two mistakes:

- Skipping current checks by citing an old approval.
- Automatically erasing the historical meaning of every approval merely because time passed.

If an external action has already been initiated, later evidence expiration does not permit forgetting the pending operation or freely starting a new one. Resolve the outcome and, if needed, compensate via a separate workflow.

### 10.2. Never use audit logs as execution commands

An `ApprovalRecorded` event or audit row should not automatically be treated by consumers as "disburse funds". Consumers need clear event contracts, authorized sources, and state/basis verification.

For external side effects, maintain durable operations, outbox/inbox or equivalent patterns, and idempotency. Complete evidence does not prevent double payouts if the execution layer fails to control retries and concurrency.

## 11. Storage, integrity, access, and retention

### 11.1. Disallow content overwrite under the same identifier

Files in a manifest used for approval must be referenced via immutable content versions or equivalent. When replacing a file, create a new artifact/version and apply basis-change rules rather than overwriting prior content.

Hashes must be computed or verified from actual content along a trusted processing path. Never merely store a client-supplied hash and treat content as verified.

If a stored object is missing or mismatches its digest, alert and handle per verifiability/availability policy. Never silently drop the requirement or upload a new file with the same name to fake history.

### 11.2. Protecting both data and integrity references

Storing hashes in the same place where an attacker can alter both files and hashes offers weak protection against that attacker. If the threat model includes storage administrators or users with database write privileges, evaluate stronger independent controls: separated permissions, append/immutability-restricted storage, verification replicas, or appropriate signing/anchoring mechanisms.

A hash chain helps detect tampering given a trusted anchor; if an attacker can rewrite the entire chain and root unobserved, the chain structure alone does not solve the problem.

### 11.3. Access to evidence may be narrower than access to the record

Documents may contain sensitive supplier or employee details. Never assume anyone viewing a total amount line may download every raw file.

Downloads require authorization checks against both the evidence and linked object. When using time-limited URLs, restrict scope and lifetime appropriately; never turn public buckets or unguessable URLs into an authorization mechanism.

Separate permissions for uploading, verifying, approving, editing policy, and administering storage as risk warrants. Someone adding documents should not be able to self-mark `businessVerified = true` solely because they can upload.

### 11.4. Retain enough to verify, do not collect endlessly

Retention periods and disposal methods must follow policies applicable to the data type. No single retention period fits all record types.

Coordinate artifact deletion with manifests and decisions that must still be retained. Purging files "no longer visible on the current screen" can destroy the basis of older review rounds.

If parts of data are intentionally purged per policy, clearly reflect remaining verifiability and disposal trails. Do not keep claiming full decision reconstructability after required evidence has been destroyed.

## 12. Evaluation reports and explainable audits

An evidence check report should state what satisfied each requirement, rather than just returning a `complete = true` flag.

Useful fields include:

- Requirement-set identifier and version.
- Basis package, manifest/digest, and review round evaluated.
- Which requirements applied and which evidence/verification results were used.
- Outcome: met, missing, mismatched, expired, revoked, or unverifiable.
- Evaluation timestamp, evaluator version, and any approved exceptions.

Retain the report alongside the decision so future evaluator updates do not silently rewrite past reasoning. A fresh evaluation may yield a different outcome and should be recorded as a new event.

Successful decision audits should link actor, basis, report, quorum, and before/after versions. Never log credentials, auth tokens, or full sensitive files just as "evidence".

Rejection audits require an appropriate separate mechanism: if inserted into a transaction that rolls back due to missing rights or evidence, the rejection record may also disappear. Logging failures must never become a reason to permit approvals.

Error details returned to users must respect scope. Authorized handlers can be told which requirement is missing, without leaking document details of another tenant's records to explain why access was denied.

## 13. Testing evidence abuse scenarios

### 13.1. Scenario matrix

| Scenario | Expected outcome |
|---|---|
| Body sends fake `evidenceComplete = true` or `verifiedBy` | Never replaces server-side evaluation results |
| Correct file count but wrong type or wrong object | Fails corresponding requirement |
| File safely opens but lacks business reconciliation | Not treated as business-verified |
| Client-supplied hash mismatches actual content | Rejects artifact usage per policy |
| Overwriting file content at same path post-approval | Cannot alter used version or triggers integrity mismatch detection |
| Evidence ID belongs to another tenant/record | Cannot access or use out-of-scope basis |
| Evidence for old bank account used for new payee | Fails requirement for new account |
| Expired document re-uploaded to get fresh `receivedAt` | Does not artificially refresh source validity |
| Step-up authentication issued for another purpose | Fails current approval action requirement |
| Same person sends two commands or uses two accounts linked to one identity | Not counted as two independent people against policy |
| Two people with the same role when two distinct roles are required | Quorum not met |
| Requester self-approves via delegation | Blocked by separation-of-duties rules |
| Adding evidence or changing amount after first vote | Creates new basis/round or properly invalidates dependent decisions |
| Mixing votes across two bases or rounds | Fails quorum for current round |
| Retrying command after timeout | Returns appropriate result, adds no independent vote |
| Revoking evidence or authority concurrently with decision | Behavior matches consistency guarantees and revocation order |
| Policy changes while record is pending | Applies exact transition rules; never mixes conditions arbitrarily |
| Evidence sufficient but mandatory audit/outbox update fails | No partial commit violating transaction contract |
| Approved, then payee changed via admin/import path | Old approval cannot execute against new basis |
| Stored evidence missing while manifest remains | Detected/handled per policy; not silently treated as intact |

### 13.2. Checking both data and side effects

For rejected commands, confirm no new valid decision exists, quorum did not increase, status did not switch to approved, and no unintended execution operations were created. Error responses alone do not prove a transaction did not partially commit.

For successful commands, verify the decision references the right basis package, report, identity, and round. Then test modifying data via other APIs, imports, background jobs, and admin paths to confirm no edit path breaks that binding.

### 13.3. Concurrency and lifecycle testing

High-value tests include:

1. Two reviewers approving the same version concurrently with altering basis or closing the round.
2. Retrying the same command right after commit before receiving the response.
3. Verification revocation job running while a decision is being evaluated.
4. Purging object storage while an artifact is still referenced by an old manifest.
5. Restoring data from backup and verifying links between artifacts, manifests, reports, and decisions.

For locks, versions, and constraints, test against the deployment database type. Mock repositories do not prove uniqueness constraints or real commit ordering.

Do not test simply by counting calls to a function named `validateEvidence`. What must be proven is that an approval cannot be recorded or used when policy-required basis is missing.

## 14. Self-review checklist for evidence requirements

Before deploying an approval type, write explicit answers to the following:

1. Which business proposition does each requirement prove, and when does it apply?
2. What are the source, verification method, and assurance level of each piece of evidence?
3. Does the snapshot fully cover amount, payee, and attributes capable of changing the decision?
4. Does the manifest reference immutable versions rather than mutable filenames or URLs?
5. Is evidence bound to the right tenant, object, purpose, revision, and time window?
6. Does the approver hold proper permission, limit, role, and required independence?
7. How are basis edits, policy changes, evidence revocations, and retries handled?
8. Do post-approval actions verify the accepted basis and check necessary current conditions?
9. Can decisions be reconstructed from retained data with actual access controls and verifiability?

A trustworthy decision requires more than an `APPROVED` status and a few attachments. It demands a verifiable link between an authorized person, decision intent, versioned basis, applicable requirements, and permitted execution action. That link must hold under edits, retries, authority changes, and concurrent processing.
