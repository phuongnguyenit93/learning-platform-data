# Valid State Set

## 1. One Valid Status Value Does Not Make the Whole Object Valid

A purchase request with `status = APPROVED` but no approval decision is a suspect state. The name `APPROVED` may belong to a supported enum, the JSON may be well-typed, and the row may have saved cleanly, yet the object still lacks business substantiation.

Similarly:

- A cancelled order still has an active fulfillment job.
- An approval decision is bound to version 4 while current content is version 5.
- A request in tenant A references a decision belonging to tenant B.
- A rejected state holds a decision whose outcome is approve.
- An incomplete draft is forced to satisfy every rule intended for submitted requests.

The **valid state set** is the set of data configurations accepted by the business model within a defined scope and set of conditions.

Within the **Domain State** chapter, this topic helps answer: "What is an object allowed to look like at the moment the system observes or commits it?"

The goal is to clarify permitted configurations, represent them accurately, and prevent meaningless combinations from entering processing paths.

## 2. State Is the Entire Data Configuration

In many systems, the word "state" is used in two senses:

1. **Lifecycle label:** `DRAFT`, `SUBMITTED`, `APPROVED`.
2. **Full state:** lifecycle label together with required data, relationships, and evidence.

Conceptual example:

```text
RequestState = (
    tenantId,
    requestId,
    createdBy,
    businessVersion,
    status,
    content,
    currentSubmission,
    currentDecision,
    cancellation
)
```

The set of labels may be finite. The set of full states is usually huge, because amounts, line items, identifiers, and versions take many distinct values.

Therefore, "defining the valid set" rarely means enumerating every individual object. We define predicates that every member of the set must satisfy.

### 2.1. Predicate Representation

Let `S_struct` be the set of configurations representable by the schema or data types. A model can write:

```text
S_valid = {
    s in S_struct
    | commonRules(s)
      AND rulesForStatus(s)
      AND evidenceRelationsHold(s)
}
```

Where:

- `commonRules`: shared conditions, such as valid identifiers/scopes and numeric ranges.
- `rulesForStatus`: requirements specific to each status.
- `evidenceRelationsHold`: valid relationships across object, submission, version, and decision.

Conditions depending on authoritative sources or history must have corresponding verification mechanisms. A local field-validation helper does not by itself prove every part of the definition.

## 3. Four Concepts to Keep Separate

| Concept | Question | Example |
|---|---|---|
| Supported label set | Does this status belong to the system's vocabulary? | `APPROVED` is supported; `AUTO_SUPER_APPROVED` is not. |
| Valid state | Is the current configuration complete and consistent? | Approved must have a decision matching submission and version. |
| Reachable state | Is there a permitted path from an initial state that produces it? | Must submit for review before an approval decision can exist. |
| Currently permitted action | May this actor perform this action right now? | Only an authorized reviewer may approve a pending submission. |

A snapshot may pass structural shape checks yet have been created by a write path bypassing approval. In that case, shape checks do not prove holistic validity of origin or history.

If all transitions are properly controlled, we want:

```text
S_initial is in S_valid.

For every permitted transition:
  s is in S_valid
  and guard(s, actor, command, context) passes
  ⇒ apply(s, command) is in S_valid.
```

This is a design and testing requirement. It does not become true automatically just because an enum or state diagram exists.

### 3.1. Valid State Does Not Imply Permission to Mutate

An `APPROVED` request may be completely valid, yet an employee lacking authority over that unit still cannot modify it.

Conversely, a request rejected because the actor lacked permission does not prove the stored object's data is corrupted.

### 3.2. Terminal States Still Have Data Conditions

`CANCELLED` does not mean "skip all checks." It still requires tenant, identifier, cancellation basis, and proper historical relationships.

## 4. Scope of the Illustrative Model

Consider a purchase request review workflow. This lesson's scope stops at the approval decision; ordering, payment, and delivery have their own models.

Labels:

```text
DRAFT
SUBMITTED
APPROVED
REJECTED
CANCELLED
```

Illustrative policy:

