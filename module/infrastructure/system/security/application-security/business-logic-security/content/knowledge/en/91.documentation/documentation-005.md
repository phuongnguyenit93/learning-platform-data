# Exception documentation

## 1. Exceptions must be documented as bounded decisions

In the **Documentation** chapter, exception documentation is the recording of an exception to a business rule, control, or workflow: why the exception is needed, who has authority to approve it, where it applies, for how long, and through what mechanism.

In this lesson, an **exception** is an intentional business or control exception. It differs from an `Exception` object thrown in Java. A runtime error may trigger the need for special handling, yet catching an exception or encountering an incident does not automatically grant authority to bypass business rules.

For example, the refund approval system is temporarily unavailable. Operations needs to handle some requests through an alternate channel. A note saying "allow manual processing until fixed" does not answer who may process, which orders are in scope, what the monetary limit is, or what happens when the exception expires.

The goal of documentation is to turn an exception into a decision that is **concrete, enforceable, verifiable, and revocable**. For business logic security, documentation must tie into business invariants, state machines, object-level permissions, transactions, idempotency, and related abuse tests.

An approved record does not automatically grant technical permissions. The system must still have mechanisms to verify the record, enforce the exact scope, and prevent operations exceeding approved conditions.

## 2. Why do vague exception descriptions create vulnerabilities?

Exceptions often arise when rapid action is needed: customer support, incident recovery, data repair, or operating in a new market. Urgency can collapse protective conditions into a flag such as `skipValidation=true`.

Typical risks include:

- An approval for one transaction is reused for all transactions in a tenant.
- The exception expired, yet the feature flag or script remains active.
- The requester self-approves or a support account holds broader permissions than needed.
- Amount, recipient, or target object changes after approval.
- Retrying manual operations creates extra transactions because no stable identifier is used.
- Documentation states one scope while the actual API or worker allows a broader scope.
- A "temporary" exception is renewed repeatedly and becomes an ungoverned processing path.

Good documentation helps uncover these gaps before acting. It also helps post-incident investigation: distinguishing permitted behavior within bounds from privilege abuse or implementation bugs.

Do not call every uncommon business branch a control exception. If a product has a recurring handling option that is designed and thoroughly tested, that option may need to become formal policy or workflow. Exceptions should not replace designing business flows needed long term.

## 3. Running example: replacing the refund approval channel

Suppose a product has an internal policy:

- Refunds must match the exact tenant and payment the executor is permitted to act upon.
- Amounts above 1,000,000 VND require independent manager approval; the requester must not self-approve.
- Total refunded plus reservations for in-flight or uncertain-outcome refunds must not exceed eligible captured funds.
- One refund intent creates at most one effect; uncertain outcomes must be reconciled.

The automated approval channel suffers an outage. Hypothetical exception `EX-REFUND-017` allows **replacing the approval recording channel** with a verified manual approval record, under these limits:

| Attribute | Permitted scope in the example |
| --- | --- |
| Tenant | Only `TENANT-42` |
| Object | Only payments in the approved list, with version or digest |
| Operation | Execute refund via the designated command handler |
| Amount per operation | Maximum 1,500,000 VND |
| Total amount accepted under exception | Maximum 5,000,000 VND |
| Number of accepted operations | Maximum 10 |
| Validity window | A defined UTC interval lasting 24 hours |
| Alternate approval | Authorized manager, independent from requester, confirming exact payload/version |

This is an illustrative policy, not a universal threshold for every organization. In the example's policy, object-level permissions, ledger accuracy, refundable-balance limits, and duplicate-transaction prevention are **unwaivable** invariants.

This exception replaces a broken approval mechanism; it does not allow dropping the requirement for an independent approver. A screenshot or ticket saying "agreed" is insufficient if the system cannot verify the approver, scope, and approved data.

For example, a payment captured 2,000,000 VND, already refunded 300,000 VND, and has 200,000 VND with an uncertain outcome. The remaining amount reservable for a new refund is 1,500,000 VND. A 1,200,000 VND refund is valid only if it simultaneously satisfies the payment budget, exception limits, and proper manual approval. An exception does not increase captured funds.

