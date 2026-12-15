# Sensitive transaction: Authorization for Sensitive Transactions

## 1. What is a sensitive transaction?

A sensitive transaction is an operation that can have major or hard-to-reverse consequences for an organization's money, data, access permissions, or operations. Examples include transferring funds, issuing refunds, changing payout accounts, exporting customer data, deleting critical records, granting administrative privileges, modifying security configurations, or approving a high-value request.

These operations must be protected by explicit server-side authorization policies. A validly authenticated user is not automatically permitted to perform every operation; a user authorized to create a transaction is not necessarily permitted to self-approve it. The system must evaluate the **subject, action, resource, and context**, while controlling the entire lifecycle from request creation to execution.

Within the scope of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, this lesson connects RBAC, ABAC, object-level permissions, and tenant-level permissions with enforcement, policy management, auditing, and testing. After this lesson, learners can:

- Classify sensitive operations and define policies for each action.
- Distinguish between authentication, step-up authentication, business approval, and authorization decisions.
- Design rules based on roles, attributes, ownership, tenant, limits, and risk context.
- Bind approval to the exact transaction content, prevent post-approval data tampering, and defend against replay.
- Enforce server-side permission checks at the appropriate time, record audit trails, and test privilege bypass paths.

## 2. Authentication, authorization, and approval are three distinct decisions

Protection mechanisms are often collectively referred to as "transaction confirmation," yet they answer different questions:

| Mechanism | Question to answer | Example |
| --- | --- | --- |
| Authentication | Who is using this session? | Signing in with a password and passkey |
| Step-up authentication | Has the subject re-proven account control at a higher assurance level? | Requiring WebAuthn or MFA before changing a beneficiary |
| Authorization | Is this subject allowed to perform this action on this resource in the current context? | A payment clerk is allowed to create an order within an assigned limit |
| Business approval | Has the transaction obtained sufficient approvals according to workflow rules? | An independent controller approves a payment order created by someone else |
| Execution control | Is the request still valid, unused, unexpired, and unchanged? | Executing only the exact version of the transaction that was approved |

Successfully signing in or completing MFA **does not automatically grant permission** to transfer funds, export data, or modify administrative privileges. Likewise, a manager clicking "Approve" is insufficient if that manager lacks authority to approve that transaction type, within that tenant, or within that limit. The server must verify each corresponding condition.

## 3. Classifying actions and determining control levels

Not every operation requires a multi-person approval workflow. First, identify the potential consequences if an operation is abused, performed by mistake, or hijacked. Evaluation can follow these dimensions:

- **Impact:** monetary value, record count, data sensitivity, and the privileges granted by the operation.
- **Reversibility:** whether it can be undone automatically, requires third-party intervention, or is nearly impossible to recover.
- **Scope:** a single resource, multiple users, an entire tenant, or the whole system.
- **Context:** whether the device and session are trusted, whether anomalies are present, and whether the transaction exceeds limits or occurs outside normal workflows.
- **Business/regulatory requirements:** separation of duties rules, number of approval tiers, retention, and auditing.

Example starter matrix:

| Action | Suggested control level | Conditions to consider |
| --- | --- | --- |
| View balances or standard records | Read permission by role/tenant | Active account and membership |
| Create a transfer draft | Order creation permission | Source account within scope, creation limit |
| Submit a transfer order | Permission check and possible step-up | Limits, recipient, session, order state |
| Approve a high-value transfer | Independent approval and approver permission check | No self-approval, sufficient approvers, and within limit |
| Change beneficiary | Step-up and/or waiting period | User verification, anomaly detection |
| Bulk export sensitive data | Special permission, possibly requiring approval | Data scope, purpose, tenant, logging |
| Grant admin privileges or disable MFA | Privileged workflow, additional approval | Separation of duties, time bounds, and auditing |

