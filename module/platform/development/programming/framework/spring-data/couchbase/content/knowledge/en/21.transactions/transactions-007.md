# Direct Transactions Inside a Java SDK Lambda

In the **Transactions** chapter of the **SPRING_DATA_COUCHBASE** module, we already have convenient data-access approaches such as `CouchbaseRepository`, `CouchbaseTemplate`, SQL++ queries, and reactive APIs. Yet when business logic requires **multiple documents to change as a single unit**, sometimes the clearest approach is to use the **Couchbase Java SDK Transactions API** and declare all operations inside a lambda:

```java
cluster.transactions().run(ctx -> {
    // Read/write through ctx; do not use regular KV calls.
});
```

The lambda here is not just a Java block for neatness. The `ctx` parameter represents the **transaction attempt context**: only transaction-aware operations invoked through this context belong to the group of changes that the SDK coordinates to commit or abort. Mixing in `collection.upsert(...)`, `collection.remove(...)`, or `cluster.query(...)` outside the transaction context can inadvertently create independent operations.

This lesson covers **direct transactions inside a Java SDK lambda**, from the read–check–write principle, the `ctx.get`/`ctx.insert`/`ctx.replace`/`ctx.remove` APIs, and a two-account points transfer example, to conflicts, retries, ambiguous commit states, idempotency, metadata/ATR, SQL++, `@Version`/CAS, TTL, boundaries with Spring Data, and integration testing. **No additional SPECIAL_NOTE requirements apply**; the content stays within the assigned Spring Data Couchbase scope.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain when a **cross-document business invariant** requires a transaction instead of two independent mutations.
2. Create a transaction with `Cluster.transactions().run(...)` and understand the role of `ctx`.
3. Use `ctx.get`, `ctx.insert`, `ctx.replace`, and `ctx.remove` for their intended purposes.
4. Distinguish **transaction-aware SDK operations** from regular SDK KV/query calls invoked inside the same lambda.
5. Write a multi-document points transfer service checking tenant, status, and balance inside the same transaction attempt.
6. Recognize that **the lambda can be re-executed by the SDK**; avoid placing payments, emails, or non-idempotent messaging inside the callback.
7. Distinguish **SDK attempt retries**, application-level use-case retries, and client HTTP retries.
8. Handle **committed, rejected, aborted, and ambiguous commit** outcomes without transferring points twice.
9. Understand that Spring Data's `@Version`/CAS remains distinct from the SDK's transaction mechanism.
10. Prepare appropriate clusters/collections, metadata permissions, transaction timeouts, durability, and SQL++ indexes.
11. Write an integration test intentionally injecting a failure after the first mutation, verifying no half-committed state appears.
12. Choose between SDK transactions, `@Transactional`, `CouchbaseTransactionalOperator`, and eventual consistency designs.

## 2. Core Problem: Transferring Points Between Two Accounts

A loyalty application manages two documents in Couchbase:

```text
Cluster:     couchbase.internal
Bucket:      appdata
Scope:       loyalty
Collection:  accounts

Document key: account::tenant-a::A101
  tenantId: tenant-a
  rewardPoints: 150
  status: OPEN

Document key: account::tenant-a::A102
  tenantId: tenant-a
  rewardPoints: 50
  status: OPEN
```

A user wants to **transfer 40 points** from A101 to A102. Business rules:

- The two keys are distinct; transfer amount is greater than 0.
- Both accounts exist, belong to the authorized tenant, and are both `OPEN`.
- The source account has sufficient points and must never go negative.
- When the transfer is confirmed successful, **the total points of both accounts remain unchanged**.

Invariant:

\[
P_{\text{source}} \ge 0,\qquad
P_{\text{source}} + P_{\text{target}} = 200
\]

Valid outcome:

```text
A101: 110
A102:  90
Total: 200
```

If only A101 is deducted without crediting A102, the system violates the invariant in a state published as completed. This is the exact reason to use a multi-document transaction.

### 2.1. Pattern Without a Transaction

```java
GetResult a = accounts.get(sourceKey);
GetResult b = accounts.get(targetKey);

JsonObject source = a.contentAsObject();
JsonObject target = b.contentAsObject();

source.put("rewardPoints", 110);
accounts.replace(sourceKey, source); // May commit immediately.

target.put("rewardPoints", 90);
accounts.replace(targetKey, target); // May fail.
```

When the second mutation fails, the first operation does not automatically roll back. `collection.replace` operates on one document; calling it multiple times in a Java method **does not create atomicity across keys**.

### 2.2. Transactions Differ from Batches

A batch/multi-get/multi-save call does not automatically become an ACID transaction either. **Batching** describes grouping execution; **transactions** describe coordinating commit/abort and isolation for a supported set of operations.

## 3. Java SDK Transactions API Architecture

```mermaid
flowchart TB
    A["Application service"] --> B["cluster.transactions().run(lambda)"]
    B --> C["Transaction attempt context: ctx"]
    C --> D["ctx.get / ctx.insert / ctx.replace / ctx.remove"]
    D --> E["Documents in Couchbase"]
    C --> F["Transaction metadata / ATR"]
    E --> G{"Attempt outcome"}
    F --> G
    G -->|"Commit"| H["Transaction completed"]
    G -->|"Retryable conflict"| B
    G -->|"Abort/error"| I["Do not publish success"]
```

The Couchbase Java SDK provides a transaction API at a lower level than Spring Data Repository/Template:

- `Cluster` is the client connecting to Couchbase.
- `transactions()` provides the entrypoint for transactions.
- `run(...)` executes the callback under SDK policies and context.
- `ctx` is the object for the **transaction attempt**; `ctx.*` calls operate within that context.
- The SDK handles commit, abort, conflicts, retries, and cleanup per version capabilities.

**Do not simulate a transaction manually** by writing document A and storing old data to "compensate" document A if B fails. Compensation can be a valid saga design elsewhere, but it is not equivalent to an atomic commit.

## 4. Version Requirements and Environmental Conditions

