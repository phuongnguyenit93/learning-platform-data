# Designing and Testing Multi-Document Money Transfers or Stock Reservations

In the **SPRING_DATA_COUCHBASE** module, Spring Data provides `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, and reactive APIs for document access. In the **Transactions** chapter, one of the most important scenarios is **multiple documents having to change together to preserve a business invariant**. Two classic examples are **internal money transfers between two wallets** and **stock reservations for an order spanning multiple SKUs**.

For a money transfer, completion must never be reported if the source wallet was debited while the target wallet was not credited. For stock reservations, an order with two SKUs must never be confirmed when only the first SKU was reserved; at the same time, you must never oversell available stock when two customers order nearly simultaneously.

This lesson guides you through **designing document models, defining invariants, selecting transaction boundaries, protecting against duplicate commands, controlling conflicts, implementing with Spring Data/SDK, and writing tests capable of catching partial commits**. The scope covers Couchbase and supported Spring Data integrations; bank transfers, queues, or external databases require separate saga/outbox workflows and **do not automatically belong to Couchbase transactions**.

> **Core design principle:** Never measure transaction quality by the presence of `@Transactional` or a `saveAll` call. Measure it by **final invariants**, **the set of operations actually participating in the same context**, and **integration test outcomes under failures, retries, or contention**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write verifiable invariants for **money transfers** and **multi-document stock reservations**.
2. Choose **document keys, buckets/scopes/collections**, and transaction boundaries aligned with business rules.
3. Distinguish **multi-document atomicity**, single-document CAS/`@Version`, and duplicate prevention via idempotency keys.
4. Represent money using **integer minor units** and avoid `double` precision errors.
5. Maintain **debit–credit** balance in internal money transfers, binding a transfer marker and ledger entries in the same commit.
6. Model inventory with `onHand`, `reserved`, `available`, and reservation states to prevent overselling.
7. Write SDK transactions using `cluster.transactions().run(ctx -> ...)` and `ctx.get`/`ctx.insert`/`ctx.replace`.
8. Understand the conditions for `@Transactional`, Repositories, and Template to join Couchbase transactions without mechanically assuming from annotations.
9. Recognize **write skew, hot keys, CAS conflicts, attempt retries, and ambiguous commits**.
10. Design a **state machine** to confirm, cancel, release, or expire reservations **strictly once**.
11. Write unit tests for pure math functions, forced-abort integration tests, and concurrency/duplicate/timeout tests.
12. Define pre-production acceptance criteria covering observability, permissions, timeouts, SQL++ indexes, and reconciliation.

## 2. Two Use Cases, One Lesson on Invariants

| Aspect | Money Transfer Between Two Wallets | Stock Reservation for an Order |
| --- | --- | --- |
| Minimum document set | Source wallet, target wallet | One stock document per SKU |
| Supporting documents | Transfer marker, two ledger entries, outbox | Reservation marker, reservation lines, outbox |
| Primary invariant | Total funds conserved, non-negative per policy | `reserved <= onHand`, never double-reserve a command |
| Conflicts | Multiple transfers sharing source/target | Multiple orders sharing a SKU |
| Retries | Never transfer the same `transferId` twice | Never reserve the same `orderId` twice |
| Cancellation/compensation | Reversing a transfer is **a new operation** once committed | Release reservation once, updating stock |
| Timeout outcome | Uncertain whether money moved | Uncertain whether stock was reserved |
| Mandatory tests | Atomic debit–credit + ledger + duplicate | Atomic multi-SKU + oversell + single-release |

Couchbase transactions solve **atomic commits for Couchbase mutations participating in the right context**. They **do not automatically understand** balance-conservation or available-stock formulas. Formulas must be coded into read/check/write conditions and verified under contention.

## 3. Problem A: Internal Money Transfer Between Two Wallets

Suppose documents reside at:

```text
Bucket: appdata
Scope: wallet
Collection: accounts

account::tenant-a::W001
  tenantId = tenant-a
  currency = VND
  balanceMinor = 150000
  status = OPEN

account::tenant-a::W002
  tenantId = tenant-a
  currency = VND
  balanceMinor = 50000
  status = OPEN
```

Wallet W001 transfers **40,000 minor units** to W002.

After a **confirmed commit**:

```text
W001 = 110000
W002 =  90000
Total = 200000
```

This example assumes both wallets share **the same currency**, with zero fees and no off-ledger business rules. In production, if fees, intermediary accounts, holds, or FX conversions exist, **the invariant must include all those accounts/entries** instead of oversimplifying to "two balances sum to a constant."

### 3.1. Expressing Invariants as Conditions

For transfer amount \(m\):

\[
m > 0
\]

\[
B_{\text{source}} \ge m
\]

\[
B'_{\text{source}} = B_{\text{source}} - m
\]

\[
B'_{\text{target}} = B_{\text{target}} + m
\]

\[
B'_{\text{source}}+B'_{\text{target}}
= B_{\text{source}}+B_{\text{target}}
\]

Additional conditions:

- Source and target wallets must have **distinct keys**, exist, share the same currency, and belong to an authorized tenant.
- Both wallets must be in a status permitting transfers.
- `balanceMinor` must be an overflow-checked integer.
- Each transfer intent is identified by a **stable `transferId`**.
- Never emit "transferred" notifications or increment "committed" metrics before the outcome is confirmed.

### 3.2. Why Store Money as Integers?

Never use `double` for money:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3); // false in binary floating-point representation.
```

In this example, use `long balanceMinor` and `long amountMinor`. If decimals are needed for FX rates or fees, use `BigDecimal` with **explicit scale, rounding mode, and policy**, then convert to minor units at the appropriate boundary.

Data type selection alone does not protect funds from duplicates; it prevents one class of arithmetic errors.

## 4. Problem B: Reserving Multiple SKUs for One Order

Suppose a warehouse has two stock documents in `appdata.inventory.stock`:

```text
stock::tenant-a::WH1::SKU-A
  onHand = 12
  reserved = 2
  available = 10

stock::tenant-a::WH1::SKU-B
  onHand = 8
  reserved = 1
  available = 7
```

Order `ORDER-9001` requests:

```text
SKU-A: 3 units
SKU-B: 5 units
```

If reservation succeeds:

```text
SKU-A: onHand=12, reserved=5, available=7
SKU-B: onHand= 8, reserved=6, available=2
reservation::tenant-a::ORDER-9001 = RESERVED
```

Per-SKU invariant:

\[
0 \le reserved \le onHand
\]

\[
available = onHand - reserved
\]

Order invariant: **either every required SKU is reserved alongside the reservation marker, or no SKU is reported as reserved**.

### 4.1. Why Reserving Each SKU Independently Is Wrong

```java
reserve("SKU-A", 3);  // Succeeds.
reserve("SKU-B", 5);  // Fails due to out-of-stock/timeout.
```

If `reserve` is an independent mutation, SKU-A remains held even though the order cannot be fulfilled. A multi-document transaction must encompass **all stock keys and the marker** for the same command.

### 4.2. Different Warehouses Are Different Resources

`SKU-A` in `WH1` differs from `SKU-A` in `WH2`. Keys should include tenant, warehouse, and SKU—never SKU alone if the system manages multiple warehouses.

## 5. Document Model: Designing Invariants with Clear Conflict Points

**Wallets:**

```text
appdata.wallet.accounts
  account::tenant-a::W001
  account::tenant-a::W002

appdata.wallet.transfers
  transfer::tenant-a::TRX-9001

appdata.wallet.ledger
  ledger::tenant-a::TRX-9001::debit
  ledger::tenant-a::TRX-9001::credit

appdata.wallet.outbox
  outbox::tenant-a::TransferPosted::TRX-9001
```

**Inventory:**

```text
appdata.inventory.stock
  stock::tenant-a::WH1::SKU-A
  stock::tenant-a::WH1::SKU-B

appdata.inventory.reservations
  reservation::tenant-a::ORDER-9001

appdata.inventory.outbox
  outbox::tenant-a::InventoryReserved::ORDER-9001
```

Key modeling principles:

- **Document keys** are unique **within each collection**, not globally across the cluster.
- Requests updating the same wallet or SKU must touch **the same stock/account key**.
- Markers use a deterministic key based on `transferId` or `orderId` to enforce insert-only uniqueness.
- Do not expect `SELECT COUNT(*)` over thousands of documents plus inserting a new key to guard quotas without proper conflict design.
- Generated documents like ledger/outbox must have **deterministic IDs** so callback retries never mint new business identities.

### 5.1. Balancing Wide Transactions vs. Small Models

Reserving 3 SKUs in one transaction is far easier to reason about than 3,000 SKUs in one callback. Large multi-key transactions increase round-trips, contention, timeouts, and cleanup overhead. If business rules allow, cap order lines or design explicit stateful partial fulfillment.

**Never split a transaction solely to dodge timeouts** if splitting breaks the "all-or-nothing" guarantee promised by your API.

## 6. Transaction Context: Conditions for Multiple Keys to Commit Together

In Couchbase Java SDK 3.x, synchronous transaction example:

```java
cluster.transactions().run(ctx -> {
    // Supported operations through ctx are coordinated.
});
```

Core operations:

| API | Meaning |
| --- | --- |
| `ctx.get(collection, key)` | Read document inside transaction attempt |
| `ctx.insert(collection, key, body)` | Insert-only: create key that does not yet exist |
| `ctx.replace(transactionGetResult, body)` | Replace document read through context |
| `ctx.remove(transactionGetResult)` | Delete document read through context |
| `ctx.query(...)` | Transactional SQL++ query when supported by SDK/Server version |

