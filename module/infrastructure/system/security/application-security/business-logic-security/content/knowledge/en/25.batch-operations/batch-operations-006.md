# Batch duplicate handling

## 1. An element appearing twice must not grant two execution authorities

An API accepts a batch of file approvals. The caller puts the same file on two lines, the backend processes each line, and records two votes. If quorum only counts `APPROVE` rows, one person can be counted as two independent approvers.

In a refund batch, a similar bug can create two operations for the same intent. Resending the entire batch after a timeout or placing an old item into a new batch can also duplicate effects.

**Batch duplicate handling** is identifying and handling duplicate occurrences according to the exact semantics of the contract, so a single intent does not produce more effects than the business permits.

Not every element with the same target is a duplicate. Two legitimate transactions can share recipient and amount; multiple lines for the same product can express quantity; one object can receive different actions across a workflow.

Therefore, the first question is not "which Set should I use to deduplicate?", but rather:

```text
What makes two items represent the same intent,
and what causes the business to forbid executing it again?
```

In business logic security, correctness of permissions, state, quorum, quotas, ledgers, and external side effects must all hold simultaneously, even when batches are resubmitted or processed concurrently.

## 2. Distinguish duplicate types and identifiers

### 2.1. Different situations

| Duplicate type | Example | Mechanism to consider |
|---|---|---|
| Duplicate occurrence within a batch | Two rows with the same item key and same command | Request-level contract to identify/coalesce or reject |
| Whole-batch retry | Lost response and resent same manifest | Batch-level idempotency |
| Item retry via another batch | Re-split batch or sent only items without results | Position/batch-independent item-level idempotency |
| Business-meaning duplicate | Different keys but same approver in same round | Domain uniqueness and invariants |
| Duplicate message delivery | Worker receives the same message again | Consumer/operation deduplication |
| Resending external effect | No response received from payment gateway | Stable operation, receiver-side idempotency, and reconciliation |

One layer does not automatically solve all other layers. Deduplicating rows in memory does not protect two requests arriving at two different instances.

### 2.2. Separate correlation IDs from intent keys

A contract may use:

- `clientItemId`: identifies an occurrence to pair responses with input lines; unique within one batch.
- `itemKey`: identifies the same item intent on retries, including across new batches within the defined scope.
- `batchKey`: identifies the same batch request/manifest.
- `itemOperationId`: server identifier for an accepted operation.
- Business key: identifies a uniqueness condition the domain must uphold, independent of the client changing keys.

Do not use array index as a durable item identity. After splitting/merging batches, positions can change even though the intent remains the same.

### 2.3. Choose explicit namespaces

Example item-key scope for this lesson:

```text
tenant + actor principal + action + itemKey
```

Target and command contents participate in the fingerprint. If the same key points to a different file, that is a payload conflict, not a new operation permitted to be created.

A business key for an approval vote can be:

```text
tenant + approvalRoundId + reviewerIdentityId
```

In a model where one person may record only one effective decision in that round, this key protects even if the client changes item keys or uses a different account belonging to the same person identity. Multi-step models or models allowing decision revisions must design accordingly rather than copying constraints mechanically.

## 3. Choose duplicate-handling policy by business semantics

| Policy | Behavior | When it may fit |
|---|---|---|
| Reject | Duplicate causes request or item to receive a clear error | Batch requires unambiguous input; operation has no repeat semantics |
| Coalesce same intent | One canonical item executes; occurrences reference the same outcome | Same item key and same normalized content |
| Aggregate quantities | Combine quantities per rule, then check total limits | Order lines for the same product if the contract permits |
| Keep commands separate | Each item is a valid independent intent | Multiple transactions or distinct actions with separate bases |

### 3.1. Do not use first-wins or last-wins for conflicting content

Same item key where one row approves file A and another approves B must never silently pick one row. The same applies when basis, version, or meaningful notes differ.

If choosing arbitrarily by order, a proxy, parser, worker, or reordering can alter the outcome. Rejecting conflicts prior to execution is a clearer contract.

### 3.2. Do not deduplicate solely by entity ID

The same account can receive two legitimate transfers for two invoices. The same payment can have multiple partial refunds if policy permits and total stays within capacity.

Conversely, two items with different target IDs might point to the same obligation through aliases or linked sources. The domain must verify authoritative relationships, not just raw ID strings.

Matching fingerprints also do not prove the same intent if the business allows repeating identical values. Item identity or distinguishing business basis is required.

