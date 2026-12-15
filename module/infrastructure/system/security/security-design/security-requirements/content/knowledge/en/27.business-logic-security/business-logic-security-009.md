# Double spending defense — Specifying Double-Spending Prevention Requirements

## 1. What Business Risk Is Double Spending?

**Double spending** is when the same finite value or usage entitlement is spent more times or in larger quantities than permitted. This risk arises in internal wallets, loyalty points, prepaid balances, promo code entitlements, or consumable business resources.

For example, a wallet has 100 available units. Two distinct requests, each spending 80 units, are both processed against a snapshot balance of 100. If both are accepted, the system has permitted spending 160 units from a source holding only 100.

Double spending can stem from concurrent requests, retries after lost responses, rerun background jobs, duplicate messages, or recovery workflows that fail to reconcile with already-occurred outcomes. Actors with legitimate accounts can still trigger or exploit these situations.

In security requirements specification, the goal is to state clearly:

> Which value is protected, who is authorized to use it, what the consumption limits are, where spending is accepted, and what evidence proves no effects exceed authority or resources.

This lesson focuses on turning threat models into measurable requirements, architectural decisions, and test criteria. Examples use integer value units of a hypothetical system; they are not operational instructions for a specific financial product.

## 2. Distinguishing Issues Often Lumped Together

| Issue | Example | Control Required |
|---|---|---|
| One command resent | Client receives no response and resends payment for order A. | Idempotency and outcome receipts consistent with effects. |
| Two distinct commands competing for same source | Order A and order B both spend 80 from a wallet holding 100. | Check resources and commit consumption via appropriate atomic mechanism. |
| Same business obligation using a new key | Client swaps idempotency key yet pays for order A again. | Unique constraint by authoritative business identifier. |
| Redelivered message | Consumer receives the event recording the same spend multiple times. | Deduplicate processing at effect-creation point, bound to business transaction. |
| External outcome undetermined | External processor handled it but response dropped. | Hold unclear state, lookup, and reconcile before re-executing. |
| Incorrectly recorded value | Balance read from stale cache or top-up credited twice. | Authoritative data source and consistent value-posting rules. |

**Idempotency does not automatically prevent all double spending.** Two valid requests with two different keys can still contend for the same balance. Conversely, database transaction locks do not solve a command being resent after the initial transaction committed.

Requirements must cover both the uniqueness of business effects and the bounds of the consumed value source.

## 3. Contention Example and Invariants to Protect

### 3.1. Reading Balance Then Writing Later Can Fail

| Time | Thread A | Thread B |
|---|---|---|
| 1 | Reads available = 100. | |
| 2 | | Reads available = 100. |
| 3 | Checks 100 suffices for 80. | |
| 4 | | Checks 100 suffices for 80. |
| 5 | Accepts spend for order A. | |
| 6 | | Accepts spend for order B. |

If each thread overwrites the balance with 20 from the stale snapshot, the final balance may remain non-negative while history contains two 80-unit spends. If both merely subtract without guarding sufficient funds, the balance can go negative.

Therefore, requiring "non-negative final balance" is insufficient. Simultaneously verify total accepted value and consistency with the recording ledger.

### 3.2. Choosing an Explicit Value Model

In a no-overdraft wallet example:

~~~text
B = recorded balance
R = total value held for unsettled commitments
A = available balance = B - R

B >= 0
R >= 0
A >= 0
~~~

Transformations for an amount x:

| Action | Change to B | Change to R | Effect on A |
|---|---:|---:|---|
| Hold x | 0 | +x | Decreases by x. |
| Settle held amount x | -x | -x | Unchanged relative to right before settlement. |
| Release held amount x | 0 | -x | Increases by x. |
| Valid credit x | +x | 0 | Increases by x. |

Never both deduct balance upon holding and deduct again in the same way upon settlement unless the model defines it so. Field names must reflect semantics; an ambiguous "balance" can cause components to apply conflicting formulas.

### 3.3. Minimum Invariants Set

1. Available balance is non-negative across all committed business states of a wallet in the no-overdraft model.
2. Total holds must match active holds per the chosen model.
3. Each spend effect has a business identifier and never exceeds the permitted count or amount for that identifier.
4. Each hold is settled or released only via permitted transitions.
5. Recording balances, ledger entries, holds, and deduplication receipts must leave no rule-breaking partial state.
6. Amount, value unit, source wallet, beneficiary, and business obligation must be established from authoritative data.
7. The user or service creating a spend must be authorized on the value source and within exact tenant scope.
8. Undetermined outcomes must never be assumed unspent to re-grant usage of the same value.

