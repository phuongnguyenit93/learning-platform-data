# Money movement audit: tracing and verifying every money movement

## 1. What must a money audit be able to answer?

A screen displaying "refund succeeded" does not prove the money was refunded properly. The backend may have recorded the status before calling the payment gateway, processed a webhook twice, omitted fees, or accepted a client-tampered amount. With only a `refund success` log line, operations teams struggle to determine what actually happened.

*Money movement audit* is the ability to reconstruct and verify a money movement from the initial request to an evidenced outcome: who initiated it, who was authorized to approve it, where funds came from, where they went, which rules computed them, how many times it was recorded, and how it reconciles with external systems.

In business logic security, auditing serves both to detect abuse and to prove invariants hold. It helps uncover cases such as price tampering, changing recipients after approval, self-approving payouts, over-refunding collected amounts, or replaying a request to receive funds multiple times.

A sound design should answer the following questions without guessing from scattered logs:

- Who requested, who approved, and which component executed?
- Which objects fell within the caller's tenant scope and permissions?
- From which sources were amount, currency, fees, and recipient determined?
- Has it taken financial effect or was it only accepted for processing?
- Which request, approval, and external reference does each entry link to?
- How are retries, duplicate webhooks, and refunds identified?
- If discrepancies occur, what evidence supports detection and adjustment while preserving history?

Auditing does not replace access control, balance checks, state machines, or idempotency. A fully logged unauthorized transaction is still an unauthorized transaction.

## 2. Distinguishing the ledger, audit trail, and operational logs

Three types of data are often lumped together, yet serve distinct purposes:

| Data type | Primary question | Typical contents |
|---|---|---|
| Financial ledger | How did funds or financial obligations increase or decrease? | Entry groups, accounts, amounts, currencies, business references |
| Business audit trail | Who did what, under what authority, and which changes were accepted or denied? | Initiator, approver, policy, before/after state, reason |
| Operational logs | Why is the system slow or failing? | Timeouts, retries, connection errors, correlation IDs, processing duration |

The ledger is the basis for posted balances under the chosen financial model. The audit trail explains the actions and authority behind posting. Operational logs aid diagnostics. A current `balance` field or a stream of HTTP logs cannot replace the first two.

Not every audit event has a ledger entry. A request denied for lacking permission must be identified as denied, not as a transfer. Conversely, every financial effect needs links to corresponding business and audit records.

In distributed systems, internal posting alone does not prove a bank has settled funds. Define clearly which layer confirms which event and reconcile against external evidence.

## 3. Defining invariants for money movements

Suppose a service supports intra-tenant wallet transfers, fee collection, and refunds. Important invariants include:

| Invariant | What must be protected |
|---|---|
| Scope and authority | Caller has permission on the funding source and action; involved objects fall within valid scope |
| Accurate monetary data | Positive, bounded amounts with correct units and currencies; no floating-point error |
| Approved contents immutable | Recipient, amount, and fees at execution match the authorized version |
| No spending beyond available | Checking and reserving or debiting cannot be raced past balance |
| No duplicate financial effect | One business movement has corresponding entries only per defined rules |
| Balanced posting | Total Debit equals total Credit within each entry group, per currency per ledger model |
| No lost evidence on posting | Entries, business updates, and mandatory audit records persist consistently |
| Bounded refunds | Refunded and reservable refund amounts stay within original transaction policy |
| Adjustments preserve history | Errors are fixed via adjusting or reversing entries linking back to the original |

These invariants need different enforcement mechanisms. `UNIQUE` can prevent posting one entry type twice; it does not prove the caller had authority. A balanced ledger does not prove the recipient was right either: an erroneous transfer can balance perfectly.

### 3.1. Determining amounts from authoritative sources

The client can send product choices, quantities, or desired refund amounts, yet must never decide final price, fees, spending authority, or total refundable amount. The backend must compute or verify those values from trusted business data.

For a fee-bearing transfer example:

```text
Amount received by recipient:              250,000 VND
Fee paid by sender:                          2,000 VND
Total reduction in sender wallet liability: 252,000 VND
```