Conversely, regular `collection.upsert(...)` and `cluster.query(...)` **do not automatically join the context**, even if placed inside the same lambda.

### 6.1. Factors Outside Code

- Couchbase Server and Java SDK versions support distributed transactions.
- Scopes/collections, user RBAC, and transaction metadata/ATRs are properly configured.
- Query/Index Services exist when using transactional SQL++.
- Durability, timeout/expiration, and read/write sets suit the workload.
- With Spring Data, Repositories/Templates and manager must use matching integration and supported operations.
- Code samples use SDK 3.x style; exact types/overloads/exceptions must be checked against your specific dependency before compiling.

**A forced-abort integration test is stronger evidence than merely seeing a callback or annotation execute.**

## 7. Java Model for Money Transfer Commands

Define commands and receipts separately from Couchbase entities:

```java
package com.example.wallet;

public record TransferCommand(
        String transferId,
        String authorizedTenantId,
        String sourceKey,
        String targetKey,
        String currency,
        long amountMinor) {
}

public record TransferReceipt(
        String transferId,
        long sourceBalanceAfter,
        long targetBalanceAfter,
        long amountMinor,
        String currency) {
}
```

**`authorizedTenantId` must come from the authentication system**, never copied blindly from a client-supplied tenant field. If wallet permissions are per-user, also verify the user is authorized to act on source and/or target per policy.

### 7.1. Validating the Command Before Opening a Transaction

```java
private static void validateCommand(TransferCommand cmd) {
    if (cmd == null
            || cmd.transferId() == null
            || cmd.transferId().isBlank()
            || cmd.authorizedTenantId() == null
            || cmd.authorizedTenantId().isBlank()
            || cmd.sourceKey() == null
            || cmd.targetKey() == null
            || cmd.sourceKey().equals(cmd.targetKey())
            || !"VND".equals(cmd.currency())
            || cmd.amountMinor() <= 0) {
        throw new IllegalArgumentException(
                "Invalid transfer request");
    }
}
```

Format validation outside the transaction rejects malformed requests early. However, **actual document balance, wallet status, and currency** must be verified **inside the transaction attempt**, because they can change concurrently.

### 7.2. Extracting Calculation into a Pure Function

```java
public record Balances(long source, long target) {}

public static Balances move(
        long source,
        long target,
        long amount) {

    if (source < 0 || target < 0
            || amount <= 0 || source < amount) {
        throw new IllegalStateException(
                "Invalid or insufficient balance");
    }

    long nextSource = Math.subtractExact(source, amount);
    long nextTarget = Math.addExact(target, amount);

    return new Balances(nextSource, nextTarget);
}
```

`move` makes no Couchbase/HTTP calls and mutates no external state; it can be unit-tested independently. `Math.addExact` detects `long` overflow on the target wallet instead of silently overflowing.

## 8. SDK Implementation: Transfer and Ledger in the Same Transaction

The following example is **a new-transfer creation path**, not a complete duplicate-handling API implementation. Inside the same transaction, it:

- Debits the source wallet.
- Credits the target wallet.
- Creates an insert-only transfer marker.
- Writes two balanced ledger entries.

```java
package com.example.wallet;

import java.util.Objects;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public final class WalletTransferAdapter {

    private final Cluster cluster;
    private final Collection accounts;
    private final Collection transfers;
    private final Collection ledger;

    public WalletTransferAdapter(
            Cluster cluster,
            Collection accounts,
            Collection transfers,
            Collection ledger) {
        this.cluster = cluster;
        this.accounts = accounts;
        this.transfers = transfers;
        this.ledger = ledger;
    }

    public void applyNewTransfer(TransferCommand cmd) {
        validateCommand(cmd);

        String markerKey = "transfer::"
                + cmd.authorizedTenantId()
                + "::" + cmd.transferId();

        String debitKey = "ledger::"
                + cmd.authorizedTenantId()
                + "::" + cmd.transferId() + "::debit";

        String creditKey = "ledger::"
                + cmd.authorizedTenantId()
                + "::" + cmd.transferId() + "::credit";

        cluster.transactions().run(ctx -> {
            TransactionGetResult fromResult =
                    ctx.get(accounts, cmd.sourceKey());
            TransactionGetResult toResult =
                    ctx.get(accounts, cmd.targetKey());

            JsonObject from = fromResult.contentAsObject();
            JsonObject to = toResult.contentAsObject();

            String tenant = cmd.authorizedTenantId();
            if (!Objects.equals(tenant, from.getString("tenantId"))
                    || !Objects.equals(tenant, to.getString("tenantId"))) {
                throw new IllegalStateException(
                        "Wallet outside authorized tenant");
            }

            if (!"OPEN".equals(from.getString("status"))
                    || !"OPEN".equals(to.getString("status"))
                    || !cmd.currency().equals(
                            from.getString("currency"))
                    || !cmd.currency().equals(
                            to.getString("currency"))) {
                throw new IllegalStateException(
                        "Wallet locked or currency mismatch");
            }

            Long sourceAmount = from.getLong("balanceMinor");
            Long targetAmount = to.getLong("balanceMinor");
            if (sourceAmount == null || targetAmount == null) {
                throw new IllegalStateException(
                        "Wallet lacks valid balance");
            }

            Balances next = move(
                    sourceAmount, targetAmount, cmd.amountMinor());

            JsonObject marker = JsonObject.create()
                    .put("transferId", cmd.transferId())
                    .put("tenantId", tenant)
                    .put("sourceKey", cmd.sourceKey())
                    .put("targetKey", cmd.targetKey())
                    .put("currency", cmd.currency())
                    .put("amountMinor", cmd.amountMinor())
                    .put("sourceBalanceAfter", next.source())
                    .put("targetBalanceAfter", next.target())
                    .put("status", "POSTED");

            JsonObject debit = JsonObject.create()
                    .put("transferId", cmd.transferId())
                    .put("accountKey", cmd.sourceKey())
                    .put("currency", cmd.currency())
                    .put("deltaMinor", -cmd.amountMinor())
                    .put("direction", "DEBIT");

            JsonObject credit = JsonObject.create()
                    .put("transferId", cmd.transferId())
                    .put("accountKey", cmd.targetKey())
                    .put("currency", cmd.currency())
                    .put("deltaMinor", cmd.amountMinor())
                    .put("direction", "CREDIT");

            ctx.insert(transfers, markerKey, marker);
            ctx.replace(fromResult,
                    from.put("balanceMinor", next.source()));
            ctx.replace(toResult,
                    to.put("balanceMinor", next.target()));
            ctx.insert(ledger, debitKey, debit);
            ctx.insert(ledger, creditKey, credit);
        });
    }

    private static void validateCommand(TransferCommand cmd) {
        if (cmd == null || cmd.transferId() == null
                || cmd.transferId().isBlank()
                || cmd.authorizedTenantId() == null
                || cmd.authorizedTenantId().isBlank()
                || cmd.sourceKey() == null
                || cmd.targetKey() == null
                || cmd.sourceKey().equals(cmd.targetKey())
                || !"VND".equals(cmd.currency())
                || cmd.amountMinor() <= 0) {
            throw new IllegalArgumentException("Invalid command");
        }
    }

    private static Balances move(long source, long target, long amount) {
        if (source < 0 || target < 0
                || amount <= 0 || source < amount) {
            throw new IllegalStateException("Insufficient funds");
        }
        return new Balances(
                Math.subtractExact(source, amount),
                Math.addExact(target, amount));
    }

    private record Balances(long source, long target) {}
}
```

### 8.1. Conditions for This Example to Be Correct

- `accounts`, `transfers`, and `ledger` are **SDK `Collection`s** pointing to the exact Couchbase keyspaces.
- All five mutations use **`ctx` within the same transaction attempt**, never standalone SDK `collection.upsert`.
- `ctx.insert` requires transfer marker/ledger keys not to exist yet when creating.
- The callback **re-reads balances in each attempt**, never using cached external balances.
- Both wallets and ledger share the same currency; the example does not handle fees, overdrafts, FX trades, or clearing accounts.
- Production systems must also add **authorization, transaction limits, auditing, idempotency reconciliation**, testing, and monitoring per product requirements.
- `applyNewTransfer` does not yet return prior receipts when `transferId` was already processed; **never catch duplicate and re-run with a new ID**.

### 8.2. A Failure at the Last Step Must Affect the Whole Group

If `ctx.insert(ledger, creditKey, ...)` fails, we **do not** want to commit both accounts and only the debit ledger entry. That is why all four document roles (accounts, marker, debit, credit) are staged inside the same transaction context.

**Tests must deliberately inject a failure after the initial mutations** and re-read every document after abort is confirmed.

## 9. Proving Double-Entry: Balances and Ledger Are Two Invariants

For a fee-free transfer:

\[
\Delta_{\text{source}}=-m,\quad
\Delta_{\text{target}}=+m,\quad
\sum \Delta=0.
\]

Two ledger documents in the example:

```json
{
  "transferId": "TRX-9001",
  "accountKey": "account::tenant-a::W001",
  "direction": "DEBIT",
  "deltaMinor": -40000
}
```

and:

```json
{
  "transferId": "TRX-9001",
  "accountKey": "account::tenant-a::W002",
  "direction": "CREDIT",
  "deltaMinor": 40000
}
```

To verify:

- **Two-wallet balance conservation:** total before/after stays unchanged when both share currency and no fees apply.
- **Entry balance:** sum of `deltaMinor` for the transfer equals 0.
- **Right wallets:** debit binds `sourceKey`, credit binds `targetKey`.
- **No duplicate `transferId`:** only one set of entries takes effect per command.
- **Valid state:** never publish `POSTED` before the transaction commits.