- A draft may not yet have enough content to submit.
- A submitted request must be complete and have a current submission.
- A decision must belong to the right tenant, request, submission, and content version.
- The decision-maker in this model must differ from the creator and hold corresponding authority at decision time.
- Material content edits after approval return the request to draft and invalidate the current decision link.
- Only drafts or pending submissions may be cancelled directly.
- History of submissions, approvals, rejections, and cancellations is preserved separately per model.
- Cancellation ends this workflow; there is no direct reopen command.

A reference diagram:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit request
    SUBMITTED --> APPROVED: Approve with valid authority and content
    SUBMITTED --> REJECTED: Valid rejection
    SUBMITTED --> DRAFT: Withdraw
    APPROVED --> DRAFT: Material edit, invalidate old approval
    REJECTED --> DRAFT: Prepare again
    DRAFT --> CANCELLED: Cancel
    SUBMITTED --> CANCELLED: Cancel
```

Edges show only intended paths. Data conditions and permissions must be enforced for every edge.

If the business truly needs post-approval cancellation or handling of already-placed orders, add corresponding operations/states. Never use the current `CANCELLED` state to silently discard obligations outside the model's scope.

## 5. Common Conditions and Per-State Conditions

### 5.1. Common Conditions

Examples of conditions applying to all states:

- The request belongs to a validly established tenant.
- Identifiers and creator are valid per schema.
- `businessVersion` is positive.
- Existing line items have positive quantities and monetary amounts within allowed ranges.
- Current references do not point across tenants/objects.
- Server-only fields cannot be overwritten by clients.
- Evidence has a controlled creation source.

A draft may lack a supplier or selected currency. That does not permit negative quantities or an approval decision belonging to a different request.

### 5.2. Subset Table by Label

| Label | Current Submission | Current Decision | Cancellation Basis | Content |
|---|---|---|---|---|
| `DRAFT` | None | None | None | May be incomplete for submission; still satisfies common conditions. |
| `SUBMITTED` | Required | None | None | Complete per submission policy; matches submitted version. |
| `APPROVED` | Required | `APPROVE` outcome | None | Matches approved content and submission. |
| `REJECTED` | Required | `REJECT` outcome | None | Matches rejected content and submission. |
| `CANCELLED` | May exist if cancelled from `SUBMITTED` | None | Required | Retains content at cancellation time; may be incomplete if cancelled from `DRAFT`. |

Each row defines a subset of `S_valid`. In this model, the label partitions the subsets distinctly.

### 5.3. History Differs from Current Links

A request returned to `DRAFT` may still have old approvals in history. The rule "no current decision" does not require deleting that history.

Distinguish:

```text
currentDecision
decisionHistory
```

On a material edit:

```text
businessVersion increments.
currentSubmission is cleared/invalidated per workflow.
currentDecision is cleared/invalidated per workflow.
status becomes DRAFT.
History remains preserved.
```

Changes defining the new state must apply consistently so no request can observe or commit new content while still bound to an old approval.

## 6. Required Evidence Relationships

An `APPROVE` decision is not just the approver's ID.

Example:

```text
Decision
  decisionId
  tenantId
  requestId
  submissionId
  businessVersion
  outcome
  reviewerId
  policyVersion
  decidedAt
```

For `APPROVED`, the corresponding relationships are needed:

```text
decision.outcome == APPROVE

decision.tenantId == request.tenantId
decision.requestId == request.id

decision.submissionId == currentSubmission.id

decision.businessVersion == currentSubmission.businessVersion
decision.businessVersion == request.businessVersion