## 4. What fields must an exception record have?

### 4.1. Identification, rationale, and superseded rule

| Information group | Minimum content |
| --- | --- |
| Identification | Stable Exception ID, revision, title, and exception type |
| Original rule | Rule/control ID, version, and normal behavior |
| Permitted deviation | Exactly which step, condition, or mechanism is replaced |
| Rationale | Problem to solve, impact without the exception, alternatives considered |
| Residual risk | What can still happen despite compensating controls |
| Owners | Business, technical, and monitoring owners through closure |

Describe the deviation at a testable level. "Use verified manual approval channel instead of approval service" is clearer than "skip approval check." Do not use a generic title to mask actually allowing extra operations or altering multiple rules.

### 4.2. Scope must have clear combining conditions

Record tenant, object, operation type, environment, entry point, currency, monetary limits, authorized identities or roles, and relevant state conditions. If an allowlist exists, store its version or digest and change management mechanism.

In the example, conditions are combined with **AND**: right tenant **and** payment on list **and** right operation **and** unexpired **and** sufficient quota **and** alternate approval present. Never interpret this as needing only one condition to be allowed.

Avoid unexplained wildcards like "all necessary payments" or "relevant staff." If dynamic scope is required, define criteria, trusted data sources, and how the actually affected object set is recorded.

### 4.3. Authority, duration, compensating controls, and evidence

The record must distinguish proposer, exception approver, transaction approver, and executor. Someone authorized to approve exceptions does not necessarily have permission to execute every payment; authority must be checked per corresponding role and object.

Record `valid_from`, `expires_at`, time zone, validity evaluation milestone, and handling of commands already accepted before expiration. Record early revocation conditions, behavior when verification sources fail, and responsibility for resolving unknown-outcome operations.

Every compensating control must have an enforcement point, owner, and evidence. "Will monitor via logs" is incomplete: which metrics are watched, who reviews them, for how long, what is blocked or handled when discrepancies appear, and what evidence shows it took place.

## 5. Lifecycle, expiration, and revocation

An illustrative lifecycle may be:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Submit record and scope
    IN_REVIEW --> APPROVED: Approved by proper authority
    IN_REVIEW --> REJECTED: Not approved
    APPROVED --> ACTIVE: Activation conditions met
    APPROVED --> EXPIRED: Expired before activation
    ACTIVE --> EXPIRED: Validity period ended
    ACTIVE --> REVOKED: Revoked early
    ACTIVE --> CLOSED: Completed and reconciled
    EXPIRED --> CLOSED: Remainder handling completed
    REVOKED --> CLOSED: Remainder handling completed
```

`APPROVED` means the exception decision was approved. `ACTIVE` further requires that the scoped enforcement mechanism is ready, necessary configurations are verified, and the allowed window has begun. Do not merely flip a document status and assume the system is permitted to run.

### 5.1. Precisely defining the validity check milestone

In the example, the time condition is:

```text
valid_from <= accepted_at < expires_at
```

`accepted_at` is the server timestamp recorded when deciding to accept a new business command within the transaction. This is the milestone chosen by policy for the example; not when the client opened the screen or when the approver clicked agree.

A proposal created before expiration yet not accepted does not automatically inherit the exception after expiration. Conversely, a command durably accepted before expiration may continue through the outbox per policy for already accepted commands. The record must clearly state limits and tracking responsibility for those commands.

Do not rely solely on a cron job changing `ACTIVE` to `EXPIRED`. Even if the expiration job lags, time checks at the acceptance point must still block new commands. Server clocks and time zones must be managed; client-supplied timestamps must not replace the decision milestone.

### 5.2. Revocation does not mean rolling back external effects

In the example, revocation blocks accepting new operations and stops commands verifiable as not yet sent. Operations already received or possibly received by the provider must be reconciled. Do not arbitrarily mark them failed and resend via another path.

Identify the worker claim/dispatch point and how it coordinates with revocation. A command mid-network-call cannot be considered definitely unsent just because no response arrived yet. The record must describe what can be blocked, what is in flight, and residual risk; flipping a flag does not create atomic cancellation of external effects.

Expiration or revocation also does not mean abandoning items in `UNKNOWN`. Closing the record requires resolving or explicitly handing off remaining cases, with accountable owners and tracking references.

## 6. Record template linkable to enforcement

The YAML template below is illustrative content, not lesson status metadata. Object IDs and timestamps are all hypothetical data.

```yaml
exception_id: EX-REFUND-017
revision: 1
lifecycle_state: APPROVED
deviated_rule:
  id: REFUND-APPROVAL-CHANNEL
  version: policy-demo-v4
  permitted_change: VERIFIED_MANUAL_APPROVAL_CHANNEL
