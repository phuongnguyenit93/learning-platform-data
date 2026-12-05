# When a Business Constraint Requires a Multi-Document Transaction

In the **SPRING_DATA_COUCHBASE** module, reading, writing, or deleting **a single document** can be performed via `CouchbaseRepository`, `CouchbaseTemplate`, or the Couchbase Java SDK. When a business operation modifies **multiple documents**, a question arises: *If only some of the operations succeed, is the data still valid?*

That is the question that determines **whether a multi-document transaction is needed**. Calling `saveAll` once, calling `save` twice in sequence, or annotating a Java method with `@Transactional` does not automatically guarantee that all changes belong to the same Couchbase transaction.

This lesson in the **Transactions** chapter explains how to identify a **business invariant**, distinguish what single-document CAS can protect from what requires a transaction, and evaluate when to replace a transaction with a single-document model, independent processing, eventual consistency, or a compensating workflow. The examples tie directly to Spring Data Couchbase, document mapping, bucket/scope/collection, SQL++, indexes, TTL, the reactive API, and real-world operational constraints.

## 1. Learning Objectives

After this lesson, you will be able to:

- Clearly state the **business invariant** before deciding to use a transaction; recognize whether the invariant needs to be protected across **one document** or **multiple documents**.
- Explain why a sequence of KV mutations, `repository.saveAll`, `deleteAllById`, or SQL++ modifying multiple documents does not by default provide an **all-or-nothing** contract for the entire business operation.
- Distinguish between **atomicity**, **isolation**, **durability**, **CAS/optimistic locking**, **query scan consistency**, and **idempotency**.
- Choose appropriate scenarios for **Couchbase transactions**: transferring points between two accounts, creating a reservation while deducting inventory, or maintaining a business document and its related lookup document.
- Understand cases **where a transaction is not needed**: single-document operations, independent jobs that tolerate partial results, or read models that can be updated asynchronously.
- Build a multi-document transaction flow using the Couchbase Java SDK, knowing that all operations must be kept within the **transaction context**.
- Classify conflict errors, timeouts, ambiguous commit outcomes, and safe retries; avoid repeating external side effects outside Couchbase when a transaction callback is retried.
- Design invariant tests under concurrency and failures, rather than only testing the happy path.

## 2. Start from Business Constraints, Not from Annotations

A **business constraint** is a condition that data must satisfy in states that the system declares completed. Some constraints involve only one document, while others span multiple documents.

For example, a loyalty points system has two documents:

```text
Bucket:      appdata
Scope:       loyalty
Collection:  accounts

Document key: account::tenant-a::A101
rewardPoints: 150

Document key: account::tenant-a::A102
rewardPoints: 50
```

A user requests to **transfer 40 points** from A101 to A102. The invariant to preserve is:

\[P_{\text{A101}} \ge 0 \quad \text{and} \quad P_{\text{A101}} + P_{\text{A102}} = 200\]

After a successful transaction, the desired state is:

```text
A101: 110
A102:  90
Total: 200
```

If only A101 is written without writing A102, the total becomes **160**. This state **is invalid if it is published as a completed points transfer**.

This is a scenario with a **cross-document invariant**, because the system must coordinate both the deduction and the addition as a single unit. Transferring points between two customers is not simply "two calls to `save`"; it is **a single business action that must not complete halfway**.

### 2.1. Write the Invariant as a Testable Sentence

Instead of saying "we need a transaction because the operation has two steps," describe it clearly:

> After a points transfer command is confirmed as successful, the total points of the two accounts remain unchanged, the source account is non-negative, and there is no case where only one account is updated.

This phrasing is beneficial because it:

1. Identifies what **must not happen**.
2. Identifies what data must be read to make the decision.
3. Identifies what data must change together.
4. Shows how to write an integration test to verify it.
5. Allows considering other solutions, not just transactions.

### 2.2. A Sentence Template to Identify Transaction Needs

Complete the following sentence for your use case:

```text
If document A has been modified but document B has not been modified,
then __________________________ will be violated.
```

If the blank is a **mandatory invariant immediately upon commit**, a transaction may be necessary. If the blank is just "screen B lags by a few seconds" and the business allows it, eventual consistency may be more suitable.

## 3. What Goes Wrong When Writing Two Documents Independently?

Suppose two Spring Data Couchbase entities have been read:

```java
Account source = repository.findById(sourceKey).orElseThrow();
Account target = repository.findById(targetKey).orElseThrow();

source.setRewardPoints(source.getRewardPoints() - 40);
repository.save(source); // May have already committed.

target.setRewardPoints(target.getRewardPoints() + 40);
repository.save(target); // May throw an exception.
```

The code above is an **anti-pattern**. If the second operation encounters a timeout, permission error, CAS error, or cluster failure, the first mutation may already have been persisted. An exception does not automatically reverse the point deduction.

