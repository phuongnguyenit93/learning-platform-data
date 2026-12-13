# Support action permissions — Support Action Permissions

## 1. Objectives and Scope

Support staff frequently need to look up orders, explain transactions, process refund requests, or help customers regain access. These capabilities sit close to sensitive data and critical business rules. If a system grants a broad permission such as `SUPPORT_ADMIN`, a routine support action can become a bypass to alter prices, skip approvals, affect another customer, or execute the same request multiple times.

Within the business logic security module, **support action permissions** define which staff member may perform which support action, on which object, under what conditions, and through which workflow. The goal is not merely to block unauthenticated users, but also to ensure authenticated users cannot use legitimate permissions to produce invalid business outcomes.

After this lesson, you will be able to:

- Separate permissions to read, propose, approve, and execute a support action.
- Combine roles with object scope, business state, and risk conditions.
- Design temporary permissions, acting-on-behalf-of-customer mechanisms, and bounded emergency access.
- Maintain invariants under concurrent requests, retries, or background jobs.
- Build an audit trail and test ways support permissions can be abused.

The monetary thresholds, durations, and roles in this lesson are illustrative policies of a hypothetical e-commerce system. When applying them, they must be redefined according to actual business needs and operational capabilities.

## 2. Why a Support Role Is Not Enough

Suppose a staff member has the `SUPPORT_AGENT` role and can open the order management page. That does not answer the following questions:

- Is the staff member assigned to the tenant that owns this order?
- Are they allowed to view shipping details or also account authentication data?
- Can a completed order have its price modified or be cancelled?
- Does the refund amount exceed the direct-refund limit or the remaining refundable amount?
- Is the staff member approving a request they created themselves?
- Has the same request already been processed earlier through the UI, an API, or a worker?

A classic mistake is an endpoint that checks a role and updates directly:

```java
// Unsafe example: checking a role is insufficient to authorize a refund.
if (principal.hasRole("SUPPORT_AGENT")) {
    refundService.refund(request.orderId(), request.amount());
}
```

This check ignores object-level authorization, payment state, limits, approvals, and duplicate requests. An attacker could exploit it using a compromised support account; an insider could abuse the exact same path.

Hiding buttons in the UI reduces accidental actions, but the server must still check every condition. The UI, internal APIs, CLI tools, and background jobs all need to go through the same core business rules.

## 3. Principals and Invariants to Maintain

### 3.1. Distinguishing the Actor from the Affected Party

In a support operation, at minimum distinguish:

| Component | Meaning | Example |
| --- | --- | --- |
| Actor | Actual identity submitting the request | Staff member `agent-17` |
| Target | Object being acted upon | Order `order-501` |
| Customer | Customer owning the object | Customer `customer-88` |
| Tenant | Organizational scope owning the data | Store `tenant-A` |
| Requester | Person proposing the operation | `agent-17` |
| Approver | Person approving the specific content | Team lead `lead-04` |
| Executor | Component executing the side effect | Refund service |

Do not switch the actor to the customer when staff act on their behalf. If logs only record `customer-88 issued refund`, the system loses track of who actually acted. For background jobs, record both the initiating actor and the executing service identity.

### 3.2. Writing Invariants Before Assigning Permissions

Some foundational invariants:

1. A staff member acts only on assigned tenants and object groups.
2. Support permissions do not automatically create exceptions to pricing, payment, or order-state rules.
3. Total refunded amount plus amount reserved for refund does not exceed captured amount.
4. The requester cannot approve their own request when the business requires two independent people.
5. An approval is valid only for the exact approved action, object, parameters, and validity window.
6. A business command produces only one effect, even when resent or picked up by multiple workers.
7. Every sensitive change traces back to the actor, authorization basis, and actual outcome.

These invariants belong to the business layer. They must still hold when support permissions expire, when stale login sessions exist, or when an internal tool calls the API directly.

## 4. Designing Permissions Around Actions and Objects

### 4.1. Using Business-Meaningful Permissions

Instead of `support.manage`, capabilities can be split:

```text
support.order.read
support.customer.read_masked
support.customer.reveal_contact
support.refund.request
support.refund.execute_limited
support.refund.approve
support.account.recovery_request
support.session.start
support.session.revoke
support.access.emergency_request
```

