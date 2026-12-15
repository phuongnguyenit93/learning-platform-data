# Transaction integrity — Specifying Business Transaction Integrity

## 1. What Must Transaction Integrity Protect?

Transaction integrity is the ability to ensure a transaction produces the exact permitted changes, with valid data and conditions, without under-execution, over-execution, content tampering, or unintended repetition.

A business transaction may span multiple technical operations: recording an order, reserving stock, recording payment, updating balances, creating events, and sending notifications. Integrity must be evaluated across the entire business outcome, not on a single SQL statement alone.

In module `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, the goal is to turn risks such as altered amounts, duplicate payouts, partial posting, or lost confirmed transactions into measurable and verifiable requirements.

A complete requirement must clarify:

- Who may execute the transaction and on which resources?
- What content was validated, confirmed, or approved?
- Which data invariants must hold after each accepted outcome?
- Which changes must succeed together or take no effect together?
- How are concurrency, retries, timeouts, and restarts handled?
- When transactions span multiple systems, how are unclear states reconciled?
- Which data and evidence prove the actual outcome matches the permitted decision?

Numeric values in this lesson serve only as design and acceptance examples. They are not mandatory thresholds for every product.

## 2. Distinguishing Layers of Integrity

| Layer | Objective | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Data-in-transit integrity | Content is not unintentionally altered in transit per protection mechanism | Client-sent amounts may still be wrong in business terms |
| Input validation | Valid types, value ranges, and structure | Whether sender is authorized to perform that transaction |
| Authentication and authorization | Right subject, right permissions for action and object | Whether content still matches confirmed version |
| State validation | Operation aligns with current state | Whether multi-record mutations commit together |
| Data store transactions | Provides consistency, isolation, and durability per configuration | Whether application modeled invariants and external dependencies correctly |
| End-to-end business integrity | Actual outcome matches permitted transaction without gaps, extras, or duplicates | Requires coordinating all layers above |

A record with a valid signature or checksum can still describe transferring money to the wrong recipient. A DB transaction committing successfully can still commit client-chosen prices if the application trusts the wrong data source.

Therefore, transaction integrity encompasses **correctness of decision**, **correctness of mutation**, and **verifiability of outcome**.

## 3. Running Example: Internal Value Transfer

Consider a service transferring value between accounts within the same tenant and currency. In the initial example, accounts, decision-serving balances, and transaction ledgers reside inside the same transaction boundary of an authoritative data store.

Assumptions:

- Negative available balances are disallowed.
- The server determines source, destination, amount, fees, and applicable rules.
- Users must have permission to use the source account.
- Recipient and fee-collection accounts must be valid.
- Confirmed content must not change prior to execution.
- One logical transfer command must not produce multiple postings outside policy.

Example figures in the application-defined minor unit:

| Account | Before Transaction | Change | After Transaction |
| --- | --- | --- | --- |
| Source | 50,000 | -10,100 | 39,900 |
| Recipient | 7,000 | +10,000 | 17,000 |
| Fee collection | 300 | +100 | 400 |
| Total | 57,300 | 0 | 57,300 |

This is an internal transfer example with fees recorded in the same system. Other products may use different ledger structures, but must explicitly define posted parties and corresponding invariants.

### 3.1. Core Invariants

```text
Sum of transaction ledger entries in the same currency = 0.

Total source debit = transfer amount + permitted fee.

No account is debited outside permitted scope.

Available balance is non-negative if policy forbids overdrafts.

A logical transaction must not have multiple posting outcomes contrary to policy.