Java examples follow **Couchbase Java SDK 3.x** style with `cluster.transactions().run(ctx -> ...)`. Specific APIs, exception class names, options, and feature scope vary across SDK/Server versions; verify against your deployed version.

| Component | What to Check |
| --- | --- |
| **Couchbase Server** | Supports distributed transactions; versions using scopes/collections and transactional SQL++ must have matching features |
| **Couchbase Java SDK** | SDK 3.x with transaction API and server-compatible version |
| **Spring Boot / Spring Data Couchbase** | Compatible dependency set; avoid overriding with an untested SDK version |
| **Data Service** | Can access the transaction's KV documents |
| **Query/Index Service** | Needed when the transaction includes index-backed SQL++ queries |
| **Bucket/scope/collection** | Actually exist and are opened accurately |
| **RBAC** | Read/write on business documents and appropriate metadata/ATR |
| **Durability/replicas** | Matches fault-tolerance, topology, and policy requirements |
| **NTP/clock sync** | Should be maintained across nodes for stable metadata/cleanup handling |
| **Timeout/expiry** | Chosen for workload, understanding how outcomes can become ambiguous during commit |

Never treat "`repository.findById` works" or "SDK `collection.upsert` runs" as proof that transactions work properly. Transactions also depend on **metadata, permissions, context, and commit mechanics**.

## 5. Opening the Right Bucket, Scope, and Collection

A document key is only unique **within a collection**. Identical key strings in two different collections represent two distinct documents.

Example SDK adapter receiving a lifecycle-managed `Cluster` and accessing collections:

```java
package com.example.loyalty;

import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Scope;

public class LoyaltyCollections {

    private final Collection accounts;
    private final Collection transfers;

    public LoyaltyCollections(Cluster cluster) {
        Bucket bucket = cluster.bucket("appdata");
        Scope scope = bucket.scope("loyalty");
        this.accounts = scope.collection("accounts");
        this.transfers = scope.collection("transfers");
    }

    public Collection accounts() { return accounts; }
    public Collection transfers() { return transfers; }
}
```

With a Spring Data entity:

```java
@Document
@Scope("loyalty")
@Collection("accounts")
class Account {
    @Id
    String id;
    @Version
    Long version;
}
```

this entity's repository maps to the corresponding keyspace when the bucket is `appdata`. However, the SDK does not automatically read the entity's `@Scope` and `@Collection` annotations: the adapter must acquire the right collection through the SDK.

**Pitfall:** `bucket.defaultCollection()` is not equivalent to `bucket.scope("loyalty").collection("accounts")`. A transaction succeeding on the wrong collection still produces wrong business state.

## 6. Basic Lambda Syntax

```java
import com.couchbase.client.java.Cluster;

public void runTransaction(Cluster cluster) {
    cluster.transactions().run(ctx -> {
        // Use only operations supported by the transaction SDK.
    });
}
```

It is `ctx` that makes this lambda a transaction callback, not any special power of the `->` syntax. Code inside the callback may execute multiple times when the SDK retries an attempt.

### 6.1. When Is It Considered Successful?

Under the synchronous `run(...)` API, the call returns normally once the transaction is confirmed by the SDK per contract. If the callback throws an exception, the transaction fails, or the commit outcome is uncertain, the caller must classify the error per that version's API.

Never infer:

```java
// Misconception:
cluster.transactions().run(ctx -> {
    ctx.replace(...);
    logger.info("Committed!"); // Log may execute before commit.
});
```

A log line inside the lambda **is not proof of commit**. It can run before final commit or run in an attempt that is later retried or aborted.

### 6.2. The Callback Is a Transaction Attempt, Not a Run-Once Callback

The SDK can re-run the lambda due to conflicts or policy-retryable errors. Therefore, data-dependent calculations must **be re-computed from freshly read documents** on each attempt; never reuse state computed in a prior attempt.

## 7. Four Core KV Operations Inside `ctx`

| Operation | Meaning | Appropriate Scenario |
| --- | --- | --- |
| `ctx.get(collection, key)` | Reads one document in the transaction context | Reading state needed for decisions |
| `ctx.insert(collection, key, body)` | Creates a document only if the key does not exist | Creating transfer records, reservations, unique guards |
| `ctx.replace(transactionGetResult, body)` | Replaces a document read in the context | Updating balances, statuses |
| `ctx.remove(transactionGetResult)` | Deletes a document read in the context | Deleting old state while protecting an invariant |

Illustrative snippet:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult current =
            ctx.get(accounts, "account::tenant-a::A101");

    JsonObject body = current.contentAsObject();
    body.put("status", "SUSPENDED");

    ctx.replace(current, body);
});
```

Key points:

- `ctx.get` returns a **`TransactionGetResult`** for operations within the attempt.
- `ctx.replace` takes the read result and new content, not just a bare key like `collection.replace`.
- `ctx.insert` has **insert-only** semantics; unlike `upsert`.
- `ctx.remove` operates on a document/result belonging to the context.
- Never pass a result from another transaction or a prior attempt into `ctx.replace`.

These methods follow the SDK 3.x pattern; exact imports and option details must be checked against your dependency.

## 8. Insert-Only Is Not `upsert`

A business operation creating a transfer command with a unique `transferId` should enforce a **no-overwrite** condition.

```java
ctx.insert(
        transfers,
        "transfer::tenant-a::T9001",
        JsonObject.create()
                .put("tenantId", "tenant-a")
                .put("status", "APPLIED")
                .put("amount", 40));
```

If the key already exists, the transaction should not silently overwrite it with new data. This helps build an **idempotency/unique guard**, though an existing record must also have **its content reconciled** before returning the prior outcome.

Do not replace with:

```java
// Avoid for idempotency transactions:
// transfers.upsert(transferKey, body);
// This is an independent SDK mutation and can overwrite the record.
```

### 8.1. Why Checking Then Inserting Is Not Enough

```java
if (!transfers.exists(transferKey).exists()) {
    // Race: two clients can both observe the key absent.
    transfers.insert(transferKey, body);
}
```

This is a TOCTOU race. Inside a transaction, use `ctx.insert` or a supported unique/guard mechanism so uniqueness is enforced at write time.

## 9. Replace Must Bind to the Document Just Read in the Attempt

Valid pattern:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult current =
            ctx.get(accounts, accountKey);

    JsonObject body = current.contentAsObject();
    body.put("rewardPoints", 120L);

    ctx.replace(current, body);
});
```

