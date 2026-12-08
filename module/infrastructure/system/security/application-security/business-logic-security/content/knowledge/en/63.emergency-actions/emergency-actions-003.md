# Emergency action confirmation

## 1. Objectives and scope

In the **Emergency Actions** chapter, emergency action confirmation is the step that helps an operator understand and approve a high-impact change before the system executes it. Examples include freezing outgoing transfers, disabling a set of credentials, or disconnecting an abused integration.

For business logic security, the confirmation step must become a condition verified by the backend. A dialog with a “Confirm” button only assists user interaction; if the API still accepts direct execution requests, an attacker can bypass the entire dialog.

After this lesson, learners can:

- Identify the data that must be bound to a confirmation: actor, tenant, target object, action, parameters, version, and expiration.
- Design a prepare, confirm, and execute flow that the client cannot skip or tamper with between steps.
- Coordinate object-level authorization, step-up authentication, approval, and business invariant checks.
- Use transactions and idempotency to handle double-clicks, retries, and concurrent requests.
- Test emergency action abuse and verify actual effects after command acceptance.

The endpoints, state names, durations, and policies below represent an illustrative design. When applying them, derive them from the specific business model and operational requirements.

## 2. What must confirmation prove?

A confirmation is meaningful when the backend can answer:

> Which specific action did this person approve, on which exact target object, with what parameters and limits, and is that approval still valid at execution time?

The following concepts must not be used interchangeably:

| Mechanism | Question answered | Limitation |
| --- | --- | --- |
| Authentication | Who is using this session? | Successful login does not mean being permitted to freeze every tenant. |
| Authorization | Is this person allowed to perform the action on this object? | Having permission does not prove they reviewed and accepted the command content. |
| Step-up authentication | Is there sufficiently fresh identity proof for a sensitive operation? | Completing MFA does not by itself create business permission. |
| Approval | Has an authorized person permitted this proposal? | Approving an old proposal does not cover a modified proposal. |
| Confirmation | Has the operator accepted the exact prepared execution content? | Typing a confirmation phrase does not replace authorization or approval checks. |
| Idempotency | Does resending the same request create an additional effect? | An idempotency key does not make an unauthorized request valid. |

OWASP recommends controlling transaction authorization server-side, protecting transaction data, performing final checks before execution, and limiting the validity of per-operation evidence. These principles serve as a reference basis for confirming emergency operations. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 3. End-to-end scenario: freezing outgoing transfers

Suppose the system detects signs of account takeover at tenant `T-17`. The on-call responder needs to activate `FREEZE_OUTGOING_TRANSFERS` on scope `PAYMENT_SCOPE-17` of that tenant.

Example business contract:

- Block acceptance of new outgoing transfer orders in the selected scope.
- Continue receiving funds and reconciling under current policy.
- Do not automatically reverse completed transactions.
- Orders already accepted before the freeze point follow a separate handling process.
- Do not automatically reopen transfers solely because the confirmation window expired.

The preparation screen displays server-generated content:

```text
Action: Freeze outgoing transfers
Tenant: T-17 — Illustrative Company
Scope: PAYMENT_SCOPE-17
Current state: Outgoing transfers enabled
Scope policy version: 42
Reason: Suspected operational account takeover
Incident reference: INC-2048
Effect: Block acceptance of new outgoing transfer orders in this scope
Limits: Does not automatically cancel accepted orders or reverse completed transactions
Confirmation validity: Until the server-displayed timestamp
```

There are three distinct time concepts here:

1. **Confirmation lifetime:** the time window during which the operator may accept the displayed proposal.
2. **Freeze policy effective time:** the point when the system starts enforcing the block on new orders.
3. **Emergency authority lifetime:** the time window during which the operator holds emergency permission to perform the emergency action group.

The example uses a 120-second confirmation lifetime for illustration. This is not a suitable default for every system. Auto-unfreezing, if any, must be an explicitly designed and controlled separate policy.

## 4. Invariants that must be preserved

A design can use the following invariants as implementation criteria:

