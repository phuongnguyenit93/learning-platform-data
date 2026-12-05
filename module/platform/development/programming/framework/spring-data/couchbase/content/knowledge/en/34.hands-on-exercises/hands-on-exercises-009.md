# Performing Multi-Document Money Transfers with Transactions in Spring Data Couchbase

## 1. Exercise Context

Suppose an internal system maintains two wallets represented as **two independent documents** in Couchbase. A user requests transferring 250,000 VND from wallet A to wallet B. If the application debits A first and then credits B in a separate KV operation, a network failure or process crash between the two steps can leave A debited without crediting B. If the client times out and retries the same request, the application might debit the funds a second time.

To handle this, the lab uses **Couchbase transactions** to execute within one transaction: read both Accounts, verify business rules, update both balances, and create a **deterministic-ID transfer record** to detect duplicate requests. When the transaction fails to commit, it must never report "transferred." When the commit outcome is ambiguous due to a timeout or disconnect, it must never start a brand-new transfer under a different ID; it must check the prior transaction's state and resolve it per policy.

This lesson belongs to the **Hands-on Exercises** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++, while learning buckets/scopes/collections, indexes, TTL, CAS, transactions, synchronous/reactive API choices, consistency, and operability. To make the multi-document mechanism clearest, the primary write path uses the **Couchbase Java SDK Transactions API**; a later section analyzes integration boundaries with Spring Data.

> **Safety scope:** This lab models **simulated internal balance transfers**, not a design qualified for real banking systems, production e-wallets, interbank clearing, or compliant accounting ledgers. Such systems additionally require immutable double-entry ledgers, independent reconciliation, accounting regulations, AML/fraud controls, auditing, disaster recovery, and security assessments. Never run fault-injection tests or transfer tests on real financial data.

Every "expected" value is a mathematical consequence of the sample data—**not** output captured from a live cluster. Class, method, and option names vary across Couchbase Server, Java SDK, and Spring Data combinations; verify against official documentation for your exact versions before copying code.

## 2. Learning Objectives

After this exercise, you should be able to:

1. Explain clearly why two consecutive KV `replace` commands **do not form an atomic money transfer**.
2. Define key invariants: positive amount, matching tenant and currency, sufficient funds, valid account state, conservation of total funds, and no duplicate execution per request.
3. Design three documents (`Account A`, `Account B`, `Transfer`) and deterministic IDs across buckets/scopes/collections.
4. Write a `cluster.transactions().run(ctx -> ...)` callback to read/update both Accounts and insert a transfer marker **within one transaction**.
5. Separate business validation, conflicts/retries, definite transaction failures, and **ambiguous commits**—never catching every error and resending money.
6. Explain why a transaction callback may be retried by the SDK, and why external side effects (email, payment APIs, message brokers) require outbox/idempotency.
7. Distinguish single-Account CAS/`@Version` from transactions protecting a multi-document set of mutations.
8. Test two concurrent transactions debiting the same Account, ensuring no overdraft per business rules when all writers follow the protocol.
9. Verify before/after state via KV, SQL++, and reconciliation totals, understanding GSI consistency limits and multi-point reads.
10. Design safe retries, disconnect testing, idempotent execution, incident recovery, rollback/compensation, and monitoring.

### 2.1. Deliverables

| Artifact | Required Evidence |
| --- | --- |
| Data model | JSON for Account A/B and Transfer, document IDs, tenant/currency |
| Baseline | Account balances, sum total, and absent transfer record pre-run |
| Anti-pattern | Two-separate-document scenario and its failure window |
| Transaction source | Callback code + validation + deterministic IDs |
| Happy path | Final balances, transfer record, total-conservation invariant |
| Idempotency | Resending the same request ID does not double-debit/credit |
| Failure tests | Insufficient funds, wrong tenant, same account, conflict, timeout |
| Concurrent transfers | Two requests from the same source, controlled contention test |
| Reconciliation | SQL++/KV checks, metrics, anomaly/report |
| Runbook | Canary, halt, ambiguous-outcome resolution, and lab cleanup steps |

**Definition of Done:** Mark PASS only when both Accounts and the transfer record reach a consistent state, total funds are conserved, duplicate requests cause no extra transfer, other tenants' data remain untouched, and all error paths are classified clearly. Passing does not mean merely running to completion without throwing an exception.

## 3. Environment Requirements and Permissions

### 3.1. Lab Setup

- Couchbase Server supporting **distributed ACID transactions** for your chosen Java SDK version. Verify version/edition, features, and transaction configuration on the cluster beforehand.
- Bucket `commerce`, scope `banking_lab`, collections `accounts` and `transfers` in an **isolated test workspace**; if using different names, update every command consistently.
- Java 17+ and a compatible Couchbase Java SDK 3.x; with Spring Boot/Spring Data, choose a consistent BOM and driver version.
- Service account with required KV permissions on both collections, transaction/ATR metadata permissions, and Query/Index permissions for reconciliation.
- Query Workbench/SQL++ client for seeding and plan inspection; SQL++ is not required to update Accounts by document ID.
- Lab backup/restore procedures, isolated test data, ability to reset **strictly lab IDs**, and sanitized logging.

Transactions require configured timeouts, metadata/ATR collection access, and appropriate durability per SDK/Server. If permissions or Transactions API support are missing, record `BLOCKED_BY_ENVIRONMENT` in your worksheet—**never replace it with two KV replaces and call it a transaction**.

### 3.2. Version Sheet

| Component | Value to Fill Before Running |
| --- | --- |
| Couchbase Server/edition | Unverified |
| Couchbase Java SDK | Unverified |
| Spring Boot/Spring Data | Unverified |
| Bucket/scope/collections | `commerce.banking_lab.accounts` and `commerce.banking_lab.transfers` |
| Transaction metadata location | Unverified per SDK/config |
| Transaction timeout/durability | Unconfigured in lab |
| Concurrent thread count | Unmeasured |
| Are any non-transactional writers active? | Must audit |
| Cleanup owner | Unassigned |

### 3.3. Operational Rules

1. Use only tenant `LAB-TRANSFER-A` and synthetic documents prefixed `account::LAB-TRANSFER-A::` and `transfer::LAB-TRANSFER-A::`.
2. Never create/overwrite real accounts or use payment-system credentials.
3. Never run `DELETE FROM accounts` on a shared collection; clean up strictly from your saved list of lab IDs.
4. Separate permissions for **transfer initiation**, **balance reads**, **reconciliation**, and **DDL**.
5. Never print raw tokens, PII, credentials, or real transaction details in logs.
6. Never set short TTLs on Accounts or transfer idempotency markers, because expiration breaks history and re-enables duplicate transfers.
7. Never declare "transfer succeeded" after an ambiguous result merely because a retry did not throw.

## 4. Data Model and Transaction Invariants

### 4.1. Source Account

ID `account::LAB-TRANSFER-A::A`, collection `accounts`:

```json
{
  "_class": "walletAccount",
  "tenantId": "LAB-TRANSFER-A",
  "accountCode": "A",
  "currency": "VND",
  "balanceMinor": 1500000,
  "state": "ACTIVE",
  "ownerRef": "owner::LAB-TRANSFER-A::USER-1"
}
```

### 4.2. Destination Account

ID `account::LAB-TRANSFER-A::B`, same collection:

```json
{
  "_class": "walletAccount",
  "tenantId": "LAB-TRANSFER-A",
  "accountCode": "B",
  "currency": "VND",
  "balanceMinor": 400000,
  "state": "ACTIVE",
  "ownerRef": "owner::LAB-TRANSFER-A::USER-2"
}
```

Both Accounts share currency `VND` and tenant A. `balanceMinor` is an **integer in the agreed VND minor unit for the lab**, never `double` or arbitrary `*100`/`/100` scaling. Multi-currency systems must apply exact currency-specific precision/rounding rules—**never** perform FX conversion inside this demo transaction.

### 4.3. Transfer Record Created on Commit

ID `transfer::LAB-TRANSFER-A::REQ-0001`, collection `transfers`:

```json
{
  "_class": "internalTransfer",
  "tenantId": "LAB-TRANSFER-A",
  "requestId": "REQ-0001",
  "sourceAccountId": "account::LAB-TRANSFER-A::A",
  "destinationAccountId": "account::LAB-TRANSFER-A::B",
  "amountMinor": 250000,
  "currency": "VND",
  "state": "COMMITTED",
  "createdAt": "2026-11-25T03:00:00Z"
}
```

`createdAt` is **illustrative**. In code, the timestamp is assigned once per **logical request** by the application, rather than calling the clock inside a retryable callback.

Here, the Transfer document serves as both **receipt and idempotency record**: it appears alongside both balance updates only when the transaction commits completely. Real financial systems typically also require an **immutable double-entry journal** (at least two balanced debit/credit postings) as the accounting source of truth rather than treating current balances plus one receipt as a full ledger.

### 4.4. Transfer Request Definition

```text
tenantId      = LAB-TRANSFER-A       (from trusted context)
requestId     = REQ-0001             (stable across all retries)
sourceId      = account::LAB-TRANSFER-A::A
destinationId = account::LAB-TRANSFER-A::B
amountMinor   = 250000
currency      = VND
```

Never take `tenant` from client-supplied JSON to infer authorization. In real systems, the authenticated principal and authorization policy decide **who may debit** the source account; knowing a document ID or CAS grants zero transfer rights.

### 4.5. Invariants to Preserve

| Invariant | Formula / Condition | Where Checked |
| --- | --- | --- |
| Valid amount | `amountMinor > 0` | Before transaction |
| No self-transfer | `sourceId != destinationId` | Before transaction |
| Same tenant | `source.tenantId = dest.tenantId = trustedTenant` | Inside transaction |
| Same currency | Both VND and request currency VND | Inside transaction |
| Allowed state | `source.state = dest.state = ACTIVE` | Inside transaction |
| Non-negative source balance | `source.balanceMinor >= amountMinor` | Inside transaction |
| Money conservation | `A_after + B_after = A_before + B_before` | Post-check |
| Overflow guard | `Math.addExact`/`subtractExact` | Inside transaction |
| No duplicate transfer | One logical transfer per `tenantId+requestId` | Marker ID + retry handling |
| Atomic mutation | Both Accounts and transfer record commit/abort as one unit | SDK transaction |
| No off-protocol writers | All critical writers follow controlled protocol | Writer audit |

When concurrent transfers run elsewhere, total-balance conservation applies only to the **scope of cash flows you control**; accounts might receive or send funds from other sources. In an isolated lab with no external deposits or withdrawals, `A + B` is a clean baseline.

## 5. Before/After Expectations Table

For one transfer of 250,000 VND from A to B:

| Metric | Before | After Success | Delta |
| --- | ---: | ---: | ---: |
| Account A balance | 1,500,000 | 1,250,000 | −250,000 |
| Account B balance | 400,000 | 650,000 | +250,000 |
| Sum A + B | **1,900,000** | **1,900,000** | **0** |
| Transfer record REQ-0001 | Absent | Present, `COMMITTED` | +1 |

If the request replays **the same `REQ-0001` with the identical payload**, A remains 1,250,000, B remains 650,000, and only **one** logical transfer record exists.

If the request replays `REQ-0001` with a different amount, that is **idempotency key misuse**: return conflict/reject rather than treating it as an additional transfer.

## 6. Seeding Data in the Lab Collections

### 6.1. Create Both Accounts

In an authorized Query Workbench:

```sql
INSERT INTO `commerce`.`banking_lab`.`accounts` (KEY, VALUE)
VALUES (
  "account::LAB-TRANSFER-A::A",
  {
    "_class": "walletAccount",
    "tenantId": "LAB-TRANSFER-A",
    "accountCode": "A",
    "currency": "VND",
    "balanceMinor": 1500000,
    "state": "ACTIVE",
    "ownerRef": "owner::LAB-TRANSFER-A::USER-1"
  }
), (
  "account::LAB-TRANSFER-A::B",
  {
    "_class": "walletAccount",
    "tenantId": "LAB-TRANSFER-A",
    "accountCode": "B",
    "currency": "VND",
    "balanceMinor": 400000,
    "state": "ACTIVE",
    "ownerRef": "owner::LAB-TRANSFER-A::USER-2"
  }
);
```

`INSERT` protects against overwriting an existing ID. If the lab already ran once, **never change `INSERT` to `UPSERT` and overwrite real data**; pick a new test tenant/ID or follow a managed reset procedure.

### 6.2. Do Not Seed Transfer Record `REQ-0001`

Before running the transaction, document ID `transfer::LAB-TRANSFER-A::REQ-0001` must **not exist**. If a record already exists from an earlier run, that triggers **idempotent replay**: re-running the same request will not transfer again. To practice fresh, use a new run ID rather than deleting money records without synchronously reconciling balances.

### 6.3. Inspecting Accounts by ID via KV

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

// cluster configured by the Spring Boot/lab environment.
Collection accounts = cluster.bucket("commerce")
    .scope("banking_lab")
    .collection("accounts");

Collection transfers = cluster.bucket("commerce")
    .scope("banking_lab")
    .collection("transfers");

var a = accounts.get("account::LAB-TRANSFER-A::A");
var b = accounts.get("account::LAB-TRANSFER-A::B");

System.out.println("A=" + a.contentAsObject());
System.out.println("B=" + b.contentAsObject());
```

These are two separate `GET` calls. When **no other writers exist**, they suffice to capture a lab baseline. In real concurrent systems, two independent `GET`s **do not provide a shared atomic snapshot**; point-in-time reconciliation requires snapshots, ledgers, or watermarks.

### 6.4. If SQL++ Fails Due to Missing Indexes

KV `GET` by **ID** requires no primary or GSI index. If you run SQL++ `SELECT` queries by tenant or currency during reconciliation, the Query Service may need suitable secondary indexes. Never create a broad primary index in production just to run this exercise.

## 7. Anti-Pattern: Debiting Then Crediting with Two KV Mutations

### 7.1. Broken Flow

```text
T0  Account A = 1,500,000, Account B = 400,000
T1  GET A; verify sufficient funds
T2  REPLACE A.balanceMinor = 1,250,000  -> succeeds
T3  Process crash / network drop before writing B
T4  B stays 400,000
----------------------------------------------
Sum A + B drops from 1,900,000 to 1,650,000
```

Each KV mutation succeeded individually, yet **the business unit "transfer money" remained incomplete**.

### 7.2. Unsafe Java Example — For Reading and Analysis Only

```java
// PSEUDOCODE — NEVER RUN ON REAL DATA:
//
// var a = accounts.get(sourceId);
// accounts.replace(sourceId, debit(a, amount));
// // crash/timeout here => A debited, B not yet credited
// var b = accounts.get(destinationId);
// accounts.replace(destinationId, credit(b, amount));
//
// No distributed transaction wraps both replaces.
```

Even if both commands use CAS, CAS protects each individual Account against **lost updates on that single document**; CAS does not turn two separate mutations into an atomic commit/abort unit.

### 7.3. Retries Can Double the Transfer

```text
Request REQ-0001 -> debit A succeeds
                    credit B succeeds
                    response from server is lost
Client unknown outcome, resends REQ-0001
Server lacks idempotency check -> debits A and credits B again
```

Therefore, "wrapping both writes in a transaction" is **necessary but insufficient** for an API contract: you must also attach a stable request ID and client-retry handling rules.

## 8. Couchbase Transactions: Scope and What Is Not Included Automatically

### 8.1. Multi-Document Read/Write Transaction

Using the Java SDK Transactions API, a transaction callback can:

1. `ctx.get` Account A in `accounts`.
2. `ctx.get` Account B.
3. Validate balance, currency, tenant, and state.
4. `ctx.insert` a deterministic-ID transfer marker in `transfers`.
5. `ctx.replace` Account A with the debited balance.
6. `ctx.replace` Account B with the credited balance.
7. The transaction engine handles commit/rollback per configured capabilities and retries when needed.

**Never** fetch an Account via KV outside the transaction and assume `ctx.replace` on it protects the same snapshot; always use results loaded via `ctx.get` inside the active transaction.

### 8.2. Atomicity Does Not Freeze the Entire World

A multi-document transaction protects participating mutations under its supported guarantees, yet:

- It provides no automatic foreign-key checks.
- It does not automatically verify whether a user is authorized to debit an account.
- It cannot stop another writer that **intentionally bypasses the business protocol**.
- It does not roll back external calls to banks, message brokers, or email servers.
- It does not create an atomic snapshot across **two separate client `GET`s outside a transaction**.
- It does not make every GSI query instantly fresh beyond its configured scan consistency.

Combine **transactions + validation + idempotency + authorization + reconciliation**.

### 8.3. Isolation and Version Conflicts

Transactions use optimistic conflict handling and isolation/visibility rules supported by your Server/SDK. Under contention, the callback may be retried or the transaction may fail. Never write logic assuming the callback **runs exactly once**, and never assume one specific exception class across every release.

For hot accounts, measure conflict/attempt counts and set time budgets. "Enabling transactions" does not eliminate contention; it shifts the failure mode from **silent money loss** to **observable conflicts/retries**.

## 9. Designing the Idempotency Record

### 9.1. Why Must the Marker Commit in the Same Transaction?

If the marker is written after debit/credit:

```text
transfer accounts commit -> success
crash before inserting marker
retry sees no marker -> transfers again
```

If the marker is inserted beforehand and the account transaction fails:

```text
insert marker -> success
debit/credit failure
retry sees marker -> falsely reports complete
```

Hence **the committed transfer marker must commit atomically with both balances**. Never treat an out-of-transaction `PENDING` marker as proof that funds moved.

### 9.2. Scoped Idempotency Key

```text
transfer::<trustedTenant>::<requestId>
```

In this lab:

```text
transfer::LAB-TRANSFER-A::REQ-0001
```

`requestId` must remain stable across client retries while avoiding PII or colliding characters/formats. In production, normalize/encode IDs and enforce length, tenant/operation scoping, collision guards, and lifecycle rules.

### 9.3. Comparing Old and New Requests

If the marker already exists, compare it against the incoming request:

| Field | Policy |
| --- | --- |
| `tenantId` | Must match authenticated tenant |
| `requestId` | Same logical request |
| `sourceAccountId` | Must match |
| `destinationAccountId` | Must match |
| `amountMinor` | Must match |
| `currency` | Must match |
| `state` | Only `COMMITTED` is trusted under lab contract |

If all match, return `ALREADY_APPLIED` or the stored result **without mutating Accounts**. If the same key arrives with a different payload, return `IDEMPOTENCY_KEY_REUSED`/conflict.

### 9.4. Idempotency Retention

Transfer records must outlive all possible retries, audits, and business retention windows. **Never set a short TTL of a few minutes** on markers if clients can still retry hours or days later. If retention mandates deletion, pair it with an alternate anti-replay mechanism or strict time-bounded contract evaluated for risk.

## 10. Overall Protocol for Handling a Transfer Request

```mermaid
flowchart TD
    A["Authenticated transfer request"] --> B["Validate amount, IDs, tenant and authorization"]
    B --> C["Compute deterministic transfer document ID"]
    C --> D["KV lookup existing transfer marker"]
    D --> E{"Marker exists?"}
    E -->|"Yes, payload matches and committed"| F["ALREADY_APPLIED: no writes"]
    E -->|"Yes, payload differs / invalid"| G["CONFLICT / investigate"]
    E -->|"No"| H["SDK transaction: read accounts"]
    H --> I{"Both accounts valid and sufficient funds?"}
    I -->|"No"| J["Abort / business rejection"]
    I -->|"Yes"| K["Stage marker + debit A + credit B"]
    K --> L{"Commit outcome"}
    L -->|"Committed"| M["TRANSFERRED"]
    L -->|"Conflict / transient failure"| N["Bounded retry/recheck policy"]
    L -->|"Ambiguous"| O["Re-read marker; reconcile before deciding"]
    N --> D
    O --> D
```

The initial KV marker lookup **quickly catches replays**, yet it **does not lock** concurrent requests sharing the same key. Two requests can both observe an absent marker. It is `ctx.insert` of the marker **with a deterministic ID inside the transaction** plus conflict handling that forces concurrent writers with the same key to contend on a single document rather than minting two receipts.

A failed transaction **does not guarantee** the marker is absent; a mismatched marker **must never** count as success. Ambiguous outcomes must be re-checked and/or queued for bounded reconciliation rather than blindly retried under a new request ID.

## 11. Separating Domain Requests and Pre-Transaction Validation

### 11.1. Request DTO

```java
public record InternalTransferCommand(
    String requestId,
    String sourceAccountId,
    String destinationAccountId,
    long amountMinor,
    String currency
) {}
```

`tenantId` is **never** taken from an untrusted command; the service receives it from the authenticated security context or an approved job context.

### 11.2. Validation Without I/O

```java
import java.util.Objects;