decision.reviewerId != request.createdBy
```

Beyond data relationships, the decision creation path must ensure the reviewer held authority per policy and object scope at decision time.

### 6.1. Why Both Submission ID and Business Version Are Needed

A request may be withdrawn and resubmitted without changing its content. Two submissions can share the same business version yet be two separate review rounds.

If only the version is checked, a decision from an earlier submission might accidentally attach to the current submission.

A submission identifier, review round, or equivalent mechanism distinguishes this semantic. Pick field names fitting your model, but never assume one version number solves every lifecycle nuance.

### 6.2. Valid Relationships Alone Do Not Prove Valid Provenance

A payload could populate matching IDs across every field. If clients are allowed to create decisions or pick reviewers themselves, those relationships still are not enough.

Validity must rest on all of:

```text
valid structure
+ valid relationships
+ authoritative creation source
+ protected creation workflow
```

This is why state validation must coordinate with authorization and data write paths.

## 7. Representing State So Invalid Combinations Are Hard to Construct

### 7.1. Avoid Multiple Flags Representing the Same Axis

If five mutually exclusive states are represented by five boolean flags, the schema permits 32 flag combinations. Only the five combinations with exactly one flag set match the intended meaning "in one of the five states."

Combinations like "both under review and cancelled" appear because the representation allows them to exist.

An enum solves the mutually exclusive label axis. It still needs the right accompanying data for each case.

### 7.2. Use Variants Carrying Their Own Data

One approach in Java is representing variants with a sealed interface and records:

```java
// Illustrative structure; Ref/Decision types below are domain abstractions.
sealed interface ReviewState {
    record Draft() implements ReviewState {}

    record Submitted(SubmissionRef submission) implements ReviewState {
        public Submitted {
            java.util.Objects.requireNonNull(submission);
        }
    }

    record Approved(
        SubmissionRef submission,
        ApprovalDecision approval
    ) implements ReviewState {
        public Approved {
            java.util.Objects.requireNonNull(submission);
            java.util.Objects.requireNonNull(approval);
            if (!approval.appliesTo(submission)) {
                throw new IllegalArgumentException("Approval scope mismatch");
            }
        }
    }

    record Rejected(
        SubmissionRef submission,
        RejectionDecision rejection
    ) implements ReviewState {
        public Rejected {
            java.util.Objects.requireNonNull(submission);
            java.util.Objects.requireNonNull(rejection);
            if (!rejection.appliesTo(submission)) {
                throw new IllegalArgumentException("Rejection scope mismatch");
            }
        }
    }

