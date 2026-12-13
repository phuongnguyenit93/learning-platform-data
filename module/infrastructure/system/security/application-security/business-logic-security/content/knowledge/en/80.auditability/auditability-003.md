# Actor context recording

## 1. Why is a single user ID not enough?

In business logic security, a record like "user u-17 approved refund R-420" can miss the most important facts: did u-17 log in directly, act on behalf of someone else, or merely arrive as an identity forwarded by an upstream service? Which permissions were checked? Which tenant does the refund belong to? Was the decision made before or after permissions were revoked?

**Actor context recording** is the practice of capturing the actor context bound to a specific business action and decision. This context must come from trusted, server-verified sources, sufficient to explain why the action was allowed or denied at that moment.

In the Auditability chapter of the business logic security module, the goal is not merely knowing "who called the API." It is linking identity with object-level permissions, business rules, resource state, and actual outcomes. For example:

- Who requested the refund and who approved it?
- Is the support agent acting under their own authority or on behalf of the customer?
- On whose initiative is a payment worker executing a request?
- Did a repeated request trigger another money transfer or simply return the previous result?
- Under which policy and on which order version was a price modification allowed?

An audit record containing an identity does not replace permission checks. Nor does it prove which physical person was sitting at the device, or prove that person's consent. Its value lies in explaining the system's decision based on actual evidence and trust levels.

After this lesson, learners should be able to design actor context, choose the right data sources, preserve traceability across services and queues, and avoid misattributing actors or leaking authentication secrets.

## 2. Running scenario: refund approval

Suppose a refund management system has these rules:

1. A refund may only be approved when in state **PENDING_APPROVAL**.
2. The approver must hold the **refund.approve** permission within the corresponding tenant and target object scope.
3. The requester must not self-approve their own request.
4. Delegation mechanisms must not be used to turn the same person into two independent approvers.
5. One business request produces only one effective approval result; retry attempts must be handled appropriately.

User u-17 creates refund R-420 in tenant t-a, then sends:

~~~http
POST /refunds/R-420/approve
Content-Type: application/json

{
  "actorId": "u-manager-42",
  "tenantId": "t-a",
  "expectedVersion": 8,
  "reason": "Approve refund"
}
~~~

If the application takes **actorId** from the body to check "approver differs from requester," an attacker can bypass the rule. If permission checks use the session identity while auditing records **actorId** from the body, the action might be blocked properly yet the evidence attributes it to the wrong person.

Handling must be unified:

- Actor identity comes from verified authentication context.
- Tenant in the URL, header, or body is only a requested selection; the server must verify access in that tenant.
- Requester, state, amount, and refund version come from authoritative data.
- Both the decision and the audit record use the exact same context snapshot used to evaluate the policy.

In new API designs, approval commands typically do not need a client-supplied **actorId** field. If an API needs **requestedApproverId** to assign future work to someone, that is the target of an assignment operation, not the identity of the person executing the current operation.

## 3. Distinguishing identities within an action

Do not collapse every concept into a single **userId** field.

| Concept | Question to answer | Example |
|---|---|---|
| Authenticated principal | Which subject was authenticated at the boundary under consideration? | User u-17 at public API; service refund-api at internal API |
| Initiating actor | Which subject initiated the business workflow chain? | u-17 submitting the initial request |
| Effective subject | Within whose authority or capacity is the system performing the action? | Impersonated customer; u-17 when acting directly |
| Executing service | Which software component executes the current step? | refund-api or refund-worker |
| Delegating actor | Who granted delegation, if the business model supports it? | Account owner granting scoped delegation |
| Target subject | Who or which account is affected by the operation? | Customer receiving the refund |
| Resource owner | Who owns or manages the business object? | Tenant t-a owning refund R-420 |

These concepts depend on the system's model, so the meaning and population rules for each field must be defined in the audit schema.

### 3.1. Direct operation

At the public API, u-17 authenticates and acts for themselves:

~~~text
authenticated principal = u-17
initiating actor         = u-17
effective subject        = u-17
executing service        = refund-api
delegation               = none
~~~

Do not fabricate a synthetic delegation relationship when the identities are identical.

### 3.2. Support agent acting on behalf of a customer

Agent support-9 opens a support session to view orders for customer-42:

~~~text
authenticated principal = support-9
initiating actor         = support-9
effective subject        = customer-42
executing service        = support-api
delegation/session ref   = support-session-78
~~~