If business rules permit overdrafts, replace the first rule with an approved credit limit and explicit conditions. Never omit the invariant merely because an account type follows a different policy.

## 4. Identifying Commands, Obligations, and Holds

A system must distinguish at least these identifiers:

| Identifier | Meaning | Role in Preventing Double Spending |
|---|---|---|
| command_id or idempotency key | One command from caller and its retries. | Identifies the same command already processed. |
| business_reference | Business obligation, such as the permitted payment for an order. | Prevents swapping technical keys to recreate the same obligation. |
| reservation_id | Hold on a specific value source. | Binds settlement, release, and expiration. |
| execution_id | One logical execution intent, especially with external systems. | Links dispatches, retries, and outcomes to the same intent. |
| ledger_entry or posting_group | Record or posting group of a recorded effect. | Enables reconciliation and appropriate unique constraints. |

Identifier scopes must include tenant and business type where needed. Never assume a client-sent string is authorized to reference any wallet or order.

In the example, each order permits only one wallet payment. If a product allows split payments, `business_reference` must represent each permitted portion and the sum of portions must remain bounded by the root obligation. Never apply a "one order, one spend" rule to a business allowing partial splits without analysis.

Monetary amounts should use exact representations in defined minor units or decimal types with explicit rules. Do not assume all currencies share the same number of decimal places. Negative values, zero, overflow, wrong units, or out-of-policy rounding must be handled prior to accepting a spend.

## 5. Spend Decision Points Must Be Atomic

### 5.1. Eligibility and Consumption Must Belong to One Decision

The system must ensure that at the spend-commitment acceptance point:

- The value source exists, belongs to the exact tenant, and the subject is authorized.
- The requested value is valid and matches the business obligation.
- Available funds suffice after accounting for relevant holds.
- No duplicate commitment exceeding permitted counts exists for the same obligation.
- Resource mutations and effect recordings commit consistently.

Designs may use conditional updates, data locks, version control, appropriate isolation levels, or per-source serialization. Safety cannot be proved merely by stating "transactions were used"; specify which conditions are protected against concurrent transactions.

If conflicts occur or transactions must retry, retries must re-read and re-evaluate authoritative data. Never reuse a "sufficient funds" conclusion from a previous attempt.

### 5.2. Pseudocode for Accepting a Hold

~~~text
within a transaction unit protecting the invariants:
  establish tenant, subject, and permissions from trusted context
  identify authoritative source wallet and business obligation

  if same command already exists:
    verify payload matches and permission to read current result
    return receipt, create no new hold
  else:
    verify obligation has no duplicate commitment
    verify available balance at decision point
    increase held value if and only if available funds suffice
    record hold and obligation linkage
    record command receipt and mandatory audit
    record next-step processing intent if needed

commit all changes or reject the hold
~~~

This is a semantic description, not a library API. Depending on the storage model, permissions and obligations may require dedicated verification mechanisms; consistency assumptions must be stated explicitly.

In an internal value transfer, debiting the source and crediting the destination also require an atomic contract or proven consistent intermediate mechanism. Never report completion when only one side was posted.

### 5.3. Ledgers Support Verification But Do Not Replace All Guards

A ledger records value-change history. In an internal transfer model within one value unit, a posting group may debit source by x and credit destination by x, summing to zero.

Two duplicate transfers can each balance on their own. Thus, ledger balance alone does not prove absence of double spending. Resource limits, effect identifiers, and business constraints remain necessary.

If storing both aggregate balances and ledgers, requirements must define which data is authoritative, how consistent updates occur, and how discrepancies are detected. Never rely solely on caches or potentially lagged replicas to authorize spending.

## 6. Reservations, Settlement, and Release

A hold separates "value earmarked for work" from "settled outcome." In the example, each hold settles in full once; partial settlements are not yet supported.

### 6.1. Illustrative State Model

~~~mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> CAPTURED: internal settlement
    RESERVED --> RELEASED: cancel before execution
    RESERVED --> EXPIRED: expire before execution
    RESERVED --> IN_FLIGHT: accept external execution
    IN_FLIGHT --> CAPTURED: confirm success
    IN_FLIGHT --> RELEASED: confirm no effect created
    IN_FLIGHT --> RECONCILING: outcome unclear
    RECONCILING --> CAPTURED: reconciliation succeeded
    RECONCILING --> RELEASED: reconciliation showed no effect
~~~

`CAPTURED`, `RELEASED`, and `EXPIRED` terminate the hold lifecycle in this example. Returning value after `CAPTURED` is a new business operation with its own identifier and permissions, rather than reverting the hold back to `RESERVED` for reuse.

### 6.2. Contention Between Settlement and Release