```mermaid
sequenceDiagram
    participant S as TransferService
    participant A as Document A101
    participant B as Document A102
    S->>A: save(A101, points=110)
    A-->>S: Success
    S->>B: save(A102, points=90)
    B--xS: Error or lost response
    Note over A,B: Possibly A=110, B=50
    Note over S: Must not publish transfer as completed
```

**Important limitation:** even if both mutations eventually succeed, another read operation may observe the intermediate state without an appropriate transaction/isolation mechanism. You must consider both **atomic commit** and **data visibility** for the actors involved.

### 3.1. `saveAll` Does Not Solve the Problem Automatically

```java
repository.saveAll(List.of(source, target));
```

A single call to `saveAll` is more convenient in code, but it is not a contract that **both documents succeed together or roll back together**. Similarly, `deleteAllById` accepting multiple keys does not automatically create a transaction.

Let's distinguish:

| Concept | Meaning | Guarantees both documents commit together? |
| --- | --- | --- |
| `save` on one document | A single mutation by key/entity | Does not apply to other documents |
| `saveAll` on multiple entities | An API processing a collection of entities | **Not by default** |
| `@Version`/CAS | Detects stale versions when writing **each document** | **No** |
| SQL++ `UPDATE`/`DELETE` on multiple rows | A single statement querying/modifying a set of documents | Do not infer all-or-nothing for the whole workflow |
| Couchbase transaction using the proper context | Coordinates supported mutations within the transaction scope | **Yes**, subject to the guarantees and limits of the transaction API |
| Durability per mutation | Storage acknowledgment level of a mutation | **Does not** turn a group of mutations into a transaction |

## 4. Atomicity, Isolation, Durability, and Consistency Are Not the Same

To determine whether a constraint requires a transaction, you must understand each property accurately.

### 4.1. Atomicity: All or No Commit

With a **multi-document transaction** executed via the proper API:

- When the commit succeeds, the mutations belonging to the transaction are committed as a single unit.
- When the transaction is aborted before commit, the transaction's changes are not considered complete.
- If the client does not receive an explicit commit confirmation, **the resulting state may be uncertain from the client's perspective**; do not automatically conclude it rolled back just because a timeout occurred.

Atomicity is the core property of the A → B points transfer case.

### 4.2. Isolation: What Do Concurrent Operations See?

A transaction also requires an isolation policy when multiple actors read and write the same data. What matters is not only whether the callback reads A and B, but also whether concurrent writes can conflict.

Do not assume that every Couchbase transaction provides all guarantees of **serializable isolation** for every query type or predicate. Check the isolation level and limitations of the Couchbase Server/SDK version you are using; for invariants based on counts or set conditions, you sometimes need **a document holding a quota/guard** written inside the transaction so competing requests conflict on a single protection point.

### 4.3. Durability: How Persistently Is a Write Acknowledged?

Durability relates to how a mutation is acknowledged in the cluster and its ability to survive node failures. It is **not** synonymous with atomicity. Two KV mutations, each with high durability, can still complete partially if no transaction is used.

### 4.4. Consistency: Both Invariants and Read Freshness

In practice, the word "consistency" is used in two senses that must be separated:

- **Business invariant:** total points, inventory count, and relationships between two documents must hold at commit state.
- **Query scan consistency:** whether a SQL++ query sees the latest KV mutations in the secondary index yet.

The `REQUEST_PLUS` level makes SQL++ wait for the index according to scan consistency semantics; it **does not turn** a sequence of checking quota and then writing a document into a transaction. Conversely, having a proper transaction does not mean every independent query outside the transaction will always have the same freshness observation strategy unless an appropriate requirement is set.

## 5. When Must a Multi-Document Transaction Be Considered?

A strong indicator is that **the operation only makes sense when related changes are committed together**.

| Business Scenario | Documents That Must Change | Invariant to Protect | Is a Transaction Appropriate? |
| --- | --- | --- | --- |
| Transfer points A → B | Source account, target account | No lost/duplicated points; source non-negative | **Yes**, if the two accounts are the source of truth |
| Reserve stock for a new order | Inventory/quota document and reservation/order | Never accept a reservation when out of stock; never deduct stock without a reservation | **Yes**, when this is a single commit unit |
| Move document to archive | Current document and archive copy | Never lose a record or create an invalid state on commit | **Yes**, if an atomic move is needed |
| Create entity and unique lookup key | Business document and guard/index document | No two entities share the same business code/email | **Yes, or design with the same key**, depending on the model |
| Delete account along with related lock status | Account document and control status document | Never leave referenced data in a rule-violating state | **Yes**, if the constraint must hold immediately |
| Write order then update search read model | Source-of-truth order and read projection | Projection may lag by a few seconds | **Usually not required**; outbox/eventual consistency may fit |
| Update status of 1,000 independent documents | 1,000 separate keys | Each item is processed independently | **Usually no**; batching and individual retries are better |
| Read two documents to render a screen | Two reads | No shared change to commit | **Not necessarily**; depends on snapshot requirements |

The word "must" here means **mandatory for protecting the invariant**, not that every cross-document invariant has only a transaction as its solution. You can change the storage model so the invariant resides in **a single document**, or design a workflow that tolerates controlled intermediate states.