If audit only logs customer-42, history might mislead investigators into thinking the customer performed the action themselves. The record must retain both the operating staff member and the represented customer.

A support session allowed to view orders does not automatically have permission to approve refunds. Delegation rights require their own action scope, target scope, expiration, and business restrictions.

### 3.3. Automated job

A scheduled job detects overdue refunds:

~~~text
authenticated principal = workload-refund-scheduler
initiating actor         = workload-refund-scheduler
effective subject        = service identity per permission model
executing service        = refund-scheduler
human initiator          = none
~~~

Do not assign the job to a default "admin" account just to fill a field. When there is no direct human initiator, the schema must be able to express that. Whoever originally configured the schedule may be a separate audit link; they are not automatically the actor of every subsequent run.

## 4. What to record and trusted sources

A useful actor context typically comprises the following groups of information. Not every event needs every field; select based on decision explainability and data collection limits.

| Group | Suggested fields | Source and notes |
|---|---|---|
| Subject identity | principalId, principalType, identityIssuer | Verified authentication result; use issuer and subject pair if subjects are not globally unique |
| Initiation source | initiatingActorId, initiatingActorType | From direct request or verified forwarding chain |
| Effective subject | effectiveSubjectId | From permission model and verified delegation relationship |
| Execution | serviceId, workloadId | Trusted deployment or workload identity |
| Tenant | selectedTenantId, resourceTenantId | Verified accessible tenant and actual tenant of the target object |
| Delegation | delegationId, supportSessionId, scope, expiresAt | Reference and necessary attribute snapshot of the verified grant |
| Step-up authentication | authenticationMethod, stepUpVerifiedAt | From authoritative authentication component, not client-declared flags |
| Permissions at decision | evaluatedRoles, evaluatedPermissions, scope | Roles/permissions and scope actually participating in evaluation |
| Policy | policyVersion, decision, reasonCode | Outcome of authorization and business-rule checks |
| Action and target | action, resourceType, resourceId | Standardized action name and appropriate object identifier |
| Request correlation | requestId, commandId, traceId, causationId | System-generated IDs or controlled propagated values |
| Timing | occurredAt, decisionAt, recordedAt | Server clock; distinguish decision time from recording time |
| Connection source | sourceAddress, trustedClientId | Record only when needed; determine source via trusted proxy configuration |
| Business outcome | outcome, resourceVersionBefore, resourceVersionAfter | Actual transaction outcome or denial outcome |

### 4.1. Permission snapshot vs. current permission list

Three months later, u-17 might have switched departments or had their account locked. Querying current roles during an investigation to infer past permissions can yield wrong conclusions.

Capture the information that participated in the decision at the time of the action:

- Verified identity and tenant scope.
- Relevant roles or permissions, along with their applicable scope.
- Policy version and reason code.
- Reference or necessary snapshot of the delegation grant.
- Verified evidence of step-up authentication if required by rule.

It is unnecessary to copy the entire user profile or every permission they hold. A versioned policy that depends on dynamic configuration such as approval limits still needs to record the limit used, or reference a preserved and protected configuration version. Having only **policyVersion** may not suffice to reconstruct the decision.

### 4.2. IP and User-Agent are not identities

IP addresses may belong to NAT or proxies; User-Agent strings can be spoofed. These fields assist in investigating access origins but must not substitute for authenticated identifiers.

Similarly, do not treat the first element of **X-Forwarded-For** as origin evidence unless the trusted proxy chain has been defined and configured. Accept forwarded information only per infrastructure policy; clearly classify trust levels.

### 4.3. Unverified values must be categorized separately

Unauthenticated requests have no valid authenticated actor. If recording the login name the client attempted to use is needed, store it in a separate field such as **claimedLogin**, with appropriate length limits and access control.

Never write that value into **authenticatedPrincipalId**. Markers for "client-claimed" and "system-verified" must be distinct in the schema, not merely in comments for human readers.

## 5. Trust boundaries and context capture timing

Actor context is constructed on the server after authentication and enriched once enough data is available to evaluate object-level permissions.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Policy
    participant D as Database
    participant J as Audit
    C->>A: Approval command and credentials
    A->>A: Authenticate, verify tenant and delegation
    A->>D: Read object with concurrency control
    A->>P: Verified subject, object, action
    P-->>A: Decision, reason, policy version
    A->>A: Create actor context snapshot for this decision
    alt Allowed and update succeeds
        A->>D: Business update + audit outbox in same transaction
        D-->>A: Commit
        A-->>C: Success
        D-->>J: Forward committed event via publisher
    else Denied
        A->>J: Record denial event via independent write path
        A-->>C: Return denial result
    end