SUCCESS is returned only when required commit and durability conditions are met.
```

A zero sum does not prove a transaction is right. A transaction transferring the right amount to the wrong account still balances. Thus, verify figures, object identities, permitted content, and relationships across records.

### 3.2. Extended Scope

When calling external payment gateways or crossing into other systems, a local DB transaction cannot be assumed to cover the external side. This extension requires stable identifiers, pending states, reconciliation, and dedicated side-effect handling.

This lesson clearly separates guarantees within one data store from guarantees across multi-system business transactions.

## 4. From Threat Model to Requirements

| Scenario | Potential Violation | Requirement Direction |
| --- | --- | --- |
| Client modifies amount, fee, or recipient | Executes different content than permitted | Server recomputes and binds confirmation to transaction snapshot |
| User alters source account ID | Debits an asset outside permissions | Object, tenant, and current-permission authorization |
| Two commands both read stale balance | Spends past available funds | Check and hold/debit using appropriate concurrency mechanism |
| Failure between debit and credit | Partial outcome | Mandatory changes must commit together |
| Timeout followed by retry | Double posting or payment | Idempotency and deduplication by business identity |
| Lost response after commit | Client assumes failure and creates another command | Queryable state and clear retry contract |
| DB updated before emitting event | Downstream system misses transaction | Persist event-emission intent with commit when needed |
| External processed but internal unaware | Resending creates duplicate side effects | Unclear state and reconciliation under same identity |
| Altering history to hide discrepancy | Loss of traceability | Restricted edit permissions, trails, and adjustment entries per policy |
| Restoring stale backup | Loses confirmed transactions or replays tasks | Compatible durability, recovery, and reconciliation targets |

Scenarios must link to specific assets and functions. Saying "use transactions to be safe" fails to specify which risks are mitigated and which remain.

## 5. Binding Permitted Content to Executed Content

### 5.1. Server Creates Canonical Content

Never rely directly on client-computed totals, fees, or state for final decisions. Clients may submit proposals, while the server verifies or recomputes from authoritative sources.

A transaction snapshot might include:

```json
{
  "transaction_id": "txn-8042",
  "tenant_id": "tenant-07",
  "source_account_id": "account-18",
  "destination_account_id": "account-62",
  "amount_minor": "10000",
  "fee_minor": "100",
  "total_debit_minor": "10100",
  "currency": "VND",
  "revision": 4,
  "pricing_policy_version": "fee-policy-12",
  "confirmation_expires_at": "2026-11-27T08:20:00Z"
}
```

Numbers are represented as strings in the example to illustrate avoiding precision loss across exchange layers. If adopting this, the system must still parse under strict rules, bounding length, value domain, and canonical representation. Using strings alone does not make numbers safe.

### 5.2. Confirmation Must Bind to Specific Transaction

Re-authenticating a user or entering a generic confirmation code does not by itself prove they authorized the exact amount and recipient.

If business rules require transaction confirmation, bind it at least to subject, tenant, transaction ID, revision, and meaningful attributes such as source, destination, amount, currency, and fee.

In the example, a snapshot may be confirmed for up to 5 minutes. Changing recipient, amount, or fee invalidates prior confirmation, even if unexpired.

If using signatures or digests, specify canonical representation and appropriate verification mechanisms. Do not trust a client-supplied hash as proof of permitted content; the server must manage its own facts and bindings.

### 5.3. Permissions Must Still Hold at Decision Point

A confirmed snapshot does not grant authority to bypass active policy. If an account is locked or usage rights are revoked, handle per specified validity rules.

Requirements must state the decision point, permission freshness, and behavior for in-flight commands. If commits must be prevented after revocation time, the design must guard that condition rather than checking only at request start.

## 6. Specifying Numbers and Calculations

### 6.1. Value Domains and Units

For monetary amounts or high-precision quantities, specify:

- Storage and exchange units.
- Decimal places per quantity type or currency.
- Minimum/maximum bounds.
- Rounding rules and application points.
- Overflow and type conversion handling.
- Whether negative values, zero, or over-limit values are permitted.

Do not assume every currency has two decimal places. Do not directly sum amounts of differing currencies to check balance unless corresponding conversion and accounting models exist.

### 6.2. Avoiding Skew Across Layers

A value valid in the DB can lose precision passing through JSON, browsers, queues, or other numeric libraries. Verify the entire representation chain, not just column types.

When calculating fees or discounts, state source figures and rounding rules. For example, rounding per line then summing can differ from summing first then rounding. Picking which approach is a business decision requiring specification and testing.

### 6.3. No Dangerous Defaults

When fees, currency, or account identification are missing, never assign defaults that alter transaction meaning unbeknownst to the client.

Similarly, parse errors must not turn into zero; numeric overflow must not wrap into negative or smaller values to bypass limit checks.

## 7. Atomicity Within Data Boundaries

### 7.1. Selecting the Right Set of Changes to Commit Together

In the internal transfer example, a commit unit might include:

- Transaction identity and command outcome.
- Debit to source account.
- Credits to recipient and fee accounts.
- Corresponding ledger entries.
- Updates to related limits or reservations.
- Durable audit evidence or intent per policy.
- Outbox record if other systems must receive events.

If any mandatory change fails, do not let the remaining changes become an accepted outcome.

### 7.2. Conceptual Processing Flow

```text
begin transaction in authoritative store

    bind command identity and check duplicate outcomes
    fetch permission, snapshot, and account facts consistently
    verify revision, confirmation, tenant, and account status
    verify/hold funds and limits under concurrency guarantees

    create business transaction
    record debits, credits, and ledger entries
    verify mandatory invariants
    persist command outcome along with required event/audit intents

