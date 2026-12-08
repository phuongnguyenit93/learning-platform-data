# Message duplication

## 1. Objectives and scope

In the **Message Security** chapter, message duplication occurs when the same content or business intent is delivered to a consumer multiple times. Causes may include legitimate retries, lost responses, process crashes, replay operations, or deliberate actions aimed at obtaining additional entitlements and effects.

The business logic security issue arises when each receipt of a message produces a new effect: crediting points multiple times, refunding multiple times, granting extra quota, deducting inventory, or issuing duplicate payout commands.

After this lesson, learners can:

- Distinguish duplicate message delivery, replay, and multiple messages representing a single business effect.
- Choose deduplication identifiers and scopes aligned with the tenant, producer, and action type.
- Combine inbox, unique constraints, transactions, and state checks to preserve invariants.
- Handle consumer contention, lost acks, pre/post-commit failures, and unknown external outcomes.
- Test changing message IDs, modifying payloads, key poisoning, and replaying after deduplication data expires.

Table names, states, and processing algorithms in this lesson are illustrative designs. Business keys and retry policies must be determined based on the actual behavior of the system.

## 2. Why can a message arrive multiple times?

A system does not need to be under attack to generate duplicate messages:

1. A producer sends a message without receiving confirmation from the broker, so it resends.
2. A consumer commits data and then crashes before acking; the broker redelivers.
3. A consumer processes slowly, loses connection, or is replaced by another instance.
4. An outbox publisher finishes sending but fails to record the sent status in time.
5. An operator replays data from a dead-letter queue or re-runs a batch.
6. An event source creates two message IDs for the same business event.

RabbitMQ describes scenarios where a producer must resend when confirmation is not received and consumers may receive messages again. Consumers must be designed to tolerate duplicate deliveries. [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability).

An attacker can exploit legitimate retry paths instead of breaking the protocol: re-sending webhooks, changing message IDs, issuing multiple concurrent requests, or requesting replays via administrative tools.

The security objective is to maintain the exact number of effects allowed by business rules, even when transport and processing involve multiple attempts.

## 3. Forms of duplication to distinguish

| Form | Example | Is checking only the message ID sufficient? |
| --- | --- | --- |
| Redelivery of the same message | Broker redelivers `MSG-82` after consumer loses ack. | Can identify this delivery if the identifier is kept stable. |
| Republish with a new ID | `MSG-82` and `MSG-93` both report that the same order was paid. | No. |
| Two producers representing the same effect | A webhook and a reconciliation job both propose awarding points for one order. | No. |
| Replay after a long time | Old message is replayed after the inbox has been purged. | No, unless another business guardrail remains. |
| Same ID with different content | `MSG-82` first records 100 points, next records 1000 points. | Must detect the conflict, not merely treat it as a normal duplicate. |
| Same content representing two valid actions | Two independent orders both earn 100 points. | Must not merge merely because payload or point values look identical. |

**Replay** typically refers to re-injecting old messages back into the system. **Duplication** describes a message or intent appearing multiple times. Replay can cause duplication; duplication can also happen due to transport faults with no malicious intent.

### Idempotency is a property of the effect

A handler is idempotent with respect to a business key when processing the same action again does not further change the completed business state:

```text
businessState(process(process(S, M), M))
    = businessState(process(S, M))
```

Here, attempt logs or metrics may increase. What must be preserved is not awarding extra points, deducting extra money, or creating extra entitlements simply because the same action was processed again.

"Writing the same value" can sometimes look idempotent, yet accompanying side effects may still repeat. For example, updating `status=PAID` a second time and then emitting a new point-awarding command still violates the invariant.

## 4. End-to-end scenario: awarding loyalty points for an order

Suppose tenant `T-17`'s program `LOYALTY-17` awards purchase points once per eligible order. Order `ORDER-771` belonging to member `MEMBER-9` earns 100 points according to the defined ruleset.

The transported event may look like:

```json
{
  "messageId": "MSG-82",
  "schemaVersion": 1,
  "eventType": "OrderPaymentConfirmed",
  "producer": "order-service",
  "tenantId": "T-17",
  "orderId": "ORDER-771",
  "settlementId": "SETTLEMENT-82"
}
```

The producer might resend the exact same message or send `MSG-93` also pointing to `ORDER-771`. The consumer must recognize that the entitlement remains one purchase-point award for the same order in the same program.

Invariants of the example:

- At most one `ORDER_EARN` operation per tenant, program, and order.
- The receiving member is taken from authoritative order/entitlement data, not from a self-declared recipient in the message.
- Points are calculated from a trusted business-rule snapshot; do not trust an additional `points` field sent by an unauthoritative source.
- Point ledger, balance, processing state, audit, and outbound events commit together when in the same database.
- Reversing or adjusting points is a separate linked operation, not deleting the earn record to allow an old message to run again.

Illustrative effect key:

```text
tenantId + programId + orderId + benefitType=ORDER_EARN
```

Do not include attempt count, message ID, or consumer deployment version in this key. Changing those operational values does not create a new purchase entitlement.

In the example, upgrading the rule version does not automatically permit re-awarding old orders either. If the business runs a valid supplementary bonus campaign, it must have a distinct, explicitly identified and authorized benefit type.

## 5. Designing deduplication identifiers and scopes

### 5.1. Three layers of identifiers

| Layer | Identifier | Role |
| --- | --- | --- |
| Transport | `messageId`, `producerNamespace` | Identifies one message from one source. |
| Processing | `consumerName` | Identifies an independent handler or processing purpose. |
| Business | Order, program, benefit type | Protects the permitted number of effects. |

The inbox can use the key:

```text
(consumerName, producerNamespace, verifiedTenantId, messageId)
```

Points to note:

- `producerNamespace` must be tied to the authenticated source, not just a `producer` string in the body.
- Tenant must be verified via source and object relationships; never let senders arbitrarily choose another tenant's namespace.
- `consumerName` should remain stable across deployments of the same function. Upgrading software versions is not a default reason to reprocess all old entitlements.
- Two consumers with independent purposes, such as updating a projection and awarding points, need separate namespaces. One consumer finishing must not cause another consumer to drop a valid event.

### 5.2. Business keys must not be solely controlled by the sender

If callers can pick a fresh key on every request, deduplication by that key cannot prevent them from creating multiple effects for the same order. The backend must derive the effect key from the target object and allowed benefit type.

Conversely, if the key is too broad—such as `memberId` alone—one point award could block all subsequent valid orders for that member.

A good key properly distinguishes legitimate distinct actions while collapsing retries of the same action onto a single effect.

### 5.3. Binding keys to content

The inbox should store a fingerprint of meaningful content: schema, event type, tenant, target object, and relevant immutable data. When the same inbox key appears again:

- Equivalent content: handle as redelivery.
- Different content: handle as an integrity conflict; never overwrite old data or return success as if nothing were wrong.

The fingerprint must rely on a deterministic canonical representation or immutable contract bytes. Do not let JSON whitespace differences make semantically identical events look different, nor omit fields affecting authorization or effects.

Metadata that can change per delivery, such as attempt count or delivery timestamp, must be excluded from immutable business content. Hashing does not by itself prove the sender; appropriate source and integrity verification are still required.

## 6. Consumer inbox and guardrails at the business ledger

The inbox stores each message's processing result for a consumer. It identifies redeliveries of the same message, yet a unique constraint on the business effect is still needed to handle changing message IDs.

Minimal schema in PostgreSQL syntax:

```sql
CREATE TABLE consumer_inbox (
    consumer_name       text NOT NULL,
    producer_namespace  text NOT NULL,
    tenant_id           text NOT NULL,
    message_id          text NOT NULL,
    payload_digest      text NOT NULL,
    state               text NOT NULL
        CHECK (state IN ('PROCESSING', 'COMPLETED', 'REJECTED')),
    operation_id        uuid,
    reason_code         text,
    processed_at        timestamptz,
    PRIMARY KEY (
        consumer_name, producer_namespace, tenant_id, message_id
    )
);

CREATE TABLE reward_operation (
    operation_id        uuid PRIMARY KEY,
    tenant_id           text NOT NULL,
    program_id          text NOT NULL,
    order_id            text NOT NULL,
    member_id           text NOT NULL,
    benefit_type        text NOT NULL CHECK (benefit_type = 'ORDER_EARN'),
    points              bigint NOT NULL CHECK (points > 0),
    policy_snapshot_id  text NOT NULL,
    input_fingerprint   text NOT NULL,
    created_at          timestamptz NOT NULL,
    UNIQUE (tenant_id, program_id, order_id, benefit_type)
);
```

This structure illustrates deduplication. In real implementations, add tenant, member, program, balance relationships, and appropriate data constraints. Identifiers and input lengths must also be bounded before writing.