~~~

The diagram depicts the logical flow; a publisher process reads the outbox and forwards events. The database does not emit events on its own without a corresponding mechanism.

### 5.1. Do not trust a header just because it has an internal-looking name

Fields like **X-User-Id**, **X-Tenant-Id**, and **X-Role** are untrusted if clients can supply them directly.

If a gateway forwards identity context to a backend, clear boundaries are required:

- The gateway authenticates the subject and strips or overwrites client-supplied identity headers.
- The backend accepts identity information only via the designed mechanism from trusted gateways or workloads.
- Direct access paths to the backend must also be controlled; merely "having a gateway in front" is insufficient.
- The backend still enforces permissions and business rules appropriate to the object.
- The origin and semantics of forwarded fields must be agreed upon.

A token with a valid signature must still be checked for issuer, audience, expiration, and relevant usage conditions. A signature does not turn arbitrary claims into permission to approve any object.

### 5.2. Same snapshot for permission checks and audit recording

Suppose an application checks permissions using tenant t-a, but the logger later reads tenant t-b from a mutated shared context. Audit will attach the wrong scope even though the initial check was right.

Context should be immutable data bound to the specific request or command. The audit snapshot must reflect the exact data evaluated by policy, not be reconstructed by re-reading roles, tenants, or delegation sessions after the decision has finished.

Rules involving state, version, or object creator must be evaluated on data sufficiently consistent with the update operation. Under concurrent updates, use appropriate transactions, locks, or version checks. An audit that records the right person while recording a decision based on stale state still fails business protection goals.

## 6. Example record of a denied self-approval

Below is an illustrative application-defined schema, not a mandatory standard. The authenticated principal at the public API boundary is u-17; refund-api is the executing service.

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-8f31",
  "eventType": "REFUND_APPROVAL_DENIED",
  "occurredAt": "2026-11-22T08:15:30.120Z",
  "recordedAt": "2026-11-22T08:15:30.124Z",
  "requestId": "req-731",
  "commandId": "cmd-882",
  "actor": {
    "authenticatedPrincipal": {
      "id": "u-17",
      "type": "HUMAN",
      "issuer": "identity-main"
    },
    "initiatingActorId": "u-17",
    "effectiveSubjectId": "u-17",
    "executingServiceId": "refund-api",
    "delegation": null
  },
  "tenant": {
    "selectedTenantId": "t-a",
    "resourceTenantId": "t-a"
  },
  "action": "refund.approve",
  "resource": {
    "type": "REFUND",
    "id": "R-420",
    "versionObserved": 8
  },
  "authorization": {
    "evaluatedRoles": ["REFUND_APPROVER"],
    "evaluatedPermissions": ["refund.approve"],
    "scope": {
      "tenantId": "t-a"
    },
    "policyVersion": "refund-approval-v7",
    "decision": "DENY",
    "reasonCode": "APPROVER_IS_REQUESTER"
  },
  "businessFacts": {
    "stateObserved": "PENDING_APPROVAL",
    "requestedBy": "u-17",
    "amountMinor": 750000,
    "currency": "VND"
  },
  "outcome": "DENIED"
}
~~~

In this example, the amount is expressed in the smallest currency unit by application convention; for VND here, one unit is one dong. Conventions must be explicit to avoid misinterpreting data.

The record explains that u-17 held the relevant permission yet was still denied due to the separation rule between requester and approver. **Having functional capability** and **being permitted to execute a specific state transition** are two distinct conditions.

The **businessFacts** fields contain only the data needed to explain the decision. In cross-tenant access or nonexistent-object scenarios, do not read extra out-of-scope data just to populate the schema. Use the format-validated requested object ID, an appropriate reason code, and only the level of detail the system is genuinely authorized to know.

Internal audit records may be more detailed than client responses. Never return this raw record over the API if it reveals resource existence, internal permissions, or another party's data.

## 7. Structuring Java code to avoid misattributing actors

The example below is Java-style pseudocode. Repository, policy, transaction, and journal classes are illustrative contracts, not ready-made library APIs.

A command from the client describes only the requested operation:

~~~java
record ApproveRefundCommand(
    String refundId,
    long expectedVersion,
    String reason
) {}
~~~

