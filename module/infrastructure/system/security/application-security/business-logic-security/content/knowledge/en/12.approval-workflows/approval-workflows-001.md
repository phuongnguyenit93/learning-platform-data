# Secure approval request creation

Creating an approval request is the moment a business intent is turned into a record for others to review. If this step accepts the wrong object, the wrong value, or the wrong approver, subsequent approval steps may execute technically correctly yet still authorize a transaction with the wrong meaning.

For example, a user submits a purchase order worth 50 million but self-declares the amount requiring approval as 5 million, designates an unauthorized account as the approver, or submits multiple concurrent requests to pick a favorable branch. Protecting only the "Approve" button does not prevent discrepancies introduced at initialization.

This lesson belongs to the **Approval Workflows** chapter in business logic security. The focus is on creating a request with a clear object, content, subject, policy, and review round; while ensuring data is persisted consistently under retries or contention.

## 1. Distinguishing a draft from a submitted request

A form currently being drafted is not necessarily a valid approval request.

| Concept | Meaning in the example |
|---|---|
| Draft purchase order | Business object that the user is preparing |
| Submit command | Intent asking the system to freeze content and open a review round |
| Approval request | Server-side record bound to a content version and a review plan |
| Approval decision | Action by an authorized party on an already created request |
| Post-approval execution | Purchasing, disbursement, or another action according to the allowed outcome |

In this lesson, "creating a request" is the operation of **submitting a draft order into the review round**, not saving a form draft. Upon success:

```text
Purchase order:
    DRAFT → PENDING_APPROVAL

Approval request:
    does not exist yet → OPEN
```

These two changes must be recorded consistently. An order must not remain in a pending state without a corresponding request, nor can there be an open request while the order can still be edited arbitrarily like a draft.

Successful creation only means the request has been accepted into the workflow. It does not yet mean the transaction has been approved or permitted to execute.

## 2. What must hold true after successful creation

A valid request must protect the following invariants:

1. The source object exists within the scope that the submitter is allowed to access and submit for approval.
2. The content to be approved is derived from server-side data, validated, and bound to a specific version.
3. The identity of the request creator and the represented principal, if any, is determined from verified authority.
4. The applicable policy, required approval steps, and approver selection conditions are determined by the server.
5. There are no two open requests for the same business scope when policy allows only one.
6. The request, content snapshot, review plan, and source object state are saved within the same appropriate consistency boundary.
7. A retry of the same command does not create an additional request or independent business notification.
8. No post-approval action is triggered merely because a request was just created.

The creation condition can be described as:

```text
CanCreateApproval(actor, subject, command) =

    subject_in_authorized_scope
    AND actor_can_submit_this_subject
    AND subject_state_allows_submission
    AND expected_version_matches
    AND business_content_is_valid
    AND no_conflicting_active_request
    AND applicable_approval_policy_is_available
    AND approval_plan_is_valid_for_this_content
```

None of these conditions may be satisfied solely by client-asserted claims such as `isOwner=true`, `approvalRequired=false`, or `role=MANAGER` in the request.

## 3. Narrowing the input of the request creation command

An API contract may accept:

```http
POST /purchase-orders/PO-410/approval-requests
Idempotency-Key: submit-po410-attempt-01
Content-Type: application/json

{
  "expectedVersion": 17,
  "reason": "Request to purchase equipment for next month's deployment"
}
```

The order identifier is in the path; `expectedVersion` helps detect when the submitter is operating on stale data. The reason is user-supplied data that must be validated for length and format and safely rendered when displayed in the UI.

The server determines on its own:

- The tenant from the authenticated context and allowed scope.
- The request creator from the authenticated identity.
- The initial status, submission timestamp, and request ID.
- The amount, currency, line items, supplier, and beneficiary from the controlled business object.
- The content version, policy version, and review round number.
- The approval steps, thresholds, quorum, and assignment method according to policy.

### 3.1. Fields that must not be trusted directly

```json
{
  "tenantId": "tenant-other",
  "requestedBy": "director-01",
  "amount": 5000000,
  "status": "APPROVED",
  "approverId": "friend-07",
  "approvalRequired": false
}
```

If an automatic mapping mechanism copies the entire body into an entity, the caller can manipulate fields beyond the meaning of the submit command. Use a dedicated DTO with an allowlist of permitted fields and reject or ignore out-of-contract fields per API convention; regardless of how the response is formatted, they must not affect authoritative data.