### 3.3. Do not aggregate monetary commands like quantities

Combining two purchase lines for the same SKU into a total quantity may be valid, while still preserving units, tiered pricing, and per-product limits.

Two refund requests must not be arbitrarily summed, dropped, or treated as a retry just because they reference the same payment. You must know whether they are the same intent or two distinct intents and check capacity for the total accepted impact.

## 4. Meaningful normalization and fingerprinting

### 4.1. Normalize before comparing commands, per contract

Questions to settle include:

- Are IDs case-sensitive or not?
- Are absent fields and default values equivalent?
- Do null, empty strings, and whitespace in notes mean the same thing?
- How are amounts, currencies, scales, and units represented?
- Does array order carry business meaning?

Do not blindly lowercase opaque IDs or sort every array if doing so changes meaning. Never use display data like a person's name to identify a reviewer.

### 4.2. Fingerprints cover only stable intent

An item fingerprint should include target, action, and meaningful inputs per contract. Do not include the current processing timestamp or a role snapshot that changes on every retry and causes the same command to look like different content.

Credentials may rotate between calls; authorization must still check current state, but raw tokens should not be stored in fingerprints/logs as business data.

Fingerprints are computed by the server from parsed/normalized data. A client-declared hash does not replace inspecting the actual content.

### 4.3. Batch manifest and item fingerprint are two contracts

This lesson's pattern treats input order and `clientItemId` as part of the batch manifest. Changing the order or item set under the same batch key is treated as changing content.

The item fingerprint excludes array index and batch key. Thus, the same item key/content can still be recognized when resubmitted in a new batch.

A project may choose an order-independent manifest, but must define stable response pairing. Never let two layers adopt conflicting interpretations.

## 5. Example approval batch contract

### 5.1. Input with occurrence IDs and separate intent keys

```http
POST /tenants/{tenantId}/expense-requests/batch-approval-decisions
Content-Type: application/json
Idempotency-Key: batch-request-key

{
  "items": [
    {
      "clientItemId": "line-1",
      "itemKey": "approval-001",
      "expenseId": "expense-17",
      "approvalRoundId": "round-4",
      "basisPackageId": "basis-7",
      "expectedVersion": 12
    },
    {
      "clientItemId": "line-2",
      "itemKey": "approval-001",
      "expenseId": "expense-17",
      "approvalRoundId": "round-4",
      "basisPackageId": "basis-7",
      "expectedVersion": 12
    },
    {
      "clientItemId": "line-3",
      "itemKey": "approval-002",
      "expenseId": "expense-18",
      "approvalRoundId": "round-5",
      "basisPackageId": "basis-8",
      "expectedVersion": 9
    }
  ]
}
```

The example chooses these rules:

1. Repeated `clientItemId` is a batch structure error.
2. Same item key and same normalized content coalesce into one canonical item.
3. Same item key with different content is a conflict detected before execution.
4. Different item keys still undergo uniqueness and business policy checks.
5. Tenant and actor come from verified context and cannot be altered per item.

This is an illustrative contract choice, not mandatory behavior for every batch API.

### 5.2. Response preserves per-occurrence information

Under a partial model, an outcome might be:

```json
{
  "batchOperationId": "batch-op-91",
  "inputItemCount": 3,
  "canonicalItemCount": 2,
  "results": [
    {
      "clientItemId": "line-1",
      "outcome": "APPLIED",
      "decisionId": "decision-81"
    },
    {
      "clientItemId": "line-2",
      "outcome": "COALESCED",
      "canonicalItemId": "line-1",
      "decisionId": "decision-81"
    },
    {
      "clientItemId": "line-3",
      "outcome": "REJECTED",
      "code": "RESOURCE_NOT_AVAILABLE"
    }
  ]
}
```

The first two lines produce only one decision. Never use the count of `success` rows to increment quorum or count created effects.

If returning a prior receipt on a whole-batch replay, the `APPLIED` status in the receipt describes the original execution, not that each response receipt creates a new effect. Replay metadata may be added per contract; never sum responses to count business operations.

### 5.3. Outcomes that must be distinguished

Distinguish applied, replayed result, coalesced same intent, processing, key conflict, already decided by business key, and rejected by authorization/domain.

Do not report every case as `SUCCESS` and force the client to guess which items created effects. Do not return decisions or sensitive notes solely to explain duplicates outside the caller's viewing scope.

## 6. Java illustration: detecting duplicates within a single request