Risky pattern:

```java
GetResult old = accounts.get(accountKey); // Outside transaction.

cluster.transactions().run(ctx -> {
    JsonObject body = old.contentAsObject();
    body.put("rewardPoints", 120L);

    // Data read before the callback may already be stale.
    // Do not treat an out-of-context KV result as a TransactionGetResult.
});
```

Reading a document before the callback is not wrong in every use case, but **if the write decision depends on state that must still hold at commit**, re-read via `ctx.get` and validate inside the callback.

### 9.1. Do Not Rely on Numeric CAS Ordering

Couchbase manages document CAS. CAS is a token to detect document modification; there is no contract that it represents "business version + 1" or "new CAS always equals old CAS + 1."

SDK transactions manage conflicts and write conditions through their own API. Do not manually pass a CAS read from a Spring entity into `ctx.replace` unless a supported contract explicitly allows it.

## 10. Complete Example: Two-Account Transfer Inside One Lambda

The code below is a **synchronous (imperative) example** using the Java SDK. All operations requiring atomicity stay inside the same `ctx`.

```java
package com.example.loyalty;

import java.util.Objects;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class SdkTransferService {

    private final Cluster cluster;
    private final Collection accounts;

    public SdkTransferService(
            Cluster cluster,
            Collection accounts) {
        this.cluster = cluster;
        this.accounts = accounts;
    }

    public void transfer(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing authenticated tenant");
        }
        if (sourceKey == null || targetKey == null
                || Objects.equals(sourceKey, targetKey)
                || amount <= 0) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }

        cluster.transactions().run(ctx -> {
            TransactionGetResult from =
                    ctx.get(accounts, sourceKey);
            TransactionGetResult to =
                    ctx.get(accounts, targetKey);

            JsonObject fromBody = from.contentAsObject();
            JsonObject toBody = to.contentAsObject();

            if (!authorizedTenantId.equals(
                    fromBody.getString("tenantId"))
                    || !authorizedTenantId.equals(
                    toBody.getString("tenantId"))) {
                throw new IllegalStateException(
                        "Account does not belong to an authorized tenant");
            }

            if (!"OPEN".equals(fromBody.getString("status"))
                    || !"OPEN".equals(toBody.getString("status"))) {
                throw new IllegalStateException(
                        "Account is not in OPEN status");
            }

            Long fromPoints = fromBody.getLong("rewardPoints");
            Long toPoints = toBody.getLong("rewardPoints");

            if (fromPoints == null || toPoints == null
                    || fromPoints < 0 || toPoints < 0
                    || fromPoints < amount) {
                throw new IllegalStateException(
                        "Invalid source/target points balance");
            }

            long newFrom = fromPoints - amount;
            long newTo = Math.addExact(toPoints, amount);

            ctx.replace(from,
                    fromBody.put("rewardPoints", newFrom));
            ctx.replace(to,
                    toBody.put("rewardPoints", newTo));
        });
    }
}
```

Assumes `accounts` is an SDK `Collection` pointing to **`appdata.loyalty.accounts`**, and `cluster` is managed by application infrastructure.

### 10.1. Step-by-Step Walkthrough

1. Validate request format before the callback; DB-independent checks can run outside.
2. Start the transaction with `cluster.transactions().run(...)`.
3. Read both accounts via `ctx.get`.
4. Check tenant, status, and balance **inside the transaction**.
5. Compute new values, using `Math.addExact` to catch overflow on the target.
6. Stage both `ctx.replace` calls in the same attempt.
7. Let the SDK execute commit/abort per the transaction contract.
8. Only after `run(...)` returns normally should the command be reported as committed to the caller.

### 10.2. Why Validate Tenant Inside the Lambda?

Suppose you check that the account is `OPEN` before calling `run`, yet another request locks the account immediately afterward. If business rules require "transfer only while `OPEN`," checking only before the callback creates a **race condition window**.

Checking inside the callback against `ctx.get` results binds the decision to the transaction attempt. It does not replace user authentication/authorization; `authorizedTenantId` must come from a trusted context, never blindly from client-supplied tenant fields.

### 10.3. Do Not Send Emails Inside the Lambda

Do not add:

```java
cluster.transactions().run(ctx -> {
    // Two ctx.replace(...) calls.
    emailService.sendTransferSuccess(); // Wrong boundary.
});
```

The lambda may be retried or aborted, while emails do not roll back. Use an outbox or post-commit idempotent mechanism instead of direct side effects.

## 11. Why Can the Callback Be Re-Executed?

When two transactions modify the same account concurrently:

```text
A101 initially has 100 points.

Request X transfers 70 points.
Request Y transfers 60 points.

Both read A101 = 100 around the same time.
```

If both succeeded without coordination, the account could go negative or lose updates. SDK transactions include conflict detection/retry/abort mechanisms per version isolation and policy.

```mermaid
sequenceDiagram
    participant X as Transfer X
    participant DB as Couchbase
    participant Y as Transfer Y
    X->>DB: ctx.get(A101)
    DB-->>X: 100
    Y->>DB: ctx.get(A101)
    DB-->>Y: 100
    X->>DB: ctx.replace(A101, 30)
    Y->>DB: ctx.replace(A101, 40)
    Note over X,Y: Two transactions touch the same document
    DB-->>X: Commit or conflict per processing schedule
    DB-->>Y: May retry/abort
    Note over Y: If retried, must re-read balance
```

**Never write a callback assuming "it runs exactly once."** The callback must be safe when the SDK retries: re-read data, re-check invariants, and avoid mutating external state outside the transaction.

