# Representing Multiple Transaction Types with Records and Sealed Types

## Lab Objectives

An e-wallet system must process multiple transaction types: **top-up**, **cash-out**, **transfer between two accounts**, and **partial or full refund of a previous transfer**. If everything is stuffed into one large class with optional fields like `sender?`, `receiver?`, `originalTransferId?`, and `fee?`, the code allows many meaningless states: "top-up with a sender," "transfer with no receiver," "refund referencing no original transaction."

This lab uses **Java 17 records** and **sealed interfaces** to explicitly represent each valid data variant. We implement a **pure transformation core** that takes account state and a transaction, returning a new state or rejecting without overwriting the old snapshot. Results are verified against a fixed scenario and multiple failure cases.

This is a hands-on lab in the **Hands-on Labs** chapter of the **Data Oriented Programming (DOP)** module: declare data contracts, restrict representable states, limit mutation spread, separate **transaction types** from **processing logic**, and only then weigh layout optimization, caching, ECS, batching, or SIMD. `record`/`sealed` improve model clarity; they **do not automatically optimize RAM or guarantee deep immutability** if components remain mutable.

### After This Lab, You Will Be Able To

1. Model a *sum type* using `sealed interface Transaction permits ...` with `record` variants.
2. Use *value types* `TxId`, `AccountId`, and `Instant` to avoid string ambiguity.
3. Enforce constraints directly inside **compact canonical constructors**: valid IDs, positive amounts, distinct source/target accounts, non-null timestamps.
4. Dispatch by data variant using Java 17 `instanceof` pattern matching, avoiding `type` strings + unsafe casts.
5. Represent integer VND amounts with `long` using `Math.addExact`/`subtractExact` to detect overflow.
6. Write a reducer `apply(before, tx) → ApplyResult` producing a new `Ledger` and `JournalEntry` items.
7. Verify non-negative account balances, zero-sum conservation for internal transactions, ID-based idempotency, and refund caps.
8. Execute a multi-transaction scenario with hand-calculated expected values, verifying logical rollback of rejected operations.
9. Understand limitations of the illustrative version: no DB transactions, distributed protocols, security, or real concurrency.
10. Propose extensions for safe JSON ingestion, property-based testing, batch/SoA, persistence, and controlled benchmarks.

> **Tools:** JDK 17 or newer, a terminal, and a text editor. Use **a single file `TransactionLab.java`** for easy compilation. All sample code is standard Java requiring no external libraries. Do not use `switch` pattern matching over sealed types because **Java 17 requires preview** for that form; the examples use stable Java 17 `instanceof` pattern matching.

## 1. Problem Statement and Business Contract

The system has three accounts:

| ID | Owner | Opening Balance |
| --- | --- | ---: |
| `alice` | Buyer | 0 VND |
| `merchant` | Seller | 0 VND |
| `bob` | Transfer recipient | 0 VND |

There are four transaction types:

| Type | Specific Fields | Balance Effect |
| --- | --- | --- |
| **TopUp** | `account` | `account += amount`; money enters wallet from outside |
| **CashOut** | `account` | `account -= amount`; money leaves wallet system |
| **Transfer** | `from`, `to` | `from -= amount`; `to += amount` |
| **Refund** | `originalTransferId`, `merchant`, `customer` | Refunds money from original receiver back to original sender |

**Lab-specific contract:**

- Every transaction has `TxId`, `occurredAt`, and `amountVnd > 0`.
- The two accounts in an internal transaction must be **distinct** and already registered in `Ledger`.
- Negative wallet balances are forbidden; on insufficient funds, **the entire transaction is rejected**.
- `Refund` only references an **already-applied** `Transfer`, returning money from `transfer.to` to `transfer.from`.
- Cumulative refunds for the same `Transfer` must not exceed the original transfer amount; **partial refunds** are permitted.
- Refund timestamp must not be earlier than the original transfer timestamp per received transaction data.
- Reapplying the same `TxId` with the exact same payload is an **idempotent no-op**; reusing the same ID with a different payload is a **conflict error**.
- All balances, refund totals, and amount additions must check for `long` overflow.
- Inputs are assumed to have passed boundary authentication/authorization checks; lab code does **not** implement authentication, tenant isolation, taxes, fees, or non-VND currencies.

**Important:** `TopUp` and `CashOut` interact with **the outside** of the wallet system, so total wallet balances validly increase or decrease. `Transfer` and `Refund` are internal, so their net delta must be 0. This is a **minimal wallet balance model**, not a full double-entry accounting ledger with external bank contra-accounts.

### Hand-Calculated Scenario

| Step | Transaction | alice | merchant | bob |
| --- | --- | ---: | ---: | ---: |
| Start | All three balances 0 | 0 | 0 | 0 |
| 1 | TopUp Alice +300,000 | 300,000 | 0 | 0 |
| 2 | Transfer Alice → merchant 120,000 | 180,000 | 120,000 | 0 |
| 3 | Refund merchant → Alice 30,000 from step 2 | 210,000 | 90,000 | 0 |
| 4 | Transfer Alice → Bob 50,000 | 160,000 | 90,000 | 50,000 |
| 5 | CashOut Bob 10,000 | 160,000 | 90,000 | 40,000 |

Results to verify:

\[
\begin{aligned}
\operatorname{balance}(\text{alice}) &=160{,}000,\\
\operatorname{balance}(\text{merchant}) &=90{,}000,\\
\operatorname{balance}(\text{bob}) &=40{,}000,\\
\sum \operatorname{balance} &=290{,}000.
\end{aligned}
\]

Final total `290,000 = 300,000 TopUp − 10,000 CashOut`. Transfers and refunds only move funds between wallets. Total refunded for `TX-002` is `30,000`; remaining refundable limit is `90,000`.

## 2. Why Use Sealed Types Instead of One Record with Many Nullable Fields?

An error-prone model:

~~~java
// Anti-pattern example only; DO NOT use for the solution.
record UnsafeTransaction(
    String type,
    String id,
    String from,            // null for top-up?
    String to,              // null for cash-out?
    String originalId,      // null except refund?
    Long amountVnd
) { }
~~~

This structure permits meaningless combinations, such as `type="TOP_UP"` with `from="alice"`, `to="bob"`, `originalId="other"`, or `amountVnd=null`. The codebase must then repeat `if/null-check` guards at every usage site.

Instead:

~~~mermaid
classDiagram
    class Transaction {
      <<sealed interface>>
      +id() TxId
      +amountVnd() long
      +occurredAt() Instant
    }
    class TopUp {
      +account AccountId
    }
    class CashOut {
      +account AccountId
    }
    class Transfer {
      +from AccountId
      +to AccountId
    }
    class Refund {
      +originalTransferId TxId
      +merchant AccountId
      +customer AccountId
    }
    Transaction <|.. TopUp
    Transaction <|.. CashOut
    Transaction <|.. Transfer
    Transaction <|.. Refund
~~~

**`sealed` closes the permitted set of variants at the type definition boundary** (unless a subtype is declared open for controlled extension). In this lab, all four subtypes are `record`s and therefore `final`. Business logic can be written per variant. Each constructor requires only **the fields meaningful** to that transaction type.

**Distinction:** `sealed` does not prevent callers from sending JSON with `kind="unknown"`; external data must be parsed/validated before instantiating a valid subtype. Nor does it mean every business rule—such as "refund must not exceed amount paid"—can be checked in a constructor alone: that rule depends on **prior state**.

## 3. Environment Setup and How to Run

Create a separate practice directory you manage and a file `TransactionLab.java`. Paste **the entire code from section 4** into the file. Illustrative commands:

~~~text
javac --release 17 TransactionLab.java
java TransactionLab
~~~

If your tooling uses Java 17 yet `javac` or `java` points to a different version on `PATH`, check `java -version` and `javac -version` in your terminal. In an IDE, set source/language level to **17**.