Audit records should store the applied calculation result and fee rule version reference. Storing only a `policy_id` pointing to a mutable row is insufficient to reconstruct past calculations.

### 3.2. Currency units and rounding

Examples in this lesson use VND with whole units per system policy. If using integer minor units, store both currency and unit definition; never assume every currency has two decimal places.

In Java, use overflow-checked integers for minor units or `BigDecimal` with defined scale and rounding mode. Never use `double` for monetary arithmetic. For decimal inputs, construct values from exact strings; `new BigDecimal(double)` can carry pre-existing binary representation error.

When money crosses JSON, pick a representation contract that avoids precision loss in intermediaries. Integer strings with explicit schemas are one option, especially when values might exceed a receiver's safe integer range.

Calculation audits should capture business inputs, final outcome, currency, rounding mode, and policy version sufficient for reproduction. Never silently re-round an already approved amount under a new configuration.

## 4. Designing a money movement record

### 4.1. Identifiers must carry distinct meanings

One request may spawn multiple network attempts while creating only one financial effect. Therefore, separate identifiers:

| Identifier | Meaning |
|---|---|
| `movement_id` | One business money movement |
| `journal_id` | One posted group of ledger entries |
| `audit_event_id` | One specific audit event |
| `request_id` or `trace_id` | One request handling or execution trace for diagnostics |
| `idempotency_key` | Identifies retries of the same request per API contract |
| `provider_transaction_id` | Transaction within a specific provider and integration account |
| `original_movement_id` | Original movement for a refund or adjustment |

Never use a fresh per-retry `request_id` as the financial deduplication key. Never treat a webhook event ID as the sole ID of a monetary effect: providers can emit multiple events for the same transaction.

Unique keys need explicit scoping. For example, a provider's transaction ID may need `provider` and `provider_account_id` alongside it rather than assuming uniqueness across all integrations.

### 4.2. Groups of data to persist

A record can be split into linked tables or collections:

| Component | Core data |
|---|---|
| Movement | Tenant, action type, source/destination, amount, currency, original reference, state, and version |
| Authorization/approval | Initiator, approver, authorization check result, policy version, and approved contents |
| Journal and journal lines | Account, Debit/Credit side, amount, currency, movement link |
| Audit events | Action, outcome, actor, before/after state, timestamps, evidence references |
| Outbox/inbox | Outgoing events to emit or external messages received and processed |

Everything does not need to be stuffed into one giant JSON blob. Fields needing constraints, joins, and reconciliation should have stable structure. Extended metadata needs a schema version, size limits, and sensitive-data rules.

### 4.3. An illustrative audit event

The example below is a posting event for a fee-free internal wallet transfer. IDs are illustrative identifiers; the amount is represented as an integer string per the data contract.

```json
{
  "audit_event_id": "AE-0081",
  "schema_version": 1,
  "tenant_id": "TENANT-A",
  "movement_id": "MV-1007",
  "aggregate_version": 4,
  "event_type": "INTERNAL_TRANSFER_POSTED",
  "actor": {
    "type": "SERVICE",
    "id": "money-service"
  },
  "initiator_ref": "USER-17",
  "approval_ref": "APPROVAL-93",
  "source_account_ref": "WALLET-11",
  "destination_account_ref": "WALLET-22",
  "money": {
    "amount_minor": "250000",
    "currency": "VND",
    "minor_unit_scale": 0
  },
  "state_before": "EXECUTING",
  "state_after": "SUCCEEDED",
  "outcome": "SUCCESS",
  "journal_id": "JR-5401",
  "policy_version": "wallet-transfer-v3",
  "request_id": "REQ-734",
  "occurred_at": "2026-11-22T03:14:15.123Z",
  "recorded_at": "2026-11-22T03:14:15.130Z"
}
```

The executing `actor` is the service, while `initiator_ref` denotes the original requester. If an approval step exists, `approval_ref` must point to valid approval evidence, not a client-declared string.

This event proves internal posting per the system's definition. It must not be used to assert a bank received money, since this is not an outbound bank transaction.

### 4.4. Time does not replace business ordering