### 9.1. Is the Ledger or the Balance the Source of Truth?

In a real financial system, decide explicitly:

- An immutable ledger is the **source of truth**, while balance is a projection/cache maintained under strict policies; or
- Balance and ledger coexist in one model with explicit reconciliation and auditing.

This example **illustrates transaction boundaries**, not accounting design, regulated payment processing, or real-world financial controls. Never assume two ledger rows alone suffice for every monetary operation.

## 10. Idempotency: One `transferId` Must Never Move Money Twice

Transactions protect **one execution**, yet do not prevent clients from resending the same command after an HTTP timeout.

Key pattern:

```text
transfer::tenant-a::TRX-9001
```

Once `ctx.insert` writes the marker inside the transaction, a second request with the same key **cannot auto-insert again**. That forms the basis for duplicate handling.

| Case | Application Behavior |
| --- | --- |
| `transferId` absent, valid request | Execute new transaction |
| `transferId` exists, **matching** payload, confirmed outcome | Return prior receipt, zero mutations |
| `transferId` exists, **different** payload | Report ID conflict |
| `transferId` missing right after ambiguous commit error | **Inconclusive**; perform bounded reconciliation |
| Prior transaction confirmed aborted | May retry same `transferId` per policy |
| New `transferId` with same amount and wallets | New intent; enforce ID issuance at the edge |

### 10.1. Never Precheck Then Upsert

```java
if (!transfers.exists(markerKey).exists()) {
    transfers.upsert(markerKey, marker);
}
```

Two requests can both see "does not exist" and both execute mutations. `upsert` can also overwrite a previous marker. Use **insert-only at mutation time**, in the same transaction as balances/ledger.

### 10.2. Never Return Duplicate Success Merely Because the Key Exists

```text
TRX-9001: W001 -> W002, 40000 VND
TRX-9001: W001 -> W003, 80000 VND
```

Two commands share an ID yet have different content. Compare tenant, source, target, currency, amount, and business rule version; if mismatched, **reject**. Never allow one tenant to query another tenant's receipt simply by guessing `transferId`.

### 10.3. Marker Retention Is Part of the Contract

If a marker's TTL is shorter than HTTP/broker retry windows, an old request can re-apply after the marker vanishes. Pick retention matching retry, reconciliation, audit, and business windows; **never casually put a few-minute TTL** on critical transfer markers.

## 11. Ambiguous Commits: A Transaction May Have Committed Despite Caller Timeout

Timeline:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant DB as Couchbase
    C->>A: transfer(TRX-9001)
    A->>DB: transaction stages accounts + ledger + marker
    DB-->>DB: Commit may have been decided
    Note over A,DB: Lost acknowledgment near commit
    A-->>C: UNKNOWN / timeout
    C->>A: Retry same TRX-9001
    A->>DB: Reconcile transfer marker and receipt
    DB-->>A: Outcome determined once evidence suffices
    A-->>C: Prior receipt or verification-pending status
```

**HTTP 504, `Mono.timeout`, or network exceptions do not prove rollback.** If commit succeeded while the response dropped, retrying with a new `transferId` creates a second transaction that is valid at the Couchbase layer yet violates business intent.

### 11.1. Suggested API Contract

```text
POST /wallet/transfers
  body: transferId + source + target + amount
  -> COMMITTED(receipt) | REJECTED(reason) | UNKNOWN(transferId)

GET /wallet/transfers/{transferId}
  -> COMMITTED(receipt) | REJECTED | UNKNOWN / IN_PROGRESS
```

This is a **proposed application API**, not a built-in Couchbase endpoint.

### 11.2. Never Treat an Immediately Absent Marker as Confirmed Abort

After a commit-phase failure, the transaction may still be finalizing or cleaning up. One lookup finding no marker is insufficient to prove the transfer never applied; handle per **SDK/version outcome, read path, and reconciliation procedure**.

## 12. Contention: Two Transfers on the Same Source

Suppose W001 has 100,000 units, and simultaneously:

- Transfer A wants to transfer 70,000.
- Transfer B wants to transfer 60,000.

If both read 100,000 and write independently, updates can be lost or source can go negative. With **transaction-aware operations on the same account key**, conflict/attempt handling coordinates per SDK contract. An attempt may retry/abort; on a fresh attempt, **re-read balance and re-check sufficient funds**.

```text
Illustrative schedule:

A: reads W001 = 100000
B: reads W001 = 100000
A: stages W001 = 30000
B: stages W001 = 40000
→ Contention on the same document
→ SDK detects conflict/retries/aborts depending on version and actual schedule
→ Remaining request re-reads balance, likely REJECTED
```

**Business expectation:** no transfer is reported committed if sufficient-funds validation is violated. Total funds across involved wallets/ledger remain conserved across actually committed transactions.

### 12.1. Callbacks Must Be Side-Effect-Safe

Never send emails, call banks, increment "committed" metrics, or generate random `transferId`s inside a retryable callback. Only reads/writes supported by Couchbase transactions participate in context commit/abort.

### 12.2. Never Retry Stale Entities

If Spring Data `@Version` reports a CAS conflict, retrying the exact same object carrying stale CAS accomplishes nothing. **Re-read, re-check, and recompute** with fresh data; retries must be bounded.

## 13. Inventory Problem: Choosing How to Represent Quantities

Two common representations:

### 13.1. Store `onHand` and `reserved`

```json
{
  "tenantId": "tenant-a",
  "warehouseId": "WH1",
  "sku": "SKU-A",
  "onHand": 12,
  "reserved": 2
}
```

`available` is computed as `onHand - reserved`. This keeps the example simple and avoids storing three fields that could drift out of sync.

### 13.2. Store `available` Directly

Some systems store `available` too for fast reads. In that case, invariants must specify **synchronized** updates across `onHand`, `reserved`, and `available`. If a mutation increments `reserved` while forgetting to decrement `available`, data contradicts itself.

**In this lesson:** store `onHand` and `reserved`, computing `available` with integers after reading.

### 13.3. On-Hand and In-Transit Are Not the Same State

In-transit, damaged, returned, or other-warehouse stock may not be sellable. If a real model includes `damaged`, `allocated`, and `inTransit` quantities, the availability invariant must incorporate them. Never copy this lesson's simplified formula directly onto every ERP system.

## 14. Reservation Command: Normalizing Lines Before the Transaction

An order can contain duplicate SKUs across two lines:

```json
{
  "orderId": "ORDER-9001",
  "lines": [
    {"stockKey": "stock::tenant-a::WH1::SKU-A", "quantity": 2},
    {"stockKey": "stock::tenant-a::WH1::SKU-A", "quantity": 1},
    {"stockKey": "stock::tenant-a::WH1::SKU-B", "quantity": 5}
  ]
}
```

Before the transaction:

1. Validate tenant/`orderId` and cap line count.
2. Check `quantity > 0`, integer `long` quantity.
3. **Merge lines with duplicate `stockKey`:** SKU-A needs 3, rather than reserving twice in a loop.
4. Use `Math.addExact` when summing quantities to catch overflow.
5. Sort keys in a deterministic order so code/tests compare cleanly; **do not claim sorting alone eliminates all conflicts**.
6. Keep a **canonical payload/line list** to compare duplicate requests.
7. Reject orders with excessive key counts to prevent overly wide transactions.

### 14.1. Example Command Structure

```java
package com.example.inventory;

import java.util.List;

public record ReserveLine(
        String stockKey,
        long quantity) {
}

public record ReserveCommand(
        String orderId,
        String authorizedTenantId,
        List<ReserveLine> lines) {
}

public record ReservedStock(
        String stockKey,
        long reservedAfter) {
}
```

In real deployments, never let clients freely supply a `stockKey` belonging to another tenant. Resolve keys from authorized tenant/warehouse/SKU inputs, then cross-check the actual document inside the transaction.

## 15. Pure Function to Compute Availability and Check Overselling

```java
public record StockAfter(
        long onHand,
        long reserved) {

    public long available() {
        return Math.subtractExact(onHand, reserved);
    }
}

public static StockAfter reserve(
        long onHand,
        long reserved,
        long quantity) {

    if (onHand < 0 || reserved < 0
            || reserved > onHand || quantity <= 0) {
        throw new IllegalStateException(
                "Invalid stock quantities");
    }

    long available = onHand - reserved;
    if (available < quantity) {
        throw new IllegalStateException(
                "INSUFFICIENT_AVAILABLE_STOCK");
    }

    long nextReserved = Math.addExact(
            reserved, quantity);
    return new StockAfter(onHand, nextReserved);
}
```

Key boundary tests:

| State | Requested Quantity | Expected |
| --- | --- | --- |
| `onHand=12, reserved=2` | 3 | `reserved=5, available=7` |
| `onHand=8, reserved=1` | 7 | `reserved=8, available=0` |
| `onHand=8, reserved=1` | 8 | Rejected |
| `onHand=8, reserved=9` | 1 | Rejected due to invalid data |
| `quantity=0` | 0 | Rejected |
| `quantity=-1` | -1 | Rejected |
| Values near `Long.MAX_VALUE` | Large | Check overflow and domain limits |

The math function can be unit-tested without Couchbase. However, unit tests **do not prove** both SKUs commit together; real transaction integration tests are required.

## 16. SDK Transaction Reserving Multiple SKUs: Two Phases in One Attempt

A readable strategy:

**Logical phase 1 — read/validate:** read **all stock documents**, compute required amounts, and verify every SKU has enough stock.

**Logical phase 2 — stage mutations:** insert the marker and replace all stock documents within **the same transaction attempt**.

These are **two logical phases in one transaction's business code**, not XA two-phase commit. The SDK still manages commit/abort.

```mermaid
flowchart TD
    A["ReserveCommand ORDER-9001"] --> B["Normalize & sort lines"]
    B --> C["Open SDK transaction ctx"]
    C --> D["ctx.get all stock keys"]
    D --> E{"Every SKU has enough available?"}
    E -->|"No"| F["Abort / business rejection"]
    E -->|"Yes"| G["ctx.insert reservation marker"]
    G --> H["ctx.replace all stock documents"]
    H --> I["Commit transaction"]
    I --> J["RESERVED / confirmed outcome"]