**No** Maven, Gradle, JUnit, or multi-threaded harness is needed for the basic version. Throwing `AssertionError` directly in code ensures tests execute even when Java runs **without `-ea`**.

### Pre-Paste Checklist

- File is named `TransactionLab.java`, with only `TransactionLab` as a `public` class.
- JDK supports `record`, `sealed`, and `instanceof` pattern matching (Java 17).
- Do not enable preview flags to run the code: the lab intentionally avoids preview features.
- Do not change `amountVnd` to `double` or `float`.
- When testing invalid data, do not remove `Math.addExact`/`subtractExact` just to make tests pass.
- Do not mix the anti-pattern `UnsafeTransaction` snippet into the runnable file.

## 4. Complete Java 17 Code: TransactionLab.java

Below is **a self-contained program** comprising: value types, sealed transaction hierarchy, immutable ledger state, pure transformations, and test scenarios.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

// 1. Typed IDs: prevent mixing TxId with AccountId.
record TxId(String value) {
    public TxId {
        if (value == null || value.isBlank()
                || !value.equals(value.trim())) {
            throw new IllegalArgumentException("Invalid TxId");
        }
    }
}

record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()
                || !value.equals(value.trim())) {
            throw new IllegalArgumentException("Invalid AccountId");
        }
    }
}

// 2. Common contract and exactly four transaction variants.
sealed interface Transaction
        permits TopUp, CashOut, Transfer, Refund {
    TxId id();
    long amountVnd();
    Instant occurredAt();
}

final class Checks {
    private Checks() { }

    static void base(TxId id, long amountVnd, Instant occurredAt) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(occurredAt, "occurredAt");
        if (amountVnd <= 0L) {
            throw new IllegalArgumentException("amountVnd must be > 0");
        }
    }

    static void distinct(AccountId from, AccountId to) {
        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");
        if (from.equals(to)) {
            throw new IllegalArgumentException(
                "Accounts must be distinct"
            );
        }
    }
}

record TopUp(
    TxId id,
    AccountId account,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public TopUp {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account, "account");
    }
}

record CashOut(
    TxId id,
    AccountId account,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public CashOut {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account, "account");
    }
}

record Transfer(
    TxId id,
    AccountId from,
    AccountId to,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public Transfer {
        Checks.base(id, amountVnd, occurredAt);
        Checks.distinct(from, to);
    }
}

record Refund(
    TxId id,
    TxId originalTransferId,
    AccountId merchant,
    AccountId customer,
    long amountVnd,
    Instant occurredAt
) implements Transaction {
    public Refund {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(
            originalTransferId, "originalTransferId"
        );
        Checks.distinct(merchant, customer);
        if (id.equals(originalTransferId)) {
            throw new IllegalArgumentException(
                "Refund ID cannot equal original transfer ID"
            );
        }
    }
}

// 3. Audit output: delta can be negative or positive.
record JournalEntry(
    TxId transactionId,
    AccountId account,
    long deltaVnd
) {
    public JournalEntry {
        Objects.requireNonNull(transactionId, "transactionId");
        Objects.requireNonNull(account, "account");
        if (deltaVnd == 0L) {
            throw new IllegalArgumentException("deltaVnd = 0");
        }
    }
}

// 4. Wallet snapshot; does not expose caller's mutable Maps.
record Ledger(
    Map<AccountId, Long> balances,
    Map<TxId, Transaction> processed,
    Map<TxId, Long> refundedByTransfer
) {
    public Ledger {
        balances = Map.copyOf(
            Objects.requireNonNull(balances, "balances")
        );
        processed = Map.copyOf(
            Objects.requireNonNull(processed, "processed")
        );
        refundedByTransfer = Map.copyOf(
            Objects.requireNonNull(
                refundedByTransfer, "refundedByTransfer"
            )
        );

        for (var e : balances.entrySet()) {
            if (e.getValue() < 0L) {
                throw new IllegalArgumentException(
                    "Balance must not be negative"
                );
            }
        }

        for (var e : processed.entrySet()) {
            if (!e.getKey().equals(e.getValue().id())) {
                throw new IllegalArgumentException(
                    "processed key does not match TxId"
                );
            }
        }

        for (var e : refundedByTransfer.entrySet()) {
            Transaction original = processed.get(e.getKey());
            if (!(original instanceof Transfer transfer)
                    || e.getValue() < 0L
                    || e.getValue() > transfer.amountVnd()) {
                throw new IllegalArgumentException(
                    "Invalid refunded total entry"
                );
            }
        }
    }

    static Ledger empty(AccountId... accounts) {
        Map<AccountId, Long> initial = new HashMap<>();
        for (AccountId id : accounts) {
            Objects.requireNonNull(id, "account");
            if (initial.putIfAbsent(id, 0L) != null) {
                throw new IllegalArgumentException("Duplicate account");
            }
        }
        return new Ledger(initial, Map.of(), Map.of());
    }
}

// 5. Result of a single apply; no I/O side effects.
record ApplyResult(
    Ledger ledger,
    List<JournalEntry> journal,
    boolean applied
) {
    public ApplyResult {
        Objects.requireNonNull(ledger, "ledger");
        journal = List.copyOf(
            Objects.requireNonNull(journal, "journal")
        );
        if (!applied && !journal.isEmpty()) {
            throw new IllegalArgumentException(
                "No-op must not emit journal entries"
            );
        }
    }
}

final class Engine {
    private Engine() { }

    // Determine deltas by variant, without using a string type.
    private static List<JournalEntry> entriesFor(
        Ledger before, Transaction transaction
    ) {
        if (transaction instanceof TopUp x) {
            return List.of(
                new JournalEntry(x.id(), x.account(), x.amountVnd())
            );
        }

        if (transaction instanceof CashOut x) {
            return List.of(
                new JournalEntry(x.id(), x.account(), -x.amountVnd())
            );
        }

        if (transaction instanceof Transfer x) {
            return List.of(
                new JournalEntry(x.id(), x.from(), -x.amountVnd()),
                new JournalEntry(x.id(), x.to(), x.amountVnd())
            );
        }

        if (transaction instanceof Refund x) {
            Transaction existing =
                before.processed().get(x.originalTransferId());

            if (!(existing instanceof Transfer original)) {
                throw new IllegalArgumentException(
                    "Original transaction is not an applied transfer"
                );
            }

            if (!x.merchant().equals(original.to())
                    || !x.customer().equals(original.from())) {
                throw new IllegalArgumentException(
                    "Refund does not reverse original transfer direction"
                );
            }

            if (x.occurredAt().isBefore(original.occurredAt())) {
                throw new IllegalArgumentException(
                    "Refund occurred before original transaction"
                );
            }

            long refunded = before.refundedByTransfer()
                .getOrDefault(x.originalTransferId(), 0L);
            long remaining =
                Math.subtractExact(original.amountVnd(), refunded);

            if (x.amountVnd() > remaining) {
                throw new IllegalArgumentException(
                    "Total refund exceeds original transfer amount"
                );
            }

            return List.of(
                new JournalEntry(x.id(), x.merchant(), -x.amountVnd()),
                new JournalEntry(x.id(), x.customer(), x.amountVnd())
            );
        }

        // Java 17 lacks standard pattern switch over sealed hierarchies.
        // If adding a subtype, update this method and tests.
        throw new IllegalStateException(
            "Unsupported transaction type: " + transaction.getClass()
        );
    }

    static ApplyResult apply(
        Ledger before, Transaction transaction
    ) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(transaction, "transaction");

        Transaction previous =
            before.processed().get(transaction.id());

        if (previous != null) {
            if (!previous.equals(transaction)) {
                throw new IllegalArgumentException(
                    "TxId already used for a different payload"
                );
            }
            return new ApplyResult(before, List.of(), false);
        }