Identity is passed separately from the authoritative authentication and delegation-resolution component:

~~~java
record VerifiedActor(
    String authenticatedPrincipalId,
    String initiatingActorId,
    String effectiveSubjectId,
    String executingServiceId,
    String tenantId,
    String verifiedDelegationId
) {}
~~~

The name **VerifiedActor** does not create safety by itself. Only the component that authenticated and verified the delegation relationship may construct this object in the processing flow; never deserialize it directly from the client request body.

A processing flow can be structured as follows:

~~~java
ApprovalResult approve(
        ApproveRefundCommand command,
        VerifiedActor actor) {

    ApprovalAttempt attempt = transactions.required(() -> {
        Refund refund = refunds.findForUpdate(
            command.refundId(), actor.tenantId());

        // Policy covers permission, tenant, delegation, state,
        // requester, and expected version.
        Decision decision = policy.evaluateApproval(
            actor, refund, command.expectedVersion());

        // Snapshot captures the exact data used in the decision.
        ActorAuditContext context =
            auditContext.snapshot(actor, decision);

        if (!decision.allowed()) {
            return ApprovalAttempt.denied(
                events.denied(command, context, decision));
        }

        long versionBefore = refund.version();

        refund.approveBy(actor.effectiveSubjectId());
        refunds.save(refund);

        AuditEvent event = events.approved(
            command, context, decision,
            versionBefore, refund.version());

        // Same transaction as the refund update.
        auditOutbox.append(event);

        return ApprovalAttempt.approved(refund.id());
    });

    if (attempt.denied()) {
        // Separate durable write path, after the transaction above completes.
        denialJournal.record(attempt.denialEvent());
        throw new ApprovalDeniedException();
    }

    return ApprovalResult.approved(attempt.refundId());
}
~~~

Conditions for this example:

- **findForUpdate** must use appropriate reading and concurrency control. When the object is not found within the tenant scope, policy produces a denial decision without assuming the object exists.
- **policy.evaluateApproval** does not merely check roles. It enforces business invariants and conditions on the actual resource.
- Branches inside the transaction prior to allowance make no business modifications. The denial branch returns its result outside before raising an error to the client.
- **refund.approveBy** stores only the effective subject per the domain model. Audit still retains the actual operator; if the business table needs to query both, store two clearly defined fields.
- **auditOutbox.append** and **refunds.save** must participate in the same transaction. Function success is returned only after the transaction commits.
- **denialJournal.record** uses a durable storage path independent of the finished business transaction. Do not assume a standard logger call guarantees this.
- The snippet does not yet implement idempotency, cross-service forwarding, or all error branches; those parts require separate contracts as covered in later sections.

A common mistake is writing the audit record inside the same transaction and then throwing an exception to roll everything back. Consequently, the denial record is lost as well. Another mistake is writing "APPROVED" before commit: if the transaction fails, audit claims a change that never took effect.

For success events requiring tight consistency with business data, an outbox can hold the record in the same commit for subsequent forwarding. For denial or error events, a dedicated write path and clear error-handling rules are required. If the journal fails, the system must not report that it recorded successfully; choosing whether to reject the operation, buffer durably, or alert depends on the action type's requirements.

## 8. Delegation and impersonation: preserving the real operator

"Log in as customer" mechanisms often erase the actor's trail if the application replaces the entire current identity with the customer's. When that happens:

- Logs record only the customer even though a support agent performed the operation.
- Anti-self-approval rules may compare only the effective subject.
- A support session expires, yet background jobs continue using old delegation data.
- A forwarding chain drops the grant or expands permissions beyond the initial scope.

Delegation context should record the grant or support session reference, initiating subject, represented subject, verified scope, and necessary expiration info. When multiple delegation steps occur, maintain a bounded chain and verify each relationship; never accept an arbitrary actor list sent by the client.

For instance, u-17 created the refund. If u-17 can act on behalf of manager-42, checking only **effectiveSubjectId != requestedBy** yields a false answer about independence. Approval policies must examine the real operator and delegation chain per the separation-of-duties model.

One business option is prohibiting refund approvals during impersonation sessions. If the organization permits certain forms of delegated approval, it must explicitly model who may be represented, within what scope, and what independence conditions must still hold. Audit must accurately record that mode; never use audit existence to substitute for authorization conditions.

A staff-entered **reason** field provides investigative context, not proof that they are authorized. Support ticket codes must also be verified if they are a policy condition.