| Invariant | Condition to guarantee |
| --- | --- |
| Accurate identity | The confirmation belongs to the authenticated operator; do not accept a self-declared `actorId` in the body as identity. |
| Accurate scope | Tenant and target object must match an ownership relationship verified by the backend. |
| Accurate content | Action, parameters, business-significant reason, and proposal version have not changed since display. |
| Current sufficient authority | Emergency permission must be re-checked upon accepting execution. |
| Valid state | The target still satisfies transition conditions at the moment changes are persisted. |
| Valid time window | An unused confirmation can only be accepted while still within its validity period. |
| Single acceptance | One confirmation record binds to at most one accepted operation. |
| Traceability | Committed business changes must have a corresponding operation record and durable audit event. |

The condition for first-time acceptance can be expressed as:

```text
canAccept = authenticatedActor
         AND currentObjectPermission
         AND matchingActorTenantTarget
         AND unchangedIntent
         AND validConfirmationEvidence
         AND requiredApprovalSatisfied
         AND freshEnoughAuthentication
         AND notExpired
         AND validBusinessTransition
         AND notPreviouslyAccepted
```

State checking and mutation must be protected against race conditions. Checking all conditions across separate statements can still fail if another request changes data between the check and the write.

## 5. Preparation and confirmation flow

In this lesson, an **intent** is a record of intention to execute an action, created by the backend and kept immutable in content across the confirmation lifecycle.

```mermaid
sequenceDiagram
    actor Operator as On-call Responder
    participant UI as Interface
    participant API as Emergency API
    participant DB as Database
    participant Worker as Policy Propagator

    Operator->>UI: Select action and scope
    UI->>API: Request intent preparation
    API->>API: Check permission, scope, and policy
    API->>DB: Read version, save intent and token hash
    API-->>UI: Confirmation details, expiration, token
    UI-->>Operator: Display impact and limits
    Operator->>UI: Approve and complete step-up auth if needed
    UI->>API: Confirm intent + Idempotency-Key
    API->>DB: Lock intent and scope; re-check
    API->>DB: Commit policy, operation, intent, audit, outbox
    API-->>UI: Operation accepted
    Worker->>DB: Read outbox after commit
    Worker->>Worker: Propagate policy to enforcement points
    UI->>API: Query operation status
    API-->>UI: Progress and applied scope
```

This flow has two critical gates:

- **Preparation gate:** creates an intent only for actions the user is permitted to propose. Previewing impact also requires authorization because it can disclose sensitive objects.
- **Execution acceptance gate:** re-checks authority, content, and state; then records the decision atomically.

Do not hold a database transaction or locks open while waiting for a human to read the dialog. An intent can span multiple requests; the transaction opens only during the brief check-and-write segment.

## 6. Binding confirmation to immutable data

An intent may store the following fields:

```json
{
  "id": "eci-8f31",
  "schemaVersion": 1,
  "actorId": "operator-27",
  "tenantId": "T-17",
  "targetId": "PAYMENT_SCOPE-17",
  "action": "FREEZE_OUTGOING_TRANSFERS",
  "parameters": {
    "blockNewOutgoingTransfers": true
  },
  "reason": "Nghi ngờ tài khoản vận hành bị chiếm quyền",
  "incidentRef": "INC-2048",
  "expectedScopeVersion": 42,
  "authorizationPolicyVersion": 7,
  "expiresAt": "2026-11-22T08:02:00Z",
  "confirmationTokenHash": "<hash-of-random-token>",
  "state": "ISSUED"
}
```

This is an illustrative storage model, not the entire response sent to the client. The backend must take identity from the authentication context, verify the active selected tenant, and check the relationship between tenant and `targetId`.

### 6.1. Do not re-accept command content from the client upon confirmation

The confirmation request should carry only the intent identifier and required evidence. The backend loads the action, target, and parameters from the prepared record.

Dangerous example:

```json
{
  "intentId": "eci-8f31",
  "confirmed": true,
  "targetId": "PAYMENT_SCOPE-OTHER",
  "action": "UNFREEZE_OUTGOING_TRANSFERS"
}
```

If the server takes `confirmed=true` from the old intent while reading `targetId` and `action` from the new body, a user can confirm one thing and execute another. Reject fields that alter command content at the confirmation endpoint using a strict request schema.

When needing to change the target, decision-affecting reason, duration, or parameters, invalidate the old intent and create a new intent. Approval or authentication evidence bound to the old content must also be re-evaluated.

### 6.2. Confirmation tokens and content digests

One approach is to generate a random token using a cryptographic random generator, such as 32 bytes, returning the raw token only to the client and storing its hash on the server. The token is bound to the intent record; that record in turn binds identity, scope, and content.

This token does not by itself prove a human read the screen, nor is it an independent MFA factor when returned in the same browser session. It allows the backend to require proof of the preparation flow; identity, authorization, and approval controls must still exist.

If authentication or approval evidence needs to be bound to the content, an `intentDigest` can be computed from a canonical representation of meaningful fields. Schema, data types, defaults, and canonicalization rules must be explicitly specified. Do not hash strings concatenated with arbitrary delimiters or JSON whose field ordering and representation are unspecified.

A bare digest does not prove the sender has permission. Integrity must come from a server-side record, verified MAC/signature, or an equivalent trusted mechanism. Signed tokens still require server-side state or another mechanism to prevent replay and support revocation.

Tokens must be transmitted over secure channels, avoiding exposure in URLs, logs, UI analytics tools, and error messages. Rate-limit failed attempts per policy; do not lock out an entire operational account solely because another party intentionally submitted wrong tokens.

## 7. State machine and the difference between acceptance and completion

Intent lifecycle in the illustrative design:

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Create immutable content record
    ISSUED --> ACCEPTED: Valid checks and operation committed
    ISSUED --> EXPIRED: Time window elapsed
    ISSUED --> REVOKED: Revoked or cancelled
    ISSUED --> SUPERSEDED: Replaced by new proposal
    ACCEPTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
    SUPERSEDED --> [*]
```

An `ACCEPTED` intent never returns to `ISSUED`. Valid retried requests only return the existing operation. An expired intent is recognized during request processing even if a background job has not updated the state field to `EXPIRED`.

The operation describes post-acceptance execution progress:

| Operation state | Illustrative meaning |
| --- | --- |
| `ACCEPTED` | Decision and policy at the authoritative data source have committed. |
| `PROPAGATING` | The system is propagating the policy to other enforcement points. |
| `COMPLETED` | Application criteria defined for this scope have been met. |
| `NEEDS_ATTENTION` | Some points have not applied it or outcome is undetermined; follow-up required. |

Do not use a `confirmed=true` field to represent the entire lifecycle. It does not tell whether the command was accepted, where effects have landed, or what parts remain unfinished.

If policy propagation fails after commit, the intent has still been consumed. Continue or remediate the existing operation rather than reissuing the same token to create an unrelated operation.

## 8. Illustrative API design

### 8.1. Prepare

```http
POST /api/emergency-intents
Content-Type: application/json

{
  "action": "FREEZE_OUTGOING_TRANSFERS",
  "targetId": "PAYMENT_SCOPE-17",
  "reason": "Suspected operational account takeover",
  "incidentRef": "INC-2048"
}
```

The backend checks permission on the target, loads real state, and creates the intent. The response may include:

```json
{
  "intentId": "eci-8f31",
  "action": "FREEZE_OUTGOING_TRANSFERS",
  "tenantId": "T-17",
  "targetId": "PAYMENT_SCOPE-17",
  "expectedScopeVersion": 42,
  "summary": "Block accepting new outgoing transfers for PAYMENT_SCOPE-17",
  "exclusions": [
    "Does not automatically cancel accepted orders",
    "Does not reverse completed transactions"
  ],
  "expiresAt": "2026-11-22T08:02:00Z",
  "confirmationToken": "<opaque-random-token>",
  "requiredChecks": ["FRESH_AUTHENTICATION"]
}
```

Strings like `<...>` are illustrative placeholders only. The UI does not decide to skip `requiredChecks`; the backend still enforces policy even if the client modifies the response in memory.

### 8.2. Confirm

```http
POST /api/emergency-intents/eci-8f31/confirm
Content-Type: application/json
Idempotency-Key: eck-6c52b21e