```

### 16.1. Why Read Everything Before Writing?

In the 2-SKU example, if SKU-B is short, you can reject before staging SKU-A. Even if SKU-A was staged first and an exception thrown afterward, a proper SDK transaction still aborts the group; yet **read–validate all–stage all** is easier to reason about and test.

### 16.2. Never Use `findAll` and Mutate Outside the Transaction

If `findAll`/queries read stock documents **outside the transaction context**, state can shift before writes occur. When SKU keys are known, use **KV `ctx.get` per key inside the attempt** and let conflict detection handle contention.

## 17. Illustrative SDK Code: Reserving the Whole Cart

The snippet assumes the command has already been **normalized** into `ReserveLine` items with distinct keys and valid quantities. Tenant/key verification and marker creation are explicit inside the method.

```java
package com.example.inventory;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public final class InventoryReservationAdapter {

    private final Cluster cluster;
    private final Collection stock;
    private final Collection reservations;

    public InventoryReservationAdapter(
            Cluster cluster,
            Collection stock,
            Collection reservations) {
        this.cluster = cluster;
        this.stock = stock;
        this.reservations = reservations;
    }

    private record PendingUpdate(
            TransactionGetResult current,
            JsonObject body,
            long nextReserved) {
    }

    public void reserveNewOrder(ReserveCommand command) {
        validateNormalizedCommand(command);

        String markerKey = "reservation::"
                + command.authorizedTenantId()
                + "::" + command.orderId();

        cluster.transactions().run(ctx -> {
            List<PendingUpdate> updates =
                    new ArrayList<>();
            JsonArray markerLines = JsonArray.create();

            // Step 1: read + validate every SKU.
            for (ReserveLine line : command.lines()) {
                TransactionGetResult current =
                        ctx.get(stock, line.stockKey());
                JsonObject body = current.contentAsObject();

                if (!command.authorizedTenantId()
                        .equals(body.getString("tenantId"))) {
                    throw new IllegalStateException(
                            "Stock outside authorized tenant");
                }

                Long onHand = body.getLong("onHand");
                Long reserved = body.getLong("reserved");
                if (onHand == null || reserved == null) {
                    throw new IllegalStateException(
                            "Missing inventory data");
                }

                StockAfter next = reserve(
                        onHand, reserved, line.quantity());

                updates.add(new PendingUpdate(
                        current, body, next.reserved()));

                markerLines.add(JsonObject.create()
                        .put("stockKey", line.stockKey())
                        .put("quantity", line.quantity()));
            }

            // Step 2: insert-only marker + all stock updates.
            JsonObject marker = JsonObject.create()
                    .put("orderId", command.orderId())
                    .put("tenantId", command.authorizedTenantId())
                    .put("status", "RESERVED")
                    .put("lines", markerLines);

            ctx.insert(reservations, markerKey, marker);

            for (PendingUpdate update : updates) {
                ctx.replace(update.current(),
                        update.body().put(
                                "reserved", update.nextReserved()));
            }
        });
    }

    private static void validateNormalizedCommand(
            ReserveCommand command) {
        if (command == null || command.orderId() == null
                || command.orderId().isBlank()
                || command.authorizedTenantId() == null
                || command.authorizedTenantId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()
                || command.lines().size() > 50) {
            throw new IllegalArgumentException(
                    "Invalid reservation command");
        }

        Set<String> seenKeys = new HashSet<>();
        for (ReserveLine line : command.lines()) {
            if (line == null
                    || line.stockKey() == null
                    || line.stockKey().isBlank()
                    || line.quantity() <= 0
                    || !seenKeys.add(line.stockKey())) {
                throw new IllegalArgumentException(
                        "Duplicate stock key or invalid quantity");
            }
        }
    }

    private static StockAfter reserve(
            long onHand, long reserved, long quantity) {
        if (onHand < 0 || reserved < 0
                || reserved > onHand || quantity <= 0
                || onHand - reserved < quantity) {
            throw new IllegalStateException(
                    "INSUFFICIENT_AVAILABLE_STOCK");
        }
        return new StockAfter(
                onHand,
                Math.addExact(reserved, quantity));
    }

    private record StockAfter(long onHand, long reserved) {}
}
```

**Scope of this example:** the adapter only implements **creating a new reservation**; external full normalization, keyspace/warehouse/authorization validation, duplicate handling, expiry, release/confirm, and outbox must be added as covered in the following sections.

### 17.1. Why Does `List<PendingUpdate>` Live Inside the Callback?

The list exists only within **one attempt**. If the SDK retries, the callback builds a fresh list from fresh `ctx.get` calls. Never store this list/result in a singleton field or cache for later attempts to reuse stale info.

### 17.2. Why Can Multiple SKUs Conflict Together?

One transaction modifies SKU-A and SKU-B; another transaction also modifies SKU-A. A conflict on SKU-A can cause the first transaction to retry/abort per SDK. That is necessary to avoid confirming a multi-SKU order with inconsistent quantities.

### 17.3. Never Use `saveAll` as Proof of Atomicity

Repository `saveAll` is convenient for performing multiple saves, yet **does not automatically prove** they form an ACID unit. Verify transaction context/operation support for your Spring Data version or use SDK `ctx` as shown.

## 18. Enhancement: Canonical Payloads and Per-Warehouse Limits

If the same `orderId` is resent with lines in a different order:

```text
[SKU-A: 3, SKU-B: 5]
[SKU-B: 5, SKU-A: 3]
```

They may represent **the same intent**. When comparing duplicates, canonicalize:

1. Convert keys to a uniform format.
2. Merge duplicate lines safely.
3. Sort by `stockKey`.
4. Encode quantities with deterministic integer types and formatting.
5. Cross-check tenant/`orderId` and contract fields.
6. Compute a `payloadHash` if needed, though hashing does not replace authorization.

Example marker design:

```json
{
  "orderId": "ORDER-9001",
  "tenantId": "tenant-a",
  "status": "RESERVED",
  "lines": [
    {"stockKey": "stock::tenant-a::WH1::SKU-A", "quantity": 3},
    {"stockKey": "stock::tenant-a::WH1::SKU-B", "quantity": 5}
  ],
  "payloadVersion": 1,
  "reservationExpiresAt": "2030-01-01T10:15:00Z"
}
```

`reservationExpiresAt` is an **explicitly recorded business deadline**, not implicitly synonymous with Couchbase document TTL.

## 19. Why Is a Reservation Marker Mandatory?

If you only increment `reserved` on stock documents without a reservation record:

- You do not know which order owns those units.
- You cannot determine whether a duplicate request already ran.
- You struggle to release exact per-SKU quantities upon order cancellation.
- You lack a source of truth to reconcile aggregate `reserved`.
- You cannot manage expiry/confirm/fulfill lifecycles.

Marker `reservation::tenant-a::ORDER-9001` is the **business proof** of a reservation. It must be created **in the same commit as the stock mutations**.

### 19.1. Retries with the Same `orderId`

If the previous request committed yet its response dropped, a subsequent call with the same `orderId` must never **increment `reserved` a second time**. The transaction's insert-only marker establishes the block. The service layer must look up the record, compare payloads, and return the prior state if valid.

### 19.2. Matching Marker with Different Cart

`ORDER-9001` initially reserved SKU-A:3, SKU-B:5. A request reusing the same ID for SKU-A:10 must be rejected. Never compare solely by `orderId` and return "already reserved" for a mismatched payload.

## 20. Reservation State Machine: `RESERVED`, `RELEASED`, and `CONSUMED`

Reservation does not end at marker creation. States can include:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: reserve succeeds
    RESERVED --> CONSUMED: shipment/handover confirmed
    RESERVED --> RELEASED: order cancelled
    RESERVED --> EXPIRED: expired per workflow
    CONSUMED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

**Never allow** the same reservation to jump from `RELEASED` to `CONSUMED` via a stale message, or release `reserved` twice.

### 20.1. Cancelling a Reservation Must Be a Separate Transaction

If a reservation succeeded and the user later cancels, **never roll back the already-committed reservation transaction**. Instead, run a **new transaction**:

1. `ctx.get` the reservation marker.
2. Verify status is still `RESERVED`, matching tenant and order.
3. Read all stock documents listed in the marker.
4. For each SKU, verify `reserved >= quantity`.
5. Decrement `reserved` by `quantity`.
6. `ctx.replace` reservation status to `RELEASED`.
7. `ctx.replace` all stock documents.
8. Commit.

If a second cancel request arrives, observe the marker is already `RELEASED` and **return an idempotent result** without decrementing `reserved` again.

### 20.2. Confirm/Consume Also Needs Guards

When physically shipping goods, depending on the model:

\[
onHand' = onHand - quantity,\quad
reserved' = reserved - quantity.
\]

At that point `available = onHand - reserved` may stay unchanged during consume, since the stock was already reserved earlier. Verify physical inventory, shipment state, and order state before transitioning `RESERVED -> CONSUMED`.

### 20.3. Concurrent Cancel vs. Consume

If a shipping worker and a cancel request both read `RESERVED`:

- Both must contend on **the same reservation marker**.
- Once one transaction commits, the other attempt must re-read status or receive a conflict/abort.
- Never both decrement `onHand` for consume and double-decrement `reserved` for cancel.
- If physical shipment already occurred, returning items is **a different business operation**, not simply resetting the marker.

## 21. Reservation TTL Does Not Automatically Release Stock

A dangerous architectural bug:

```text
RESERVED SKU-A: reserved increments from 2 to 5.
Attach Couchbase TTL=15 minutes to the reservation marker.
15 minutes later the marker expires automatically.
Stock SKU-A still has reserved=5.
```

**Document TTL does not automatically run a transaction to decrement `reserved` in another document.** If the marker vanishes before stock is released, you also lose the data needed to know which SKUs to restore.

### 21.1. Safe Expiration Design

- Record `reservationExpiresAt` as a business field.
- A worker finds overdue `RESERVED` reservations using an appropriate index or event workflow.
- The worker executes a **release transaction** with a status guard and idempotency.
- Only archive/delete markers per retention policy after outcomes are settled and audited.
- Run a reconciliation job recalculating `reserved` from active reservations if the system needs/supports it.
- Never treat "marker not found" after timeout as sufficient signal to bump available stock via an independent write.

### 21.2. Clock/Time Budgets

Business reservation deadlines and technical deadlines differ:

| Time Marker | Purpose |
| --- | --- |
| `reservationExpiresAt` | Business deadline to trigger release |
| Couchbase document TTL | Data retention/expiration |
| Transaction expiration | Limit on transaction attempts |
| HTTP timeout | How long client waits |
| Outbox/worker lease | Temporary worker processing claim |

Never use one configuration value to substitute for all of them.

## 22. Quotas Must Not Rely Solely on `COUNT` or Queries

Suppose a tenant may have at most 100 active reservations, currently has 99, and two requests run concurrently. If both:

```text
SELECT COUNT(*) WHERE status = "RESERVED" -> 99
INSERT reservation::A
INSERT reservation::B
```

writing two independent keys, evaluate **predicate isolation/write skew**. Never just set `Isolation.SERIALIZABLE` on `@Transactional` assuming Couchbase supports JDBC-style predicate locking.

A clearer design to prove is `quota::tenant-a`:

```json
{
  "tenantId": "tenant-a",
  "limit": 100,
  "occupied": 99
}
```

Inside the same transaction:

```text
ctx.get(quota::tenant-a)
check occupied < limit
ctx.replace(quota::tenant-a, occupied + 1)
ctx.insert(reservation::..., marker)
ctx.replace(stock keys..., nextReserved)
```

Requests for the same tenant contend on **one guard key**, instead of two requests merely writing distinct markers.

### 22.1. Guards Can Become Hot Keys

A quota guard read/written by many requests is a contention point; measure throughput/aborts/retries and consider appropriate partitioning or alternative designs. There is no zero-performance-cost "tenant-wide quota lock."

## 23. Spring Data Couchbase: Roles of Repository and Template

Entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("inventory")
@Collection("stock")
public class StockDocument {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String warehouseId;

    @Field
    private String sku;

    @Field
    private long onHand;

    @Field
    private long reserved;

    @Version
    private Long version;

    public StockDocument() {}
    // Constructors/getters/setters added per domain model.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface StockRepository
        extends CouchbaseRepository<StockDocument, String> {
}
```