commit

return SUCCESS only when contract commit and durability conditions are met
```

This is a responsibility model, not code for a specific DBMS. Lock ordering and implementation techniques must suit the data store, isolation level, and invariants.

### 7.3. DB Transactions Do Not Auto-Fix Bad Designs

A transaction can commit three wrong numbers if the application fails to validate them. A unique constraint on ID does not prevent recipients from changing after confirmation.

DB constraints like unique keys, foreign keys, check domains, and update conditions are useful enforcement layers, but must map clearly to business invariants.

Conditions unexpressible via a single constraint must be protected by transaction design, write permissions, workflows, and corresponding tests.

## 8. Concurrency, Balances, and Limits

### 8.1. Check-Then-Write Is Insufficient

```text
Initial available balance: 100

Command A reads 100, wants to debit 80 → check passes
Command B reads 100, wants to debit 80 → check passes

Without concurrency protection:
    both can execute and violate policy
```

Mechanisms are needed so the balance condition and corresponding mutation take effect safely together. Options include appropriate locks, conditional updates, or per-account serialization.

### 8.2. Conditional Update Example

```sql
UPDATE account_balances
SET available_minor = available_minor - :server_total_debit,
    version = version + 1
WHERE account_id = :verified_source_account
  AND tenant_id = :verified_tenant
  AND currency = :verified_currency
  AND status = 'ACTIVE'
  AND available_minor >= :server_total_debit
  AND version = :expected_version;
