# Isolation Levels and `@Transactional` Attributes Whose Support Scope Must Be Verified

In the **Transactions** chapter of the **SPRING_DATA_COUCHBASE** module, a service method can be annotated with `@Transactional`, yet that **does not mean every annotation attribute is enforced by Couchbase the way a relational database enforces it**. Specifically, `isolation = Isolation.SERIALIZABLE`, `propagation = Propagation.REQUIRES_NEW`, `readOnly = true`, or `timeout = 3` are **Spring-layer declarations**; what actually takes effect depends on the **transaction manager, SDK, version, and operation path**.

Couchbase distributed transactions are commonly described as providing **read-committed isolation**, rather than arbitrary selection across all ANSI SQL levels. They coordinate multiple mutations in a transaction, yet **atomic commit**, **isolation**, **durability**, **CAS**, **SQL++ index consistency**, and **business rules** are distinct dimensions. A single annotation attribute cannot substitute for all of those dimensions.

This lesson focuses on **isolation levels** and **which `@Transactional` attributes require verifying support scope** when using Spring Data Couchbase with Repositories, `CouchbaseTemplate`, Java SDK transactions, and the reactive API. The running examples are a two-account points transfer and a per-tenant reservation quota limit.

> **Safety rule:** Only claim an attribute is supported after verifying **the exact version's documentation/API** and proving it with an integration test against real data paths. An annotation that compiles successfully **is not proof** that Couchbase enforces all options inside it.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **atomicity, business consistency, isolation, durability**, and **scan consistency**.
2. Explain **read committed** and phenomena to examine such as dirty reads, non-repeatable reads, phantoms, lost updates, and write skew.
3. Understand why Couchbase transactions cannot be assumed `SERIALIZABLE` merely because a service sets `Isolation.SERIALIZABLE`.
4. Determine the practical scope of `@Transactional` attributes: `transactionManager`/`value`, `propagation`, `isolation`, `timeout`/`timeoutString`, `readOnly`, `rollbackFor`, `noRollbackFor`, and `label`.
5. Explain differences between Spring attributes and Couchbase Java SDK **expiration/durability/retry** settings.
6. Recognize the roles of `CouchbaseCallbackTransactionManager`, the Spring proxy, SDK `ctx`, and `CouchbaseTransactionalOperator`.
7. Model multi-document invariants so transactions genuinely protect them, especially using **quota guards**.
8. Distinguish `@Version`/CAS, SQL++ query/index consistency, and transaction isolation.
9. Design tests measuring **rollback, conflicts, read consistency, timeouts, retries, and ambiguous commits**.
10. Write a checklist proving system guarantees before taking critical business rules to production.

## 2. Running Example: Two Accounts That Must Commit Together

In bucket `appdata`, scope `loyalty`, collection `accounts`:

```text
account::tenant-a::A101
  tenantId: tenant-a
  rewardPoints: 150
  status: OPEN

account::tenant-a::A102
  tenantId: tenant-a
  rewardPoints: 50
  status: OPEN
```

A command transferring 40 points must leave the system at:

```text
A101 = 110
A102 =  90
Total = 200
```

Business invariant:

\[
P_A \ge 0,\qquad P_A + P_B = 200.
\]

If updating A101 succeeds while A102 fails, a total of 160 is invalid to publish as a completed transfer.

### 2.1. What Is Wrong with Two Independent `save` Calls?

```java
Account from = repository.findById(fromKey).orElseThrow();
Account to = repository.findById(toKey).orElseThrow();

from.setRewardPoints(from.getRewardPoints() - 40);
to.setRewardPoints(to.getRewardPoints() + 40);

repository.save(from);
repository.save(to);
```

If `save(from)` commits and `save(to)` throws an exception, Spring Data **does not automatically revert** the first mutation merely because the two calls sit next to each other. Two entities with `@Version` only protect updates on **each document individually** via CAS.

You must ensure both mutations **belong to the same supported Couchbase transaction context**, or redesign the data model so the invariant fits in another atomic unit.

### 2.2. Isolation Is Not Enough If Transaction Scope Is Incomplete

Even a transaction with strong isolation cannot protect an out-of-context SDK `collection.upsert(...)` called between two Spring Data operations. Before discussing isolation, make sure **every relevant operation sits inside the transaction**.

## 3. ACID: Four Letters, Four Distinct Questions

| Aspect | Question | Transfer Example |
| --- | --- | --- |
| **Atomicity** | Do multiple mutations commit/abort as a single unit? | Never publish A101 deducted if A102 is not credited |
| **Consistency** | Is the business invariant preserved after a valid commit state? | Total 200, source non-negative |
| **Isolation** | How may concurrent transactions observe and affect each other? | Which balance can two concurrent transfers from A101 read? |
| **Durability** | Once commit is acknowledged, under what fault tolerance is data persisted? | Choose storage acknowledgment level matching topology |

**Consistency in ACID does not replace writing validation.** The database does not inherently know which tenant owns an account, or that total points must equal 200, unless the application models invariants as protected read/write checks and constraints.

**Isolation does not mean "zero conflicts."** Transactions can hit conflicts or retry. Those mechanisms themselves are part of data protection when multiple requests update concurrently.

### 3.1. Scan Consistency Is Not a Fifth Letter of ACID

SQL++ uses secondary indexes with their own update and scan consistency mechanisms. Options like `NOT_BOUNDED` or `REQUEST_PLUS` control how queries wait for indexes per API semantics; **they do not turn independent KV commands into a transaction**.

## 4. What Problem Does Isolation Solve?

Suppose two requests A and B run nearly concurrently. Without isolation rules, their steps can interleave and produce unexpected outcomes.

Basic phenomena to distinguish:

| Phenomenon | Description | What to Observe |
| --- | --- | --- |
| **Dirty read** | A reads an uncommitted change from B | A observes B's data and then B aborts |
| **Non-repeatable read** | A reads the same document twice in one transaction and gets two different versions because B committed | Does the second read differ from the first? |
| **Phantom read** | A runs the same predicate twice and the result set changes because B inserted/deleted matching documents | Does `COUNT(*)` or the result list change? |
| **Lost update** | One update overwrites another request's change undetected | Two additions both read the stale copy; one addition is lost |
| **Write skew** | Two transactions read the same condition/set yet write different keys, together breaking an invariant | Two requests both see one slot left and book two slots |
| **Read-your-own-writes** | Can a transaction observe mutations it has staged itself? | Re-reading a key after `ctx.replace` |

These are **names of phenomena to test**, not claims that Couchbase necessarily permits or blocks each phenomenon identically across every KV, SQL++, Server, and SDK version path.

### 4.1. Read Committed: Accurate Intuition

**Read committed** aims to prevent an application from observing **uncommitted mutations from other transactions** through supported transactional read paths. However, read committed generally **does not promise an immutable snapshot for the entire lifetime of a transaction**.

Therefore, consider:

- A transaction may read a newer committed version on a subsequent read depending on API semantics.
- Re-executed predicate queries may return a different result set.
- Two transactions writing different documents can still cause **write skew** without a shared point of conflict.
- Having read or staged a document inside a transaction can trigger specific conflict rules; do not infer exact behavior from the isolation level name alone.

**Never assume "read committed = every read inside a transaction always returns identical values."** Exact KV and SQL++ guarantees must be checked against your version's docs.

## 5. Couchbase Transactions and Read-Committed Isolation

In Couchbase distributed transaction lines integrated with Spring Data, **read committed** is the isolation model described in documentation. That does not mean an application can simply add:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
```

and the database will provide serializable isolation.

Factors to distinguish:

1. **The isolation level the transaction engine actually provides.**
2. **Spring annotation `isolation` metadata** and whether the manager accepts or ignores it.
3. **Operation path**: SDK KV transaction, SDK transactional SQL++, Spring Repository/Template, or regular query.
4. **Conflict detection/retry mechanisms**, which may abort certain interleavings instead of returning a value.
5. **SQL++ scan consistency** when queries rely on secondary indexes.

### 5.1. Do Not Force Relational SQL Levels onto Couchbase

Spring Framework defines the enum:

```java
import org.springframework.transaction.annotation.Isolation;

Isolation.DEFAULT
Isolation.READ_UNCOMMITTED
Isolation.READ_COMMITTED
Isolation.REPEATABLE_READ
Isolation.SERIALIZABLE
```

These values are **request descriptors in Spring's contract**. Not every transaction manager implements all isolation levels. With Couchbase, use **the isolation level the engine actually supports** and model invariants accordingly, rather than thinking an enum option forces the SDK to provide a different isolation level.

### 5.2. Do Not Infer from a Sequential Test

Running two requests one after another and seeing both succeed proves nothing about isolation under concurrency. Testing isolation requires **two or more transactions with interleaved execution** and observing commit/abort outcomes, data versions, and callback retry counts.

## 6. Illustrative Schedule: Dirty Read and Commit

Suppose document `account::A101` initially has `rewardPoints = 150`.

```mermaid
sequenceDiagram
    participant T1 as Transaction T1
    participant DB as Couchbase
    participant T2 as Transaction T2
    T1->>DB: Stage A101 = 110
    Note over T1,DB: Not yet committed
    T2->>DB: Read A101 via transaction-aware API
    DB-->>T2: Must not treat T1's uncommitted change as committed data
    T1->>DB: Commit or abort
    Note over T2,DB: Subsequent reads depend on outcome and API semantics
```

The goal of read committed is preventing T2 from treating T1's uncommitted mutation as committed state.

**Important:** the diagram illustrates the concept. A concurrent reader or writer on the same key may encounter conflicts, retries, waits, or failures per API; never assert T2 always receives one specific value at every instant.

### 6.1. Readers Outside Transactions Must Also Be Classified

A normal SDK KV read, a normal SQL++ query, and an in-transaction `ctx.get` **do not share the same visibility contract**. If you want to test dirty reads, specify the read path, client/server version, commit timing, and scan consistency—never run an index query and treat its result as a KV transaction read.

## 7. Illustrative Schedule: Non-Repeatable Read

```text
T1: start transaction
T1: read A101 = 150
T2: update and commit A101 = 130
T1: read A101 again
```

Under read committed generally, there is no fixed snapshot spanning the whole transaction. Yet once a Couchbase transaction has read or touched the same key, **conflict/retry rules** may affect the second read.

Thus, in real experiments, record:

- Is T1 allowed to re-read, or does it conflict/abort/retry?
- If re-read succeeds, which version is returned?
- If the SDK re-runs the callback, is the "second" read still inside **the same attempt**?
- Is the operation KV `ctx.get` or a SQL++ query?
- Exactly when did T2 commit?

Never use a reading from a retried attempt as evidence of a **non-repeatable read within the old attempt**.

### 7.1. Design Lesson

If logic requires "having read a balance, use that exact state to write," perform **read–check–write inside the same callback** using supported operations and rely on the transaction's conflict/validation mechanism. Never pre-read outside the transaction and let the callback use a stale object.

## 8. Phantoms and Write Skew: Invariants Over a Set of Documents

This scenario is far more critical than checking a single account.

Suppose each tenant is allowed at most **100 ACTIVE reservations**:

\[
N_{\mathrm{ACTIVE}}(\text{tenant-a}) \le 100.
\]

Two requests run concurrently:

```text
Initial: ACTIVE count = 99

Request A:
  query COUNT = 99
  create reservation::A

Request B:
  query COUNT = 99
  create reservation::B

After both commit: ACTIVE count = 101
```

Both A and B write **two different keys**. Relying solely on `COUNT(*) < 100` without designing a contention point allows a read-committed system to fail to protect the predicate invariant.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Couchbase
    participant B as Request B
    A->>DB: COUNT ACTIVE tenant-a
    DB-->>A: 99
    B->>DB: COUNT ACTIVE tenant-a
    DB-->>B: 99
    A->>DB: INSERT reservation::A
    B->>DB: INSERT reservation::B
    Note over A,B: Two different keys, no shared guard
    Note over DB: Evaluate isolation and conflict rules of actual API
```

Do not promise "`@Transactional` automatically blocks phantoms/write skew" if the transaction engine and data modeling do not provide that guarantee.

### 8.1. Solution: Quota Guard Document

Create a shared document:

```json
{
  "tenantId": "tenant-a",
  "limit": 100,
  "occupied": 99
}
```

Key: `quota::tenant-a` in collection `loyalty.quotas`.

Inside one transaction:

1. Read guard `quota::tenant-a`.
2. If `occupied >= limit`, reject.
3. Increment `occupied` in the guard.
4. Insert the new reservation using **insert-only**.
5. Commit both mutations together.

```text
Transaction A --> ctx.get(quota::tenant-a) --> ctx.replace(quota)
              \--> ctx.insert(reservation::A)

Transaction B --> ctx.get(quota::tenant-a) --> ctx.replace(quota)
              \--> ctx.insert(reservation::B)
```

Both requests must touch **the same guard document**; the transaction conflict engine now has a shared point to coordinate rather than contending only on distinct reservation keys.

### 8.2. The Guard Must Be Maintained Across Every Business Path

If a reservation is cancelled, changes status, or expires via TTL, the system must update/reconcile the corresponding guard. Couchbase **does not automatically decrement `occupied`** when another document disappears due to TTL.

The guard can also become a **hot key**. At high scale, evaluate quota sharding, contention, latency, and alternative architectures; never treat a guard as zero-cost performance.

## 9. CAS and Optimistic Locking Are Not Isolation Levels

Spring Data Couchbase provides:

```java
import org.springframework.data.annotation.Version;
```