If one worker settles while another releases the same hold, only one transition may commit per current guards.

- If settlement wins, release must not add funds back to available balance.
- If pre-execution release wins, settlement must not consume the terminated hold.
- Once `IN_FLIGHT` or `RECONCILING`, the hold must not auto-release via the `RESERVED` stage expiration timer.

Hold expiration is not proof an external action did not happen. Releasing while outcomes remain unknown can allow a user to reuse value while the prior execution succeeded.

### 6.3. Timing and Permissions on Holds

For example, `RESERVED` has a 30-minute limit per authoritative server time. Expiration checks must evaluate alongside state when committing transitions; clients must not extend deadlines.

Holds must bind to wallet, value unit, amount, and business obligation. Knowing `reservation_id` is insufficient to settle or release. The system must verify action permissions and object linkage, including for background tasks.

## 7. Retries and Unclear Outcomes at System Boundaries

### 7.1. Idempotency Must Accompany Effects

In the example, deduplication receipts are kept at least 24 hours from command acceptance. Same tenant, command scope, key, and content must map to the same committed outcome; same key with different content must be rejected per contract.

Receipts must record consistently with holds or spends. If a spend committed without saving the receipt, a retry can be misread as a new command.

After the retention window, a missing receipt does not grant authority to re-execute the obligation. State guards, business identifiers, and history constraints must continue protecting spending limits.

An obligation released prior to execution may be retried if policy permits. However, it must be proven that the prior attempt can no longer produce effects, no overlapping commitments exist, and total settlement for the obligation never exceeds permitted amounts.

### 7.2. Internal Intent and External Effects

Writing an execution intent in the local transaction avoids losing work between data updates and message dispatch. Intent delivery mechanisms such as outboxes can still redeliver messages.

Receivers must use the same `execution_id` and appropriate deduplication contracts. When calling externally, define:

- Whether the external party supports deduplication identifiers, their scope, and retention window.
- Whether outcomes can be queried via recorded identifiers.
- Which errors prove no effect occurred versus merely indicating no response received.
- When retries are allowed, with which identifiers, and within what bounds.
- Who handles conflicting or prolonged unclear outcomes.

Never mint a new `execution_id` merely because a prior call timed out. Without ways to prevent or detect duplicate external effects, the design lacks basis to claim zero double spending at that boundary.

### 7.3. Outcome Evidence Must Be Verified

A success callback must have a verifiable source, link to the exact `execution_id`, and match obligation, amount, value unit, and recipient per contract.

Never use a client-submitted "success" field as the basis for debiting, crediting, or settling. Likewise, a duplicate top-up event must not mint extra available balance merely because a message delivered twice.

Duplicate or late messages must be handled without producing extra effects. A stale event must not revert `CAPTURED` back to `RESERVED` or release a settled item.

## 8. Multiple Writers, Locks, and Network Partitions

An in-process lock coordinates only threads in that process. It does not protect when multiple replicas, workers, or deployment regions write to the value source.

Even distributed locks require analyzing expiration: an old owner may keep running after a new owner acquired the lock. Logging "lock acquired" does not prove two writers are not competing at commit time.

Requirements should constrain outcomes:

- Every spend path passes through the authoritative decision mechanism for the value source.
- Old writers or writers lacking current ownership cannot commit invariant-breaking effects.
- Concurrency and uniqueness controls remain effective across worker swaps, failovers, or retries.
- Loss of resource verification capability must not let independent sides each allow spending the entire balance.

Designs may use version conditions or ownership sequence tokens verified at write time, alongside other coordination mechanisms. Test rejection of stale writers after ownership changes.

If business rules permit offline spending or independent multi-site operation, design finite spend-budget allocations, aggregate cap rules, and separate reconciliation. Never apply promises of a single-authority online wallet to that model without additional requirements.

When unable to decide safely, return a temporary or unclear status per contract. Failing safe protects value yet impacts availability; measure and manage both requirements, never recording a rejection as a succeeded payment.

## 9. Sample Double-Spending Prevention Requirements

### SR-DS-001 — Disallow Spending Beyond Available Source

For no-overdraft wallets, each new hold or spend decision must ensure post-commit available balance is non-negative, using authoritative data and accounting for all active holds.

Checking sufficient value and recording consumption must be protected against competing commands. Never rely solely on cache reads or stale snapshots.

Acceptance evidence: wallet has `B = 100`, `R = 0`; two distinct commands for two distinct obligations both request holding 80. At most one hold of 80 is accepted; neither total holds of 160 nor two 80-unit spends occur from that source.

### SR-DS-002 — Authoritative Permission Scope and Content