public static void validateCommand(InternalTransferCommand c) {
    Objects.requireNonNull(c, "command");

    if (c.requestId() == null || c.requestId().isBlank()) {
        throw new IllegalArgumentException("Missing requestId");
    }
    if (c.sourceAccountId() == null
            || c.destinationAccountId() == null
            || c.sourceAccountId().isBlank()
            || c.destinationAccountId().isBlank()) {
        throw new IllegalArgumentException("Missing account ID");
    }
    if (c.sourceAccountId().equals(c.destinationAccountId())) {
        throw new IllegalArgumentException(
            "Source and destination must differ"
        );
    }
    if (c.amountMinor() <= 0L) {
        throw new IllegalArgumentException("Amount must be positive");
    }
    if (!"VND".equals(c.currency())) {
        throw new IllegalArgumentException("Unsupported currency");
    }
}
```

In production, add amount/velocity caps, identifier allowlists, source-account ownership/role checks, fraud controls, daily limits, privacy policies, and request signing where needed. Pre-transaction validation only rejects malformed inputs; **account state and balances must be read and validated inside** the transaction because they can change concurrently.

## 12. Transaction Configuration Setup

### 12.1. Cluster and Collections

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

// In Spring Boot, obtain Cluster from the configured bean.
Cluster cluster = configuredCluster;
Collection accounts = cluster.bucket("commerce")
    .scope("banking_lab")
    .collection("accounts");
Collection transfers = cluster.bucket("commerce")
    .scope("banking_lab")
    .collection("transfers");
```

`configuredCluster` represents an already-initialized, secured lab connection; it is **not** a built-in Java variable. Never create and close `Cluster` per transfer. Never hardcode usernames or passwords in lessons or source files.

### 12.2. Verify Your Version's Transactions API

Examples follow the Java SDK 3.x API style:

```java
cluster.transactions().run(ctx -> {
    // ctx.get(collection, id)
    // ctx.insert(collection, id, json)
    // ctx.replace(transactionGetResult, newJson)
});
```

Before running, consult Javadoc and Transactions guides for **your exact SDK**, verifying transaction settings, timeouts, durability, metadata/ATR permissions, operation limits, and callback retry behavior.

If your app also uses Spring Data repositories, **never assume** putting `@Transactional` on a method calling two `repository.save`s automatically enrolls both in a Couchbase transaction. Verify the configured transaction manager and framework support—or use the SDK Transaction Context explicitly.

## 13. Java Code: Transferring Money Inside One SDK Transaction

The example below intentionally uses two Account documents and one transfer record across **two collections in the same lab bucket/scope**. Code reflects common Java SDK 3.x patterns; verify exact signatures, exception classes, and versions in a real project. HTTP controllers, connection management, DI wiring, and persistent job state are omitted.

### 13.1. Business Rejection Exception

```java
public final class TransferRejectedException
        extends RuntimeException {
    public TransferRejectedException(String reason) {
        super(reason);
    }
}
```

In real applications, use stable **reason codes** rather than internal prose for API responses and metrics. Never return raw SDK/transaction metadata errors to clients.

### 13.2. Illustrative Service

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Optional;

import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class LabTransferService {
    public enum TransferOutcome {
        TRANSFERRED,
        ALREADY_APPLIED
    }

    private final Cluster cluster;
    private final Collection accounts;
    private final Collection transfers;
    private final String trustedTenant;

    public LabTransferService(
            Cluster cluster, String trustedTenant) {
        this.cluster = cluster;
        this.trustedTenant = trustedTenant;
        this.accounts = cluster.bucket("commerce")
            .scope("banking_lab")
            .collection("accounts");
        this.transfers = cluster.bucket("commerce")
            .scope("banking_lab")
            .collection("transfers");
    }

    public TransferOutcome transfer(InternalTransferCommand c) {
        requireValidCommand(c);
        final String receiptId = "transfer::" + trustedTenant
            + "::" + c.requestId();

        // Fast path for retries after a confirmed commit.
        Optional<JsonObject> oldReceipt = findReceipt(receiptId);
        if (oldReceipt.isPresent()) {
            return classifyReplay(oldReceipt.get(), c);
        }

        // Stable value for a single logical attempt.
        final String createdAt = Instant.now().toString();

        cluster.transactions().run(ctx -> {
            // Always read both Accounts inside the transaction context.
            var sourceResult = ctx.get(
                accounts, c.sourceAccountId()
            );
            var destinationResult = ctx.get(
                accounts, c.destinationAccountId()
            );

            JsonObject source = JsonObject.fromJson(
                sourceResult.contentAsObject().toString()
            );
            JsonObject destination = JsonObject.fromJson(
                destinationResult.contentAsObject().toString()
            );

            validateAccount(source, trustedTenant, c.currency());
            validateAccount(destination, trustedTenant, c.currency());

            long fromBalance = requiredLong(
                source, "balanceMinor"
            );
            long toBalance = requiredLong(
                destination, "balanceMinor"
            );

            if (fromBalance < c.amountMinor()) {
                throw new TransferRejectedException(
                    "INSUFFICIENT_FUNDS"
                );
            }

            final long newFrom;
            final long newTo;
            try {
                newFrom = Math.subtractExact(
                    fromBalance, c.amountMinor()
                );
                newTo = Math.addExact(
                    toBalance, c.amountMinor()
                );
            } catch (ArithmeticException overflow) {
                throw new TransferRejectedException(
                    "BALANCE_OVERFLOW"
                );
            }

            JsonObject receipt = JsonObject.create()
                .put("_class", "internalTransfer")
                .put("tenantId", trustedTenant)
                .put("requestId", c.requestId())
                .put("sourceAccountId", c.sourceAccountId())
                .put("destinationAccountId",
                     c.destinationAccountId())
                .put("amountMinor", c.amountMinor())
                .put("currency", c.currency())
                .put("state", "COMMITTED")
                .put("createdAt", createdAt);

            // All three mutations participate in the SAME transaction.
            // Deterministic receipt ID is the contention point on replay.
            ctx.insert(transfers, receiptId, receipt);

            source.put("balanceMinor", newFrom);
            destination.put("balanceMinor", newTo);

            ctx.replace(sourceResult, source);
            ctx.replace(destinationResult, destination);

            // Never send emails, call payment gateways, or publish to
            // message brokers inside this retryable callback.
        });

        // Return success only after the SDK confirms transaction commit.
        return TransferOutcome.TRANSFERRED;
    }

    private Optional<JsonObject> findReceipt(String id) {
        try {
            return Optional.of(
                transfers.get(id).contentAsObject()
            );
        } catch (DocumentNotFoundException absent) {
            return Optional.empty();
        }
    }

    private TransferOutcome classifyReplay(
            JsonObject receipt, InternalTransferCommand c) {
        if (!trustedTenant.equals(receipt.getString("tenantId"))
                || !c.requestId().equals(
                    receipt.getString("requestId"))
                || !c.sourceAccountId().equals(
                    receipt.getString("sourceAccountId"))
                || !c.destinationAccountId().equals(
                    receipt.getString("destinationAccountId"))
                || !c.currency().equals(
                    receipt.getString("currency"))
                || requiredLong(receipt, "amountMinor")
                    != c.amountMinor()) {
            throw new TransferRejectedException(
                "IDEMPOTENCY_KEY_REUSED"
            );
        }
        if (!"COMMITTED".equals(receipt.getString("state"))) {
            throw new TransferRejectedException(
                "RECEIPT_NOT_COMMITTED_REVIEW"
            );
        }
        return TransferOutcome.ALREADY_APPLIED;
    }

    private static void validateAccount(
            JsonObject account,
            String tenant,
            String currency) {
        if (!tenant.equals(account.getString("tenantId"))) {
            throw new TransferRejectedException(
                "ACCOUNT_TENANT_MISMATCH"
            );
        }
        if (!currency.equals(account.getString("currency"))) {
            throw new TransferRejectedException(
                "ACCOUNT_CURRENCY_MISMATCH"
            );
        }
        if (!"ACTIVE".equals(account.getString("state"))) {
            throw new TransferRejectedException(
                "ACCOUNT_NOT_ACTIVE"
            );
        }
        long balance = requiredLong(account, "balanceMinor");
        if (balance < 0) {
            throw new TransferRejectedException(
                "INVALID_NEGATIVE_BALANCE"
            );
        }
    }

    private static long requiredLong(
            JsonObject obj, String field) {
        Object raw = obj.get(field);
        if (!(raw instanceof Number number)) {
            throw new TransferRejectedException(
                "MISSING_OR_INVALID_NUMBER_" + field
            );
        }
        try {
            return new BigDecimal(number.toString())
                .longValueExact();
        } catch (ArithmeticException malformed) {
            throw new TransferRejectedException(
                "NON_INTEGRAL_OR_OVERFLOW_" + field
            );
        }
    }

    private static void requireValidCommand(
            InternalTransferCommand c) {
        if (c == null
                || c.requestId() == null
                || c.requestId().isBlank()
                || !c.requestId().matches("[A-Za-z0-9_-]{1,64}")
                || c.sourceAccountId() == null
                || c.destinationAccountId() == null
                || c.sourceAccountId().isBlank()
                || c.destinationAccountId().isBlank()
                || c.sourceAccountId().equals(
                    c.destinationAccountId())
                || c.amountMinor() <= 0
                || !"VND".equals(c.currency())) {
            throw new TransferRejectedException(
                "INVALID_TRANSFER_REQUEST"
            );
        }
    }
}
```

**Implementation additions needed for production:** This example is the **transaction core**, not a complete payment service. `trustedTenant` must come from a trusted context; enforce debit/credit permissions per Account ID, normalize source/destination IDs, apply amount limits, fraud checks, rate limits, and permissioned logging. Detecting transaction failures or ambiguous outcomes and re-checking the receipt **at the caller boundary** must match your SDK version's exception model. Never assume every exception thrown by `run` means "the transfer definitely failed."

### 13.3. Why Read Accounts Inside the Callback?

Source and destination balances or states can change between request preparation and a retried SDK callback. Each attempt must load the attempt-local state and compute `newFrom`/`newTo` fresh from it. Computing new balances **before** the transaction from stale data cannot be corrected by the transaction engine.

### 13.4. Why Use `Math.addExact`?

If `balanceMinor` is a `long`, plain addition can silently overflow into negative/corrupt numbers. `Math.addExact`/`subtractExact` throw on 64-bit integer overflow. For monetary amounts, always use integer minor units or properly scaled `BigDecimal` per currency/business rules—**never `double`**.

### 13.5. Why Stage the Marker Before Both Replaces?

The **staging order** of the three operations does not affect atomicity when all belong to the same transaction; they commit or abort together. Staging the marker first highlights the ID contention point in code—never imagine the marker commits durably on its own before balances update.

### 13.6. Why Never Swallow Exceptions Inside the Callback?

Never write:

```java
try {
    // ctx.get/insert/replace
} catch (Exception ignored) {
    // Wrong: lets the callback continue or return false success.
}
```

If validation or a transaction step fails, let the transaction engine abort or retry per contract. Catch and translate well-defined domain/runtime exceptions only at the **service boundary** without hiding commit status.

## 14. Running a Transfer from a Sample Command

### 14.1. Invocation

```java
LabTransferService service = new LabTransferService(
    cluster, "LAB-TRANSFER-A"
);