`occurred_at` describes when the event occurred per the defined source; `recorded_at` describes when the system recorded it. For delayed webhooks, the two timestamps can be far apart. Never trust client-supplied timestamps as reliable proof of approval time.

Store in UTC and convert time zones at the display layer. Also maintain a version or event sequence per movement. Clock skew, delayed messages, and concurrent processing make sorting solely by timestamp insufficient.

An auto-increment ID assigned prior to commit does not prove global commit order either. If state transition order per movement is needed, assign versions under the appropriate locking or concurrency control mechanism.

## 5. Linking audit to a balanced ledger

### 5.1. Example entries for internal wallets

Suppose customer wallet balances are modeled as platform liabilities owed to customers. When U1 transfers 250,000 VND to U2 without fees:

| Account | Debit | Credit | Description |
|---|---:|---:|---|
| Wallet liability U1 | 250,000 VND | 0 | Reduces obligation to U1 |
| Wallet liability U2 | 0 | 250,000 VND | Increases obligation to U2 |
| Total | 250,000 VND | 250,000 VND | Balanced entry group |

In this model, debiting a liability account reduces the obligation; crediting increases it. Never equate "Debit" with "wallet balance increases" across all account types. Balance calculation rules depend on account type and chosen accounting system.

If U1 also pays a 2,000 VND fee, one representation in the example model is:

| Account | Debit | Credit |
|---|---:|---:|
| Wallet liability U1 | 252,000 VND | 0 |
| Wallet liability U2 | 0 | 250,000 VND |
| Fee revenue | 0 | 2,000 VND |
| Total | 252,000 VND | 252,000 VND |

This is a technical illustration for an internal wallet model; it does not fully describe bank settlement accounting, taxes, or revenue recognition rules for every product. When implementing, use the chart of accounts defined for the real business.

### 5.2. Constraints must protect the whole entry group

Commonly needed constraints include:

- Each line's amount is positive and within allowed bounds; Debit/Credit side is valid.
- Each line belongs to a real account, in the right tenant and currency.
- An entry group is posted only once for a single business effect.
- Total Debit equals total Credit per currency within the posted group.
- Movement, journal, and audit event link within the right data scope.

`CHECK (amount_minor > 0)` protects a single row; it cannot validate multi-row sums in PostgreSQL via an ordinary `CHECK` expression. To enforce balance at the database level, use an appropriate mechanism such as restricted posting procedures that check at completion, or a transaction-aware constraint trigger.

Checking totals only in Java while letting other import paths write directly to the ledger creates an invariant bypass. All permitted write paths into financial tables must be controlled.

With multiple currencies, never offset 100 USD Debit against an amount of VND Credit and call it balanced. Currency conversion needs appropriate accounts, entry groups, and exchange-rate evidence; per-currency balance checks must never be skipped because arithmetic sums coincidentally match.

### 5.3. Current balance is controlled derived data

A balance table may be maintained for fast processing, yet must update consistently with journals and be reconcilable from posted entries. Never allow editing balances via admin endpoints without a corresponding movement or adjustment.

When holds exist, distinguish posted balance from available balance. One example model is:

```text
available_balance = posted_balance - active_reservations
```

This formula assumes reservations have not already been deducted from `posted_balance`. On completion, the system posts the spend entry and closes the reservation consistently. If holds are already posted to a separate ledger account, use the matching availability formula without subtracting again and double-deducting.

## 6. Recording funds and evidence in the same transaction

### 6.1. Internal wallet transfer flow

When data resides in a single transactional database, the flow can be structured as:

```text
BEGIN
  1. Verify tenant, actor, and permissions on funding source.
  2. Identify request by idempotency key via unique constraint.
  3. If existing, check payload and read permission, then return old result.
  4. Lock involved balance rows in a consistent order.
  5. Verify state, approved contents, and available amount.
  6. Create movement and balanced journal lines.
  7. Update balances or synchronous projections per design.
  8. Write audit event accurately describing the financial effect.
  9. Write outbox event if post-commit messaging is required.
COMMIT
```

These steps are a control model, not runnable SQL. Unique constraint conflict handling and lock ordering must suit the database, avoiding swallowing transaction errors and continuing to write.