This matrix is only a starting point. Actual policies must be confirmed by business and security owners, specifying thresholds, exceptions, and accountable parties. Avoid using a single generic flag such as `is_admin` or `is_sensitive` as the sole decision factor for all action types.

## 4. Permission decision model: subject – action – resource – context

For a payment order, the decision can be modeled as follows:

```text
authorize(subject, action, resource, context)

subject:
  user_id, tenant_membership, roles, groups, employment_status

action:
  payment.create, payment.submit, payment.approve, payment.execute

resource:
  payment_id, source_account, amount, currency, beneficiary, tenant_id

context:
  session_assurance, device_trust, risk_score, time,
  approval_state, policy_version, transaction_version
```

RBAC determines which roles are allowed to create, submit, or approve transactions. ABAC adds conditions such as individual limits, employment status, business hours, currency, country, or risk level. ACL/resource relationships determine whether a user has access to a specific source account or record. Tenant boundaries confine the entire decision to the organization in which the user is operating.

Example readable policy:

```text
canSubmitPayment(user, payment, context) =
    authenticated(user)
    AND activeMember(user, payment.tenant_id)
    AND roleAllows(user, "payment.submit")
    AND canAccessAccount(user, payment.source_account_id)
    AND payment.status == "DRAFT"
    AND payment.amount > 0
    AND payment.amount <= user.submit_limit
    AND payment.tenant_id == context.active_tenant_id
    AND context.session_assurance >= requiredAssurance(payment)
```

Approval conditions must be evaluated separately:

```text
canApprovePayment(approver, payment, context) =
    authenticated(approver)
    AND activeMember(approver, payment.tenant_id)
    AND roleAllows(approver, "payment.approve")
    AND approver.id != payment.created_by
    AND approver.approval_limit >= payment.amount
    AND payment.status == "PENDING_APPROVAL"
    AND approvalPolicySatisfiedBy(approver, payment, context)
```

These two expressions only illustrate structure. In a real system, you must clearly define currency units, rounding, daily limits, account types, deny rules, approval groups, and how missing or stale attributes are handled. Default to deny when there are insufficient reliable facts to make a decision.

## 5. Limits and multi-tier approvals

Limits must be tied to specific actions and scopes. For example, an employee might be allowed to create orders up to 100 million VND, a manager might be allowed to approve up to 500 million VND, and larger transactions might require two independent approvers. These figures are illustrative examples, not universal thresholds for all organizations.

| Limit type | How it is applied |
| --- | --- |
| Creation limit | Caps the monetary amount or record count a creator may submit |
| Approval limit | Caps the value a single approver may authorize |
| Cumulative limit | Total value per day, week, or accounting period |
| Resource-based limit | Limit on a specific source account, project, or tenant |
| Risk-based limit | Lowers thresholds or requires additional approvals when risk signals are present |

In the **maker-checker** model, the transaction creator must not self-approve their own transaction. Under the **four-eyes principle**, at least two different individuals must perform the designated roles. A transaction may require multiple tiers: department manager, financial controller, and final authorizing authority.

When verifying "two different individuals," use stable subject identifiers verified by the server. Do not rely merely on comparing two sessions, two devices, or two display emails. If one account holds multiple roles, that account is still a single subject. If business rules also require separation across interest groups or organizational units, the policy must check those relationships.

Approval rules must define:

- Minimum number of approvers and permitted groups/roles.
- Whether one person is allowed to hold multiple approval tiers.
- How to handle an approver being disabled or having their role changed mid-workflow.
- Approval expiration window and transaction expiry conditions.
- Whether modifying the amount, recipient, source account, or critical fields invalidates prior approvals.

By default, any material change must create a new transaction version and invalidate approvals tied to the previous version.

## 6. Binding approval to the exact transaction content

A critical vulnerability occurs when a user approves one set of details, yet the server executes another. For example, the confirmation screen displays a transfer of 5 million VND to recipient A; after confirmation, another request changes the amount to 500 million or switches the recipient to B. If the approval is bound only to `payment_id`, the system may apply the prior approval to the altered content.