A service may declare:

```java
@Service
public class InventoryApplicationService {

    private final StockRepository stockRepository;

    public InventoryApplicationService(
            StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void reserve(ReserveCommand command) {
        // Read all keys, validate, update reserved,
        // create reservation marker via supported operations.
    }
}
```

Yet **the annotation is insufficient to claim atomicity**. Verify for your exact Spring Data version:

1. `CouchbaseCallbackTransactionManager` or actual manager bean is properly configured.
2. The method is called **through the Spring proxy**, never via `this.reserve(...)` on the same target.
3. The Repository/Template operations used have **transaction support** and the right context.
4. Entities declare `@Version Long` if required by transaction integration.
5. The transaction manager does not accidentally pick a JPA manager in multi-store apps.
6. Marker creation is **insert-only**, never assuming `save` enforces reservation uniqueness.
7. Forced-abort integration tests prove operations commit/abort together.

### 23.1. When to Choose Template?

`CouchbaseTemplate` helps when you need finer control over key operations, conditions, mapping, or queries than Repository offers. Yet a Template call inside an annotated service **still requires real operation/context support**, just like Repository.

### 23.2. Never Equate Query Paths with KV Paths

`findById` generally uses KV by key. Derived queries/`@Query`/`findByQuery` typically use SQL++ with Query/Index Services. A query used to verify an invariant before writing must sit inside a version-supported transaction-aware context, or else a race exists.

## 24. `@Version` and CAS: Detect Stale Writes, Not Create Multi-Document Commits

In Spring Data Couchbase:

```java
@Version
private Long version;
```

typically carries **CAS metadata**. CAS is a document version token, not a ledger entry number or business counter.

| Scenario | How Does CAS Help? | What Else Is Needed? |
| --- | --- | --- |
| Two requests write same stock document | Detects updates based on stale copy | Recompute available, handle conflict/retry |
| Transfer money between two wallets | Detects stale updates per wallet | Transaction across both wallets + ledger |
| Cancel reservation twice | Detects some concurrent writes | Status guard + idempotency |
| Event redelivered after commit | Does not know same command already ran | Transfer/reservation marker |
| Multi-SKU order | CAS per individual SKU | Transaction protecting all SKUs |
| TTL deletes marker | Does not restore quantities | Expiration workflow/reconciliation |

**Never add `version + 1` to update CAS.** When optimistic locking fails, re-read data and recompute per business rules.

## 25. Transaction Isolation and Write Skew Must Be Verified

Couchbase distributed transactions are typically described with **read-committed isolation**. Never assume `@Transactional(isolation = Isolation.SERIALIZABLE)` is enforced by the server, and never expect `COUNT` predicates to be locked as in a relational database.

Phenomena to analyze:

- **Dirty read:** observing uncommitted mutations from another transaction.
- **Non-repeatable read:** re-reading the same key within an attempt can be affected by commits/conflicts.
- **Phantom/write skew:** two requests read the same predicate yet write different keys, breaking a set invariant.
- **Lost update:** overwriting another writer's change without CAS/transaction-aware conflict detection.
- **Read-your-own-writes:** in-transaction operations observe mutations staged in the same attempt per contract.

For money and stock, express contention through **specific document keys read/written inside the context**, making conflicts explicit and testable.

### 25.1. Never Assume Every Conflict Is Retryable

The SDK may auto-retry an attempt, yet business rejections (insufficient funds/out of stock) must **be re-evaluated** and can become final outcomes. Classify errors by SDK API/version; never infinitely retry every exception.

## 26. Reactive Transactions: Same Invariants, Different Publisher Lifecycle

WebFlux applications can use `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and, in supporting API lines, `CouchbaseTransactionalOperator`:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<StockDocument> markStock(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(StockDocument.class)
                    .one(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Stock document does not exist")))
                    .flatMap(stock -> {
                        // Illustrates transaction scope only.
                        return template.replaceById(StockDocument.class)
                                .one(stock);
                    }))
            .single();
}
```

This snippet shows operator syntax in versions where `execute(callback)` returns `Flux<T>`; it does not yet implement multi-SKU reservation logic. API signatures and transaction-supported operations must be checked against your actual version.

### 26.1. Multi-Document Pipelines Must Return Intact

Proper organizational pattern:

```java
return operator.execute(status ->
        findSourceWithinScope()
                .flatMap(source ->
                        findTargetWithinScope()
                                .flatMap(target ->
                                        validateAndReplaceBoth(source, target))));
```

This is **structural pseudocode**; helpers must actually use transaction-aware reactive operations in the same context.

Avoid:

```java
return operator.execute(status -> {
    reactiveTemplate.replaceById(StockDocument.class)
            .one(stockA)
            .subscribe(); // Detached branch!

    return reactiveTemplate.replaceById(StockDocument.class)
            .one(stockB);
});
```

A detached `subscribe()` call can finish outside the lifecycle/context tracked by the operator, breaking the guarantee that mutations commit together.

### 26.2. `Mono.when` Does Not Auto-Create a Transaction

`Mono.when(saveStockA, saveStockB)` only coordinates Publishers; it creates no transaction scope unless placed inside a supporting manager/operator. Even inside a scope, parallel execution within one attempt must be permitted by your SDK/version; for small business workflows, sequential chaining is usually easier to verify.

### 26.3. Cancellation and Retries

- Reactor `timeout` can cancel subscriptions without **confirming rollback occurred**.
- `retryWhen` can resubscribe the entire transaction pipeline and re-execute commands.
- Require stable `orderId`/`transferId`, insert-only markers, and outcome reconciliation.
- Never block the event loop with synchronous Repositories or `block()` inside reactive callbacks.

## 27. Side Effects: Never Send Money to a Bank Inside a Couchbase Transaction

**Internal transfers between Couchbase wallets** can be modeled as documents inside one transaction. However, if the next step calls a bank HTTP API, payment gateway, or writes to PostgreSQL:

```java
cluster.transactions().run(ctx -> {
    // ctx.replace source/target accounts...
    bankApi.transfer(...);  // NOT part of Couchbase commit.
});
```