reason: Temporary unavailability of the normal approval service
scope:
  environment: production
  tenant_id: TENANT-42
  operation: EXECUTE_REFUND
  payment_allowlist_ref: PAYMENT-LIST-DEMO-V1
  enforcement_point: refund_command_handler
  currency: VND
limits:
  max_operation_amount_minor: 1500000
  max_total_accepted_amount_minor: 5000000
  max_accepted_operations: 10
  accounting_basis: CUMULATIVE_ACCEPTED
validity:
  valid_from: '2030-03-01T00:00:00Z'
  expires_at: '2030-03-02T00:00:00Z'
  evaluation_time: SERVER_ACCEPTED_AT
  interval: START_INCLUSIVE_END_EXCLUSIVE
  expiry_behavior: DRAIN_ALREADY_ACCEPTED_ONLY
  revocation_behavior: STOP_NEW_PAUSE_UNSENT_RECONCILE_UNCERTAIN
required_controls:
  - verified_independent_approval_bound_to_payload
  - object_authorization_and_tenant_isolation
  - atomic_payment_budget_reservation
  - stable_operation_and_provider_idempotency
  - durable_audit_and_reconciliation
owners:
  business: refund_operations_owner
  technical: payments_engineering_owner
  monitoring: incident_operations_owner
approval_record_ref: EXCEPTION-APPROVAL-DEMO-17
test_record_ref: EXCEPTION-TEST-DEMO-17
```

`CUMULATIVE_ACCEPTED` means total amount and number of accepted operations under the exception accumulate monotonically. In this example, an operation that later definitely fails does not automatically refund the exception quota. This accounting differs from the payment's refundable budget; the two limits serve distinct purposes and must be documented separately.

Do not auto-reset quota when incrementing revision or renewing. If a business decision grants additional budget, an explicit approval and history showing how the total scope expanded are required. Changing revision must not turn into a way to bypass limits or recreate old operations.

The allowlist is part of the approved scope. If the list can be edited arbitrarily post-approval, the effective exception is broader than the record. Version locking, storing a digest, or an equivalent change-approval mechanism is required alongside recording which objects were actually affected.

References in the record must point to verifiable, protected records that remain accessible for the required retention period. Typing a syntactically valid `approval_record_ref` string does not prove an authorized person approved it.

## 7. From documentation to business transactions

### 7.1. Guards must be narrower than a skip-check flag

Avoid this design:

```java
// Insufficient to protect the business operation.
if (request.hasExceptionId()) {
    executeRefundWithoutNormalChecks();
}
```

An Exception ID is a record identifier, not an access credential. The handler must load the authoritative record and verify revision, state, time, scope, quota, and compensating controls. Payment permissions are still checked independently.

Locks or conditional updates must protect exception quota and payment budget against concurrent requests. If two requests both read "1,500,000 VND remaining" and execute concurrently, accurate documentation stating limits still will not prevent exceeding them.

### 7.2. Pseudocode for the command acceptance point

The Java snippet below illustrates core responsibilities. Repositories, transactions, and types are pseudocode; a real application must define isolation, unique constraints, and consistent lock ordering.

```java
RefundView acceptExceptionalRefund(User actor, SubmitCommand command) {
    return db.inTransaction(() -> {
        RefundContext context = refunds.lockIntentAndPayment(command.intentId());
        authorization.requireCanRefund(actor, context.payment());

        RequestReceipt prior = requests.find(actor, "REFUND", command.requestKey());
        if (prior != null) {
            prior.requireSameCanonicalFingerprint(command);
            return operations.authorizedView(actor, prior.operationId());
        }

        // Changing request key must not duplicate the same refund intent.
        RefundOperation existing = operations.findByIntent(context.intent().id());
        if (existing != null) {
            requests.bind(actor, command, existing.id());
            return operations.authorizedView(actor, existing.id());
        }

        ExceptionGrant grant = exceptions.lockById(command.exceptionId());
        Instant acceptedAt = serverClock.instant();
        grant.requireActiveRevisionAt(command.exceptionRevision(), acceptedAt);
        grant.requireScope(context, trustedExecutionEnvironment());

        normalRules.requireValidRefundIntent(context);
        manualApprovals.requireVerifiedIndependentAndBound(
            command.manualApprovalRef(), actor, context, grant
        );

        // Both limits are updated atomically in the same transaction.
        grant.consumeCumulativeAdmission(context.intent().amount());
        payments.reserveRefundBudget(context);

        RefundOperation operation = operations.accept(
            context, grant, acceptedAt, providerKeys.newStableKey()
        );
        requests.bind(actor, command, operation.id());
        audit.recordAdmission(actor, context, grant, operation);
        outbox.enqueueRefund(operation.id());
        return operations.authorizedView(actor, operation.id());
    });
}
```

The command must not alter existing intent data when passing through the reuse branch. If a user wants to change amount, currency, payment, or critical data, it must go through the intent-and-approval change workflow; do not silently update an already accepted operation.

Request key and refund intent bindings need data constraints strong enough to win races across multiple instances. When a unique constraint reports a duplicate, re-read and verify matching subject, intent, and fingerprint; do not treat every conflict as success.

Call the provider in the worker after the transaction commits, using the stored key and payload. When a worker dies after a provider effect yet before committing the outcome, use reconciliation or safe retry of the same operation—never create a new operation.

### 7.3. Post-expiration retry is a case that must be documented separately

A replayed request for an already accepted operation may return the stored state after checking permissions and fingerprint. Returning that state is not granting another exception, consuming quota a second time, or authorizing a new monetary command.

If the operation does not yet exist, an expired exception must block new acceptance. If the operation still has an uncertain outcome, continue recovery per the documented policy for the old command, keeping the same identity and checking the provider's idempotency protection scope. Do not treat record expiration as a reason to lose monetary history.

## 8. Approvals and compensating control evidence

An approval may require two distinct layers:

1. **Exception approval:** accepts using the alternate mechanism within the stated scope, budget, and duration.
2. **Per-transaction approval:** confirms the specific refund under still-applicable business conditions.

First-layer approval does not automatically replace the second layer. If policy genuinely allows bundling a set of transactions in one approval, it must bind that set, total amount, revision, and each payload; never infer from a general agreement.

For manual approvals, evidence must verify the approver's identity and authority, required independence, timestamp, payment/refund intent, amount, currency, and approved version. When critical data changes, check whether the old approval still applies and require re-approval when necessary.

Do not treat screenshots, emails, or tickets as self-authenticating evidence. Such channels may serve as intake sources, yet require a verification process and trusted records for enforcement to consume. Client-supplied `approved=true`, manager names, or ticket URLs are insufficient to pass guards.

The evidence chain of an operation should link:

```text
Original rule and exception record with revision
  -> authorized exception approver
  -> intent and verified manual approval
  -> acceptance decision alongside quota/budget
  -> outbox and provider identifier
  -> ledger posting, reconciliation, and remediation if any