        // All changes are written only to new local Maps.
        List<JournalEntry> entries = entriesFor(before, transaction);
        Map<AccountId, Long> nextBalances =
            new HashMap<>(before.balances());

        for (JournalEntry entry : entries) {
            Long oldBalance = nextBalances.get(entry.account());

            if (oldBalance == null) {
                throw new IllegalArgumentException(
                    "Unregistered account: " + entry.account()
                );
            }

            long newBalance =
                Math.addExact(oldBalance, entry.deltaVnd());
            if (newBalance < 0L) {
                throw new IllegalArgumentException(
                    "Insufficient funds to apply transaction"
                );
            }

            nextBalances.put(entry.account(), newBalance);
        }

        Map<TxId, Transaction> nextProcessed =
            new HashMap<>(before.processed());
        nextProcessed.put(transaction.id(), transaction);

        Map<TxId, Long> nextRefunded =
            new HashMap<>(before.refundedByTransfer());

        if (transaction instanceof Refund refund) {
            long already = nextRefunded.getOrDefault(
                refund.originalTransferId(), 0L
            );
            nextRefunded.put(
                refund.originalTransferId(),
                Math.addExact(already, refund.amountVnd())
            );
        }

        // Publish new Ledger only after all checks PASS.
        Ledger after =
            new Ledger(nextBalances, nextProcessed, nextRefunded);
        return new ApplyResult(after, entries, true);
    }

    // Pure fold over a batch; does not commit DB automatically.
    static Ledger applyAll(
        Ledger initial,
        List<? extends Transaction> transactions
    ) {
        Ledger cursor = Objects.requireNonNull(initial, "initial");

        for (Transaction tx : transactions) {
            cursor = apply(cursor, tx).ledger();
        }
        return cursor;
    }
}

public class TransactionLab {
    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void equal(long actual, long expected, String label) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected + ", got " + actual
            );
        }
    }

    static void mustFail(Runnable action, String label) {
        try {
            action.run();
        } catch (IllegalArgumentException | ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Should have rejected: " + label);
    }

    static long systemTotal(Ledger ledger) {
        long sum = 0L;
        for (long balance : ledger.balances().values()) {
            sum = Math.addExact(sum, balance);
        }
        return sum;
    }

    public static void main(String[] args) {
        AccountId alice = new AccountId("alice");
        AccountId merchant = new AccountId("merchant");
        AccountId bob = new AccountId("bob");

        Ledger initial = Ledger.empty(alice, merchant, bob);
        Instant at = Instant.parse("2026-01-01T00:00:00Z");

        TopUp topUp = new TopUp(
            new TxId("TX-001"), alice, 300_000L, at
        );
        Transfer payment = new Transfer(
            new TxId("TX-002"), alice, merchant,
            120_000L, at.plusSeconds(10)
        );
        Refund partialRefund = new Refund(
            new TxId("TX-003"), payment.id(), merchant, alice,
            30_000L, at.plusSeconds(20)
        );
        Transfer sendToBob = new Transfer(
            new TxId("TX-004"), alice, bob,
            50_000L, at.plusSeconds(30)
        );
        CashOut cashOut = new CashOut(
            new TxId("TX-005"), bob,
            10_000L, at.plusSeconds(40)
        );

        List<Transaction> batch = List.of(
            topUp, payment, partialRefund, sendToBob, cashOut
        );
        Ledger after = Engine.applyAll(initial, batch);

        // Hand-calculated oracle from table in section 1.
        equal(initial.balances().get(alice), 0L, "Initial snapshot");
        equal(after.balances().get(alice), 160_000L, "alice");
        equal(after.balances().get(merchant), 90_000L, "merchant");
        equal(after.balances().get(bob), 40_000L, "bob");
        equal(systemTotal(after), 290_000L, "Wallet system total");
        equal(after.processed().size(), 5L, "Applied TxId count");
        equal(
            after.refundedByTransfer().get(payment.id()),
            30_000L, "Total refunded for TX-002"
        );

        // Same ID and same payload: replay does not double-count.
        ApplyResult duplicate = Engine.apply(after, partialRefund);
        check(!duplicate.applied(), "Replay must be no-op");
        check(duplicate.ledger() == after, "Reuses old snapshot");
        check(duplicate.journal().isEmpty(), "Replay emits no journal");

        // Use final variable so lambdas do not capture a reassigned var.
        Ledger fixed = after;

        mustFail(
            () -> Engine.apply(
                fixed,
                new Refund(
                    new TxId("TX-006"), payment.id(),
                    merchant, alice, 90_001L, at.plusSeconds(50)
                )
            ),
            "Refund exceeds remaining limit 90000"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new CashOut(
                    new TxId("TX-007"), bob,
                    50_000L, at.plusSeconds(60)
                )
            ),
            "CashOut exceeds balance 40000"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new TopUp(
                    partialRefund.id(), bob,
                    1L, at.plusSeconds(70)
                )
            ),
            "Reuse TxId with different payload"
        );

        mustFail(
            () -> new Transfer(
                new TxId("BAD-1"), alice, alice, 1L, at
            ),
            "Transfer between same account"
        );

        mustFail(
            () -> new TopUp(
                new TxId("BAD-2"), alice, 0L, at
            ),
            "Non-positive amount"
        );

        mustFail(
            () -> Engine.apply(
                fixed,
                new TopUp(
                    new TxId("BAD-3"), alice, Long.MAX_VALUE,
                    at.plusSeconds(80)
                )
            ),
            "long overflow when adding balance"
        );

        check(
            fixed.processed().size() == 5,
            "Failed transactions must not mutate snapshot"
        );

        System.out.println(
            "ALICE=" + fixed.balances().get(alice)
        );
        System.out.println(
            "MERCHANT=" + fixed.balances().get(merchant)
        );
        System.out.println(
            "BOB=" + fixed.balances().get(bob)
        );
        System.out.println("TOTAL=" + systemTotal(fixed));
        System.out.println("PROCESSED=" + fixed.processed().size());
        System.out.println(
            "REFUNDED_FOR_TX-002="
            + fixed.refundedByTransfer().get(payment.id())
        );
        System.out.println(
            "DUPLICATE_APPLIED=" + duplicate.applied()
        );
        System.out.println("PASS");
    }
}
~~~

### Expected Output

~~~text
ALICE=160000
MERCHANT=90000
BOB=40000
TOTAL=290000
PROCESSED=5
REFUNDED_FOR_TX-002=30000
DUPLICATE_APPLIED=false
PASS
~~~

If this output does not appear, **do not adjust the oracle to match the code**. Check debit/credit directions, amounts, refund limits, replay, and insufficient-balance errors. The sample code was not executed while authoring this lesson; the output above is derived from the contract and hand calculations.

## 5. Analyzing the Data Classes

### 5.1. Value Types for Identifiers

`TxId` and `AccountId` both wrap `String`, yet are **two distinct Java types**. You cannot accidentally pass a `TxId` where an `AccountId` is required and still compile. Each record enforces non-null, non-blank, and no outer whitespace per lab rules. This is an **intentional** identifier policy, not a rule that every application must auto-trim IDs or accept arbitrary Unicode strings.

Using wrapper types reduces **primitive obsession**: multiple strings with identical syntax yet different meanings and permissions.

### 5.2. Sealed Interface Representing a Sum of Variants

~~~java
sealed interface Transaction
    permits TopUp, CashOut, Transfer, Refund {
    TxId id();
    long amountVnd();
    Instant occurredAt();
}
~~~

Here:

- Each `record` subtype must provide accessors matching the interface's component names.
- Java enforces permitted subtypes per the `permits` clause.
- `new Transaction(...)` cannot be called because an interface has no constructor.
- `Refund` has `originalTransferId`; `TopUp` lacks this extraneous field.
- Invalid **type-shape** states are eliminated at design time.
- Rules depending on **history** (whether original transaction exists, how much was already refunded) stay in `Engine`.

