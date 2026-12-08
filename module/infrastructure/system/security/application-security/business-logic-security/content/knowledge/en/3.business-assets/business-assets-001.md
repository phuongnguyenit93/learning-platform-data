# Money and Monetary Balances

## 1. Money Is a Business Asset, Not Just a Numeric Field

In the **Business Assets** chapter of the **Business Logic Security** module, money and monetary balances are a group of assets that must be clearly modeled before designing APIs. A flaw that does not leak data can still cause direct damage: crediting funds twice, spending beyond the balance, refunding beyond entitlement, or transferring money from a wallet outside the actor's authorization.

A field like `balance = 1000000` fails to answer:

- Which currency is this and what unit is being used?
- Is the amount already posted to the ledger or only pending confirmation?
- How much is already held for other transactions?
- Which subject has the right to use it?
- Which transactions make up the balance?
- If two requests attempt to spend money concurrently, how does the system enforce the limit?

**Protecting monetary assets** means protecting the entitlements and obligations represented by money, along with the conditions under which money is credited, held, debited, transferred, refunded, or adjusted. Protecting a numeric value is insufficient if the paths that mutate that value still allow creating entitlements in violation of policy.

After this lesson, you should be able to:

- Distinguish between posted balance, holds, available funds, and pending credits.
- Represent money accurately together with its currency unit.
- Write invariants for transfers, holds, hold captures, and refunds.
- Identify risks of race conditions, duplicate recording, object-level authorization flaws, and trusting client-side data.
- Determine the evidence to store for testing, reconciliation, and explaining balances.

## 2. Identifying the Exact Type of Asset Being Protected

A commercial system may have multiple quantities that look like money but carry different meanings.

| Quantity | Business Meaning | Should Not Be Assumed To Be |
| --- | --- | --- |
| Wallet balance | Monetary entitlement or obligation recorded by the system for the wallet owner | Funds immediately spendable in every case |
| Available funds | Portion permitted for use under current policy | The entire displayed balance |
| Authorized payment | The payment provider has granted authorization or reserved a limit under the integration contract | Funds already collected and irreversible |
| Captured amount | The transaction has been recorded at the capture step per the payment system | Final settled funds or free from refund/dispute risk |
| Pending credit | A deposit or receivable not yet eligible for posting | A guaranteed funding source for new spending |
| Promotional credit limit | Campaign usage entitlement, potentially restricted by purpose | Transferable or withdrawable cash |
| Refundable amount | Refund entitlement arising from a transaction and relevant policy | Original price or the entire amount ever paid |

Status names may vary across providers. The integration must clearly define which events permit ledger posting, which only update pending states, and which conditions may still trigger adjustments.

For example, a browser return URL containing `status=success` is not sufficient evidence to credit a wallet. The authoritative source must be a verified response or event per the integration contract, or an authoritative query result. Verifying the sender still requires matching the exact transaction, provider account, recipient, amount, and currency.

### 2.1. In-Application Balances Are Not Identical to External Funds

A wallet balance is an entitlement record within the system. Actual money may reside in one or more external accounts or providers. Both sides must be reconciled, but they should not be collapsed into a single field.

Similarly, a promotional balance account and a withdrawable balance account may both use VND as the unit yet carry different usage rights. If you simply add them together and allow full withdrawal, the system may turn a conditional promotion into withdrawable cash.

Funding source classification, permitted purposes, and order of consumption must be explicitly defined if the product supports these balance types.

## 3. Minimal Model: Posted, Held, and Available

Consider a wallet that does not allow users to overspend and holds only one currency per balance account.

Let:

- `B`: posted balance, consisting of effective credits and debits in the internal ledger.
- `H`: total active holds in authoritative storage, neither captured nor released.
- `A`: available amount for creating new spends or holds.
- `P`: pending credits, not yet included in `B`.

In this model:

~~~text
A = B - H
~~~

Pending `P` is not automatically added to `A`. If the product allows advancing part of a pending amount, that is a separate credit policy requiring its own limits and accounting treatment.

Example:

| Wallet State | Posted B | Held H | Available A | Pending Credit P |
| --- | ---: | ---: | ---: | ---: |
| Initial | 1.000.000 | 0 | 1.000.000 | 0 |
| Hold funds for order | 1.000.000 | 300.000 | 700.000 | 0 |
| Unconfirmed deposit arrives | 1.000.000 | 300.000 | 700.000 | 500.000 |
| Capture 300.000 hold | 700.000 | 0 | 700.000 | 500.000 |
| Deposit becomes eligible for posting | 1.200.000 | 0 | 1.200.000 | 0 |