InternalTransferCommand command = new InternalTransferCommand(
    "REQ-0001",
    "account::LAB-TRANSFER-A::A",
    "account::LAB-TRANSFER-A::B",
    250000L,
    "VND"
);

var outcome = service.transfer(command);
System.out.println("outcome=" + outcome);
```

`cluster` is the lab app's connection. On the first successful run, expected outcome is `TRANSFERRED`. If transfer record `REQ-0001` already exists with a matching payload from an earlier run, expected outcome is `ALREADY_APPLIED`.

### 14.2. Direct KV Verification

```java
var afterA = accounts.get(
    "account::LAB-TRANSFER-A::A"
).contentAsObject();

var afterB = accounts.get(
    "account::LAB-TRANSFER-A::B"
).contentAsObject();

var receipt = transfers.get(
    "transfer::LAB-TRANSFER-A::REQ-0001"
).contentAsObject();

System.out.println("A=" + afterA.getLong("balanceMinor"));
System.out.println("B=" + afterB.getLong("balanceMinor"));
System.out.println("Transfer=" + receipt.getString("state"));
```

In a lab environment with **isolated writers**, after a successful transaction expect:

```text
A=1250000
B=650000
Transfer=COMMITTED
```

This is expected output, not observed execution output. If other concurrent transfers run, final balances reflect those additional transactions; rely on transfer receipts and reconciliation logs rather than a single snapshot alone.

### 14.3. First-Run Recording Table

| Item | Expected | Observed |
| --- | --- | --- |
| Account `A.balanceMinor` | 1,250,000 | Unmeasured |
| Account `B.balanceMinor` | 650,000 | Unmeasured |
| Sum `A+B` | 1,900,000 | Unmeasured |
| Receipt ID | `transfer::LAB-TRANSFER-A::REQ-0001` | Unchecked |
| Receipt state | `COMMITTED` | Unchecked |
| Source/Destination/Currency | Matches command | Unchecked |
| Cross-tenant writes | None | Unchecked |

## 15. Testing Duplicate Requests: Idempotency Is Not an Empty Promise

### 15.1. Resending the Exact Same Command

```java
var firstOrReplay = service.transfer(command);
System.out.println(firstOrReplay);
```

Once `REQ-0001` has committed and its marker exists, expected outcome is `ALREADY_APPLIED`, with **zero new mutations** on either Account.

Verify:

1. Account A/B CAS values remain unchanged **across the replay** (assuming no other writers).
2. Balances are not debited/credited a second time.
3. Only one transfer record ID exists—never `REQ-0001-RETRY`.
4. Side effects (if any) do not re-execute merely because the client resent the request.

### 15.2. Resending the Same ID with a Different Amount

```java
var conflictCommand = new InternalTransferCommand(
    "REQ-0001",
    "account::LAB-TRANSFER-A::A",
    "account::LAB-TRANSFER-A::B",
    300000L,
    "VND"
);

// Expected to reject because requestId matches while payload differs.
service.transfer(conflictCommand);
```

This test **must catch and assert the exception in your test runner**; never let an expected rejection crash the whole suite. The outcome should be a domain exception `IDEMPOTENCY_KEY_REUSED` mapped to `409`, never transferring an additional 300,000.

### 15.3. Two Concurrent Requests Sharing the Same ID

Two clients can check the marker simultaneously and both see it absent. Neither may assume exclusivity. Because the callback runs `ctx.insert` **on the shared marker ID** inside the transaction, one thread will hit a conflict/transaction failure. Afterward:

- Re-read the marker via authorized KV `get`.
- If `COMMITTED` with a matching payload, treat it as a successful replay.
- If the marker payload differs, return conflict.
- If the marker is not yet visible and commit status is uncertain, **never report definite failure or resend under a new ID**; follow resolution/reconciliation.

The SDK may retry certain transaction conflicts automatically; never assert exact callback attempt counts—assert the **final business state**.

## 16. Contention on Funds: Two Transactions Debiting the Same Account A

### 16.1. Insufficient-Funds Contention Scenario

Reset the lab dataset to A=1,500,000, B=400,000; create Account C (ID `account::LAB-TRANSFER-A::C`) with balance 0. Send two distinct requests:

```text
REQ-0101: A -> B, amountMinor=1000000
REQ-0102: A -> C, amountMinor=1000000
```

If both read the initial snapshot A=1,500,000, each looks affordable in isolation. Yet **both cannot commit** when rules forbid negative balances: total requested debit 2,000,000 exceeds 1,500,000.

### 16.2. Guarantees When All Writers Follow the Transaction Protocol

1. One transaction can commit, leaving A at 500,000.
2. The other retries under transaction mechanics and observes insufficient funds or concludes with a classifiable conflict.
3. A never ends at −500,000.
4. No `COMMITTED` receipt exists for a transfer whose debit/credit did not complete.
5. No money is "created out of thin air" in B or C.

Never assert **`REQ-0101` always wins**: thread scheduling varies. If both fail due to contention/timeouts, classify and apply bounded retries before judging invariant correctness.

### 16.3. Barrier-Based Test Harness Pattern

One way to launch two requests nearly simultaneously:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

var start = new CountDownLatch(1);
var pool = Executors.newFixedThreadPool(2);

try {
    var future1 = pool.submit(() -> {
        start.await(5, TimeUnit.SECONDS);
        return service.transfer(command101);
    });
    var future2 = pool.submit(() -> {
        start.await(5, TimeUnit.SECONDS);
        return service.transfer(command102);
    });

    start.countDown();
    // A real runner must capture both successes and exceptions per future
    // with bounded deadlines; never assume both succeed.
    var outcome1 = future1.get(15, TimeUnit.SECONDS);
    var outcome2 = future2.get(15, TimeUnit.SECONDS);
} finally {
    start.countDown();
    pool.shutdownNow();
}
```

`command101`/`command102` correspond to the requests above. **This is a coordination template**: if one future throws, `get` throws `ExecutionException`; a real runner must capture each outcome independently without losing the second future's report. A barrier at request submission **does not force** both transactions to read Account A simultaneously before commit; testing deep interleaving actively requires lab-supported test hooks rather than injecting side effects or busy-waits into production transaction callbacks.

### 16.4. Conservation Arithmetic

If `REQ-0101` wins, balances become:

```text
A=500000, B=1400000, C=0
Total A+B+C = 1900000
```

If `REQ-0102` wins:

```text
A=500000, B=400000, C=1000000
Total A+B+C = 1900000
```

Both final states are valid; a negative A or altered total sum is a **FAIL**. Keep before/after runs isolated—never mix with a lingering `REQ-0001` without resetting or switching run IDs.

## 17. Failure Semantics: Failed, Definitely Aborted, or Commit Ambiguous?

### 17.1. Three Outcome Classes

| Outcome | Evidence | Handling |
| --- | --- | --- |
| **COMMITTED confirmed** | SDK returns transaction success; receipt/balances match | Return transfer succeeded |
| **BUSINESS REJECTED** | Invalid amount, insufficient funds, frozen, currency/tenant mismatch | No transfer; return approved business reason |
| **UNKNOWN / AMBIGUOUS** | Timeout, network drop, transaction commit ambiguity | Never claim definite success or failure; check marker and reconcile |

The SDK defines distinct exceptions for failure, expiry, commit ambiguity, conflicts, and transient errors. **Classify strictly using your actual SDK version's exception model**; never assume from an exception name that a transaction definitely rolled back unless SDK docs guarantee it.

### 17.2. Transaction Callbacks Can Re-Execute

SDK transactions retry callbacks in supported scenarios. Therefore callbacks:

```java
cluster.transactions().run(ctx -> {
    // NEVER send emails or transfer external funds here.
    // NEVER increment an in-memory counter to assert single execution.
    // NEVER generate a fresh requestId per attempt.
});
```

must avoid non-idempotent side effects outside the transaction. Technical logging per attempt is fine, as long as callback log counts are never treated as transfer counts.

### 17.3. Ambiguous Commits Must Never Be Resolved with a New Request ID

Wrong:

```text
REQ-0001 timeout -> caller sees no 200
client sends REQ-0002 with the same amount
server commits both REQ-0001 and REQ-0002 -> double transfer
```

Contract-compliant:

```text
REQ-0001 timeout/ambiguous
   |
   +--> record "PENDING_RESOLUTION" in API/workflow tracking layer
   +--> KV GET transfer::tenant::REQ-0001 under deadline
   +--> if COMMITTED + matching payload -> return prior result
   +--> if not found -> DO NOT assume definite abort
   +--> inspect SDK transaction outcome/telemetry and retry/resolution policy
   +--> if deadline passes -> queue for review/reconciliation
```

Never write a `PENDING_RESOLUTION` marker under the same `transfer::...` ID used for `COMMITTED` receipts without clear namespace/state separation. You may store a **separate request tracking record** (e.g., `transfer_request::<...>`) for pending state, ensuring the service never mistakes a tracker for completed funds movement.

### 17.4. Transaction Failure May Leave No Marker

If `ctx.insert` of the marker hits a conflict with a parallel request sharing the ID, the SDK can throw a transaction failure along its conflict/retry path. **Never automatically** assume every failure means duplicate. Re-read the marker:

- If present with matching payload, you have proof the request already applied.
- If present with differing payload, idempotency key conflict.
- If absent, that proves only **not visible on that read**; classify, wait, or reconcile before deciding whether to retry with the same ID.

If an **off-protocol** process hard-deletes markers, idempotency breaks; enforce strict permissions and retention.

## 18. Transaction Rollback vs. Reversal Transactions

### 18.1. Abort Before Commit

When business validation fails inside a transaction and the SDK aborts properly, zero debit, credit, or transfer receipt documents commit as a logical transfer.

For example, if A holds 100,000 and requests transferring 250,000: reject it, create no `COMMITTED` receipt, and leave A untouched. Verify against lab data once the error is handled and transaction state settles.

### 18.2. Committed Transfers Cannot Be "Rolled Back by Editing JSON"

Once a transfer commits, if the business needs a refund or reversal:

- Execute **a brand-new logical transaction** with its own request ID, reason, and authorization.
- Transfer B → A while checking B currently has sufficient funds and policy permits it.
- Link back to the original transfer (`reversalOf`) and prevent duplicate reversals outside policy.
- Never delete the original transfer receipt pretending the transfer never happened.
- In real financial systems, post audited adjusting entries instead of rewriting history.

### 18.3. Restoring from Backup Is Not Compensation

Restoring an entire collection from an older backup wipes out unrelated valid mutations committed after the snapshot. RPO/RTO, committed transaction lists, journals, and event replay must be planned upfront. Never restore production backups to "undo" an accepted transfer.

## 19. TTL, CAS, and Durability in Money Transfers

### 19.1. Why Never Set Short TTLs on Accounts or Transfers?

If an Account has a TTL, it can vanish while active. If a transfer marker expires before the client retry window closes, the same request ID can trigger a second transfer as if brand new.