Each command must check permissions on source wallet, tenant, action, and business obligation. Users must not swap wallets, value units, quantities, or recipients to expand rights via self-declared input.

Values must have exact representation, bounds, and normalization rules. Reject negative values, wrong units, out-of-range amounts, or obligation mismatches.

Evidence includes cross-tenant subjects, non-owner subjects, altered amounts, wrong units, and numeric boundaries. Zero holds or balance changes occur for rejected commands.

### SR-DS-003 — Command Deduplication and Obligation Binding

For at least 24 hours, the same command and content map to one receipt and logical effect. Same key with different content is rejected; reading stored outcomes still obeys current permissions.

Swapping keys must not create overlapping commitments or over-settlement for the same obligation. In the example where each order permits one wallet payment, two successful payment outcomes must not exist for that payment.

Evidence must include retries after lost response, concurrent sends with same key, same key different content, and same obligation with different keys. When receipts expire, business guards must still prevent unauthorized second effects.

### SR-DS-004 — Consistency of Balances, Holds, and Ledger

Every committed hold, settlement, release, or credit must update related data consistently. Failures between steps must not leave altered balances without corresponding effects, or ledger entries written without protecting available funds.

For internal transfers in the same value unit, source debit and destination credit must obey the chosen consistency contract. Never report completion when only one side is recorded.

Evidence includes fault injection pre-commit, post-commit, and pre-response. Reconciliation must prove balance, hold, and effect equations hold, rather than checking response codes alone.

### SR-DS-005 — Hold Lifecycle Preventing Duplicate Settlement and Release

Holds must have explicit state, amount, value unit, source wallet, obligation, and ID. In a single full-settlement model, the same hold must not be both `CAPTURED` and released to increase available funds.

`RESERVED` expires after 30 minutes if not moved to external execution. Settlement, cancellation, and expiration must check current state via concurrency-safe mechanisms.

`IN_FLIGHT` or `RECONCILING` must not auto-release merely because `RESERVED` duration elapsed. Moving from these states to `RELEASED` requires no-effect evidence per contract.

### SR-DS-006 — No Re-Execution While Outcome Is Undetermined

Timeouts, dropped connections, or missing callbacks must be classified by evidence. If inconclusive, keep `execution_id` and hold in appropriate state for reconciliation rather than re-granting value as if uncommitted.

In the example, objects in `RECONCILING` over five minutes must trigger an alert within the next 60 seconds. This monitoring threshold does not automatically become a release condition.

When resending externally, adhere to deduplication and lookup capabilities of that boundary. Evidence must simulate external success with lost response, followed by late outcome arrival.

### SR-DS-007 — Audit, Reconciliation, and Safe Recovery

Each accepted decision must have evidence of tenant, subject, value source, obligation, command, hold or execution attempt, amount, unit, and before/after state.

Discrepancies among balances, holds, ledger, and external outcomes must be detected via scheduled reconciliation. In the example profile, automated reconciliation runs at least daily and after every data restore before reopening spend paths.

Corrections must create authorized, traceable adjustment operations; never delete spends or directly edit balances to hide discrepancies. Disallow new writes after recovery until assessing external effects that may have occurred yet are missing from restored data.

## 10. Test Matrix and Acceptance Evidence

| Scenario | How to Set Up Condition | Outcome to Prove |
|---|---|---|
| Two distinct obligations compete for balance | Wallet has 100; two concurrent commands request holding 80 with different keys. | At most one hold accepted; resources and ledger consistent. |
| Many competing commands | 20 commands for distinct obligations all request holding 80 from wallet with 100. | Total commitments do not exceed 100; clear rejection or conflict outcomes. |
| Resend same command | Drop response after commit; resend same key and payload. | Creates no second hold, spend, or intent. |
| Swap key for same obligation | Send different keys for the same permitted payment. | Creates no overlapping commitments or double settlement. |
| Payload mismatch | Reuse key but change amount or source wallet. | Reject conflict; does not reuse wrong-content outcome. |
| Lifecycle contention | Settle, release, and expire race on one hold. | Only valid path commits; never both deduct spend and return available funds. |
| Partial fault injection | Halt processing between write steps or right after commit. | No contradictory balance, ledger, hold, or receipt. |
| Unclear external execution | External succeeds, response drops, callback arrives late. | No premature release; no new `execution_id` minted to spend again. |
| Duplicate events | Redeliver spend confirmation or value top-up. | No extra debit or credit for the same effect. |
| Stale writer continues | Shift processing ownership while old owner remains active. | Old owner fails to commit past guards at authoritative source. |
| Stale backup restore | Restore backup missing an external effect that already occurred. | Reconcile before reopening spends; never re-grant already-consumed value. |