At the hold capture step, the posted balance decreases and the hold also decreases. Available funds do not decrease a second time, because that portion was already excluded from available funds when the hold was created.

### 3.1. Invariants of the No-Overdraft Model

For normal operations in the model under consideration:

~~~text
H >= 0
B >= H
A = B - H
new_spend > 0
new_spend <= A
~~~

If `A` is stored as a separate column, it must be kept consistent with `B` and `H` within the same update mechanism. Storing all three quantities while letting separate services independently modify one column easily introduces discrepancies.

Do not apply the rule “every balance is always non-negative” to every product. Forced external refunds, disputes, or adjustments can appear after funds have already been spent. A practical system must truthfully represent a debt or deficit state by design while blocking further spending if policy requires it. Refusing to record a financial event that actually occurred just to keep a balance looking clean compromises ledger integrity.

This lesson uses the no-overdraft model for normal spending flows. Exceptions, credit, and debt handling require dedicated policies.

## 4. Money Must Accompany Currency, Unit, and Rounding Rules

### 4.1. An Integer Alone Does Not Carry Monetary Meaning

The value `10000` could mean 10,000 VND or 100 major currency units if the system uses hundredths of a unit. If two services interpret it differently, transactions can be off by one or more orders of magnitude.

A money object should contain at least:

~~~text
Money {
    currency
    minorUnits
}
~~~

`minorUnits` is an integer in the smallest unit agreed upon by the product and integrations for that currency. You must verify the conventions of each integration interface; do not assume all APIs use the same convention.

In this lesson's examples:

- VND is represented in dong.
- USD is represented in cents.
- 1,200,000 VND has `minorUnits = 1200000`.
- 12.34 USD has `minorUnits = 1234`.

This is an illustrative set of currencies for the application, not a complete rulebook for all currencies or providers.

### 4.2. Do Not Use Floating-Point Numbers for Monetary Decisions

`float` and `double` do not accurately represent all decimal fractions. They should not be used to compare limits, add money, or calculate refund entitlements.

In Java, you can choose:

- Integers in minor units, with overflow checks on addition, subtraction, and negation.
- `BigDecimal` with defined scale, precision, and rounding mode.

Do not construct a `BigDecimal` from a `double` value that has already lost precision and treat it as original monetary data. When receiving decimal input, process it from an exact decimal representation per the API contract.

### 4.3. Rounding Is Part of Business Rules

Suppose you need to allocate 10,000 VND across three order lines in equal shares. You cannot assign 3,333.33 VND to each line in an integer-dong VND model. A deterministic allocation method might assign 3,333, 3,333, and 3,334 VND.

What matters is:

~~~text
sum of allocated parts = total amount to allocate
~~~

You must define which line receives the remainder and persist the finalized result. For partial refunds, use the allocated entitlement and the already-refunded portion rather than independently recalculating and rounding favorably each time.

The total refunded across multiple small payouts must not exceed the total refund entitlement merely due to rounding discrepancies.

### 4.4. Do Not Add Different Currencies Directly

Currency conversion requires a quote or exchange rate, conversion direction, fees, expiration, and rounding rules. The result must persist the basis used.

Do not check balance conservation by adding “100 USD + 2,000,000 VND”. In a multi-currency ledger model, entries must be balanced per currency alongside corresponding conversion accounts. Post-conversion economic value is a different problem from integer addition within the same currency.

## 5. Transaction Ledger Explains How Balances Are Formed

If only the current balance is stored, when a discrepancy is detected it is difficult to tell where the money came from or at which step it was lost. A structured transaction history is needed, commonly called a **ledger** or journal.

A ledger entry should link:

- Tenant, account, and currency.
- Business transaction and effect type.
- Amount, credit or debit direction.
- Server-determined recording timestamp.
- Origin source and external reference if applicable.
- Related decision, hold, or original transaction.
- Correlation ID and deduplication information.

The current balance can be an aggregated value updated in the same transaction as the ledger, or a projection built from the ledger. The design must clearly define what is authoritative data and what is merely a read replica.

An asynchronously updated projection may be suitable for display, but a lagging replica must not independently authorize spending. If a projection is used as the basis for authorizing a spend, it must participate in a consistency mechanism that enforces the limit at the write site.

### 5.1. Sub-Ledger Example for Internal Transfers