If writing mandatory audit records fails, the financial transaction must roll back as well. Never do "transfer money first, try logging audit afterward" for mandatory evidence of the same financial effect.

Locking accounts in a stable order reduces deadlocks when two opposing transfers collide. Still handle deadlocks or concurrency errors with idempotent retries; never turn a transaction retry into a new movement.

### 6.2. Why is an outbox needed?

Writing a journal and then calling a message broker directly creates a gap: the database commits while event publishing fails, or the event is sent before the transaction rolls back.

An outbox writes outgoing messages in the same transaction as the journal and audit record. A worker reads the outbox and publishes after commit. If the worker crashes after sending but before marking sent, the message may be redelivered.

Therefore, an outbox typically produces at-least-once delivery; consumers must deduplicate by `event_id` or an appropriate effect key. Do not describe this design as guaranteeing "each message is delivered exactly once." The goal is losing no committed events and creating no extra financial effects on redelivery.

### 6.3. Failed requests still need accurately typed audits

If a transaction rolls back, an audit event inside that transaction rolls back too. To record rejected transfer attempts, use a separate post-rollback recording mechanism or record at the access control layer.

Events must express `DENIED` or `FAILED` with a normalized reason; never use an event name like `TRANSFER_POSTED` for an attempt with no entries. Operational logs must also never claim success before commit.

Atomicity cannot be achieved between a database and an independent audit system merely through two sequential writes. Design clear guarantee boundaries and recovery mechanisms; for success events, a local audit record plus outbox can forward to a dedicated archive.

## 7. State machines and evidence from payment gateways

### 7.1. Acceptance does not mean success

An outbound flow can use these states:

```text
REQUESTED -> AUTHORIZED -> EXECUTING -> SUCCEEDED
                                    -> FAILED
                                    -> UNKNOWN

UNKNOWN -> SUCCEEDED or FAILED once reliable evidence arrives
```

This is an illustrative state machine. A product may add approval, cancel, hold, or settlement steps. Each transition needs defined conditions and evidence sources.

- `AUTHORIZED`: permissions and business rules accepted per policy; does not prove funds moved.
- `EXECUTING`: command is in progress; no final outcome yet.
- `SUCCEEDED`: met success criteria defined for that movement type.
- `FAILED`: sufficiently reliable evidence that the operation did not produce a successful effect per criteria.
- `UNKNOWN`: insufficient conclusive evidence, common on timeouts or dropped connections.

Never use one ambiguous success state to mean internal posting, provider acceptance, and bank settlement simultaneously. Processing state and settlement state can be separated if the business needs to track both.

### 7.2. Timeout is an unknown outcome

When an outbound transfer API call times out, the provider may already have executed the transaction. Marking `FAILED`, releasing reserved funds, and sending a new command with a different ID can pay out twice.

Handling should combine:

1. One stable command identifier per movement for retries, matching the provider's idempotency contract.
2. An unknown state with polling, callbacks, or reconciliation to resolve it.
3. Fund reservation rules while the outcome can still succeed.
4. Per-network-attempt audits separate from the single financial effect.

Do not assume every provider supports idempotency indefinitely. Know the scope, TTL, and conditions for reusing keys. Never blindly retry a command that may have succeeded once the deduplication window expires.

An internal database transaction does not wrap an external API. Persist the intent to send first, execute recoverably, and record results with deduplication; never hold a balance-locking database transaction open across a long network call and treat it as distributed atomicity.

### 7.3. Webhooks must be verified and applied conditionally

Never take `movement_id`, amount, or status from an arbitrary HTTP request as proof. Verify sender origin using the provider's mechanism, integration account scope, and replay protections.

After verification:

- Persist the message in an inbox or durable intake store.
- Link the external transaction to the movement with matching tenant and integration account.
- Match amount, currency, and required references.
- Validate state transitions inside a transaction.
- Record financial effects at most once per defined business key, even across webhooks with differing IDs.

A late `PENDING` event must never downgrade an already-confirmed succeeded transaction back to processing. If reversal or chargeback events arrive, process them under their respective business types rather than treating every non-success update as an error overwriting history.

Audits should distinguish "webhook received," "webhook verified," and "effect applied." Receiving a message does not prove funds were posted.