Example entity:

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
    private long rewardPoints;

    @Field
    private String status;

    @Version
    private Long version;

    public Account() {}

    public Account(String id, String tenantId,
                   long rewardPoints, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.rewardPoints = rewardPoints;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }
    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long points) { this.rewardPoints = points; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

- `@Id` is the document key.
- `@Scope` and `@Collection` locate the document; they do not auto-create namespaces.
- `@Version Long` carries **CAS metadata** for optimistic locking in supported Spring Data operations.
- CAS is a Couchbase-managed token, **not an application `+1` business counter**.
- Two `repository.save` calls using CAS on two keys can still commit halfway without a transaction context.

**Isolation** governs visibility/interaction between concurrent transactions; **CAS** is a write precondition detecting whether a single document changed. They complement each other without replacing each other.

## 10. `@Transactional` Is Metadata, Not a Server-Forcing Directive

Spring annotation:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void transfer(...) {
    // ...
}
```

When processed by Spring's transaction infrastructure, the annotation supplies **metadata** to the transaction interceptor/manager. The chosen manager determines how it is implemented against the datastore.

In Spring Data Couchbase, verify:

- Spring transaction infrastructure is enabled.
- The public service method is actually called **through the Spring proxy** under your configuration.
- The Couchbase manager exists and is selected properly.
- Repository/Template operations are compatible and **join the right context**.
- SDK and server configurations meet transaction requirements.
- Any annotation attributes beyond manager selection are actually supported by the implementation.

The table in Section 11 is a **verification checklist**, not a promise that all attributes always take effect.

## 11. Table of `@Transactional` Attributes to Verify

| Attribute | Meaning in Spring | What to Verify with Couchbase |
| --- | --- | --- |
| `transactionManager` / `value` | Selects the transaction manager bean by name/qualifier | **Exact Couchbase manager**, not confused with JPA |
| `propagation` | How the method joins or starts a transaction when another already exists | To what extent does the callback manager support `REQUIRED`, `REQUIRES_NEW`, `NESTED`, etc.? |
| `isolation` | Requested isolation level | **Do not assume** the server switches to `REPEATABLE_READ`/`SERIALIZABLE` |
| `timeout` / `timeoutString` | Transaction deadline understood by the manager | Is it mapped to SDK transaction expiration? |
| `readOnly` | Hint to optimize/flag a read-only transaction | Do not treat as write-permission denial or guarantee SDK rejects mutations |
| `rollbackFor` / `rollbackForClassName` | Rollback rules by exception type | Does the Couchbase callback manager apply them? |
| `noRollbackFor` / `noRollbackForClassName` | No-rollback exceptions per Spring rules | Do not assume staged mutations commit when the callback throws |
| `label` | Metadata/label for transactions in supporting Spring versions | Does the manager read/emit the label, or ignore it? |

**Support varies by version.** Some Spring Data Couchbase docs note that callback-based transaction management supports only a subset of attributes and rollback attributes are ignored compared to JPA. Thus, each row in the table needs concrete verification—merely seeing "the annotation has this parameter" is insufficient.

## 12. `transactionManager`: The First Attribute to Verify

Example:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transfer(...) {
    // Supported Spring Data Couchbase operations.
}
```

`couchbaseTransactionManager` is the **bean name** commonly seen in Spring Data Couchbase configurations; the actual class in several API lines is **`CouchbaseCallbackTransactionManager`**.

This is especially crucial if the app also uses PostgreSQL/JPA:

```text
ApplicationContext
    couchbaseTransactionManager
    transactionManager  (may be JPA)
```

If no manager is specified, Spring resolves one from configuration, risking picking the wrong manager or failing with multiple candidates.

### 12.1. Checking the Actual Bean Name and Type

```java
import java.util.Map;
import org.springframework.context.ApplicationContext;
import org.springframework.transaction.TransactionManager;

public void inspectManagers(ApplicationContext context) {
    Map<String, TransactionManager> managers =
            context.getBeansOfType(TransactionManager.class);

    managers.forEach((name, manager) ->
            System.out.println(name + ": " +
                    manager.getClass().getName()));
}
```

This is a **diagnostic** step, not proof of atomicity. A manager bean existing does not prove Repository operations are participating in transactions; an integration test is still needed.

### 12.2. One Manager Does Not Merge Two Datastores into One

Putting `@Transactional(transactionManager = "couchbaseTransactionManager")` on a method containing both JPA `save` and Couchbase `save` **does not** create ACID across PostgreSQL and Couchbase. Use outbox, sagas, idempotency, or redesign the source of truth per business requirements.

## 13. `isolation`: Why Setting `SERIALIZABLE` Is Not Enough

An example many developers are tempted to try:

```java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(
    transactionManager = "couchbaseTransactionManager",
    isolation = Isolation.SERIALIZABLE
)
public void reserve(...) {
    // Must not claim Couchbase is running SERIALIZABLE.
}
```

Spring's annotation accepts `Isolation.SERIALIZABLE` syntactically, yet the Couchbase manager may **not support this option or may not apply it as expected**. The result may be an ignored option or an exception depending on version/integration path.

### 13.1. Sound Design Approach

1. Document the isolation level that **the Couchbase Server/SDK transaction API actually supports**.
2. Use `Isolation.DEFAULT` if that is the contract supported by the manager, or settings explicitly documented.
3. For invariants prone to write skew, **model a shared conflict point** (quota guard/unique guard) instead of bumping the isolation enum.
4. Run concurrency tests reproducing critical read–write interleavings.
5. Monitor conflicts/retries/aborts in production.

**Never cite a compiling `Isolation.SERIALIZABLE` annotation in architecture docs as proof that the system is serializable.**

## 14. `propagation`: Do Not Assume `REQUIRES_NEW` or `NESTED`

Spring provides values such as:

```java
import org.springframework.transaction.annotation.Propagation;

Propagation.REQUIRED
Propagation.REQUIRES_NEW
Propagation.NESTED
Propagation.SUPPORTS
Propagation.NOT_SUPPORTED
Propagation.MANDATORY
Propagation.NEVER
```

These describe expectations for how a method coordinates when a caller already has an active transaction. With callback-based Couchbase integration, **verify which propagation modes are actually supported**.

### 14.1. Misleading Example

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void outerOperation() {
    repository.save(accountA);
    innerService.updateB();
}
```

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    propagation = Propagation.REQUIRES_NEW
)
public void updateB() {
    repository.save(accountB);
}
```

Developers used to JPA may expect `inner` to always start an independent transaction, commit first, and avoid rolling back with `outer`. **Do not carry that assumption to Couchbase** unless your manager/version explicitly documents full `REQUIRES_NEW` support.

### 14.2. `NESTED` Does Not Auto-Create Savepoints

Many relational systems implement nested transactions via savepoints. Couchbase Java SDK transactions must not be assumed to have **database savepoints** merely because Spring's `Propagation.NESTED` enum exists.

If a workflow needs two distinct boundaries, design two **independent use cases/transactions** with clear outcomes or use a saga, rather than relying on unverified nested behavior.

### 14.3. Self-Invocation Breaks Before Propagation Even Applies

```java
public void outer() {
    this.inner(); // Bypasses Spring proxy under proxy-based AOP.
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void inner() {
    // Never assume a new transaction was started.
}
```

Even if the manager supports propagation, a direct internal call **may never be intercepted**. Verify call paths and bean proxies first before discussing propagation.

## 15. `timeout` and `timeoutString`: Not Every Deadline Is Identical

Example:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    timeout = 3
)
public void slowTransfer() {
    // Do not assume SDK expiration = 3 seconds.
}
```

Spring Framework defines a `timeout` attribute, while the Couchbase Java SDK also has **transaction expiration/timeout** and per-operation timeouts. Spring Data integration may not map annotation `timeout` directly to SDK expiration across every version.

| Deadline | Layer | Impact to Understand |
| --- | --- | --- |
| Spring `@Transactional(timeout)` | Transaction manager if supported | Is it actually enforced by the manager? |
| SDK transaction expiration | SDK transaction | Attempt/transaction lifetime |
| KV operation timeout | Single read/write command | Operation may time out before commit |
| SQL++ query timeout | Query Service/SDK query | Query cut off while waiting for index/results |
| Reactor `timeout` | Application-side Publisher | May cancel subscription |
| HTTP client/gateway timeout | Caller/network | Client may miss commit outcome |

### 15.1. Controlled Testing

1. Configure **one** target timeout source per version docs.
2. Run a test transaction with bounded delay or simulated slowness in an isolated environment.
3. Measure elapsed time until exception/terminal signal.
4. Inspect commit/abort outcome and error type.
5. Repeat with SDK transaction expiration to distinguish behaviors.
6. Do not rely solely on matching `"timed out"` message strings.

### 15.2. A Timeout Does Not Prove Rollback

If the acknowledgment is lost during commit, the transaction **may have committed** even though the client receives a timeout. This is an **ambiguous commit**; you need idempotency and reconciliation instead of blind retries.

## 16. `readOnly`: A Hint, Not Access Control

Example:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    readOnly = true
)
public Account load(String key) {
    return repository.findById(key).orElseThrow();
}
```