In the illustrative model, signed numbers represent the balance change of each account in the sub-ledger. This is a technical representation, not a complete guide to accounting charts of accounts.

Transferring 120,000 VND from wallet A to wallet B, with a 5,000 VND fee paid by A:

| Account | Balance Change |
| --- | ---: |
| Wallet A | -125.000 VND |
| Wallet B | +120.000 VND |
| Fee ledger account | +5.000 VND |
| Total within internal transaction scope | 0 VND |

The ledger entries must either all exist or all not exist. Do not debit A successfully and treat crediting B as an optional step.

For deposits and withdrawals, corresponding contra accounts or external flow references are required. One cannot conclude that the sum of all customer balances is always invariant: deposits, withdrawals, fees, and valid adjustments change that total. Conservation rules must apply within **the defined ledger scope and transaction type**, with all counterparty sides fully recorded.

### 5.2. Correcting Errors via Referenced Adjustments

Normal business operations should not modify or delete posted entries to alter history. An error must be handled via an authoritative reversal or adjustment transaction referencing the original transaction.

Recording a reversal transaction must also be unique and bounded. If the same transaction is reversed twice, the system can still create or lose money even though all historical entries are preserved.

Balance adjustment permissions must be controlled by object, amount, and approval workflow; do not turn this into a “set new balance” API for arbitrary users or staff.

## 6. Logic Attack Vectors Against Money and Balances

| Vulnerability | Possible Outcome | Missing Rule |
| --- | --- | --- |
| Trusting client-submitted totals or prices | Paying less while receiving full entitlements or over-crediting | Prices and entitlements must be server-determined |
| Trusting `walletId` without authorization checks | Spending or transferring from another account | Object-level and tenant authorization |
| Allowing negative amounts in spend commands | Subtracting a negative amount becomes adding funds | Value domain validation per command type |
| Separate read-check and write steps | Two requests spend the same balance concurrently | Atomic hold or debit |
| Crediting per webhook received | One external transaction is credited multiple times | Uniqueness of business effect |
| Releasing a hold twice | Increasing available funds beyond actual funds | Single state transition for holds |
| Releasing and capturing the same hold concurrently | Entitlement is granted while funds remain available | Contention control on the same hold and budget |
| Refunding by original price, ignoring discounts | Refunding more than what was paid | Reliable allocation and refund budget |
| Using balance cache to authorize spending | Allowing spend based on stale data | Authoritative source with appropriate consistency |
| Treating every later event as newer | Rolling back state or reapplying effects | State transition conditions and deduplication |

A non-negative balance is not sufficient proof of safety. If a user is credited 500,000 VND without valid basis and then spends it, every balance may still remain positive. Both **entitlement creation sources** and **entitlement consumption paths** must be controlled.

## 7. Holds: Separating Spend Authorization from Final Debit

Holds are useful when funds need to be reserved for an operation that cannot complete immediately, such as order confirmation or dispatching a command to an external system.

A hold should include:

~~~text
holdId
tenantId
accountId
currency
amountMinor
businessOperationId
state
expiresAt
~~~

The amount and account of a hold must not be mutated arbitrarily upon capture. If changes are needed, a process to increase, decrease, or recreate the hold with budget checks must be used.

### 7.1. Creating a Hold

For a new hold amount `h`:

~~~text
h > 0
h <= B - H

B' = B
H' = H + h
A' = A - h
~~~

Checking and incrementing `H` must be atomic. Example of a conditional update in PostgreSQL:

~~~sql
UPDATE wallet_balance
SET held_minor = held_minor + :amount_minor
WHERE tenant_id = :tenant_id
  AND account_id = :account_id
  AND currency = :currency
  AND state = 'ACTIVE'
  AND :amount_minor > 0
  AND :amount_minor <= posted_minor - held_minor;
~~~

Proceed only if the updated row count equals 1. The placeholders represent bound parameters, not SQL string concatenation.

The hold record and the `held_minor` total update must reside in the same transaction. Appropriate unique constraints on business intent prevent retries from creating multiple holds for the same command. The balance key must include the exact tenant, account, and currency.

### 7.2. Capturing a Hold

Example of capturing the full hold `h` for payment:

~~~text
B' = B - h
H' = H - h
A' = A
~~~

The hold transitions from `ACTIVE` to `CAPTURED` in the same transaction as the debit and related internal ledger entries.

Do not read `h` from the capture request. It must be loaded from the authoritatively stored hold while verifying the subject, account, currency, transaction, and state.