## 8. Idempotency, approvals, and refunds

### 8.1. Deduplication must bind to request contents

An idempotency record should bind the key to tenant, operation type, and canonicalized business contents. Fields typically include funding source, recipient, amount, currency, and original transaction if applicable.

```text
Same key + same contents:
  Return existing result or state of the same movement.

Same key + different contents:
  Reject with conflict; never silently reuse result for the new request.
```

Enforce a unique constraint where deduplication is owned. "SELECT not found then INSERT" fails when two requests run concurrently.

Payload hashes are meaningful only when canonicalization rules are defined: `250000`, `250000.0`, JSON field ordering, and default fields may differ in representation while being equivalent or distinct under the contract. Never hash raw request bytes arbitrarily as the business definition.

An idempotency key is not proof of authority. Holding someone else's key must never grant access to read results or re-trigger actions. Expiring idempotency records must also never drop long-lived unique keys preventing duplicate ledger postings.

### 8.2. Preserving approved contents

When payouts require approval, bind the approval decision to a version of the contents: source, recipient, amount, currency, fees, and other sensitive fields.

An attacker could get 100,000 VND approved and change the amount to 10,000,000 VND before execution. An audit storing only `approved = true` cannot prove execution matched what was approved.

Use an immutable version or canonical content digest stored with the approval decision. Match contents before execution; changing sensitive fields triggers re-approval per policy. Where maker-checker separation is required, enforce it before accepting approval rather than merely logging two names after money moves.

### 8.3. Refunds are new movements linked to the original transaction

Never zero out the original transaction amount or delete journal lines to represent a refund. Create a new movement linked to the original movement, with its own refund decision, entries, and external references.

For partial refunds, prevent two concurrent requests from both seeing enough remaining allowance and collectively exceeding collected funds. One invariant is:

```text
Total succeeded refunds
+ total reserved allowance for in-flight requests that may still succeed
<= refundable amount allowed by original transaction policy
```

Allowed refundable amounts must respect business components: item principal, fees, taxes, or policy adjustments. Never assume all fees are refundable.

Checking and reserving refund allowance must coordinate inside a transaction, such as locking the original transaction record or using conditional updates. Requests in `UNKNOWN` state must not drop out of the allowance while the provider may still complete them.

### 8.4. Adjustments preserve history

If wrong entries are posted, create linked reversing or adjusting entries with reasons under an authorized workflow. Never run direct updates on old journal values to make history look error-free.

Reversing an internal wallet transfer must also account for available funds and subsequent operations. If the recipient has already withdrawn funds, one cannot assume a reverse entry suffices to recover money; collections, disputes, or exception workflows may be needed per product model.

## 9. Tamper resistance and limiting sensitive data

### 9.1. Append-only is a protection layer

Audit trails and posted journals should prohibit updates or deletions through ordinary application paths. Measures can include:

- Separating read, append, and schema-admin privileges.
- Allowing journal writes only via controlled flows or stored procedures.
- Using a separate migration account distinct from runtime accounts.
- Storing audit copies where admin rights and retention policies are separated.
- Monitoring access, exports, and administrative actions on the audit store.

If one account has full rights to modify journals, audits, and replicas, compromising that account allows altering both behavior and trails. Calling something "append-only" in documentation does not make the database tamper-proof.

### 9.2. Value and limits of hash chains

Events can be linked with hashes:

```text
hash_i = H(previous_hash || canonicalized_event_contents)
```

A hash chain helps detect modified contents or ordering given a trusted verification anchor. It does not prove the initial event was valid and does not prevent writing an unauthorized transaction.

If an attacker can alter the entire chain and the latest anchor, they can recompute hashes. To strengthen evidence, store checkpoints outside the writing system's admin domain, or use signatures with proper key management. Keys still need protection and periodic verification.

Define content canonicalization, algorithm, version, chain scope, and sequence assignment under concurrent writes. A single global chain can become a write bottleneck; partitioning by explicit scope must preserve per-chain verification rules.

Hash chains also do not detect tail truncation without an external anchor showing the chain used to be longer. Therefore, never promise "audits cannot be tampered with" simply because each row carries a hash column.