This is a critical mistake: callbacks can retry and **the bank does not roll back with Couchbase**.

A cross-service workflow needs:

- Local Couchbase transaction writing business state and an **outbox event**.
- A worker calling external services with a provider-supported **idempotency key**.
- A state machine distinguishing `PENDING`, `COMMITTED`, `UNKNOWN`, and `FAILED`.
- Reconciliation after HTTP timeouts, never blindly re-calling with a fresh key.
- Sagas/compensation when steps have completed in external systems.

Likewise, publishing to Kafka or sending emails **inside a transaction callback** can emit false or duplicate events. Transactional outbox + consumer dedupe handles post-commit delivery, without promising global exactly-once automatically.

## 28. Choosing Transaction Boundaries for Multi-Warehouse Orders

If an order requests SKU-A in WH1 and SKU-B in WH2, ask:

1. Do both stock documents reside in the same Couchbase deployment/transaction scope supported by the SDK?
2. Is **all-or-nothing** required across both warehouses?
3. Does the user accept **partial fulfillment**?
4. If shipping from another warehouse is a separate service, is this a **saga** rather than one local transaction?
5. Do multiple warehouses/SKUs make the transaction too wide or contention too high?

**Never split a transaction to boost throughput** if the API contract still claims "all order items reserved" when one SKU was actually not held.

### 28.1. Partial Fulfillment Is a Separate Business Choice

If partial reservation is permitted:

```text
ORDER-9001
  SKU-A: RESERVED 3
  SKU-B: BACKORDER 5
status = PARTIALLY_RESERVED
```

you must have an **explicit state machine and clear response**, never presenting it as a failed transaction/full auto-rollback. This is a different contract from an all-or-nothing reservation.

## 29. SQL++ and Indexes: Performance Tuning Must Not Override Invariants

Finding expired reservations or displaying stock by tenant often requires SQL++.

Example:

```sql
SELECT META(r).id AS documentKey,
       r.tenantId,
       r.orderId,
       r.reservationExpiresAt
FROM `appdata`.`inventory`.`reservations` AS r
WHERE r.status = "RESERVED"
  AND r.reservationExpiresAt <= $now;
```

Index:

```sql
CREATE INDEX ix_reservation_status_expiry
ON `appdata`.`inventory`.`reservations` (
    status,
    reservationExpiresAt
);
```

Notes:

- Query Service and Index Service must be running with matching indexes.
- `REQUEST_PLUS` governs scan consistency, **not transaction creation**.
- Workers scanning expired reservations may encounter concurrently modified data.
- Each reservation processed by a worker must **be re-read by key inside a transaction**, checking status and expiry before releasing stock.
- If two workers spot the same reservation, **status guards + conflict handling** prevent double-releasing.
- Never use `SELECT COUNT(*)` followed by out-of-context mutations to protect stock/quotas.

### 29.1. Key Lookups Do Not Need Secondary Indexes

With a known `orderId`/`transferId`, KV lookup is the direct choice. Never turn every marker check into a SQL++ query and inject index lag into the critical decision path.

## 30. Timeouts, Transaction Expiration, and Durability

Each deadline has a distinct meaning:

| Deadline/Config | Meaning |
| --- | --- |
| Transaction expiration | Limit on SDK transaction lifecycle |
| KV timeout | Limit on a single operation |
| SQL++ query timeout | Limit on a query |
| Spring `@Transactional(timeout)` | Request to manager; do not assume SDK mapping |
| Reactor `timeout` | Publisher/subscriber deadline |
| HTTP gateway timeout | Caller gives up waiting; backend may still commit |
| Reservation expiry | Business deadline for holding stock |
| Marker retention TTL | Window for preventing duplicates/replays |

**Timeouts do not prove rollback.** Near commit, **ambiguous commits** can occur. Use stable IDs and `GET`/reconciliation paths to determine outcomes.

Durability specifies storage acknowledgment/fault-tolerance levels per topology; **it does not turn two independent KV calls into a transaction**.

### 30.1. Transaction Metadata and ATRs

Couchbase distributed transactions use metadata such as the **Active Transaction Record (ATR)** and cleanup processes. Ensure RBAC covers business data and metadata per configuration, and never manually delete ATRs to "unstick transactions."

### 30.2. Optimization Starts from the Model

If a transaction reserving 50 SKUs frequently expires/conflicts:

- Measure hot keys, document/read-write set sizes, and per-operation latencies.
- Re-examine stock partitioning across warehouses/SKUs and quota guards.
- Cap line counts and attempt counts.
- Consider partial fulfillment/sagas if contracts permit.
- Check network/indexes and cluster resources.
- **Never simply raise every timeout** while ignoring contention.

## 31. Testing Strategy: Three Layers of Evidence

Never mock Repositories and conclude transactions work.

| Layer | What It Tests | What It Cannot Prove |
| --- | --- | --- |
| **Unit tests** | Money/stock formulas, validation, canonical payloads, state transitions | Couchbase commit/abort |
| **Couchbase integration tests** | SDK/Spring transaction participation, rollbacks, conflicts, duplicates, visibility | Broker/payment behavior outside DB |
| **End-to-end / failure injection** | HTTP response loss, outbox relay, timeouts, inventory expiry worker, recovery | Cannot replace lower-layer intrinsic invariant tests |

A good test must capture **before-state, fault-inducing action, after-state, and invariant**. Exceptions or logs alone are insufficient.

### 31.1. Tests Must Isolate Data

- Each test creates its own keys or tenant namespace.
- Reset fixtures cleanly; never touch production documents.
- Wait for transaction outcomes to settle before reading back.
- Wait for **all concurrent tasks** to complete before checking final invariants.
- Separate intentional abort tests from network-fault ambiguous commit tests.

## 32. Money Unit Tests: Arithmetic Precision and Boundary Data

JUnit 5 example for `move`:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class TransferMathTest {

    @Test
    void movingFortyThousandConservesTotal() {
        Balances next = move(150000L, 50000L, 40000L);

        assertEquals(110000L, next.source());
        assertEquals(90000L, next.target());
        assertEquals(200000L,
                Math.addExact(next.source(), next.target()));
    }

    @Test
    void insufficientBalanceIsRejected() {
        assertThrows(IllegalStateException.class,
                () -> move(100L, 20L, 101L));
    }

    @Test
    void nonPositiveAmountIsRejected() {
        assertThrows(IllegalStateException.class,
                () -> move(100L, 20L, 0L));
    }

    @Test
    void overflowInTargetIsDetected() {
        assertThrows(ArithmeticException.class,
                () -> move(100L, Long.MAX_VALUE, 1L));
    }
}
```

Assumes `Balances` and `move` are imported from the domain class in Section 7. You can add property-based tests across all non-negative balances in the valid range to verify:

\[
B'_A+B'_B=B_A+B_B
\]

Use `Math.addExact` in test assertions as well to detect overflow.

### 32.1. Do Not Naively Sum the Entire Bucket as an Invariant

If other transactions run concurrently on the cluster, bucket-wide sum queries can shift between reads. Tests should read documents belonging to **an isolated fixture** after all test requests finish, or use appropriate snapshot/transaction-aware reads to avoid false failures.

## 33. Inventory Unit Tests: Available Quantities

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class StockMathTest {

    @Test
    void reserveReducesAvailable() {
        StockAfter next = reserve(12L, 2L, 3L);

        assertEquals(12L, next.onHand());
        assertEquals(5L, next.reserved());
        assertEquals(7L, next.available());
    }

    @Test
    void exactlyAvailableCanBeReserved() {
        StockAfter next = reserve(8L, 1L, 7L);

        assertEquals(8L, next.reserved());
        assertEquals(0L, next.available());
    }

    @Test
    void insufficientStockIsRejected() {
        assertThrows(IllegalStateException.class,
                () -> reserve(8L, 1L, 8L));
    }

    @Test
    void invalidReservedValueIsRejected() {
        assertThrows(IllegalStateException.class,
                () -> reserve(8L, 9L, 1L));
    }
}
```

Assumes `reserve` from Section 15. Never assert only "no exception thrown"; assert exact **`onHand`, `reserved`, and `available`**.

## 34. Money Transfer Integration Test: Happy Path

Prepare test Couchbase:

```text
wallet.accounts:
  W001 balanceMinor = 150000
  W002 balanceMinor = 50000

wallet.transfers:
  TRX-9001 does not exist

wallet.ledger:
  debit/credit TRX-9001 do not exist
```

Example:

```java
@Test
void transferCommitsTwoBalancesAndLedger() {
    TransferCommand cmd = new TransferCommand(
            "TRX-9001", "tenant-a",
            "account::tenant-a::W001",
            "account::tenant-a::W002",
            "VND", 40000L);

    adapter.applyNewTransfer(cmd);

    long source = accounts.get(cmd.sourceKey())
            .contentAsObject().getLong("balanceMinor");
    long target = accounts.get(cmd.targetKey())
            .contentAsObject().getLong("balanceMinor");

    JsonObject debit = ledger.get(
            "ledger::tenant-a::TRX-9001::debit")
            .contentAsObject();
    JsonObject credit = ledger.get(
            "ledger::tenant-a::TRX-9001::credit")
            .contentAsObject();
    JsonObject marker = transfers.get(
            "transfer::tenant-a::TRX-9001")
            .contentAsObject();

    assertEquals(110000L, source);
    assertEquals(90000L, target);
    assertEquals(0L, Math.addExact(
            debit.getLong("deltaMinor"),
            credit.getLong("deltaMinor")));
    assertEquals("POSTED", marker.getString("status"));
}
```