There is no need to create one permission for every data field. The goal is to separate actions with different impacts, approval requirements, or data scopes. Permission to view masked information does not implicitly include exporting entire records or viewing raw unmasked data.

### 4.2. Illustrative Permission Matrix

Suppose a store allows direct refunds up to 200,000 VND per request, while also applying cumulative limits per actor and per customer. Cases exceeding the limit must go through an approval flow.

| Action | Frontline Support | Case Specialist | Approver | Mandatory Conditions |
| --- | --- | --- | --- | --- |
| View order, masked data | Yes | Yes | Per assignment | Valid tenant and assigned scope |
| Reveal raw contact info | No by default | Temporary grant | No by default | Specific need, short duration, access logged |
| Propose refund | Yes | Yes | May propose | Valid ticket, matching order, valid amount |
| Direct refund within limit | No | Conditional | No by default | Valid permission, per-request and cumulative limits, sufficient refundable balance |
| Approve over-limit refund | No | No | Yes | Distinct from requester, within authority, approves exact content |
| Execute approved refund | No | Conditional or service | No by default | Re-verify approval and invariants at execution time |
| Initiate account recovery | Yes | Yes | Per workflow | Only opens verification workflow; does not bypass verification |
| Change admin roles | No | No | Not via support permissions | Goes through separate identity administration workflow |
| Delete or edit audit logs | No | No | No | Never provided as a support capability |

This is a capability matrix, not a guarantee that every "Yes" cell is allowed on every object. After checking the permission, the system must still check the specific scope and state.

### 4.3. Authorization Conditions Are an Intersection

A decision can be expressed as:

```text
ALLOW when all hold simultaneously:
  actor is active and session meets authentication requirements
  actor holds the permission corresponding to the action
  actor is granted scope over the tenant and target object
  related ticket is valid and bound to the exact object
  business state permits the action
  parameters and limits are valid
  required approval exists, is still valid, and matches the content
  no separation-of-duties or risk restrictions are violated
```

If any condition is missing, deny. One satisfied condition cannot compensate for another missing condition: having a ticket does not compensate for the wrong tenant; having an approval does not compensate for a refund exceeding the captured amount.

Tenant scope must derive from trusted identity and assignment records. A `tenantId` in a request is only input data, not proof of authorization. When loading objects, queries must be constrained by permitted scope; do not load an arbitrary object and then trust a tenant sent by the browser.

Listing, search, export, and batch-processing APIs require similar constraints. If a batch contains multiple objects, every object must be checked; whether partial processing is allowed or the entire batch fails must be clearly specified.

## 5. Binding Permissions to State Machines and Approvals

### 5.1. A Support Request Must Have a Clear Lifecycle

Example for a sensitive refund request:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PENDING_APPROVAL: Requires approval
    REQUESTED --> RESERVED: Directly executable
    PENDING_APPROVAL --> APPROVED: Approved by authorized approver
    PENDING_APPROVAL --> REJECTED: Rejected
    APPROVED --> RESERVED: Re-verified and reserved
    APPROVED --> EXPIRED: Expired before reservation
    RESERVED --> PROCESSING: Worker picks up for processing
    PROCESSING --> SUCCEEDED: Confirmed completed
    PROCESSING --> FAILED: Confirmed terminal failure
    REQUESTED --> CANCELLED: Cancelled before execution
    PENDING_APPROVAL --> CANCELLED: Cancelled before execution
    APPROVED --> CANCELLED: Cancelled before execution