```

The application must inspect affected row counts and handle conflicts. This example only illustrates protecting funds on one record, not the whole transfer transaction.

Credits, fees, ledger entries, command outcomes, and other constraints still belong in the same commit unit when atomicity is required.

### 8.3. Aggregate Invariants Outside a Single Record

Daily limits may span multiple transactions or multiple accounts. A version on one account does not automatically prevent the tenant-wide total from exceeding limits.

If decisions depend on summing a set of records, a mechanism protecting the aggregate itself or reserved budget is needed. An atomically updated limit record, appropriate locking, or other verified serialization may be used.

A `SUM` query followed by inserting a new transaction in a separate step can suffer races. Do not infer sufficiently strong isolation merely from "used a transaction."

### 8.4. Retrying After Conflicts

When retryable deadlocks, version conflicts, or transaction errors occur, re-evaluate necessary facts. Never replay writes using stale permission or balance snapshots.

Retries must be bounded with backoff policies. All attempts of the same command must correlate so unintended business identifiers are not created.

## 9. Deduplication and Outcome Contracts

### 9.1. Idempotency at Command Intake

In the example, the API retains idempotency outcomes for at least 24 hours within defined scope. Keys bind to tenant, subject or approved identity scope, operation type, and canonical command content.

Cases to specify:

| Case | Required Outcome |
| --- | --- |
| Same key, same content, committed outcome | Return outcome per contract, do not re-post |
| Same key, different content | Reject conflict, do not alter old command meaning |
| Same key in progress | Return in-progress response or bounded wait per contract |
| Different key but same business transaction ID | Still enforce transaction deduplication rules |
| Someone else uses a guessable key | Must not read out-of-scope outcomes |
| Key past retention window | Must not break business-level deduplication invariants |

The 24-hour window is only an intake policy example. Transaction identifiers and anti-duplicate-posting constraints must not automatically expire after 24 hours if business rules still forbid re-execution.

### 9.2. Responses Must Reflect True Completion Level

Distinguish at least:

- Command accepted.
- Processing or awaiting external outcome.
- Internal outcome committed per contract.
- End-to-end business completion.
- Rejected.
- Outcome undetermined, requiring reconciliation.

An asynchronous API must not return content implying "transfer finished" merely because the command entered a queue. HTTP codes must accompany clear schemas and status descriptions.

### 9.3. Lost Response After Commit

If commit succeeds but connection drops before the client receives it, the client may see an error even though changes occurred. Systems must allow querying by command ID or retrying under the same key.

Never undo or create a new command merely because the response failed to send. That is a result-delivery failure, not proof the transaction failed.

## 10. Multi-System Transactions and Side Effects

### 10.1. Do Not Assume a Shared Transaction

A local DB transaction typically does not span network calls to payment systems, warehouses, or messaging services.

Both naive orderings have gaps:

```text
Write DB first → process dies before calling external party.
Call external party first → external succeeds but DB write fails.
```

Requirements must specify valid intermediate states, durable data, and reconciliation when outcomes are unknown.

### 10.2. Outbox and Duplicate Handling

State can be written alongside an event-emission intent record inside one local transaction. Workers dispatch from the outbox, and consumers process by stable identifier.

An outbox does not guarantee each system sees an event only once. On redelivery, consumers need to record processed markers and data changes with appropriate atomic guarantees, or equivalent mechanisms.

Deduplicating by event ID is insufficient if two different event IDs describe the same non-repeatable business transaction. Business meaning must also be constrained.

### 10.3. External Timeouts Are Undetermined Outcomes

When the external party receives a command and the response is lost, maintain linkage to the same business ID and query/reconcile per protocol capability.

If the external party supports idempotency, usage must align with their exact scope and retention window. Without that guarantee, the design needs other mitigations or documented limits; never claim end-to-end exactly-once processing.

Never send a new command with a new ID merely to "retry just in case." Doing so can turn network glitches into duplicate side effects.

### 10.4. Compensation Is Not Instant Rollback

In a multi-service workflow, compensating actions can handle partially succeeded steps. Yet compensations can fail, have limits, or fail to completely undo consequences.

A refund is a new transaction needing permissions, identity, and audit; it does not erase that money once moved. Recalling a notification also does not make the recipient forget what they read.

Therefore, specify compensation conditions, actors, deadlines, pending states, and reconciliation. Never describe "system-wide rollback" when reality is a sequence of non-atomic compensating actions.

## 11. Durability, Audit, and Reconciliation

### 11.1. Defining the Failure Model for Confirmed Transactions

State which failures a transaction returning `SUCCESS` must survive: process crash, single node loss, storage cluster power loss, or full region outage.

Committing successfully on one node does not guarantee zero data loss if an entire region is destroyed. If business requirements demand zero lost confirmed transactions under that scenario, durability and recovery architecture must be designed, configured, and tested accordingly.

Backup RPO must be compatible with how transaction outcomes are announced. Do not simultaneously promise "zero lost confirmed transactions on region loss" while relying solely on replicas lagging up to 15 minutes, unless another mechanism covers the remaining guarantee.

### 11.2. Audit Reflects Durable Outcomes

Trails should link:

- Tenant, subject, and relevant permissions or policy versions.
- Command ID, transaction ID, and executed revision.
- Source, destination, figures, and currency within loggable scope.
- Rejected, committed, pending, or unclear outcomes.
- Ledger entries, events, and external outcome references.
- Timestamps and correlation IDs for tracing.

Never log success before commit and treat it as accounting proof. If the transaction rolls back, application logs outside the transaction may still persist.

Audit also requires protecting sensitive data and edit/delete permissions. Never log credentials, confirmation tokens, or full payloads merely for "easy debugging."

### 11.3. Reconciliation Must Go Deeper Than Sum Checks

A reconciliation process should verify:

- Every accepted transaction has complete required ledger entries and state.
- Sum of entries balances per currency and ledger model.
- Exact source, destination, fee accounts, and revision.
- Balances or summaries match authoritative sources at a consistent cutoff point.
- Every external effect has matching references and no duplicate postings.
- Stuck or unclear transactions are handled within deadlines.

Do not use lagged read models to conclude permanent discrepancies without accounting for watermarks or allowed lag. Conversely, lag must not become an excuse to ignore discrepancies indefinitely.

### 11.4. Audited Corrections

If the ledger model requires preserving history, adjustments occur via linked, approved supplemental records or entries rather than silently altering old numbers.

Separate permissions for executing transactions, reconciling, and adjusting based on risk level. One account able to both create transactions and erase evidence undermines integrity verifiability.

## 12. Illustrative Security Requirements Set

The requirements below apply to the internal transfer example and defined integration parts. When adapting to a project specification, bind them to real account catalogs, permission sources, data stores, and failure models.

| ID | Verifiable Requirement | Owner | Passing Evidence |
| --- | --- | --- | --- |
| TIN-01 | Server must determine or verify source, destination, amount, currency, fee, and permissions from authoritative sources; distrust client-computed totals. | Application/Security | Altering each input field produces no transaction differing from permitted content. |
| TIN-02 | Confirmations must bind to snapshot and revision; in the example, expire after 5 minutes or immediately when bound content changes. | Business/Application | Stale, expired, or recipient-altered confirmations cannot execute. |
| TIN-03 | Numeric types, units, domains, rounding, and overflow must be defined consistently across API, DB, and events. | Application/Data | Boundary tests, conversions, and serialize/parse chains do not alter meaning. |
| TIN-04 | Debits, credits, fees, ledger entries, command outcomes, and mandatory facts must commit together within internal transfer scope. | Data/Application | Fault-inject at each write point; zero partial business states accepted. |
| TIN-05 | After each committed transaction, entries must balance per currency, match permitted content, and produce no negative available balance in example policy. | Business/Data | Reconcile records and balances, including concurrent load and rejected cases. |
| TIN-06 | Balances, reservations, and aggregate limits must be protected against concurrent commands; retries after conflicts must re-evaluate guards. | Data | Two commands competing for insufficient source funds cannot both violate invariant. |
| TIN-07 | API retains idempotency outcomes at least 24 hours in the example; keys bind scope and content; same key with different content does not execute anew. | Application | Tests for retry, lost response, duplicate keys, and result read permissions. |
| TIN-08 | Deduplication by business transaction ID remains effective across business lifecycle, even when API keys rotate or expire. | Application/Data | Different keys or events create no prohibited duplicate postings for same transaction. |
| TIN-09 | Responses must distinguish intake, internal commit, completion, rejection, and unclear; never return completed merely upon queuing. | API Owner | Contract tests and inspecting actual facts at each response. |
| TIN-10 | Confirmed transactions must meet durability per approved failure model; recovery must verify transactions that returned SUCCESS within that scope. | Platform/Data | Crash and recovery tests using client-confirmed marker lists. |
| TIN-11 | For external systems, intent, attempts, and outcomes must be traceable; timeouts must not auto-trigger new commands risking duplicate side effects. | Integration | Lost response, worker restarts, and reconciliation still match one logical transaction per policy. |
| TIN-12 | Audit and reconciliation must verify figures plus source/destination/revision; adjustments must not obscure history under chosen ledger model. | Operations/Security | Full counts and reconciliation; recipient swaps or history edits detected/blocked per design. |
| TIN-13 | Invariants and unclear transactions must have check schedules, alert deadlines, and owners; missing reconciliation data must not report passing. | Operations | Inject discrepancies or halt reconciliation stream; observe timely status and alerts. |
| TIN-14 | All write paths including API, worker, imports, and admin tools must obey equivalent invariants; architectural changes must update tests. | Service Owner | Write-path inventory and per-path evidence, not main endpoint alone. |

For TIN-13, an illustrative configuration checks internal invariants every 60 seconds and alerts within 120 seconds from when a discrepancy becomes stably observable in tests. External reconciliation systems need separate deadlines per data lag and cutoffs rather than mechanically applying the same threshold.

If data streams are missing or lack sufficiently trustworthy cutoffs, status must be undetermined or un-reconcilable. Never exclude those cases from reports to keep pass rates high.

### Detailed Specification Template

```text
ID: TIN-04
Goal: no internal transfer recorded partially
Risk: R-TX-02 — debit succeeds while credit or command outcome fails
Scope: same-tenant, same-currency transfer within designated store
Mandatory change set:
  - Transaction and command outcome
  - Debit, credit, fee, and ledger entries
  - Related reservations/limits
  - Event intents and durable evidence per policy