Therefore in this lab:

- Accounts and `COMMITTED` transfer receipts **do not use short TTLs**.
- If retention policies require pruning or anonymization, pair them with separate anti-replay records.
- Transactions updating Accounts must not accidentally reset expiry via options or collection defaults.
- Never use CAS as a way to "extend" Account lifetimes.

### 19.2. Where Does CAS Fit Inside SDK Transactions?

In regular KV `replace`, developers pass `ReplaceOptions.cas(result.cas())` to guard a single document. Inside a **transaction context**, the SDK manages concurrency and staged mutations through its own API—do not manually pass external KV CAS tokens into `ctx.replace` when the API does not expect it.

CAS does not replace multi-document transactions, and transactions do not remove the need for optimistic concurrency or protocol discipline across other writers. Any off-protocol import job calling `upsert` on Accounts must be inventoried and restricted.

### 19.3. Durability Level

Durability defines mutation acknowledgment conditions against node/disk failures per cluster capabilities and Server version. It is a **persistence guarantee**, not business validation or proof that `A+B` stayed constant. Critical transfers must evaluate durability, timeouts, replication, and availability against SLAs—never pick a weaker setting just to make lab benchmarks look faster.

### 19.4. Expiry Preservation

If your app genuinely uses expiry policies on documents, verify how transaction mutations preserve or set expiry in your API and version. Never assume `ctx.replace` shares identical options with `Collection.replace` or call `preserveExpiry(true)` inside transactions unless your SDK supports that signature.

## 20. Spring Data Couchbase: Mapping and Transaction Boundaries

### 20.1. Mapping Account

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@TypeAlias("walletAccount")
@Scope("banking_lab")
@Collection("accounts")
public class WalletAccount {
    @Id
    private String id;

    @Version
    private Long casVersion;

    private String tenantId;
    private String accountCode;
    private String currency;
    private long balanceMinor;
    private String state;
    private String ownerRef;

    // Constructor/getters/setters omitted.
}
```

`@Version` maps optimistic locking/CAS per supported Spring Data Couchbase mechanisms. It **does not** replace account state validation, create a ledger, or make two separate `save(accountA)`/`save(accountB)` repository calls commit atomically.

### 20.2. Sample Repository

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface WalletAccountRepository
        extends CouchbaseRepository<WalletAccount, String> {
}
```

Repositories are great for many domain CRUD tasks, yet the **transfer path** in this lab deliberately uses the SDK transaction context and JSON to guard both Accounts plus the receipt in one transaction. Never load two entities via repository outside a transaction context, call two `save`s, and call it an "atomic transfer."

### 20.3. `@Transactional` Must Be Verified Explicitly

The following pseudocode **does not prove** atomicity:

```java
@Transactional
public void transferWithRepositories(...) {
    accountRepository.save(accountA);
    accountRepository.save(accountB);
}
```

`@Transactional` works only when the right transaction manager, resource binding, and execution path match your configured stack and version. An app might have a transaction manager wired to a different database, or repository calls might not join the active Couchbase SDK transaction.

To use Spring transaction abstractions:

1. Identify the transaction manager supporting Couchbase transactions on your running version.
2. Verify all participating repository/template calls actually join **the same** transaction.
3. Inject a failure after debiting A to prove B and A roll back together.
4. Test retry, ambiguity semantics, and side effects.
5. Cross-check results against the explicit SDK `ctx.get/insert/replace` path.

### 20.4. `CouchbaseTemplate` and `@Query`

`CouchbaseTemplate`, `ReactiveCouchbaseTemplate`, repositories, and native SQL++ can take different execution paths. A custom `@Query` `UPDATE` cannot be assumed to join the same Java SDK Transaction Context as two KV writes. Check APIs, transaction bindings, consistency, and real integration tests—never mix write paths merely because they share a bucket.

### 20.5. `schemaVersion` and CAS Are Distinct Concerns

If an account JSON includes `schemaVersion = 2`, that describes payload format, not an optimistic lock token. `casVersion` via `@Version` manages concurrency and maps Couchbase CAS metadata. Never increment `schemaVersion` per transfer or mistake matching schema versions for unchanged document revisions.

## 21. Reactive Execution and Multi-Document Transactions

### 21.1. Reactive Does Not Automatically Make Two Operations Atomic

Code like:

```java
return reactiveAccountRepository.findById(sourceId)
    .flatMap(source -> {
        source.debit(amount);
        return reactiveAccountRepository.save(source);
    })
    .then(reactiveAccountRepository.findById(destinationId))
    .flatMap(dest -> {
        dest.credit(amount);
        return reactiveAccountRepository.save(dest);
    });
```

is a **condensed anti-pattern pseudocode**: Reactor `then`/`flatMap` sequence steps in a pipeline—they **do not create a cross-document transaction**. If the debit commits and the credit fails, the transfer stays half-done.

### 21.2. Implementation Choices

- **Synchronous lab:** use `cluster.transactions().run(ctx -> ...)` per supported API, keeping every step easy to trace.
- **Reactive SDK transactions:** when your Java SDK version exposes a reactive Transactions API, use its reactive callback/context rather than chaining two independent `save` calls.
- **Spring reactive transaction abstraction:** use only when your Spring Data/transaction manager release genuinely supports reactive transaction participation, verified with failure-injection integration tests.

`Mono.defer` and `retryWhen` do not replace transactions. They merely manage resubscription/retries; ensure every retry preserves **the same `requestId`**, handles ambiguous commits, and avoids duplicating side effects.

### 21.3. Backpressure and Cancellation

Under concurrent transfers, bound `flatMap` concurrency, timeouts, and resource usage. Client HTTP cancellation after submitting a transaction **does not prove the server aborted**. The transaction may continue and commit per SDK semantics. Always inspect request tracking/receipts to determine outcomes—never assume cancellation means funds stayed untouched.

## 22. Checking with SQL++ and GSI Consistency Limits

### 22.1. Indexes for Reporting — Not for KV Transfers

Transfer transactions access Accounts by **document ID**, requiring no secondary index for `ctx.get(accounts,id)` or `ctx.replace`. However, listing accounts or receipts by tenant via SQL++ requires suitable queries and indexes:

```sql
CREATE INDEX ix_accounts_lab_tenant_currency
ON `commerce`.`banking_lab`.`accounts`(
    `tenantId`, `currency`
);

CREATE INDEX ix_transfers_lab_tenant_request
ON `commerce`.`banking_lab`.`transfers`(
    `tenantId`, `requestId`
);
```

Run this DDL **strictly in an authorized lab**. Check existing index names first to avoid duplicates, and wait for `online` before querying. **A GSI index does not enforce a unique constraint** on `requestId` and never replaces `ctx.insert` of the marker.

### 22.2. Waiting for Indexes to Come Online

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "banking_lab"
  AND keyspace_id IN ["accounts", "transfers"];
```

If names or schemas differ in your lab, adjust keyspaces before running. Never substitute Query/index lookups for KV receipt checks during ambiguous-outcome resolution without controlling scan consistency and commit timing.

### 22.3. Balance Report

```sql
SELECT META(a).id AS accountId,
       a.tenantId,
       a.currency,
       a.balanceMinor,
       a.state
FROM `commerce`.`banking_lab`.`accounts` AS a
WHERE a.tenantId = "LAB-TRANSFER-A"
  AND a.currency = "VND"
ORDER BY accountId;
```

### 22.4. Total Balance Report

```sql
SELECT a.tenantId,
       a.currency,
       COUNT(1) AS accountCount,
       SUM(a.balanceMinor) AS sumBalanceMinor
FROM `commerce`.`banking_lab`.`accounts` AS a
WHERE a.tenantId = "LAB-TRANSFER-A"
  AND a.currency = "VND"
GROUP BY a.tenantId, a.currency;
```

With only A/B and one transfer as in section 5, expected `sumBalanceMinor = 1900000`. If Account C was added or resets were incomplete, recompute the baseline for the **exact checked Account set**.

### 22.5. Inspecting Transfer Markers

```sql
SELECT META(t).id AS transferId,
       t.requestId,
       t.sourceAccountId,
       t.destinationAccountId,
       t.amountMinor,
       t.currency,
       t.state