    record Cancelled(CancellationRef cancellation) implements ReviewState {
        public Cancelled {
            java.util.Objects.requireNonNull(cancellation);
        }
    }
}
```

Key idea:

- You cannot construct `Approved` without supplying a decision.
- The `ApprovalDecision` type distinguishes an approval decision from a rejection decision.
- `appliesTo` must match tenant, request, submission, and business version.
- Cancellation evidence can record whether cancellation happened from draft or a specific submission.

Reference types also need controlled value domains and creation sources. A wrapper holding a UUID does not prove the UUID belongs to the right object.

### 7.3. Types Do Not Replace All Guarantees

The example above does not by itself verify:

- Whether the decision exists in an authoritative store.
- Whether the reviewer held authority when creating the decision.
- Whether the state matches the parent aggregate and current content.
- Whether the request is being concurrently modified.
- Whether every ORM/deserialization path follows the object construction workflow.

The aggregate or application service must still verify relationships against real context. Types reduce representable invalid combinations; they do not grant business authority on their own.

### 7.4. Do Not Expose Setters for Sensitive State Pieces

A call sequence such as:

```text
setStatus(APPROVED)
setCurrentDecision(...)
setCurrentSubmission(...)
```

lets callers omit or misorder related pieces.

Meaningful operations like `approve(submission, decision)` can build a validated new configuration instead of requiring external callers to assemble individual fields.

Generic update DTOs should likewise never let clients directly write status, reviewer, or decision references. Clients send intent; the server creates state via permitted actions.

## 8. Enforcing Part of the Valid Set in the Database

Constraints subject multiple write paths to shared data conditions.

The SQL below uses PostgreSQL syntax to illustrate structural enforcement, not a complete workflow schema:

```sql
CREATE TABLE purchase_request (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    business_version BIGINT NOT NULL CHECK (business_version > 0),
    row_version BIGINT NOT NULL CHECK (row_version >= 0),

    status TEXT NOT NULL,
    current_submission_id UUID,
    current_decision_id UUID,
    cancellation_id UUID,

    PRIMARY KEY (tenant_id, id),

    CHECK (status IN (
        'DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED', 'CANCELLED'
    )),

    CHECK (
        (
            status = 'DRAFT'
            AND current_submission_id IS NULL
            AND current_decision_id IS NULL
            AND cancellation_id IS NULL
        )
        OR (
            status = 'SUBMITTED'
            AND current_submission_id IS NOT NULL
            AND current_decision_id IS NULL
            AND cancellation_id IS NULL
        )
        OR (
            status IN ('APPROVED', 'REJECTED')
            AND current_submission_id IS NOT NULL
            AND current_decision_id IS NOT NULL
            AND cancellation_id IS NULL
        )
        OR (
            status = 'CANCELLED'
            AND current_decision_id IS NULL
            AND cancellation_id IS NOT NULL
        )
    )
);
```

This constraint blocks missing or extra reference combinations within the table. It does not distinguish `APPROVE` from `REJECT` decisions, nor verify that references belong to the right request.

### 8.1. Cross-Table Relationships Need Separate Guarantees

You may need:

- Foreign keys carrying tenant and matching object identifiers.
- An immutable content-version table.
- Decisions properly linked to submissions.
- Unique constraints for current roles per model.
- Transaction checks or appropriate database mechanisms for complex invariants.

Never assume one `CHECK` over a few columns enforces every cross-table relationship.

If historical evidence binds to version 3, do not design its foreign key in a way that forces the root to keep its current version at 3. The model may need immutable revision records referenced by evidence, while the root points to the active revision.

That way, incrementing the current version never invalidates historical evidence, while old evidence never silently becomes current evidence.

### 8.2. NULL Must Have Intentional Semantics

`current_decision_id = NULL` in `SUBMITTED` means there is no current decision yet. In `APPROVED`, the exact same value represents a missing mandatory fact.

SQL uses three-valued logic. A comparison involving `NULL` can evaluate to `UNKNOWN` rather than false. Therefore, required-value conditions must be expressed using `NOT NULL` or `IS NOT NULL` where appropriate, not merely equality between two nullable fields.

Never use dummy values like an all-zero UUID or the string `"unknown"` to bypass constraints unless the model explicitly defines that meaning.

## 9. Current Conditions vs. Historical Facts

### 9.1. Approved Does Not Always Mean Executable Right Now

In the illustrative model, `APPROVED` records that a decision was made for a specific content/submission. Whether that decision may be used to place an order right now also depends on the placement action's guards.

For example:

- The quote may have expired.
- Execution grant may have been revoked.
- The current actor may no longer have permission.
- Current budget may be insufficient.
- Policy may require re-approval after certain changes.

Never conclude a stored record is corrupted merely because a current action is disallowed.

If the product defines `APPROVED` to always imply current validity, design appropriate transitions or derived state when time or policy changes. Do not use historical meaning in one place and "immediately executable" meaning in another.

### 9.2. Data Valid at Persistence Time While Action Conditions Change

A draft may be valid yet ineligible for submission. A historical approval may be valid yet insufficient for a new action.

This can be expressed as:

```text
isValidStoredState(snapshot)

canSubmit(snapshot, actor, currentPolicy)

canUseApproval(snapshot, actor, currentPolicy, trustedNow)
```

Separating these questions avoids cramming every volatile condition into a single flag.

### 9.3. Time and Ordering Need Authoritative Sources

Decision timestamps must be set by an authoritative system. Client-asserted timestamps do not prove an approval occurred before expiration.

When relying on chronological order across multiple services, account for clock skew and source contracts. Scoped versions, submission IDs, or sequences often express causal order more reliably than naive timestamp comparisons.

A `PENDING` state may be entirely valid when the system genuinely does not know the outcome yet. Do not force it into success/failure just to keep the label set looking simple.

## 10. Preserving Valid State Across Transactions and Concurrency

### 10.1. Mutate Related Parts Together with the Decision

When transitioning from `SUBMITTED` to `APPROVED`:

```text
Verify actor and scope.
Verify current submission.
Verify content/version under review.
Create decision with valid source and links.
Update status and currentDecision.
Record audit/outbox if needed.
Commit within the designed data boundary.
```

Never commit `APPROVED` first and create the decision in a separate, uncoordinated step.

During object construction or inside a transaction, internal intermediate states may exist. Ensure those intermediate states are never published or committed prematurely. External side effects already invoked are not automatically hidden by a database transaction rollback.

### 10.2. Conditional Updates

An illustrative SQL statement after checking permissions and creating the matching decision in the same transaction:

```sql
UPDATE purchase_request
SET status = 'APPROVED',
    current_decision_id = :decision_id,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND status = 'SUBMITTED'
  AND current_submission_id = :expected_submission_id
  AND business_version = :expected_business_version
  AND row_version = :expected_row_version;