## 6. Decision Questions Before Adding a Transaction

Use the following decision tree when designing a use case:

```mermaid
flowchart TD
    A["A business request"] --> B{"Writes multiple documents?"}
    B -->|"No"| C["Single document: KV + CAS/conditional write"]
    B -->|"Yes"| D{"Allows partial success results?"}
    D -->|"Yes"| E["Independent batch + idempotency/retry"]
    D -->|"No"| F{"Can invariant be merged into one document?"}
    F -->|"Yes"| G["Single-document model + atomic mutation"]
    F -->|"No"| H{"Are all operations within supported Couchbase transaction scope?"}
    H -->|"Yes"| I["Couchbase transaction + concurrency testing"]
    H -->|"No"| J["Redesign boundaries, outbox/saga, or compensation"]
```

Five questions to answer in writing:

1. **What is the invariant?** For example, total points unchanged, non-negative inventory, no two accounts sharing the same business code.
2. **Which documents belong to the read set and write set?** What must be read to decide, and which keys will be modified?
3. **Is any window of inconsistency allowed?** If so, how long and who is allowed to observe it?
4. **Can a failure in the second step leave the first step intact?** If not, there must be an atomic mechanism or recovery ensuring the rule.
5. **Are the steps in the same datastore/transaction context?** If Kafka, email, PostgreSQL, or a payment service is involved, a Couchbase transaction **does not automatically cover** them.

## 7. When a Transaction Is Not Needed: One Document Is Enough

If the fields that must change together reside in **one document**, Couchbase KV can execute that document's mutation as a single unit.

For example, a customer has both `rewardPoints` and `rewardTier`:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "rewardPoints": 120,
  "rewardTier": "SILVER"
}
```

A single document replace operation can update both fields. If there are competing requests, Spring Data `@Version`/CAS or KV CAS helps detect stale versions.

```java
Customer customer = repository.findById(customerKey)
        .orElseThrow();

customer.setRewardPoints(160);
customer.setRewardTier("GOLD");

repository.save(customer);
```

The example assumes the entity has the corresponding getters/setters. The point is to show that **two fields in the same document** do not automatically require a multi-document transaction.

### 7.1. When Should Data Be Combined into One Document?

Prefer considering this when:

- The two fields are always read and written together.
- Document size and update frequency remain suitable.
- Atomic updates of multiple attributes on **a single key** are needed.
- CAS or an API-supported sub-document/atomic counter operation can be used.

However, packing all data into one giant document can cause a **hot key**, increase contention and payload size, and hinder scalability. Document design is a trade-off between local atomicity and access scale.

### 7.2. CAS Protects One Document, Not a Group

`@Version` in Spring Data Couchbase is used for optimistic locking on each document when the write API supports it. A method call like:

```java
repository.saveAll(List.of(accountA, accountB));
```

even when both entities have `@Version`, **does not automatically roll back an already completed mutation of accountA if accountB hits a CAS conflict**. CAS is useful for safe updates of individual keys; a transaction coordinates mutations into a single commit unit.

## 8. When a Transaction Is Not Needed: Independent Processing or Eventual Consistency

Not every list of multiple documents needs to be committed together.

### 8.1. Independent Changes

For example, a job reclassifying 5,000 independent customers. If 4,980 succeed, 20 fail, and they can be rerun, a batch with **checkpoints, per-item status, and idempotent retries** is usually more economical than holding a very large transaction.

```text
Job ID: reclassify-2026-11
  C101 SUCCESS
  C102 SUCCESS
  C103 FAILED_RETRYABLE
  C104 UNKNOWN_RECONCILE
  ...
```

A timeout error may mean the client **does not yet know the outcome**, not proof that the mutation did not commit. You must reconcile the key and current state before retrying non-idempotent additions/subtractions.

### 8.2. Read Models or Dashboards That Tolerate Lag

Suppose every time an order is created, the application updates the document `dashboard::daily-sales`. If the dashboard is allowed to lag by a few seconds and the order in the system is the source of truth, you can use events/outbox and update the read model asynchronously.

**You do not need a multi-document transaction just so a dashboard table always has the latest count**, if product requirements allow eventual consistency and there is a resynchronization mechanism.

However, if the dashboard count is used **to enforce payment limits or mandatory quotas**, it is no longer a mere read model; read/write boundaries must be designed to match the invariant.

## 9. Loyalty Account Model with Spring Data Couchbase

Suppose two accounts are in the same collection `appdata.loyalty.accounts`. Sample document:

```json
{
  "tenantId": "tenant-a",
  "accountCode": "A101",
  "rewardPoints": 150,
  "status": "OPEN"
}
```

Entity used in standard repository operations:

```java
package com.example.loyalty;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("loyalty")
@Collection("accounts")
public class Account {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String accountCode;

    @Field
    private long rewardPoints;

    @Field
    private String status;

    @Version
    private Long version;

    public Account() {
    }

