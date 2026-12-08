# Message consumer authorization

In the **Message Security** chapter of the **Business Logic Security** module, this lesson focuses on determining what a consumer is allowed to do when it receives a message. A consumer is the component that reads and processes messages, typically a background service or worker.

A consumer may hold privileged database accounts, access multiple tenants, and call multiple internal services. Consequently, if it treats every message it reads as a valid command, an abuser can borrow the consumer's privileges to alter prices, bypass approvals, operate across tenants, or create duplicate transactions.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish broker connection permissions, data read permissions, and authority to perform a business action.
- Identify which principals must be checked when a consumer processes delegated commands, business events, or system obligations.
- Enforce authorization by tenant, object, action, parameters, and current state.
- Prevent the consumer from becoming a confused deputy tricked into performing over-privileged actions.
- Combine authorization, transactions, inbox, outbox, and idempotency to preserve invariants under retries.
- Design auditable rejection, quarantine, and replay decisions without creating authorization bypass paths.

## 2. Three authorization decisions at three boundaries

Messages typically cross multiple trust boundaries. Each boundary requires its own decision.

| Boundary | Question to answer | Control examples |
| --- | --- | --- |
| Connection and subscription | Which service may read from which message source? | Service identity, secure connection, broker ACLs or equivalent policies |
| Ingestion and interpretation | Is this source allowed to send this message type and scope? | Trusted source verification, message type, version, intended target, and emitter restrictions |
| Business effect creation | Is this specific action allowed on the current target object? | Object-level authorization, delegation, approval, state, limits, and invariants |

A broker that properly restricts read paths reduces which sources can access data. The decision to transition an order state must still be enforced at the service applying the change.

For example, a consumer is allowed to read the refund request queue. That does not automatically allow it to refund any amount for any order. It must still verify the request source, refund obligation, authorized delegate if any, owning tenant, limits, and payment state.

Read permission is also critical: messages may contain customer data, internal pricing, or transaction details. A consumer not authorized to read a tenant's data should not ingest the full payload only to discard it later.

## 3. Distinguishing participating principals

Multiple identities may exist during a single handling pass:

| Principal | Meaning | Common mistake |
| --- | --- | --- |
| Consumer identity | Service executing the handling code | Using the service's broad privileges to legitimize any request |
| Verified emitter | Service or component allowed to produce the message | Trusting a `producerService` string self-declared in the payload |
| Initiator | Person who originally created the business request | Trusting a `userId` without delegation evidence |
| Authorized execution principal | Identity granted permission to act on someone's behalf | Allowing another consumer to reuse a grant not meant for it |
| Tenant and object owner | Scope of data, resources, and permissions | Taking `tenantId` from the body as the final authority |

Even a valid emitter can send out-of-scope requests due to bugs or compromise. You must bind the source to the action types, tenants, and objects or object groups it is permitted to affect.

A **confused deputy** situation occurs when a privileged consumer is steered into doing work that the requester is not allowed to do. For example, an ingestion service might pass a customer-supplied `orderId`; the consumer uses its internal account to refund that order without verifying ownership.

The defense is to make the chain of authority explicit and enforce object-level checks where the effect is applied, rather than inferring authority from "the message made it into the system."

## 4. Choosing an authorization model based on message semantics

Not all messages carry the same semantics. Distinguish commands proposing an effect from events recording an already-occurred fact.

### 4.1. User-delegated commands

Example: `ApproveRefundRequested` proposes approving a refund for a specific order.

The consumer needs evidence showing who may request, who may execute, what action, what scope, what expiration, and which approvals must exist. If policy requires the permission to remain valid at processing time, the user having permission at submission time is not enough.

A message ingested at 10:00 but processed at 10:20 may need to be rejected if the permission was revoked or the approval expired before the execution decision point.

### 4.2. Events about a committed business fact

Example: `PaymentCaptured` notifies that a payment collection was confirmed and durably recorded.

The consumer must verify that the source is authorized to emit that event, check supporting evidence or business references, check object scope, and verify allowed state transitions. It can then fulfill a downstream obligation under defined service authority.

It is not necessarily required that the original user still retain active permissions to process an already-committed fact. If a customer closes their account after paying, the system must still record or reconcile the payment properly.