The following illustrates the preprocessing step. Types such as `NormalizedApproval` and `CanonicalItem` are application contracts, not built-in library classes.

```java
CanonicalBatch canonicalize(
        ActorContext actor,
        List<ApprovalItemInput> items) {

    batchRules.requireAllowedInputSize(items);
    Set<String> occurrenceIds = new HashSet<>();
    Map<ItemKey, CanonicalItem> canonical = new LinkedHashMap<>();

    for (ApprovalItemInput input : items) {
        batchRules.validateItemShape(input);

        if (!occurrenceIds.add(input.clientItemId())) {
            throw new BatchInputException("DUPLICATE_CLIENT_ITEM_ID");
        }

        ItemKey key = new ItemKey(
                actor.tenantId(), actor.principalId(),
                "RECORD_EXPENSE_APPROVAL", input.itemKey());

        NormalizedApproval command = normalizer.normalizeApproval(input);
        CanonicalItem previous = canonical.get(key);

        if (previous == null) {
            canonical.put(key, CanonicalItem.first(
                    key, command, input.clientItemId()));
        } else if (!previous.command().equals(command)) {
            throw new BatchInputException("ITEM_KEY_PAYLOAD_CONFLICT");
        } else {
            canonical.put(key, previous.withOccurrence(input.clientItemId()));
        }
    }

    return CanonicalBatch.freeze(canonical.values());
}
```

Conditions to understand:

- Size is checked across all occurrences rather than waiting until coalescing reduces items before limiting resources.
- `normalizeApproval` excludes `clientItemId` and position from business intent, while retaining target, basis/round, version, and meaningful fields.
- `equals` on the normalized command must reflect the contract, not compare object identity or omit privileged fields.
- Tenant/actor context is never self-declared per item.
- This step neither executes approvals nor loads/discloses out-of-scope files.
- Items are processed only after structural pre-checks complete under the chosen model.

An in-memory map only prevents duplicates within this invocation. It does not prove deduplication across requests, processes, or restarts.

## 7. Durable deduplication using ledgers and invariants

### 7.1. Separate three barriers

| Barrier | What it protects | What it does not protect by itself |
|---|---|---|
| In-request canonicalization | Duplicates/conflicts within the manifest | Two concurrent batches or retry after crash |
| Item idempotency ledger | Same key and intent across multiple calls | Client changing keys to do what domain forbids |
| Business constraint/ledger | Valid execution count of the obligation | Current permissions or ability to view results |

Example constraints under this lesson's model:

```sql
UNIQUE (tenant_id, actor_principal_id, action_name, item_key)

UNIQUE (tenant_id, approval_round_id, reviewer_identity_id)
```

The first constraint pairs with the stored fingerprint; an existing key with a different payload must not be overwritten. The second constraint stops the same reviewer from counting multiple times in the round per chosen policy.

Two accounts may have separate item ledgers, yet sharing a reviewer identity must still be bounded by the business rule. Conversely, identical item key strings in two tenants must never cross-return each other's outcomes.

### 7.2. Local transaction unit for a canonical item

For short processing inside one database, a flow might be:

```text
begin transaction
→ identify/record item key claim with uniqueness
→ if outcome exists: check read permission and return replay per contract
→ if key has different fingerprint: conflict, do not execute
→ load/lock file in the right tenant
→ check permissions, maker–checker, basis, round, state, version
→ record decision and conditionally update progress
→ write item outcome, success audit, and mandatory outbox
→ commit
```

In this model, claim, DB effects, and outcome must be atomic. Never commit a `SUCCEEDED` ledger entry before the actual decision commits, or commit the decision and drop retry recognition.

When encountering a business duplicate via a different key, the contract may return `ALREADY_RECORDED` after checking permission to receive the outcome, or return a conflict. Never record an extra vote, pretend a new note edited the old decision, or inflate quorum.

### 7.3. Plain SELECT then INSERT does not protect against races

Two transactions can both observe no ledger/decision entry and then both write. Uniqueness constraints, locks, or appropriate atomic mechanisms are needed, handling contention outcomes as part of the contract.

In-memory cache locks on one instance do not protect other instances. Locking by item key also fails to protect two different keys acting on the same file or reviewer identity.

### 7.4. Lock ordering and deadlocks

Multi-object batches can cross-lock each other. Standardize lock acquisition ordering across the relevant business resources and keep transactions tight per design.

Retrying after a deadlock must never skip authorization/guards or silently accept a new basis. It remains the same intent requiring full re-evaluation after rollback, never an excuse to spawn extra effects under a new key.