{
  "confirmationToken": "<opaque-random-token>"
}
```

The authentication context and step-up authentication evidence are verified by the backend. If evidence is passed via a separate request field, the server must verify the issuer, bound target, and expiration; never trust a flag such as `mfaPassed=true`.

Post-commit response:

```json
{
  "operationId": "eop-901",
  "status": "ACCEPTED",
  "scopePolicyVersion": 43,
  "statusUrl": "/api/emergency-operations/eop-901"
}
```

Because application across other components is still tracked, the example may return HTTP `202 Accepted`. If the entire effect completes synchronously, the API contract may use another appropriate success code. Never infer that a freeze is complete solely from a success HTTP status code.

The operation lookup endpoint must also enforce tenant and object-level authorization. Knowing `operationId` does not grant permission to view incident information.

If session cookies are used, state-changing endpoints must be protected against CSRF according to the application's authentication design. A business confirmation token does not implicitly replace CSRF protection. UI, CLI, and internal API paths must all pass through the same business policy.

## 9. Atomic execution: Java pseudocode example

The snippet below describes processing boundaries, not a standalone runnable program. Repository, transaction, and security check classes are illustrative interfaces. The example assumes intent, scope policy, operation, approval data, and outbox reside in the same transactional database.

```java
OperationReceipt confirm(ConfirmRequest request, RequestContext context) {
    Session session = sessions.requireAuthenticated(context);
    String key = idempotencyKeys.requireValid(context.idempotencyKey());

    return transactions.required(() -> {
        EmergencyIntent intent = intents.lockById(request.intentId());

        // Do not use actorId or tenantId self-declared in the request body.
        intent.requireOwner(session.actorId(), session.activeTenantId());
        authorizer.requireCurrentEmergencyPermission(session, intent);
        tokenVerifier.requireMatch(
            request.confirmationToken(), intent.confirmationTokenHash());

        // Retries only return the prior operation, executing no additional effect.
        if (intent.state() == IntentState.ACCEPTED) {
            intent.requireAcceptedWithKey(key);
            return operations.loadAuthorizedReceipt(
                intent.operationId(), session);
        }

        intent.requireState(IntentState.ISSUED);

        PaymentScope scope = scopes.lockById(intent.targetId());
        scope.requireTenant(intent.tenantId());
        scope.requireVersion(intent.expectedScopeVersion());
        scope.requireOutgoingTransfersEnabled();

        policies.requireCurrentIntentPolicy(intent);
        approvals.requireSatisfiedIfNeeded(intent, session);
        Instant decisionTime = clock.instant();
        intent.requireNotExpiredAt(decisionTime);
        stepUp.requireValidBoundEvidence(session, intent, decisionTime);

        // INSERT has UNIQUE(tenant_id, actor_id, idempotency_key).
        EmergencyOperation operation = operations.insert(
            intent, session.actorId(), key, decisionTime);

        scopes.freezeOutgoingTransfers(scope);
        intents.markAccepted(intent, operation.id(), key, decisionTime);

        // Same transaction: audit/outbox failure rolls back the change.
        auditEvents.appendAccepted(operation, intent, session, scope);
        outbox.appendPolicyChanged(operation.id(), scope);

        return OperationReceipt.accepted(operation.id(), scope.version());
    });
}
```

Requirements to preserve when implementing:

1. `lockById` must be a database-enforced lock, or replaced by an atomic version-comparison mechanism with conflict handling. In-process locks within one instance do not protect multiple instances.
2. All related write paths must follow the same lock acquisition order. Design intent creation, cancellation, and policy updates to avoid lock cycles; handle deadlocks with an explicit retry policy.
3. Expiration checks use a trusted server-side clock and execute near the write decision, after waiting on critical locks. The validity boundary in this example is the acceptance decision time inside the transaction.
4. `requireMatch` must handle tokens without leaking secrets and use an appropriate comparison method for cryptographic data. Never log the raw token.
5. Checks inside the transaction must rely on local data or appropriately verified evidence. Never hold locks while waiting for a user to enter an OTP or calling a slow remote service.
6. Errors must roll back the entire transaction. Return success only after the transaction has committed successfully.
7. The unique constraint is the final barrier for the idempotency key. On a contention violation, roll back and look up the operation in a new transaction; return the prior result only for the same identity, scope, and intent. Other cases are key conflicts.

The snippet only illustrates the freeze action. When adding other actions, provide dedicated handlers and invariants; never accept arbitrary function names or commands from the client.

### 9.1. Permission revoked between the two steps

An intent created at 10:00 does not guarantee the person still has permission at 10:01. The execution gate must re-check authorization and emergency grant validity.

If the authorization source lives in another service, reading remote permissions and committing a local database cannot be treated as a single atomic transaction. Define the authority decision point, acceptable revocation delay, and versioning or grant-evidence mechanism. If business rules demand strict revocation enforcement, the architecture must provide coordination mechanisms meeting that requirement.

### 9.2. Avoiding TOCTOU on transfers themselves

Locking the intent only protects confirmation. It does not by itself prevent a transfer flow from reading an “open” state and writing an order after the freeze has taken effect.

To preserve the invariant “accept no new orders after the freeze cutoff”, the transfer intake flow must also coordinate with the scope policy: for example, checking under the same locking and transaction mechanism, or using an intake gate with atomic version checking. Define the exact point at which a transfer order is considered accepted.

If enforcement points use replicas or caches, policy propagation delay exists. When that delay cannot be eliminated, the UI and runbooks must accurately state the blocked scope; do not claim the system froze instantaneously everywhere.

## 10. Preventing duplicate submissions and handling ambiguous outcomes

Three defense layers serve three distinct purposes:

| Layer | Purpose |
| --- | --- |
| Intent accepted at most once | Prevent one confirmation record from creating multiple operations, even if the client changes the idempotency key. |
| Idempotency key | Link retries of the same request and detect key reuse with mismatched content. |
| Data locking or version checks | Prevent competing requests from simultaneously passing business conditions on one object. |

An explicit retry policy can be:

- Same intent and same key, operation already exists: return the same operation after checking current access rights.
- Same intent already accepted but different key: return conflict; do not create a second operation.
- Same key but different intent: return conflict; do not return the old intent's result as a new result.
- Intent unused but expired: reject first-time acceptance; require previewing new content.

Intent expiration controls first-time acceptance. It does not force the system to refuse looking up the result of a previously accepted operation. Retried requests in this example are handled as retrieving the prior outcome, without consuming the token to create another action.

Common scenario:

```text
1. Server commits operation eop-901.
2. Connection drops before the client receives the response.
3. Client resends the same intent and same Idempotency-Key.
4. Server returns eop-901; does not freeze again.
```

In distributed systems, an outbox records local changes and event-emission intent in the same transaction. Workers may deliver events multiple times; receivers must deduplicate by event or operation identifier. When sending to an external service, use that service's idempotency mechanism or reconcile when outcomes are unclear. Never claim “exactly once” across the entire system solely because an endpoint has an idempotency key.

Retention of idempotency records, operations, and used intent trails must cover the published retry window. Do not purge trails and inadvertently allow an old request to recreate an effect.

## 11. Designing the confirmation screen to reduce errors

A helpful screen lets the operator quickly verify:

- The specific action name and state transition direction, such as “enabled → frozen”.
- Tenant, environment, and target object with human-readable names and identifiers.
- Impact scope and what is excluded from the impact.
- Reason, incident reference, and current approval conditions.
- Confirmation expiration and how to check progress after submission.

Buttons should bear the action name such as “Freeze outgoing transfers for T-17” instead of “OK”. Typing a tenant code or confirmation phrase may be required for easily confused operations, but the backend must not treat typing the correct phrase as proof of authorization.

Disabling the button after click helps reduce double-clicks. The backend must still prevent duplicate submissions because users may open multiple tabs, use the CLI, or have requests retried by network infrastructure.

When the policy version changes, display a new preview and require the user to approve again. Never silently swap scope and reuse an old confirmation. When an intent expires, clearly inform the user to prepare again; avoid silently resubmitting automatically just because the client fetched a new token.

After submission, display status matching the contract: “Accepted, applying” while policy is still propagating. If a response times out, allow querying status or retrying with the same request identifier. Do not instruct users to submit multiple new requests to try their luck.

The interface should support keyboards, assistive technologies, and distinguishing actions without relying solely on color. Accessibility checks help reduce mistakes under pressure.

## 12. Step-up authentication, approval, and emergency authority

### 12.1. Step-up authentication must be evaluated by the backend

Depending on risk, the server may require re-authentication using a registered method. Evidence needs appropriate freshness and must be bound to the session, user, and operation content per design. Do not let the client choose a weaker method than the policy currently requires.

OWASP describes using MFA for sensitive actions and requiring independent factors. For emergency actions, method selection and validity window must follow the system's risk model. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

Do not store OTPs, confirmation tokens, or replayable authentication proofs in logs. Store only necessary audit details such as the authentication event ID, timestamp, and verified method type.

### 12.2. Approval cannot be just a flag

If policy requires a second approver:

- The approver must hold authority over the exact scope and satisfy independence from the proposer.
- The approval record must be bound to the version or digest of the proposal content.
- The approval must still be valid at execution acceptance time.
- Editing the target or critical parameters must render the old approval no longer sufficient.
- The backend enforces these checks; do not accept `approved=true` from the client as evidence.

Do not assume every emergency action must wait for two people. For example, an organization may allow an authorized on-call responder to freeze immediately to limit loss, followed by mandatory review. Unfreezing transfers might require independent approval prior to execution. This is a policy choice to be decided before an incident, not an ad-hoc decision inside an endpoint.

### 12.3. Break-glass must have predefined bounds

Controlled emergency authority must specify who may use it, trigger conditions, permitted actions, scope, duration, and review obligations. An `emergency=true` parameter or secret header is insufficient to grant workflow-bypass privileges.

If authentication or approval infrastructure fails, fallback behavior must be designed in advance. An authorized fallback path still requires appropriate identity, scope, and audit evidence. Never allow any request to skip checks solely because a dependent service returned an error.

In the local transaction example, if a durable audit event cannot be saved, the change does not commit. If the organization requires an alternative fallback mechanism to sustain response, a dedicated durable store and reconciliation process must be designed; do not merely ignore log-writing exceptions.

## 13. Logic attack scenarios to test

Test through APIs and inspect persisted data, not just UI buttons or returned HTTP codes.

| Scenario | How to construct in test environment | Result to verify |
| --- | --- | --- |
| Bypass preparation step | Submit confirmation with nonexistent intent or call execution path without confirmation gate. | No scope changes, operations, or new valid policy propagation events. |
| Modify action after preview | Add `action=UNFREEZE_OUTGOING_TRANSFERS` to the freeze intent confirmation body. | Schema rejects; new parameter is not accepted as execution content. |
| Swap tenant or target | Use an intent from `T-17` in another tenant session or change target ID. | Rejected; sensitive information of other tenants is not leaked. |
| Use another person's intent | Submit token and intent via a second account. | Subject check fails even if token format is valid. |
| Forged or missing token | Submit mismatched token. | No business state transition; retry attempt rate limiting applies. |
| Expiration | Advance test clock past `expiresAt`, then confirm for the first time. | No operation created; does not rely on background job setting `EXPIRED`. |
| Revoked permission | Create intent then revoke emergency permission before confirming. | Execution gate enforces published revocation policy; does not rely arbitrarily on stale permission snapshots. |
| State changed | Increment scope version from 42 to 43 before confirming. | Old intent does not mutate scope under unconfirmed content. |
| Approval version mismatch | Approve proposal A then create proposal B with different parameters. | Approval A does not satisfy B's requirement. |
| Double-click or parallel requests | Send same intent and same key over two connections. | Same operation returned; only one state transition committed. |
| Attempt to bypass deduplication | Concurrently send same intent with two different keys. | At most one operation accepted; other request receives conflict. |
| Key reuse | Use same key for two different intents in the same key scope. | Unique constraint and content check prevent returning wrong result or creating extra effects. |
| Lost response after commit | Let transaction commit then drop response connection. | Retrying the same request returns old operation, no extra execution. |
| Pre-commit failure | Inject failure when writing audit/outbox inside transaction. | Policy, operation, and intent state all roll back together. |
| Post-commit failure | Fail policy propagation worker or simulate timeout from target. | Operation retains trail showing incomplete parts; retries are deduplicated. |
| Race with transfer intake | Run transfer intake flow and freeze flow concurrently at intake gate. | Acceptance order obeys defined effective cutoff; no order slips past via stale read. |
| Unauthorized reopen | Use freeze-only intent or permission to request unfreezing. | Rejected; reopen workflow checks separate permission and approval. |

For race tests, use barriers or synchronization primitives at read and write points to produce repeatable orderings. Sending two sequential requests does not prove correctness under concurrency.

Metrics to observe after a passing test include: operation count, intent state, scope version, state transition count, and corresponding logical event count. An event may be delivered multiple times; the goal is not creating extra business effects from duplicate delivery.

## 14. Auditing and operational monitoring

Each accepted decision should have sufficient data to correlate:

- `intentId`, `operationId`, incident reference, and request correlation ID.
- Proposer, confirmer, and approver if any.
- Tenant, target object, action, and content version.
- Before and after states, policy version, and decision timestamp.
- Authorization check results, step-up authentication details needed for traceability, and normalized denial reasons.
- Policy propagation progress, per-target errors, and remediation actions.

Separate durable audit evidence from ordinary diagnostic logs. Restrict modify/delete permissions and read permissions because incident details can be sensitive. Free-text reasons should have length limits, proper output escaping when displayed, and avoid containing secrets.

For denied requests or rolled-back transactions, an appropriate security event logging path is needed; records inside a rolled-back transaction will not survive. That logging path must not inadvertently execute the business effect on behalf of the failed request.

Useful signals include: intents created and expired, invalid token counts, version conflicts, detected replay rates, time from acceptance to completion, and operations needing intervention. Alerts should tie to behavior, such as one account probing multiple tenants or creating bulk intents without confirming.

## 15. Practice exercise

Suppose an on-call responder viewed the freeze preview for `T-17` at version 42. Afterward, someone else changed the target scope and created version 43. The responder still clicks confirm on the old tab; the response is lost and the browser retries the request.

Determine:

1. Should the first request use version 42 or automatically upgrade to 43?
2. If the operation has not committed yet, may the retried request skip state checks?
3. If the operation committed before the response was lost, what should be returned?
4. When one enforcement point has not yet received the new policy, how should the UI report it?

Solution guidelines:

- Do not auto-upgrade the proposal to version 43. Changed content must be reviewed and confirmed with a new intent.
- When no accepted operation exists yet, all execution conditions must still be checked. An idempotency key does not create an exception for version or authorization.
- Once committed with the same intent and same key, return the old operation after appropriate authorization checks; create no additional effects.
- Display that application is incomplete along with the pending scope or components. Indicate completion only when the defined criteria are met.

Emergency action confirmation protects business operations when the backend binds consent to exact content, re-checks conditions at execution time, and records decisions with concurrency controls. Result lookup, duplicate prevention, and tracking the actually enforced scope enable operators to act quickly while preserving critical invariants.
