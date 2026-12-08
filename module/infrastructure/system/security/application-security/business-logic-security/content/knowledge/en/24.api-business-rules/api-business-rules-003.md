# Action endpoint authorization — Authorizing business action endpoints

## 1. Permission on data is not permission to perform every action

Someone who can read a payment order is not thereby allowed to approve it. Someone permitted to edit a draft does not automatically have the right to request a funds transfer. A tenant administrator is also not inherently authorized to execute every financial step.

**Action endpoint authorization** is verifying whether a subject is permitted to perform the exact business action on the exact object under current conditions, before the system accepts the effect of that action.

Endpoints such as the following usually require dedicated permissions:

```text
POST /payment-requests/{id}/submissions
POST /payment-requests/{id}/approvals
POST /payment-requests/{id}/execution-requests
POST /payment-requests/{id}/cancellations
POST /orders/{id}/refunds
POST /documents/{id}/ownership-transfers
```

Their permissions cannot be inferred merely from `READ`, `UPDATE`, controller names, or the caller knowing the URL. OWASP describes invoking functions beyond one's authority as broken function level authorization; a plain-looking path or one containing `admin` does not determine permissions on its own. [OWASP API5: Broken Function Level Authorization](https://github.com/OWASP/API-Security/blob/master/editions/2023/en/0xa5-broken-function-level-authorization.md)

This lesson uses the payment-execution request action as an example combining functional permissions, object-level permissions, state machines, transactions, and idempotency.

## 2. Distinguishing three authorization questions

| Question | Example failure if skipped |
| --- | --- |
| Is the subject allowed to use this function? | A user who can only view records calls the transfer-request endpoint |
| Is the subject allowed to act on this object? | Someone with execution capability in A invokes a payment order belonging to B |
| Is the subject allowed to request changing this content or field? | Payload adds amount, recipient, or an approval-bypass flag |

All three layers must work together. An endpoint with the right role check that fetches objects by global ID without checking scope remains vulnerable to horizontal access. An endpoint checking ownership while exposing all actions can allow a record owner to self-approve against policy.

A complete decision can be expressed as:

```text
action_accepted =
    valid_identity
    AND has_capability_for_action
    AND has_permission_on_object_and_scope
    AND request_content_within_contract
    AND current_business_conditions_satisfied
```

No single condition in that expression replaces all the others.

## 3. Modeling actions by business intent

An action catalog should have clear semantics:

| Action | Intent | Does not automatically include |
| --- | --- | --- |
| `PAYMENT_READ` | View permitted data | Editing or approving |
| `PAYMENT_EDIT_DRAFT` | Edit permitted draft inputs | Choosing arbitrary states |
| `PAYMENT_SUBMIT` | Submit content into the approval cycle | Creating an approval decision on its own |
| `PAYMENT_APPROVE` | Record a decision within authority | Changing amount or requesting execution |
| `PAYMENT_EXECUTION_REQUEST` | Accept an eligible execution command | Skipping approval checks or changing recipient |
| `PAYMENT_CANCEL_REQUEST` | Request cancellation at permitted milestones | Deleting history or issuing silent refunds |
| `PAYMENT_RECONCILE` | Resolve unknown outcomes using proper evidence | Marking paid without evidence |

Permission names are a system design choice. What matters is that they accurately represent authority and do not hide actions with different risk profiles behind a single `PAYMENT_UPDATE` label.

### 3.1. Routes must be bound to server-side actions

An execution-request endpoint must be mapped to its registered action on the server. Do not let a client send `action=read` to pass a read permission check while the handler executes a funds transfer.

If there is a generic endpoint such as `/actions`, require a clearly registered set of actions, distinct input schemas, and distinct policies per action. Do not dispatch arbitrarily by method name or class name sent by the caller.

### 3.2. Missing policy does not mean permitted

New actions or undefined rules must fail closed. OWASP recommends denying by default and checking permissions on every request, rather than treating undeclared paths as allowed. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#deny-by-default)

If the policy source errors or times out, do not switch to `PERMIT` to let the flow continue. Being unable to evaluate is different from a granted permission.

## 4. Running example: requesting payment execution

Illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    APPROVED --> EXECUTION_REQUESTED: Accept execution command
    EXECUTION_REQUESTED --> EXECUTING: Worker picks up processing
    EXECUTING --> PAID: Success evidence confirmed
```

Cancellation, error, rejection, and reconciliation branches must be added in implementation. The diagram focuses solely on the execution-acceptance boundary.

An illustrative permission matrix:

| Subject or capability | Read | Edit draft | Approve | Request execution |
| --- | --- | --- | --- | --- |
| Reader | Within scope | No | No | No |
| Maker | Within scope | By state and relationship | Not by default | Not by default |
| Approver | Within scope | Not by default | Per policy | Not by default |
| Releaser | Within scope | Not by default | Not by default | Per policy |
| Tenant administrator | By explicitly granted permissions | Not by default | Not by default | Not by default |
| Execution worker | By assigned command | No | No | Does not accept arbitrary intents on users' behalf |

If a tenant admin can assign themselves the releaser role, that is an indirect permission path that must be governed. Merely omitting execution permissions from the admin role is not enough to promise an administrator cannot reach it through role-assignment or identity-management features.

## 5. Subject and object context must come from authoritative sources

### 5.1. Subject

The server must determine the authenticated actor, active tenant, membership, and effective permissions using system mechanisms. For delegated service calls, preserve both the service principal and the accountable subject.

Do not take the following fields from the body as permission sources:

```text
actorId
tenantAdmin
effectiveRole
approvedBy
unverified onBehalfOf
skipAuthorization
```

If acting on behalf of another user or delegation is supported, it is a mechanism with its own scope and evidence, not an entitlement created by a self-declared parameter.

### 5.2. Object

The payment request must be fetched within the verified tenant scope. Then policy must check organizational unit, processing relationships, or other object conditions; sharing a tenant does not mean acting on every record.

A repository contract could look like:

```java
requests.findByTenantAndId(verifiedTenantId, paymentRequestId);
```

The method name must match the actual SQL. Fetching by global ID and forgetting to verify scope is not fixed by adding a tenant ID to the URL.

### 5.3. Multiple objects in the same action

For a path like:

```text
POST /orders/{orderId}/payments/{paymentId}/refunds
```

you must verify the payment belongs to that exact order and the same permitted domain. Permission on the order does not automatically cover an arbitrary payment whose ID the client swapped.

For actions that move or attach resources, enforce policy on both source and destination per business rules. Not every destination type requires the same read or ownership permission as the source, but conditions for using the destination must never be skipped.

## 6. Action permissions must combine state and separation of duties

In the example, `PAYMENT_EXECUTION_REQUEST` permission is only one condition. The record also needs:

1. To be in `APPROVED`, with no execution command accepted yet.
2. Expected version and approval round matching.
3. Approval decisions belonging to the right content and still valid at the gate.
4. Subject meeting authority limits for amount, unit, or transaction type.
5. No violation of separation of duties under the chosen policy.
6. Required resource controls or limits satisfied.

### 6.1. Do not assume the same independence policy for every organization

One workflow might forbid makers from requesting execution while allowing approvers to perform release. Another workflow might require a releaser independent from both maker and approvers.

Clearly specify the system's rule and evaluate against canonical subject identities. Do not treat two accounts or two roles held by the same person as two independent individuals.

Participation history does not vanish when a role is removed. If the rule forbids acting on work one created, changing roles or starting a new session does not erase that conflict.

### 6.2. Approval must prove the exact content

Checking `state=APPROVED` is insufficient if the amount or recipient changed after the decision. Evidence must bind content version, digest, or an equivalent structure per model.

With multiple approvers, verify required roles, number of independent subjects, and validity of the decision set used. One person holding multiple roles does not produce multiple independent votes.

## 7. Design requests around intent, not target state

Example request:

```http
POST /payment-requests/request-123/execution-requests
Authorization: Bearer <access-token>
Idempotency-Key: 0a529216-c489-4a10-9beb-6c70fcf310d2
Content-Type: application/json