## 9. Across multiple services and asynchronous jobs

Consider the chain:

~~~text
u-17 -> refund-api -> queue -> refund-worker -> payment-service
~~~

At refund-api, the direct principal may be u-17. At payment-service, the direct principal is usually the refund-worker workload. Retaining only the immediate principal prevents investigators from knowing who initiated the business action; retaining only u-17 hides which workload executed the payment step.

Each step must preserve the correlation chain and add information about the current boundary:

- Identity of the workload sending or executing this step.
- Initiating actor and effective subject with verified origin.
- Delegation reference still meaningful to this step.
- Command ID, message ID, causation ID, and prior event reference.
- Request acceptance timestamp, processing timestamp, attempt count, and decision at the current step.

Do not trust an **initiatingActorId** field inside a message solely because the message came from a queue. Producer control, source authentication, and envelope integrity protection must be enforced per the architecture. The receiving service still checks the workload's calling permissions and the business conditions of the step it owns.

### 9.1. When are permissions evaluated?

Clarify whether a job uses authority accepted at enqueue time or must re-verify at execution time:

- **Authorize at intake time:** store the decision or a scoped, time-bounded authorization. The worker verifies the command remains valid and uncanceled per policy.
- **Re-verify at execution time:** the worker evaluates current permissions before producing effects. Audit records both the original initiation source and the new decision.

This is a business choice. Never assume an unexpired token or an old message always authorizes payment. Nor should access tokens or refresh tokens be stored in audit logs to "reuse later."

If a job is denied because permissions were revoked, the event must show the original initiator, executing workload, and denial reason at runtime.

### 9.2. Do not use thread-locals as the single source of truth

In Java applications using thread pools, callbacks, or reactive streams, subsequent work may run on another thread, or an old thread may be reused for another user.

MDC can help attach fields to application logs, but it should not be the sole source deciding who holds permissions or who the audit actor is. Pass immutable context explicitly or use propagation mechanisms with clear contracts. Thread-bound context must be cleared in **finally** blocks and tested across asynchronous boundaries.

A record for tenant t-b carrying an **actorId** from a prior request of tenant t-a is a severe audit bug, even if it occurs only occasionally under concurrency.

## 10. Duplicate requests, retries, and idempotency

Distinguish **execution attempts** from **committed business effects**.

Suppose a client calls approve three times due to timeouts:

- There may be three events recording the respective attempts or decisions.
- Only the number of effective state transitions permitted by the idempotency contract may occur, usually one for the same command.
- Events must link to the original command and result.
- Returning an already existing result must not be recorded as a new approval.

An idempotency key is not proof of identity or permission. Before returning a stored result, verify that the caller is authorized to receive the result in the corresponding scope.

Deduplication scope typically includes tenant, action type, appropriate subject, and key. When an action depends on initiating identity or delegation relationship, the contract must account for those differences too. No single key combination fits every system.

For instance, u-18 reusing u-17's key must not receive u-17's sensitive result merely because the key strings match. The same caller reusing a key with a different payload or delegation context must also be handled per defined conflict rules.

Audit can record:

~~~text
attemptId           = attempt-3
commandId           = cmd-882
outcome             = REPLAYED_RESULT
originalEventId     = evt-approved-91
currentCaller       = verified identity of this call
originalActor       = taken from protected original record, if needed for explanation
businessEffectCount = does not increment due to replay
~~~

This illustrates semantics, not a requirement to have a counter field in the schema. The original record keeps the original actor; the replay call has its own actor context. Never overwrite the old event's actor with the latest caller.

Outbox publishers and consumers can also deliver duplicates. Use stable event identifiers and appropriate deduplication so a single committed event is never turned into multiple effects or multiple records representing distinct approvals.

## 11. Sensitive data, integrity, and limits of evidence

### 11.1. Collect just enough

Do not log access tokens, refresh tokens, session cookies, passwords, OTPs, API keys, or full authorization headers. Never store raw delegation credentials in audit logs.

Prefer stable IDs and controlled references over copying emails, phone numbers, addresses, or complete profiles. Even internal identifiers and IP addresses can be sensitive data; read permissions, retention periods, and intended usage must be defined.

Do not embed the entire request body if you only need to know who edited a price, which object was edited, from what price to what price, and under what permission. For free-form notes, enforce length limits, use structured data, and handle control characters to prevent log injection. Audit viewing interfaces must escape content on display.

### 11.2. Protect write paths and read paths