```

The application must verify exactly one row was updated. Otherwise, roll back the unaccepted decision and handle the conflict per contract.

This condition blocks stale submissions or versions. It does not replace verifying the reviewer, spending limits, or decision validity.

### 10.3. Editing Content After Approval

Material edits need coordinated updates:

```text
edit content/revision
increment businessVersion
return status to DRAFT
clear current submission/decision links
preserve history
```

If line items live in another table, edit paths must coordinate with the root/version per chosen protocol. Incrementing version inside an `edit` method alone will not protect against a bulk update bypassing that method.

### 10.4. Retries Must Not Create a New Decision Round

When an approval response is lost after commit, retries should be recognized via the idempotency contract. Never create an extra decision for an already-ended round just because the command arrived again.

Distinguish conflicts from a previously succeeded outcome. Verify stable operation/command identity and read authorization before choosing the response.

## 11. Rehydrating State from Storage and Unsupported Data

Read paths may encounter:

- Legacy records missing fields required by the new model.
- New statuses written by a different service version.
- Missing evidence or broken references.
- Lagging projections.
- Data left behind by a buggy write path.

Never silently map an unknown status to `DRAFT`, `APPROVED`, or an easy default. Doing so can reopen closed requests or grant unsubstantiated authority.

A rehydration path should:

1. Read according to the identified schema/version.
2. Distinguish missing facts from inapplicable cases.
3. Verify required relationships for the upcoming action.
4. Refuse to construct an actionable domain object if guarantees are insufficient.
5. Preserve original references and facts for investigation/migration.

There may be an "unsupported/inconsistent" read representation for controlled display. That representation does not belong to the set of objects eligible for normal business commands.

### 11.1. Schema Rollout Is Part of the Contract

When adding a state, consider legacy services, consumers, queries, constraints, UIs, and jobs. Adding an enum value in one place does not mean the rest of the system understands its meaning and guards.

Historical data must be migrated using real evidence sources, not by replacing `NULL` with dummy IDs or fabricated outcomes.

### 11.2. Projections Differ from Decision Sources

A UI screen may temporarily show stale state under an eventual consistency contract. Action endpoints should not blindly treat that projection as fresh enough to approve or place orders.

Specify which data is for display, which is authoritative for decisions, and what lag is acceptable.

## 12. Composing Multiple State Axes While Preserving Meaning

When adding ordering or payment, a single label can become overloaded. Multiple independent axes may emerge:

```text
ReviewState
DispatchState
PaymentState
```

Splitting axes does not mean every combination is valid.

If:

```text
S_product = S_review × S_dispatch × S_payment
```

then the system's valid set contains only elements of that product satisfying cross-axis relationships.

### 12.1. Extension Example with Ordering

Suppose a new rule requires ordering to begin only from approved content:

| Review State | Ordering State | Assessment Under This Policy |
|---|---|---|
| `SUBMITTED` | Not started | Potentially valid. |
| `APPROVED` | Not started | Potentially valid; guards still apply to start. |
| `SUBMITTED` | Started | Invalid unless a modeled exception basis exists. |
| `APPROVED` | Awaiting external result | Potentially valid if operation and basis are properly bound. |
| `CANCELLED` | Not started | Potentially valid. |
| `CANCELLED` | Still creating external order | Conflicts with pre-execution cancellation semantics; requires obligation handling and a different model if post-submission cancellation is supported. |

When axes are composed, the `APPROVED → DRAFT` edge can no longer apply unconditionally. If an operation already uses that revision, edits within the current scope must be blocked, or a new revision/change-order flow is required.

A state machine that is sound in isolation can become insufficient once combined with another domain.

### 12.2. Unknown States Are Facts That Must Be Represented

If an external command was sent and its outcome is unknown, a state awaiting reconciliation can be completely valid.

Do not force it to "failed" just to avoid adding another label. Doing so might release budget or spawn a new operation while the previous effect actually occurred.

The valid state set must include situations the system can genuinely observe and must handle, including incomplete information.

### 12.3. Multi-Object Invariants Do Not Live Inside One Enum

Examples:

```text
active seats + reserved seats <= effective limit