### 9.3. Store sufficient evidence, avoid storing secrets

Never place passwords, access tokens, API secrets, payment verification codes, or sensitive card data in audit payloads. For recipient accounts and personal data, prefer internal references or masked data suited to traceability needs.

If provider receipts or payloads must be stored for investigations, use dedicated access-controlled, encrypted storage with defined retention. Never treat raw requests/responses as safe to copy unconditionally into centralized logs.

Hashing low-entropy values, such as phone numbers or small-domain identifiers, does not automatically anonymize data. Evaluate lookup needs, access scope, and matching protections.

## 10. Reconciliation to find what logs do not show

Success audit events can look complete while a balance table is wrong, or a transaction succeeded at the provider without being recorded internally. Reconciliation must compare independent sources, not merely count `SUCCESS` log lines.

### 10.1. Internal reconciliation

Key checks include:

- Every effective movement has the expected journal group and audit event.
- No orphaned journals lack a valid business link.
- Every entry group balances per currency.
- Derived balances match the ledger under account rules.
- Active reservations link to valid movements and states.
- No duplicate entry groups exist for one effect where policy allows only one.
- Total refunds and refund holds do not exceed the original transaction's limit.

One movement with two balanced entry groups can still be a double-transfer bug. Hence, balance checks and uniqueness checks must be independent.

### 10.2. External reconciliation

Match movements against authoritative provider data, settlement reports, or statements per integration model. Check transaction IDs, provider accounts, currencies, amounts, fees, and cut-off times.

Never assume one statement row always equals one movement. Providers may batch multiple transactions into net settlements, deduct fees, or have lag between processing date and settlement date. Reconciliation rules must model these relationships.

Classify discrepancies for proper handling:

| Discrepancy | Investigation path |
|---|---|
| External succeeded, internal still `UNKNOWN` | Verify evidence and apply outcome idempotently |
| Internal succeeded, no external result yet | Check success definition, lag, and provider status |
| Amount or currency mismatch | Check payloads, mappings, fees, and tampering risks |
| One external transaction linked to multiple movements | Investigate unique keys, retries, and mis-linking |
| Settlement total mismatch | Check batching, fees, cut-offs, reversals, and missing data |

Never automatically create extra transfers simply because a report does not yet match. Exception tools must preserve evidence, enforce permissions, and audit adjustment decisions.

### 10.3. Query to detect unbalanced entries

The example below assumes `journal_lines` has columns `tenant_id`, `journal_id`, `currency`, `side`, and `amount_minor`; `side` takes only `DEBIT` or `CREDIT` with positive amounts. This is a detective monitoring query, not a replacement for posting constraints.

```sql
SELECT
    tenant_id,
    journal_id,
    currency,
    SUM(CASE WHEN side = 'DEBIT' THEN amount_minor ELSE 0 END)
        AS debit_total,
    SUM(CASE WHEN side = 'CREDIT' THEN amount_minor ELSE 0 END)
        AS credit_total
FROM journal_lines
GROUP BY tenant_id, journal_id, currency
HAVING
    SUM(CASE WHEN side = 'DEBIT' THEN amount_minor ELSE 0 END)
    <>
    SUM(CASE WHEN side = 'CREDIT' THEN amount_minor ELSE 0 END);
```

Zero rows returned proves only the sum condition over the queried lines. It does not prove there are no empty journals, missing entry groups, wrong accounts, wrong recipients, or duplicate balanced entry groups.

## 11. Testing logic abuse scenarios

### 11.1. Test matrix