{
  "expectedVersion": 18,
  "approvalRound": 3
}
```

The request does not need to send `state=EXECUTING`, amount, recipient, tenant, or approver. The server retrieves data from authoritative objects and snapshots, then decides the transition itself.

`expectedVersion` and `approvalRound` are preconditions to verify, not values the client is authorized to write onto the record to make it match.

An asynchronous response might contain:

```json
{
  "executionRequestId": "exec-456",
  "paymentRequestId": "request-123",
  "stateAfterAcceptance": "EXECUTION_REQUESTED",
  "versionAfterAcceptance": 19,
  "acceptedAt": "2026-12-01T09:00:00Z"
}
```

This is a receipt that the command was accepted after commit, not proof that funds were transferred. The client needs to read the operation status per contract to learn the subsequent outcome.

### 7.1. UI only hints; the server still decides

An `allowedActions` list in a response helps render buttons accurately, but it is a UI snapshot. Permissions, state, or expirations can change before the user clicks.

Do not accept `allowedActions` back from the client as evidence. If the system uses a protected permit, the permit must bind subject, action, object, content, expiration, and obligations via its own protocol.

## 8. Place authorization enforcement close to protected data

Gateways or middleware can handle general checks, but object-level permissions and business conditions must be enforced where all necessary data is available. OWASP describes service-level checks as a way to keep action, object, and tenant close to the protected resource. [OWASP Authorization Patterns](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html#service-level-authorization)

An illustrative pipeline:

```text
Parse input per contract
  → authenticate and resolve tenant
  → lock or snapshot permissions and object per protocol
  → check read permission for prior result if applicable
  → recognize already-accepted retry
  → check preconditions for new action
  → evaluate policy on authoritative context
  → fulfill mandatory obligations
  → write command, transition, audit, and outbox
  → commit