In Spring, `readOnly` is a **hint/metadata** for transaction managers and sometimes ORMs, **not an RBAC mechanism**. With Couchbase transaction integration, it may not impose the mutation restriction developers expect.

Do not claim:

- A service with `readOnly=true` guarantees every `save` is blocked.
- `readOnly` can protect data from unauthorized clients.
- It optimizes SQL++ queries or upgrades server-side isolation.
- It replaces using a Couchbase user with least-privilege permissions.

### 16.1. Verifying Read-Only Behavior

Write a dedicated test in a test environment for a method marked `readOnly=true` that **attempts to write** a document, and observe how the manager reacts. Only build a business contract on that behavior if version documentation explicitly guarantees it.

In production systems, base access control on authentication/authorization, RBAC, and API design; never treat `readOnly` as a security boundary.

## 17. `rollbackFor` and `noRollbackFor`: Do Not Copy JPA Rules

JDBC/JPA-style Spring transactions follow rollback rules by checked/unchecked exceptions. Developers commonly write:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    rollbackFor = IOException.class
)
public void importData() throws IOException {
    // ...
}
```

or:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    noRollbackFor = IllegalStateException.class
)
public void transfer() {
    // ...
}
```

However, in several Spring Data Couchbase callback transaction integration lines, documentation notes that **rollback attributes may be ignored** or behave differently from JPA's `PlatformTransactionManager`.

**What must be verified:** which exceptions the callback manager/SDK treat as transaction failures, and whether custom rules apply at all.

### 17.1. Do Not Turn a Failing Callback into a Partial Commit

If business validation rejects after the first mutation, emit an error/abort signal per the supported transaction API. **Never design "stage changes then throw, relying on `noRollbackFor` to commit partially"** without an explicit manager contract.

### 17.2. Catching Exceptions Inside the Callback

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void unsafeTransfer() {
    try {
        repository.save(from);
        repository.save(to);
    } catch (RuntimeException ex) {
        logger.warn("Transfer failed", ex);
        // Swallows error: method may return normally.
    }
}
```

If the method returns normally, transaction infrastructure may not receive the proper failure signal. Some SDK errors may already invalidate the context, but **never rely on ambiguous behavior**. Propagate errors to the boundary and determine outcomes cleanly.

### 17.3. Checked Exceptions Are Not Proof of Commit

Never infer "checked exceptions still commit" out of Spring JDBC habit. Callback managers have their own contract; **test persisted data after the exception**, not just which exception type was thrown.

## 18. `label` and Low-Impact Metadata

Some Spring versions provide `label` to tag transactions:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    label = {"loyalty-transfer"}
)
public void transfer(...) {
    // ...
}
```

This is **Spring metadata**. Unless the manager processes/exposes the label, it does not automatically create Couchbase transaction tags, indexes, telemetry, or alter isolation.

For observability, build **business operation IDs/`transferId`**, transaction attempt metrics, and SDK-appropriate tracing, while **never logging document bodies or passwords**.

## 19. Placing Transactions at the Right Service Boundary

A points transfer use case should have a **public application-service method** called by external callers through a Spring bean/proxy:

```java
@Service
public class TransferApplicationService {

    private final AccountRepository accounts;

    public TransferApplicationService(
            AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long points) {

        // Read, validate, compute, and write both documents
        // using supported Spring Data operations.
    }
}
```

Conditions:

- Spring transaction advice is enabled, e.g., via `@EnableTransactionManagement` and proper infrastructure configuration.
- `couchbaseTransactionManager` is the right manager for the operations used.
- The method is **called through the proxy**, not via `this.transfer(...)` on the target itself.
- Repository/Template operations are compatible and join the transaction context.
- Conditions that must hold at commit are checked **inside the transaction**.
- No standalone out-of-context SDK calls or external side effects leak into it.

### 19.1. Common Proxy Mistakes

- Instantiating the service via `new` instead of injecting from Spring.
- `this.innerMethod()` bypassing the proxy.
- Private/final methods not intercepted under the active proxy mode.
- `@Async`/new threads detaching mutations from the transaction scope.
- Multiple managers present where the annotation picks JPA by mistake.
- Mocked unit tests that never boot real transaction infrastructure.

An `AopUtils.isAopProxy(bean)` test is helpful, yet **insufficient to prove** Couchbase mutations roll back together.

## 20. Spring Data Repository Pattern with Transactions: Make Assumptions Explicit

Repository:

```java
package com.example.loyalty;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

Illustrative service:

```java
package com.example.loyalty;