**Do not replace a sealed interface with an `enum TransactionType` plus one record containing a dozen nullable fields** merely to avoid defining four types. An enum can be useful as a wire tag, yet does not protect each variant's payload shape in memory.

### 5.3. Compact Canonical Constructors and Invariants

In a record:

~~~java
record CashOut(
    TxId id, AccountId account,
    long amountVnd, Instant occurredAt
) implements Transaction {
    public CashOut {
        Checks.base(id, amountVnd, occurredAt);
        Objects.requireNonNull(account);
    }
}
~~~

Although record component fields are `private final`, **Java does not automatically validate** positive amounts or non-null IDs. Compact constructors are an explicit place to check per-variant contracts. Once the constructor block completes normally, validated parameters are assigned to their corresponding component fields.

Components currently use `String`, `Instant`, primitives, or value records, so no mutable `List`/array enters the graph. If adding `List<Line>` or `byte[] metadata`, **defensive copying** is required at the boundary; `record` does not provide automatic deep immutability.

### 5.4. Long VND and Exact Arithmetic

In this lab, `long amountVnd` is an **integer amount in VND units**, not a `double`. Constructors require `amountVnd > 0`; `Math.addExact` and `Math.subtractExact` detect overflow via `ArithmeticException`.

For example, `Math.addExact(160_000L, Long.MAX_VALUE)` is rejected; regular `a + b` would silently wrap to a negative number. However, `long` only reaches `9,223,372,036,854,775,807`, so real monetary systems with many units/valuations may need `BigDecimal` or minor-unit types with different bounds. **Never** convert large numbers to JavaScript `number` if they exceed the safe integer range when sending over APIs.

### 5.5. JournalEntry Is Not a New Transaction

`JournalEntry` is a **derived result** produced when applying a transaction. For example, Transfer 120,000 produces two entries:

~~~text
TX-002: alice    -120000
TX-002: merchant +120000
-------------------------
Internal net delta: 0
~~~

`TopUp` and `CashOut` each have one entry on the internal wallet and an **external contra-side not modeled** in this lab. For formal accounting, contra-accounts, asset types, liabilities, and double-entry rules must be explicitly modeled—do not call this minimal journal a complete double-entry ledger.

### 5.6. Ledger Record and State Source of Truth

`Ledger` contains three maps:

| Field | Meaning | Immutable Values? |
| --- | --- | --- |
| `balances: Map<AccountId, Long>` | Wallet balances | `AccountId` value-type keys, `Long` values; copied map |
| `processed: Map<TxId, Transaction>` | ID→applied transaction | Keys and four record subtypes; copied map |
| `refundedByTransfer: Map<TxId, Long>` | Cumulative refunds per original transfer | Immutable keys/values; copied map |

`Map.copyOf` protects the stored Map structure without deep-copying nested objects. **In this lab**, the graph is safe because both keys and values are immutable types (including transaction records with immutable components). If a `byte[]` or `ArrayList` is added to `Transaction` later, that conclusion must be re-evaluated.

The `Ledger` constructor also checks non-negative balances, `processed` keys matching transaction IDs, and stored refund totals not exceeding the original transfer. These are **snapshot-local invariants**. State-transition rules—such as "does the account have enough funds" and "does the refund reverse the right transfer"—are checked when processing commands.

## 6. Expressing the Flow as Data Transformations

~~~mermaid
flowchart TD
    A["Valid Transaction subtype"] --> B["Check if TxId already processed?"]
    C["Prior Ledger snapshot"] --> B
    B -->|"Same ID + same payload"| D["Return no-op, keep prior Ledger"]
    B -->|"Same ID + different payload"| E["Reject conflict"]
    B -->|"New ID"| F["Check relation and refund cap"]
    F --> G["Generate JournalEntries by variant"]
    G --> H["Copy balances Map and apply deltas"]
    H --> I{"Sufficient funds, no overflow?"}
    I -->|"No"| J["Reject, prior snapshot untouched"]
    I -->|"Yes"| K["Copy processed/refund Maps, create new Ledger"]
    K --> L["Return ApplyResult"]
~~~

The key step is that `Engine.apply` **never touches Maps inside `Ledger before`**. It copies into local Maps, applies deltas, and constructs `new Ledger(...)` only after all checks pass.

If a Transfer has enough balance on the sender yet overflows `long` on the receiver, the receiver addition throws. Local Maps may have been partially mutated, yet **Maps belonging to the input snapshot are untouched** and no new result is published. This is **in-RAM all-or-nothing transformation**.

**Do not equate this with a DB transaction.** If a production version updates a database and publishes an event and one step fails, dedicated transaction/outbox/idempotency mechanisms are required to ensure durable atomicity.

## 7. Verifying the Scenario Before Extending

From the main program, we can reconcile by hand:

~~~text
Start:
  alice = 0; merchant = 0; bob = 0

TopUp +300000:
  alice = 300000

Transfer alice -> merchant 120000:
  alice = 180000; merchant = 120000

Refund TX-002 30000:
  alice = 210000; merchant = 90000
  refundedByTransfer[TX-002] = 30000

Transfer alice -> bob 50000:
  alice = 160000; bob = 50000

CashOut bob 10000:
  bob = 40000

Final:
  alice 160000 + merchant 90000 + bob 40000 = 290000.
~~~

Key checks:

1. Snapshot `initial` still has three zero balances after applying the batch.
2. `after.processed().size() == 5`.
3. Total refunded for `TX-002` is 30,000, with at most 90,000 remaining.
4. Replaying the exact `TX-003` payload returns `applied=false`, empty journal, unchanged snapshot.
5. Resending the same `TxId` with a different variant/payload throws.
6. Withdrawing beyond balance is rejected.
7. Refunding beyond unrefunded remainder is rejected.
8. Transferring to the same account or amount 0 is rejected in the constructor.
9. Additions overflowing `long` are rejected.
10. Rejected transactions are not added to `processed`.

These are **business correctness tests**, not speed evaluations; data correctness precedes optimization.

## 8. Guided Exercise: Multiple Refunds

**Task:** modify `main` to add another refund `TX-008` for **90,000 VND** after the five main transactions complete. That is the remaining refundable amount for `TX-002`.

### Step A — Compute Expected Output Before Coding

Before the second refund:

~~~text
alice    = 160000
merchant =  90000
bob      =  40000
refunded[TX-002] = 30000
~~~

After refunding another 90,000:

~~~text
alice    = 250000
merchant =      0
bob      =  40000
refunded[TX-002] = 120000
Total across three wallets remains = 290000
~~~

Refunding creates no new money: merchant decreases by 90,000 and Alice increases by 90,000.

### Step B — Add to `main` After `fixed`

~~~java
Refund finalRefund = new Refund(
    new TxId("TX-008"), payment.id(),
    merchant, alice, 90_000L, at.plusSeconds(90)
);

ApplyResult fullRefund = Engine.apply(fixed, finalRefund);
Ledger fullyRefunded = fullRefund.ledger();

equal(fullyRefunded.balances().get(alice), 250_000L, "Alice");
equal(fullyRefunded.balances().get(merchant), 0L, "Merchant");
equal(fullyRefunded.balances().get(bob), 40_000L, "Bob");
equal(systemTotal(fullyRefunded), 290_000L, "Total conservation");
equal(
    fullyRefunded.refundedByTransfer().get(payment.id()),
    120_000L,
    "Total refunded hits limit"
);

// Previous snapshot fixed must not be mutated.
equal(fixed.balances().get(alice), 160_000L, "Old snapshot");
~~~

### Step C — Attempt to Refund Over the Limit

Once the full 120,000 is refunded, even **1 VND** more must be rejected.