Conversely, naming an event `PaymentCaptured` does not make its data true. The emitter must genuinely have authority to assert the event, and the event must match the contract, transaction identity, and invariants.

### 4.3. System obligations

Example: revoking expired access, releasing reservations, or updating state following an already-approved decision.

Service authority scoped by obligation type and object may be used. The original user's session expiring should not accidentally block a mandatory protective obligation, yet the consumer must still prove the obligation exists and current conditions permit the action.

| Message type | Primary basis of authority | What to avoid |
| --- | --- | --- |
| Delegated command | Granted permission and corresponding execution policy | Retaining indefinite permission from a one-time API check |
| Committed event | Authoritative source and valid business fact | Turning a self-declared event into authority to modify any object |
| System obligation | Service policy and obligation record | A service account with global, object-unscoped privileges |

Each handler must be bound to an explicit model. Never let the same handler rely on user permissions in one case and silently fall back to service privileges simply because a check failed.

## 5. Consumer authorization invariants

An illustrative set of invariants:

1. Only authorized sources can produce the message types accepted by a handler.
2. Source identity and decision-affecting fields must have integrity evidence appropriate to the architecture.
3. Actions only affect objects within the granted scope; knowing an ID does not grant permission.
4. Delegated commands do not exceed approved actions, parameters, expirations, or limits.
5. The consumer does not use service account privileges to compensate for missing requester permissions.
6. Approvals must match the business content and version; changing the amount or recipient must not preserve the old approval.
7. A business obligation only produces effects the allowed number of times, even if the message is redelivered.
8. State transitions must be valid at the point of application, even when the payload reflects stale state.
9. Rejections or quarantines must leave an appropriate audit trail; retries do not turn an unauthorized command into a valid one.
10. All replay paths and support operations are subject to the same business constraints.

These invariants must live in the shared execution layer or where effects are applied. Checks on an admin screen do not protect paths where a worker is invoked directly.

## 6. Authorization context inside messages

A command might carry the following references:

```json
{
  "messageId": "msg-742",
  "messageType": "ApproveRefundRequested",
  "schemaVersion": 1,
  "intendedConsumer": "refund-approval-worker",
  "tenantId": "tenant-17",
  "initiatorId": "user-31",
  "delegationId": "grant-906",
  "operationId": "refund-208",
  "orderId": "order-551",
  "expectedOrderVersion": 12,
  "requestedAt": "2026-11-22T03:00:00Z",
  "expiresAt": "2026-11-22T03:10:00Z"
}
```

This is a structural example; it does not mean the fields are already trustworthy. The consumer must obtain the verified source from an appropriate connection or message protection mechanism, then check against server-side policy.

Design principles:

- `initiatorId` is a reference to be verified; it does not self-prove that the person delegated authority.
- `delegationId` must point to a valid grant, or be replaced by a scoped delegation credential with appropriate conditions and revocation support.
- `intendedConsumer` limits where the grant may be used; the consumer must check the authorized target per contract.
- A caller-supplied `expiresAt` must not extend the underlying grant. Decisions must evaluate all relevant authoritative limits.
- `operationId` stably identifies the obligation across multiple message deliveries.
- `expectedOrderVersion` can detect content approved against an old version, per operation policy.

Do not place passwords or long-lived user session tokens in payloads for the consumer to reuse arbitrarily. Delegated authority must explicitly restrict action, recipient, scope, and duration.

If using signatures or MACs, protected data must cover all fields capable of altering the decision, including message identifier, type, target, scope, grant, and business content. Use a consistently defined byte-signing or canonicalization scheme; do not arbitrarily sign one JSON representation and verify a differently parsed one.

Successful integrity verification proves an association with a trusted key or identity under the protocol. Whether that source is authorized to request the action on this object still belongs to the authorization policy.

## 7. Object-level authorization checks at the consumer

A handling flow should answer sequentially:

1. Who is the verified source, and is it allowed to send this message type and scope?
2. Is this handler an authorized target of the command or event?
3. Is this a delegated command, committed event, or system obligation?
4. Which tenant does the actual object belong to, and what are its current version and state?
5. Does the chain of authority permit the exact action and current parameters?
6. Does the effect violate invariants, limits, or separation of duties?
7. Has the obligation already been executed, or is another attempt concurrently in flight?