A good schema helps little if clients can send an "approved" event directly into the same audit store without source controls.

Restrict which components may emit events, record the emission source, and protect integrity in transit. Read permissions on audit history must also be scoped; someone permitted to view a refund is not necessarily allowed to view all support agent details or cross-tenant activity.

Append-only storage, segregated permissions, or integrity verification can assist tamper detection. If using hash chains or signatures, manage keys and verification points properly. A hash chain that an attacker can modify entirely and recompute does not by itself create tamper-evident proof.

### 11.3. Time and ordering must be explainable

Record timestamps using a uniform convention, such as UTC, and distinguish:

- When the event or decision occurred.
- When the audit store ingested the record.
- When a message was processed if delayed.

Timestamps across services can drift or arrive out of order. Additionally use resource versions, command IDs, and causal links to reconstruct the sequence of operations. A shared trace ID helps correlate, but does not prove two events share the same permissions or the same verified actor.

### 11.4. Recording does not equal observing every operation

If someone with database access edits a price directly, an API-layer actor record does not appear automatically. Identify modification paths outside the application and add corresponding audit sources per system scope.

If an account is compromised, audit can prove the system processed the action under that identity and which authentication method was used. It does not by itself prove the real account owner deliberately performed the action. Investigative conclusions must respect this limitation.

## 12. Test scenarios during implementation

The scenarios below are for designing tests for a real implementation. They do not imply the pseudocode in this lesson has been executed.

| Scenario | Business behavior to verify | Actor context evidence required |
|---|---|---|
| Client sends manager's actorId | Does not use self-declared field to escalate privilege or bypass rules | Principal and initiator remain the authenticated user |
| Creator attempts self-approval | Blocked despite holding approval permission | Violated rule, requester, and verified actor |
| Change tenant or target object ID | Does not operate on or fetch out-of-scope results | Verified tenant, requested identifier, and appropriate reason code |
| Staff acting on behalf of customer | Allowed only within grant or support session scope | Both staff member, effective subject, and delegation reference |
| Use delegation for self-approval | Does not create fake independence | Real operator and delegation relationship involved in decision |
| Permissions change after enqueue | Behavior matches chosen permission evaluation model | Decision at command intake and at execution when required |
| Two concurrent requests | No state transition violating invariant | Actor of each attempt, observed version, and commit result |
| Retry same command | No additional business effect | Replay links to original result; original actor unmodified |
| Another user uses same key | No result leakage or misattributed permission | Current actor, scope check, and rejection or conflict outcome |
| Transaction rollback | No event asserting committed success appears | Denial or error event with distinct semantics when needed |
| Worker redelivers message | Does not re-create completed effect | Stable message or event ID, workload, and initiation chain |
| Thread pool reuses thread | Does not mix users or tenants | Actor context per request is isolated |
| Unauthenticated request | Does not assign claimed name as authenticated actor | Actor unidentified; self-declared data in separate field if needed |
| Note contains newlines or HTML | No forged log lines or harmful display markup | Content bounded, structured, and safely displayed |
| Journal or publisher fails | Does not misreport audit assurance level | Outbox retains data for forwarding or emits appropriate error signal |

During testing, cross-check business behavior against audit contents. Checking only that "a log line exists" fails to catch bugs like right permission but wrong actor, right actor but wrong tenant, or logging success before transaction rollback.

## 13. Design checklist for a sensitive action

Before applying to price edits, money transfers, approvals, or permission changes, answer:

1. Which identity is authenticated at each boundary, and which source has authority to confirm it?
2. Are initiating actor, effective subject, and executing service distinguished?
3. Are tenant and object-level permissions verified using authoritative data?
4. Does delegation context preserve the real operator, scope, and separation-of-duties conditions?
5. Does the record use the exact snapshot involved in the decision, including policy version and necessary facts?
6. Are success events consistent with commit; do denial events survive rollback?
7. Across queues, are initiation origin, execution source, and point-in-time permission evaluation rules preserved?
8. Do retries link to the original result without altering the old actor or leaking data to someone else?
9. Is data sufficient for investigation without containing credentials, excess payloads, or out-of-scope info?
10. Do audit readers understand the trust level, evidence limits, and modification paths outside the application?

Actor context is valuable when it explains who the system verified, who actually initiated or delegated, within what scope, under which decision, and with what outcome. That design must accompany invariant enforcement; storing history cannot compensate for a skipped business rule.