If partial capture is supported, you must track the remaining held amount, total captured, and total released. A simple two-state model is insufficient for that scenario.

### 7.3. Releasing a Hold

When canceling under valid conditions:

~~~text
B' = B
H' = H - h
A' = A + h
~~~

The hold transitions from `ACTIVE` to `RELEASED`. Expiration jobs and capture flows must contend on the same state: only one state transition may win.

Expiration time passing does not automatically remove a hold from the stored total. If a `held_minor` counter is used, there must be a consistent release operation. Deleting a record via TTL without updating the total can lock funds in the wallet indefinitely or desynchronize the two data sources.

Do not release automatically merely due to a response timeout when the external effect may have already occurred. You must distinguish between a hold whose command has not been sent and a hold backing a command with an unknown outcome.

## 8. Atomic Transfers and Concurrency Control

### 8.1. Double-Spend Example on the Same Balance

Wallet A has 1,000,000 VND available. Two requests simultaneously transfer 700,000 VND:

~~~text
Request 1 reads available: 1,000,000
Request 2 reads available: 1,000,000
Request 1 concludes sufficient funds
Request 2 concludes sufficient funds
~~~

If each request writes based on the data it read, the system may produce a negative balance or lose an update on the source side while both destination sides get credited.

Simply adding a transaction annotation does not automatically enforce business conditions. A mechanism to prevent or detect contention on shared data is needed, such as row locking, conditional updates, optimistic locking, or an appropriate isolation level with retry.

### 8.2. Boundaries of Internal Transfers

If both accounts and the ledger reside in the same database supporting appropriate transactions, an illustrative flow is:

1. Identify the actor from the authenticated context; check spend permission on the source account and receive eligibility on the destination account.
2. Determine amount, currency, and fees from verified data; disallow changing source or recipient after approval while reusing the old decision.
3. Claim exclusive processing rights for the transfer intent.
4. Lock or conditionally update balance records in a consistent order.
5. Check available funds, account status, and relevant limits.
6. Debit source, credit destination, and record fees along with ledger entries.
7. Save replay-protection results and outbox events in the same transaction.
8. Commit before announcing success.

When locking multiple accounts, a consistent lock ordering is needed to reduce deadlocks. If deadlocks or version conflicts occur, bounded retries must preserve the original intent and deduplication mechanism.

Do not rely on `synchronized` within a single JVM as the sole protection for balances if the system has multiple instances, background jobs, or other direct write paths.

### 8.3. When Transferring to an External System

A local transaction cannot roll back a command already executed at an external provider. Typically, you need to hold funds, create an internal order, write to an outbox, process the result, and reconcile.

If the external command outcome is unknown, keep an appropriate pending state and use a stable transaction ID to query or retry per the provider contract. Do not treat a timeout as definitive proof of failure and allow the user to spend the full amount again.

## 9. Java Illustration: Accurate Money Representation

The snippet below illustrates a minimal money type for an application supporting only VND and USD. This is not a complete currency library or a standalone transfer service.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum CurrencyUnit {
    VND(0),
    USD(2);

    private final int scale;

    CurrencyUnit(int scale) {
        this.scale = scale;
    }

    int scale() {
        return scale;
    }
}

record Money(CurrencyUnit currency, long minorUnits) {
    Money {
        Objects.requireNonNull(currency, "currency");
    }