Approval must bind to the **version and critical fields** of the transaction. At minimum, this can include:

- Transaction ID and tenant.
- Source account, beneficiary, or destination.
- Amount, currency, and fees if fees affect the decision.
- Action type, resource type, and critical execution conditions.
- Transaction version, creation timestamp, expiration time, and single-use nonce/challenge.

One way to represent this is to produce a canonical representation of the transaction data and then compute a digest over it:

```text
transaction_digest = HASH(
    canonical_encode(
        tenant_id,
        payment_id,
        transaction_version,
        source_account_id,
        beneficiary_id,
        amount_minor_units,
        currency,
        action,
        expires_at
    )
)
```

`amount_minor_units` is an integer in the currency's smallest unit (for example, dong or cents), avoiding floating-point precision errors. `canonical_encode` must have fixed rules for field ordering, encoding, null values, and numeric representation. Do not concatenate strings ad hoc before hashing.

The server stores the digest and version alongside the approval record. At execution time, the server recomputes the digest from the current transaction record and compares them. If any critical field has changed, the digest no longer matches and the transaction must return to the approval workflow. If using digital signatures or WebAuthn confirmation bound to a challenge, the challenge must also bind the digest, expiration, and nonce; never reuse a single generic signature to confirm unrelated payloads.

**Do not trust display data sent back by the client.** The server must fetch the authoritative transaction record, compute the digest itself, and determine which fields must be displayed/confirmed. An "I agree" button or a `confirmed=true` boolean from the browser does not prove the user approved the exact amount and recipient.

## 7. Step-up authentication and transaction confirmation

Step-up authentication requires the user to re-prove control over their account using a factor or method with an assurance level suited to the risk. For example, requiring a passkey/WebAuthn before changing a payout account or executing a transaction above a threshold.

A step-up policy should specify:

1. Which actions trigger the step-up authentication requirement.
2. The required assurance level and accepted authentication methods.
3. The lifetime of the step-up result, action scope, and reuse conditions.
4. Which changes invalidate a prior authentication result.
5. How to handle cases where the authentication provider or device is unavailable.

A session that has just completed step-up should not be treated as authorized to perform every sensitive operation. For example, step-up for changing an email address is not necessarily sufficient for a high-value fund transfer. Step-up evidence must bind to the subject, session, timestamp, assurance level, and action scope as defined by policy.

For high-risk transactions, clearly display the exact content to be executed and require user confirmation. Whenever feasible, use transaction confirmation mechanisms so that authentication evidence binds to the content digest. This serves as a content-tampering defense; it still does not replace authorization decisions or business approvals.

## 8. Secure server-side processing flow

```mermaid
flowchart TD
    A[User creates request] --> B[Server authenticates and identifies tenant]
    B --> C[Check create/submit permission and limits]
    C --> D{Step-up required?}
    D -- Yes --> E[Perform step-up authentication]
    E --> F[Verify evidence and scope again]
    D -- No --> G[Save transaction version]
    F --> G
    G --> H{Approval required?}
    H -- Yes --> I[Wait for authorized approver]
    I --> J[Verify independence and bind approval to digest]
    J --> K{Conditions met?}
    K -- No --> L[Reject or await additional approvals]
    K -- Yes --> M[Re-check permissions and state at commit time]
    H -- No --> M
    M --> N{Digest, limits, state still valid?}
    N -- No --> O[Cancel or require re-confirmation]
    N -- Yes --> P[Execute atomically and write audit log]
```

An implementation flow can be divided into the following steps:

**Step 1 – Identify subject and tenant.** The server extracts identity from a verified session or token. The active tenant must be matched against current membership and the target resource; do not trust client-asserted `user_id`, `role`, or `tenant_id`.