~~~java
mustFail(
    () -> Engine.apply(
        fullyRefunded,
        new Refund(
            new TxId("TX-009"), payment.id(),
            merchant, alice, 1L, at.plusSeconds(100)
        )
    ),
    "Must not refund beyond original transfer"
);
~~~

**Explanation:** `Refund` is a **data variant**, while the refund limit is a **state-dependent invariant**. `Refund`'s constructor cannot know prior refunds; `Engine.apply` must look up `refundedByTransfer`.

### Step D — Verify Matching Accounts

If a refund specifies `merchant=bob` and `customer=alice` instead of the original transfer's actual receiver, `Engine.entriesFor` must reject even if Bob has enough balance. Otherwise, an original `TxId` could be exploited to pull funds from the wrong account.

~~~java
mustFail(
    () -> Engine.apply(
        fixed,
        new Refund(
            new TxId("BAD-REFUND"), payment.id(),
            bob, alice, 1L, at.plusSeconds(110)
        )
    ),
    "Refund must reverse original receiver/sender"
);
~~~

**Production caveat still applies:** verifying merchant/customer roles and refund authorization **must not** rely solely on field names or client-supplied claims. The server must enforce authorization and bind the original transaction to account ownership policies.

## 9. Guided Exercise: Distinguishing Replay, Conflict, and Double Spending

A message broker may redeliver the same message. If a client retries after a timeout, the server may receive the same request multiple times. Two situations must be separated:

| Situation | Lab Rule |
| --- | --- |
| Unprocessed `TxId` | Validate and apply once |
| Processed `TxId`, identical payload | Return no-op, emit no journal |
| Processed `TxId`, differing payload | Reject: invalid ID reuse |
| Transaction with a **new** ID whose economic values happen to resemble an old one | Treated as a distinct transaction per current contract |
| Two concurrent requests on the same balance | Pure run has no race; production storage needs atomic commit/CAS |

### Why Compare Payloads on Matching IDs?

If the server only checked `processed.containsKey(tx.id())` and ignored everything else, an ID reused with a different payload could mask a client bug or invalid action. In this lab, `Transaction` is always a record with immutable components; generated `equals` compares **record type and components**, distinguishing `Refund` and `CashOut` sharing an ID.

However, two practical considerations apply:

1. If a subtype contains `byte[]`, record-generated equality on arrays uses **reference identity**, not content equality; if array payloads are used, implement canonical/value equality.
2. If clients treat processing time as flexible metadata, retrying the same business intent with a different `occurredAt` looks like a **different payload**. Decide what gets canonicalized and what business intent an **idempotency key** represents, instead of arbitrarily dropping fields during comparison.

### Why Pure Transformations Do Not Prevent Server Races

Suppose two workers simultaneously read Bob's snapshot with 40,000 VND and receive two CashOuts with different IDs, each withdrawing 30,000. Both independently compute a new balance of 10,000. If both overwrite the database without concurrency control, the system could **accept two withdrawals** while the stored balance only deducts once.

At production scale, you need:

- DB transactions with appropriate locks/isolation; or
- Optimistic concurrency using `revision` and conditional updates (*compare-and-swap*); or
- An owner/actor serializing mutations for the same account, backed by durable storage and recovery.

**Immutable `record`s do not serialize multiple writers.** They make single-snapshot logic easy to reason about; deciding **which snapshot gets committed** belongs to the persistence/orchestration layer.

## 10. Being Careful About How Much "Safety" Records Actually Provide

### 10.1. Deep Immutability Depends on the Whole Graph

In the program:

~~~text
Ledger
  ├── Map<AccountId, Long>
  ├── Map<TxId, Transaction>
  │     ├── TopUp / CashOut / Transfer / Refund
  │     └── components: typed IDs, Instant, long
  └── Map<TxId, Long>
~~~

`Map.copyOf` protects the Maps, and the keys/values in this lab are value objects without setters or mutable arrays. Thus a `Ledger` snapshot used **properly inside `Engine`** achieves practical deep immutability.

However, note this limitation: `Ledger`'s **canonical constructor can be called by other code in the same access scope**. The constructor validates the three Maps, non-negative balances, and stored refund caps, yet **does not replay full history** to verify that every `Refund` in `processed` is accurately reflected in `refundedByTransfer`, that all accounts exist, or that deltas sum to opening balances. Never accept these Maps directly from untrusted sources and assume `new Ledger(...)` carries full historical proof. In real products, restrict state construction, use controlled factories/reducers, or reconcile/replay from verified event logs.

### 10.2. Map.copyOf and List.copyOf Do Not Deep-Freeze Everything

~~~java
// Anti-pattern: a record holding a mutable List can still be mutated externally.
record UnsafeBatch(List<Transaction> transactions) { }

// List-level protection with the lab's immutable Transaction value records.
record TransactionBatch(List<Transaction> transactions) {
    public TransactionBatch {
        transactions = List.copyOf(
            Objects.requireNonNull(transactions, "transactions")
        );
    }
}
~~~

Here `List.copyOf` suffices to prevent structural mutation of the batch **because transaction elements are immutable under the current graph**. If a later subtype introduces a `Map<String,Object>` component containing mutable objects, that conclusion may no longer hold.

### 10.3. Nulls and Unknown Statuses

The four constructors reject nulls on required components. However, JSON deserialization may bypass expected constructors if a framework is misconfigured or receives malformed payloads. Boundary tests must cover:

- `null`, missing fields, blank strings, and invalid IDs;
- `amountVnd=0`, negative numbers, exceeding `long` range;
- unsupported `schemaVersion`;
- `kind` outside the four variants;
- valid kind with mismatched fields (e.g., `TopUp` having `from`/`to`);
- original transaction wrong type, nonexistent, or unauthorized;
- retry with matching ID and conflicting payload;
- events arriving out of business order.

**A sealed hierarchy restricts valid `Transaction` objects inside the JVM; it does not validate bytes off the network.**

## 11. Analyzing the Reducer Layer: Why Not Write Setters per Subtype?

A pattern prone to races:

~~~java
// Anti-pattern: shared mutable state modified piecemeal.
void unsafeTransfer(
    Map<AccountId, Long> balances,
    AccountId from,
    AccountId to,
    long amount
) {
    balances.put(from, balances.get(from) - amount);
    balances.put(to, balances.get(to) + amount);
    // If an exception occurs or a reader observes between lines,
    // balances are left in an invalid intermediate state.
}
~~~

This snippet also omits account validation, amount checks, overflow checks, and concurrent readers.

The lab reducer never calls `put` on `before.balances()`. It computes on `new HashMap<>(...)`, validates every change, and then constructs a new `Ledger`. A mid-step error publishes no new state and leaves existing Maps untouched.

**However:** on every transaction, `Engine.apply` copies **all three Maps in full**. When accounts/transactions grow into millions, this illustrative choice prioritizes **clarity over performance**. Real systems may use:

- Persistent maps with structural sharing;
- Event-sourced state with materialized projections;
- An actor owning mutable state while emitting immutable snapshots;
- DB transactions with conditional row updates;
- Account partitioning by key with cross-partition transaction protocols.

Each alternative preserves the **same business contract**, with different RAM/GC/I/O/concurrency costs. Never optimize performance by letting callers mutate `Ledger.balances` directly.

## 12. Property-Based Correctness Verification

Fixed datasets provide clear oracles, yet do not cover all combinations. Add **property-based tests** or deterministic seeded tests.

### Properties That Must Always Hold

| Property | Applicability Condition |
| --- | --- |
| Every balance `>= 0` | For every validly constructed `Ledger` |
| Same `TxId` does not take effect twice | On retry with **identical payload** |
| `Transfer` preserves total across the three wallets | When applied successfully and all accounts belong to ledger |
| `Refund` preserves total across the three wallets | Likewise, and refund must be valid |
| `TopUp` increases total by exact amount | Valid account, no overflow |
| `CashOut` decreases total by exact amount | Account has sufficient balance |
| Total refunded per transfer never exceeds original amount | After every applied transaction |
| On failed `apply`, prior snapshot is unchanged | Because input is never mutated |
| Journal entries carry matching `TxId` | On successful application |
| Sum of journal deltas matches change in total balance | Across entries within the same account scope |
| Replay emits no new journal entries | On already-processed ID and payload |