For example, when handling `order-551`, the consumer must load data under a verified scope and verify ownership relationships. Never just compare two `tenantId` fields both taken from the payload and conclude cross-tenant access has been prevented.

Related objects must also be checked. A valid in-scope order must not allow swapping the payout recipient to an out-of-scope account. Sensitive parameters such as amounts, approved prices, and receiving accounts should be verified against authoritative business sources.

For batches, authorization must cover every object. Specify clearly whether the entire batch is atomic or each item has an independent result. Never allow a valid first object in a list to serve as execution authority for the remaining objects.

## 8. Timing of authorization checks and revocation

Messages can wait in queues for a long time. An admission decision at the ingress API is insufficient to prove a command is permitted when the consumer executes.

For permissions required to remain valid at processing time, the consumer must re-verify:

- The granted user or service is still permitted to execute.
- The grant has not expired, been revoked, superseded, or exhausted its quota.
- The approval still matches the content and version to be applied.
- The target object has not been cancelled, closed, or moved into a disallowed state.
- Policy rules governing the command are still satisfied.

A token's signature does not by itself reflect whether permissions were revoked after the token was issued. If revocation must take effect for new commands, query sufficiently consistent state or use an equivalent verification mechanism.

Within the same database, authorization checks and updates can be coordinated using locks or versions. The revocation flow must follow the matching protocol. If a revocation transaction takes effect before the command's check point, the command must be blocked.

If the command already acquired execution rights under the protocol before revocation completed, specify clearly whether it may finish or must be stopped at a later step. Never promise retroactive revocation of an already-committed effect.

When authorization and effects live in different services, define acceptable staleness and the authoritative decision point. Permission caches, short token lifetimes, or a version field do not by themselves guarantee instantaneous system-wide revocation.

## 9. Illustrating a handling flow with transactions and inbox

The Java-style pseudocode below illustrates a delegated refund approval handler. It assumes authorization, business, inbox, and outbox data can be protected within the same database. Repositories and policies must be implemented according to actual transaction mechanics.

```java
Disposition handle(TrustedDelivery delivery, byte[] rawMessage) {
    VerifiedMessage message = verifier.verifyAndParse(delivery, rawMessage);

    // Source comes from trusted evidence, not from producerService in the body.
    VerifiedScope scope = sourcePolicy.requireAllowed(
        message.sourceIdentity(),
        message.type(),
        message.intendedConsumer(),
        message.tenantId()
    );

    return transaction.run(() -> {
        InboxEntry entry = inbox.lockOrCreate(
            HANDLER_ID, message.sourceIdentity(), message.messageId()
        );
        entry.requireSameProtectedContent(message);

        if (entry.isCompleted()) {
            // Cause no effect and do not return business payload externally.
            return Disposition.ACK_DUPLICATE;
        }

        DelegationGrant grant =
            grants.lockForUpdate(message.delegationId());

        RefundContext context = refunds.lockContextForTenant(
            scope.tenantId(), message.operationId()
        );
        Instant checkedAt = databaseClock.currentInstant();

        authorization.requireDelegatedRefundApproval(
            message, scope, grant, context, checkedAt
        );

        OperationReceipt operation = operations.lockOrCreate(
            context.tenantId(), "REFUND_APPROVE", context.refundId()
        );
        operation.requireSameBusinessIntent(context, message);

        if (operation.isCompleted()) {
            entry.completeWithoutNewEffect(operation.id());
            return Disposition.ACK_DUPLICATE;
        }

        context.requireApprovalTransitionAllowed();
        ApprovalResult result = context.approveRefund(
            grant.authorizedSubjectId(), checkedAt
        );
        grants.consumeBudgetIfLimited(grant, context);

        operation.complete(result);
        audit.appendApproval(message, grant, context, checkedAt);
        outbox.appendRefundApproved(context, operation.id());
        entry.complete(operation.id());

        return Disposition.ACK_COMMITTED;
    });
}
```

The `requireDelegatedRefundApproval` function must verify all meaningful relationships, such as:

- The grant is intended for the right consumer and verified initiating principal.
- The `REFUND_APPROVE` action is included in the grant.
- Tenant, order, and refund request match.
- Amount, recipient, approved version, and limits are within scope.
- The grant and approval are still valid at the decision point.
- The approver is independent from the requester if policy mandates separation of duties.
- The obligation and object have not been cancelled or superseded under relevant conditions.