**Step 2 – Check creation and submission permissions.** The PEP at the endpoint calls the PDP or internal policy engine to evaluate the specific action on the resource. Enforce limits, account status, source account access, and contextual conditions.

**Step 3 – Create a versioned transaction record.** The server normalizes and persists critical fields. Every material edit increments `transaction_version`; never allow the client to directly modify an approved status.

**Step 4 – Perform step-up authentication if required.** The server generates a random, time-bounded challenge bound to the subject and transaction content. The server verifies the result from the authentication provider, marks the challenge as used, and stores the necessary evidence.

**Step 5 – Collect approvals.** Each approver is independently authenticated and authorized. The system verifies separation of duties, limits, required approver count, and the digest/version they approved.

**Step 6 – Re-verify before execution.** Within an appropriate data transaction boundary, the server checks state, version, digest, current permissions, cumulative limits, expiration, and approval count. If policy or membership changed, prior decisions may no longer be valid.

**Step 7 – Execute and record.** Transition state and create the execution command consistently, using an idempotency key to prevent duplicate processing. Record an audit event with a correlation ID and outcome. When calling external systems, use an outbox/retry pattern and explicit states so transactions are not dispatched twice.

## 9. State machine and workflow integrity

The client must not be allowed to choose the transaction state directly. The server controls valid state transitions:

```text
DRAFT
  -> PENDING_STEP_UP
  -> PENDING_APPROVAL
  -> APPROVED
  -> EXECUTING
  -> EXECUTED

Possible branches:
PENDING_* -> REJECTED
PENDING_* -> CANCELLED
PENDING_* -> EXPIRED
APPROVED  -> PENDING_APPROVAL   (if material content changes)
EXECUTING -> FAILED / UNKNOWN   (when external system outcome is unclear)
```

This is an illustrative state machine. Unnecessary steps may be skipped according to policy, but every state transition must have conditions, an acting subject, and an audit trail. Never allow jumping directly from `DRAFT` to `EXECUTED` by tampering with a field in the request.

| State | Typical transition conditions |
| --- | --- |
| `DRAFT` | Creator has permission; data is valid |
| `PENDING_STEP_UP` | Transaction requires higher authentication assurance |
| `PENDING_APPROVAL` | Transaction version is locked for review |
| `APPROVED` | Sufficient valid approvers, no separation-of-duties violation |
| `EXECUTING` | Permissions, limits, digest, expiry, and state re-verified |
| `EXECUTED` | Execution confirmation received from authoritative system |
| `REJECTED/CANCELLED/EXPIRED` | Workflow closed; old approvals/challenges cannot be reused |

Under concurrent updates, use optimistic locking or appropriate locks so only one valid request transitions the state. For example, two approvers submitting the final decision simultaneously or two concurrent execute requests must never trigger two fund transfers. Check `version` in the update statement and verify the expected affected row count.

## 10. Anti-replay, duplicate handling, and mid-flight failures

Sensitive transactions typically traverse networks, queues, and external services. Requests may be resent due to timeouts, double clicks, or worker retries. You must distinguish **resending the same request** from **creating a new transaction**.

- Use a unique idempotency key per execution intent; store the key alongside subject, tenant, action, and outcome. Reusing a key with a different payload must be rejected.
- Step-up challenges and approval nonces must have expirations, be single-use, and be marked consumed atomically.
- Do not treat a client failing to receive a response as proof that the transaction failed. If the external system state is unknown, query its status or reconcile before retrying.
- Use a transactional outbox or equivalent mechanism to couple internal state changes with event emission; consumers must be idempotent.
- Never allow reusing an approval belonging to another transaction, another tenant, or another version.

Example API contract:

```http
POST /payments/{paymentId}/execute
Authorization: Bearer <access-token>
Idempotency-Key: 7e8...unique-value
Content-Type: application/json

{
  "expectedVersion": 4,
  "approvalDigest": "server-issued-reference"
}
```