### Journal Check Helpers to Add to TransactionLab

~~~java
static long journalDelta(List<JournalEntry> entries) {
    long total = 0L;
    for (JournalEntry e : entries) {
        total = Math.addExact(total, e.deltaVnd());
    }
    return total;
}

static long externalDelta(Transaction tx) {
    if (tx instanceof TopUp x) {
        return x.amountVnd();
    }
    if (tx instanceof CashOut x) {
        return -x.amountVnd();
    }
    if (tx instanceof Transfer || tx instanceof Refund) {
        return 0L;
    }
    throw new IllegalStateException("Unsupported subtype");
}

static void checkOneStep(
    Ledger before,
    Transaction tx,
    ApplyResult result
) {
    if (!result.applied()) {
        check(result.ledger() == before, "No-op must keep snapshot");
        check(result.journal().isEmpty(), "No-op must be empty");
        return;
    }
    equal(
        journalDelta(result.journal()),
        externalDelta(tx),
        "Journal delta"
    );
    equal(
        Math.subtractExact(
            systemTotal(result.ledger()), systemTotal(before)
        ),
        externalDelta(tx),
        "System total delta"
    );
    for (long balance : result.ledger().balances().values()) {
        check(balance >= 0L, "No negative balances");
    }
}
~~~

**Integration:** invoke `checkOneStep(state, tx, result)` for each transaction **before advancing `state = result.ledger()`**. In randomized tests, save the seed for reproducibility; generate valid history-respecting transactions or deliberately invalid ones to verify rejections.

These properties assume the **minimal wallet contract**. They do not substitute for authorization, bank reconciliation, rounding/fees, or multi-currency testing.

### Testing Failure Paths

A transaction can be rejected for reasons other than a negative amount. Build a scenario table:

| Input | Required Rejection Path |
| --- | --- |
| `new TopUp(null, alice, 1, at)` | Required ID |
| `new CashOut(id, bob, 0, at)` | Non-positive amount |
| `new Transfer(id, alice, alice, 100, at)` | Identical accounts |
| `new Transfer(id, alice, unknown, 100, at)` | Unregistered account |
| `new Refund(id, unknownTxId, merchant, alice, 1, at)` | Original transaction missing |
| Refund pointing to a TopUp | Original transaction wrong type |
| Refund with swapped from/to | Mismatched original transfer direction |
| Refund earlier than original timestamp | Violates lab timestamp rule |
| Multiple refunds exceeding original total | Violates refund cap |
| CashOut exceeding balance | Insufficient funds |
| TopUp pushing balance > `Long.MAX_VALUE` | `ArithmeticException` |
| Duplicate `TxId` with different payload | Idempotency conflict |
| Same payload and `TxId` resent | `applied=false`, empty journal |

**Never replace expected exceptions with a catch-all `catch(Exception)`** without classification: bugs like unexpected `NullPointerException`, expected invariant errors, and infrastructure failures must be distinguished in real code.

## 13. Versioned Data, JSON, and Trust Boundaries

In API systems, wire data may carry tags and schema versions:

~~~json
{
  "schemaVersion": 1,
  "kind": "transfer",
  "id": "TX-002",
  "from": "alice",
  "to": "merchant",
  "amountVnd": "120000",
  "occurredAt": "2026-01-01T00:00:10Z"
}
~~~

**This is not a Java `Transaction` object.** It is external data, requiring:

1. Byte size, valid UTF-8/JSON, and field count checks.
2. Supported `schemaVersion` check.
3. `kind` allowlist check.
4. Per-kind check of **exact required fields** and their types; never rely on `(Transfer) jsonValue`.
5. Controlled parsing of money from **decimal integer strings** to `long`.
6. Timestamp parsing via `Instant.parse` with explicit timezone rules.
7. Constructing subtype `record`s through validating constructors.
8. Checking authorization and state relationships **after** obtaining a valid domain command.

### Example Parser for TopUp Only

This snippet illustrates one concrete boundary, **not a complete decoder for all four variants**:

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Set;

final class TopUpWireParser {
    private TopUpWireParser() { }

    static String requiredString(
        Map<String, Object> data, String field
    ) {
        Object value = data.get(field);
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException(
                "Field is not a string: " + field
            );
        }
        return text;
    }

    static long parsePositiveVnd(String text) {
        if (!text.matches("[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                "Amount must be a positive integer string"
            );
        }
        return Long.parseLong(text); // Throws on long overflow.
    }

    static TopUp parse(Map<String, Object> wire) {
        Set<String> allowed = Set.of(
            "schemaVersion", "kind", "id",
            "account", "amountVnd", "occurredAt"
        );
        if (!wire.keySet().equals(allowed)) {
            throw new IllegalArgumentException(
                "Missing or extra TopUp fields"
            );
        }
        if (!Integer.valueOf(1).equals(wire.get("schemaVersion"))
                || !"top_up".equals(wire.get("kind"))) {
            throw new IllegalArgumentException(
                "Unsupported version/kind"
            );
        }

        return new TopUp(
            new TxId(requiredString(wire, "id")),
            new AccountId(requiredString(wire, "account")),
            parsePositiveVnd(requiredString(wire, "amountVnd")),
            Instant.parse(requiredString(wire, "occurredAt"))
        );
    }
}
~~~

This `TopUp` parser receives a `Map<String,Object>` decoded by a JSON library with **expected Java types**; libraries may map JSON numbers to `Integer`, `Long`, or `BigDecimal` depending on configuration. Wire contracts should make `schemaVersion` an integer and monetary amounts **strings**. When production allows optional fields, replace exact key-set equality with a **required/optional allowlist** distinguishing absent, null, and default.

For `Transfer`/`Refund`, write per-kind parsers rather than building one catch-all record with null fields and casting arbitrarily. Never turn `"true"` into boolean or `"120000.9"` into `120000` to let bad data pass. Sealed types are only strong once untrusted boundaries are validated.

### Adding a Subtype Is a Contract Change

When adding `ServiceFee` or `Chargeback`:

- Update `permits` on `Transaction` and add the subtype record.
- Update `entriesFor` and `externalDelta`.
- Update JSON kinds/serializers and the reader–writer matrix.
- Add fixtures and tests for legacy code receiving the new variant.
- Specify how older versions handle unknown subtypes: controlled rejection or a genuinely compatible translation gateway.

In Java 17, the `if (transaction instanceof ... )` chain in this lab **is not exhaustiveness-checked by the compiler over sealed subtypes like a standard pattern switch**. Therefore the final branch throws as a *fail-closed safeguard*, while **tests and code reviews must catch** unhandled new subtypes. Pattern switches on sealed types are standard in newer Java releases, yet preview syntax must not be silently introduced in a Java 17 lab.

## 14. Persistence, Outbox, and Crash Recovery

`Ledger` in the code lives only in RAM. If the process dies after printing `PASS`, all Maps vanish unless persisted. To run a real service, define the **source of truth** and transaction boundaries.

An illustrative architecture:

~~~mermaid
flowchart LR
    A["HTTP / message command"] --> B["Validate wire + authorization"]
    B --> C["Load snapshot, revision"]
    C --> D["Pure Engine.apply"]
    D --> E["DB transaction: CAS balances/revision"]
    E --> F["Write processed ID + journal/outbox"]
    F --> G["Commit"]
    G --> H["Outbox publisher"]
    H --> I["Consumers / projections"]
~~~