refunded amount + pending refund holds <= refundable remainder
```

Every individual seat or operation may have a valid status while the aggregate sum is wrong. When an invariant spans multiple objects, the valid state definition must incorporate the corresponding relationships/totals.

Local state-creation methods must coordinate with transactions, budgets, or whichever authority preserves the shared invariant.

## 13. Handling Configurations Outside the Valid Set

The response depends on timing and evidence type:

| Situation | Handling Approach |
|---|---|
| Command attempts to create an invalid combination | Reject before producing side effects; keep old state. |
| Write blocked by constraint | Roll back cleanly and classify semantically. |
| Version conflict | Do not proceed on stale snapshot; handle per contract. |
| Committed data has missing/mismatched evidence | Block actions that worsen impact; record evidence and reconcile. |
| Unrecognized new status | Do not auto-grant actions; handle via controlled compatibility/migration. |
| Temporary projection lag | Verify against authoritative source/checkpoints; avoid premature conclusions. |
| External outcome unknown | Represent valid pending state; preserve required obligations. |

Never "fix" an `APPROVED` request lacking a decision by fabricating a dummy decision. Never reset all error states back to `DRAFT`, as that can erase decisions or reopen terminal objects.

Recovery must rely on authoritative sources and history, with versioning, repair authorization, and re-verification. The goal is preserving business truth, not merely getting a validation function to return true.

## 14. Testing the Valid State Set

### 14.1. Testing Each Subset

For every status, verify:

- A typical valid configuration.
- Missing required fields.
- Disallowed fields populated.
- Invalid numeric ranges or identifiers.
- Evidence with wrong type, tenant, request, submission, or version.
- Unauthorized write paths.

Never settle for a single "status is in enum" test.

### 14.2. Example Test Matrix

| Snapshot or Operation | Expected Result |
|---|---|
| `DRAFT` without supplier, no current links | Potentially valid under draft policy. |
| `DRAFT` with negative line-item quantity | Invalid even before submission. |
| `DRAFT` with no current decision but old approval history | Potentially valid; do not delete history. |
| `DRAFT` still pointing to current decision | Blocked by model. |
| `SUBMITTED` missing submission | Blocked. |
| `SUBMITTED` with valid submission but incomplete content | Blocked at state creation path. |
| `APPROVED` missing decision | Blocked. |
| `APPROVED` pointing to `REJECT` decision | Blocked even if other IDs match. |
| `APPROVED` pointing to different tenant/request | Blocked. |
| Version matches but submission is from another round | Blocked. |
| Decision created by creator under no-self-approval policy | Rejected. |
| Client self-asserts a valid reviewer | Does not become a valid-provenance decision. |
| `REJECTED` with round-matched decision and policy reason | Valid if remaining conditions hold. |
| `CANCELLED` from incomplete draft with valid cancellation basis | Potentially valid. |
| Editing approved content while keeping old decision | Not committed as valid state. |
| Withdrawing and resubmitting same content | New submission does not reuse prior round's decision. |
| Status unsupported by reading version | Never falls back to an actionable state. |
| Quote expires after approval | Action guard changes per policy; historical evidence is not treated as corrupted. |
| Incrementing current version | Historical evidence remains bound to old revision; not reassigned to new revision. |
| Race between approval and withdrawal/edit | Only a state with consistent links commits. |

### 14.3. Testing Transition Closure

Given a valid initial state and a permitted command:

```text
If transition succeeds:
  resulting state remains in S_valid.