The server must load the transaction and approvals itself, recompute the digest, and verify permissions and state. `expectedVersion` detects concurrent modifications; `approvalDigest` serves only as a reference to look up server-stored evidence, not a client-supplied value trusted at face value. Never place secrets, OTPs, or step-up tokens in URLs or logs.

## 11. Execution-time permission checks and TOCTOU bugs

TOCTOU (time-of-check to time-of-use) occurs when a condition is checked at one time but the resource is used later after state has changed. For example, an approver had permission at 10:00, was removed from the group at 10:02, yet the transaction executes at 10:05 based on the old approval.

To reduce this risk:

- Explicitly define which policies must be re-evaluated at `submit`, `approve`, and `execute`.
- Check membership, roles, ACLs, account status, limits, and tenant according to consistency requirements at commit time.
- Bind approvals to version and digest; material content changes invalidate prior approvals.
- Use transactions/optimistic locking so checks and state transitions cannot be interleaved by a competing request.
- For decisions depending on external services, store policy version, timestamp, fact source, and validity rules; define how stale facts are handled.

Not every policy requires calling every external service inside the same database transaction. Identify the authoritative fact source, required consistency level, and acceptable staleness window. For high-impact transactions, when a mandatory condition cannot be verified, halt execution and move to a state requiring resolution rather than relaxing permissions.

## 12. Auditing, notifications, and privileged access

Audit logs must answer who did what, on which resource, when, in which tenant, under which policy, and with what outcome. A useful audit event typically includes:

- `event_id`, `correlation_id`, timestamp, and event type.
- Subject ID, relevant roles/groups at decision time, and tenant ID.
- Action, resource ID, transaction version, and approved digest.
- Allow/deny decision, reason by policy code, policy version, and necessary fact sources.
- Step-up/approval reference, approver ID, before/after states, and appropriately masked or hashed idempotency key.
- Execution outcome, external system response code, and reconciliation details.

Never log passwords, OTPs, access tokens, secrets, full card data, or full sensitive payloads. Restrict audit read permissions, protect integrity, set retention policies, and monitor log modification/deletion. Application logs aid investigation but do not replace transaction controls.

Notifications to creators and approvers should state the status, deadline, and fields needing confirmation. Notification content must not become a channel for unauthorized data disclosure; links in emails or notifications must still require authentication and permission checks when opened.

For **break-glass** (emergency access), grant privileges only within a bounded scope and duration, require a justification, write dedicated audit logs, alert accountable owners, and conduct post-incident review. Never turn emergency accounts into permanent roles or mechanisms to bypass all policies. When overrides outside normal workflows are needed, predefine permitted actions, revocation procedures, and independent reviewers.

## 13. Common design pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Checking only whether the user is logged in | Valid users invoke unauthorized actions | Server-side authorization by subject/action/resource/context |
| Treating MFA success as transaction permission | Account holders bypass limits or tenant boundaries | Separate step-up from authorization policies |
| Checking permissions only at draft creation | Revoked permissions still allow execution | Re-check at sensitive milestones, especially commit |
| Binding approval only to transaction ID | Content can be altered after approval | Bind approval to digest and version of critical fields |
| Allowing creators to self-approve | One person controls the entire workflow | Maker-checker and stable subject ID checks |
| Trusting `role`, `limit`, `tenant_id` from client | Users escalate privileges or limits | Retrieve attributes from authoritative server sources |
| Lacking replay/double-submit protection | Transaction executes multiple times | Idempotency, single-use nonces, and atomic state updates |
| Validating approvals after approver loses access | Decisions rely on expired authority | Define approval validity clearly and re-check per policy |
| Logging OTPs/tokens or full payloads | Logs become a leakage vector | Redact, minimize, and restrict audit access |
| Failing open when PDP errors | Transactions proceed without verified permissions | Fail closed on mandatory conditions; explicit error states |

## 14. Testing sensitive transaction authorization