import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringTransferService {

    private final AccountRepository accounts;

    public SpringTransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(String authorizedTenant,
                         String sourceKey, String targetKey,
                         long amount) {
        if (amount <= 0 || Objects.equals(sourceKey, targetKey)) {
            throw new IllegalArgumentException("Invalid request");
        }

        Account source = accounts.findById(sourceKey).orElseThrow();
        Account target = accounts.findById(targetKey).orElseThrow();

        if (!authorizedTenant.equals(source.getTenantId())
                || !authorizedTenant.equals(target.getTenantId())) {
            throw new IllegalStateException("Wrong tenant");
        }

        if (!"OPEN".equals(source.getStatus())
                || !"OPEN".equals(target.getStatus())
                || source.getRewardPoints() < amount
                || source.getRewardPoints() < 0
                || target.getRewardPoints() < 0) {
            throw new IllegalStateException("Transfer not allowed");
        }

        long nextTarget = Math.addExact(
                target.getRewardPoints(), amount);
        source.setRewardPoints(
                source.getRewardPoints() - amount);
        target.setRewardPoints(nextTarget);

        accounts.save(source);
        accounts.save(target);
    }
}
```

**This pattern is conditional**, not an automatic transaction guarantee:

1. Server/SDK/Spring Data support Couchbase transaction integration.
2. The Couchbase manager bean exists and is selected.
3. `findById`/`save` join the context in your version.
4. Entity `@Version Long` meets transaction integration requirements.
5. Callers invoke the service through the Spring proxy.
6. Keyspace and RBAC/ATR metadata are valid.
7. A forced-abort integration test confirms both mutations abort/roll back together.

If any condition fails, fix the configuration or switch to direct SDK transactions before claiming this method has atomic commit.

## 21. SDK Transactions Help Observe Isolation Independently of Spring Annotations

To separate real Couchbase Server/SDK behavior from Spring interception, write a direct SDK test:

```java
package com.example.loyalty;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class SdkTransferAdapter {

    private final Cluster cluster;
    private final Collection accounts;

    public SdkTransferAdapter(
            Cluster cluster, Collection accounts) {
        this.cluster = cluster;
        this.accounts = accounts;
    }

    public void transfer(
            String authorizedTenant, String sourceKey,
            String targetKey, long amount) {

        cluster.transactions().run(ctx -> {
            TransactionGetResult source =
                    ctx.get(accounts, sourceKey);
            TransactionGetResult target =
                    ctx.get(accounts, targetKey);

            JsonObject from = source.contentAsObject();
            JsonObject to = target.contentAsObject();

            if (!authorizedTenant.equals(from.getString("tenantId"))
                    || !authorizedTenant.equals(to.getString("tenantId"))
                    || !"OPEN".equals(from.getString("status"))
                    || !"OPEN".equals(to.getString("status"))
                    || amount <= 0 || sourceKey.equals(targetKey)) {
                throw new IllegalStateException("Transfer not permitted");
            }

            Long fromPoints = from.getLong("rewardPoints");
            Long toPoints = to.getLong("rewardPoints");

            if (fromPoints == null || toPoints == null
                    || fromPoints < amount || fromPoints < 0
                    || toPoints < 0) {
                throw new IllegalStateException("Insufficient points");
            }

            long nextTarget = Math.addExact(toPoints, amount);
            long nextSource = fromPoints - amount;

            ctx.replace(source,
                    from.put("rewardPoints", nextSource));
            ctx.replace(target,
                    to.put("rewardPoints", nextTarget));
        });
    }
}
```

`ctx.get`/`ctx.replace` use the SDK-managed context. **Never** replace `ctx.replace` with `accounts.upsert(...)` inside the lambda, as regular SDK KV does not automatically join the transaction.

### 21.1. This Is Not a Spring Annotation

The SDK code above operates through the direct transaction API; it **does not read `@Transactional(isolation = ...)`**. This is a helpful way to verify engine limits and separate SDK issues from Spring manager/proxy issues.

### 21.2. SDK Callbacks Can Re-Run

When conflicts happen, the SDK may retry attempts per policy. Every invariant check must re-run on freshly read data. Never send emails, charge payments, or increment external business counters **inside the callback**.

## 22. Spring Data Template, SQL++, and Query Scope

`CouchbaseTemplate`/`CouchbaseOperations` offers key-based read/write operations; SQL++ queries take a different execution path.

Example attribute query:

```sql
SELECT META(a).id AS documentKey,
       a.tenantId,
       a.rewardPoints
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = $status;
```

Index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts` (
    tenantId,
    status
);
```

Things to verify:

- Do queries via `repository.findBy...` or `template.findByQuery(...)` have **transactional query support** in your Spring Data version?
- If using the Java SDK directly, is the query invoked via `ctx.query(...)` or standalone `cluster.query(...)`?
- Do SQL++ Query/Index Services and the matching index exist?
- Where is scan consistency configured and is it compatible with the query path?
- Is the query used to decide a predicate invariant or only to display data?
- How specifically does the transaction API's read committed model apply to queries within the same attempt?

### 22.1. `REQUEST_PLUS` Does Not Upgrade Transactions to `SERIALIZABLE`

`REQUEST_PLUS` makes a query wait for the index per scan-consistency contracts, but it does not turn out-of-context `COUNT(*)` followed by `INSERT` into a serializable transaction. **Index freshness** and **transaction isolation** are two independent axes.

### 22.2. `@Query` Does Not Automatically Join Transactions

A `@Query` method called inside a `@Transactional` service still requires verifying that the query path binds to the right transaction context. The compiler does not check this.

## 23. Reactive: Isolation Still Belongs to the Couchbase Engine

Spring Data Couchbase provides reactive APIs:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveAccountRepository
        extends ReactiveCouchbaseRepository<Account, String> {
}
```

With Reactor, a `Mono`/`Flux` typically only starts executing upon subscription. `Mono.when(...)` or `Flux.merge(...)` **do not auto-create a transaction**.