Assumes JUnit 5, SDK, and fixtures configured. **The primary check is re-reading Couchbase data after commit**, not merely inspecting a return value from the callback.

## 35. Money Transfer Integration Test: Forced Abort After the First Mutation

A critical test is throwing an error before commit **after staging the source mutation**, ensuring it does not commit alone.

```java
public void debitThenAbortForTest(
        Cluster cluster,
        Collection accounts,
        String sourceKey) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult from = ctx.get(
                accounts, sourceKey);
        JsonObject body = from.contentAsObject();

        long current = body.getLong("balanceMinor");
        ctx.replace(from,
                body.put("balanceMinor", current - 40000L));

        throw new IllegalStateException(
                "FORCED_ABORT_TEST_ONLY");
    });
}
```

Test:

```java
@Test
void abortDoesNotPublishDebitAlone() {
    assertThrows(RuntimeException.class,
            () -> debitThenAbortForTest(
                    cluster,
                    accounts,
                    "account::tenant-a::W001"));

    long source = accounts.get(
            "account::tenant-a::W001")
            .contentAsObject().getLong("balanceMinor");

    long target = accounts.get(
            "account::tenant-a::W002")
            .contentAsObject().getLong("balanceMinor");

    assertEquals(150000L, source);
    assertEquals(50000L, target);
    // Ledger/transfer marker from the aborted attempt
    // must not appear as committed either.
}
```

**Never assert `assertThrows` alone.** A non-transactional method can also debit source and throw; only re-reading data and verifying source remains 150,000 proves the tested write path aborted properly.

### 35.1. Distinguish Intentional Abort from Ambiguous Commit

Throwing an error **inside the callback before commit** tests deterministic aborts. Losing network/ack during commit can yield `UNKNOWN`; never use such a timeout as proof of rollback.

## 36. Inventory Integration Test: Reserve Two SKUs or Reserve Nothing

Fixture:

```text
SKU-A: onHand=12, reserved=2
SKU-B: onHand=8, reserved=1
ORDER-9001: marker does not exist
```

**Happy path:** reserve A:3, B:5; after commit:

```text
SKU-A: reserved=5, available=7
SKU-B: reserved=6, available=2
ORDER-9001: RESERVED
```

**Failure path:** change fixture B to `onHand=4, reserved=1`, available only 3. Requesting B:5 must be rejected:

```text
SKU-A: reserved remains 2
SKU-B: reserved remains 1
ORDER-9001: marker is not committed
```

Even though code read/validated A before discovering B was short, A **must not** be reserved independently.

### 36.1. Test Failure After Staging One Stock Document