Conditions:
  - All commit together, or no partial outcome is accepted
  - Return SUCCESS only when commit and durability contracts are met
Out of scope:
  - Do not assume local transaction covers external services
Owner: data team, coordinating with application team
Tests: T-TIN-03, T-TIN-04, T-TIN-08
Evidence: failpoints, DB state, entries, audit, and responses
```

## 13. Acceptance Test Matrix

Test in controlled environments with synthetic data and external mocks or sandboxes. Concurrency tests need synchronization points or observable execution schedules; sending random concurrent requests without observing errors does not prove guards work.

| Test ID | Test Condition | Expected Outcome | Traceability |
| --- | --- | --- | --- |
| T-TIN-01 | Modify amount, fee, currency, source, or destination after snapshot/confirmation creation. | Does not execute new content with old confirmation; permissions and tenant preserved. | TIN-01, 02 |
| T-TIN-02 | Negative, zero, boundary-exceeding, many-digit, non-canonical representations, and rounding boundaries. | Correct domain handling; no overflow or precision loss across layers. | TIN-03 |
| T-TIN-03 | Inject faults sequentially after debit, credit, fee, ledger entry, and before commit. | No partial commit combinations remain; rejected/rolled-back outcomes cause no unintended postings. | TIN-04, 05 |
| T-TIN-04 | Two commands read source/limit sufficient for only one; plus multiple accounts sharing quota. | Aggregate invariant preserved; retries re-evaluate facts; no negative balances outside policy. | TIN-05, 06 |
| T-TIN-05 | Same key same payload, same key different payload, different key same transaction, and expired keys. | Matches idempotency contract; no duplicate posting or unauthorized result disclosure. | TIN-07, 08 |
| T-TIN-06 | Commit succeeds then drop response; client queries or retries. | Retrieves old outcome; creates no new transaction due to lost response. | TIN-07, 09 |
| T-TIN-07 | External receives command then response drops; worker restarts and receives duplicate events. | Tracks unclear state, uses stable ID, and reconciles; does not multiply side effects. | TIN-08, 11 |
| T-TIN-08 | Crash at pre/post-commit points per approved failure model; recover and reconcile markers. | Confirmed transactions preserved per commitment; no false successes or half-baked states. | TIN-04, 10 |
| T-TIN-09 | Send events with wrong source, wrong transaction, wrong facts, or out of order. | No wrong outcome posted; events needing reconciliation retain trails and do not illegally regress state. | TIN-11, 12 |
| T-TIN-10 | Inject controlled discrepancies into test data: balanced total but wrong recipient; missing entry; lagged projection. | Reconciliation distinguishes semantic errors from lag and catches cases where sums still equal zero. | TIN-05, 12, 13 |
| T-TIN-11 | Attempt history modification via unauthorized role, then via valid adjustment workflow. | Unauthorized edits blocked; adjustments preserve linkage and evidence per policy. | TIN-12 |
| T-TIN-12 | Halt reconciliation stream or lose reference data; run transactions via batch/worker/admin tool. | Reports loss of verification capability on time; all write paths preserve invariants. | TIN-13, 14 |

Acceptance must reconcile responses, committed data, ledger entries, balances, and external effects. An error response does not prove a transaction had no effect; a success response alone also does not prove integrity.

Reports must record application version, schema, policies, durability configs, execution schedules, markers, outcomes, and failure-model limits. Unverified items must not be marked passing by assumption.

## 14. Tracing Requirements in the Development Lifecycle

Minimum traceability chain:

```text
Security objectives and transaction semantics
    → Content-tampering, race, duplication, or lost-outcome scenarios
    → Invariants and failure model
    → Requirements TIN-xx
    → Data, permission, transaction, and integration protocol design
    → Tests T-TIN-xx
    → Audit, reconciliation, and remediation workflows