### 11.1. Local Variables Can Be Affected by Retries

Dangerous pattern:

```java
AtomicInteger localCounter = new AtomicInteger();

cluster.transactions().run(ctx -> {
    localCounter.incrementAndGet();
    // Write business data via ctx...
});

// localCounter is not guaranteed to equal 1.
```

If the callback runs across multiple attempts, an external counter increments multiple times. Do not treat that variable as a count of committed transactions, nor use it as a `transferId`.

### 11.2. Timestamps and IDs Across Attempts

If `transferId` changes on every retry, the system struggles to recognize the same business intent. Assign a stable `transferId` **before** starting the transaction, and use the same key across all attempts.

Business timestamps must also be clearly defined: request arrival time, commit time, or event-record time? Do not assume timestamps generated across callback retries are interchangeable.

## 12. Idempotency: Retrying the Same Request Must Not Transfer Points Twice

Using the transaction SDK alone is not enough to avoid duplicating *a use case* when an HTTP client resends after a timeout. A committed transaction can look failed to a client if the acknowledgment is lost.

### 12.1. Saving the Transfer Record Inside the Same Transaction

For example, add collection `appdata.loyalty.transfers` and key:

```text
transfer::tenant-a::T9001
```

Inside the same callback, after calculating the new balances:

```java
ctx.replace(from,
        fromBody.put("rewardPoints", newFrom));
ctx.replace(to,
        toBody.put("rewardPoints", newTo));

ctx.insert(transfers, transferKey,
        JsonObject.create()
                .put("transferId", transferId)
                .put("tenantId", authorizedTenantId)
                .put("sourceKey", sourceKey)
                .put("targetKey", targetKey)
                .put("amount", amount)
                .put("sourceBalance", newFrom)
                .put("targetBalance", newTo)
                .put("status", "APPLIED"));
```

This example assumes variables `transfers`, `transferKey`, and `transferId` were prepared before the callback. Placing all three mutations in the same transaction preserves the invariant that **balances and the applied transfer record stay synchronized**.

### 12.2. Handling Duplicate Requests

If another request uses the same `transferKey`:

- `ctx.insert` must reject when the key already exists, rather than overwriting.
- The service must **reconcile the payload**: tenant, source, target, and amount; do not treat the same `transferId` with a different payload as a valid duplicate request.
- If the record is already confirmed APPLIED/COMMITTED per design, return the prior result without modifying balances again.
- If the outcome is uncertain, reconcile actual state before retrying.

**Never adopt "auto-retry every exception."** A duplicate-key error from an already successful transfer differs from a network error during commit and differs from an insufficient-balance error.

### 12.3. Unique Key Is Not an Automatic Unique Field

Couchbase guarantees document key uniqueness within a collection. It does not automatically enforce unique constraints on arbitrary JSON fields like email or non-key codes.

If business rules require field uniqueness, design a guard document with a normalized key, inserted via `ctx.insert` alongside the primary entity inside the transaction. Do not just run `SELECT COUNT(*) WHERE email = ...` and create a document with a different key: two competing transactions can both see zero matches depending on isolation/predicate behavior.

## 13. `ctx.remove` and Multi-Document Deletion Constraints

In addition to read/insert/replace, transactions can delete with `ctx.remove`.

Example archiving a document and deleting the active copy:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult original =
            ctx.get(activeCollection, sourceKey);

    JsonObject body = original.contentAsObject();

    ctx.insert(
            archiveCollection,
            archiveKey,
            body);

    ctx.remove(original);
});
```

If the business operation requires "archive and delete source" as a single unit, both `ctx.insert` and `ctx.remove` must sit inside the same transaction context. If the archive insert fails, the source must not be reported as deleted.

**Keyspace note:** the two collections may belong to different scopes or buckets within API/version support limits. Ensure read/write permissions and appropriate metadata. When moving data to an archive, verify keys, document types, retention periods, auditing, and idempotency; the snippet only illustrates the mutations.

### 13.1. Conditional Deletion Differs from Key-Based Deletion

A SQL++ `DELETE ... WHERE` can affect multiple documents by predicate. It is not the same as `ctx.remove(TransactionGetResult)` on a read key. If you need SQL++ mutations inside a transaction, use the version-supported transaction query API; never call `cluster.query(...)` assuming it joins the transaction.

## 14. SDK Calls You Must Not Arbitrarily Invoke Inside a Callback

Side-by-side comparison:

| Call | Part of `ctx` Transaction by Default? | Notes |
| --- | --- | --- |
| `ctx.get(collection, key)` | **Yes**, per SDK contract | Reads via attempt context |
| `ctx.insert(collection, key, body)` | **Yes**, per SDK contract | Insert-only |
| `ctx.replace(result, body)` | **Yes**, per SDK contract | Replaces document read in context |
| `ctx.remove(result)` | **Yes**, per SDK contract | Deletes document in context |
| `collection.get(key)` | **Not by default** | Regular SDK KV |
| `collection.upsert(key, body)` | **No** | Independent KV mutation |
| `collection.replace(key, body)` | **No** | Does not go through `ctx` |
| `collection.remove(key)` | **No** | Independent delete |
| `cluster.query(statement)` | **Not by default** | Out-of-context SQL++ query |
| `ctx.query(statement)` | **Yes if SDK/Server supports that query** | Must check transactional query API |
| `repository.save(entity)` | **Depends on Spring Data integration and context** | Do not assume solely from sitting inside the lambda |
| `template.replaceById(...).one(entity)` | **Depends on Spring Data integration and context** | Needs shared infra and supported operation |

The subtlest bug is calling `ctx.replace` on account A and then calling `collection.upsert` on account B, because both talk to Couchbase inside the same Java lambda and look very much like a single transaction. **In reality, mutation B can execute independently**, so an abort only affects A.

### 14.1. Do Not Use Out-of-Context Queries to Check Transaction Conditions

Example:

```java
cluster.transactions().run(ctx -> {
    // Wrong expectation of atomic snapshot/transactional query:
    QueryResult result = cluster.query(
            "SELECT COUNT(*) ...");
    // Followed by ctx.insert(...) based on count.
});
```

An out-of-transaction SQL++ query has its own visibility and consistency semantics. If a decision must stay inside the transaction, use the supported transaction query API, or switch to a guard document read/written by the transaction.

## 15. Transactions with SQL++: When Is `ctx.query` Needed?

Key-based `ctx.get` operations go through KV and need no secondary index. However, when filtering documents by `tenantId`, `status`, or time ranges, the application may need SQL++.

Example SQL++:

```sql
SELECT META(a).id AS documentKey,
       a.tenantId,
       a.rewardPoints
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = $status;
```

Reference index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts` (
    tenantId,
    status
);
```

In the Java SDK, transaction-aware queries are accessed via `ctx.query(...)` in supporting versions. Parameter syntax, supported statements, and return types must be verified against your SDK version.

### 15.1. SQL++ Indexes Do Not Appear Automatically Because of Transactions

- Full-key lookups generally need no secondary index.
- `WHERE` queries over JSON typically require Query/Index Services and appropriate indexes.
- `EXPLAIN` helps evaluate index usage plans; transactions do not automatically speed up queries.
- `REQUEST_PLUS` is a scan consistency mode on applicable SQL++ paths; **it is not a command to start a transaction**.

### 15.2. Predicates and Write Skew

Suppose a tenant may have at most 100 ACTIVE reservations:

```text
Current COUNT of ACTIVE reservations = 99