In the short-transaction flow of this lesson, `PROCESSING` exists only within an uncommitted transaction. Before commit, the inbox row must transition to `COMPLETED` or a defined terminal rejection outcome. Retryable errors roll back the transaction, avoiding leaving a "processed" row that blocks all subsequent attempts.

If work is long-running enough to require committing an in-progress state separately, the design needs leases, processing generations, crash recovery, and checks at the effect-creation point. A permanent `PROCESSING` flag is not a complete solution.

## 7. Atomic claiming and consumer contention

The following check-then-write pattern has a race condition:

```java
if (!inbox.exists(key)) {
    wallet.addPoints(100);
    inbox.saveCompleted(key);
}
```

Two consumers can both observe "does not exist" and both award points. In-memory locks on one instance do not protect other instances either.

One claiming approach using PostgreSQL:

```sql
INSERT INTO consumer_inbox (
    consumer_name, producer_namespace, tenant_id, message_id,
    payload_digest, state
)
VALUES (
    :consumer_name, :producer_namespace, :tenant_id, :message_id,
    :payload_digest, 'PROCESSING'
)
ON CONFLICT (
    consumer_name, producer_namespace, tenant_id, message_id
)
DO NOTHING
RETURNING message_id;
```

If a row is returned, the transaction just claimed a new message. Otherwise, load the corresponding record and compare fingerprint, state, and outcome.