In supporting Spring Data lines, `CouchbaseTransactionalOperator` sets a transaction scope for a Publisher:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Account> suspend(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException("Does not exist")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }))
            .single();
}
```

**Version note:** `execute(...)` signatures and transaction-integrated operations must be checked against actual Javadoc. Adjust code if your API version differs. The operator does not upgrade isolation to `SERIALIZABLE`; it primarily provides **a programmatic transaction scope**.

### 23.1. `@Transactional(isolation = ...)` on `Mono` Also Needs Verification

Even when a method returns `Mono` and the annotation applies, actual isolation is still governed by the Couchbase engine/manager. Adding an isolation enum does not make Reactor create snapshot serialization or predicate locks.

### 23.2. Avoid Manual `subscribe()` and Context Loss

```java
return operator.execute(status -> {
    reactiveTemplate.replaceById(Account.class)
            .one(accountA)
            .subscribe(); // Detached branch!

    return reactiveTemplate.replaceById(Account.class)
            .one(accountB);
});
```

This pipeline structure is **unsafe** for atomicity. Return **one composed Publisher**, chaining operations with `flatMap`/`then` so the operator tracks the entire lifecycle.

### 23.3. Cancellation Does Not Prove Rollback

Reactor's `timeout(Duration.ofSeconds(3))` or client disconnect can cancel the subscription while commit is in progress. Never treat `cancel` or an HTTP timeout as confirmation that the transaction aborted. Use `transferId`/idempotency and outcome reconciliation.

## 24. Distinguishing Isolation, CAS, Durability, and TTL

| Mechanism | What Does It Protect? | What Does It Not Automatically Protect? |
| --- | --- | --- |
| Transaction atomicity | Supported mutations in the same context commit/abort as a unit | Out-of-context mutations; external side effects outside Couchbase |
| Read-committed isolation | Limits observing uncommitted changes per contract | Does not imply serializable predicate locking |
| `@Version`/CAS | Detects writes from stale document versions in supported ops | Atomicity across two documents |
| SDK durability level | Storage acknowledgment and fault-tolerance level | Transaction scope or tenant permissions |
| SQL++ `REQUEST_PLUS` | Waits for index per scan-consistency semantics | Atomic commit or preventing write skew |
| Document TTL | When a document expires | Does not auto-decrement another counter document |
| `@Transactional(readOnly)` | Metadata/hint for manager | RBAC, strict write prohibition, stronger isolation |

A sound design can use **multiple mechanisms simultaneously**, applying each to the right problem.

### 24.1. TTL and Business Invariants

If a reservation expires automatically after 15 minutes while a quota guard document still counts it as ACTIVE, the quota becomes inaccurate. Transactions only protect changes **executed inside the context**; they do not generate mutations decrementing quota when TTL deletes a reservation. Use an expiration workflow, reconciliation, or an alternative data model.

## 25. Callback Scope and Ambiguous Commit Issues

Inside a transaction, outcomes can be:

- **COMMITTED:** SDK/manager confirms transaction completion.
- **REJECTED:** business condition failed; no commit.
- **ABORTED/FAILED:** transaction aborted/failed with a determined outcome.
- **UNKNOWN:** caller does not know whether commit occurred due to lost connection or timeout at a sensitive phase.

**These are business-level handling labels**, not necessarily SDK enum/exception names.

### 25.1. Do Not Retry Blindly

A committed transfer whose response was lost can be resent by the client. A fresh transaction can still commit **a second transfer** without idempotency.

Design should use:

```text
transferId = transfer::tenant-a::T9001

Inside the same transaction:
  check/create transferId record via protected insert-only
  deduct points from A101
  add points to A102
  save transfer receipt/status

If client retries:
  look up transferId
  compare payload
  return prior outcome or continue reconciliation
```

"transferId does not exist yet" should not be checked solely via `existsById` before writing; two requests can race between precheck and insert.

### 25.2. Callbacks Must Be Side-Effect-Safe

The SDK or manager may re-run the callback in supported scenarios. Never send emails, emit non-idempotent messages, charge via HTTP, or write to PostgreSQL **inside a retryable callback**.

Use outbox/saga/reconciliation when coordinating side effects outside Couchbase.

## 26. Testing `@Transactional` Attributes Properly

A test plan should isolate **specific verification goals** instead of toggling every annotation option at once.

| Test | How to Execute | What to Record |
| --- | --- | --- |
| Manager selection | Select `couchbaseTransactionManager` | Which bean does the interceptor use? |
| Atomicity | Force failure after first mutation | Do A and B commit/abort together? |
| Proxy | Call via Spring bean and compare with self-invocation | Does transaction advice run? |
| Isolation | Two interleaved read/write transactions | Read values, conflicts, retries, attempt counts |
| `propagation` | Outer calls inner with specific value | Documented behavior or fail fast? |
| `timeout` | Controlled delay in test | Does annotation timeout apply or does SDK expiration dominate? |
| `readOnly` | Attempt a mutation in test | Does the manager actually reject writes? |
| `rollbackFor` | Throw checked exception after staging mutation | Do outcome and rule take effect? |
| `noRollbackFor` | Throw unchecked exception after staging mutation | Ignored/overridden by SDK abort? |
| `label` | Attach label and inspect tracing/metadata | Appears in telemetry? |
| SQL++ query | Same predicate alongside KV tests | Does query share context and right index? |
| Reactive | Subscribe, error, cancel/timeout | Does Publisher pass through transaction scope? |
| Ambiguous commit | Simulate lost commit response in isolated env | Can `transferId` be looked up and reconciled? |

**Never use an accidental pass to certify API support.** When an attribute is unsupported or ignored, document it as an **architectural constraint** so developers do not misread annotations.

## 27. Most Important Integration Test: Abort After the First Mutation

Suppose fixture:

```text
account::tenant-a::A101 = 150
account::tenant-a::A102 = 50
```

In a dedicated Spring-managed service for tests, add:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void subtractThenThrow(
        String tenantId, String sourceKey, long amount) {

    Account source = repository.findById(sourceKey)
            .orElseThrow();

    if (!tenantId.equals(source.getTenantId())
            || amount <= 0
            || source.getRewardPoints() < amount) {
        throw new IllegalArgumentException("Invalid request");
    }

    source.setRewardPoints(
            source.getRewardPoints() - amount);

    repository.save(source);

    throw new IllegalStateException("FORCED_ABORT_TEST_ONLY");
}
```

Invoke this method **through the Spring-injected bean**, never via `this.subtractThenThrow(...)`.

Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
class CouchbaseTransactionIntegrationTest {

    @Autowired
    TestTransferService transferService;

    @Autowired
    AccountRepository repository;