Request A: sees 99, creates reservation::A
Request B: sees 99, creates reservation::B
```

If two requests write **two different keys** and only check `COUNT`, analyze isolation and how the transaction detects predicate conflicts. Never assume transactions provide **serializable predicate locking** for arbitrary queries.

An option that is usually easier to reason about is a guard document:

```text
quota::tenant-a
  limit = 100
  occupied = 99

Inside transaction:
  ctx.get(quotaCollection, quotaKey)
  check occupied < limit
  ctx.replace(quota, occupied + 1)
  ctx.insert(reservations, reservationKey, body)
```

Requests for the same tenant contend on the same quota key; when a reservation is cancelled or expires, update/reconcile the quota under the same policy. TTL does not automatically decrement the guard document.

## 16. How Do Spring Data Couchbase and Java SDK Transactions Differ?

An application can still use Repository/Template for everyday use cases:

```java
Account account = accountRepository.findById(key)
        .orElseThrow();

account.setStatus("OPEN");
accountRepository.save(account);
```

Spring Data provides entity mapping, converters, derived queries, and convenient operations. SDK transactions, by contrast, work directly with `Collection`, `JsonObject`, and `ctx`.

| Criterion | Repository / Template | Java SDK Lambda |
| --- | --- | --- |
| Primary API | Spring Data `CouchbaseRepository`/`CouchbaseTemplate` | `cluster.transactions().run(ctx -> ...)` |
| Domain mapping | `@Document`, `@Field`, converters | Direct JSON/SDK transcoder |
| Read by key | `findById` | `ctx.get` |
| Create document | `save` or `insertById` | `ctx.insert` |
| Replace document | `save`/`replaceById` | `ctx.replace` |
| Delete document | `deleteById`/`removeById` | `ctx.remove` |
| Transaction scope | Spring manager/operator when operations are supported | Explicit callback/`ctx` |
| CAS handling | `@Version`/optimistic locking | SDK's conflict/transaction mechanism |
| Query by JSON | Derived queries, `@Query`, Template | `ctx.query` where supported |
| Reactive | Reactive Repository/Template | SDK's reactive transactions API per version |
| Access to all SDK options | Depends on abstraction | Typically more direct control |

**Do not replace every Repository with raw SDK** just because one use case needs a transaction. A clean design keeps Repositories for CRUD and introduces a dedicated **SDK transaction adapter** for multi-document operations.

### 16.1. `@Version Long` and CAS

A Spring Data entity may declare:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;

@Document
@Scope("loyalty")
@Collection("accounts")
class Account {
    @Id
    private String id;

    @Version
    private Long version;
}
```

`@Version` lets Spring Data carry CAS metadata and enforce optimistic locking when writing single documents through corresponding APIs.

However:

- Java SDK transactions **do not require every JSON payload to have Spring's `@Version` field**.
- `ctx.get`/`ctx.replace` use the SDK transaction context and do not auto-update `version` on a previously read Spring Data object.
- After an SDK transaction, an older Spring Data object may hold stale CAS; another service should re-read before writing.
- Single-document CAS **does not replace** a two-document transaction.

### 16.2. Can Repositories Be Called Inside the Lambda?

Some Spring Data Couchbase versions support transaction integration for supported operations inside an SDK transaction callback. **Not every version, operation, custom fragment, or manually instantiated bean behaves identically.**

Do not assume:

```java
cluster.transactions().run(ctx -> {
    // Insufficient proof that all following calls are transactional:
    accountRepository.save(a);
    accountRepository.save(b);
});
```

Check version-specific documentation, transaction-aware infrastructure, and abort integration tests. When unsure, **use `ctx` for every mutation in the same use case**.

## 17. Spring `@Transactional` and `CouchbaseTransactionalOperator`

Two alternatives to the SDK lambda are:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transfer(...) {
    // Supported Spring Data operations.
}
```

and reactively:

```java
return couchbaseTransactionalOperator.execute(status ->
        reactiveTemplate.findById(Account.class)
                .one(accountKey)
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return reactiveTemplate.replaceById(Account.class)
                            .one(account);
                }));