Some systems allow users to suggest an approver. That suggestion must still be checked against scope, approval limits, conflicts of interest, and assignment policy. It does not become an arbitrary right to pick someone who can click approve.

### 3.2. Acting on behalf of another and service accounts

If person A submits on behalf of person B, separate:

```text
createdBy       = the identity actually calling the system
requestedFor    = the represented subject
delegationRef   = the authorization basis permitting representation, if applicable
```

Do not replace `createdBy` with an identity claimed in the body. Check delegation authority for the exact object, action, and validity period; retain enough audit trail to know who actually created the request.

Separation of duties rules may need to evaluate the content creator, the submitter acting on behalf, and the represented subject. Using a service account must not become a way to disguise one person creating and approving their own transaction.

## 4. Checking the object and submission permission

Read permission on an order does not imply permission to submit that order for approval. Similarly, having an employee role does not mean being allowed to create requests for every order in the tenant.

Checks typically include:

| Check group | Example |
|---|---|
| Tenant scope | The order belongs to the organization of the current session |
| Object-level permission | The caller is the creator, a member of the assigned team, or holds a valid delegation |
| Source state | The order is in a state eligible for submission |
| Action scope | The caller is allowed to submit this transaction type in the corresponding unit or project |
| Data constraints | Do not modify or submit an object that is locked, cancelled, or already processed under another rule |
| Version | The data the caller confirmed still matches the data being processed |

Load the object using a query scoped by both tenant and object identifier, then evaluate action permission. Avoid loading by a global ID and returning details about amount or status before checking whether the caller is allowed to know it exists.

Hard-to-guess IDs can reduce enumeration, but do not replace object-level authorization.

### 4.1. Re-checking at the command handler

The UI may display the "Submit for approval" button based on recently loaded data. By the time the user clicks it, state, permissions, or content may have changed.

The handler must still validate against current data. Do not accept a `canSubmit` flag cached by the browser as proof of authorization.

If the version is stale, require reloading and confirming the current content. Do not silently bump the version to the latest one and submit on the user's behalf if the change is material to the submission decision.

## 5. Freezing the content that approvers will review

An approval request must answer: **what exact content** is the approver being asked to authorize?

For a purchase order, the snapshot may include:

- Line items, quantities, unit prices, and units of measure.
- Discounts, taxes, total amount, and currency calculated server-side.
- Supplier, beneficiary, or relevant receiving account references.
- Project, cost center, and purchase purpose.
- Other terms affecting authority or decision risk.

A snapshot does not necessarily have to copy every column of the object. It needs to contain or durably reference the exact facts on which the approval decision meaningfully depends.

### 5.1. Computing the amount from server-side sources

If approval thresholds depend on order value, compute it from controlled data, including the components required by policy. Do not take a total amount field submitted by the client to select a lower approval tier.

Monetary values require clear data types, units, and rounding rules. Integers in minor currency units or decimal types with appropriate conventions can be used; avoid binary floating-point arithmetic that skews thresholds.

If currency conversion applies, specify the exchange rate source, lock-in timestamp, rounding method, and the value used to compare against limits. Do not compare two numbers in different currencies as if they shared the same unit.

### 5.2. Binding via content version

Distinguish between:

| Value | Purpose |
|---|---|
| `rowVersion` | Detect concurrent writes on the object |
| `contentRevision` | Identify the business content version submitted for review |
| `approvalRound` | Distinguish review rounds of the same object |
| `policyVersion` | Identify the rule set used to build the approval plan |

A resubmission after rejection may be a new round even if some data has not changed. Therefore, do not overload a single version field for all purposes without clearly defining its meaning.

A snapshot hash may be stored to aid change detection. A hash does not by itself prove an authoritative source and provides no protection if every write path can alter both the snapshot and the hash.

### 5.3. Editing content after submission

Two common options:

- Freeze the fields requiring approval while the request is open.
- Allow edits via a separate command while invalidating or closing the old round and creating a new round per rules.

Do not let a request keep pointing to "latest data" that can change silently. If an approver reopens the same request and sees a different beneficiary with no version trace, the meaning of the decision has been broken.

## 6. Building the approval plan on the server

Once canonical content is established, the server selects the policy and constructs the review plan. The plan may specify:

| Component | Example |
|---|---|
| Applicability conditions | Transaction type, unit, project, currency, or order value |
| Steps | Department head first, finance second |
| Authority limits | Approver must have authority for the locked amount |
| Quorum | One or more independent principals required |
| Separation of duties | Prevent conflicted parties from self-approving |
| Assignment method | Designated individual, eligible group, or rule-based claim queue |
| Deadlines | Processing SLA and expiration conditions per policy |
| Escalation | Conditions to route to another tier upon timeout or lack of eligible reviewers |