## 8. Atomic batches and partial batches

### 8.1. All or nothing

If the contract requires atomicity, mutating canonical items must reside within a scope able to commit/roll back per that guarantee. Never use separate per-item transactions and report at the end as if the whole batch rolled back.

A `SUCCEEDED` item outcome must not persist as an independent fact if the outer transaction rolled back everything. Outbox writes share the boundary; never emit external effects while still promising everything can roll back.

If a batch spans multiple databases or external systems, model the real workflow/compensation. A single HTTP request does not create a globally atomic transaction.

### 8.2. Partial processing

Each canonical item has its own appropriate outcome and transaction. Coalesced occurrences reference the same outcome and never re-run because they appear at different positions.

When a client resends unresolved parts, keep the item key/content if it is the same intent. A new batch may have a new batch key, but must not turn an item into a new command simply because the manifest changed.

If editing content after a conflict, treat it as a new intent per contract. Never overwrite the payload bound to an old item key.

### 8.3. One batch can overlap another batch

Batch A contains E1, E2; batch B contains E2, E3. Batch-level idempotency alone will not protect E2 if the two batches have different keys.

Item ledgers and business invariants must ensure E2 is processed the exact permitted number of times. Outcomes for E1/E3 still follow the chosen atomic/partial mode rather than being inferred from a shared flag.

### 8.4. Calculate quotas by the exact quantity

Request size limits usually count all inputs to prevent overload. Monetary, benefit, or decision-count limits must rely on logical effects accepted per rule.

Never use the count of successful response rows to count approvers. Never mistakenly exclude distinct valid transactions from an aggregate limit simply because they share the same target or amount.

## 9. Async, crashes, and external effects

### 9.1. IN_PROGRESS does not mean safe to re-run immediately

For long jobs, a claim may be committed before the worker executes. This requires appropriate processing state, leases, or versions—such as in progress, succeeded, definitively failed, or indeterminate outcome.

This differs from the short local transaction model in section 7. A claim existing while a worker stopped running does not prove no effect occurred.

### 9.2. Expired leases do not erase the old worker's effects

A worker may send a command and then stall. A new worker acquires the lease while the old worker can still continue running.

Fencing/versioning prevents stale writes wherever it is verified. It does not automatically stop two network calls if the receiver does not check fencing or lacks deduplication mechanisms.

Keep a stable operation/attempt ID for the same execution emission per contract. Never mint a new attempt simply because the old lease expired while the external outcome remains unclear.

### 9.3. Outbox and consumers need business-meaning deduplication

Outbox ensures post-commit intent is not lost, yet messages can be redelivered. Consumers remembering only `messageId` may be insufficient if two different message IDs carry the same obligation.

Match tenant, aggregate, operation, and business keys as needed. Never let two "vote recorded" events pointing to the same decision count as two independent votes.

### 9.4. External timeouts are indeterminate states

If the refund gateway processed a request and the response was lost, creating a new item key or operation can refund twice. Look up/reconcile the same operation or resend with a deduplication identifier supported by the receiver.

Never default network exceptions to `FAILED_FINAL`. Permit a new attempt only with sufficient evidence per integration and domain contracts.

### 9.5. Cache/ledger expiration does not mean never executed

Idempotency key retention must match retry lifecycles and resubmission risks. Once receipts are purged, business ledgers/constraints may still need to retain traces to block duplicate effects.

Never purge all records and claim an old key is definitely a new intent. APIs must document guarantee boundaries when deduplication data expires.

## 10. Authorization, result data, and observability

### 10.1. Duplicates do not waive authorization checks

Canonical items require authorization on the exact object. Coalescing genuinely identical commands in the same context does not allow checking only the first item and letting the batch pass.

When returning a replay or `ALREADY_RECORDED`, verify current permission to receive the outcome. An item key, batch ID, or decision ID is not a credential.

If account/ownership changes, do not automatically share all receipts across contexts just because they are linked to the same person. The access control model governs that.

### 10.2. Do not leak objects via duplicate messages

Replies such as "file in tenant B was already approved by person C" can leak data. For out-of-scope items, use errors aligned with disclosure policy without returning private baselines.

A batch status endpoint also requires authorization. Do not treat an unguessable batch ID as sufficient to download all item outcomes or notes.

### 10.3. Count each layer accurately in metrics/audit

Distinguish:

```text
input occurrence count
canonical item count
replay/coalesced/conflict count
distinct business decision or operation count
message delivery or network call count
```