Protocol conditions:

1. The inbox has a unique constraint on the chosen scope; two concurrent consumers must never freely create two records.
2. The message fingerprint or protected content must include decision-affecting data. Same ID with different content is a conflict to handle, not a valid duplicate.
3. The business obligation store also has its own deduplication constraint. Two different `messageId` values can still request the same approval.
4. Revocation, permission modification, refund modification, and execution paths must follow consistent locking or versioning protocols.
5. The timestamp used for expiration checks is obtained after necessary lock waits, with well-defined clock semantics.
6. Audit, outbox, business outcome, and inbox commit together in this model.
7. The consumer acknowledges the message only after the required transaction has committed successfully.

If the process crashes after commit but before broker acknowledgment, the message may be redelivered. A completed inbox entry accurately identifies the redelivery and avoids executing again.

The `ACK_DUPLICATE` branch only acknowledges a message that already has a durable outcome or an obligation already processed under that branch's conditions. It does not return sensitive results to an arbitrary caller. If a receipt-reading API exists, that API needs its own read authorization.

## 10. Inbox and idempotency do not replace authorization

There are two distinct problems:

- Inbox prevents the same message from causing repeated effects within the chosen handler scope.
- Business idempotency prevents the same obligation from being executed again across different messages or invocation paths.

For example, two messages `msg-742` and `msg-743` both propose approving `refund-208`. The inbox may treat them as two separate messages. Business constraints must still prevent duplicate approval or payout for the same obligation.

Conversely, a message with a new ID and a valid idempotency key must still pass authorization. Deduplication never makes an out-of-scope command valid.

For a completed message redelivered intact, the duplicate may be acknowledged after verifying source, protected content, and matching receipt, even if the original execution permission has since expired. No new effect occurs in that case.

For a request creating a new effect, the consumer must enforce the applicable authorization policy. Never reuse an old receipt for a payload whose amount, target object, or recipient changed.

Inbox retention must match the redelivery window and audit needs. If the inbox is purged early, business invariants or receipts must still prevent an old effect from being re-created. Technical duplicate retention expiring never creates permission to perform a business action a second time.

## 11. Handling rejections, transient errors, and unknown outcomes

Not all failures should enter the same retry loop.

| Situation | Typical decision | What to preserve |
| --- | --- | --- |
| Cannot verify source or integrity | Reject or quarantine per policy | Cause no effect; do not trust unverified metadata |
| Source not allowed to send this action type | Auditable rejection | Do not route to a higher-privileged handler |
| Command outside tenant or object scope | Reject | Do not leak unauthorized object details |
| Permission expired or revoked | Rejected outcome per policy | Retries must not extend expired permissions |
| Authorization decision service unavailable | Keep retryable error or route to bounded handling | Do not allow by default due to missing decision |
| Obligation already completed | Handle duplicate per evidence | Cause no additional effect |
| External call timed out after dispatch | Reconcile outcome | Do not assume with certainty that it did not execute |

Rejecting a command can be a final business outcome that must be reported back to the requesting system. Distinguish that outcome from messages that cannot be authenticated or parsed.

If the handling transaction rolls back, a rejection record written inside the same transaction can also be lost. Rejection or quarantine recording paths must be designed appropriately to preserve durable evidence without creating unauthorized business effects.

Decisions to acknowledge, reject redelivery, or move to DLQ depend on the broker protocol. Regardless of the mechanism, messages needing investigation must not be discarded before minimum evidence and handling state are persisted per policy.

For transient authorization errors, retries need budgets and deadlines. A command that expires while waiting must be re-evaluated against current time; retry duration does not pause the permission clock.

## 12. Replay, DLQ, and operational tooling

A DLQ holds messages that could not be processed. It grants no additional authority to the message.

A replay path must preserve or verify:

- Original source and evidence of the content requiring protection.
- Handler, tenant, and target object.
- Obligation identifier and associated deduplication keys.
- Authorization or business grounds to apply upon re-execution.
- Replay reason, operator, and additional approvals if required.