| Scenario | What must be proven |
|---|---|
| Client tampers price or fee | Backend uses authoritative calculation; audit shows applied result and policy |
| User swaps source account to someone else's | Rejected before financial effect; accurately typed rejection event emitted |
| Swap tenant or out-of-scope recipient | Cannot link or perform unauthorized operation |
| Change amount after approval | Does not execute using old version's approval |
| Forbidden self-approval of payout | Cannot bypass role-separation rule |
| Two concurrent requests with same idempotency key | One movement and one effect; other response references existing result |
| Same key, different amount or recipient | Conflict rejected; never returns semantically wrong success |
| Two spend requests racing on balance | Available balance never breaches allowed bound |
| Two concurrent partial refunds | Never exceed total refund allowance |
| Spoofed webhook | Never accepted as proof of success |
| Duplicate webhooks, even with differing event IDs for same effect | Does not post a second journal |
| Stale webhook arriving after terminal event | Does not revert state backward against state machine |
| Runtime account attempts to edit or delete posted journal | Blocked per designed privilege model and invariants |
| Excessive, negative, or wrong-scale amount | Rejected; no overflow or silent rounding |

### 11.2. Crash and unknown-outcome tests

Fault injection points to simulate deliberately:

1. **Before internal commit:** no partial entries or balance changes remain; failed attempts are never described as transferred.
2. **After commit, before HTTP response:** retry returns the same movement; creates no new effect.
3. **After provider accepts command, before response arrives:** preserve unknown state and verify via stable command ID; never assume failure.
4. **After sending outbox, before marking sent:** duplicate consumer delivery creates no duplicate financial effect.
5. **After receiving webhook, before applying:** inbox or durable intake allows reprocessing without losing messages.
6. **When mandatory audit write fails:** financial effect in the same transaction rolls back.

For race conditions, use two connections and explicit synchronization points to control ordering rather than just adding sleep delays. Test both commit orders for balance races, refunds, and permission changes.

### 11.3. Inspect final state, not just response codes

After each case, inspect movements, journals, audits, balances, reservations, and related messages. An API returning an error may still have moved money; an API returning success may still have failed to persist all records.

Valuable assertions include:

- Exactly one financial effect per accepted action.
- Zero effects for rejected actions.
- Balances, limits, and entries match the model.
- Every successful state transition has matching evidence.
- History suffices to trace from requester to permission decision, entries, and external outcomes.
- Audit data leaks neither secrets nor out-of-scope resources.

## 12. Investigation example: double refund after timeout

Suppose a customer is due a 300,000 VND refund. The first request calling the payment gateway times out. The backend returns an error without saving a stable movement ID. The user retries, creating a new request; both calls eventually succeed.

With only two HTTP error logs and one `refund success` log, the system might not notice 600,000 VND was refunded. A complete audit design reveals:

```text
Original transaction: PAY-42, remaining refund allowance 300,000 VND.

REF-1: refund request for 300,000 VND.
  - Reserve refund allowance.
  - Send command with stable ID REF-1.
  - Timeout -> UNKNOWN, allowance not yet released.

Client retries same action.
  - Same idempotency key -> continue tracking REF-1.
  - Do not create REF-2 to replace an unknown outcome.

Receive success evidence from provider.
  - Link back to REF-1.
  - Write entries, audit, and finalize allowance hold consistently.

Duplicate webhook or poll result arrives.
  - Recognize effect already applied.
  - Do not post entries again.
```

Even if the client deliberately swaps the idempotency key to create a new refund request, the refund-allowance invariant must still block the excess. Idempotency handles replaying the same action; total-limit enforcement protects business rules across distinct actions.

If a legacy system already double-refunded, never delete a record to make reports look clean. Preserve history, record the discrepancy, verify actual cash movement, and perform an authorized adjustment. Good auditing explains errors and verifies fixes, while invariants must be fixed to prevent recurrence.

## 13. Questions to settle before implementation

- Does "success" mean internal posting, provider confirmation, or bank settlement?
- Which contents are immutable after approval, and which version is approval evidence bound to?
- Where are permissions, tenant, amount, balance, deduplication, and total refundable amount enforced?
- Do journal, balance, audit, and outbox share a commit boundary or what recovery mechanism applies?
- How are unknown states retained and resolved so funds are neither re-spent nor released prematurely?
- Can every posted amount trace back to an action, authorized principal, and external reference?
- Who can modify financial data or trails, and how is that controlled and detected?
- What reconciliation detects missing data, duplicate postings, amount mismatches, and settlement drift?

When these questions have verifiable answers, money movement audit becomes part of business logic protection: every monetary effect has an origin, authority, evidence, and reconciliation path to detect discrepancies.