Example core test case:

~~~gherkin
Feature: Two distinct commands cannot jointly consume beyond available balance

  Scenario: Two holds compete on a no-overdraft wallet
    Given tenant A's wallet has recorded balance 100 and total holds 0
    And obligations X and Y are valid and distinct
    And each obligation requests holding 80 with its own command key
    When both commands execute concurrently at the availability check
    Then at most one hold of 80 commits
    And available balance is non-negative
    And total holds match aggregate data
    And no two 80-unit spend effects exist from that initial source
    And each command outcome and audit trail can be reconciled
~~~

Tests must control or observe contention between resource checks and commits. Running sequentially and observing correct results does not prove safety under concurrency.

Test across multi-writer or multi-replica configurations when that matches the deployment model. A test relying solely on single-process locks is insufficient evidence for multi-writer systems.

Evidence should include configuration, execution schedules, relevant identifiers, before/after data, transaction outcomes, and messages. Timeouts or lost responses must be reconciled before concluding actual effect counts.

## 11. Logging, Reconciliation, and Investigation

Counting HTTP success codes does not accurately reflect spend counts. Distinguish commands received, commands committed, intents emitted, effects confirmed, and outcomes undetermined.

Useful signals include:

- Conflicts or rejections due to insufficient available balance.
- Receipt-matching retries and payload conflicts.
- Unusually many commands or execution IDs for one obligation.
- Overdue holds, prolonged `IN_FLIGHT`, and unresolved `RECONCILING`.
- Discrepancies among aggregate balance, ledger, and holds.
- Postings or external confirmations unlinked to stored intents.
- Attempts to settle released holds or release settled holds.

A single conflict does not prove a malicious actor; buggy clients or retries can produce them too. Retain enough context for investigation without logging tokens, passwords, or unnecessary personal data.

Reconciliation must verify invariants per value source and unit. Never sum across multiple currencies to check balance without corresponding conversion models and entries.

When discrepancies appear, define suspension scope, decision authority, and adjustment methods. Refunds or compensating credits are new effects that can repeat; they too need identifiers, permissions, and concurrency controls.

## 12. Common Specification Pitfalls

| Insufficient Statement | Problem | How to Clarify |
|---|---|---|
| "Disallow negative balances." | Balance may be overwritten while history holds two spends. | Verify total commitments, ledger, and available source together. |
| "Idempotency key prevents double spending." | Two different keys still compete for the same balance or obligation. | Add resource guards and business constraints. |
| "Used transactions." | Unclear whether reads and writes are protected from concurrency. | Describe decision point and prove via concurrency tests. |
| "Balanced ledger suffices." | Two duplicate transfers can each balance individually. | Verify uniqueness and source limits for each effect. |
| "Service-level locks keep everywhere safe." | Other replicas or workers may bypass that lock. | Specify commit authority at authoritative source. |
| "Timeout returns held funds." | External party may have succeeded. | Hold unclear state and reconcile before releasing. |
| "Lock expired so old worker definitely stopped." | Old owner may continue running. | Block commits from old owners at effect-creation point. |
| "Success callback means record it." | May be wrong source, duplicate, or mismatched transaction. | Verify evidence and execution-intent linkage. |
| "Backup restored so wallet can reopen immediately." | Old data may miss external spends that already occurred. | Reconcile and assess spend eligibility before allowing new writes. |
| "Refunding means resetting balance to prior value." | Loses history and risks multiple refunds. | Create adjustment operation with its own ID and guards. |

## 13. Traceability and Maintaining Requirements Across the Lifecycle

During business analysis, identify value sources, units, usage rights, limits, and permitted consumption counts. For loyalty points or promo codes, clarify "once" scope: per user, campaign, order, or entire code.

During threat modeling, include concurrent commands, key swapping, event replay, premature release, stale writers, and recovery from stale data. Link each risk to its invariant and evidence.

During design, attach SR-DS-001 to the resource decision mechanism, SR-DS-003 to receipts and obligations, SR-DS-004 to commit units, SR-DS-005 to hold lifecycles, and SR-DS-006 to external system boundaries.

During development and acceptance, test happy paths alongside contention and partial failures. During operations, monitor discrepancies and unclear outcomes; changes to writer counts, deduplication windows, holding methods, or execution providers must be re-evaluated.

Practice exercise: a platform has 100 available loyalty points, two orders both want to spend 80 points, and a point-refund command may be resent. Write invariants, business identifiers, acceptance conditions, point-hold lifecycle, and timeout handling. For each requirement, state the mitigated risk, architectural enforcement point, and data to re-read to prove no duplicate consumption or point refunds occurred.