    public Account(String id, String tenantId,
                   String accountCode, long rewardPoints,
                   String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.accountCode = accountCode;
        this.rewardPoints = rewardPoints;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getAccountCode() { return accountCode; }
    public void setAccountCode(String accountCode) {
        this.accountCode = accountCode;
    }

    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long rewardPoints) {
        this.rewardPoints = rewardPoints;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Repository:

```java
package com.example.loyalty;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

`findById` and `save` are useful for independent operations. However, **do not** use two regular `repository.save` calls for a points transfer requiring all-or-nothing unless those calls are placed inside a supported transaction.

Entity annotations select the scope/collection; they **do not automatically create** the keyspace. The application must connect to the right bucket, scope, and collection, and the account must have the necessary read/write permissions.

## 10. Multi-Document Transaction Example via the Couchbase Java SDK

The Couchbase Java SDK provides the **Transactions API** to execute supported mutations inside a transaction context. The transfer example below demonstrates how to express the invariant and use the same transaction for both documents.

### 10.1. Illustrative Code

```java
package com.example.loyalty;

import java.util.Objects;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class LoyaltyTransfer {

    private final Cluster cluster;
    private final Collection accounts;

    public LoyaltyTransfer(Cluster cluster, Collection accounts) {
        this.cluster = cluster;
        this.accounts = accounts;
    }

    public void transfer(String authorizedTenantId,
                         String fromKey,
                         String toKey,
                         long amount) {

        if (amount <= 0) {
            throw new IllegalArgumentException(
                    "Points must be greater than 0");
        }
        if (Objects.equals(fromKey, toKey)) {
            throw new IllegalArgumentException(
                    "Cannot transfer to the same account");
        }

        // authorizedTenantId must come from an authenticated and
        // authorized context; do not trust client-declared tenants.
        cluster.transactions().run(ctx -> {
            TransactionGetResult from = ctx.get(accounts, fromKey);
            TransactionGetResult to = ctx.get(accounts, toKey);

            JsonObject fromJson = from.contentAsObject();
            JsonObject toJson = to.contentAsObject();

            if (!authorizedTenantId.equals(
                    fromJson.getString("tenantId"))
                    || !authorizedTenantId.equals(
                    toJson.getString("tenantId"))) {
                throw new IllegalStateException(
                        "Account does not belong to an authorized tenant");
            }

            if (!"OPEN".equals(fromJson.getString("status"))
                    || !"OPEN".equals(toJson.getString("status"))) {
                throw new IllegalStateException(
                        "Account is not ready for transactions");
            }

            Long sourcePoints = fromJson.getLong("rewardPoints");
            Long targetPoints = toJson.getLong("rewardPoints");
            if (sourcePoints == null || targetPoints == null) {
                throw new IllegalStateException(
                        "Document is missing rewardPoints");
            }
            if (sourcePoints < amount) {
                throw new IllegalStateException(
                        "Insufficient points");
            }

            // Prevent integer overflow when adding points.
            long newTarget = Math.addExact(targetPoints, amount);
            long newSource = sourcePoints - amount;

            ctx.replace(
                    from,
                    fromJson.put("rewardPoints", newSource));
            ctx.replace(
                    to,
                    toJson.put("rewardPoints", newTarget));
        });
    }
}
```

The example assumes `accounts` is an SDK `Collection` object pointing to `appdata.loyalty.accounts` and `cluster` has its lifecycle managed by the application. Both keys must be verified for proper format and user authorization before operating on them.

**Key takeaway:** both `ctx.get` and `ctx.replace` go through the **same transaction context**. If the points check fails, the callback throws an exception before commit; if the transaction commits successfully, both mutations belong to the same transaction unit.

Class/method names and transaction options can vary between SDK versions. In production, cross-check the dependency and API documentation for your actual version, especially transaction configuration, timeouts, and handling of ambiguous commit errors.

### 10.2. Why Does the Example Use the SDK Instead of Forcing Repository Usage?

`CouchbaseRepository` and `CouchbaseTemplate` are highly beneficial for entity mapping and regular CRUD. However, you should not assume that **calling two repository methods inside an arbitrary Java lambda** will automatically join a Couchbase transaction.

The SDK example explicitly uses `ctx.get` and `ctx.replace` to express a transaction. When using Spring Data Couchbase transaction integration, you must verify:

- Is there a transaction manager and integration matching the exact version?
- Is `@Transactional` selecting the **right transaction manager**?
- Do those Repository/Template operations actually participate in the same transaction context?
- Are there any SQL++ queries or SDK calls outside the context?
- Are the requirements for timeouts, Couchbase version, and keyspace supported?

**Simply adding `@Transactional` is not enough to claim you have a Couchbase transaction**, and it certainly does not create a joint transaction across Couchbase + JPA/PostgreSQL.

### 10.3. SDK JSON and Spring Data Entity Mapping Are Two Different Layers

The example uses SDK `JsonObject` directly; it does not automatically read Spring Data's `@Document`/`@Field` annotations or converters. Therefore, you must verify the JSON field names, data types, and version of the actual document.

If the application primarily uses Spring Data entity mapping but has a special transactional operation, isolate the SDK transaction logic in **a dedicated persistence adapter/service**, rather than scattering `JsonObject` and transaction details across every business service.

## 11. Transaction Callbacks, Conflicts, and Retries

Transactions do not eliminate contention; they provide a mechanism to coordinate and react when data is modified concurrently.

Two requests transferring points from A101 concurrently:

```text
T0: A101 = 100

Request X: reads A101 = 100, wants to transfer 70
Request Y: reads A101 = 100, wants to transfer 60

If both apply independently, A101 can become negative
or source/target data can be updated inconsistently.
```

When concurrently updating A101 through a transaction, requests may encounter conflicts, and a transaction must retry or abort according to the mechanism supported by the API. When the transaction is retried, the points condition must be **re-evaluated against the valid state on the new attempt**.

### 11.1. Do Not Place External Side Effects Inside a Retryable Callback

Do not write:

```java
cluster.transactions().run(ctx -> {
    // Couchbase transaction operations...
    emailService.sendTransferNotice(); // Unsafe!
});
```

The callback may be re-executed by the SDK upon conflicts or retryable errors according to policy. An email might be sent multiple times even though the transaction only commits once, or sent even if the transaction ultimately fails.

Similarly, avoid inside the callback:

- Calling a payment gateway.
- Sending messages to a broker without a deduplication mechanism.
- Writing side effects to a database that does not participate in the transaction.
- Incrementing a counter outside the transaction.
- Relying on a single callback invocation to generate a business ID/timestamp without a deterministic policy.

Use an **outbox/event** created in a controlled manner inside the transaction (if stored in Couchbase and supported), or design post-commit event publishing with proper idempotency and reconciliation.

### 11.2. Ambiguous Commit States

Especially with network errors or timeouts during the commit phase, the client may not be able to distinguish between:

- The transaction has not committed.
- The transaction committed, but the acknowledgment response was lost.
- The transaction is in a state that needs resolution/reconciliation.

Therefore, **do not treat every exception as rolled back** and do not blindly retry a points transfer command.

A production approach is to assign a unique `transferId` per business request, store a transaction trace/idempotency key protected within the consistency boundary, and then **reconcile by `transferId`** if the outcome is unclear. Only after determining that the previous transfer was not applied, or has already been safely applied per idempotent design, should you decide to retry.

### 11.3. Transaction Retry Differs from Application Retry

- **SDK transaction retry:** internal retry mechanism following the transaction policy and eligible errors.
- **Application retry:** the service receives an error and decides to re-run the use case.
- **User retry:** the user clicks "Transfer" again or the HTTP client resends after a timeout.

All three levels of retry can coexist. If the use case is a **points transfer**, all three levels must align around a **unique request identifier** and duplicate-processing prevention rules.

## 12. Set Invariants: Quotas, Count Conditions, and Write Skew

Not every constraint is tied to two fixed keys. For example, a tenant may have at most 100 ACTIVE reservations:

\[N_{\text{ACTIVE}}(\text{tenant-a}) \le 100\]

An error-prone pattern:

```java
long count = reservationRepository
        .countByTenantIdAndStatus("tenant-a", "ACTIVE");

if (count < 100) {
    reservationRepository.save(newReservation);
}
```

Two requests can both see `count = 99` and each insert a document, bringing the count to 101. Even using a stronger query scan consistency level **does not lock the gap between count and insert**.

### 12.1. Is a Transaction Sufficient for Every Predicate Case?

Do not assume so by default. You must evaluate the isolation level and conflict detection mechanism for **predicates over a set of documents**. If each request only inserts a new reservation with a different key, two transactions might not write to the same document. Depending on the actual isolation guarantees, simply checking the count and adding a new record may fail to create a **shared point of contention** to protect the quota.

A stronger design:

1. Create a `quota::tenant-a` document holding the used slots and the limit.
2. Each reservation creation must **read and update the quota document** simultaneously with creating the reservation in **a single transaction**.
3. Requests for the same tenant contend on the same quota key, enabling concurrent updates to be detected and handled.
4. Ensure every path that creates, cancels, or expires a reservation updates the quota under consistent rules.

If you only use CAS to increment the quota while creating the reservation in an independent mutation, you can end up in a "slot claimed but no reservation exists" state when the second step fails. When the invariant is mandatory, both must be in the same transaction or have another sufficiently strong design with a recovery mechanism.

### 12.2. A Unique Field Is Not a Unique Key

Couchbase guarantees the uniqueness of the **document key within a collection**, but it does not automatically create unique constraints on arbitrary JSON fields like `email`.

If two requests simultaneously check "email does not exist" via SQL++, and then create two customers with **two different keys**, the initial check does not protect uniqueness.

One solution is to use a guard document:

```text
customer::tenant-a::C102
unique-email::tenant-a::hash(normalized-email)
```

Inside a transaction, insert-only the guard and the customer document as a single unit, or design the primary document key based on an appropriate business identifier. When deleting or changing an email, the guard must be maintained under the same consistency rules. Email hashing and normalization require their own policies; this example only illustrates the concept, not an automatic security mechanism.

## 13. SQL++ Inside vs. Outside a Transaction

Spring Data Couchbase supports querying by JSON fields via derived queries, `@Query`, or Template. These queries typically go through the **SQL++ Query Service** and require indexes.

Example reading ACTIVE reservations:

```sql
SELECT META(r).id AS documentKey,
       r.tenantId,
       r.status
FROM `appdata`.`loyalty`.`reservations` AS r
WHERE r.tenantId = $tenantId
  AND r.status = "ACTIVE";
```

An illustrative index:

```sql
CREATE INDEX ix_reservations_tenant_status
ON `appdata`.`loyalty`.`reservations`(
    tenantId,
    status
);
```

**Distinguish clearly:**

- A query called directly via `cluster.query(...)` is a regular Query Service request.
- A query called via a transaction API such as `ctx.query(...)` (when supported by the SDK version) participates in the **transaction context** subject to that API's options and limits.
- A regular repository derived query **does not automatically join an SDK transaction simply because it is called inside a Java callback**.
- Index scan consistency (`NOT_BOUNDED`, `REQUEST_PLUS`, or by mutation state) does not replace a transaction mechanism.

If a use case needs to read conditionally and then write multiple documents, verify how SQL++ participates in transactions, permissions, indexes, timeouts, and isolation levels before relying on the results. When an invariant is tied to counts/sets, consider a **guard document** rather than expecting a single `COUNT` query to protect the entire predicate.

## 14. TTL, CAS, Deletion, and Keyspace Scope

### 14.1. TTL Can Alter a Document Set Independently

A document with expiration may expire while a job is running. If a quota calculation model relies on the number of living reservations, TTL can cause the count to drop **without an explicit cancellation request**.

When maintaining a quota/counter document, you must design how to handle expiration and reconciliation. Do not assume Couchbase automatically updates another counter document when a reservation expires. When TTL is used to clean up temporary data but the invariant requires an exact count, consider storing an explicit status/deadline and a consistent expiration workflow.

### 14.2. CAS and Transactions Coexist with Different Roles

- CAS protects the write condition of **a single document** by version.
- Transactions coordinate supported mutations **across multiple documents**.
- Inside a transaction, the SDK has its own conflict detection and retry mechanisms; do not bring an externally read CAS into a callback expecting it to create a transaction.
- If a document has been updated by another operation, the transaction may need to retry/abort and the business logic must re-evaluate.

### 14.3. Deleting by Key vs. Conditional Deletion

`deleteById` acts on a single document key; `deleteAllById` processes a list of keys and is not automatically all-or-nothing. SQL++ `DELETE ... WHERE` can affect multiple documents based on indexes/conditions, but that does not automatically make **the entire use case** transactional.

If the business operation requires "archive a document then delete the original" as an action that must not complete partially, choose a transaction via an API supporting both source and target collections, or a compensating/idempotent workflow with a clearly defined invariant.

### 14.4. Bucket/Scope/Collection Are Part of the Business Scope

A document key is only unique within a **collection**. Two identical key strings in `appdata.loyalty.accounts` and `appdata.loyalty.archive` are two different documents.

When using transactions across multiple collections, verify server/SDK support, transaction metadata configuration, read-write permissions, and the keyspace of each operation. Do not infer that just because key names match, the transaction is operating on the intended document.

## 15. Comparing Three Design Approaches for the Same Constraint

Suppose we need to update available inventory and write a new reservation.

### Approach A: Two Mutations Without a Transaction

```text
1. Deduct inventory.available
2. Create reservation
```

Pros: simple, low overhead. Risk: step 1 commits, step 2 fails → stock is lost while no reservation exists. **Does not satisfy a strong invariant** without a strict recovery mechanism.

### Approach B: Combine into a Single Document

```json
{
  "inventoryId": "P100",
  "available": 9,
  "reservations": [
    {"id": "R501", "status": "ACTIVE"}
  ]
}
```

A single mutation on one document can update `available` and add the reservation simultaneously. Pros: one key, simple atomicity. Risk: the document grows in size and becomes a hot key; reservation reads/writes can suffer high contention.

### Approach C: Multi-Document Transaction

```text
Transaction:
  read inventory::P100
  check available > 0
  update available - 1
  insert reservation::R501
Commit
```

Pros: keeps documents separated and protects the invariant on commit. Trade-offs: requires the transaction API, conflict handling, timeouts, retries, and load testing.

**Choose an approach based on the invariant, access pattern, contention, and data scale**, not simply because you are "using Spring Data" or want shorter code.

## 16. Important Limitations When Using Transactions

Multi-document transactions are not a magic switch that eliminates all risks.

| Limitation | What to Understand |
| --- | --- |
| **Coordination cost** | Adds metadata reads/writes and commit overhead; do not wrap every independent CRUD operation in a transaction |
| **Conflicts** | Multiple transactions touching the same document may retry, abort, or increase latency |
| **Timeouts** | Long-running transactions are prone to errors and ambiguous outcomes at the commit phase |
| **Queries/indexes** | Attribute-based queries still require indexes; transactions do not create indexes automatically |
| **Large read/write sets** | Transactions spanning too many documents increase resource usage and conflict rates |
| **Side effects** | Email, message brokers, and external systems do not automatically join Couchbase transactions |
| **Cross-datastore** | Couchbase transactions do not automatically create joint ACID semantics with PostgreSQL/JPA |
| **Ambiguous outcomes** | Ambiguous commits require reconciliation/idempotency rather than blind retries |
| **DDL and operations** | Creating buckets, scopes, collections, or indexes is not part of regular business transactions |
| **Version/capabilities** | Syntax, options, and API scope must be verified against your Couchbase Server/Java SDK/Spring Data versions |

Design transactions to be **short**, containing only the read/write steps needed to protect the invariant, limiting fan-out, and avoiding slow service calls inside callbacks.

## 17. Reactive Transactions: Different Coordination, Same Invariant

Spring Data Couchbase provides `ReactiveCouchbaseRepository` with methods returning `Mono`/`Flux`. The Couchbase Java SDK also provides a reactive transactions API in supported versions.

Calls like:

```java
Mono<Account> source =
        reactiveRepository.findById(sourceKey);

Mono<Account> target =
        reactiveRepository.findById(targetKey);
```

or:

```java
Mono<Void> workflow = Mono.when(
        updateSource(),
        updateTarget());
```

**do not create a multi-document transaction**. `Mono.when` only coordinates publisher completion; if one publisher fails, the other publisher's mutation may have already succeeded.

If atomicity is required, use the supported **reactive transaction API/context**, place the related steps within the proper scope, and verify how your SDK version handles retries/commits. Do not arbitrarily call `block()` on a reactive event loop; do not switch from imperative to reactive expecting atomicity to appear automatically.

A reactive workflow with side effects requires extra caution with `retryWhen`/resubscribe, because re-subscribing can **execute mutations again** without idempotency.

## 18. Designing API Responses and Reconciliation

A points transfer service can encounter three states from the caller's perspective:

| Status | Meaning | Response/Action |
| --- | --- | --- |
| `COMMITTED` | Transaction confirmed committed | Return success and transferId |
| `REJECTED` | Business condition not met, e.g., insufficient points | Return business error; do not auto-retry |
| `UNKNOWN` | Timeout/lost response, commit inconclusive | Return reconciliation-needed status or look up by transferId |

Specific HTTP status codes depend on application policy, but **never report a transaction as successful before confirmation** or automatically replay a transfer that may have already committed.

### 18.1. Idempotency Keys Must Be Protected at Write Time

A client-generated or server-issued `transferId` can be used as the key of a business document, e.g., `transfer::tenant-a::T9001`. When handling a request, the application checks/records the `transferId` via an insert-only mutation or an appropriate transaction.

Do not merely use `existsById(transferId)` before transferring points: two requests can both see it absent and proceed simultaneously. Protect uniqueness **at write time**, and allow the same `transferId` to be recognized as the same business intent across retries.

### 18.2. Audit and Ledger

For critical financial or loyalty rules, consider a **ledger recording transfer events** alongside current balances. A ledger aids auditing, reconciliation, and recovery when callback results are unknown. If a ledger entry must always correspond to the two balance changes, it also belongs inside the transaction scope or a design with a proven recoverable invariant.

Transactions solve atomic commits within the datastore, but they do not replace requirements for auditing, controlled logging, and monitoring.

## 19. Testing Invariants Under Failures and Concurrency

A good transaction test must aim to prove that **an invalid state cannot be published as successful**, rather than merely checking that a method finishes without throwing an exception.

### 19.1. Transfer Scenarios

Setup:

```text
A101 = 150
A102 = 50
Total = 200
```

Scenarios:

1. **Success:** transfer 40; verify A101 = 110, A102 = 90, total = 200.
2. **Insufficient points:** transfer 160; callback rejects, both balances remain unchanged.
3. **Same key:** `sourceKey = targetKey`; request rejected before transaction.
4. **Different tenant:** one document does not belong to the authorized tenant; no mutations committed.
5. **Missing document:** a key is deleted before the transaction reads it; handle error, do not report transfer as successful.
6. **Concurrent conflict:** two transfers read/update A101 concurrently; only valid transfers after retry are committed.
7. **Pre-commit failure:** intentionally throw an exception in the callback after staging the first mutation; verify no half-completed state is committed.
8. **Ambiguous commit:** simulate a lost response during commit; look up status by `transferId` instead of immediately re-running.
9. **Duplicate event delivery:** verify a consumer receiving the same `eventId` twice does not add/deduct points twice.
10. **Reactive resubscribe:** verify publisher retries do not create unintended new transfers.

### 19.2. Checking Invariants Against Real Data

```java
Account a = repository.findById(
        "account::tenant-a::A101").orElseThrow();

Account b = repository.findById(
        "account::tenant-a::A102").orElseThrow();

long total = Math.addExact(
        a.getRewardPoints(), b.getRewardPoints());

if (total != 200L) {
    throw new AssertionError(
            "Total points invariant violated");
}
```

This is a post-transaction check **in an isolated test environment**. If other concurrent transactions are running, two independent repository reads do not automatically form a consistent snapshot; structure tests to verify after all related tasks have finished or use an appropriate consistent read mechanism. Do not use two independent key reads as proof of isolation at arbitrary points in time.

### 19.3. Operational Capacity Testing

In addition to correctness, measure:

- Transaction p95/p99 latency as concurrency increases.
- Retry/conflict/abort counts.
- Timeout and ambiguous commit rates.
- Read set/write set sizes per transaction.
- Permission errors, missing indexes, wrong keyspaces, and connection errors.
- Transaction overhead compared to single-document or eventual-batch solutions.
- Recovery behavior after client or node disconnection.

There is no single transaction throughput number suitable for every topology. Use representative data, Couchbase versions, and workloads to decide.

## 20. Guided Hands-On Exercises

Perform on a test Couchbase instance with bucket `appdata`, scope `loyalty`, collection `accounts`; create two account documents A101/A102 with 150 and 50 points.

**Exercise 1 — Detect Partial Completion State.** Write a transfer service using two `repository.save` calls. Intentionally trigger an exception after the first write in an isolated environment. Record each account's value and why the invariant was not protected.

**Exercise 2 — State the Invariant.** Write the formula ensuring total points stay constant and the source remains non-negative. Identify the read set, write set, rejection conditions, and data needed for reconciliation.

**Exercise 3 — SDK Transaction.** Use the transaction API from Section 10 to transfer 40 points. Re-read both documents after a successful commit and verify the 110/90 result.

**Exercise 4 — Contention.** Run two concurrent requests transferring 100 points from A101 in separate transactions; record which request commits or gets rejected after re-evaluation, ensuring points never go negative.

**Exercise 5 — TTL/Quota.** Design a per-tenant reservation quota when reservations can expire via TTL. Explain why merely incrementing/decrementing a counter on create/cancel requests can drift if expiration is not handled.

**Exercise 6 — Unique Email.** Propose how to create a customer and a guard document by normalized email; simulate two duplicate-email requests and demonstrate that two violating customers are not created.

**Exercise 7 — Outbox.** Analyze the business flow "commit an order in PostgreSQL then send a customer update to Couchbase." Explain why a Couchbase transaction does not cover PostgreSQL, and propose an outbox/idempotency approach.

**Exercise 8 — Reactive.** Compare `Mono.when(updateA(), updateB())` with a reactive transaction context, clarifying error/rollback handling and retries.

Use only recreatable test data. Do not inject faults or execute competing transactions against production collections.

## 21. Self-Check

1. If a use case writes two documents but the two changes are independent, is a transaction mandatory? Why?
2. If transferring 40 points with two `save` calls, what happens if the second fails after the first has committed?
3. Does `@Version`/CAS automatically roll back mutations on another document?
4. Why are `saveAll` and `deleteAllById` not considered all-or-nothing transactions?
5. When can data be redesigned so only a single document needs to be updated?
6. Does `REQUEST_PLUS` in SQL++ guarantee that two documents commit together?
7. Why does checking `countByTenantIdAndStatus(...) < limit` fail to protect a quota under two concurrent requests?
8. Why might a multi-document transaction need a **quota guard document** for a set invariant?
9. Why shouldn't you send an email from a transaction callback that can be retried?
10. Does a timeout error during the commit phase prove that the transaction definitely rolled back?
11. Does a Couchbase transaction automatically commit alongside a JPA transaction in PostgreSQL?
12. Why is `Mono.when` not a transaction?
13. How do you use `transferId` to prevent duplicate processing of a transfer when a client retries?
14. When is a batch with checkpoints and idempotency preferable to a transaction?
15. What must be verified regarding the SDK, transaction manager, and keyspace before putting transactions into production?

## 22. Key Takeaways

**A business constraint requires a multi-document transaction when the state published as completed is only valid if multiple mutations commit together.** Start by writing down the invariant, identifying the read/write set, and analyzing failure scenarios; do not start with `@Transactional` or `saveAll`.

In Spring Data Couchbase, **CAS** protects concurrent writes on a single document; **SQL++ indexes and scan consistency** govern query visibility and lookup capabilities; **a transaction context** coordinates supported mutations into a single commit unit. If the invariant can be consolidated into one document, a multi-document transaction is not strictly necessary. If the business accepts eventual consistency or independent tasks, batching, outbox, sagas, and idempotency may be a better fit.

A sound transactional design must also address conflicts, callback retries, ambiguous commits, TTL, bucket/scope/collection boundaries, and external side effects outside Couchbase. Only publish success when you have a confirmed basis, and test both failure paths and concurrency before putting business rules into production.