```

Key differences:

- `@Transactional` requires the Spring transaction interceptor to apply to the method, typically through a **Spring proxy**.
- `CouchbaseTransactionalOperator` expresses scope programmatically for Publisher pipelines, relying on the corresponding reactive manager/integration.
- SDK `cluster.transactions().run(...)` directly creates the context for transaction-aware SDK operations.
- **Do not arbitrarily nest mechanisms**, assuming RDBMS-style nested transactions or savepoints.
- When a Spring app uses both JPA and Couchbase, select the manager explicitly; a JPA transaction does not automatically coordinate a Couchbase commit.

The SDK lambda is useful when a workflow needs specific SDK capabilities and wants explicit transaction control inside an adapter.

## 18. Reactive Java SDK Transactions Differ from Synchronous Callbacks

Java SDK 3.x also has a reactive transaction API in supporting versions, typically accessed through a reactive transaction entrypoint; it differs from the synchronous `cluster.transactions().run(...)` callback.

**Never** wrap a `Mono` chain by arbitrarily calling `subscribe()` inside a synchronous callback:

```java
cluster.transactions().run(ctx -> {
    reactiveRepository.save(a).subscribe(); // Unsafe.
    reactiveRepository.save(b).subscribe(); // Unsafe.
});
```

Those subscriptions run independently, may finish after the lambda exits, and do not implicitly join the SDK transaction context.

If reactive execution is needed:

1. Choose the **reactive transactions API** actually supported by your SDK/Server.
2. Return and compose publishers per the reactive attempt context contract.
3. Never manually subscribe to side branches.
4. Ensure every read/write requiring atomicity stays in the same context.
5. Handle cancel/timeout/retry and idempotency.
6. Verify with an integration test using a real subscription.

Do not treat `Mono.when(saveA, saveB)` as a transaction either: it only coordinates publishers and creates no atomic commit without a transaction scope.

## 19. Handling Exceptions Inside the Callback

### 19.1. Business Errors

If balances are insufficient or the tenant is invalid, the callback can throw an exception. Never stage a mutation and then **swallow the error**:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult source = ctx.get(accounts, sourceKey);

    try {
        validateAndStageMutation(ctx, source);
    } catch (RuntimeException ex) {
        logger.warn("Business operation failed", ex);
        // Dangerous: callback returns normally.
    }
});
```

A callback returning normally may cause the SDK to continue toward commit per contract or hit an operation-marked error; **never depend on ambiguous behavior**. Keep error signals explicit so the transaction aborts/handles them cleanly.

### 19.2. Duplicate Key Errors

`ctx.insert` on an existing key raises an error preventing duplicate creation. For an idempotency record, this may mean "this request was already applied" or "the ID was reused for a different payload." Inspect the actual persisted record; never blindly convert every duplicate-key error into success.

### 19.3. Conflicts and Retries

The SDK may auto-retry an attempt after a recoverable conflict. However, if business conditions become false on the fresh attempt, **reject** the operation; never force a mutation using stale state.

### 19.4. Ambiguous Commit Outcomes

At certain network failure or timeout points, the client may not know whether the transaction committed. **Do not treat every exception as a guaranteed rollback.**

Classify errors per your actual Java SDK version (e.g., transaction failed/expired/commit ambiguous categories), then reconcile via `transferId`. Avoid relying solely on exception message strings to decide whether to retry.

## 20. Business Outcome Handling Table

| Application State | Meaning | Appropriate Handling |
| --- | --- | --- |
| `COMMITTED` | Transaction confirmed committed | Return result/receipt |
| `REJECTED` | Business condition failed | Return business error; do not auto-retry indefinitely |
| `ABORTED` | Transaction failed and outcome is known | Controlled retry if error is retryable |
| `UNKNOWN` | Client does not yet know if commit occurred | Reconcile by idempotency key/`transferId` |
| `DUPLICATE_MATCH` | `transferId` already used with identical payload and confirmed outcome | Return prior outcome |
| `DUPLICATE_CONFLICT` | Same `transferId` yet different payload | Reject; do not overwrite |

**Note:** this is an **application-layer state model**, not a fixed table of SDK exception names or return types. Map from SDK outcomes according to your version.

### 20.1. Which Retries Are Safe?

- **Internal attempt retry:** managed by the transaction SDK; callback must be side-effect-safe.
- **Service method retry:** only after classifying errors and ensuring proper idempotency.
- **HTTP/message delivery retry:** reuse the same stable business ID; never generate a new transfer.

Never immediately retry a transfer upon timeout, because the previous attempt **may already have committed**.

## 21. Metadata/ATR, Durability, Timeouts, and Cleanup

Couchbase distributed transactions use metadata such as the **Active Transaction Record (ATR)** to track and process transaction states. Depending on SDK/version, metadata is stored in a default collection or a configured location.

The application needs:

- Read/write permissions on business documents and corresponding transaction metadata permissions.
- Never manually delete ATRs/metadata as a "quick rollback" workaround.
- Expiration/timeout configuration aligned with workload.
- Understanding of durability levels and replica/topology requirements.
- Monitoring of transaction conflicts, retries, aborts, ambiguous commits, and cleanup.
- Clock synchronization across nodes when operating the cluster.

### 21.1. Durability Differs from Atomicity

Atomicity is whether mutations in a transaction **commit together per contract**. Durability concerns storage acknowledgment and fault-tolerance levels. Setting high durability on two independent KV calls **does not** turn them into a transaction.

### 21.2. Keep Transactions Short

Do not cram thousands of independent documents, slow HTTP calls, or report generation into a two-account points transfer callback. Wide transactions expand read/write sets, contention, timeouts, and coordination cost.

### 21.3. Document Expiration Is Not Transaction Timeout

Distinguish:

- **Transaction expiration/timeout**: limit on transaction lifetime.
- **Document TTL**: when a document expires in Couchbase.
- **KV/query timeout**: limit on a single operation.
- **HTTP deadline**: time a client waits for a response.

In particular, in many transaction APIs, TTL/expiry options for mutations may have specific constraints; do not assume every `collection.upsert(..., expiry(...))` has a transactional equivalent in `ctx`. Check your API version before combining expiry with transactional documents.

## 22. Testing: Happy Path

Using a test Couchbase cluster (or equivalent integration environment), set up the fixture:

```text
appdata.loyalty.accounts

A101 = 150
A102 =  50
```