If transition is rejected:
  no invalid intermediate state commits;
  no out-of-contract external side effects occur.
```

Use model-based testing to generate sequences of submit, withdraw, edit, approve, reject, and cancel. Property-based data generation can vary quantities, tenants, versions, and references.

Do not rely solely on the implementation's own `isValid` function as the only oracle. Verify critical relationships independently against policy tables and evidence stores so validation and mutation code cannot share the same blind spot.

### 14.4. Test at the Right Layers

- Types/constructors: field combinations and value domains.
- Domain/application: permissions, policies, submission rounds, and decision provenance.
- Database integration: `NULL` handling, foreign keys, unique constraints, rollbacks, and concurrency.
- Multi-component flows: stale messages, out-of-order delivery, lagging projections, and revision-bound actions.
- Migration/compatibility: legacy records, new statuses, and un-upgraded consumers.

Mock repositories cannot prove that real transactions or constraints preserve the valid state set under concurrent commands.

## 15. Constructing a Valid State Set from Requirements

You can follow this sequence:

1. **Define scope:** are we modeling review, execution, or both?
2. **Choose meaningful labels:** each label must explain what happened or what the system currently knows.
3. **List fields per label:** required, disallowed, or conditionally optional.
4. **Write common invariants:** identifiers, value ranges, tenant, and content.
5. **Write evidence relationships:** object, submission, version, decision type, and provenance.
6. **Separate history from current links.**
7. **Separate validity from action guards and time-dependent conditions.**
8. **Choose representation and enforcement points:** types, aggregates, application layer, constraints, and transactions.
9. **Audit alternative entry paths:** imports, bulk updates, workers, internal tools.
10. **Design handling for unreadable/inconsistent data and test thoroughly.**

A short table documenting states, conditions, and relationships typically uncovers gaps much earlier than an isolated enum.

### 15.1. Model Review Questions

- If a field is omitted, can a "completed" state accidentally be formed?
- Can another object's decision pass validation checks?
- Can an earlier round's decision for the same object pass validation?
- Are drafts forced to provide data that makes no sense at that stage?
- Does any default value accidentally grant authority?
- Does any status carry two different meanings across two services?
- Is truth preserved when external outcomes are unknown?
- Can any write path mutate content without updating version/links?

Answers should point to concrete protections and corresponding tests.

## 16. Applied Exercise

A system stores:

```text
status
businessVersion
submittedAt
approvedBy
rejectedBy
currentDecisionId
```

A `PATCH` endpoint allows sending any field. Users can withdraw and resubmit without changing `businessVersion`. Unrecognized statuses default to `DRAFT`.

Redesign it:

1. Identify appropriate labels for the workflow scope.
2. Write a required/disallowed field matrix per label.
3. Add submission identification and required decision relationships.
4. Separate historical data from current links.
5. Decide what belongs in types, constraints, and policies/transactions.
6. Replace generic updates with meaningful commands.
7. Handle unsupported statuses without automatically reopening the object.
8. Write three invalid snapshots and two valid snapshots that are easily misunderstood.

Examine these cases yourself:

- A draft with approval history but no current approval link.
- An order approved at version 8 whose decision belongs to version 7.
- An order validly approved for its content, yet the current actor is not allowed to place orders.
- An order cancelled from a draft that has not selected a supplier yet.
- Two submissions with identical content where the decision belongs to the earlier submission.

The goal is separating currently valid data, substantiated history, and permitted actions rather than using one status check for everything.

## 17. Key Takeaways

The valid state set describes **the entire configuration accepted by the business**, including data and evidence relationships. An enum constrains only one label axis.

Each state needs its own conditions while maintaining shared invariants. History, current links, content versions, and submissions must have crisp semantics. Permissions and current action validity continue to be evaluated against context.

A solid model combines **representations that make invalid combinations hard to construct, authoritative creation paths, constraints, transactions, and transition testing**, so every published or committed state can be justified by rules and evidence.