**Critical invariant:** idempotency checks, balance updates, and journal/outbox writes must be protected by **the same transaction or an equivalent mechanism**, not executed sequentially in one thread hoping network/DB never fail.

Crash failure examples:

- DB updates balance but process crashes before storing processed `TxId` → retry may deduct money again.
- Event emitted yet DB transaction rolls back → consumers see a transaction that never actually committed.
- Outbox publisher may emit the same event twice after a crash → consumers need idempotency.
- Two writers read the same stale revision → conditional updates are needed so one retries or fails.

Illustrative optimistic concurrency SQL:

~~~sql
UPDATE accounts
SET balance_vnd = :next_balance,
    revision = revision + 1
WHERE account_id = :account_id
  AND revision = :observed_revision;
-- Must assert affected_rows = 1.
~~~

**Never use this single UPDATE statement alone to execute a two-account transfer.** A transfer must commit *all related changes* inside a proper transaction checking both balance and version; deadlock/lock ordering, idempotency, and journal persistence must be designed thoroughly.

### Event Log and Replay

Committed transactions can be stored as an event log and state reconstructed via `applyAll` from the opening snapshot. For deterministic replay:

- Keep schema versions and money/timestamp semantics stable.
- Preserve causal ordering of transactions touching the same account.
- Do not depend on `Instant.now()` or external unpersisted state.
- Specify how duplicate events, failed events, and log-truncating snapshots are handled.
- Reconcile totals, balances, refund histories, and processed IDs.
- Never treat the in-memory demo journal as durable truth before commit.

For large event streams, keeping all `processed` history in RAM grows unboundedly. Production needs a strategy for **persisting idempotency keys, retention, and replay windows** aligned with redelivery risk and data lifetimes; purging records too early can let replays re-apply effects.

## 15. Batching, AoS/SoA, ECS, and SIMD: Optimizing at the Right Layer

In this lab, each transaction is a `record`. `List<Transaction>` is a **record/variant** representation convenient for command handling: each subtype holds its own valid fields. Do not force every transaction into one wide columnar table filled with `null`s just to call it DOP.

**If the workload mainly queries/aggregates millions of transactions**, you can build a **dedicated read projection** after validation:

~~~text
Validated and committed transactions
         ↓ versioned / watermarked projection
  kindCode[]    : byte[]
  accountIndex[]: int[]
  amountVnd[]   : long[]
  occurredAtMs[]: long[]
         ↓
  Batch scan for transaction counts / sums by kind
~~~

This is *Structure of Arrays (SoA)* for querying, not a replacement for the sealed hierarchy **at the command-ingestion boundary**. Every index `i` across columns must refer to the same transaction; `kindCode` must have a clear schema/version mapping. Because `Transfer`/`Refund` involve two accounts, you may need from/to columns or **account-delta journal rows** instead of one account per type. Never silently drop the debit side or `originalTransferId` just to save bytes.

### When Is SoA Worth Trying?

- An analytics job only needs `kind`, `amount`, and `occurredAt` across many scans.
- Data is already validated and held stable per batch/window.
- Element counts are large enough for locality, prefetching, and vectorized scans to pay off.
- Projection build/read costs are amortized across multiple queries or systems.

### When Is It Not Worth Trying?

- The API mostly applies one transaction at a time, needing full state/refund logic.
- Converting `List<Transaction>` into multiple columns on **every** command spends more on allocation/copying than useful work.
- Random point lookups/updates by ID dominate, where a Map/index works better.
- Concurrency makes maintaining alignment/snapshots across columns difficult.
- Monetary types lack vectorization-friendly domains or require specific evaluation orders.

**SIMD does not emerge automatically from `long[]`.** Uniform numeric loops can vectorize under suitable conditions, yet transaction processing involves branches, lookups, balance checks, and history links that usually call for algorithmic choices first. **Measure conversion, copying, GC, memory bandwidth, and end-to-end**, not just one loop over columns.

### Note on ECS

In ECS, a system might read `AccountBalance` and `PendingDelta` in batches. However, **applying transactions** across accounts has dependencies/conflicts: two transfers writing to the same account cannot run independently in parallel without proper synchronization/partitioning. Sealed transaction records fit well as **explicit data commands**, while an ECS scheduler must guard read/write sets, ordering, and buffer ownership.

## 16. When to Enforce the Contract Strictly Rather Than "Swallowing Errors"

Several anti-patterns arise easily:

1. **One record with too many nullable fields** for all four variants: allows invalid combinations directly in the type.
2. **Converting amounts to `double`** for JSON convenience: money can lose precision.
3. **Using `+` without overflow checking**: `long` can wrap between negative and positive.
4. **Debiting sender before validating receiver** on shared mutable state: errors leave partial state.
5. **Confusing `record` with deep immutability** when adding mutable Lists/arrays without defensive copies.
6. **Ignoring duplicate-ID transactions without comparing payloads**: masks conflicts.
7. **Processing duplicate messages as new transactions**: double charges/double refunds.
8. **Not tracking cumulative refunds per original transfer**: multiple partial refunds exceed original amount.
9. **Checking only the buyer's balance and not the merchant's during refund**: negative balances.
10. **Blindly trusting client-supplied timestamps** without authorization/verified source events.
11. **Not checking `accountId` existence**: creates "phantom accounts" when defaulting Map lookups to 0.
12. **Assuming sealed types replace JSON validation**: bytes outside the JVM remain untrusted.
13. **Adding a subtype and forgetting to handle it in `Engine`**: fallback branch throws.
14. **Using `Map.copyOf` with mutable values**: snapshot can still mutate via aliases.
15. **Making `apply` send emails or write DB**: destroys retryability/testability of the pure core.
16. **Treating in-memory `applyAll` as a DB transaction**: crashes or multiple workers corrupt durable state.
17. **Optimizing with SoA before understanding workload**: adds complexity without cutting real latency.
18. **Microbenchmarking without checking balances/journals afterward**: fast yet wrong.
19. **Ignoring projection freshness**: using stale read models to permit overdrafts.
20. **Expiring idempotency keys earlier** than the window in which messages can replay.

## 17. Post-Lab Self-Assessment Checklist

Use this checklist as completion criteria rather than looking solely for `PASS`:

| Item | Completion Evidence |
| --- | --- |
| Code runs on Java 17 without preview | `javac --release 17` and `java` succeed |
| Exactly four subtypes | `TopUp`, `CashOut`, `Transfer`, `Refund` implement sealed interface |
| No malformed objects possible | Constructors validate amount, IDs, distinct accounts |
| No monetary overflow | `Math.addExact`/`subtractExact` and negative tests |
| Balances accurate | Alice 160,000; merchant 90,000; Bob 40,000 |
| Total accurate | 290,000 = 300,000 − 10,000 |
| Refund cap enforced | Refunded 30,000, remaining 90,000 |
| Idempotent replay | Resending `TX-003` returns `applied=false` |
| Conflicts detected | Same ID with differing payload throws |
| No negative balances | CashOut/Refund exceeding balance rejected |
| Old snapshots unmutated | `initial` and `fixed` unchanged after apply |
| Journal accurate | Transfer/Refund sum to delta 0 |
| Defensive copy | No mutable Maps returned from `Ledger` |
| JSON boundary planned | Kind/version/schema/amount/authorization defined |
| Production caveats | Plan for DB transactions, durable idempotency, and outbox |
| Performance | Does not claim `sealed`/`record` automatically boost cache locality |

### Suggested Grading Scale

| Level | Criteria |
| --- | --- |
| **Basic** | Four records, compiles on Java 17, processes 5 transactions accurately |
| **Proficient** | Complete negative tests, idempotency, refund cap, immutable snapshots |
| **Good** | Journal properties, batch retry tests, and validated wire parser |
| **Advanced** | Proposals for transactions/CAS, schema evolution, ownership, and full performance measurement |