The plan must be checked for feasibility at creation time. For example, a rule requiring two independent people when the group has only one eligible member cannot be treated as a valid plan.

### 6.1. Assignees do not retain approval rights indefinitely

Assignees can be recorded at creation for routing and audit. At decision time, their authority must still be evaluated against active system policy.

If an assignee has left the organization, their delegation expired, or they no longer hold the required limit, having their ID on the request does not itself grant authority. Define reassignment rules and retain corresponding audit trails.

This lesson focuses on initialization: record sufficient policy version and assignment basis so later steps can verify properly, rather than merely storing an `approverId` of unclear origin.

### 6.2. Missing policy or eligible approvers

Do not default to bypassing controls when configuration is missing:

```text
No policy found
    ≠ no approval required

No approver found
    ≠ creator can self-approve

Empty step list due to error
    ≠ auto-approve
```

In the illustrative flow, a missing policy or infeasible plan causes the creation command to fail without changing order state.

If business rules have a separate pending-assignment state, a record can be created in that state under an explicit contract; it is not yet a ready review plan. Do not label it `OPEN` in the sense of being immediately actionable if basic prerequisites are unmet.

A transaction that genuinely requires no approval must be determined by server-side policy. The request creation endpoint can return `APPROVAL_NOT_REQUIRED` or reject an inapplicable command per contract, rather than generating a dummy request and marking it approved.

### 6.3. Preventing repeated creation to shop for a favorable approver

If each creation randomly picks an approver, a submitter could submit repeatedly until getting an acquaintance or a more lenient reviewer.

Combine a single active request within a defined scope, authoritative assignment rules, and clear resubmission policies. Users must not arbitrarily cancel and recreate requests to erase history or evade approval tiers.

When limits apply to cumulative value per project or time window, per-order checks alone do not prevent transaction splitting. Such aggregate invariants require additional controls across the proper data scope.

## 7. Distinguishing retries, duplicate requests, and new review rounds

These three scenarios are not the same:

| Scenario | Desired handling |
|---|---|
| Lost response and exact command retried with same idempotency key | Return stored result after access check |
| Different command using a different key while order already has an open request | Do not create a second open request if policy forbids it |
| Previous round ended and user legitimately resubmits | Create a new round per rules, preserving history of prior rounds |

Idempotency only identifies the same command within a defined scope and retention window. It does not replace the invariant "only one open request per order".

### 7.1. Idempotency scope and fingerprint

A scope may consist of tenant, caller identity, and command type. Within that scope, the fingerprint must cover:

- Source object identifier and action type.
- Expected version.
- Reason and other fields affecting semantics.
- Represented subject if the command supports acting on behalf.

Do not hash only the body and omit `orderId` from the path. Reusing the same key for a different object must be detected as reusing a key for a different command.

The idempotency store requires a uniqueness constraint and durable contention handling. An in-memory map on one instance provides no protection when two instances receive the same command.

If the first attempt is still executing, a subsequent one must wait within a bound or receive an in-progress status per contract. Do not let both create requests and hope to deduplicate later.

### 7.2. Scope of a single active request

The scope may be:

```text
tenant + subjectType + subjectId + approvalAction
```

An order may have separate purchase approval and disbursement approval flows if the business model permits. In that case, they must be distinguished by a meaningful action, not merely two random codes.

Do not mechanically add `contentRevision` to the uniqueness scope: doing so could accidentally allow two open requests for two revisions of the same action. If only one round may be active, the rule must cover all revisions within that scope.

In the purchase order example with only one request type, an `activeApprovalRequestId` reference on the order can serve as the coordination point. Every command that opens, closes, or replaces a request must follow the same update protocol.

### 7.3. Never just check-then-insert

```java
// Can create duplicates when two transactions run concurrently.
if (!approvalRepository.existsOpenRequest(orderId)) {
    approvalRepository.insert(newRequest);
}
```

Two transactions can both observe non-existence and both insert.

A consistency mechanism is required, such as locking the root object, conditional updates, or uniqueness constraints suited to the data model. Merely wrapping check and insert in a transaction does not guarantee freedom from races across all isolation levels.

## 8. Atomic persistence and notifying only after commit

A successful creation command typically records:

1. The approval request with its identifier and initial state.
2. A snapshot or content version reference immune to silent modification.
3. The plan, steps, and assignment basis.
4. Order state `PENDING_APPROVAL`, active request reference, and new round number.
5. Creation success audit record.
6. Outbox entry for the request-created event.
7. Idempotency result for the command.

If backed by the same database, these parts can be persisted in the same local transaction.

```mermaid
sequenceDiagram
    participant C as Client
    participant H as Handler
    participant D as Database
    participant W as Outbox worker

    C->>H: Submit for approval + version + idempotency key
    H->>D: Begin transaction, lock order
    H->>H: Check permissions and detect replay
    H->>H: Validate content, build snapshot and plan
    H->>D: Save request, steps, and order state
    H->>D: Write audit, outbox, and command result
    H->>D: Commit
    H-->>C: Request created, not yet approved
    W->>D: Read committed outbox
    W->>W: Send notification with retry mechanism
```

Do not send an email saying "please approve request" before knowing the request has committed. If the transaction rolls back, recipients will be directed to a record that does not exist or is invalid.

An outbox stores notification intent in the same transaction. The worker may still redeliver on retries, so sending or receiving steps must deduplicate using an appropriate event identifier.

A post-commit notification failure must not cause the client to create a new request. The API must distinguish between successful request creation and notification delivery being retried.

### 8.1. Rules for data outside the transaction

Policies and organizational data may live in another service. A transaction saving the request cannot itself lock an external source.

Determine which source is authoritative, which version is pinned, until when that data remains valid, and how to handle inability to verify. Versioned configuration or coordination mechanisms suited to consistency requirements can be used.

Do not assume a preloaded authorization result or plan remains valid indefinitely. If essential data cannot be determined, block or place into an explicitly modeled pending state.

## 9. Java example: request creation handler

This is pseudocode in Java syntax using abstract ports to illustrate processing order. It omits framework configuration, repositories, or full idempotency implementation.

```java
record CreateApprovalCommand(
        String orderId,
        long expectedVersion,
        String reason,
        String idempotencyKey) {}

ApprovalCreated createApproval(
        CreateApprovalCommand command,
        ActorContext actor) {

    return transactions.required(() -> {
        PurchaseOrder order = orders
                .findForUpdate(actor.tenantId(), command.orderId())
                .orElseThrow(ResourceNotFound::new);

        // Check action-type permission before applying state guards for a new command.
        authorizer.requireSubmitAccess(actor, order);

        CommandClaim claim = commandLog.claimOrReplay(
                actor,
                "CREATE_PURCHASE_APPROVAL",
                command.idempotencyKey(),
                fingerprintOf(command));

        if (claim.isCompletedReplay()) {
            return claim.savedApprovalCreated();
        }

        order.requireVersion(command.expectedVersion());
        order.requireState(OrderState.DRAFT);
        order.requireNoActiveApproval();
        businessValidator.requireSubmittable(order);

        // Content and price come from the validated server-side object.
        ApprovalSnapshot snapshot = snapshots.freeze(order);

        ApprovalPlan plan = policyEngine.planFor(snapshot, actor);
        plan.requireApplicablePolicy();
        plan.requireNonEmptyAndSatisfiable();
        separationRules.requireValidAtCreation(actor, order, plan);

        String requestId = approvalIds.newId();
        long round = order.lastApprovalRound() + 1;

        ApprovalRequest request = ApprovalRequest.open(
                requestId,
                actor.tenantId(),
                order.id(),
                order.contentRevision(),
                round,
                actor.userId(),
                command.reason(),
                snapshot,
                plan,
                clock.instant());

        approvals.insertWithSnapshotAndSteps(request);

        int changed = orders.bindApprovalIfUnchanged(
                order, requestId, round);

        if (changed != 1) {
            throw new ConcurrentChange();
        }

        audit.appendApprovalCreated(requestId, actor.userId());
        outbox.appendApprovalRequestCreated(requestId, order.id());

        ApprovalCreated result = new ApprovalCreated(
                requestId,
                ApprovalState.OPEN,
                OrderState.PENDING_APPROVAL,
                round);

        commandLog.complete(claim, result);
        return result;
    });
}
```

Required contract guarantees:

- `actor` comes from the authoritative authentication context; never constructed from an identity claimed in the body.
- `requireSubmitAccess` verifies current object permission even before returning a replayed result. State checks for a new creation sit after the replay branch.
- `businessValidator` checks required fields, quantities, monetary data, and business submission preconditions.
- `snapshots.freeze` locks down the validated content; references used by the snapshot must also carry proper version semantics.
- `policyEngine` uses server-side data; cases where approval is not required are handled by a separate contract, not by passing through a path that creates an empty plan.
- `insertWithSnapshotAndSteps`, order update, audit, outbox, and command log all participate in the illustrative transaction.
- `transactions.required` returns results externally only after successful commit; errors must roll back transaction changes.
- All related request creation or closure paths coordinate on the order row or equivalent mechanism; this handler's lock cannot police a write path that bypasses the protocol.

The sample code does not include acting on behalf of another. If added, commands, authorization, fingerprint, and audit data must all be extended consistently; do not simply add a `requestedBy` field and copy it into the request.

## 10. Hardening data boundaries when opening a review round

A statement linking the request to the order may look like:

```sql
UPDATE purchase_order
SET state = 'PENDING_APPROVAL',
    active_approval_request_id = :request_id,
    last_approval_round = :new_round,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND state = 'DRAFT'
  AND row_version = :expected_row_version
  AND content_revision = :content_revision
  AND active_approval_request_id IS NULL;
```

Placeholders are bind parameters. Update conditions protect source state, version, and the absence of an active request.

The handler must verify that exactly one row was updated:

- If zero rows, do not proceed as if submitted; roll back newly inserted records in the transaction and handle conflict per contract.
- If more than one row, assume identifiers or query logic are flawed; roll back and investigate.
- If exactly one row, still publish success only after the entire transaction commits.

Useful data constraints depending on the model:

| Constraint | Purpose |
|---|---|
| Request identifier primary key | Prevent overwriting another request |
| Unique per object, action type, and round number | Prevent creating two records for the same review round |
| Foreign key referencing correct object and tenant | Prevent linking an organization's request to another tenant's order |
| Uniqueness on active slot or atomic slot update | Protect open request count per business scope |
| Unique per idempotency scope and key | Prevent executing the same command twice |
| Durable event identifier | Support deduplication when notifications are resent |

A constraint of "at most one request per round" does not replace "at most one active round". Two requests carrying different round numbers can still both be open if the round selection and update protocol is unprotected.

Not every system needs the same schema. What must be proven is that all write paths, including admin tools, consumers, and import jobs, cannot create a link or request count that violates invariants.

### 10.1. Attachments and content references

If a record uses attachments as supporting evidence, bind the document version and verify permission to attach that document to the request. A URL pointing to a file whose content can be swapped after submission does not carry the same meaning as a locked document version.

Verify the submitter is allowed to use the document, the document belongs to the proper scope, and document status meets workflow requirements. If an inspection step must complete first, explicitly model a waiting state instead of assuming upload alone suffices.

Approvers should receive access only to the specific record and necessary documents. Being added to a notification recipient list does not automatically grant approval authority or read access to all of the submitter's documents.

## 11. Responses, audit, and abuse limits

A successful creation response may be:

```json
{
  "approvalRequestId": "APR-820",
  "approvalStatus": "OPEN",
  "subjectId": "PO-410",
  "subjectStatus": "PENDING_APPROVAL",
  "contentRevision": 9,
  "approvalRound": 2
}
```

The two statuses are separated so clients do not interpret "request created" as "order approved". Do not return internal access tokens or full personal details of assignees merely to tell the UI that submission succeeded.

Domain errors should be distinguishable:

| Illustrative error code | Meaning |
|---|---|
| `SUBMISSION_NOT_ALLOWED` | Caller or state does not meet submission permissions under internal classification |
| `STALE_VERSION` | Data has changed since the user confirmed |
| `ACTIVE_APPROVAL_EXISTS` | An active request already exists within the restricted scope |
| `APPROVAL_POLICY_UNAVAILABLE` | Required policy could not be determined |
| `APPROVAL_PLAN_UNSATISFIABLE` | Policy could not produce a feasible plan |
| `IDEMPOTENCY_KEY_REUSED` | Same key used with different command content |

How these map to HTTP and how much detail is exposed depend on the API contract. For example, conflict responses can be used for stale versions or open requests, while out-of-scope objects can be hidden per policy. Do not return an existing request ID to someone not authorized to view it.

### 11.1. Audit trails to retain

A successful creation audit record should help answer:

```text
who actually submitted and whether on behalf of someone else
which source object and which tenant
which requestId, approvalRound, and contentRevision
which snapshot and policyVersion
how the plan was built or assigned
when it was created and which correlationId applies
```