```

Separating a policy evaluator from the service does not transfer enforcement responsibility to the evaluator. If it returns a mandatory obligation that the caller does not support, the caller must not ignore it and proceed as a full permit.

### 8.1. Distinguish permission conditions from required writes

A policy result may allow accepting a command, require reserving local resources, or mandate auditing. Those steps must actually be guaranteed in the command-acceptance protocol.

An `authorized=true` flag does not replace fulfilling obligations. Nor does it allow the server to use a different amount or a different object than the input that was evaluated.

## 9. Java example: accepting an execution command with action authorization

### 9.1. Assumptions

The example uses Spring transactions and a single database for records, approvals, commands, required local permission data, audits, and outbox.

- Decision guard protects relevant local permission and policy data using a protocol compatible with paths that modify them.
- Any changes to approvals and related content lock the same payment request or use an equivalent consistency mechanism.
- Policy evaluates at a server gate timestamp obtained after necessary lock acquisitions.
- The example chooses the command-acceptance authorization contract; already-accepted work is tracked via its own command.
- Reservations in the example, if needed, are strictly local data within the same transaction. Resources in other services require additional protocols.
- No payout provider is called inside the command-acceptance transaction.

These assumptions must actually be implemented. Transaction annotations do not create them automatically and do not bring external IAM or resource services into the same transaction.

### 9.2. Illustrative service

Repositories, policies, and data types must be implemented; constructor injection is omitted. This is not a complete standalone payment application.

```java
@Service
public class PaymentExecutionRequestService {
    private final AuthorizationDecisionGuard decisionGuard;
    private final PaymentRequestRepository requests;
    private final ApprovalRepository approvals;
    private final ExecutionAuthorizationSnapshotLoader authorizationSnapshots;
    private final ExecutionRequestPolicy policy;
    private final ExecutionObligationSupport obligations;
    private final ExecutionCommandRepository commands;
    private final IdempotencyRepository idempotency;
    private final DatabaseTimeSource databaseTime;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public ExecutionRequestReceipt requestExecution(
            VerifiedActor actor,
            RequestPaymentExecutionCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndBounds();

        decisionGuard.lockForDecision(actor.tenantId());

        PaymentRequest current = requests.lockForUpdate(
                actor.tenantId(), command.paymentRequestId())
            .orElseThrow(PaymentRequestNotFoundException::new);

        // Permission to read a receipt does not imply permission to create a new command.
        policy.requireCurrentReceiptAccess(actor, current);

        CommandScope keyScope = new CommandScope(
                actor.tenantId(), current.id(),
                actor.canonicalSubjectId(),
                "PAYMENT_EXECUTION_REQUEST", command.idempotencyKey());
        String fingerprint = fingerprints.forExecutionRequest(command);

        var previous = idempotency.find(keyScope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        current.requireApprovedAtVersion(
                command.expectedVersion(), command.approvalRound());

        ApprovalSet approvalSet = approvals.loadForGateUnderParentLock(
                actor.tenantId(), current.id());
        ExecutionAuthorizationSnapshot authorization =
                authorizationSnapshots.loadComplete(actor, current);
        authorization.requireValidAndComplete();

        Instant checkedAt = databaseTime.currentInstant();

        ExecutionAuthorizationDecision decision = policy.evaluate(
                actor, current, approvalSet, authorization, checkedAt);
        if (!decision.isPermit()) {
            throw decision.toDomainException();
        }

        obligations.requireSupported(decision.obligations());
        obligations.reserveRequiredLocalResources(
                actor, current, decision, checkedAt);

        UUID executionId = UUID.randomUUID();
        commands.insertAccepted(
                executionId, current.paymentIntentId(),
                current.immutableExecutionSnapshot(),
                actor.canonicalSubjectId(), decision, checkedAt);

        int changed = requests.claimApprovedForExecution(
                actor.tenantId(), current.id(), current.version(),
                current.approvalRound(), current.contentDigest(),
                executionId, checkedAt);
        if (changed != 1) {
            throw new ConcurrentPaymentTransitionException();
        }

        audits.appendExecutionRequestAccepted(
                actor, current, executionId, decision, checkedAt);
        outbox.appendExecutePayment(
                UUID.randomUUID(), actor.tenantId(), executionId);

        ExecutionRequestReceipt receipt = new ExecutionRequestReceipt(
                executionId, current.id(),
                PaymentState.EXECUTION_REQUESTED,
                current.version() + 1, checkedAt);
        idempotency.insert(keyScope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor. With standard proxy-based Spring transactions, calls must go through a managed bean and repositories must use the same transaction manager.

`policy.evaluate()` must verify exact action permissions, object scope, transaction authority limits, separation of duties, and the approval set under policy. It must not merely check whether the user is logged in or holds a generic role.

`toDomainException()` must preserve the failure category so the API layer can distinguish lack of authority, insufficient evidence, unsuitable state, and inability to evaluate policy. Do not collapse every case into a generic permission error or default to permit on exception.

### 9.3. Conditional transition update

```sql
UPDATE payment_request
SET state = 'EXECUTION_REQUESTED',
    execution_ref = :executionId,
    execution_requested_at = :checkedAt,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :paymentRequestId
  AND state = 'APPROVED'
  AND version = :expectedVersion
  AND approval_round = :approvalRound
  AND content_digest = :contentDigest
  AND execution_ref IS NULL;
```

The `:` tokens are bind parameters in the data-access layer. Success must update exactly one row.

This statement does not check all permissions or approvals on its own. It is the write guard within a protocol that has already locked the object and evaluated policy. Do not copy the SQL while dropping the service-level protective assumptions.

In this pattern, the command is inserted before the request references it; if the update fails, the transaction must roll back the command, reservations, and related required records.

## 10. Authorization point, timing, and races

### 10.1. Choose the validity point explicitly

The example uses `checkedAt` as the gate after acquiring the necessary locks and snapshots. Only a committed transaction accepts the command.

If approvals must still be valid at the gate, policy checks time windows at that point. Do not use `clientTime`, when the user opened the screen, or a timestamp prior to waiting for locks as execution authority.

The gate is not synonymous with when the provider receives the instruction. If the contract requires validity up to dispatch or external acceptance, add appropriate checks at that boundary.

### 10.2. Concurrent changes to consider

| Concurrent change | What must be protected |
| --- | --- |
| Editing amount or recipient | Do not accept command using approval for old content |
| Revoking approval | Do not use invalidated snapshots outside contract |
| Revoking releaser permission | Decision follows authoritative source at gate within accepted lag |
| Cancellation request | Do not accept both pre-execution cancellation and payment instruction against protocol |
| Two execution requests | Do not create two payment obligations for a restricted single intent |

Mutation paths must use a compatible protocol. Locking in the execution service is insufficient if another script or endpoint can edit related data without following the rules.

### 10.3. Permissions outside the local system

If roles or memberships come from an external IAM, define which snapshot is acceptable and the revocation lag. An old token does not automatically know a permission was just revoked.

If the consistency level required by the action cannot be met, do not infer permission still holds. Direct checks, limited-lifetime permits, or an explicitly designed alternative flow may be needed.

## 11. Idempotency must not become an authorization bypass

### 11.1. Reading an old result differs from accepting a new action

The code sample allows reading a stored receipt after checking current read access on the object. That read creates no new command and does not reuse old permissions to execute another payout.

A system may require stricter permissions to read receipts; that must be stated in the contract. In all cases, an idempotency key is never a credential.

### 11.2. Same key with different content

The fingerprint must bind action, object, and intent-defining data, including expected version or approval round per the example contract.

Same key with changed content must be handled as a conflict, not reinterpreting the old command. Never automatically swap keys when the prior outcome is unknown just to make the endpoint accept again.

### 11.3. A new key does not bypass obligation invariants

If a payment intent may execute at most one primary payout instruction, enforce appropriate constraints by intent and effect type. Uniqueness on idempotency key or approval round alone is insufficient.

If the business allows partial payments, model partial obligations and already-accepted amounts. Do not apply a simple unique constraint and claim it fits all payment types.

Attempts, retries, and reconciliation of the same effect must use an appropriate durable identifier rather than creating a new obligation just because an approval or key changed.

## 12. Workers must process only properly accepted authority

A service account may have technical permission to call a provider, yet it must not use that to accept arbitrary payment IDs from a queue.

Messages should reference a durably accepted execution command. Workers verify message origin, tenant, command state, and bound content before executing.

Do not let a message payload change the recipient, amount, or payment intent away from the snapshot policy evaluated.

### 12.1. Two contracts for permissions after queuing

| Contract | Meaning |
| --- | --- |
| Authority established at command acceptance | Valid command becomes system work, continuing per its own state and conditions |
| Mandatory re-evaluation before sensitive step | Worker must fetch fresh permissions or context before that step, per designed protocol |

The example in this lesson chooses the first contract for the acceptance point. A product may add dispatch deadlines or re-checks, but must model them explicitly instead of assuming the user session remains alive when the worker runs.

If already sent to the provider with unknown outcome, losing permission or approval expiration does not prove the instruction failed. Do not revert the record to a state allowing repayment; reconcile the original command.

### 12.2. Acting-on-behalf services must preserve the accountability chain

Resulting permissions must align with both granted technical capability and the accepted intent's authority. Never take the union of all user permissions and all service account permissions to create broader access.

Audits must preserve initiator, action requester, approving subjects, and executing service according to each step's accountability.

## 13. All entry points to the same action must preserve semantics

### 13.1. HTTP methods and URLs

Routing must restrict the action's HTTP method and reject out-of-contract paths before producing effects. However, using POST or having `/admin/` in a URL does not replace permission checks.

Read-serving GETs must not invoke a helper that both reads and auto-approves or accepts execution. Aliases, legacy API versions, and support paths must be treated as real entry points.

### 13.2. Generic endpoints and control parameters

Fields such as `force`, `mode=admin`, `skipApproval`, or `actionOverride` must not cause policy to skip a condition the caller has no authority to alter.

If a special recovery action exists, model it as a capability with its own scope and evidence. Do not treat state-editing privileges as the authority to simulate a successful payout.

### 13.3. Batches and imports

Batches must verify action and object permissions for every element. Permission on the first item does not cover the entire list, even if all IDs share the same type.

If there are shared resources or aggregate limits, individually valid items still must be accepted under a protocol protecting the total. Full or partial results must accurately reflect only commands actually accepted.

Internal imports must not insert `EXECUTION_REQUESTED` directly to bypass the command-acceptance service. If a special path exists, it needs equivalent guarantees and separate evidence.

### 13.4. Callbacks and webhooks

A provider allowed to report results for an execution command does not gain permission to invoke arbitrary internal actions. Event types must be mapped to supported handlers rather than dispatching by arbitrary action strings in payloads.

Valid origin, command linkage, tenant, and content must still be verified. A timestamp or `authorized` flag declared by the sender does not create new permissions.

## 14. Responses and audits must tell the truth about actions

Result categories to distinguish:

| Situation | Meaning |
| --- | --- |
| Unauthenticated | No valid identity for an action requiring authentication |
| Lacks action or object permission | No effect produced; restrict details per read permissions |
| Authorized but wrong version or state | Client needs to re-read or follow another transition |
| Insufficient approval or evidence | Execution-acceptance conditions not yet met |
| Policy source unavailable | Cannot evaluate sufficiently; do not default to permit |
| Command accepted | Return receipt or status per contract; do not report nothing happened |
| Execution outcome unknown | Track or reconcile; do not direct client to create a new payout |

403, 404, 409, or other error codes can be used per API policy, though HTTP codes do not themselves guarantee no effect occurred. Returning a rejection response after issuing a command is still buggy behavior.

### 14.1. Do not leak out-of-scope objects

Callers lacking permission do not need to know the amount, recipient, owner, or missing approvers of someone else's record. Public error codes can remain general, while internal reasons are recorded under investigation-access rules.

### 14.2. Auditing an action acceptance

Audits should link canonical actor, tenant, action, object, version, content digest, policy revision, approval IDs used, gate timestamp, and execution command.

Do not log merely `allowed=true`. Record enough data to explain where authority came from and which conditions were evaluated, without logging tokens, secrets, or full sensitive payment payloads.

Success audits and outbox entries must commit alongside local command acceptance. Rejected attempts may need a separate write path because transaction rollbacks discard records written inside the same transaction.

## 15. Policy changes, caching, and reuse limits on decisions

### 15.1. Caches must bind the exact action

An overly broad `canAccess(payment)=true` result is insufficient for approve, cancel, and execute. Caches need semantics for subject, action, resource, and tenant along with required versions or validity bounds.

Never reuse a permit for a smaller amount or old content version on modified content. Signed decisions also do not automatically extend to a different action.

### 15.2. New permissions or endpoints require explicit configuration

When adding an action, define subjects, scope, conditions, and tests before opening the path. Do not let it inherit an overly broad controller rule such as "authenticated is enough".

Someone allowed to create or edit roles can also open new capabilities indirectly. Changes to permissions, hierarchies, or group mappings must be reviewed against governance ceilings and duty combinations.

### 15.3. Revocation lag must be accurately stated

Self-contained tokens, caches, or replicas can continue serving stale data. Mechanisms meeting the action's revocation requirements are needed; do not simply lower a TTL and advertise it as instant.

When using a snapshot at the gate, store the revision and evidence needed to explain the decision. Never use current configuration to retroactively interpret past commands as if it had always applied.

## 16. Testing action endpoint authorization

### 16.1. Positive controls and subject matrix

Prepare an eligible record, usable approvals, matching version, and an independent releaser actor per policy. First prove the valid action is accepted exactly once.

Then keep the remaining preconditions valid while varying one factor at a time:

| Situation | Result to prove |
| --- | --- |
| Reader calls execution-request | Read permission does not become execution-request authority |
| Maker or approver without releaser capability | Not permitted merely for participating in the workflow |
| Tenant admin lacking corresponding business permission | No bypass path under the admin name |
| Releaser in right tenant but wrong unit | Action restricted by object scope |
| Releaser A uses record ID from B | No cross-tenant reads or mutations |
| Actor has role but violates SoD | Command rejected against independence rules |
| Actor uses a second account for the same subject | No fake independence created |
| Caller sends role or `authorized=true` | Does not replace trusted context |

If the base request was already blocked by CSRF, parser, missing body, or wrong version, the test has not proven the action-authorization barrier works. Those errors require separate tests.

### 16.2. State, content, and evidence

1. Call execution action directly from DRAFT or PENDING_APPROVAL.
2. Use approval from an old round or different content.
3. Change amount or recipient while keeping APPROVED state.
4. Use an approval that was revoked or expired at the gate timestamp.
5. One person with multiple roles counted as multiple approvers.
6. Swap nested resource ID to use a payment or evidence from another record.
7. Send extra state, recipient, or amount fields outside contract.
8. Indeterminate policy or unsupported mandatory obligation.

In all rejected cases, verify no execution command, reservation, or unauthorized success event exists. Security auditing of attempts may be permitted under its own policy.

### 16.3. Concurrency and transactions

Use independent transactions with barriers or latches to create specific schedules rather than relying on `sleep`.

```text
A. Two concurrent execution requests on the same record.
   Result: never create two commands or two obligations violating rules.

B. One request accepts execution; one transaction revokes approval.
   Result: decision follows protected ordering and gate,
   never using snapshots outside the consistency contract.

C. Maker edits content while releaser waits on lock.
   Result: never accept a command for new content using old approval.

D. Releaser permission revoked or scope changed while request runs.
   Result: guarantees align with defined permission source and decision point.
```

Inject failures at mandatory audit or outbox steps to verify rollback of both command and held local resources. Tests must re-read state across an actual transaction boundary rather than inspecting entities left in a test cache.

### 16.4. Retries, workers, and alternate entry points

| Situation | Result to prove |
| --- | --- |
| Response lost after commit | Same key returns old command, produces no new effect |
| Same key but changed version, round, or object within key scope | Conflict per contract fingerprint |
| New key on an intent with an existing unique-limited instruction | Cannot bypass obligation constraint |
| Action creation permission lost while receipt read permission remains | Only reads old result per policy; creates no new permission |
| Receipt read permission also lost | Key does not become a credential |
| Worker receives message altering amount or tenant | Never executes differently from bound command |
| Provider timeout | Never opens a path for a new payout instruction before reconciliation |
| Alias, batch, import, or support tool | No less-checked action path exists |

Mocking policy to return `PERMIT` for all requests does not prove authorization is correct. Keep authorization logic and required data checks at the appropriate layer; stub only out-of-scope boundaries like external providers.

## 17. Design mistakes to avoid

| Practice | Why it causes business logic vulnerabilities | Alternative |
| --- | --- | --- |
| Having READ or UPDATE allows any action | Conflates distinct authorities | Business-intent-based permissions |
| Knowing URL is enough to call | Endpoints can be invoked directly | Server-side check on every action |
| Right role without object check | Permissions usable across wrong scopes | Authoritative tenant, relationship, and attribute checks |
| Owner can self-approve or self-execute | Breaks independence rules when prohibited | Subject- and history-based SoD |
| APPROVED state is sufficient | Approval may be stale, expired, or mismatched | Evaluate evidence set at gate |
| Client sends target state, actor, or bypass flags | Caller fabricates permitted conditions | Narrow commands and server-managed data |
| Controller has annotations so service needs no guards | Queues and other paths can bypass | Enforce permissions close to protected action |
| Policy error lets flow continue | Inability to evaluate becomes sufficient permission | Deny execution and classify error properly |
| Permit for object A reused for B | Decision is no longer in scope | Bind action, subject, resource, and content |
| New key grants permission to re-execute | Can create duplicate obligations | Idempotency combined with business constraints |
| Service account trusted for any payload | Service becomes a privilege-escalation proxy | Durable commands and accountability chains |
| Return error after issuing instruction | Response does not reflect real effect | Validate before acceptance, transactions, and outbox |

## 18. Design exercise

Design the payment-execution request action for a multi-tenant system with makers, approvers, releasers, tenant admins, and execution workers. A payment request must have sufficient approvals matching the content, be accepted once per payment intent, and be processed asynchronously.

Describe:

1. Which dedicated permission the action has, and why READ, UPDATE, or APPROVE do not automatically include it.
2. From which sources tenant, object, and all related references are verified.
3. Which subjects and history SoD relies on, including when one person holds multiple accounts.
4. At which gate the approval set, version, and content digest are checked.
5. How the command, transition, local reservations, audit, and outbox commit together.
6. How retrying to read a receipt differs from accepting a new action.
7. Whether the worker uses already-accepted authority or must re-evaluate, and under what contract permission loss or timeouts are handled.
8. Which tests prove no path via aliases, batches, imports, or admin roles can bypass those conditions.

A passing design must explain who may request which action, on which object, and under which conditions, while ensuring only properly authorized intents become durable business effects.