    @Test
    void abortDoesNotPublishOnlySourceMutation() {
        assertThrows(
                IllegalStateException.class,
                () -> transferService.subtractThenThrow(
                        "tenant-a",
                        "account::tenant-a::A101", 40));

        Account source = repository.findById(
                "account::tenant-a::A101").orElseThrow();
        Account target = repository.findById(
                "account::tenant-a::A102").orElseThrow();

        assertEquals(150L, source.getRewardPoints());
        assertEquals(50L, target.getRewardPoints());
    }
}
```

The example assumes `TestTransferService` containing the method above and an isolated fixture. If an SDK/manager version wraps exceptions in another type, adjust the exception assertion to match actual contracts; **the primary focus remains the final stored state**.

If the test fails because source stayed at 110, check:

- Was the right manager selected?
- Did the call pass through the proxy?
- Did `repository.save` join the transaction context?
- Did the callback swallow the exception?
- Are client factory/bucket/scope/collection correct?
- Did an out-of-context SDK operation write directly?

**This verifies atomicity**, not isolation level; isolation requires dedicated concurrency tests.

## 28. Testing Isolation with Two Transactions: Design Before Measuring

### 28.1. Same-Key Test

In a test environment:

1. T1 starts and reads A101.
2. T2 starts and reads A101.
3. T1 stages updating A101.
4. T2 stages updating A101.
5. Observe commits, conflicts, aborts, or retries per SDK.

Architectural expectation: **never silently lose an update** when two transactions contend on the same account. Record callback attempt counts so retries are not mistaken for an interleaving within a single attempt.

### 28.2. Read-Committed / No Dirty Read Test

1. T1 stages updating A101 without **committing yet**.
2. T2 reads A101 via a **supported transaction-aware API path**.
3. Observe whether T2 sees T1's uncommitted value.
4. Abort T1 and inspect final values.
5. Record if T2 waits, retries, or conflicts; do not force a brittle timing schedule.

Interpret results by **API/version**; do not treat a T2 timeout as proof of a dirty read.

### 28.3. Non-Repeatable Read Test

1. Inside one T1 attempt, read A101.
2. T2 updates and commits A101.
3. Inside **the same T1 attempt**, try reading A101 again.
4. Record value/exception/retry and distinguish fresh attempts if the SDK retries.
5. Repeat separately with SDK KV and transactional SQL++ if both are supported.

Do not declare "read committed always yields non-repeatable reads" from a single run; specific conflict behavior may apply in the implementation.

### 28.4. Write Skew Quota Test

1. Quota 100, currently 99 ACTIVE reservations.
2. Run two transactions reading count simultaneously and inserting two distinct keys.
3. Observe outcomes with the active query API.
4. Add a `quota::tenant-a` guard read/replaced inside each transaction.
5. Repeat and prove `occupied <= 100` after commit, with reservation count matching policy.
6. With TTL, also test cancellation/expiry and reconciliation.

The key lesson is **changing the invariant model**, not just tweaking `@Transactional(isolation=...)`.

## 29. Testing Spring Annotation Attributes: Avoiding False Positives

A poorly designed test can appear to "pass" while proving nothing:

```java
@Test
void annotationExists() {
    assertNotNull(
        SpringTransferService.class
            .getMethod("transfer", String.class,
                String.class, String.class, long.class)
            .getAnnotation(Transactional.class));
}
```

This test only proves the annotation exists in bytecode. It **does not prove** the right manager is selected or that Couchbase supports `isolation`/`propagation`/`timeout`.

### 29.1. Testing Manager Selection

Log/trace the manager bean name in an integration environment, inspect bean types via `ApplicationContext`, and run a forced-abort test. Never treat bean existence as proof of atomicity.

### 29.2. Testing Timeout

Set annotation `timeout`, run a reproducible slow workload, and compare against SDK transaction expiration. If behavior does not change, record the attribute as **unproven** or **unsupported** per docs rather than assuming the setting took effect.

### 29.3. Testing Rollback Attributes

Throw checked and unchecked exceptions after staging a mutation. Inspect final data once the outcome settles. **Never** use `noRollbackFor` to intentionally commit half a business invariant in production.

### 29.4. Testing Propagation

Create two separate service beans to avoid self-invocation; test manager contracts when outer and inner use `REQUIRED`, `REQUIRES_NEW`, or `NESTED`. If docs do not support a value, do not try to simulate it with proxy tricks.

## 30. Operational Signals to Monitor

A transactional system needs metrics at both application and Couchbase layers:

- **Committed business operations:** count of `transferId`s confirmed successful.
- **Rejected operations:** wrong tenant, insufficient points, invalid account status.
- **Transaction attempts:** total attempt count; not identical to commit count.
- **Conflicts/aborts:** contention rates on hot keys or invalid transaction states.
- **Retries:** separate SDK retries, app retries, and client retries.
- **Ambiguous commits / `UNKNOWN`:** cases requiring lookup and reconciliation.
- **Latency:** from transaction execution start to confirmed outcome; p50/p95/p99.
- **Read/write set:** counts of documents and collections touched.
- **SQL++ latency/index plans:** whether queries use appropriate indexes or scan too broadly.
- **Metadata/cleanup:** ATRs, permissions, cleanup errors, transaction timeouts.
- **TTL/reconciliation:** expired documents and drift between reservations and quota guards.

Never log sensitive data or full document bodies. **Attempt success** or logs inside callbacks must never be counted as **business commits** before the transaction outcome is confirmed.

## 31. Diagnostic Table When Isolation/Annotation Expectations Fail

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `isolation = SERIALIZABLE` yet quota still exceeded | Engine/manager lacks that isolation or invariant lacks conflict guard | Check docs and concurrency test |
| `@Transactional` present yet two `save`s commit partially | Wrong proxy, manager, or operation participation | Forced-abort test, bean wiring |
| `rollbackFor` behaves unlike JPA | Callback manager follows different contract | Check version docs and outcomes |
| `noRollbackFor` fails to commit as expected | SDK exception aborts attempt; custom rule ignored | Do not rely on unsupported rules |
| `REQUIRES_NEW` does not split transaction | Propagation unsupported or internal call | Cross-check docs/proxy and test |
| `NESTED` has no savepoint | Couchbase does not provide matching nested semantics | Redesign workflow |
| `timeout = 3` yet transaction runs longer | Annotation timeout not mapped to SDK expiration | Measure and configure real SDK |
| `readOnly=true` still allows writes | `readOnly` is not RBAC and may be just a hint | Test operations and RBAC permissions |
| AOP proxy exists yet Couchbase does not roll back | Different proxy advice or wrong manager/operation | Test on real data |
| `@Version` conflict | Stale CAS | Re-read, recompute |
| Derived query returns different results than KV | Different scan consistency/index or context | Separate KV and SQL++ tests |
| `REQUEST_PLUS` yet two requests exceed quota | Index freshness does not lock predicates | Quota guard and concurrency test |
| Query inside transaction fails | Missing transactional SQL++ support/index/RBAC | Check API and Query/Index Service |
| Out-of-context SDK `upsert` committed | Command is not transaction-aware | Use `ctx`/supported integration |
| Reactive timeout yet data changed | Cancellation/ack lost during commit | `transferId` and reconciliation |
| Client retry transfers twice | Missing idempotency | Insert-only record inside transaction |
| Quota fails to drop after TTL | Expiry does not update guard | Expiration workflow/reconciliation |
| Two tenants accidentally impact each other | Wrong keyspace/tenant validation | Check namespaces and permissions |

## 32. Pre-Production Verification Checklist

### 32.1. Infrastructure

- [ ] Lock Couchbase Server/patch, SDK, Spring Data, Spring Boot, and Java versions.
- [ ] Confirm distributed transactions, scopes/collections, and transactional SQL++ as needed.
- [ ] Data Service active; Query/Index Services/indexes ready where required.
- [ ] Bucket/scope/collection and RBAC permissions valid; metadata/ATR properly placed.
- [ ] Timeouts/expiration, durability, replicas/topology, and cleanup tested.
- [ ] Monitoring in place for commits, aborts, conflicts, retries, and `UNKNOWN`.

### 32.2. Spring Integration

- [ ] `@EnableTransactionManagement`/auto-configuration properly configured.
- [ ] Couchbase transaction manager truly exists and is selected properly.
- [ ] Use-case method invoked through Spring proxy.
- [ ] Repository/Template operations needing atomicity join the right context.
- [ ] Every `@Transactional` attribute intended for use has **verified support evidence**.
- [ ] Do not assume serializable isolation, nested savepoints, or timeout mapping solely from annotation syntax.

### 32.3. Business Logic

- [ ] Invariant written down explicitly, including participating documents/collections.
- [ ] State-dependent validations run inside the transaction.
- [ ] All critical mutations commit together; no out-of-context SDK calls.
- [ ] Predicate invariants have designed guards/conflict points.
- [ ] `transferId`/idempotency and ambiguous commit reconciliation exist.
- [ ] External side effects outside Couchbase use outbox/sagas if needed.
- [ ] Tests exist for commits, forced aborts, conflicts, timeouts, TTL, and concurrency.

## 33. Guided Hands-On Exercises

Practice on a test Couchbase instance with `appdata.loyalty.accounts`. Each exercise must use its own fixture, reset after tests, and never touch production.

**Exercise 1 — Define ACID.** Rewrite the 40-point transfer invariant and explain how atomicity differs from isolation.

**Exercise 2 — Annotation Matrix.** List every `@Transactional` attribute from Section 11; mark "supported / unsupported / unverified" based on your exact SDK and Spring Data versions.

**Exercise 3 — Manager.** Inspect the `couchbaseTransactionManager` bean and separate the JPA manager if the application also uses PostgreSQL.

**Exercise 4 — Proxy.** Compare calling `transfer` via a Spring bean against `this.transfer` in the same class. Write a forced-abort test rather than asserting proxy existence alone.

**Exercise 5 — SDK Baseline.** Use `ctx.get`/`ctx.replace` to transfer points and verify 110/90.

**Exercise 6 — Rollback.** After the first `ctx.replace`, throw an exception. Verify A101/A102 remain 150/50.

**Exercise 7 — Concurrent Writes.** Run two transfers from the same source, recording conflicts/retries/aborts and ensuring source never goes negative.

**Exercise 8 — Dirty Read.** Stage a change in uncommitted T1, and have T2 read via a transaction-aware API. Record result types and exceptions without forcing a brittle timing schedule.

**Exercise 9 — Non-Repeatable Read.** T1 reads an account, T2 commits a change, and T1 tries reading again **in the same attempt** if possible. Distinguish retry attempts from non-repeatable reads.

**Exercise 10 — Write Skew.** Two transactions both observe quota 99 and insert two reservations with distinct keys. Add a guard document and verify the invariant.

**Exercise 11 — Isolation Annotation.** Set `Isolation.SERIALIZABLE` in a test environment; verify whether the manager accepts, ignores, or rejects it. Never carry unverified assumptions to production.

**Exercise 12 — Propagation.** Separate outer and inner service beans, testing `REQUIRED`/`REQUIRES_NEW`/`NESTED` per supported docs. Record behavior and limitations.

**Exercise 13 — Timeout.** Compare `@Transactional(timeout=...)` against SDK expiration and query timeouts; record durations and outcome types.

**Exercise 14 — Read-Only and Rollback Rules.** Test `readOnly=true` with a test-only mutation; test checked/unchecked exceptions with `rollbackFor`/`noRollbackFor`.

**Exercise 15 — SQL++.** Create a tenant/status index, comparing KV reads, normal queries, transaction-aware queries, and `REQUEST_PLUS` scan consistency.

**Exercise 16 — Reactive.** Wrap a pipeline with `CouchbaseTransactionalOperator`, test `Mono.error` after the first mutation, and verify data via `StepVerifier` plus readback.

**Exercise 17 — Idempotency.** Add an insert-only transfer record, simulate a lost commit response, and resend the same `transferId`. Do not transfer points twice.

**Exercise 18 — TTL/Reconciliation.** Reservation expires while quota guard still counts it: design a counter-decrement/reconciliation plan.

**Exercise 19 — Monitoring.** Design a dashboard separating committed business operations, attempts, conflicts, aborts, retries, and unknown outcomes.

**Exercise 20 — Write Architectural Conclusion.** Summarize actual isolation and supported `@Transactional` attributes backed by **documentation + integration test evidence** for your chosen version stack.

## 34. Self-Check Questions

1. Why are points transfer atomicity and isolation between two concurrent transactions distinct requirements?
2. Does read committed mean every read inside a transaction always sees one fixed snapshot?
3. How does a dirty read differ from a non-repeatable read?
4. How do phantom reads typically arise in predicate-based problems?
5. Why can two transactions writing two different reservation keys still violate a quota?
6. How does a quota guard document create a shared contention point?
7. What does `@Version Long`/CAS help with, and what does it fail to help with in multi-document transactions?
8. Is `Isolation.SERIALIZABLE` in the annotation enough for Couchbase to provide serializable isolation?
9. Why must Spring `propagation` values be checked against the callback manager?
10. Does `Propagation.NESTED` implicitly create a Couchbase savepoint?
11. When is `transactionManager = "couchbaseTransactionManager"` especially critical?
12. Does `@Transactional(timeout=3)` always mean a 3-second SDK transaction expiration?
13. Is `readOnly=true` a security mechanism that blocks mutations?
14. Why shouldn't `rollbackFor`/`noRollbackFor` be carried over mechanically from JPA?
15. What is dangerous about catching an exception after a mutation and returning normally?
16. Does `label` automatically change the server's transaction isolation level?
17. Why do Spring proxies/self-invocation still matter even when the manager supports transactions?
18. How do `ctx.get`/`ctx.replace` differ from `collection.get`/`upsert` inside a lambda?
19. How does `REQUEST_PLUS` differ from isolation?
20. Why do derived SQL++ queries require separate transaction participation verification?
21. Does reactive `Mono.when` automatically create an atomic commit?
22. Does client-side cancellation guarantee data was not committed?
23. Why does an ambiguous commit require `transferId`/idempotency before retrying?
24. Does reservation TTL automatically update the quota guard?
25. What does a test checking only that an annotation is present actually prove?
26. Why must retry/attempt counts be recorded when measuring non-repeatable reads?
27. What signs indicate a transaction is too long or a hot key is causing contention?
28. When should you use sagas/outbox instead of forcing one transaction across Couchbase and PostgreSQL?
29. Why must rollback tests and isolation tests be **two separate test suites**?
30. What evidence is required before architecture docs claim "`SERIALIZABLE` support"?

## 35. Key Takeaways

**`@Transactional` expresses an intent at the Spring layer; the Couchbase transaction manager and SDK determine what is actually guaranteed.** Never assume `Isolation.SERIALIZABLE`, `Propagation.REQUIRES_NEW`, `Propagation.NESTED`, `timeout`, `readOnly`, or rollback attributes take effect simply because the annotation compiles. Cross-check **versions, manager class/bean, operation support, and transaction context**, then test.

In Couchbase, **read-committed isolation** does not automatically solve every predicate invariant. Distinguish dirty reads, non-repeatable reads, phantoms/write skew, and how conflict detection behaves. For quotas, a **guard document** can provide a shared conflict point; for transfers, both balances and the transfer record belong in the same transaction.

Finally, **atomicity, isolation, durability, CAS, SQL++ scan consistency, and TTL cannot substitute for one another**. Verify with **integration tests on real data**: commits, forced aborts, concurrency, read behavior, retries, ambiguous commits, and idempotency. Anything unverified must be explicitly documented as **unassured**, never turned into a production support claim.