A message may be wrapped in an operational tool envelope. The consumer must distinguish the replay tool's identity from the original authority basis. The fact that a tool has permission to read the DLQ does not mean every payload inside may be executed with administrative privileges.

If business content is modified, it is a new command or a new version requiring re-evaluation under policy. Do not keep old signatures, approvals, or receipts for altered content.

Permission to view payloads, permission to select for replay, and permission to cause effects are separate permissions. Support interfaces must enforce checks by tenant and object, rather than letting every on-call operator view or replay across the entire system.

Batch replays must also enforce effect controls and per-obligation outcomes. Never let an operational action accidentally create thousands of new effects simply because inbox records expired.

## 13. Consumer permissions toward brokers and data

Beyond business decisions, restrict the consumer's technical privileges:

- Use traceable service identities, separated by deployment needs and appropriate trust boundaries.
- Allow reading only authorized sources and joining authorized consumer groups or queues under broker controls.
- Restrict abilities to create message sources, alter routing configurations, administer permissions, or write to other sources.
- Restrict database and target API permissions by service role.
- Control who can access the consumer's logs, DLQs, connection credentials, and secrets.

Topic, queue, or group names do not by themselves prove content authority. Nor should policies be built solely from a caller-chosen naming substring, such as "if the topic contains `tenant-17`, it may modify any data of `tenant-17`."

For multi-tenant data, architectural options include separating sources, separating consumers, or using a clearly scoped central service. Whichever approach is chosen, control both payload reads and effects. A filter inside the handler cannot take back data the consumer has already read or logged.

Revoking a consumer identity must be coordinated with in-flight messages, connection rights, and target-calling capabilities. Stopping new message consumption does not necessarily stop an in-flight external operation; understand the limits of each mechanism.

## 14. Preserving authorization context across processing steps

### 14.1. Do not let one message's context leak into another

A consumer may process multiple tenants concurrently within the same process. An improperly cleared global variable or `ThreadLocal` can cause a subsequent message to execute under the previous message's tenant scope.

Prefer passing immutable authorization context per invocation. If a framework uses thread-scoped or async-task-scoped context, ensure proper setup, propagation, and teardown across its lifecycle. Never infer the current tenant from a value left over from a prior handling pass.

### 14.2. Do not turn forwarding into transferring full privileges

Consumer A may call Service B or emit a follow-up command. A's permissions in the current step do not automatically apply to all downstream steps.

Service B must verify its own authoritative source, object scope, and basis for action. If delegating authority, that delegation must be scoped specifically to B and restricted to the exact purpose; never forward a broad role claim such as `ADMIN` for B to trust blindly.

A `RefundApproved` event may create a payout obligation under service policy. The payout handler must verify the approval and corresponding obligation; never allow arbitrary sources to send an event of the same name to transfer funds.

### 14.3. Enforcing ordering and state semantically

Messages can arrive late, duplicated, or out of order. A command targeting an old object version may have to be rejected. A valid historical event, on the other hand, may still need to be recorded or reconciled.

Do not apply a single rule of "drop if version differs from current" to every message type. Determine whether the handler is updating current state, processing an obligation, or building history.

Use versions, obligation identifiers, and state machines appropriately. A self-declared timestamp in the payload or worker arrival order is not sufficient evidence to overwrite newer data.

## 15. Audit and decision evidence

A useful decision record typically includes:

- Handler and executing consumer identity.
- Verified source, `messageId`, `operationId`, and processing attempt identifier.
- Message type, schema version, and relevant policy version.
- Initiating principal, grant, or system obligation basis.
- Tenant, object, action, and limits checked.
- Decision timestamp, allow/deny outcome, and structured reason code.
- Business outcome or links to persisted receipts and events.

Do not log tokens, connection secrets, full payment details, or sensitive payloads purely for debugging convenience. Use identifiers and properly normalized content fingerprints for correlation.

For unverified messages, self-declared strings must be labeled with their true origin and length-bounded. Never allow such data to spoof identities in logs, inject control content, or cause unbounded cardinality in monitoring tags.

Alerts should help detect patterns such as frequent cross-tenant requests, repeated IDs with differing content, use of expired grants, or a source attempting to send out-of-scope action types. Alerts assist detection; blocking decisions must still reside on the execution path.

## 16. End-to-end scenario: queued refund approval