These numbers do not substitute for one another. To audit an item, link batch occurrence, canonical operation, business decision, and related transmissions.

Log effective actor, tenant, action, necessary fingerprint/reference, and outcome. Never log tokens, credentials, or full sensitive payloads just for duplicate analysis.

### 10.4. Resource limits before and after dedup

Limit body size, item count, key length, nested structures, and lookup cost. A million identical rows can still cause overload even if only one canonical item remains in the end.

If using fingerprints/hashes, use stable representations and mechanisms reliable enough for the purpose. Never treat caller-supplied data as proof of prior checks or limit overrides.

## 11. Testing batch duplicate handling

| Scenario | Expectation |
|---|---|
| Repeated `clientItemId` in manifest | Error per contract before execution |
| Same item key, same payload, different positions | One canonical execution; outcomes clearly linked to occurrences |
| Same key, different target/basis/version/meaningful content | Conflict, no implicit first-wins/last-wins |
| Different keys, same restricted reviewer/round | No extra independent person/vote beyond policy |
| Two valid transactions with same amount/recipient for different obligations | Not erroneously dropped just because value fingerprints match |
| Same product split across multiple lines | Aggregated or kept per contract without exceeding aggregate limit |
| Retry whole batch after commit and lost response | No extra effect; receipt reflects historical execution |
| Retry subset in new batch with old item key | Item outcome recognized within defined scope |
| Two batches with different keys overlapping on same item/intent | Item ledger/business invariant protects beyond batch scope |
| Two instances concurrently handling an unseen key | Constraint/atomic protocol prevents duplicate execution beyond contract |
| Atomic batch fails on last item | No early success ledger, decision, or outbox commits against promise |
| Partial batch with failing item | Succeeded items do not re-run when retrying the rest |
| Worker crash after external effect before saving outcome | No new attempt created while old outcome remains unresolved |
| Duplicate messages or different message IDs with same obligation | Business decision/operation is not duplicated |
| Identical item key across different tenants/principals | Never cross-return receipts or block each other outside contract |
| Replay after losing view permission | Never leaks old outcomes beyond current permission |
| Idempotency receipt past retention | Behavior matches published boundaries without forgetting required invariants |
| Valid batch with no duplicates or distinct valid intents | Processed normally, not over-blocked |

### 11.1. Verify data and effects

Count decisions by effective identity/principal, not merely by `APPLIED` result count. For quorum, verify duplicates cannot turn one person into multiple people.

For money, inspect logical operations, ledgers, and side-effect gateways. Multiple deduplicated transmissions of the same operation do not constitute multiple payouts; two distinct operations for the same forbidden obligation are what must be caught.

### 11.2. Test canonicalization against the contract

Test null/missing fields, monetary scale, whitespace, case-sensitive IDs, and manifest ordering. Expectations must follow domain definitions rather than assuming visually similar representations are equivalent.

Changing correlation-only fields must not alter the intent fingerprint if the contract excludes them. Changing target or basis must be caught if reusing the same item key.

### 11.3. Controlled races and fault injection

Use two separate transactions/connections, synchronization barriers, and bounded timeouts to reproduce concurrent "read absent, then both write." Mocking a local map does not prove real uniqueness or rollback.

Inject faults before commit, after commit before response, after message emission, and after external execution before the worker records the result. Verify the exact operation can resume without adding unauthorized effects.

## 12. Duplicate-handling contract checklist

Before implementing a batch command, answer:

1. Does "duplicate" mean same occurrence, intent key, or business obligation?
2. Are correlation IDs, batch keys, item keys, and business keys cleanly separated?
3. Does canonicalization/fingerprinting preserve full semantics and avoid falsely merging valid transactions?
4. Is same-key different-payload explicitly rejected rather than implicitly picking one row?
5. Are item retries across new batches still recognized?
6. Which constraints/transactions protect two instances and two different keys acting on the same obligation?
7. Does atomic/partial mode align with ledger, outbox, and responses?
8. Can crashes, expired leases, and external timeouts cause premature new attempts?
9. Do replays/result queries check current permissions and prevent data leakage?
10. Do metrics and tests count distinct business effects rather than row counts or transmission counts?

Proper duplicate handling means upholding the exact number of executions the business allows across all occurrences and retries. Removing duplicate elements from an array is just a small step; authorization, preconditions, transactions, and effect identifiers must keep defending the same invariant across all downstream layers.