Create a test-only path:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult a = ctx.get(stock, keyA);
    JsonObject body = a.contentAsObject();

    ctx.replace(a,
            body.put("reserved",
                    body.getLong("reserved") + 3L));

    throw new IllegalStateException(
            "FORCED_ABORT_AFTER_FIRST_STOCK");
});
```

After the error, re-read stock A, stock B, and marker; all must reflect **the pre-attempt state**. This test catches operations escaping the transaction context.

## 37. Inventory Concurrency Test: Never Oversell

Suppose `SKU-A`:

```text
onHand = 10
reserved = 0
available = 10
```

Two orders compete:

```text
ORDER-X: reserve 7
ORDER-Y: reserve 6
```

If both succeeded, `reserved=13 > onHand=10`, violating the invariant. Concurrency test:

1. Create an isolated fixture.
2. Launch both requests nearly concurrently using an executor or test harness.
3. Let SDK conflict/attempt handling run per policy; never assume which request wins.
4. Wait for **both to finish**.
5. Read stock and X/Y markers.
6. Assert `0 <= reserved <= onHand`.
7. Assert the total quantity across active `RESERVED`/`CONSUMED` markers per the model matches `reserved` in the isolated fixture.
8. Assert two `RESERVED` markers are never published when combined demand exceeds available.
9. Classify each request's outcome: `COMMITTED`, `REJECTED`, or error/`UNKNOWN` needing reconciliation.
10. Record attempt counts, conflicts, and latency to diagnose contention.

**Never force two retried callbacks to wait on an unbounded barrier**; if one callback retries after the other finished, the barrier can deadlock the test. Use explicit timeouts and cleanup in the harness.

## 38. Duplicate and Idempotency Tests for Both Use Cases

Test according to the matrix:

| Scenario | Money Transfer | Stock Reservation |
| --- | --- | --- |
| First submission | Source/target/ledger/marker commit together | All stock docs/marker commit together |
| Resend same ID + payload | Return receipt, **do not debit twice** | Return reservation, **do not increment `reserved`** |
| Same ID with different payload | ID conflict | ID conflict |
| Two concurrent requests, same ID | Only one intent takes effect | Only one reservation takes effect |
| HTTP timeout after commit | Reconcile by `transferId` | Reconcile by `orderId` |
| SDK retries callback | Re-read balances, no external side effects | Re-read stock, no external side effects |
| Marker TTL too short | Risk of double debit | Risk of double reservation |
| Receipt uncertain | `UNKNOWN`, status lookup | `UNKNOWN`, status lookup |

### 38.1. Never "Swap IDs to Retry Through"

If marker insert reports a duplicate or the transaction outcome is uncertain, never generate a fresh `transferId`/`orderId` to retry. That creates a **new business intent** that can debit or hold stock a second time.

### 38.2. Deterministic Response-Loss Test

After a transaction **committed successfully**, deliberately prevent the HTTP layer from **returning the response**. Client retries the exact ID; the service must read the marker/receipt and return the prior outcome without touching balances/`reserved` again.

This tests idempotency at **the application layer**, without pretending to reproduce every network-level SDK ambiguous commit scenario.

## 39. Cancel, Release, and Expiry Tests: Never Decrement `reserved` Twice

For a `RESERVED` reservation:

1. First release call → decrements each SKU by exact quantity; marker becomes `RELEASED`.
2. Second release call → marker is already `RELEASED`; quantities stay unchanged.
3. Concurrent release vs. consume → **only one valid state transition** commits.
4. Duplicate expiry worker run → idempotent, no double-release.
5. Already `CONSUMED` reservation → ordinary release rejects or routes to a return/refund flow per policy.
6. Redelivered `InventoryReserved` message after release → does not resurrect the marker.
7. Marker still `RESERVED` while stock doc missing → report inconsistency for reconciliation; never silently fabricate stock.

### 39.1. Invariant Reconciling `reserved`

Under a model where `reserved` equals total held quantity, verify on an isolated fixture:

\[
reserved(\text{SKU})
= \sum_{\text{active reservations}}
quantity(\text{SKU})
\]

In real systems, account for intermediate states, late events, archives, multiple warehouses, and in-flight transactions. Never run an asynchronous SQL++ count/index query treating it as a cluster-wide snapshot without defining consistency.

## 40. Error Matrix to Verify Before Production

| Failure Point | Expected Behavior |
| --- | --- |
| Source wallet not found | No mutations on target wallet/ledger |
| Target wallet locked | No debit on source |
| Currency mismatch | Rejected, no transfer |
| Target balance addition overflows | Entire transfer aborts |
| `ctx.insert` marker duplicate | No second transfer; compare payload |
| Error after staging debit, before credit | No partial ledger/balance commit |
| Two transfers contend on same source | Source never negative, no lost updates |
| SKU-B insufficient stock | SKU-A not held alone |
| Two orders contend on SKU-A | No oversell |
| Duplicate `orderId` | `reserved` not incremented twice |
| Second release | `reserved` not decremented twice |
| Concurrent consume and cancel | Never both consume and release |
| Reservation TTL expired | Expiry worker releases via transaction, not via marker deletion |
| Lost HTTP response after commit | Reconcile by ID, no repeat mutation |
| SDK commit ambiguous | Return `UNKNOWN` when evidence is missing |
| SQL++ query missing index | Clear error; never treat query timeout as empty data |
| Wrong scope/collection | Test catches keyspace mismatch |
| Missing transaction metadata permissions | Fails diagnosably; no fake `NOT_FOUND` |
| Pre-commit email side effect | Test exposes risk of false/duplicate notifications |
| Reactive child `subscribe()` | Test catches operations escaping transaction lifecycle |

**Test suites must cover both success paths and failure boundaries.** A happy-path test alone does not prove invariants hold under contention.

## 41. Observability and Operations

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `transfers_committed_total` | Confirmed money transfers, counted by business ID |
| `transfer_duplicates_total` | Duplicate requests with matching payload |
| `transfer_id_conflicts_total` | One ID reused for a different payload |
| `transfer_unknown_total` | Unclear commits requiring reconciliation |
| `reservation_committed_total` | Confirmed order reservations |
| `reservation_rejected_insufficient_total` | Rejections due to insufficient stock |
| `inventory_release_duplicates_total` | Duplicate releases safely skipped |
| `inventory_oversell_invariant_violations` | Critical alert if `reserved > onHand` |
| `transaction_attempts_total` | SDK callback/attempt count, distinct from business commits |
| `transaction_conflicts_total` | Contention on wallet/stock/guard keys |
| `transaction_aborts_total` | Aborts with confirmed outcome |
| `transaction_expired_total` | Transactions exceeding expiration |
| `transaction_commit_ambiguous_total` | Uncertain outcomes |
| `transaction_latency_p95_p99` | Time until confirmed outcome |
| `reservation_expiry_backlog` | Overdue reservations awaiting release |
| `reconciliation_age` | Duration `UNKNOWN` markers/receipts remain unresolved |

Never log sensitive information like card numbers, access tokens, full document bodies, or excessive customer data. Tracing should use `transferId`, `orderId`, protected tenant IDs, and request correlation IDs.

### 41.1. Counting Attempts vs. Counting Commits

If a callback retries three times before committing once, never increment `transfers_committed_total` three times. Likewise, an expiry worker retrying must not record three released reservations.

## 42. Design and Testing Checklist Before Production

### 42.1. Business Logic

- [ ] Express invariants explicitly: conserved funds/balanced ledger, `reserved <= onHand`.
- [ ] Pick sources of truth for balances, ledger, stock, and reservations.
- [ ] Bound amounts/quantities; prevent overflow and cross-currency/cross-tenant mixing.
- [ ] Finalize policies for fees, overdrafts, partial fulfillment, and expiry.
- [ ] Define states for transfers/reservations and valid transitions.
- [ ] Have stable IDs, duplicate/payload-conflict handling, and status/reconciliation APIs.

### 42.2. Transactions

- [ ] All documents requiring all-or-nothing sit in the same transaction-aware context.
- [ ] Never mix out-of-context SDK `collection.upsert`/`cluster.query`.
- [ ] SDK/Server/Spring Data/Boot versions genuinely support transactions.
- [ ] Spring proxy/manager is right; Repository/Template operations tested.
- [ ] Bucket/scope/collection and RBAC/ATR permissions verified.
- [ ] Callbacks are retry-safe with zero side effects outside Couchbase.
- [ ] Short transactions, bounded key counts, and understood deadlines.
- [ ] CAS/`@Version` never substituted for multi-document atomicity.

### 42.3. Testing

- [ ] Unit tests for amounts/quantities and overflow-checked arithmetic.
- [ ] Happy path for money transfer and two-SKU reservation.
- [ ] Forced abort after first mutation, re-reading every document.
- [ ] Concurrency: two transfers on one source, two orders on one SKU.
- [ ] Sequential and concurrent duplicates; same ID/different payload.
- [ ] Release/consume/expiry: prevent double-release.
- [ ] Post-commit response loss, `UNKNOWN`/idempotency workflow.
- [ ] Wrong collection, missing indexes, missing metadata permissions (in test env).
- [ ] Reactive subscription/cancellation tests if using WebFlux.
- [ ] Monitoring for conflicts, aborts, retries, timeouts, and reconciliation backlog.

## 43. Hands-On Exercises

Prepare two separate fixture sets: `appdata.wallet` with two wallets at 150,000/50,000 and `appdata.inventory` with SKU-A `12/2`, SKU-B `8/1`.

**Exercise 1 — Invariants.** Write formulas for balance conservation and `available = onHand - reserved`. Explain what changes when transfer fees or backorders exist.

**Exercise 2 — Money Model.** Write `TransferCommand` with `long amountMinor`, testing currency mismatch, negative amounts, and target overflow.

**Exercise 3 — SDK Transfer.** Use `ctx.get`/`ctx.replace` alongside marker/ledger `ctx.insert`. Verify commit across all five documents.

**Exercise 4 — Money Forced Abort.** Throw an exception after staging debit; re-read source, target, marker, and ledger.

**Exercise 5 — Concurrent Transfers.** Two commands whose combined amount exceeds source balance; verify source never goes negative and no updates are lost.

**Exercise 6 — Duplicate Transfer.** Resend the same `transferId` after commit; return prior receipt without changing balances.

**Exercise 7 — Payload Conflict.** Same `transferId` with a different target/amount; reject.

**Exercise 8 — Stock Math.** Unit-test `onHand=12, reserved=2, quantity=3`; verify new available equals 7.

**Exercise 9 — Normalize Lines.** Merge SKU-A:2 and SKU-A:1 into SKU-A:3 before the transaction; use `Math.addExact`.

**Exercise 10 — Reserve Two SKUs.** One transaction stages SKU-A, SKU-B, and marker; verify `reserved=5/6`.

**Exercise 11 — Insufficient SKU.** SKU-B has only `available=3` while order needs 5; SKU-A must not be reserved alone.

**Exercise 12 — Concurrent Reserve.** Two orders for 7 and 6 contend on a SKU with `available=10`; `reserved=13` must never occur.

**Exercise 13 — Release.** Transaction transitions `RESERVED -> RELEASED` and decrements `reserved` across all lines; running a second time changes no quantities.

**Exercise 14 — Consume vs. Cancel.** Two workers contend on the same marker; only one transition commits.

**Exercise 15 — TTL.** Simulate an overdue reservation; worker executes idempotent release without the marker auto-deleting beforehand.

**Exercise 16 — Spring Manager.** Create a `@Transactional` service with Repository/Template; verify right bean, proxy, and forced abort on real Couchbase.

**Exercise 17 — Reactive.** Use `CouchbaseTransactionalOperator`, chaining Publishers with `flatMap`/`then`; never manually subscribe to a mutation branch.

**Exercise 18 — SQL++.** Create a `status + reservationExpiresAt` index; have the expiry worker query and then re-read keys inside a transaction.

**Exercise 19 — Ambiguous Commit.** Simulate lost response after commit; retry same ID without debiting/reserving a second time.

**Exercise 20 — Design Review.** Evaluate a 500-SKU, multi-warehouse, HTTP-payment order; choose transaction boundaries, partial fulfillment, or sagas per real contracts.

**Exercise 21 — Monitoring.** Build a metric table covering business commits, attempts, conflicts, duplicates, `UNKNOWN`, and expiry backlog.

Never generate heavy contention, inject network faults, delete ATRs, or test real payments in production. Run fault-injection exercises strictly in a resettable test environment.

## 44. Self-Check Questions

1. Why are two consecutive `save` calls insufficient for safe money transfers?
2. Why should money use integer minor units instead of `double`?
3. What scenario does `Math.addExact` protect against?
4. For same-currency fee-free transfers, what is the total balance conservation rule?
5. Why should two ledger entries and a transfer marker be written in the same transaction as both wallets?
6. What source-of-truth/reconciliation relationship should ledger and balance have?
7. How do `ctx.get`/`ctx.replace` differ from `collection.get`/`upsert` in transaction scope?
8. Why is a `ctx.insert` marker better than `exists` followed by `upsert`?
9. How must the same `transferId` with a different payload be handled?
10. Does an HTTP timeout prove a transfer did not commit?
11. Why is a marker absent immediately after an ambiguous commit insufficient to conclude abort?
12. What must a retried SDK callback re-read?
13. Why shouldn't emails or HTTP charges run inside a callback?
14. Can CAS/`@Version` replace multi-document transactions?
15. Why is retrying an object carrying stale CAS wrong?
16. In inventory, how do `onHand`, `reserved`, and `available` relate?
17. Why does a multi-SKU order need a reservation marker?
18. How must two lines for the same SKU in one order be normalized?
19. If the second SKU is out of stock, may the first SKU remain reserved under an all-or-nothing contract?
20. If two orders contend for a SKU with `available=10` requesting 7 and 6, what invariant must be tested?
21. Why must cancel and consume contend on the same reservation marker?
22. What happens if the same reservation is released twice without a status guard?
23. Does TTL deleting a marker automatically decrement `reserved` on stock documents?
24. What must an expiry worker reading from SQL++ do before decrementing `reserved`?
25. Why does `REQUEST_PLUS` not create a transaction?
26. Is `@Transactional` on a method called via `this.method()` guaranteed to be proxy-intercepted?
27. Which Publishers does `CouchbaseTransactionalOperator` protect?
28. What risk does calling `subscribe()` on a child branch inside a transaction operator create?
29. Does `Mono.when` automatically create an atomic commit for two stock mutations?
30. Does a read-committed transaction guarantee serializable predicate locking?
31. When is a quota guard document needed?
32. Which metrics spike due to hot keys?
33. Why does an `assertThrows` test alone not prove rollback?
34. Which two distinct properties do forced-abort tests and duplicate-command tests prove?
35. Which documents must a lost-HTTP-response-after-commit test assert?
36. Why wait for all concurrent tasks to finish before checking invariants?
37. When should partial fulfillment be chosen instead of opening an overly wide transaction?
38. Which systems **do not** automatically roll back with a Couchbase transaction?
39. Does durability level substitute for atomicity?
40. What evidence beyond code annotations does a production design certification require?

## 45. Key Takeaways

**Transaction design begins with invariants, not annotations.** For internal money transfers, balances and debit–credit ledger entries must jointly obey conservation and duplicate-prevention rules. For multi-SKU inventory reservations, all stock documents plus the reservation marker must update **all-or-nothing**, and `reserved` must never exceed `onHand`.

**Couchbase transactions protect only supported operations inside the same transaction context.** SDK `ctx.get`/`ctx.insert`/`ctx.replace` form an explicit boundary; Spring Data `@Transactional`, Repositories, Templates, or reactive operators require the right manager, proxy, version, and operation support. CAS/`@Version` detects stale writes on a single document and **never replaces multi-document atomicity**.

**Retries, cancellations, and ambiguous commits demand idempotency.** Preserve `transferId`/`orderId`, use insert-only markers, compare payloads, reconcile `UNKNOWN` outcomes, and keep email/payment/broker side effects out of retryable callbacks. For committed stock reservations, release/consume/expiry are **new transactions with status guards**, never automatic undo triggered by TTL.

Finally, only **integration tests on real Couchbase**—covering happy paths, forced aborts, concurrent conflicts, duplicate requests, repeated releases, and post-commit lost responses—prove invariants hold as expected. A reliable design recovers properly even when **a key faces contention, a step fails, or the caller does not know whether commit succeeded**.