```

`RESERVED` means the system has accepted the command and reserved the refundable portion of funds. It does not mean the payment provider has already refunded the money. `PROCESSING` may include waiting for reconciliation when the external outcome is uncertain.

Do not allow clients to send `status=APPROVED` to change state. The server exposes meaningful actions such as "submit for approval", "approve", and "execute", and determines valid state transitions itself.

### 5.2. Approvals Must Be Bound to Content

An approval record should bind at least:

```text
request_id and request_revision
tenant_id, target_type, target_id
action, amount_minor, currency, destination_reference
requester_id, approver_id
approved_at, expires_at
policy_version and approval basis
```

In this example, `amount_minor` is an integer in the smallest currency unit defined by the system; for VND, one unit can correspond to one dong. Do not use binary floating-point numbers for money calculations. The refund destination must be resolved from the original transaction or a valid server workflow, not accepted as an arbitrary account from a support request.

If the amount, target, destination, or business content changes after approval, increment the revision and require re-approval. Hashing canonicalized data helps detect tampering, but it does not replace storing human-readable content so the approver understands what they are authorizing.

Approvers must be checked for permission matching the exact tenant, operation type, and limit. Holding a permission named `approve` is insufficient if their authority only applies to another tenant or a smaller amount.

The system must also define validity when an approver's permissions are revoked. The lesson's example uses this policy: unconsumed approvals become invalid when the relevant approval permission is revoked. At execution time, check validity according to this policy, not merely whether `approved_at` is non-null.

### 5.3. Support Permissions Do Not Bypass Special Workflows

An account locked due to suspected compromise may require a dedicated recovery flow. An "unlock account" permission should not implicitly bypass that protective flag. Similarly, "edit order" does not include changing finalized prices after payment if the workflow only permits controlled adjustments.

For email changes, MFA resets, or account recovery, verifying the account owner must be an independent business step. A ticket created from the very email address suspected of compromise does not by itself provide strong enough verification evidence.

## 6. Safe Execution Under Concurrent Contention

### 6.1. Transaction Boundaries

Suppose 1,000,000 VND was captured, 600,000 VND has been refunded, and there are no reservations. Two staff members concurrently request an additional 300,000 VND refund. If both read the remaining amount as 400,000 VND and write separately, total refunds can exceed the captured amount.

For values in the same currency, the invariant is:

```text
refunded_minor >= 0
refund_reserved_minor >= 0
refunded_minor + refund_reserved_minor <= captured_minor
```

The command acceptance flow must place interdependent steps into the same local transaction:

1. Authenticate the actor, validate format, and canonicalize the request.
2. Start the transaction; claim the idempotency record within the defined scope.
3. Lock or version-check the support request, payment object, approval, grant, and mutable limit records.
4. Re-evaluate permissions, object scope, state, and approval validity.
5. Check and reserve the amount; reserve the corresponding cumulative limits.
6. Transition the request to `RESERVED`, bind the approval to the command, and disallow reuse for other commands.
7. Write the audit event, outbox event, and command-acceptance idempotency result.
8. Commit; afterward, a worker executes the external side effect.

Locking a single order row does not automatically protect per-staff or per-customer limits across multiple orders. Shared limits must have their own atomic reservation mechanism. If a transaction needs multiple locks, standardize lock ordering and handle retries on conflict.

Authorization decisions also have an effective point in time. For example, policy can stipulate that command acceptance and grant revocation must be serialized on the same grant record. If revocation commits first, the new command is rejected; if command acceptance commits first, the command is accepted under the published continuation policy. Merely reading permissions from a cache and opening a transaction afterward does not guarantee this boundary.

### 6.2. Conditional Amount Updates

Illustrative PostgreSQL example using bound parameters and domain-checked integer columns:

```sql
UPDATE payment
SET refund_reserved_minor = refund_reserved_minor + :amount_minor,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :authorized_tenant_id
  AND currency = :currency
  AND status IN ('CAPTURED', 'PARTIALLY_REFUNDED')
  AND :amount_minor > 0
  AND :amount_minor <= captured_minor
                      - refunded_minor
                      - refund_reserved_minor;
```

Proceed only when exactly one row is updated. If zero rows match, return an appropriate response within permitted disclosure bounds; never silently mark the refund as succeeded. With a payment record updated atomically inside the same transaction, this condition prevents two competing requests from consuming the same remaining balance.

This is only the remaining-balance protection layer. The SQL does not check the actor, ticket, approval, cumulative limits, or idempotency. Those checks must still reside in the command acceptance workflow.

Database constraints can be added for single-row invariants, such as non-negative values and total refunded plus reserved not exceeding captured amount. For rules spanning multiple rows, appropriate synchronization mechanisms are required rather than assuming a simple `CHECK` constraint covers everything.

### 6.3. Do Not Hold Transactions Open While Calling Payment Providers

Writing an outbox record inside the same transaction as the request avoids the case where funds are reserved but the worker dispatch event is lost. Workers can receive events multiple times, so both the consumer and the provider call must guard against duplicate effects.

When the provider confirms success, a completion transaction moves the exact amount from `refund_reserved_minor` to `refunded_minor` and marks the command succeeded. On confirmed terminal failure, a transaction releases the reservation exactly once. A timeout or network error with an unknown outcome is not grounds to release the reservation and submit a new refund command.

If the provider supports idempotency, use a stable key derived from the internal refund command identifier. If the outcome cannot yet be determined, keep the processing state and reconcile using the transaction identifier. An outbox alone does not create an "exactly-once" guarantee for effects in an external system.

## 7. Idempotency and Preventing Multi-Request Abuse

### 7.1. Retries Must Preserve Business Semantics

A support API might receive:

```http
POST /support/refund-requests/rq-203/execute
Idempotency-Key: 59ad4d7c-example
Content-Type: application/json