Rejection reasons can be written to a separate observability stream. Never log "created successfully" before commit or allow rollback to wipe out all traces of an unauthorized request sequence needing investigation.

Logs require appropriate access and data policies. Avoid copying full contract bodies, account numbers, or sensitive details into logs and notifications unnecessarily.

### 11.2. Mitigating request creation for harassment or resource exhaustion

An authorized submitter can still abuse the system by creating excessive records, sending oversized reasons, repeatedly canceling and resubmitting, or triggering floods of notifications.

Rate limits can be applied per caller, tenant, object, and action type alongside active-round rules. Limits must fit legitimate traffic and never replace authorization checks or transactional correctness.

If notifications are retried, use event identifiers to limit unintended duplicate sends. Do not handle notification failures by creating a new approval request.

## 12. Testing erroneous request creation scenarios

### 12.1. Scenario matrix

| Scenario | Outcome to verify |
|---|---|
| Submitting another tenant's order | No request created; no content or approvers leaked |
| Read access without submit permission | Rejected based on object-level action permission |
| Self-declaring `requestedBy` as a manager | Does not change actual request creator identity |
| Sending lower amount than server data | Does not lower approval tier or alter authoritative snapshot |
| Self-designating someone lacking limit | Does not build a plan from an out-of-policy selection |
| Claiming `approvalRequired=false` or `status=APPROVED` | Does not skip approval steps or create an approved request |
| Cancelled or already pending order | Does not open a new request outside rules |
| Client uses stale version | Does not accidentally lock recently modified content |
| Missing policy or insufficient independent reviewers | Does not self-approve or downgrade requirements to pass |
| Submitting on behalf without delegation right | Rejected, keeping appropriate audit trail |
| Modifying document after submission | Does not silently alter content of created request |
| Retry with same key and fingerprint after lost response | Returns same requestId, no extra round or independent outbox entry |
| Same key with different orderId or meaningful reason | Detects key reuse for a different command |
| Two different keys submitting same order concurrently | At most one open request per invariant |
| Resubmitting after prior round closed legitimately | New round gets its own identifier while preserving history |

### 12.2. Concurrency and write-failure testing

Integration tests should cover:

1. **Two concurrent creation commands:** use synchronization barriers so they genuinely contend on the same object; only one opens a request.
2. **Submitting concurrently with editing price or beneficiary:** snapshot must match version-protected content; never accept data stitched from two points in time.
3. **Submitting concurrently with canceling order:** never create an open request for an order cancelled against policy.
4. **Failure while saving an approval step:** roll back request, snapshot, and order state changes.
5. **Failure after updating order before writing outbox:** roll back the entire initialization transaction.
6. **Commit succeeds but connection drops:** retrying the exact command returns the prior result.
7. **Worker sends notification then fails before marking sent:** redelivery does not create extra requests or rounds.

Locks and isolation levels must be verified against a database matching deployment characteristics. Mock repositories returning "no request exists" typically miss race conditions.

### 12.3. Verifying what must NOT happen

For a rejected creation attempt:

```text
no new OPEN request
no orphan snapshot or approval steps
order not changed to PENDING_APPROVAL by failed command
activeApprovalRequestId and approvalRound not partially updated
no creation-succeeded event emitted
no success notification sent from rolled-back transaction
no APPROVED decision or purchasing/disbursement action
```

Pre-existing valid records must remain untouched. Rejecting a second request must not delete the open request from the first command.

For a successful creation, check snapshot, policy version, submitter identity, plan, and link back to the order. Checking only HTTP success or presence of a requestId is insufficient to prove correct request creation.

## 13. Applied exercise

Design a purchase order submission feature for a multi-tenant enterprise supporting submission on behalf of others and requiring two independent approvers when value exceeds a threshold.

1. Define the command DTO and fields that the server must determine independently.
2. Write object-level submission authorization and delegation rules.
3. List content to freeze, revisions to store, and cases requiring a new review round.
4. Describe how policy is selected, limits checked, and two independent approvers ensured.
5. Choose the scope for a single active request; explain why adding revision to the key might fail to protect the rule properly.
6. Define idempotency scope, fingerprint, and replay result handling.
7. Indicate which records the transaction covers and when notifications may be sent.
8. Design one duplicate-creation concurrency case and one concurrent submission-vs-beneficiary-edit case.

A securely created request must state who submitted it, for which object, which content version, and why that approval plan was chosen. These facts must be locked and persisted consistently from the start so later decisions rest on a trustworthy foundation.