```

Store references and sufficient verifiable data while limiting copying personal info or secrets into the record. Never log secrets, credentials, CVVs, or reusable payment tokens. Protect read, edit, approve, and revoke permissions; record change history of the exception record itself.

## 9. Testing exceptions as an abuse surface

A record with all fields filled does not prove enforcement works properly. It must be linked to tests trying to exceed scope or reuse stale decisions.

| Scenario | Tested behavior | Outcome to verify |
| --- | --- | --- |
| Identifier spoofing | Pass non-existent Exception ID or self-declare `approved` field | No permission granted or refund created; clear error/evaluation outcome |
| Wrong tenant | Use `TENANT-42` record for another tenant's payment | Blocked by permission and scope, no out-of-scope data leaked |
| Outside allowlist | Payment in right tenant yet absent from approved list | Operation not accepted under exception |
| Modifying allowlist post-approval | Edit list content while keeping old approval | Revision/digest mismatch detected or change-approval workflow forced |
| Wrong operation type | Use refund exception to transfer balances or change recipient | Permission not expanded to other actions |
| Self-approval | Requester is the transaction approver | Fails independent approval condition |
| Modifying payload post-approval | Keep approval yet raise amount or swap payment | Old approval does not permit new payload |
| Time boundary | `accepted_at` right before, at, and after `expires_at` | Half-open interval excludes exact expiration instant |
| Expiration cron lags | Record still marked `ACTIVE` after `expires_at` | New operations not accepted just because status was not updated |
| Contending quota | Two requests simultaneously consume remaining quota | Total accepted amount and operation count do not exceed limits |
| Contending payment budget | Two operations under two exceptions refund the same payment | Payment limit remains protected across exception records |
| Retry same key | Redeliver same request multiple times | One operation, one quota charge, and one valid monetary effect |
| Swap request key | Resend same refund intent with a different key | Does not create a second independent operation for that intent |
| Provider succeeds then times out | Response lost and worker restarts | No new refund opened; uncertain operation reconciled |
| Expired yet old operation remains | Retry or lookup after expiration | No new admission granted; returns/recovers old operation per policy |
| Revoked while command pending | Revoke concurrently as worker prepares dispatch | Distinguishes definitely unsent from sent/possibly sent; assumes no external rollback |
| Alternate path | Use batch, admin API, or support script | Same scope and invariants still enforced |

Concurrency tests should coordinate via barriers or explicit synchronization mechanisms. Use controllable clocks for TTLs and deadlines. Inspect operation counts, quota, reservations, ledger postings, and provider effects; checking HTTP status alone is insufficient to conclude the exception is properly bounded.

For example, quota has spent 4,000,000 VND with 1,000,000 VND remaining. Two requests of 800,000 VND each simultaneously reach the acceptance point. If both are accepted, the total becomes 5,600,000 VND and violates the record, even though each operation is under 1,500,000 VND. Tests must create this exact race and inspect data after both finish.

For network errors, the fake provider needs an independent transaction ledger and the ability to create effects before dropping responses. A mock throwing timeout before doing anything fails to test the case where money was refunded yet the merchant does not know.

## 10. Monitoring, renewal, and closing records

### 10.1. Monitoring by exception and revision

Track new operations, total accepted amount, denials by reason, remaining quota, uncertain-outcome operations, and reconciliation discrepancies. Tie metrics to the exception revision actually used.

An alert does not replace quota enforcement. If the system only alerts after total money exceeds limits, preventive control has failed. Similarly, absence of alerts does not prove absence of abuse if scripts omit audit or log sources are missing.

Reconcile operations flagged under the exception against the internal ledger, outbox, and provider outcomes. When an out-of-scope command is discovered, preserve evidence, block new admissions per incident response policy, and assess scope; never edit the record to retroactively legitimize occurred behavior.

### 10.2. Renewal is a new decision with historical linkage

Before renewing, review whether the rationale still holds, amount/operations consumed, actual impacts, compensating control results, and progress restoring the normal flow. State the new deadline, new limits if any, and authorized approver.

Preserve the Exception ID or sequential linkage for traceability, while managing revisions and approved scopes clearly. Do not directly overwrite the expiration date on an approved version and erase history. Never auto-grant another 5,000,000 VND or reset counters merely by creating a new revision.

If an exception recurs frequently, move the need into formal policy/workflow design or a plan to fix the root control. Repeated renewal is governance signal, not a reason to drop approval requirements.

### 10.3. Closing records with evidence

Closure conditions may include:

- The normal flow is restored and appropriately verified.
- The exception execution path is disabled for new admissions; temporary permissions or related configurations are cleaned up.
- Accepted operations and significant denials are reconciled.
- Dispatched items have outcomes, or uncertain cases are handed off with owners and tracking references.
- Quota and payment budgets are properly accounted for; no orphaned reservations or unowned tasks remain.
- Risks, incidents, and follow-up actions are documented; evidence remains protected and retained per policy.

Closing does not mean deleting the document or deleting operations. A closed record must still support investigation and status retrieval upon valid replay requests; it must not be usable to grant a new admission.

## 11. Documentation quality and errors to fix

| Weak description or practice | Problem | Better wording or design |
| --- | --- | --- |
| "Allow manual handling as needed" | No scope or end condition | Specify tenant, object set, operation, limits, and concrete window |
| "Approved by manager" | Unknown which manager, what was approved, and whether authorized | Reference identity/authority record, payload, and approved version |
| "Someone will turn off the flag on expiry" | Can keep running if action is forgotten | Check TTL at enforcement, add monitoring and revocation workflow |
| "Has ticket so skip validation" | Turns document ID into technical permission | Verify authoritative decision and replace only specifically permitted control |
| "Rerun script on error" | Can duplicate transactions or exceed quota | Preserve operation ID, idempotency, unknown states, and reconciliation paths |
| "Logs will prove everything" | Logs may miss commits or external effects | Link transactions, outbox, provider, and ledger postings for evidence |
| "Edit approved content for convenience" | Approval may apply to new scope | Create revision, review, and re-approve meaningful changes |
| "Config rolled back so fixed" | Does not undo transferred money or sent commands | Track actual operations and controlled compensation workflows |

Records may be managed alongside source code or in another governance system. What matters is that accountable people can locate the active version, verify history, and link it to running enforcement. A code comment helps point to the record yet does not replace approval or runtime checks.

When content is approved, bind approval to the exact revision or digest. History-protection mechanisms help detect tampering; a file hash by itself does not prove the signer had authority or that content was interpreted properly.

Separate operational guidance from detailed sensitive data. Runbooks must be clear enough on execution conditions and stop points; payment lists, personal evidence, or transaction details can live in protected sources and be referenced. Do not copy all such data into every document revision.

## 12. Practical exercise and completion criteria

Write a record for `EX-REFUND-017` with the scope and limits in this lesson. Then evaluate a 1,200,000 VND refund request for a `TENANT-42` payment on the allowlist with sufficient remaining eligible balance and manual approval matching the payload. Assume the actor has permissions, state conditions are valid, the exception has already accepted 3 operations totaling 3,000,000 VND, and `accepted_at` is still within the validity window.

A complete solution must state:

1. Which rule is replaced: the approval recording channel, not all refund controls.
2. Why the request is in scope: tenant, payment, operation, environment, amount, and time all match.
3. Why the approval meets requirements: authorized person, independent, and bound to data/version.
4. Quota after admission: cumulative amount becomes 4,200,000 VND and accepted operations increase from 3 to 4.
5. Payment budget is reserved separately in the same transaction; do not conflate it with exception quota.
6. Worker uses stored operation and provider key; timeout creates no new refund.
7. Which evidence links decision, executor, revision, quota, and monetary outcome.

Continue varying each condition: off-list payment, wrong-tenant actor, approval for a different amount, `accepted_at` at the exact expiration instant, two requests racing for quota, and provider refunding yet dropping the response. Record clearly which cases are blocked, which only return old operation status, and which require reconciliation.

A record meets requirements when someone uninvolved in the initial discussion can determine the permitted scope, intact invariants, validity milestone, authority, enforcement mechanism, tests, and closure conditions. Exceptions must leave an explainable decision chain rather than becoming blanket permission to bypass business rules.