There is no bonus for building more complex abstractions while **neglecting correctness**. A readable solution with solid invariants and clear oracles embodies DOP better than a hard-to-test custom framework.

## 18. Independent Exercises and Diagnostic Scenarios

These exercises build on the implemented model. For coding exercises, write out **inputs, expected results, failure tests, and allowed state changes** before coding.

**Exercise 1 — Bounded Variant Set.** Show with a diagram why `sealed interface Transaction` with four records is safer than `UnsafeTransaction` with `type` and five nullable fields. Construct three nonsensical states permitted by the anti-pattern.

**Exercise 2 — Constructor Invariants.** Try `new TxId(" ")`, `new AccountId("")`, `new Transfer(id, alice, alice, 1, at)`, `new TopUp(id, alice, -1, at)`, and a null timestamp. Which cases must be rejected **before** calling the reducer?

**Exercise 3 — Sum-Preserving Transfer.** Alice has 100,000 and Bob 40,000; transfer 60,000. Compute both balances after transfer and the total; explain why journal deltas sum to 0.

**Exercise 4 — Insufficient Funds.** Alice has 100,000; attempt to transfer 100,001. Verify exception, unchanged prior snapshot Map, and unchanged `processed`. Why does a partially mutated local `Map` not corrupt the old snapshot?

**Exercise 5 — Partial Refunds.** A 120,000 Transfer has 30,000 refunded; try refunding 90,000 more and 90,001 more. State which succeeds; once fully refunded, try 1 VND more.

**Exercise 6 — Refund Wrong Receiver.** A Refund for an Alice→merchant Transfer tries to debit Bob. Why is checking Bob's sufficient balance not enough? Write the condition linking Refund to the original Transfer.

**Exercise 7 — Replay and Conflict.** Resend `TX-003` with identical payload, then send `TX-003` as a `CashOut`. Compare `applied`, journal entry count, and state.

**Exercise 8 — Timestamps and Ordering.** Send a Refund before its original Transfer, then try a Refund whose timestamp is earlier than the Transfer. Predict the errors; explain why timestamps require a trusted source in production.

**Exercise 9 — Overflow.** TopUp `Long.MAX_VALUE` into an account holding 1. What exception does `Math.addExact` throw? Why can regular `+` break invariants?

**Exercise 10 — Type vs. Existence.** Create a syntactically valid `AccountId("ghost")` not registered in `Ledger`, and attempt a transfer to it. Which validation layer catches the error?

**Exercise 11 — Journal Properties.** Add `checkOneStep`, apply each transaction, and verify deltas for TopUp, CashOut, Transfer, and Refund. Why is checking the sum of all wallets insufficient to prove the right account was credited?

**Exercise 12 — Failed Batch.** A batch has a valid TopUp followed by an insufficient-funds CashOut. `Engine.applyAll` throws. Does the initial snapshot change? Does this automatically mean two steps rolled back atomically in a database?

**Exercise 13 — Adding a Subtype.** Design `record ServiceFee(TxId id, AccountId payer, AccountId feeAccount, long amountVnd, Instant occurredAt) implements Transaction`. Update `permits`, constructor, `entriesFor`, `externalDelta`, and tests. An internal fee must emit two entries summing to 0.

**Exercise 14 — Wire Parser.** Write a parser for `kind="transfer"` with `schemaVersion=1`, requiring `id/from/to/amountVnd/occurredAt`. Test decimal string amounts, JSON numbers, negatives, overflow, unknown kinds, and extra fields.

**Exercise 15 — Concurrency.** Bob has 40,000; two workers concurrently read the same snapshot and compute two 30,000 CashOuts with different IDs. Describe the double-spending failure if storage lacks locking/revision checks; propose transaction/CAS.

**Exercise 16 — Aliasing in Records.** Add `List<String> tags` to `Transfer`. Without `List.copyOf`, what can the caller do after the transaction is applied? If elements were `StringBuilder`, why is `List.copyOf` alone insufficient?

**Exercise 17 — AoS, SoA, and Benchmarking.** Create 10,000 `Transaction` records, apply a batch, then project `kind/amount/occurredAt` into columns for statistics. Measure record creation, apply, projection, query, publish, and GC separately. Why don't the results prove sealed records have poor access speed?

**Exercise 18 — Production Code Review.** List at least five requirements before using this system in production: authorization, durable transactions, idempotency key retention, audit/outbox, schema evolution, reconciliation, limits, and concurrency. Classify what types solve vs. what infrastructure must handle.

### Reference Solutions for Selected Exercises

- **Exercise 3:** Alice 40,000, Bob 100,000, total 140,000.
- **Exercise 5:** Refunding 90,000 more reaches 120,000; 90,001 or adding 1 VND afterward is rejected.
- **Exercise 9:** `Math.addExact(1L, Long.MAX_VALUE)` throws `ArithmeticException`.
- **Exercise 10:** The ID is type-valid yet absent from `balances`; caught by state-based validation.
- **Exercise 12:** `initial` is untouched in RAM, yet there is no external I/O rollback guarantee without building transactions.
- **Exercise 15:** Two independent mutations on the same snapshot may both "succeed" computationally yet cannot both commit; synchronization is required at commit time.
- **Exercise 17:** Separate `T_construct`, `T_apply`, `T_project`, `T_query`, and `T_publish`, verifying outputs, memory, allocation/GC, and ownership.

## 19. Acceptance Report Template

| Report Section | Evidence |
| --- | --- |
| Environment | JDK version, Java 17 build/run commands |
| Problem statement | Four transaction types and per-variant invariants |
| Domain model | Sealed hierarchy, value IDs, Ledger, JournalEntry |
| Oracle | Balances 160,000 / 90,000 / 40,000; total 290,000 |
| Negative tests | Insufficient funds, invalid refund, non-positive amount, overflow |
| Idempotency | Replay matching ID/payload and same-ID conflict |
| State ownership | Old snapshots unchanged; Maps copied |
| Limitations | Missing DB/authorization, persistence, and recovery |
| Extensions | One new subtype, wire parser, or property-based tests |
| Performance measurements | If run, state machine, workload, results, and full-pipeline costs |

### A Satisfactory Design Explanation

**Strengths:** `record` clarifies each variant's components and inputs, `sealed` restricts the subtype set; `Engine.apply` takes a snapshot and returns a new state per contract, simplifying unit testing and replay.

**Declared limitations:** Copying Maps on every transaction does not scale directly to very large systems; in-RAM state has no durable commit; multi-worker contention is not addressed; `Ledger`'s canonical constructor does not prove full historical validity. Authorization, durable outbox, reconciliation, and multi-tenancy are absent.

**Evolution path:** keep sealed commands at the boundary with versioned validation/parsing; persist journal and processed IDs atomically with state updates; build read projections per access pattern and benchmark real workloads. Never optimize by slogan just because "records are lightweight" or "SoA is always fast."

## 20. Summary

**`record` and `sealed interface` turn contracts into verifiable code structures.** Instead of one object full of situational nullable fields, each subtype holds only the data required by that transaction. Constructors enforce history-independent invariants; reducers enforce state-dependent rules such as balances, refund caps, and idempotency. Output is a new snapshot that never mutates snapshots already held by readers.

~~~text
Validate external data
    → Construct valid subtype record
    → Apply to Ledger snapshot
    → Check balance / refund / overflow / idempotency
    → Return new Ledger + journal
    → Commit atomically in production storage
    → Publish projection / snapshot
    → Test and reconcile against oracle
~~~

When processing at large scale, you can evaluate batching, SoA, ECS-style ownership, or SIMD for structurally suitable analytics tasks. Yet **performance never replaces correctness**: senders must be debited accurately, receivers credited accurately, refunds capped to the original transfer, replays deduplicated, and all changes bound by explicit commit boundaries. **A clear-contract data model is the foundation for safe optimization.**