PostgreSQL provides `ON CONFLICT DO NOTHING` to skip inserting when conflicting with the specified constraint; `RETURNING` reflects the row actually inserted in this case. [PostgreSQL INSERT](https://www.postgresql.org/docs/16/sql-insert.html).

An important isolation detail: under `READ COMMITTED`, an `INSERT ... DO NOTHING` may skip inserting due to another transaction even though that row was not yet visible in the snapshot when the statement began. Reading the existing outcome must follow appropriate snapshot semantics; do not assume a CTE in the same statement always returns the contending row. [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

In this illustrative design, after a failed claim, the repository reads in a subsequent query under the chosen isolation level. If a stable result cannot be read yet or serialization/deadlock errors occur, roll back and retry under control. Never treat "no row seen" as permission to create an effect outside a transaction.

Always specify the conflict target explicitly. Never use an unconstrained `DO NOTHING` that hides unrelated constraint violations and treats them all as valid duplicates.

## 8. Complete processing transaction: Java pseudocode

Inputs must be size-bounded, decoded against a fixed schema, and source-verified before entering the following flow. Producer, tenant, and processing purpose must be verified; an invalid message must never occupy the lock of a valid message.

The code below is Java pseudocode. It assumes inbox, orders, reward snapshots, operations, balances, audit, and outbox can be coordinated within the same transactional database.

```java
HandlingResult handle(VerifiedOrderPaid event) {
    return transactions.required(() -> {
        InboxKey key = InboxKey.of(
            "loyalty.order-paid",
            event.authenticatedProducerNamespace(),
            event.verifiedTenantId(),
            event.messageId());

        InboxClaim claim = inbox.tryInsertProcessing(
            key, event.semanticDigest());

        if (!claim.created()) {
            InboxRecord previous = inbox.loadStableResult(key);
            if (!previous.payloadDigest().equals(event.semanticDigest())) {
                securityAudit.appendMessageIdentityConflict(key, event);
                return HandlingResult.quarantine("MESSAGE_ID_CONTENT_CONFLICT");
            }
            return HandlingResult.fromStoredResult(previous);
        }

        Order order = orders.lockByTenantAndId(
            event.verifiedTenantId(), event.orderId());
        RewardSpec spec = rewardSpecs.requireTrustedSnapshot(
            order, event.settlementId());
        authority.requireAllowedRewardEvent(event, order, spec);

        Optional<RewardOperation> existing = rewardOperations.findOrderEarn(
            spec.tenantId(), spec.programId(), spec.orderId());

        if (existing.isPresent()) {
            existing.get().requireSameBusinessInput(spec);
            inbox.markCompleted(key, existing.get().id());
            audit.appendBusinessDuplicateObserved(event, existing.get());
            return HandlingResult.existing(existing.get().id());
        }

        RewardDecision decision = rewardRules.evaluateCurrent(order, spec);
        if (decision.retryable()) {
            throw new RetryableBusinessState(decision.reasonCode());
        }
        if (!decision.allowed()) {
            inbox.markRejected(key, decision.reasonCode());
            audit.appendRewardRejected(event, order, decision);
            return HandlingResult.rejected(decision.reasonCode());
        }

        RewardWallet wallet = wallets.lockByTenantProgramAndMember(
            spec.tenantId(), spec.programId(), spec.memberId());

        RewardOperation operation = rewardOperations.insertUniqueOrderEarn(spec);
        wallets.addPointsWithCheckedArithmetic(wallet, spec.points());
        audit.appendRewardApplied(event, operation, wallet);
        outbox.appendRewardGranted(operation);
        inbox.markCompleted(key, operation.id());

        return HandlingResult.applied(operation.id());
    });
}
```

Requirements to preserve in implementation:

1. Points, recipient, and program come from the permitted canonical snapshot. The snapshot must not silently switch to a newer policy on retries.
2. The handler and related order/entitlement modification flows must follow a consistent lock order, such as locking the order before the wallet when both are needed. Reading conditions outside the transaction and updating balances afterward is insufficient.
3. The operation's unique constraint is the final guardrail for different message IDs. If a unique violation occurs due to contention, roll back and query/reconcile in an appropriate transaction; never keep using a failed transaction.
4. Mark a terminal rejection only when policy genuinely treats it as the message's final outcome. An unready dependency must not be turned into a permanent `REJECTED` merely to stop retries.
5. Mandatory audit and outbound events are written in the same transaction or an equivalent durable mechanism. Never emit `RewardGranted` before the point-crediting transaction commits.
6. The consumer acks after required persistence has committed. If handling quarantine via a separate store, acknowledging the bad message must also follow that path's durability contract.
7. The existing-operation branch must never re-credit points even if points were later clawed back via a compensating operation.

Returning an existing operation ID serves internal consumer handling. If a public API exposes lookup of results, that API must still enforce current authorization by tenant and object; knowing an idempotency key does not grant permission to view order or member details.

## 9. Commit boundaries, acks, and failure windows

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant DB as Database

    B->>C: Deliver message
    C->>DB: Claim inbox in transaction
    C->>DB: Verify authorization and state
    C->>DB: Write operation, balance, audit, outbox, inbox completed
    DB-->>C: Commit succeeded
    C->>B: Ack
```

Each failure window must be handled differently:

| Failure point | What can happen | Handling |
| --- | --- | --- |
| Before opening transaction | No business changes occurred. | Retry or reject based on error type. |
| After claim, before commit | Inbox and changes are uncommitted. | Roll back entirely; message may be retried. |
| Commit succeeded, before ack | Effect already exists; broker may redeliver. | Recognize existing inbox/operation and ack without adding more. |
| Connection lost awaiting commit | Consumer does not know if commit succeeded. | Query by stable key or retry with the same key to resolve outcome. |
| Ack before commit then process crashes | Message may not be redelivered even though no effect occurred. | Avoid this order in the chosen design. |

Two symmetric design bugs:

```text
Commit "processed" first -> fail before crediting points
=> Legitimate entitlement can be lost.

Commit crediting points first -> fail before saving "processed"
=> Points can be credited again when the message arrives again.
```

Persisting inbox and effect in the same short transaction eliminates the gap between those two local commits. It does not automatically pull the broker or external services into the same transaction.

## 10. Outbox and effects in other systems

An outbox writes local effects and event-emission intent in the same transaction. The publisher can still send multiple times, so the receiving side still needs duplicate-effect protection.

For example, after awarding points, the system emits `RewardGranted` to the notification service. Every publisher retry must keep the event identifier immutable. Arbitrarily changing the message ID makes it harder for the receiver to recognize the same event, though the receiver should still maintain an appropriate business key.

If the action is a refund or payout at an external provider, a local inbox is insufficient:

```text
Consumer calls provider -> provider executes
                        -> connection drops
Consumer failed to save outcome -> calling again may create a second effect
```

A sound design typically requires:

- Pre-persisting the operation with a stable identifier and ready-to-dispatch state.
- Keeping the idempotency key identical across retries at the provider if it supports an appropriate mechanism.
- Tracking unknown outcomes, querying, or reconciling instead of assuming failure.
- Separating "locally accepted command" from "external effect completed."

If the receiving side provides no reliable deduplication or lookup mechanism, you cannot guarantee exactly-once external effects solely via Redis, an inbox, or a local SQL lock.

Never record `COMPLETED` meaning "refunded" simply because an outbox row was saved. State contracts must clearly express which step actually completed.

## 11. Deduplication approaches prone to security bugs

### 11.1. Relying solely on caches or TTL-based locks

A `SET NX` in Redis can aid coordination, but if balances live in SQL, the two stores do not commit atomically. Failure windows remain between holding the lock, updating data, and writing outcomes.

TTL expiration can allow re-execution. Too long a TTL can lock out a dead task with no recovery path. Never use the lifetime of a temporary lock as the sole proof of whether an effect occurred.

Caches can optimize lookups; real guardrails must still rely on committed results and invariants at the point of effect creation. Probabilistic filters such as Bloom filters have false positives, so a "possibly seen" result must never directly drop a valid message.

### 11.2. Trusting only redelivery flags or message IDs

A redelivery flag describes part of transport history. A producer can publish a new message for the same order, so the consumer must enforce business unique constraints even for new messages.

Likewise, never treat every unique violation as a benign duplicate. Different-key conflicts or same-key-different-content violations must be classified, not swallowed with `catch (Exception) { ack(); }`.

### 11.3. Hashing the entire payload as the business identifier

Two valid actions with identical payloads could be erroneously merged. Two payloads with the same meaning but different timestamps or field ordering could be treated as different. Hashing is a contract-based content comparison tool, not a replacement for defining business identity.

### 11.4. Using upsert to overwrite existing outcomes

If the same key arrives with different points or a different recipient, never update the old operation with the later payload. Keep old data intact, block the new effect, and record the conflict per investigation policy.

### 11.5. Assigning namespaces from unverified data

A sender could declare another party's tenant or producer to hijack keys, cause denial of service, or leak old results. Source, schema, tenant, and action scope must be verified before untrusted input becomes an authoritative deduplication record.

Deduplication does not by itself prove authorization. New messages must still pass authorization and state checks; duplicate messages must never be used as a way to access someone else's results.

## 12. Retention, replay, and version changes

### 12.1. Purging the inbox does not grant permission to re-create effects

Inbox retention must account for retries, queue dwell times, DLQs, backups, and manual replays. Never pick a short TTL based solely on normal broker latency.

In the loyalty-points example, even after `MSG-82`'s inbox record expires, the unique constraint on the operation must still prevent re-awarding the same order. If operation records themselves can be purged, design minimal persistent markers or corresponding authorized replay restrictions so old effects are never reopened.

Do not set one blanket retention period for every workflow. Account history, privacy rules, and retention policies must be designed together with the deduplication model, not by arbitrarily keeping every payload forever.

### 12.2. Controlled replay

Replay tools must:

- Preserve linkage to the original message and business effect.
- Enforce proper permissions, reason, scope, and operator audit trails.
- Pass through the same business validation and deduplication gates.
- Distinguish retrying the same effect from creating a new business adjustment.

To grant additional points or claw back points, create an authorized adjustment operation with its own ID referencing the original operation. Never delete inbox rows or alter `orderId`/keys to force the consumer to credit again.

### 12.3. Deduplication does not replace ordering

Messages can arrive out of order. For example, a refund notification arrives before a payment notification. Two distinct messages are not duplicates, yet that ordering can still produce wrong balances if handlers do not verify state machines and causality.

Define current state checks, version milestones, or appropriate reconciliation workflows. Never automatically drop every event with a lower version simply because a higher version was seen if those events carry independent effects that still need processing.

When deploying a new consumer, keep namespaces and effect keys stable if business meaning has not changed. If building a new projection that must replay all history, use a separate scope for that projection; never let projection rebuilds accidentally re-trigger point awards or payouts.

## 13. Monitoring, auditing, and abuse response

Audit trails should link:

- Tenant, authenticated producer, consumer, and message ID.
- Event type, fingerprint, and business object identifiers.
- Operation, initial outcome, or reference to existing operation.
- Attempts, retry decisions, quarantines, and standardized reason codes.
- Replay requester, timestamp, and replay scope.

Outcomes should clearly distinguish `APPLIED`, `MESSAGE_DUPLICATE`, `BUSINESS_DUPLICATE`, `IDENTITY_CONTENT_CONFLICT`, `RETRYABLE_FAILURE`, and `TERMINAL_REJECTION`. Never log a generic `success` label for all cases and use it to count awarded points.

Useful metrics include redelivery rate, duplicates by business key, same-ID-different-content conflicts, claim wait times, deadlock/serialization retries, and backlog age. Rising duplicate rates may indicate network faults or abuse; correlate against source and action type.

Floods of duplicate messages can still exhaust resources even when they do not award extra points. Enforce size limits, rate limits, per-source/tenant quotas, and retries with appropriate backoff. Do not treat every individual duplicate as a critical incident causing alert storms.

Do not log tokens, signing secrets, or full sensitive payloads. For conflicts, store minimal evidence and references to appropriately access-controlled storage.

## 14. Testing attack and failure scenarios

Tests must inspect persisted data and outbound effects, not just HTTP status codes, acks, or function call counts.

| Scenario | How to construct in test environment | Result to verify |
| --- | --- | --- |
| Redelivery of same message | Process `MSG-82` twice. | One operation and one point credit; second pass returns existing result. |
| New ID, same business action | Send `MSG-82` and `MSG-93` for the same order/program. | Inbox may have two rows, yet only one `ORDER_EARN` benefit. |
| Same ID, different content | Change tenant, order, or immutable fields while keeping ID. | Conflict detected within proper ID scope; old result not overwritten. |
| Two valid orders with identical points | Two independent orders each earn 100 points. | Both legitimate benefits granted; not merged by points or payload. |
| Spoofed producer or tenant | Self-declare another source or tenant namespace. | Cannot hijack keys or access out-of-scope results. |
| Altered recipient/points | Inject or modify `memberId`, `points` from unauthoritative side. | Consumer uses canonical data and rejects invalid modifications. |
| Two consumers on same message | Synchronize two instances at claim step. | One transaction creates effect; the other handles contention safely. |
| Two different-ID messages concurrently | Concurrently process one order via two new messages. | Business lock/unique constraint prevents double credit. |
| Error after claim before commit | Halt processing before commit. | No false completed inbox remains; balance and operation roll back. |
| Failure writing audit/outbox | Inject error on mandatory write path. | Local effect does not commit in isolation. |
| Commit succeeds before ack | Kill consumer after commit, then redeliver. | No extra points added and no new benefit event created. |
| Lost commit response | Inject connection drop when commit outcome is uncertain. | Retry/lookup with same key resolves outcome; do not swap keys to redo. |
| Inbox retention expired | Purge inbox, then replay old message. | Operation guardrail still enforces allowed benefit count per policy. |
| Deduplication inbox/DB unavailable | Make source-of-truth store unavailable. | Does not skip checks to award points; retries per policy. |
| Cache TTL expired or restart | Flush cache while SQL data remains intact. | Correctness does not depend on cache presence. |
| Replay after clawback | Reverse points via compensating operation, then replay original message. | Does not re-grant old benefit merely because balance decreased. |
| New consumer deployment | Upgrade software version, then replay history. | Business namespace/key does not accidentally reopen awarding. |
| Out-of-order events | Deliver refund and payment events in abnormal order. | State machine/reconciliation preserves correct final entitlement. |
| Unknown external outcome | Inject timeout after receiver may have executed. | Keep operation stable; reconcile/retry per contract; no arbitrary new effect. |

For contention, use barriers or synchronization primitives to reproduce read/write windows. Two sequential calls do not prove correctness when multiple instances run concurrently.

For successful point credits, verify operation count by business key, balance delta, inbox state, logical event count in outbox, and audit records. Delivery count for an event may exceed one, but must never become multiple entitlements.

## 15. Practice exercise

Order `ORDER-771` was awarded 100 points under operation `OP-61`. The consumer committed and then lost connection before acking. Afterward:

1. The broker redelivers `MSG-82`.
2. An operator publishes `MSG-93` for the same order.
3. Another process resends the same intent with a new transport timestamp.
4. Old inbox records are purged after the published retention window.

Identify which mechanism preserves the correct point total in each case and why payload hashing alone or message ID storage alone is insufficient.

Solution guidance:

- Same message while inbox remains: use inbox key and fingerprint to return the existing operation.
- Different message ID: the unique constraint on tenant, program, order, and benefit type still blocks a new effect.
- Changed transport metadata creates no new benefit; business identifiers and canonical snapshot remain unchanged.
- After inbox purge, business markers/keys at the effect-creation store must still protect the old order per designed policy.
- Hashing aids content comparison, and message ID identifies a single message. Neither replaces defining how many times an entitlement is allowed to occur.

Duplicate messages become a logic vulnerability when the system treats every delivery as permission to create a new effect. When stable business identifiers are backed by transactions, unique constraints, and authorization/state checks, systems can retry and replay while preserving critical invariants.