Testing must cover permission decisions, approval workflows, and data integrity. Create fixtures with two tenants, a maker, a same-tenant approver, a cross-tenant approver, a low-limit user, a user with revoked membership, and a transaction that already has an approval.

| Scenario | Expected outcome |
| --- | --- |
| Unauthenticated user submits order | Denied; no transaction created or executed |
| User with read role lacks `payment.submit` | Cannot submit order |
| Creator calls approve endpoint for own order | Denied by maker-checker |
| Cross-tenant approver | Cannot approve transaction |
| Amount exceeds creator or approver limit | Denied or escalated per policy |
| MFA succeeds but user lacks action permission | Still denied |
| Amount/recipient modified after approval | Digest/version mismatch; re-approval required |
| Reusing expired or consumed challenge/approval | Denied |
| Two concurrent execute requests sent | Only one execution takes effect |
| Reusing idempotency key with different payload | Denied and anomaly logged |
| Role or membership revoked before commit | Transaction not executed if policy requires current authority |
| Mandatory PDP or membership source fails | Not executed while permissions cannot be verified |
| Client sets `status=APPROVED` or `EXECUTED` | Server ignores/rejects unauthorized change |
| External system times out after receiving order | Reconcile status; retry does not create a second transaction |
| Break-glass account used | Bounded, audited, alerted, and followed by review |

Some invariants useful for automated testing:

```text
assert execute(payment) implies authorize(actor, "payment.execute", payment) == ALLOW
assert execute(payment) implies payment.digest == approved_digest
assert execute(payment) implies approvals_satisfy_policy(payment)
assert execute(payment) implies payment.version == approved_version
assert count_successful_executions(idempotency_key) <= 1
assert approver_id != creator_id when maker_checker_is_required
```

Beyond unit tests for policies, write integration tests calling APIs with multiple subjects and tenants; test payload tampering, request replay, concurrency, mid-flow permission revocation, and simulated timeouts. Inspect audit events to ensure deny, approve, and execute decisions are traceable without leaking secrets.

## 15. Practice exercise and implementation checklist

**Exercise:** Design a transfer approval API for tenant `Acme` with three roles: `PAYMENT_MAKER`, `PAYMENT_APPROVER`, and `PAYMENT_EXECUTOR`. Makers can create orders up to a configured limit; transactions exceeding a single approver's limit require two distinct approvers. Transaction records include source account, recipient, amount, currency, and version.

Implement or describe:

1. Policies for `create`, `submit`, `approve`, `reject`, `cancel`, and `execute` by subject, action, resource, and context.
2. Step-up rules for high-risk transactions; explain why MFA does not replace authorization.
3. Digest computed from canonical transaction data and stored alongside each approval.
4. State machine with version control, expiration, and approval invalidation when critical fields change.
5. Idempotency for the execute endpoint and reconciliation handling when the external payment system times out.
6. Test suite covering cross-tenant access, self-approval, over-limit orders, post-approval payload tampering, replay, and pre-commit permission revocation.

Before production deployment, confirm the following questions:

- Which actions are classified as sensitive, and who owns those policies?
- Who may create, submit, approve, cancel, and execute; is separation of duties enforced?
- How are limits calculated per person, account, tenant, and time period?
- How are step-up evidence and approvals bound to subject, version, and content?
- Which permission conditions are re-checked immediately before commit?
- Under what conditions do data or policy changes invalidate prior approvals?
- Do anti-replay, concurrency, and retry mechanisms guarantee at-most-once effective execution?
- Does the audit trail contain sufficient investigative detail and protection against unauthorized access or tampering?

**Key takeaway:** Sensitive transactions require a verifiable chain of decisions: the subject is authenticated, the action is authorized for the resource and context, approval is bound to the exact content version, the approval workflow satisfies policy, and the server re-verifies before execution. Step-up, approval, authorization, idempotency, and auditing complement one another to protect the entire transaction lifecycle.