FROM `commerce`.`banking_lab`.`transfers` AS t
WHERE t.tenantId = "LAB-TRANSFER-A"
ORDER BY transferId;
```

SQL++ reports are post-hoc audit tools; they never replace determining commit status via the transaction response plus policy-compliant KV receipt reads.

### 22.6. `NOT_BOUNDED`, `REQUEST_PLUS`, and Snapshots

| Mode / Read Path | Meaning | Limitation |
| --- | --- | --- |
| KV `GET` by account ID | Direct read of current document | Two separate `GET`s can still see different instants |
| SQL++ GSI `NOT_BOUNDED` | Does not wait for indexes to catch up | May temporarily miss recent commits |
| SQL++ `REQUEST_PLUS` | Waits for indexes up to query consistency point | Increases latency; does not lock future writers |
| Transaction-context reads | Reads within supported transaction isolation/visibility | Does not replace a system-wide ledger or audit |

With continuously mutating data, an out-of-transaction `SELECT SUM` can reflect inconsistent instants per query/Server semantics. Never rely on one `SELECT SUM` alone to claim zero money loss across arbitrary races. Financial reconciliation requires journals, watermarks, batch consistency, and transaction evidence.

## 23. Extension: Double-Entry Journal and Per-Transfer Reconciliation

### 23.1. Why Cumulative Balances Alone Are Insufficient

An Account's current balance is a **materialized summary state**. When investigating a discrepancy, knowing A's current balance does not explain **why**. Real financial systems need immutable posting entries, business timestamps, transaction IDs, origin metadata, and tamper protection.

In this lab, the `Transfer` record already captures source, destination, amount, and idempotency. An advanced exercise can add:

```text
ledger::<tenantId>::<requestId>::DEBIT
ledger::<tenantId>::<requestId>::CREDIT
```

Example:

```json
{
  "_class": "ledgerPosting",
  "tenantId": "LAB-TRANSFER-A",
  "requestId": "REQ-0001",
  "accountId": "account::LAB-TRANSFER-A::A",
  "currency": "VND",
  "amountMinor": -250000,
  "side": "DEBIT"
}
```

```json
{
  "_class": "ledgerPosting",
  "tenantId": "LAB-TRANSFER-A",
  "requestId": "REQ-0001",
  "accountId": "account::LAB-TRANSFER-A::B",
  "currency": "VND",
  "amountMinor": 250000,
  "side": "CREDIT"
}
```

This is an **illustrative posting schema**. Debit/credit naming, signs, and accounting rules must follow your product's accounting standards. In the lab, the simple invariant is:

\[
\text{debit.amountMinor}+\text{credit.amountMinor}=0.
\]

### 23.2. If Adding a Ledger, Include It in the Same Transaction

Never insert two postings separately after Accounts commit and call it an atomic journal. If an extension requires Account balances and postings to stay consistent together:

- Stage both postings with deterministic IDs **inside the same SDK transaction**, within verified feature/size limits.
- Ensure every writer follows the same transaction protocol or a single-source-of-truth accounting workflow.
- Never edit or delete committed postings from normal user APIs; reversals are new postings.
- Run reconciliation jobs checking postings, receipts, and balances for mismatches.
- Protect retention, audit logs, metadata, write permissions, and backups.

In large systems, **the ledger is typically the source of truth** and balances are reconciled materialized views; the core lesson uses Account balances to demonstrate ACID mechanics without claiming it is a full accounting architecture.

### 23.3. Incident Classification Rules

| Observation | Assessment |
| --- | --- |
| Balanced postings matching Account balances | Expected in lab once committed cleanly |
| `COMMITTED` receipt missing a posting | Data/workflow bug if ledger is a mandatory invariant |
| Duplicate postings for the same ID | Must be blocked via deterministic IDs / idempotency |
| Postings sum to 0 yet balance disagrees | Reconcile balance mutations and posting history |
| Balances match yet duplicate receipt for logical request | Data/idempotency violation |

## 24. Intentional Failure Testing: Failing Before Commit

### 24.1. Throwing After Staging Debit but Before Credit

In an **isolated lab test build**, throw an exception before the callback completes:

```java
cluster.transactions().run(ctx -> {
    var a = ctx.get(accounts, sourceId);
    var b = ctx.get(accounts, destinationId);

    // Stage debit and receipt per lab logic.
    ctx.replace(a, debitBody);

    // Strictly for rollback testing.
    throw new IllegalStateException("LAB_FORCE_ABORT");

    // No credit step is staged past this line.
});
```

`debitBody` is validated JSON built in the test; this snippet is **fault-control pseudocode**, not a standalone compilable class because `throw` makes subsequent statements unreachable. The point is: when a callback aborts before commit, staged mutations never become an accepted debit.

### 24.2. Expected State

| Component | Before Test | After Confirmed Transaction Abort |
| --- | ---: | ---: |
| A | 1,500,000 | 1,500,000 |
| B | 400,000 | 400,000 |
| Sum | 1,900,000 | 1,900,000 |
| Test receipt ID | Absent | No `COMMITTED` receipt |

Do not reuse `REQ-0001` if a receipt from an earlier test exists; pick a fresh ID/seed to keep cases isolated.

### 24.3. Do Not Simulate Network Ambiguity by Throwing a Business Exception

`throw new IllegalStateException("LAB_FORCE_ABORT")` simulates an abort **before commit**, not a dropped connection after the Server committed. Testing ambiguous commits requires controlled fault-injection tooling per SDK/cluster version, observing transaction metadata/receipts and recovery paths. Never cut production networks or kill cluster nodes recklessly.

## 25. Testing Sufficient Funds, Negative Amounts, Overflows, and Corrupt Data

### 25.1. Insufficient Balance

Set A=100,000, B=400,000, and request transferring 250,000. Expect:

- Domain validation rejects with `INSUFFICIENT_FUNDS`.
- No `COMMITTED` transfer record exists for that request.
- Both balances remain unchanged.

Never "allow temporary negative balance and fix later" when domain rules forbid negatives. If a product supports overdraft limits, model and test that invariant explicitly.

### 25.2. Zero or Negative Amounts

```text
amountMinor=0   -> reject
amountMinor=-10 -> reject
```

Negative transfers invert debit/credit direction and can be exploited if validation is missing. Refunds/reversals must be **separate business operations** with dedicated authorization and audit trails—never negative transfer amounts.

### 25.3. Destination Overflow

Give B a `balanceMinor` near `Long.MAX_VALUE` and transfer enough to overflow. `Math.addExact` must reject before the transfer stages and commits; never store wrapped negative numbers or round through `double`.

### 25.4. Wrong JSON Data Types

For example, `balanceMinor = "400000"` as a string or `balanceMinor = 100.5` in JSON. Domain validators and migrators must never silently cast and treat them as valid integers. Quarantine malformed records for review rather than patching balances just to pass tests.

### 25.5. Frozen Accounts

If `state = FROZEN`, transfers must reject per rule. When a transaction retries on conflict, it must **re-read `state`**—never transfer using a stale `ACTIVE` snapshot after an account was frozen.

### 25.6. Tenant or Currency Mismatch

Create `account::LAB-TRANSFER-B::Z` in another tenant in VND, or Account C in tenant A in USD. A tenant A request targeting B/Z or A/C must:

- Neither debit nor credit any Account.
- Never expose another tenant's balance or `ownerRef` in API responses.
- Never convert currencies automatically at arbitrary rates.
- Emit an audit log with a reason code and zero PII.

## 26. Multi-Request Concurrency Case Matrix

| Case | Setup | Business Expectation |
| --- | --- | --- |
| Happy path | A 1,500,000, B 400,000, transfer 250,000 | A 1,250,000, B 650,000, `COMMITTED` receipt |
| Request replay | Same `REQ-0001`/payload | No second balance change |
| Reuse ID, wrong payload | `REQ-0001` with 300,000 | Conflict, no transfer |
| Concurrent identical ID | Same key and payload | At most one logical transfer |
| Concurrent distinct IDs, same source | Two 1,000,000 requests from A 1,500,000 | Non-negative balance; at most one commits |
| Insufficient funds | A 100,000, transfer 250,000 | Abort/reject |
| Zero/negative amount | 0 or −1 | Rejected before I/O |
| Source equals destination | Identical document ID | Rejected |
| Cross-tenant | A targets tenant B's Account | Blocked without leaking info |
| Currency mismatch | VND vs. USD | Rejected without silent FX |
| Frozen account | Source state changed | Rejected; stale state never used |
| Overflow | B near `Long.MAX_VALUE` | Rejected without wraparound |
| Invalid JSON amount | String or fractional double | Quarantined/rejected |
| Intentional abort pre-commit | Throw inside callback | No partial transfer |
| SDK callback retry | Transient conflict | No duplicated side effects; stable marker ID |
| Pre-commit timeout | Definite failure per SDK | Resolved per semantics; no double transfer |
| Lost response post-commit | Commit may have succeeded | Re-read receipt; never mint a new ID |
| Deleted transfer record | Marker removed off-protocol | Detected/locked for investigation |
| GSI lag | Query right after commit | Never conclude un-transferred from stale `SELECT` |
| Off-protocol concurrent writer | Import edits balance directly | Caught by policy/audit; fix writer protocol |
| Reactive cancellation | Client cancels mid-operation | Never treat cancellation as definite abort |

### 26.1. Passing a Test Requires More Than an HTTP Status Code

For every case:

1. Record **initial balances** and transfer IDs.
2. Execute the request in the lab.
3. Capture outcomes (including classified exception chains).
4. Read back Accounts/receipt via KV and appropriate consistency.
5. Verify total funds and receipt match **one logical request**.
6. Cross-check CAS/traces/versions where needed without treating CAS as a counter.
7. Record **PASS / FAIL / BLOCKED / NOT_RUN** with rationale.

If tests run on a dataset with uncontrolled concurrent writers, never claim system-wide conservation from one `SELECT SUM`; tie checks to mutations or watermarks.

## 27. Station-by-Station Practice Scenario

### Station A — Environment Preflight

1. Record Couchbase/SDK/Spring Data versions and permissions.
2. Verify `commerce.banking_lab.accounts/transfers` scope and collections.
3. Verify Transactions API and metadata/ATR configuration, timeouts, and durability.
4. Prepare isolated tenant ID and backup/cleanup plans.
5. Proceed only once all resource and permission checks pass.

### Station B — Seed and Baseline

1. Insert both Accounts per section 6.
2. KV `GET` both and record balances/CAS.
3. Confirm transfer receipt `REQ-0001` does not exist.
4. Record sum `A+B = 1,900,000`.
5. Keep data untouched before running the happy path.

### Station C — Anti-Pattern Analysis

1. Diagram separate `debit A` and `credit B` operations.
2. Pinpoint failures occurring between the two mutations.
3. Compute total funds if only the debit succeeds.
4. Explain why per-document CAS alone is insufficient.
5. Skip destructive anti-pattern runs if your environment lacks safe resets.

### Station D — Write the SDK Transaction

1. Implement `InternalTransferCommand` and the service from sections 11–13.
2. Read Accounts **inside** the callback.
3. Validate tenant, currency, state, and sufficient funds.
4. Compute new balances with exact integer arithmetic.
5. Stage the marker and both replaces via `ctx`.
6. Execute one `REQ-0001` request.
7. Record the transaction outcome and two post-check KV reads.

### Station E — Idempotency / Replay

1. Resend the same `REQ-0001` and payload.
2. Confirm `ALREADY_APPLIED` with zero Account mutations.
3. Resend the same ID with a different amount; confirm conflict.
4. Send two concurrent requests with the same ID in an isolated lab.
5. Verify zero duplicate logical receipts or transfers for that key.

### Station F — Insufficient Funds and Validation

1. Pick a fresh run ID with A=100,000.
2. Attempt transferring 250,000: rejected.
3. Test 0/negative amounts, same source/destination, wrong tenant/currency.
4. Test overflow and `FROZEN` accounts if seed permissions allow.
5. Log classified reasons and verify no `COMMITTED` receipt exists.

### Station G — Concurrent Spend

1. Reset Accounts A/B/C per section 16.
2. Dispatch `REQ-0101` and `REQ-0102` concurrently.
3. Collect both successes and exceptions without losing the second future's result.
4. Wait for clear outcomes or resolve per policy.
5. Verify `A+B+C = 1,900,000` and A is non-negative.
6. Confirm receipts match strictly the accepted transfers.

### Station H — Safe Fault Injection

1. On an isolated lab build with a dedicated run ID, trigger an error **before** commit.
2. Verify abort leaves no partial debit or credit.
3. If fault injection is available, simulate response loss / ambiguous commit.
4. Observe the `PENDING_RESOLUTION` workflow and resolve using the same ID/receipt.
5. Never resend with a new ID and never kill production nodes.

### Station I — SQL++ and Reconciliation

1. Create indexes only if authorized in the lab.
2. Wait for indexes `online`; query `accounts` and `transfers`.
3. Record scan consistency and query timestamps.
4. Compare SQL++ output against KV reads by ID.
5. Verify source/destination/amount on every receipt; log anomalies.
6. If testing the ledger extension, verify postings sum to 0.

### Station J — Reporting, Runbook, and Cleanup

1. Complete section 32 results table and section 33 rubric.
2. Document any cases skipped due to versions or permissions.
3. Define retry, timeout, and ambiguity policies for your real stack.
4. Document limitations regarding ledgers, authorization, and financial regulations.
5. Clean up lab resources strictly after reconciliation and approval—never delete markers before balances are reconciled.

## 28. Observability: Tracking Commits, Conflicts, and Preventing Double Transfers

### 28.1. Suggested Metrics

| Metric | Meaning |
| --- | --- |
| `transfer.request.attempts` | Total logical transfer requests received |
| `transfer.committed` | Logical transfers confirmed committed |
| `transfer.already_applied` | Retries matching existing markers |
| `transfer.idempotency_conflict` | Same key reused with differing payload |
| `transfer.rejected_insufficient_funds` | Rejected due to insufficient balance |
| `transfer.rejected_invalid` | Invalid amount, tenant, state, or currency |
| `transfer.transaction_conflict` | Transaction / concurrent mutation conflicts |
| `transfer.transaction_retry_attempts` | Retries reported by SDK or app |
| `transfer.transaction_expired` | Transactions exceeding SDK time bounds |
| `transfer.commit_ambiguous` | Transfers with uncertain commit outcome |
| `transfer.pending_resolution_age` | Age of unresolved reconciliation backlog |
| `transfer.invariant_violations` | Detected total-balance or journal mismatches |
| `transfer.latency` | End-to-end p50/p95/p99 |
| `transfer.kv_latency` | Tracing for GET/replace staging and commit |
| `transfer.outbox_delivery_lag` | Event publication lag post-commit |

Never attach `requestId`, Account ID, `ownerRef`, or raw amounts to high-cardinality metric labels. For investigations, log trace/correlation IDs in access-controlled logging systems containing only permitted fields.

### 28.2. Multiple Callback Executions Are Not Multiple Transfers

The SDK may retry callbacks. Metrics tracking `callback_attempts` must stay distinct from `logical_transfers_committed`. When two concurrent requests share an ID, one committed marker equals one logical transfer—never count failed attempts or retries as transfer volume.

### 28.3. Risk-Based Alerting

On real financial data, **even one confirmed invariant violation** is critical—never wait for a 5% error rate. Other alerts can follow baselines/SLAs for ambiguous backlog age, latency, retries, conflict rates, and errors.

## 29. Rollout, Recovery, and Change Permissions

### 29.1. Announce Success Only After Commit

Orchestration API:

```text
POST /internal/transfers
  authenticate/authorize
  validate request + stable idempotency key
  check existing transfer marker
  execute SDK transaction
    -> confirmed committed: return success + receipt ID
    -> business rejected: return policy error
    -> transient/conflict: bounded retry by same request ID
    -> ambiguous: return pending + reconciliation reference