JUnit 5 example, assuming `service` and `accounts` are initialized in the fixture:

```java
@Test
void transferUpdatesBothDocuments() {
    service.transfer(
            "tenant-a",
            "account::tenant-a::A101",
            "account::tenant-a::A102",
            40);

    long a = accounts.get("account::tenant-a::A101")
            .contentAsObject().getLong("rewardPoints");

    long b = accounts.get("account::tenant-a::A102")
            .contentAsObject().getLong("rewardPoints");

    assertEquals(110L, a);
    assertEquals(90L, b);
    assertEquals(200L, Math.addExact(a, b));
}
```

This test is only valid if initial fixture data was created in isolation and the transaction actually ran. Read back via regular SDK after `run(...)` succeeds to verify final state.

## 23. Testing: Failure After the First Mutation

A critical test is **deliberately failing after staging mutation A but before mutation B**, then verifying A did not commit by itself.

```java
public void subtractThenAbortForTest(
        Collection accounts,
        Cluster cluster,
        String sourceKey,
        long amount) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult source =
                ctx.get(accounts, sourceKey);

        JsonObject body = source.contentAsObject();
        long current = body.getLong("rewardPoints");

        if (current < amount) {
            throw new IllegalStateException("Insufficient points");
        }

        ctx.replace(
                source,
                body.put("rewardPoints", current - amount));

        throw new IllegalStateException(
                "FORCED_ABORT_TEST_ONLY");
    });
}
```

Test:

```java
@Test
void abortDoesNotCommitOnlySourceDeduction() {
    assertThrows(
            RuntimeException.class,
            () -> subtractThenAbortForTest(
                    accounts,
                    cluster,
                    "account::tenant-a::A101",
                    40));

    long source = accounts.get("account::tenant-a::A101")
            .contentAsObject().getLong("rewardPoints");

    long target = accounts.get("account::tenant-a::A102")
            .contentAsObject().getLong("rewardPoints");

    assertEquals(150L, source);
    assertEquals(50L, target);
}
```

JUnit and SDK imports are omitted to focus on logic; specific exception types may be wrapped by the SDK, so the assertion uses `RuntimeException.class` as an example.

**Never include intentional abort methods in production APIs.** This is strictly a verification test on resettable data. The test must await transaction completion and a confirmed abort outcome; do not use simulated network faults causing ambiguous commits as proof of rollback.

### 23.1. Why Is This Test Stronger Than Checking Logs?

Seeing "Transaction started" or "`ctx.replace` invoked" only shows **part of the callback ran**. Re-reading data after transaction abort proves mutation A did not commit independently.

## 24. Testing Concurrency and Idempotency

Beyond happy path and forced abort, test:

| Case | Input | Invariant to Verify |
| --- | --- | --- |
| Two transfers from same source | Same A101, total exceeds balance | Neither goes negative; outcomes classified |
| Concurrent target update | Another request modifies A102 during transfer | No lost updates; conflict/retry per contract |
| Duplicate `transferId` | Same T9001, identical payload | Points not transferred twice |
| Duplicate `transferId`, different payload | T9001 reused for two different commands | Rejected rather than returning wrong outcome |
| Client timeout after commit | First attempt applied yet response lost | Look up T9001; do not submit a new transfer |
| Account suspended | `status` changes `OPEN` → `SUSPENDED` | Transfer rejected once condition no longer holds |
| Cross-tenant account | Source or target belongs to another tenant | No commit, no unauthorized data exposure |
| Missing account | `ctx.get` finds nothing | Remaining document not deducted/credited |
| Archive insert + source remove | One step fails | No lost document from partial completion |
| Missing metadata permissions | Transaction lacks ATR permissions | Clear error, not treated as key not found |
| Wrong keyspace | SDK uses default collection instead of `accounts` | Test catches wrong namespace |
| SQL++ missing index | Tenant/status query fails | Query error not treated as "no documents" |

For concurrency tests, do not assert only individual request status responses. **Read the final state** of all involved documents and verify invariants after all requests/transactions have finished.

## 25. Common Misconceptions

| Claim | Why It Is Wrong or Incomplete |
| --- | --- |
| "Statements inside one lambda share a transaction" | Only transaction-aware operations through `ctx`/supported integration participate |
| "`collection.upsert` inside `run` is transactional" | Regular KV mutations are independent; they do not automatically follow `ctx` |
| "`ctx.insert` is like upsert" | Insert-only rejects an already-existing key |
| "The callback always runs once" | The SDK can retry attempts |
| "Logging success at the end of the callback proves commit" | Commit still proceeds via the SDK after the callback returns |
| "An exception guarantees rollback occurred" | Ambiguous commits can still happen |
| "`@Version` protects two documents together" | CAS protects one document, not a group commit |
| "Repository and SDK share context because they share a cluster" | Still depends on integration and operation support |
| "Using `REQUEST_PLUS` gives you a transaction" | Scan consistency differs from atomicity |
| "Enabling transactions automatically creates indexes" | SQL++ queries still require appropriate indexes |
| "A transaction delivers Kafka messages exactly once" | Kafka does not join Couchbase transactions |
| "Retrying HTTP after a timeout is always safe" | Can debit/credit a second time if the prior attempt committed |
| "Manually deleting ATRs fixes stuck transactions" | Can break cleanup/recovery mechanisms |
| "Transactions replace tenant checks and RBAC" | Atomicity does not enforce authorization |
| "Reservation TTL automatically updates quota" | Document expiration does not alter another guard/counter document |

## 26. Architecture Combining SDK Transactions and Spring Data

An application does not need to pick "Repository only" or "SDK only" for every use case:

```text
LoyaltyController
       |
       v
LoyaltyApplicationService
       |
       +-------------------+--------------------+
       |                   |                    |
       v                   v                    v
AccountRepository    AccountSearchTemplate   TransferAdapter
(KV CRUD)            (SQL++/mapping)        (SDK transactions)
       |                   |                    |
       +-------------------+--------------------+
                           |
                           v
                 Couchbase cluster
```