Suppose `user-31` is granted permission to approve refund request `refund-208` for `tenant-17`, subject to a limit and separation from the requester.

1. The ingress API authenticates the user and creates a command bound to the grant, target object, and version to approve. It does not let the user pick roles or out-of-scope tenants.
2. An authorized emitter delivers the command to the approval consumer. Source and content evidence are preserved per the defined protocol.
3. The consumer verifies source, message type, and target. It fetches the grant and refund data from authoritative sources.
4. Within an appropriate synchronization scope, the consumer checks current permission, amount, object, approval, separation of duties, and state.
5. The consumer persists the approval outcome, obligation receipt, audit, outbox, and inbox according to the chosen transaction model.
6. If the process crashes after commit but before broker acknowledgment, redelivery is recognized and creates no additional approval.
7. If a command with a new ID targets the same obligation, business constraints prevent duplicate effects.
8. If the permission was revoked before the effective check point, the command is rejected. The consumer does not switch to its own administrative privileges to proceed.
9. When another service handles the payout obligation, it independently verifies the approval evidence and payout invariants rather than merely trusting an event name.

If the message is sent to the DLQ and replayed hours later, permissions and state must be evaluated under the command's model. An operator cannot resurrect expired permissions by clicking "replay."

## 17. Testing consumer authorization

Tests must observe decisions, business data, limits, inbox, outbox, and receipts. An error code or rejection log alone does not prove an effect did not occur.

| Scenario | Outcome to prove |
| --- | --- |
| Service lacks permission to read source | Broker blocks per applicable policy |
| Payload self-declares source or admin role | Not trusted without verified evidence |
| Valid source sends out-of-scope action type | Rejected before causing an effect |
| Target or authorization-affecting field modified | Fails integrity checks and target binding |
| Tenant or object ID swapped in command | No cross-tenant or unauthorized object effect |
| In-scope order, but payout recipient swapped | Blocked by parameter and business relationship checks |
| Permission expires while waiting in queue | New execution rejected per policy |
| Revocation races with execution transaction | Outcome follows published decision point |
| Requester attempts self-approval when policy forbids it | No valid approval result created |
| Two deliveries of same message run concurrently | Single effect, consistent receipt and limits |
| Same ID with different content | Conflict handled; old result not reused for new content |
| Two different IDs for same obligation | No duplicate business effect created |
| Process crashes after commit before ACK | Redelivery does not execute again |
| Current permission lost, yet completed duplicate redelivered | No new execution; duplicate handled per appropriate evidence |
| Authorization service temporarily unavailable | Consumer does not self-allow or escalate privileges |
| DLQ replay with modified payload | Does not retain authorization or approval evidence of old content |
| Consumer interleaves two tenants | No authorization context leakage across invocations |
| Event source lacks authority to assert fact | Does not create obligation from event name alone |
| User loses permission after business fact committed | Valid system obligation still processed under its own model |
| External call times out after executing | Reconciled and deduplicated; no arbitrary new command sent |

For revocation races, use synchronization points to deliberately drive lock, decision, and commit orderings. For expirations, use a controllable clock and test before expiration, at expiration, and after expiration.

For committed events, test both fact evidence and downstream obligations. For delegated commands, test current permissions and scope. These two groups require different expectations; lumping them into a single "user has role" test misses critical decisions.

## 18. Decisions to clarify before implementation

A sufficiently concrete consumer design must answer:

1. Which sources and which tenants' data is the consumer allowed to read?
2. Which sources are allowed to send each message type and scope?
3. Does each handler process a delegated command, committed event, or system obligation?
4. How are identity, grants, and decision-affecting fields verified?
5. Where are object-level permissions, parameters, approvals, and state checked?
6. How do revocation or expiration affect pending and in-flight commands?
7. Which types of duplication do the inbox and business obligation constraints prevent?
8. How are rejections, transient errors, and unknown outcomes handled and evidenced?
9. Which permissions, versions, and approvals are required to replay or edit a message?
10. What does the target service check when the consumer triggers effects in another system?

Consumer authorization protects the execution chain from message provenance down to the final effect. Every step requires clear authority grounds, verifiable object scope, and mechanisms that preserve invariants when messages arrive late, are redelivered, or are replayed by operational tools.