```

| Objective | Risk | Requirement | Design/Verification |
| --- | --- | --- | --- |
| Execute exact permitted content | Altering recipient or amount after confirmation | TIN-01, 02 | Snapshot and revision; T-TIN-01 |
| No under/over-posting | Partial write or balance contention | TIN-04, 05, 06 | Commit unit and concurrency guards; T-TIN-03, 04 |
| No duplicate effects | Retries and timeouts | TIN-07, 08, 11 | Business ID, idempotency, reconciliation; T-TIN-05, 06, 07 |
| No unpermitted loss of confirmed transactions | Crash or insufficient recovery durability | TIN-10 | Failure model and client markers; T-TIN-08 |
| Detect and remediate with trails | Wrong recipient while total balances | TIN-12, 13 | Semantic reconciliation and controlled adjustment; T-TIN-10, 11 |

When changing fees, rounding, permission sources, isolation levels, queues, node counts, or payment providers, re-evaluate related invariants and tests.

Exceptions require scope, residual risk, compensating controls, approver, and expiration. Do not drop a write path from the inventory merely because fitting it into the current transaction is hard.

## 15. Common Specification Mistakes

| Phrasing or Reasoning | Problem | Improvement |
| --- | --- | --- |
| "ACID makes transactions right." | Data store does not know business rules or permissions | Define invariants and permitted content first |
| "TLS prevents amount tampering." | Clients can proactively send wrong amounts | Compute/verify from authoritative sources |
| "Zero sum means valid." | Right totals can post to wrong accounts | Reconcile source, destination, fees, and revision |
| "OTP confirms all session actions." | Does not bind to specific transaction content | Bind confirmation to snapshot, subject, and expiration |
| "On timeout, retry with a new ID." | Old command may have succeeded | Lookup/reconcile under the same identifier |
| "Idempotency key prevents all duplicates." | Different keys or expired keys can duplicate business intent | Deduplicate at logical transaction level |
| "Outbox gives end-to-end exactly once." | Delivery and external effects can repeat | Idempotent consumers, stable IDs, and reconciliation |
| "Calling external API in transaction is atomic." | DB rollback does not undo external party | Dedicated intermediate state and side-effect model |
| "Compensation equals rollback." | Compensation can fail or not fully undo consequences | Compensation workflow with permissions, states, deadlines, and audit |
| "Daily backups suffice for SUCCESS." | Can lose confirmed transactions beyond published level | Align durability, failure model, and recovery |

## 16. Practice Exercise

A commerce platform allows creating orders, applying promotions, reserving stock, and paying via an external party. Clients send totals; workers retry on timeout. Some orders record payment twice, while others captured funds yet lack completion events.

Perform the following:

1. Identify transaction content decided by the server versus content needing user confirmation.
2. Write five invariants covering totals, promo limits, stock, and non-duplicate payment.
3. Point out the set of changes committable together versus effects outside transaction boundaries.
4. Design command identity, business identity, idempotency, and unclear state.
5. Write six requirements with IDs, scope, pass conditions, owner, and evidence.
6. Design tests for altered totals, concurrent promo claiming, pre/post-commit faults, and lost payment provider responses.
7. Propose reconciliation detecting orders with right totals but wrong recipients, captured orders missing events, and duplicate effects.
8. State durability commitments for transactions returning success under a chosen failure model.

A strong answer must explain why invariants hold under concurrency and failures, rather than merely listing technologies such as DB, queue, or cache.

## 17. Requirements Acceptance Checklist

- Are transaction semantics, subject, source, and destination clearly defined?
- Do amounts, fees, units, and rounding rules have authoritative sources?
- Does confirmation bind to exact content and revision?
- Do permissions and states remain valid at decision time?
- Is the set of changes that must commit together complete?
- Are balances and aggregate limits protected against concurrency?
- Do retries re-check guards and preserve the same transaction meaning?
- Are API idempotency and business deduplication specified separately?
- Do responses distinguish intake, commit, completion, and unclear?
- Do external effects have stable identifiers and reconciliation paths?
- Is durability of `SUCCESS` compatible with the failure model and recovery?
- Do audit and reconciliation catch semantic errors, not only sum errors?
- Do adjustments have authorization, linkage, and trails instead of hiding history?
- Do tests verify actual data and effects across every write path?

Transaction integrity is ensured by binding permitted decisions to actual changes, preserving invariants across concurrency and failures, and providing sufficient evidence to detect and resolve any mismatched outcomes.