    static Money parseExact(CurrencyUnit currency, String decimalText) {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(decimalText, "decimalText");

        long units = new BigDecimal(decimalText)
                .setScale(currency.scale(), RoundingMode.UNNECESSARY)
                .movePointRight(currency.scale())
                .longValueExact();

        return new Money(currency, units);
    }

    Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(
                currency,
                Math.addExact(minorUnits, other.minorUnits));
    }

    Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(
                currency,
                Math.subtractExact(minorUnits, other.minorUnits));
    }

    void requirePositive() {
        if (minorUnits <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (currency != other.currency) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

Rationale behind these choices:

- `parseExact` does not silently round amounts exceeding supported precision. Input that cannot be represented exactly or exceeds `long` range is rejected.
- `Math.addExact` and `Math.subtractExact` detect overflow instead of silently wrapping around.
- A `Money` instance can hold a negative value to represent differences in this model; new spend, hold, or refund commands must invoke positive-amount validation at the business boundary.
- Adding or subtracting different currencies is rejected.
- Scale is declared for the supported currency set; provider conventions must still be verified during integration.

The API layer also needs to enforce input length and format limits per contract, map errors to appropriate responses, and check business limits. A valid numeric string does not prove the caller has the right to spend that amount.

This snippet only addresses representation and arithmetic. It does not provide transactions, authorization, ledgers, balance locking, or idempotency. Do not read a balance into Java, check it with `Money` objects, and write it back while omitting storage-level concurrency control.

## 10. Preventing Duplicate Recording at the Right Business Level

### 10.1. Duplicate Requests and Duplicate Transactions Are Not Identical

Idempotency keys help handle retries of the same request. The key scope should be bound to the tenant, authoritative subject or caller, operation type, and payload fingerprint.

Same key with different amount, source, destination, or currency must be handled as a conflict. Same key and same payload must return the stored result or in-progress status per the API contract.

However, callers can generate new keys. Therefore, additional business constraints are needed, for example:

- A transfer command creates only one group of financial postings.
- A hold cannot be captured or released beyond its amount.
- An external deposit transaction is credited only according to the valid effect of that transaction.
- Total refunds for an original transaction cannot exceed the remaining refund entitlement.

### 10.2. Event ID Is Not Always a Complete Deduplication Key for Crediting

The same external transaction may emit multiple events with different IDs. Deduplicating solely by event ID can still credit funds multiple times if each event is interpreted as a credit.

You must understand event types and constrain effects by the provider's business transaction identifier, effect type, integration account, and relevant scope. A single transaction may also have distinct valid effects such as capture, refund, and adjustment; do not collapse them into one event and ignore all subsequent changes.

Sender or signature verification, data matching, and state transition decisions must go together. A properly authenticated webhook referencing the wrong amount or wrong recipient must not automatically create balance.

### 10.3. Deduplication Markers Must Share the Same Boundary as the Effect

If you mark an event as processed first and the process crashes before crediting, the system may miss the credit. If you credit first and crash before marking, a retry may credit again.

Within a local transaction, the deduplication marker, balance update, and ledger entries must be committed together. If the effect is external, an appropriate idempotency contract or reconciliation is required; you cannot rely solely on a flag in a local database.

## 11. Refunds and Adjustments Are Also Asset-Mutating Paths

Refunds are often treated as a support workflow, yet they can cause money to leave the system or increase spending entitlement in a wallet. Therefore, they require the same level of control as payment flows.

For an original transaction in the same currency, let:

- `C`: refund budget determined from the transaction and policy.
- `R`: total successful refunds.
- `P`: total held for pending refund commands without a final outcome.
- `x`: new refund amount.

Basic conditions:

~~~text
x > 0
R + P + x <= C
~~~

These are not all the conditions. You must check line items, quantities, allocated discounts, recipient, return status, and approval authority. Remaining payment budget does not permit refunding more for a line item that has already been fully refunded.

Do not use current catalog selling prices to recalculate refund entitlement for an old transaction. Do not trust a `refundableAmount` field sent by the client. Approval decisions must be bound to the exact content, amount, and record version.

For manual balance adjustments, record the justification, requester, approver if applicable, and contra transaction. Per-staff limits or aggregate limits over a time window must also be kept consistent if mandatory, rather than checking each request in isolation.

## 12. Testing by Monetary Invariants

Each scenario should verify both the API outcome and the post-commit asset state.

| Scenario | Test Setup and Action | What Must Be Proven |
| --- | --- | --- |
| Negative or zero amount | Send spend, hold, or refund command with non-positive value | No financial effect occurs |
| Wrong currency or unit | Use USD on a VND account; swap cent and major unit conventions | Rejected or converted via defined process |
| Numeric overflow | Use values near numeric type bounds | Does not wrap around into negative or small values |
| Concurrent double spend | Wallet has 1,000,000 VND, two 700,000 VND commands contend | Total accepted spending entitlement does not exceed available |
| Mid-transfer failure | Inject failure after debit but before credit in local transaction | No one-sided commit |
| Double hold capture | Retry or two workers process the same hold concurrently | Only one debit against the hold entitlement |
| Contending release and capture | Expiration job runs concurrently with payment worker | Does not both return available funds and grant payment entitlement |
| Duplicate callbacks | Replay same event and different events for the same transaction | Only valid business effects are recorded |
| Wrong object | Use wallet, hold, or payment belonging to another user or tenant | No unauthorized mutation or data disclosure |
| Unconfirmed pending funds | Create deposit in pending state and attempt to spend | Does not use ineligible funding source |
| Split refunds | Refund in multiple parts, including rounded allocations | Total refunded does not exceed finalized entitlement |
| External timeout | External side executed but response was lost | No duplicate credit, debit, or refund |
| Lagging projection | Intentionally delay display replica | Spend decision point still enforces the limit |
| External adjustment | Record reversal after funds have already been spent | Ledger reflects truth and spend rights follow policy |

Concurrency tests must force threads to genuinely contend, such as using a synchronization barrier before the hold operation. Two sequential requests do not prove double-spend protection.

Transaction tests should run against a real database or an environment with equivalent semantics. Mock repositories do not prove locking behavior, unique constraints, or rollback.

Property-style sequence tests can generate valid credits, holds, captures, releases, refunds, retries, and callbacks. After each committed transaction, assert:

~~~text
aggregated balance matches effective ledger entries
total holds match active holds per the model
available matches the chosen formula
each business effect occurs at most the permitted number of times
conservation checks hold per currency and ledger scope
~~~

If debt or exceptional adjustments exist, the test suite must apply the invariants corresponding to that state rather than enforcing non-negativity in all cases.

## 13. Reconciliation and Audit Trail to Explain Money

There are at least three layers whose relationships must be verified:

1. **Internal:** aggregated balances versus ledger entries.
2. **Holds:** total held versus hold records and transaction states.
3. **External:** commands, provider outcomes, and settlement transactions or reports.

Reconciliation is not merely comparing end-of-day totals. Two opposing errors can cancel out in the aggregate total while still misallocating funds per user. Reconciliation must check at the transaction, account, currency, and appropriate status level.

The audit trail should allow linking the chain:

~~~text
businessOperationId
  -> holdId or decisionId
  -> ledgerTransactionId
  -> externalTransactionId
  -> reconciliationResult
~~~

Record amounts, currency, tenant, account, acting subject, and timestamps needed for traceability. Avoid putting payment secrets or full tokens into logs.

Signals requiring investigation include balances mismatching the ledger, long-stuck holds, external successes not yet recorded internally, repeated attempts with different keys on the same entitlement, and unusual manual adjustments.

Do not manually reset balances merely to clear alerts. Identify the root cause of the discrepancy and perform an authorized, justified adjustment with history. Reconciliation enables detection and recovery; it does not replace atomic enforcement at spend authorization time.

## 14. Self-Check Exercises

### Exercise 1: Does capturing a hold further reduce available funds?

A wallet has `B = 900,000`, `H = 250,000`. The system captures the entire 250,000 VND hold for payment.

**Suggested answer:** Before the operation, available funds are 650,000 VND. Afterward, `B = 650,000`, `H = 0`, and available funds remain 650,000 VND. Subtracting from available funds a second time would double-hold or double-deduct spending entitlement.

### Exercise 2: Does an always-positive balance prove no money was lost?

A 400,000 VND deposit callback is processed twice. The user is credited 800,000 VND and spends 600,000 VND. The final balance remains positive.

**Suggested answer:** No. The credit source created entitlement exceeding the actual transaction. You must enforce uniqueness of the deposit effect, verify the facts, and record it in the same transaction as the deduplication marker.

### Exercise 3: Transfer across two databases

The source wallet and destination wallet reside in two services, each with its own database. A developer wraps two HTTP calls inside the source service's transaction.

**Suggested answer:** A local transaction does not make two calls an atomic cross-service transaction. You need a stateful workflow, holds, stable transaction IDs, duplicate message handling, unknown-outcome handling, and reconciliation; the exact mechanism depends on the architecture and contracts.

### Exercise 4: Can promotional funds be withdrawn?

A wallet displays a total of 700,000 VND, consisting of 500,000 VND deposited cash and 200,000 VND purchase-only promotional credit. The withdrawal endpoint only checks the total balance.

**Suggested answer:** That check can turn promotional entitlement into withdrawable cash. You must classify funding sources and usage conditions, compute the eligible balance for withdrawal, and atomically protect debiting the appropriate balance bucket.

## 15. Key Takeaways

Money and balances are business entitlements with origin, subject, currency, and usage conditions. Posted balances, holds, pending amounts, and available funds must be clearly distinguished.

A secure design must control both where monetary entitlements are created and where they are consumed. Exact representation prevents arithmetic errors; ledgers explain origin; object-level authorization protects subjects; transactions and concurrency control preserve budgets; idempotency and uniqueness prevent duplicate effects; reconciliation addresses discrepancies against external reality.

The core question is: **From what basis does each spendable unit of money originate, whom does it belong to, and what mechanism ensures it is consumed only within defined limits?**