{
  "expectedRevision": 3,
  "ticketId": "ticket-901"
}
```

The server retrieves the amount, currency, and target from the stored revision 3 of the request. The client cannot alter approved values through the execution endpoint payload. `ticketId` must still be verified against the stored relationship, never trusted merely because it appears in the request.

An illustrative design uses a unique key on `(tenant_id, actor_id, action, idempotency_key)` and stores the canonicalized request fingerprint, command identifier, processing state, and acceptance result. Upon seeing the same key again:

- Different content: reject as a conflict; do not interpret as a new command.
- Command in progress: return the identifier and current state; do not re-run the effect.
- Command accepted or completed: return the corresponding result per the API contract.

Before returning data from an idempotency record, still authenticate and verify current permission to view the result. Do not allow an account that has lost permissions to re-read sensitive information merely because it once held a valid key.

### 7.2. Idempotency Keys Do Not Replace Business Identifiers

Two staff members may submit two different keys for the same refund request. Therefore, add a constraint that one support request binds to at most one valid execution command, such as a unique constraint on `refund_command.request_id` in a model where each request executes once.

The `APPROVED → RESERVED` transition must also be updated conditionally or protected by a lock so the same approval cannot be consumed twice. For a retry request after a confirmed failure, it must follow an explicitly designed state transition and retry workflow; do not create a "force execute" endpoint to bypass checks.

Additionally, staff could intentionally split a large amount into multiple small requests using new keys. Limits must therefore evaluate both per-request amounts and total amounts within a defined time window across relevant dimensions such as actor, customer, and transaction. Rate limiting slows submission frequency; it does not enforce monetary limits.

## 8. Temporary Grants, Step-Up Auth, and Emergency Access

### 8.1. Granting Just Enough Authority for a Task

For sensitive capabilities, a time-bounded grant can be used instead of permanent assignment:

```text
grant_id: grant-73
actor_id: agent-17
tenant_id: tenant-A
permissions: [support.customer.reveal_contact]
target_scope: customer-88
ticket_id: ticket-901
valid_from: start timestamp
expires_at: end timestamp
approved_by: lead-04
revoked_at: empty when not revoked
```

The server verifies the grant is still valid at the time of use. Do not check only when opening the admin page and allow an open browser tab to continue operating after the grant expires. Data reload, export, or WebSocket flows must obey the corresponding limits as well.

High-risk actions may require **step-up authentication**, meaning additional verification close to the time of execution. Step-up proof must bind to the exact actor, session, and usage scope, with an appropriate lifetime. An `mfaVerified=true` flag sent by the client is not authentication proof.

Step-up provides stronger assurance of who is using the session. It does not grant additional tenant scope, replace approvals, or legitimize a refund that violates rules.

### 8.2. Break-Glass Needs Its Own Policy

Emergency access, often called break-glass, is useful when resolving an incident that normal operational paths cannot handle. It should be a pre-designed workflow with:

- Individual identity, specific reason, incident ID, and short duration.
- Clear action and object scope, with strengthened authentication if required by policy.
- Alerts to an independent oversight team and post-incident review.
- Automatic revocation upon expiration, plus the ability to terminate early.

It must be specified which conditions may be substituted in an emergency. For instance, allowing lookup of data outside an assigned group to handle an incident does not mean allowing transfers to arbitrary accounts. Invariants such as preventing refunds exceeding captured amounts and prohibiting audit log edits remain intact.

If an emergency procedure permits substituting a normal approval step, that exception must be separately defined and fully recorded. An `emergency=true` parameter is not an authorization mechanism.

## 9. Acting on Behalf of Customers and Service Accounts

### 9.1. Support in Customer Context

"View as customer" features easily become full account takeovers if they reuse the customer's normal login cookie or token. Instead, issue a dedicated support session with explicit scope and expiration, for example:

```text
actor = agent-17
effective_customer = customer-88
tenant = tenant-A
session_type = SUPPORT_DELEGATION
allowed_actions = [order.read, checkout.preview]
ticket = ticket-901
expires_at = ...
```

This is an illustrative context; whether represented via server-side session or token, integrity must be protected and appropriate validity checks supported. If immediate revocation is required, short-lived self-contained tokens alone are insufficient; add an appropriate lookup or invalidation mechanism.

The effective permissions of this session are the intersection of the staff member's granted permissions, the support session scope, and the business rules for that action. Do not copy all customer permissions automatically. Under the example policy, a read-only session cannot change passwords, MFA, payout details, create API keys, or confirm payments.

When policy requires customer consent, that consent must also be scoped and time-bounded. A customer consenting to order viewing does not imply consenting to authentication credential changes.

### 9.2. Workers Must Not Use Service Privileges to Broaden Intent

A worker may hold broad technical privileges to handle multiple tenants. When receiving a support command, it must load the immutable accepted command, verify its state, and execute only the exact bound action. Do not accept an arbitrary tuple of `tenantId`, `customerId`, and `amount` from a queue and assume everything is valid because the message came from an internal network.

Clearly define the effect of permission revocation after a command has been accepted:

- For requests not yet reserved: evaluate current permissions and approval before accepting execution.
- For commands already reserved: may proceed as an accepted commitment, or require re-checking before external dispatch, depending on policy.
- If policy cancels pending commands upon permission revocation: transition state and release reservations safely; do not simply drop the message.
- If the external side effect has already occurred: revoking permissions does not automatically undo it; reconcile and handle compensation per business rules.

The crucial principle is that workers follow published policy and do not inadvertently turn a service account into a privilege-escalation tool for the original actor.

## 10. Audit Logs Sufficient to Explain Decisions

A log like `refund success` is insufficient for investigation. For sensitive operations, include appropriate fields:

| Group | Data to Record |
| --- | --- |
| Identity | Actual actor, executor, support or delegation session if any |
| Scope | Tenant, object type, object identifier, ticket |
| Intent | Action, request ID, revision, reason code, necessary business parameters |
| Authorization | Permission, grant ID, policy version, approval ID |
| Outcome | Accepted or denied, internal reason, state transition, command ID |
| Correlation | Correlation ID, idempotency record ID, external transaction identifier |
| Timestamps | Times received, command accepted, executed, and completed |

Distinguish "request accepted" from "refund succeeded". Also record significant denials, such as wrong-tenant access, self-approval attempts, or reusing invalidated approvals. A duplicate request may emit an observability event, but must not produce an additional business effect.

Logs should contain only enough data for traceability. Do not log passwords, OTP codes, session tokens, confidential payment data, or full customer profiles. Free-text reasons should also be length-limited, safely rendered on display, and prevented from becoming an arbitrary dump for sensitive data.

Support staff must not have permissions to edit or delete their own trails. Audit events for committed changes should be durably written in the same transaction or via a durable outbox before forwarding to an audit store. Denial logs generated when a transaction rolls back need an independent write path so they are not lost with the rollback.

Useful monitoring signals include spikes in unmasked data reveals, numerous refunds just below thresholds, actions outside assigned scope, repeated denials on an object, and the same individual frequently requesting emergency exceptions. A signal must be viewed in context; an alert by itself does not prove abuse.

## 11. Testing Logic Attack Scenarios

Tests should assert business outcomes and side effects. Checking HTTP status codes alone can miss cases where an API returns an error yet still writes partial data or emits a payment event.

| Scenario | Test Case | Expected Guarantee |
| --- | --- | --- |
| Cross-tenant access | Agent from A submits order ID from B | Cannot read or edit B's data; no execution command emitted |
| Wrong object group | Same tenant, but customer outside assigned scope | Blocked per object policy |
| UI bypass | Directly call endpoint without a button in UI | Permission and condition checks still apply |
| Payload escalation | Add `status`, `role`, `approvedBy` to request | Server-managed fields unchanged; out-of-contract input should be rejected |
| Self-approval | Requester calls approve endpoint on their own request | No valid approval created |
| Over-authority approval | Approver approves another tenant or exceeds limit | Rejected despite having `approve` permission |
| Edit after approval | Increase amount or change approved destination | Old revision is no longer sufficient to execute |
| Reuse approval | Attach one approval to another request | No second command created |
| Expired/invalidated approval | Run request past expiration or after policy revocation | No new command accepted |
| Grant revocation | Use stale tab after grant is revoked | Server-side check blocks new usage |
| Retry same key | Resend exact same request multiple times | One command and one business effect |
| Same key, different content | Change revision or ticket with same key | Reports conflict, does not execute new content |
| Different keys, same request | Two staff execute the same request | At most one command accepted |
| Refund balance race | Two transactions concurrently request remaining balance | Total refunded and reserved never exceeds captured amount |
| Split to evade threshold | Submit multiple small requests across orders | Cumulative limits enforced accurately under concurrency |
| Duplicate worker delivery | Replay the same outbox event | Does not re-invoke with a new business identifier |
| Payment provider timeout | Provider processes, but response is lost | Do not release reservation based on guesswork; retry or reconcile with same ID |
| Support session abuse | Use read-only session to change MFA or payout | Blocked and logs actual actor accurately |
| Batch with unauthorized objects | Mix permitted and unauthorized IDs | No unauthorized changes; outcome follows batch policy |
| Read result after losing permission | Idempotency retry after read permission revoked | Does not disclose data from stored response |

For concurrency tests, actively force overlap using barriers or test synchronization primitives. Two sequential requests do not prove concurrency safety.

After each case, inspect business records, execution commands, consumed approvals, reservations, outbox entries, and audit events. With a mock payment gateway, also check how many business transactions were created and the identifiers used on retries.

## 12. Designs Prone to Abuse

**An all-powerful support role.** Convenient initially, but fails to reflect distinct read, handling, and approval needs. Separate capabilities with different impacts, then bind tenant and object scope.

**Assuming having a ticket is enough.** Tickets can be user-created or attached to the wrong object. Verify ticket–customer–object relationships, state, and reason; identity verification and approvals remain separate conditions.

**Checking only at the API gateway.** Gateways usually lack the data to know remaining balances, revisions, or approval validity. Business services must protect themselves when invoked by workers and internal tools.

**Storing only an `approved=true` flag.** This flag does not show who approved, what content was approved, or whether it is still valid. Use an approval record bound to the specific request.

**Granting broad permissions to fix an operational bug.** A temporary exception can turn into standing access for months. Prefer task- and time-bounded grants; when tools lack a safe capability, fix the business workflow rather than opening arbitrary data-editing access.

**Letting support edit the database directly.** This path can bypass state machines, audits, and outboxes. For recurring tasks, build controlled business commands. For exceptional data fixes, require a dedicated workflow with scope, approval, verification, and a full trail.

**Thinking idempotency solves all abuse.** It handles repeating the same intent under a chosen identifier. It does not prevent creating multiple distinct intents to exceed limits or refund the wrong recipient.

**Treating logging as sufficient to allow dangerous actions.** Audits assist detection and investigation. They do not replace denying an action before an invariant violation occurs.

## 13. Applied Exercise

Design the workflow "support staff proposes a refund for a paid order" with these assumptions:

- There are multiple tenants; each staff member is assigned only certain tenants and customer groups.
- Specialists can directly refund at most 200,000 VND per request; cumulative rules must be separately defined.
- Cases exceeding the limit require another authorized person to approve.
- Customers may submit multiple tickets for the same order; workers and the payment gateway may time out.
- Support accounts may have permissions revoked at any time.

Produce the following deliverables:

1. A permission matrix covering at least read, propose, approve, execute, and view-result actions.
2. A list of invariants, including amount, tenant scope, separation of duties, and one command per request.
3. A state machine including a reservation state and how uncertain payment outcomes are represented.
4. An execution API contract that prevents altering approved content.
5. Transaction boundaries, idempotency keys, business deduplication constraints, and how cumulative limits are reserved.
6. Validity policies when an actor or approver has permissions revoked before and after command acceptance.
7. Required audit fields and at least eight tests covering permission errors, state errors, concurrency, and retries.

A compliant design must explain why a valid support account still cannot exceed object scope, reuse approvals, refund more than the captured amount, or create two effects from one request. At the same time, it must enable staff to complete assigned work through clear, traceable actions.