```

HTTP statuses might include `200/201` (confirmed/replay), `400/409` (validation/business conflict), `403/404` (authorization), `202` (pending resolution per contract), or `503` (unavailable). **Never return `200 success` while commit remains unconfirmed.** Never leak account existence or balances to unauthorized callers.

### 29.2. Canary Migration from Legacy Code

If an existing system uses two non-transactional KV replaces:

1. Inventory every Account writer (APIs, consumers, batch jobs, admin scripts).
2. Standardize request IDs, marker IDs, and retention policies.
3. Add validation, transaction logic, integration tests, and telemetry.
4. Roll out behind a feature flag / canary on a lab tenant or authorized cohort.
5. Monitor conflicts, ambiguity, latency, and invariants before enabling full traffic.
6. Fence/disable legacy writers able to mutate Accounts off-protocol.
7. Reconcile historical balances if prior windows suffered lost updates or partial transfers.

### 29.3. Rolling Back a Feature Does Not Roll Back Money

If a canary misbehaves, pause **new transfer intake** or return controlled pending/reject errors rather than rolling back to unsafe two-KV-replace writes. Committed transfers must remain preserved and reconciled. Fixing an erroneous committed transfer requires an approved reversal/compensation transaction—never arbitrary balance edits.

### 29.4. Least Privilege

| Role | Allowed | Forbidden |
| --- | --- | --- |
| Transfer service | Read/write Accounts + transfer receipts via protocol | Broad DDL, cross-tenant operations |
| Query/report service | Read authorized data | Modify balances |
| Reconciliation worker | Reconcile, open cases, apply approved fixes | Unconditionally delete markers or ledgers |
| DDL operator | Manage indexes per process | Initiate money transfers |
| Test runner | Seed/clean up **lab IDs** | Touch real accounts |

In strict environments, enforce separation of duties between auditors and operators, recording approvals and recovery evidence. Never let an ad-hoc admin `UPSERT` script bypass the lifecycle protocol.

## 30. Cleaning Up the Lab Environment

### 30.1. Permitted Deletion Scope

Strictly when running in an isolated lab with authorization, remove only resources created by **this exercise**:

```text
account::LAB-TRANSFER-A::A
account::LAB-TRANSFER-A::B
account::LAB-TRANSFER-A::C      (if created)
transfer::LAB-TRANSFER-A::REQ-0001
transfer::LAB-TRANSFER-A::REQ-0101
transfer::LAB-TRANSFER-A::REQ-0102
... lab IDs explicitly listed in your run manifest
```

**Never** delete transfer markers while keeping transferred Account balances and then replay the same requests—that breaks idempotency. To reset, isolate the lab, archive reports, restore Accounts and receipts together as **one consistent test state**, or use a fresh run ID.

### 30.2. Dropping Optional Indexes

If you created the two lab indexes in section 22 and no queries/reports depend on them:

```sql
DROP INDEX `commerce`.`banking_lab`.`accounts`.`ix_accounts_lab_tenant_currency`;
DROP INDEX `commerce`.`banking_lab`.`transfers`.`ix_transfers_lab_tenant_request`;
```

Verify the **exact collection, name, owner**, and `DROP INDEX` syntax for your Server version. Never drop someone else's index or any production index. Dropping indexes leaves Account JSON intact, though SQL++ reports lose those query paths.

### 30.3. Cleanup Evidence

Record the lab tenant/run ID, list of created resources, cleanup status, and authorized reviewer. Never parameterize a reset script by tenant on the command line where a real account could be wiped by mistake.

## 31. Common Troubleshooting Matrix

| Symptom | Possible Cause | Investigation / Fix |
| --- | --- | --- |
| A debited yet B not credited | Two separate KV mutations, no transaction | Rebuild with SDK transaction; reconcile historical state |
| Callback `run` succeeds yet receipt missing | Receipt written outside transaction or deleted | Protect ID/collection/protocol and audit |
| Replaying same request transfers twice | New `requestId` per retry or expired marker | Stable ID + marker committed with transfer; long retention |
| `REQ-0001` with different amount accepted | Checked marker existence only, skipped payload check | Compare source/dest/amount/currency/tenant |
| Concurrent identical IDs both pass precheck | Precheck is not a lock | `ctx.insert` marker on shared ID and resolve conflicts |
| Negative balance after two transfers | Validation outside transaction or off-protocol writer | Read/validate inside `ctx`, enforce conflict protocol, audit writers |
| Total balance changes | Missing mutation or external write | Compare journals/receipts; define snapshot scope |
| Transfer crosses tenants | Missing tenant check on both documents | Validate inside transaction; enforce RBAC/app auth |
| VND transferred to USD without FX | Missing currency check | Reject mismatched currencies; dedicated FX workflow |
| Balance wraps to large negative | Unchecked `long +` overflow or `double` | Use `Math.addExact`, integer units, and domain validation |
| Transaction sends duplicate emails | Side effect inside retryable callback | Move to post-commit outbox + idempotent consumer |
| Timeout yet service claims no transfer occurred | Confused ambiguous timeout with definite abort | Check status/receipt/SDK outcome; enter pending resolution |
| SQL++ misses newly committed transfer | GSI lag | Use KV lookup for receipt; `REQUEST_PLUS` for fresh reports |
| `SELECT SUM` shifts mid-run | Concurrent writers, non-snapshot reads | Reconcile via watermarks/ledgers; isolate lab |
| `@Transactional` fails to roll back both `save`s | Transaction manager/operations not wired | Check versions/config and failure-injection ITs |
| Transaction fails with permission error | Missing collection/metadata/ATR RBAC | Verify RBAC/config per SDK and Server version |
| Sudden spike in conflicts | Hot account, retries, high concurrency | Limit concurrency, adjust data model, monitor |
| Concurrent test occasionally fails | Unreset state, tight timeouts, external writers | Fresh run IDs, barriers/deadlines, collect both futures |
| Transfer record deleted during cleanup | Cleanup mixed with active test state | Reset Accounts + receipts together; never delete markers alone |
| Backup restore loses recent transfers | Stale snapshot | Align RPO/RTO, journals/event replay, and restore drills |
| Reversal edits balance directly | Missing reversal posting/record | Issue approved reversal transaction with idempotency |
| API returns 200 for ambiguous transaction | Handler treats any termination as success | Map pending/error distinctly; resolve before confirming |
| Duplicate logical transfers with distinct IDs | Key not preserved across retries | Require `Idempotency-Key` at API boundary |
| Account frozen mid-transfer | Stale snapshot or callback skipped re-validation | Read `state` via `ctx.get` on every attempt |
| Transactions miss SLA | Timeouts, capacity, metadata/compaction load | Inspect metrics/traces, bound load, implement resolution |

## 32. Results and Reconciliation Worksheet

### 32.1. Station-by-Station Results

| Station | Criterion | Expected | Actual | Status |
| --- | --- | --- | --- | --- |
| A | Transactions API + permissions ready | PASS | Unchecked | NOT_RUN |
| B | A/B/marker baseline | 1,500,000 / 400,000 / absent | Unmeasured | NOT_RUN |
| C | Analysis of two separate KV writes | Partial-write risk identified | Unanalyzed | NOT_RUN |
| D | Transaction `REQ-0001` | A=1,250,000, B=650,000 | Unmeasured | NOT_RUN |
| D | Post-commit sum | 1,900,000 | Unmeasured | NOT_RUN |
| D | Transfer receipt | `COMMITTED`, matching payload | Unchecked | NOT_RUN |
| E | Replay same key | `ALREADY_APPLIED`, no re-write | Unmeasured | NOT_RUN |
| E | Reuse key, wrong payload | CONFLICT | Unmeasured | NOT_RUN |
| F | Insufficient funds | Abort/reject, balances unchanged | Unmeasured | NOT_RUN |
| F | Cross-tenant/currency | Rejected | Unmeasured | NOT_RUN |
| G | Two transfers, same source | Non-negative, at most one funded | Unmeasured | NOT_RUN |
| H | Forced abort pre-commit | No partial debit | Unmeasured | NOT_RUN |
| H | Ambiguous commit | Pending/resolution, no double debit | Unmeasured | NOT_RUN |
| I | SQL++ vs. KV | Consistent under test settings | Unmeasured | NOT_RUN |
| J | Lab cleanup | Strictly lab IDs/indexes | Unchecked | NOT_RUN |

Learners must replace **Actual** with real observed data, link to run logs/traces, and record `PASS`/`FAIL`/`BLOCKED`. Never mark `PASS` for a case supported only by theoretical explanation.

### 32.2. Two-Account Post-Check Table

| Account | Before | After `REQ-0001` | After Replay | Unintended Drift |
| --- | ---: | ---: | ---: | --- |
| A | 1,500,000 | 1,250,000 (expected) | 1,250,000 (expected) | Unmeasured |
| B | 400,000 | 650,000 (expected) | 650,000 (expected) | Unmeasured |
| Total | 1,900,000 | 1,900,000 (expected) | 1,900,000 (expected) | Unmeasured |

### 32.3. Case Conclusion Report Template

> During practice run `RUN-ID`, request `REQ-0001` was submitted with source A, destination B, and amount 250,000 VND. Transaction outcome: **[insert real outcome]**. Post-check KV reads showed balance A **[insert]**, B **[insert]**, and receipt **[insert]**. Sum of the isolated account set equaled **[insert]**. Upon resending the same idempotency key, outcome was **[insert]** and Account balances **[did/did not]** change again. All timeouts/conflicts were classified, and unexecuted cases are noted explicitly.

This template is a reporting guide and **must not** be used to claim experimental outcomes without running against a cluster.

## 33. Acceptance Checklist and Rubric

### 33.1. Itemized Checklist

- [ ] Uses exact lab bucket/scope/collections and isolated tenant.
- [ ] Confirmed Couchbase Server/Java SDK support Transactions API and metadata/ATR permissions.
- [ ] Never treats two separate KV `replace` calls as a transaction.
- [ ] Source/destination differ, amount positive, overflow guarded.
- [ ] Tenant, currency, state, and balance validated **inside the transaction**.
- [ ] Debit A, credit B, and receipt staged and committed in the same transaction.
- [ ] Deterministic request ID preserved across all retries.
- [ ] Identical replay causes no extra transfer; payload mismatch is rejected.
- [ ] Zero email, payment API, or message broker side effects inside retryable callbacks.
- [ ] Ambiguous commits detected without assuming timeouts mean definite abort.
- [ ] Tested insufficient funds, frozen state, cross-tenant, currency mismatch, and bad amounts.
- [ ] Tested two transfers from the same source with zero negative balances.
- [ ] Tested intentional pre-commit abort and verified post-check data.
- [ ] Distinguished single-document CAS/`@Version` from multi-document ACID transactions.
- [ ] Kept Spring Data repository calls separate from SDK transactions unless binding is verified.
- [ ] Avoided short TTLs on Accounts or transfer markers that could expire guards.
- [ ] Ran KV verification and SQL++ reporting with appropriate consistency; explained GSI lag.
- [ ] Documented journal/reconciliation plan for audited financial systems.
- [ ] Included metrics, tracing, retry budgets, and pending-resolution runbooks.
- [ ] Defined canary/feature rollback and approved reversal procedures for committed transfers.
- [ ] Real metrics recorded; unexecuted items marked `NOT_RUN` without fabricated numbers.
- [ ] Cleanup removes strictly lab IDs/indexes without deleting active markers.

### 33.2. Suggested 100-Point Rubric

| Category | Max Points | Criteria |
| --- | ---: | --- |
| Data model and invariants | 15 | Tenant, currency, amount, total, idempotency clear |
| SDK transaction | 25 | Both Accounts + receipt in one transaction; validation inside `ctx` |
| Replay / idempotency | 15 | Same key never double-debits; mismatched payload conflicts |
| Concurrency and failure injection | 15 | Evidence for funds contention, overlap, abort, ambiguity |
| Post-check and reconciliation | 10 | KV/SQL++ consistency, totals and receipts match |
| Spring Data / Reactive boundaries | 5 | Never confuses `@Version` or `flatMap` with transactions |
| Security / operability | 10 | RBAC, TTL, retries, monitoring, rollback |
| Report / cleanup | 5 | Clear evidence, safe lab |
| **Total** | **100** | |

Never award points for a "fastest" transaction that skips idempotency or validation. In simulated financial exercises, **correctness comes before benchmarks**.

## 34. Self-Check Questions

1. Why can two consecutive KV `replace` calls reduce the total money sum when one step fails?
2. Does using CAS individually on A and B make both mutations atomic together?
3. Why must account balances use integer minor units or exact decimal representations?
4. With A=1,500,000, B=400,000, transferring 250,000, what are the correct final balances and total?
5. Why must the receipt/idempotency marker commit in the same transaction as debit and credit?
6. If the transfer marker is created first and the debit fails, what bug occurs on retry?
7. If the receipt is created after commit and the app crashes before inserting it, what bug occurs?
8. Why derive the marker ID deterministically from tenant + request ID?
9. Why is an out-of-transaction marker precheck not a lock against two concurrent requests?
10. How does `ctx.insert` on the shared transfer ID create a contention point?
11. When a receipt exists with a different amount, what must happen?
12. Why must transaction callbacks avoid sending emails or calling payment gateways?
13. When the SDK retries a callback, may it generate a new timestamp or request ID?
14. Why must balance and state validation execute inside the transaction?
15. Given two requests each debiting 1,000,000 from A with 1,500,000, can both succeed without going negative?
16. If Account A was `ACTIVE` during request prep yet became `FROZEN` before a retry, what must be checked?
17. Which balance bug does `Math.addExact` prevent?
18. When source and destination belong to different tenants, why is CAS alone insufficient?
19. May CAS from an external KV `GET` replace `ctx.get` inside a transaction?
20. What distinguishes business rejection, definite transaction failure, and an ambiguous commit?
21. Why does a timeout response not prove no money was transferred?
22. What can retrying with a brand-new request ID after an ambiguous outcome cause?
23. If KV does not yet see the marker after a timeout, can you conclude it definitely aborted?
24. Does `@Version` on a Spring Data entity turn two repository `save`s into a distributed transaction?
25. Why is `@Transactional` on a method insufficient proof that the right Couchbase transaction manager is bound?
26. Do `Mono.then`/`flatMap` provide atomicity across two documents?
27. Why does client cancellation not guarantee an in-flight transaction aborted?
28. Does KV `GET` by document ID require a GSI?
29. What does GSI `REQUEST_PLUS` help with in transfer reporting, and what does it not replace?
30. Why do two separate client Account `GET`s fail to form an atomic snapshot?
31. In real financial systems, why is a double-entry ledger often required as the source of truth?
32. How does reversing a committed transfer differ from aborting pre-commit?
33. Why should restoring an old backup never be used to refund a transaction?
34. Why avoid setting short TTLs on transfer receipts?
35. Should callback attempt counts be reported as completed transfer counts?
36. Which invariants can an off-protocol `upsert` writer break?
37. If conflict rates rise without any balance errors, is that a failure or what signal should you investigate?
38. Which metrics matter most when the pending-resolution backlog grows?
39. Why is a SQL++ query returning 0 recent transfers insufficient to conclude a transfer failed?
40. What three conditions must hold before marking a lab step `PASS`?

## 35. Extension Exercises

### A. Transactional Immutable Ledger

Add a `ledger_postings` collection and create two deterministic-ID debit/credit postings inside the same transaction as both Accounts and the receipt. Write a reconciliation query confirming each `requestId` has postings summing to 0, verifying tenant/currency and zero duplicate postings.

### B. Multiple Currencies

Create VND and USD Accounts, **never transferring directly** by copying amounts. Design an FX workflow using trusted rate feeds, quote expiration, explicit rounding, audits, and risk approvals. Contrast this with same-currency transfers in the core exercise.

### C. Retry After Ambiguity with a Request Tracker

Design `transfer_request::<tenant>::<requestId>` in a **distinct namespace** from `COMMITTED` receipts, tracking states `PENDING`/`RESOLVING`/`CONFIRMED`/`REJECTED`. Write a reconciliation job reading receipts, classifying conflicts/unknowns, performing bounded retries, and avoiding double transfers across actor restarts.

### D. Competing Debits in a Reactive Service

Build a Reactor pipeline invoking the **SDK-supported reactive Transactions API**, bounding concurrency and measuring p95 latency and conflicts. Never chain two independent `ReactiveCouchbaseRepository.save` calls. Test client cancellation after request submission.

### E. Auditing a Legacy Off-Protocol Writer

Simulate an import job calling `accounts.upsert` directly off-protocol. Observe how it can skew balances during active transactions, then design RBAC restrictions, writer fencing, runbooks, and detection metrics—strictly on an authorized lab dataset.

## 36. References and Version Notes

Before deploying to real environments, check official documentation for **your exact** SDK, Server, and framework versions:

- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): `transactions().run` callbacks, `ctx.get/insert/replace`, retries, failures, and durability.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `insert`, `replace`, document IDs, CAS, and expiry.
- [Couchbase Server — Transactions](https://docs.couchbase.com/server/current/learn/data/transactions.html): transaction fundamentals, limits, and administration.
- [Couchbase Server SQL++ — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSIs for queries/reports and maintenance costs.
- [Couchbase Server SQL++ — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): inspecting reconciliation query plans.
- [Spring Data Couchbase — Reference](https://docs.spring.io/spring-data/couchbase/reference/): document mapping, `@Version`, repositories/operations, and integration boundaries.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based access and query semantics.

SDK syntax in this lesson provides **templates needing compilation and integration tests** on your actual dependency stack. Specifically verify transaction retry/exception classes, commit ambiguity, Java SDK APIs, metadata/ATR RBAC, Server edition transaction support, isolation, and SQL++ index management syntax. **Never treat a lab guide as a verified production financial implementation.**

## 37. Conclusion

Transferring money between two Accounts in Couchbase is a classic example of **a business operation that cannot be protected by two independent KV mutations**, even when each individual mutation succeeds. A controlled design validates balances, tenant, currency, and state inside the transaction, stages debit, credit, and transfer receipt within **the same transaction**, uses a deterministic request ID to prevent replays, and implements a resolution workflow for ambiguous commits.

**CAS/`@Version`** detects concurrent edits on a single document; the **Transactions API** provides atomic commit/abort across participating operations within supported bounds; **ledgers/idempotency/outboxes** add audit history, deduplication, and safe external integration; and **SQL++/GSI** supports reporting without replacing KV receipt lookups and point-in-time reconciliation. In Spring Data Couchbase, never assume two repository `save` calls or a reactive pipeline join a distributed transaction automatically just because `@Transactional` or `flatMap` is present.

This lab succeeds only when you produce **evidence that total funds are conserved, overdrafts are blocked, duplicates cannot re-transfer, unconfirmed commits never report success, and state can be audited and recovered safely after contention or failures**. Those invariants—combined with authorization, observability, and reconciliation—form the foundation for reliable multi-document transactions.