Example responsibilities:

- `AccountRepository.findById`: read one account by key.
- Derived queries or `@Query`: search accounts by tenant/status with appropriate indexes.
- `CouchbaseTemplate`: conditional mapped operations or flexible queries.
- `TransferAdapter.transfer`: transfer points across two accounts using `ctx`.
- Dispatcher/outbox: emit post-commit events with idempotency.
- Monitoring: measure conflicts/retries/aborts/timeouts and reconcile outcomes.

**Avoid passing `Cluster` and `Collection` directly into controllers** when business rules require authorization, invariant checks, and idempotency. Encapsulate SDK transactions inside a well-tested adapter/service.

## 27. Hands-On Exercises

Prepare a test cluster with bucket `appdata`, scope `loyalty`, and two collections `accounts` and `transfers`.

### Exercise 1 — Minimal Transaction

Write `cluster.transactions().run(ctx -> ...)` to read one document and change `status` with `ctx.replace`. Explain how it differs from `collection.replace`.

### Exercise 2 — Two-Account Transfer

Implement Section 10, run a 40-point transfer, and verify A101 = 110, A102 = 90.

### Exercise 3 — Forced Abort

Throw `IllegalStateException` right after `ctx.replace` on the source; verify both balances remain unchanged.

### Exercise 4 — Escaping the Context

In a test environment, replace one `ctx.replace` with `collection.upsert`, observe the risk of escaping the transaction, and explain why this must never happen in production.

### Exercise 5 — Contention

Run two transfers from the same source whose combined amount exceeds current points. Observe conflicts/retries/rejections, ensuring source never goes negative.

### Exercise 6 — Idempotency Record

Add `ctx.insert(transfers, transferKey, body)` to the transaction. Resend the same `transferId` and verify points are not transferred twice.

### Exercise 7 — Payload Mismatch

Retry the same `transferId` with a different source/target/amount; ensure the system returns a conflict instead of reusing a mismatched outcome.

### Exercise 8 — Delete and Archive

Use `ctx.insert` into an archive collection and `ctx.remove` on the source inside the same transaction. Inject an error to verify no data is lost.

### Exercise 9 — SQL++

Create an index for tenant/status queries and inspect `ctx.query` in your SDK version. Distinguish out-of-context queries, in-transaction queries, and scan consistency.

### Exercise 10 — Spring Data

Read `Account` via Repository then run an SDK transaction on that key. Explain why the earlier entity's `@Version` can become stale after commit.

### Exercise 11 — Reactive

Compare the synchronous SDK callback, the SDK reactive transaction API, and Spring Data's `CouchbaseTransactionalOperator`. Never call a detached `subscribe()` inside a transaction.

### Exercise 12 — Network Errors and Outcomes

Design `transferId` and a status-lookup API when callers receive timeouts. Distinguish `COMMITTED`, `REJECTED`, and `UNKNOWN`.

### Exercise 13 — TTL and Quota

If reservations have TTL, explain why the quota document does not auto-decrement; propose a transaction/expiration workflow and reconciliation.

### Exercise 14 — Operations

Observe and record attempt counts, conflicts, aborts, timeouts, ambiguous commits, p95/p99 latency, metadata permissions, and query index health.

Perform all exercises strictly on recreatable test data. Never manually delete ATR metadata, alter durability, or inject faults on production clusters.

## 28. Self-Check Questions

1. Why does a Java lambda containing only regular `collection.upsert` calls not create a transaction?
2. How does `ctx.get` differ in context from `collection.get`?
3. How does `ctx.insert` differ from `upsert` regarding existence conditions?
4. Why does `ctx.replace` require the attempt's `TransactionGetResult`?
5. When is a points transfer transaction considered successfully completed?
6. Why does logging inside the lambda not prove commit?
7. If the callback retries, will an external counter always equal the number of commits?
8. Why must tenant/status/balance checks execute inside the transaction attempt?
9. Does Spring Data's `@Version Long` automatically drive SDK transactions?
10. After an SDK transaction, why can a previously read Repository object be stale?
11. Why shouldn't emails be sent inside the callback?
12. When a client times out during commit, can you immediately retry the debit command?
13. How must `transferId` be protected at write time?
14. When a transfer key already exists, why must you verify the payload?
15. Is a `cluster.query` call inside the callback automatically transactional SQL++?
16. Does `ctx.query` automatically create secondary indexes?
17. Why might running `COUNT(*)` and inserting a new key fail to protect a predicate quota?
18. What role does ATR/transaction metadata play?
19. How does durability differ from atomicity?
20. Why is document TTL different from transaction expiration?
21. Does Repository `saveAll` replace an SDK multi-document transaction?
22. Can you put a JPA write inside `ctx` to get ACID across PostgreSQL and Couchbase?
23. Why shouldn't a synchronous SDK callback manually subscribe to a reactive publisher?
24. What does a test intentionally throwing after the first mutation prove?
25. When should you choose sagas/outbox instead of a multi-document transaction?
26. What signs indicate a transaction is too wide or frequently hitting conflicts?

## 29. Key Takeaways

**Direct transactions in a Java SDK lambda are defined by the `ctx` transaction context, not by lambda braces or adjacent Java statements.** Use `ctx.get` to read, `ctx.insert` for conditional creation, `ctx.replace` to update read documents, and `ctx.remove` to delete; never slip a regular SDK mutation outside the context when business rules require all-or-nothing.

Write callbacks assuming they can be re-executed: re-read data, re-check invariants inside the attempt, and never send emails, charge payments, or mutate external counters inside. Protect retries with **`transferId`/idempotency**, distinguish confirmed commits from unknown outcomes, and never infer from a timeout that rollback occurred.

Finally, **Spring Data Repository/Template remain valuable** for CRUD, entity mapping, and SQL++ queries; SDK transactions are the right tool when an explicit multi-document boundary is needed. Matching versions, exact cluster/collection, proper metadata permissions, a sound transaction context, and **abort/conflict integration tests** are what build a trustworthy transactional design.
