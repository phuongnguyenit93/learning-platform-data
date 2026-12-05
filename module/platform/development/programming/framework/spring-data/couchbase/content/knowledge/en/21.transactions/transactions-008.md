# Synchronous Transactions and Reactive Transactions

In the **SPRING_DATA_COUCHBASE** module, building the data access layer does not stop at `CouchbaseRepository`, `CouchbaseTemplate`, or SQL++ queries. When a business invariant spans **multiple documents**, the application must coordinate changes using transactions. Two common execution models are **synchronous (imperative/synchronous)** and **reactive**.

In the synchronous model, code typically calls read, check, and write steps sequentially, advancing only when the current call returns a result or throws an error. In the reactive model, a service builds a `Mono` or `Flux`: operations are orchestrated through a **Publisher**, generally starting only upon **subscription**, with outcomes arriving via `onNext`, `onComplete`, or `onError` signals.

Both models can protect the exact same invariant when constructed with the right Couchbase **transaction context**. However, **switching from synchronous to reactive does not automatically create atomicity**, and **wrapping two save calls in `Mono.when(...)` is not equivalent to a transaction**. Additionally, reactive code introduces distinct concerns: context propagation, detached subscriptions, cancellation, timeouts, resubscription, and retries.

This lesson in the **Transactions** chapter uses the same two-document points transfer example to compare transactions via the Couchbase Java SDK, Spring Data `@Transactional`, and `CouchbaseTransactionalOperator`; connecting CAS/`@Version`, bucket/scope/collection, SQL++ indexes, TTL, idempotency, and operational testing.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **synchronous/imperative code** from **reactive Publishers** in terms of execution timing, return values, and error propagation.
2. Describe the transaction lifecycle: context creation, reads, checks, staging mutations, commit/abort, and caller response.
3. Write a synchronous transaction via `cluster.transactions().run(ctx -> ...)` with `ctx.get`/`ctx.replace`.
4. Explain the conditions for a Spring Data Couchbase service using `@Transactional` to truly execute a transaction.
5. Express a reactive transaction using `CouchbaseTransactionalOperator.execute(...)` with `ReactiveCouchbaseTemplate`.
6. Understand why Publishers must be chained within a single scope, avoiding arbitrary `subscribe()` calls or mixing blocking APIs onto an event loop.
7. Distinguish `onError`, cancellation, client timeouts, and **ambiguous commits**; avoid prematurely declaring rollback.
8. Design safe retries across SDK attempts, Reactor resubscribes, and HTTP/message request retries.
9. Understand the roles of `@Version`/CAS, SQL++ queries/indexes, TTL, and transaction metadata in both models.
10. Choose the model suited to Spring MVC, WebFlux, traffic volume, integration needs, and operational complexity.
11. Write integration tests for **successful commits, aborts after the first mutation, concurrent conflicts, timeouts, and idempotency**.

## 2. The Business Invariant Stays the Same Even When the API Changes

Suppose a loyalty system stores two accounts at:

```text
Bucket: appdata
Scope: loyalty
Collection: accounts

Document key                         rewardPoints  status
account::tenant-a::A101             150           OPEN
account::tenant-a::A102              50           OPEN
```

A user wants to **transfer 40 points** from A101 to A102. Business invariant:

\[
P_A \ge 0,\qquad P_A+P_B=200
\]

If the transfer command is confirmed successful, the outcome must be:

```text
A101 = 110
A102 =  90
Total = 200
```

Conditions to check at the appropriate state:

- Transfer amount is greater than 0 and source/target are two distinct keys.
- Both accounts exist, are `OPEN`, and belong to the authenticated/authorized tenant.
- Source has sufficient points; addition to target does not overflow.
- Changes to both balances must belong to **the same commit unit**.
- If the client resends after a timeout, the same command must not be applied twice.

These are **business** rules; they do not depend on whether code returns `void`, `Mono<Receipt>`, or `Flux<...>`.

### 2.1. What Goes Wrong When Executed Independently?

```java
accounts.replace(sourceKey, newSourceBody); // Succeeds.
accounts.replace(targetKey, newTargetBody); // Times out or hits CAS conflict.
```

Two independent KV calls can leave the state 110 + 50 = 160. Putting them in one Java method, a `for` loop, a `saveAll`, or a reactive pipeline **does not automatically protect atomicity**.

### 2.2. "Multiple Documents" Does Not Always Mean You Need a Transaction

If 1,000 documents receive independent label updates and partial success is acceptable, batching + checkpoints + idempotency may fit. However, when **a result published as completed is only valid if multiple mutations commit together**, a transaction or an alternative invariant-preserving data model is required.

## 3. Comparing Synchronous and Reactive at the Execution Level

| Aspect | Synchronous / Imperative | Reactive |
| --- | --- | --- |
| Return value | `Account`, `void`, `Result`, or exception | `Mono<Account>`, `Mono<Void>`, `Flux<Account>` |
| When I/O typically starts | When the synchronous operation is invoked | When subscription triggers a typical cold pipeline |
| Operation ordering | Sequential statements following the call flow | Must declare order using `flatMap`, `then`, `concatMap`, etc. |
| Waiting for results | Calling thread may block during I/O | No need to block threads waiting for I/O if pipeline is non-blocking |
| Error propagation | `throw`/`catch` | `onError` and signal-handling operators |
| Transaction scope | Synchronous callback or service interceptor | Context/callback/operator bound to Publisher and subscription |
| Retries | SDK callback or service retry loop | SDK attempt + Reactor `retryWhen`/resubscribe + client retry |
| Cancellation | Typically interrupt/deadline per API | `cancel()` from subscriber, timeout, disconnect |
| Parallelism | Separate threads/tasks, must guard context | Easy to express concurrency, yet transactions do not implicitly allow parallel mutations |
| Typical risks | Blocking many request threads, long transactions | Detached subscriptions, lost context, early cancellation, repeated side effects |
| Atomicity | Depends on transaction API/context | **Still depends on transaction API/context** |

**Synchronous and reactive are work-coordination models, not two consistency levels.** A well-written reactive transaction is not "stronger" than an equivalent synchronous transaction; the primary benefits concern I/O orchestration and resource utilization.

## 4. Lifecycle of the Same Transaction

```mermaid
flowchart TD
    A["Points transfer request"] --> B["Create transaction context"]
    B --> C["Read A101 and A102 inside context"]
    C --> D{"Business conditions valid?"}
    D -->|"No"| E["Abort / reject"]
    D -->|"Yes"| F["Stage A101 deduction and A102 addition"]
    F --> G{"Commit confirmed?"}
    G -->|"Yes"| H["COMMITTED"]
    G -->|"No, confirmed abort"| I["ABORTED / REJECTED"]
    G -->|"Confirmation lost"| J["UNKNOWN: must reconcile"]
```

In the **synchronous** model, the caller typically waits for `run(...)` to return or throw an exception. In the **reactive** model, the caller awaits **the terminal signal of the publisher coordinated by the transaction operator**.

Both models share three critical states at the business layer:

| Application State | Meaning | Should Auto-Retry Immediately? |
| --- | --- | --- |
| `COMMITTED` | Commit confirmed | No; return receipt |
| `REJECTED/ABORTED` | Invalid condition or failed transaction with clear outcome | Retry only eligible errors, re-check data |
| `UNKNOWN` | Unknown whether commit occurred | **Do not retry blindly**; reconcile by business key |

The state names above represent an **application-level model**, not a mandatory enum across every SDK version.

## 5. Common Infrastructure Conditions for Both Models

An application may succeed at KV reads yet still fail to run transactions. Before choosing synchronous or reactive, verify:

1. **Couchbase Server + Java SDK + Spring Data Couchbase + Spring Boot + JDK** form a version set compatible with the transaction capabilities used.
2. Collections actually exist and the application opens the right bucket/scope/collection.
3. **Data Service** is active; if using SQL++, Query Service, Index Service, and appropriate indexes are required.
4. The Couchbase user has read/write permissions on business documents **and transaction metadata/ATRs** in the configured collection.
5. Timeouts, durability, replicas/topology, and cleanup are chosen intentionally.
6. If using Spring integration, the manager/operator and template/repository share the same transaction-aware infrastructure.
7. Actual operations, especially SQL++ or bulk, belong to **the API subset supported in transactions for your version**.
8. Integration tests verify **a failure after the first mutation leaves no partial commit**.

### 5.1. Version Milestones Are Not a Guesswork Pass for Features

Java SDK 3.x offers transaction APIs with different execution styles. However, exact class/option signatures, transactional SQL++ support, and Spring Data integration vary across specific versions. An example using SDK `run(...)` does not mean every cluster with SDK 3.x supports every scope, collection, query statement, and retry behavior.

When using code snippets from this lesson, **cross-check the API reference for your exact deployed dependency** and verify on a test Couchbase instance. Never mix Java SDK 2.x with 3.x code, or an operator from a different Spring Data version.

### 5.2. Transaction Metadata and ATRs

Couchbase distributed transactions use metadata such as the **Active Transaction Record (ATR)** to track transaction phases and support cleanup. This impacts both synchronous and reactive modes:

- Permissions are required on both the metadata keyspace and business keyspaces.
- Never manually delete metadata for a "quick rollback."
- Understand timeout/cleanup when a process or client disconnects.
- Clock sync, storage performance, and topology affect operations.

`@Transactional`, `operator.execute`, and `ctx` do not auto-create RBAC permissions or secondary indexes.

## 6. Spring Data Entity and `@Version`

Example entity accessed via Spring Data Repository/Template:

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

    public Account() {}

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

In Spring Data Couchbase lines whose transaction integration requires `@Version Long`, this field maps the document's **CAS metadata**:

- `@Id` is the document key, not `accountCode`.
- `@Scope`/`@Collection` select the keyspace; they do not create namespaces on the server.
- `@Version` supports optimistic locking per document on appropriate write paths.
- CAS is an **opaque token**, not an application-incremented `version + 1` value.
- An update with a matching CAS still does not make a mutation on another document automatically roll back if written independently.
- SDK `JsonObject` does not automatically apply Spring Data entity converters or `@Version` annotations.

The distinction between **single-document CAS** and **multi-document atomicity** holds in both execution models.

## 7. Synchronous Repository vs. Reactive Repository

Synchronous interface:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

Reactive interface:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveAccountRepository
        extends ReactiveCouchbaseRepository<Account, String> {
}
```

Look at the signatures:

```java
// Synchronous:
Account a = repository.findById(key).orElseThrow();

// Reactive:
Mono<Account> aMono = reactiveRepository.findById(key);
```

`Account a` is an entity already fetched after a synchronous call; `aMono` is a work description/data emitter. **Do not try to extract an account from `Mono` by calling getters directly**; transform it inside the pipeline via `map`/`flatMap`.

### 7.1. KV and SQL++ Paths Remain Distinct

`findById` is a lookup by document key. Derived queries such as `findByTenantIdAndStatus` typically use SQL++ and secondary indexes. Whether on a synchronous or reactive interface, **the return mode does not determine Query Service usage or atomicity**.

A query invoked outside a transaction context does not become transactional merely because it sits in a service named `Reactive...`.

## 8. Direct Synchronous Transactions via the Couchbase Java SDK

The clearest way to see a synchronous transaction boundary is using `cluster.transactions().run(ctx -> ...)`.

Points transfer example:

```java
package com.example.loyalty;

import java.util.Objects;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class SynchronousTransferAdapter {

    private final Cluster cluster;
    private final Collection accounts;

    public SynchronousTransferAdapter(
            Cluster cluster, Collection accounts) {
        this.cluster = cluster;
        this.accounts = accounts;
    }

    public void transfer(
            String authorizedTenant,
            String sourceKey,
            String targetKey,
            long amount) {

        if (authorizedTenant == null
                || authorizedTenant.isBlank()
                || sourceKey == null || targetKey == null
                || Objects.equals(sourceKey, targetKey)
                || amount <= 0) {
            throw new IllegalArgumentException(
                    "Invalid request");
        }

        cluster.transactions().run(ctx -> {
            TransactionGetResult source =
                    ctx.get(accounts, sourceKey);
            TransactionGetResult target =
                    ctx.get(accounts, targetKey);

            JsonObject sourceJson = source.contentAsObject();
            JsonObject targetJson = target.contentAsObject();

            if (!authorizedTenant.equals(
                    sourceJson.getString("tenantId"))
                    || !authorizedTenant.equals(
                    targetJson.getString("tenantId"))) {
                throw new IllegalStateException(
                        "Wrong authorized tenant");
            }
            if (!"OPEN".equals(sourceJson.getString("status"))
                    || !"OPEN".equals(targetJson.getString("status"))) {
                throw new IllegalStateException(
                        "Account is not ready");
            }

            Long sourcePoints =
                    sourceJson.getLong("rewardPoints");
            Long targetPoints =
                    targetJson.getLong("rewardPoints");

            if (sourcePoints == null || targetPoints == null
                    || sourcePoints < amount
                    || sourcePoints < 0 || targetPoints < 0) {
                throw new IllegalStateException(
                        "Invalid points balance");
            }

            long newSource = sourcePoints - amount;
            long newTarget =
                    Math.addExact(targetPoints, amount);

            ctx.replace(source,
                    sourceJson.put("rewardPoints", newSource));
            ctx.replace(target,
                    targetJson.put("rewardPoints", newTarget));
        });
    }
}
```

**Conditions for this example:**

- `accounts` must be the exact SDK `Collection` for `appdata.loyalty.accounts`, managed by the application with required permissions.
- `authorizedTenant` comes from a **trusted authentication/authorization context**, never trusting a client-supplied tenant.
- Both `ctx.get` and `ctx.replace` calls execute in **the same transaction attempt**.
- Business decisions are checked inside the callback so they can be re-evaluated on a fresh attempt after a conflict.
- The SDK coordinates commit/abort; **never send emails or call external APIs** from the callback.
- The example omits `transferId`/idempotency records; production must add them if requests can be resent.
- Java SDK 3.x is assumed; verify exact options, classes, and exceptions for your version.

### 8.1. The Lambda Can Be Re-Executed

`run(...)` may retry the callback in SDK-supported situations. Values read from Couchbase must be re-fetched on the new attempt. Do not read an `Account` **before the callback** assuming it stays valid; likewise, do not increment a counter outside the transaction assuming the count equals committed transactions.

### 8.2. `run(...)` Result and Commit

With the synchronous API, the caller proceeds only when `run(...)` completes normally or throws an exception. However, **an exception does not always prove rollback occurred**: a timeout/lost connection during the commit phase can leave an **ambiguous outcome**.

Therefore, a production transfer method should return/query status by `transferId` rather than offering only "`void` or exception" when duplicate prevention is required.

## 9. Why Not Use Regular SDK KV Calls Inside the Lambda?

Compare side by side:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult from = ctx.get(accounts, sourceKey);
    JsonObject body = from.contentAsObject();

    ctx.replace(from,
            body.put("rewardPoints", 110L));

    // DO NOT use this operation for the target document
    // if both must commit together:
    accounts.upsert(targetKey,
            JsonObject.create().put("rewardPoints", 90L));
});
```

`ctx.replace` is a transaction-aware operation; `accounts.upsert` is an independent SDK KV mutation that **does not automatically join the transaction simply by sitting in the same lambda**. If the callback aborts, the upsert may still succeed and leave skewed data.

Use context APIs explicitly:

| Inside Transaction | Outside Normal Transaction |
| --- | --- |
| `ctx.get(collection, key)` | `collection.get(key)` |
| `ctx.insert(collection, key, body)` | `collection.insert(key, body)` |
| `ctx.replace(result, body)` | `collection.replace(key, body)` |
| `ctx.remove(result)` | `collection.remove(key)` |
| `ctx.query(...)` when supported by SDK/Server | `cluster.query(...)` |

Similarly, never assume any `repository.save` or `template.replaceById` call inside an SDK callback automatically joins the transaction. That depends on **Spring Data integration, operation path, and version**; if mixing them, write an integration test.

## 10. Synchronous Transactions via Spring `@Transactional`

In an application primarily using Spring Data Couchbase, the boundary can be declared on a service:

```java
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RepositoryTransferService {

    private final AccountRepository accounts;

    public RepositoryTransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenant, String fromKey,
            String toKey, long amount) {

        if (amount <= 0 || Objects.equals(fromKey, toKey)) {
            throw new IllegalArgumentException(
                    "Invalid transfer request");
        }

        Account from = accounts.findById(fromKey).orElseThrow();
        Account to = accounts.findById(toKey).orElseThrow();

        if (!authorizedTenant.equals(from.getTenantId())
                || !authorizedTenant.equals(to.getTenantId())) {
            throw new IllegalStateException("Wrong tenant");
        }
        if (!"OPEN".equals(from.getStatus())
                || !"OPEN".equals(to.getStatus())
                || from.getRewardPoints() < amount) {
            throw new IllegalStateException(
                    "Invalid account or points balance");
        }

        long targetNew = Math.addExact(
                to.getRewardPoints(), amount);
        from.setRewardPoints(
                from.getRewardPoints() - amount);
        to.setRewardPoints(targetNew);

        accounts.save(from);
        accounts.save(to);
    }
}
```

This example **only carries transaction guarantees** if:

1. Your Spring Data Couchbase version supports `findById`/`save` in the active transaction integration.
2. Bean `couchbaseTransactionManager` is actually configured and selected.
3. Callers invoke the method through the **Spring proxy**, not via `this.transfer(...)` inside the same target.
4. The repository and transaction infrastructure share the same client/context.
5. Operations needing atomicity stay in the transaction; no independent SDK/JPA calls slip in.
6. A real abort test proves no partial commit occurs.

In modern Spring Data Couchbase API lines, the manager class name may be **`CouchbaseCallbackTransactionManager`**, while `couchbaseTransactionManager` is the **bean name**. Do not assume a `CouchbaseTransactionManager` class exists for import.

### 10.1. Why Does the Service Boundary Matter?

The transaction must enclose **the entire use case** (read, check, write), not just one repository method. If each `save` were a separate commit unit, a failure in `save(to)` would not roll back `save(from)`.

### 10.2. Spring Proxy Trap

```java
@Service
public class BadService {

    public void handle() {
        this.transfer(); // Bypasses proxy under standard proxy AOP.
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer() {
        // Do not assume the interceptor ran.
    }
}
```

An object manually created via `new BadService()` also lacks Spring AOP transaction advice. If the app has both JPA and Couchbase managers, select the manager explicitly instead of relying on uncertain defaults.

## 11. Reactive Streams Basics: A Publisher Is Not Yet a Completed Mutation

Example:

```java
Mono<Account> source =
        reactiveRepository.findById(sourceKey);

Mono<Account> target =
        reactiveRepository.findById(targetKey);
```

With typical Reactor/Spring Data cold Publishers, the code above **assembles a pipeline**. It does not prove either read has completed.

```mermaid
sequenceDiagram
    participant C as WebFlux / Subscriber
    participant P as Mono/Flux pipeline
    participant T as Transaction operator
    participant DB as Couchbase
    C->>P: subscribe()
    P->>T: Start scope upon subscription
    T->>DB: Read / stage mutations
    DB-->>T: Result / error
    T->>DB: Commit or abort per contract
    T-->>P: Terminal signal
    P-->>C: onComplete / onError
```

Key concepts:

- **Assembly:** the developer constructs an operator chain.
- **Subscription:** the consumer requests Publisher execution.
- **`onNext`:** emits data; **does not implicitly confirm commit**.
- **`onComplete`:** successful completion signal of the Publisher.
- **`onError`:** error signal flowing through the pipeline.
- **`cancel`:** subscriber stops requesting; never infer confirmed rollback from this.
- **Resubscribe:** re-runs a cold source, potentially executing mutations again.

**Reactive code may avoid blocking threads on I/O, yet it must still await the transaction result before reporting success.**

## 12. Creating a Reactive Transaction Scope with `CouchbaseTransactionalOperator`

Spring Data Couchbase provides the **`CouchbaseTransactionalOperator`** API in lines supporting programmatic transaction integration.

Bean injection example:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.stereotype.Service;

@Service
public class ReactiveTransferAdapter {

    private final CouchbaseTransactionalOperator operator;
    private final ReactiveCouchbaseTemplate template;

    public ReactiveTransferAdapter(
            CouchbaseTransactionalOperator operator,
            ReactiveCouchbaseTemplate template) {
        this.operator = operator;
        this.template = template;
    }
}
```

If the application already provides an operator bean, **prefer injecting it**. In versions supporting the factory, the operator can be built from a configured manager like:

```java
CouchbaseTransactionalOperator operator =
        CouchbaseTransactionalOperator.create(
                couchbaseCallbackTransactionManager);
```

Do not spin up a new manager/cluster per request, and do not confuse `CouchbaseTransactionalOperator` with Spring's generic `org.springframework.transaction.reactive.TransactionalOperator` without verifying compatible integration.

### 12.1. `execute` Syntax

Basic pattern:

```java
Flux<Account> result = operator.execute(status ->
        template.findById(Account.class)
                .one(accountKey)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Account does not exist")))
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return template.replaceById(Account.class)
                            .one(account);
                }));
```

This example follows the Spring Data API style where `execute(callback)` returns `Flux<T>`. Exact callback/result types, overload names, and operation participation must be **verified against your version's Javadoc**. More important than syntax: the operator coordinates **the Publisher returned by the callback**, not Publishers subscribed independently elsewhere.

### 12.2. Why Use `single()`?

If the callback produces exactly one result, the service may want to return `Mono<Account>`:

```java
Mono<Account> result = operator.execute(status ->
        template.findById(Account.class)
                .one(accountKey)
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return template.replaceById(Account.class)
                            .one(account);
                }))
        .single();
```

`single()` expects exactly one item **and requires the stream to complete**. Do not arbitrarily switch to `next()` to grab the first item, because `next()` can **cancel upstream early** while other items/work remain and disrupt the intended transaction lifecycle.

## 13. Reactive Example: Transferring Points in One Pipeline

Input and output models:

```java
public record TransferCommand(
        String authorizedTenant,
        String sourceKey,
        String targetKey,
        long amount) {
}

public record TransferReceipt(
        String sourceKey,
        String targetKey,
        long amount,
        long sourceBalance,
        long targetBalance) {
}
```

Service example using Reactive Template:

```java
package com.example.loyalty;

import java.util.Objects;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactivePointsTransferService {

    private final CouchbaseTransactionalOperator operator;
    private final ReactiveCouchbaseTemplate template;

    public ReactivePointsTransferService(
            CouchbaseTransactionalOperator operator,
            ReactiveCouchbaseTemplate template) {
        this.operator = operator;
        this.template = template;
    }

    public Mono<TransferReceipt> transfer(TransferCommand command) {
        if (command.authorizedTenant() == null
                || command.authorizedTenant().isBlank()
                || command.sourceKey() == null
                || command.targetKey() == null
                || Objects.equals(
                        command.sourceKey(), command.targetKey())
                || command.amount() <= 0) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid points transfer request"));
        }

        return operator.execute(status ->
                template.findById(Account.class)
                        .one(command.sourceKey())
                        .switchIfEmpty(Mono.error(
                                new IllegalArgumentException(
                                        "Source does not exist")))
                        .flatMap(source ->
                                template.findById(Account.class)
                                        .one(command.targetKey())
                                        .switchIfEmpty(Mono.error(
                                                new IllegalArgumentException(
                                                        "Target does not exist")))
                                        .flatMap(target ->
                                                applyTransfer(
                                                        command,
                                                        source,
                                                        target))))
                .single();
    }

    private Mono<TransferReceipt> applyTransfer(
            TransferCommand command,
            Account source,
            Account target) {

        if (!command.authorizedTenant().equals(
                source.getTenantId())
                || !command.authorizedTenant().equals(
                        target.getTenantId())) {
            return Mono.error(new IllegalStateException(
                    "Account does not belong to an authorized tenant"));
        }

        if (!"OPEN".equals(source.getStatus())
                || !"OPEN".equals(target.getStatus())) {
            return Mono.error(new IllegalStateException(
                    "Account is not in OPEN status"));
        }

        if (source.getRewardPoints() < command.amount()
                || source.getRewardPoints() < 0
                || target.getRewardPoints() < 0) {
            return Mono.error(new IllegalStateException(
                    "Invalid points balance"));
        }

        final long newSource =
                source.getRewardPoints() - command.amount();
        final long newTarget;
        try {
            newTarget = Math.addExact(
                    target.getRewardPoints(),
                    command.amount());
        } catch (ArithmeticException ex) {
            return Mono.error(new IllegalStateException(
                    "Target account points overflow", ex));
        }

        source.setRewardPoints(newSource);
        target.setRewardPoints(newTarget);

        return template.replaceById(Account.class)
                .one(source)
                .then(Mono.defer(() ->
                        template.replaceById(Account.class)
                                .one(target)))
                .thenReturn(new TransferReceipt(
                        command.sourceKey(),
                        command.targetKey(),
                        command.amount(),
                        newSource,
                        newTarget));
    }
}
```

### 13.1. Conditions for This Example to Protect the Invariant

- `CouchbaseTransactionalOperator` and `ReactiveCouchbaseTemplate` must share the same transaction-aware infrastructure and be properly configured.
- `findById`/`replaceById` have transaction support in your exact version.
- The `Account` entity maps to the right collection and declares `@Version` per the corresponding transaction integration requirements.
- All read–check–write steps preserving the invariant sit inside the `execute` callback.
- No child Publisher is manually subscribed to run outside the scope.
- `authorizedTenant` comes from an authorized authentication context.
- The SDK may retry transaction attempts: callback and calculation logic must be side-effect-safe.
- Forced-abort and real concurrency conflict integration tests have passed.

**The example intentionally omits `transferId`**; it is a pipeline-building exercise, not a production loyalty implementation handling HTTP retries safely.

### 13.2. Why Chain `then` Sequentially?

Updating the two documents is expressed as:

```java
template.replaceById(Account.class)
        .one(source)
        .then(Mono.defer(() ->
                template.replaceById(Account.class)
                        .one(target)));
```

`then` starts the second stage only after the first succeeds. `Mono.defer` postpones constructing the second Publisher until needed. If the first step errors, the second step does not execute in this pipeline.

Sequential chaining also makes errors easier to observe and avoids assuming the transaction SDK allows **parallel** operations within the same attempt.

### 13.3. Do Not Mix in a Blocking Repository

Avoid:

```java
return operator.execute(status -> {
    Account source =
            blockingRepository.findById(sourceKey).orElseThrow();

    // Blocks on the reactive thread, and this synchronous operation
    // is not guaranteed to join the same reactive context.
    return reactiveTemplate.replaceById(Account.class)
            .one(source);
});
```

Blocking operations can stall the event loop, break non-blocking expectations, and enter the wrong transaction context. If you must integrate a blocking-only API, design an explicit boundary, choose an appropriate scheduler for blocking I/O, **and never assume it shares the reactive transaction**.

## 14. Should `@Transactional` Be Used on Reactive Methods?

In Spring Data Couchbase versions where transaction integration supports reactive execution, a service method returning `Mono`/`Flux` can use `@Transactional` per that version's interception rules.

Structural example:

```java
@Service
public class ReactiveAccountService {

    private final ReactiveCouchbaseTemplate template;

    public ReactiveAccountService(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public Mono<Account> suspend(String key) {
        return template.findById(Account.class)
                .one(key)
                .switchIfEmpty(Mono.error(
                        new IllegalArgumentException("Does not exist")))
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return template.replaceById(Account.class)
                            .one(account);
                });
    }
}
```

Use only when **your Spring Data version/manager genuinely supports it** and verify subscribe/abort behavior. `@Transactional` does not automatically turn a blocking `JpaRepository` or SDK `Collection.upsert` into an operation inside the same reactive Couchbase transaction.

### 14.1. Self-Invocation Trap

With standard Spring AOP proxies:

```java
public void handle() {
    this.suspend(key); // Internal call bypasses proxy.
}
```

Similarly, do not instantiate services with `new` expecting transaction advice. The programmatic operator has the advantage that **the scope resides inside the called pipeline**, though it still requires working transaction-aware infrastructure.

### 14.2. Do Not Arbitrarily Nest Transactions

Do not wrap `operator.execute` inside another `@Transactional` assuming RDBMS-style nested transactions or savepoints. Check propagation/nesting support for your version's manager; one use case should usually have **one clear boundary**.

## 15. Reactive SDK Transactions API: Same Principle, Different Signature

The Couchbase Java SDK also has a **Reactive Transactions API** in supporting versions, alongside the synchronous `cluster.transactions().run(...)` entrypoint.

Conceptual model:

```text
Reactive transaction entrypoint
    .run(attemptContext ->
        attemptContext.get(collection, keyA)
            .flatMap(readA ->
                attemptContext.get(collection, keyB)
                    .flatMap(readB ->
                        attemptContext.replace(readA, nextA)
                            .then(attemptContext.replace(readB, nextB)))))
```

**This is pseudocode, not a copy-pasteable Java snippet.** How to obtain the reactive transaction entrypoint, `ReactiveCollection` type, result types, and method signatures must be checked against your actual **Java SDK version**. The goal is recognizing the parallels:

- Synchronous SDK callbacks return results directly or throw exceptions.
- Reactive SDK attempt callbacks return a **Publisher** for the SDK to orchestrate.
- In both cases, use **the API on the transaction attempt context**, never out-of-context KV operations.
- Never manually `subscribe()` child operations or call `block()` to turn a reactive callback into an artificial synchronous one.

If the application already uses Spring Data entity mapping and Reactive Template, `CouchbaseTransactionalOperator` is worth evaluating; if specialized SDK options are needed, you can write a dedicated reactive SDK transaction adapter.

## 16. `Mono.when`, `zip`, and Concurrency Do Not Replace Transactions

Consider:

```java
Mono<Void> workflow = Mono.when(
        reactiveRepository.save(source).then(),
        reactiveRepository.save(target).then());
```

`Mono.when` awaits multiple Publishers, yet **creates no transaction context**. If one mutation commits while the other fails, `Mono.when` provides no all-or-nothing guarantee.

When using `zip` to read two documents:

```java
Mono<Tuple2<Account, Account>> pair = Mono.zip(
        reactiveRepository.findById(sourceKey),
        reactiveRepository.findById(targetKey));
```

`zip` helps combine results, yet:

- It does not create a transactional snapshot.
- It does not add CAS or isolation.
- It introduces concurrent operations; never assume the transaction SDK supports arbitrary parallel access within the same attempt.
- You must verify both lookups sit inside the transactional scope if results drive write decisions.

**Prefer sequential pipelines** in multi-document read–check–write flows so invariants are easier to prove. Optimize with concurrency only when SDK/API docs and tests confirm it is supported and genuinely beneficial.

## 17. Detached `subscribe()` and Early Cancellation

**Wrong** pattern inside the operator:

```java
return operator.execute(status -> {
    template.replaceById(Account.class)
            .one(source)
            .subscribe(); // Detached from the main publisher!

    return template.replaceById(Account.class)
            .one(target);
});
```

The source Publisher subscribes independently, potentially executing outside the transaction context, outside the lifecycle tracked by the operator, or after the main publisher finishes. You cannot promise both mutations commit together.

**Proper** pipeline composition pattern:

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(source)
                .then(Mono.defer(() ->
                        template.replaceById(Account.class)
                                .one(target))));
```

All operations sit inside **the single returned Publisher**. Whether they are truly transactional still depends on API support/context and must be tested.

### 17.1. `next()` Can Cut Off Early

`Flux.next()` takes the first element and can cancel upstream. If a transaction publisher emits multiple values or still has work pending when emitting the first value, cutting off early can disrupt the intended lifecycle.

Prefer APIs returning `Mono` or `single()` when expecting one result and needing to wait for completion. For multi-element operations, understand which terminal signal carries the transaction outcome.

### 17.2. Never Manually Subscribe Inside a Spring WebFlux Service

A service should generally **return `Mono`/`Flux`** to the controller/framework:

```java
public Mono<TransferReceipt> transfer(
        TransferCommand command) {
    return transferAdapter.transfer(command);
}
```

Never call `transferAdapter.transfer(command).subscribe()` and immediately return HTTP 200, as that can report success **before the transaction commits** and drops request-scoped error handling.

## 18. Errors: Synchronous Exceptions and Reactive `onError`

In synchronous code:

```java
try {
    adapter.transfer(tenant, sourceKey, targetKey, 40);
    // Return success only after outcome is confirmed.
} catch (RuntimeException ex) {
    // Classify: business error, conflict, timeout,
    // ambiguous commit...
}
```

In reactive code:

```java
return adapter.transfer(command)
        .doOnError(ex -> log.warn(
                "Transfer pipeline failed", ex));
```

`doOnError` logs while **preserving the error signal** in the pipeline. Conversely, the snippet below can be dangerous:

```java
return operator.execute(status ->
        replaceSource()
                .then(replaceTarget())
                .onErrorResume(ex -> Mono.just(fakeSuccess)));
```

If the target step fails yet the callback converts it into a success item, the operator may receive a completion signal that hides the business failure. Some SDK errors automatically mark the transaction failed, but **never rely on ambiguous handling**.

### 18.1. Classify Errors at the Right Boundary

- **Business condition errors:** insufficient points, locked account, invalid tenant → reject and do not retry infinitely.
- **Retryable conflicts:** let SDK/manager handle per policy or use designed retries.
- **Infrastructure errors:** missing ATR permissions, missing indexes, timeouts, network → fix config or reconcile.
- **Ambiguous commits:** uncertain whether the transaction committed → look up by idempotency key.
- **Cancellation:** client stopped listening; do not infer the datastore did not commit.

Never map every exception type to "`NOT_FOUND`" or "`ROLLED_BACK`" in HTTP responses.

## 19. Timeouts and Cancellation in the Reactive Model

Example:

```java
return transferService.transfer(command)
        .timeout(Duration.ofSeconds(3));
```

Reactor's `timeout` can cancel the upstream subscription when the deadline hits. This **does not prove the transaction did not commit**. The client might have disconnected right as the transaction committed or while the commit acknowledgment was in flight.

Distinguish:

| Timeout | Scope | Risk |
| --- | --- | --- |
| Transaction expiration | Entire SDK transaction lifecycle | Attempt may no longer be valid |
| KV/query timeout | Single operation | Read/write condition unfinished |
| HTTP gateway timeout | Caller waiting for response | Transaction may still be running or committed |
| Reactor `timeout` | Upstream publisher | Cancellation does not mean confirmed rollback |
| Client disconnect | HTTP connection | User may resend the same command |

**You cannot fix ambiguous commits by increasing deadlines indefinitely.** You need a stable `transferId` and a status reconciliation path.

## 20. Retries in Both Models

The Couchbase SDK may retry a **transaction attempt** upon eligible errors. In addition, a synchronous app might re-invoke a method, while a reactive app might use `retryWhen`/resubscribe.

Reactive example:

```java
return transferService.transfer(command)
        .retryWhen(Retry.backoff(
                2, Duration.ofMillis(100)));
```

This **illustrates Reactor syntax, not a recommendation to apply verbatim** to points transfers. If the transaction committed yet the client lost confirmation, resubscribing can **transfer points a second time**.

### 20.1. Three Layers of Retry

| Retry Layer | Who Performs It? | What to Watch |
| --- | --- | --- |
| Transaction attempt retry | SDK/manager | Callback may run multiple times; must be side-effect-safe |
| Application pipeline/method retry | `retryWhen` or service retry loop | Must classify errors and check whether outcome is clear |
| HTTP/message delivery retry | Client, gateway, broker | Must share idempotency key and reconciliation policy |

### 20.2. Callbacks Must Not Mutate State Outside the Transaction

```java
AtomicInteger attempts = new AtomicInteger();

cluster.transactions().run(ctx -> {
    attempts.incrementAndGet(); // May increment multiple times.
    // ctx.get/ctx.replace...
});
```

Never treat `attempts.get()` as the count of committed transactions. Likewise, never issue a new `transferId` inside each attempt, charge payments, or send emails inside a retryable callback.

### 20.3. Retry Only When Safe

For loyalty points workflows:

- Insufficient points error: **do not retry**.
- Transient conflict: **may** retry per contract, re-reading state.
- Missing index/permission error: **fix the system**, do not retry endlessly.
- Ambiguous commit: **reconcile first**, never re-run an uncertain debit/credit blindly.

## 21. Idempotency: The Same Command Applies Only Once

A transaction protects **a single execution**; it does not prevent a client from submitting the same use case twice after a timeout.

Identify the transfer command with a `transferId`, e.g.:

```text
transfer::tenant-a::T9001

Transfer payload:
  sourceKey: account::tenant-a::A101
  targetKey: account::tenant-a::A102
  amount: 40
  authorizedTenant: tenant-a
```

A solid design creates an **insert-only transfer record** alongside the two balance mutations inside **one transaction**.

### 21.1. Synchronous SDK Transaction with a Transfer Record

Snippet placed inside the callback once `newSource` and `newTarget` are computed:

```java
ctx.replace(source,
        sourceJson.put("rewardPoints", newSource));
ctx.replace(target,
        targetJson.put("rewardPoints", newTarget));

ctx.insert(transfers, transferKey,
        JsonObject.create()
                .put("transferId", transferId)
                .put("sourceKey", sourceKey)
                .put("targetKey", targetKey)
                .put("tenantId", authorizedTenant)
                .put("amount", amount)
                .put("status", "APPLIED"));
```

Condition: `transfers` is an SDK `Collection` in the configured keyspace and the API permits multi-collection operations as needed. `transferKey` must remain stable across attempts. Upon duplicate key, inspect the record/payload to distinguish a **same-intent retry** from an **ID collision with different content**.

### 21.2. Reactive Transaction with a Transfer Record

A pipeline can chain:

```text
operator.execute:
    find source
      -> find target
      -> validate
      -> replace source
      -> replace target
      -> insert transfer record (insert-only)
      -> complete
```

All mutations must sit inside the same transaction-aware Publisher. Never build a Publisher to write the record and `subscribe()` separately outside, as it may become an independent mutation.

### 21.3. Why Is `existsById` Followed by Insert Not Enough?

Two requests can simultaneously see `transferId` absent. Uniqueness must be enforced **at insert time**, such as via insert-only inside the transaction, not solely via a precheck.

### 21.4. Reconciling Uncertain Outcomes

If the outcome is `UNKNOWN`, the API can return a "verifying" status with `transferId` for the client to poll. If the record shows applied with a matching payload, return the prior receipt; if still undetermined, follow your designed reconciliation process rather than inferring solely from the prior request's timeout.

## 22. CAS/`@Version` and Concurrent Conflicts

Suppose two transactions transfer points from A101 concurrently:

```text
A101 initially = 100

Request X transfers 70.
Request Y transfers 60.
```

If both just read `100` and write independently, updates can be lost or invalid balances persisted. The transaction API provides conflict/retry/abort mechanics per contract; the callback must re-check balance when an attempt re-runs.

For a single document, Spring Data `@Version`/CAS helps detect stale versions. However:

- `@Version` does not automatically coordinate two documents.
- In SDK `ctx.replace`, the transaction context uses its own conflict control; no JSON field named `version` is required.
- After an SDK transaction, a previously read Spring Data entity can carry **stale** CAS.
- Never retry infinitely using an entity carrying an old version; reload and recompute.
- Final verification after concurrent transfers must read data **after all involved transactions complete**, or use a suitable snapshot/consistency mechanism.

### 22.1. Transactions Do Not Automatically Replace Every Predicate Lock

For count-based invariants, such as a tenant having at most 100 ACTIVE reservations, two requests can both see `COUNT(*) = 99` and insert two documents with distinct keys. Actual isolation/predicate conflict behavior must be analyzed.

A clear solution is a `quota::tenant-a` document **read and updated inside the same transaction** as the reservation insert. Requests contend on the same quota key, creating a shared conflict point.

## 23. SQL++ and Indexes in Synchronous/Reactive Transactions

Repositories can look up by document key:

```java
repository.findById(accountKey);
reactiveRepository.findById(accountKey);
```

When searching by JSON attributes, SQL++ is typically needed:

```sql
SELECT META(a).id AS documentKey,
       a.tenantId,
       a.rewardPoints
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = $status;
```

Illustrative index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts` (
    tenantId,
    status
);
```

### 23.1. Regular SQL++ Differs from Transactional SQL++

- `cluster.query(...)` is a regular SDK query API, **not implicitly part of `ctx`**.
- SDK `ctx.query(...)` is the transactional query path in supporting SDK/Server versions.
- Whether Spring Data derived queries, `@Query`, or Template `findByQuery` join a transaction **depends on integration/operation/version**.
- A reactive query Publisher **does not become transactional** merely by returning `Flux`.
- Query Service/Index Service and indexes remain required for conditional queries.
- `REQUEST_PLUS` is a **scan consistency** level, not a transaction-creating API.

### 23.2. Avoid Using SQL++ for Known Keys Without Reason

If the business logic already knows `account::tenant-a::A101`, a KV lookup is usually simpler and avoids secondary index dependency. Predicate queries fit set lookups; inspect plans with `EXPLAIN` and understand isolation semantics if query results drive writes.

## 24. TTL, Bucket/Scope/Collection, and Multiple Document Types

### 24.1. TTL Is Not Transaction Timeout

Document `TTL` determines when data expires; transaction expiration determines the time limit of a transaction. They solve two distinct problems.

If a reservation has TTL while quota lives in another document, expiration **does not automatically decrement the quota counter**. The invariant must be protected via expiry/reconciliation workflows, not by expecting a transaction or reactive publisher to magically update another document.

### 24.2. Namespace Is Part of the Contract

`account::tenant-a::A101` in `appdata.loyalty.accounts` is a different document from the same key in `appdata.loyalty.archive`.

With Spring Data:

```java
@Document
@Scope("loyalty")
@Collection("accounts")
public class Account {
    // ...
}
```

With the SDK, open the exact target:

```java
Collection accounts = cluster.bucket("appdata")
        .scope("loyalty")
        .collection("accounts");
```

The SDK does not automatically read Spring Data annotations on entities when working only with `JsonObject`. Using `defaultCollection()` by mistake can lead to "transaction succeeded yet failed to update the right account."

### 24.3. Transactions Across Collections

A transfer command may need to update two accounts in `accounts` and insert a transfer record in `transfers`. Verify SDK/server support for the intended operation scope, permissions on both collections, and metadata/ATR storage location. Never assume collections sharing a key or bucket automatically participate in transactions.

## 25. External Side Effects Outside the Transaction

Synchronous callback:

```java
cluster.transactions().run(ctx -> {
    // Mutations via ctx.
    emailService.sendReceipt(); // DO NOT DO THIS.
});
```

Reactive callback:

```java
return operator.execute(status ->
        updateAccounts()
                .doOnSuccess(result ->
                        emailService.sendReceipt(result)));
```

Both are dangerous:

- The callback/Publisher may re-run on conflict/retry.
- Emails do not roll back if the transaction aborts.
- Emails can be sent before final commit.
- The callback may run multiple times even for a single commit.
- A payment gateway call carries even higher risk if duplicated.

A common design is **writing an outbox event inside the transaction** alongside business data, then having a dispatcher emit messages after commit is confirmed; consumers must be idempotent.

For workflows spanning PostgreSQL/JPA and Couchbase, a Couchbase transaction **does not automatically create ACID across both datastores**. Consider outbox/saga/reconciliation instead of wrapping a method in `@Transactional` expecting both to commit together.

## 26. Is Reactive Always Faster Than Synchronous?

**No.** Reactive typically reduces blocked threads under high concurrent I/O, yet it does not eliminate:

- Network cost to Couchbase.
- Transaction commit/metadata overhead.
- Conflicts when many requests write the same hot key.
- Query Service/index wait times.
- CPU load from JSON mapping and business logic.
- Cluster resource limits or connection caps.

Low-traffic systems may find synchronous code **simpler and fast enough**. Under WebFlux with heavy async I/O, reactive makes better use of threads when every link in the chain is genuinely non-blocking.

### 26.1. Why Reactive Can Be Slower Than Expected

- Accidentally calling `block()` or a synchronous Repository on the event loop.
- Creating excessive Publishers and uncontrolled resubscriptions.
- High-concurrency `flatMap` on the same transaction/hot key.
- Overly long transactions, too many queries, or missing/poor indexes.
- Repeated retries under heavy contention.
- CPU-heavy serialization/JSON mapping.
- Measuring Publisher assembly time instead of subscribe-to-commit duration.

**Choose the model based on workload, application architecture, and actual measurements**, not the slogan "reactive is always faster."

## 27. Synchronous Testing: Commit and Forced Abort

Prepare the fixture on a test Couchbase instance:

```text
A101 = 150
A102 =  50
```

### 27.1. Happy Path

```java
@Test
void synchronousTransferCommitsBothDocuments() {
    adapter.transfer(
            "tenant-a",
            "account::tenant-a::A101",
            "account::tenant-a::A102",
            40);

    long source = accounts.get(
            "account::tenant-a::A101")
            .contentAsObject().getLong("rewardPoints");

    long target = accounts.get(
            "account::tenant-a::A102")
            .contentAsObject().getLong("rewardPoints");

    assertEquals(110L, source);
    assertEquals(90L, target);
}
```

The test assumes JUnit 5, SDK client, and fixture are configured; never use production documents.

### 27.2. Testing Abort After the First Mutation

```java
public void subtractThenFailForTest(
        Cluster cluster,
        Collection accounts,
        String key) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult source = ctx.get(accounts, key);
        JsonObject body = source.contentAsObject();

        long current = body.getLong("rewardPoints");
        ctx.replace(source,
                body.put("rewardPoints", current - 40));

        throw new IllegalStateException(
                "FORCED_ABORT_TEST_ONLY");
    });
}
```

Test:

```java
@Test
void synchronousAbortDoesNotCommitFirstMutation() {
    assertThrows(RuntimeException.class,
            () -> subtractThenFailForTest(
                    cluster, accounts,
                    "account::tenant-a::A101"));

    long source = accounts.get(
            "account::tenant-a::A101")
            .contentAsObject().getLong("rewardPoints");

    long target = accounts.get(
            "account::tenant-a::A102")
            .contentAsObject().getLong("rewardPoints");

    assertEquals(150L, source);
    assertEquals(50L, target);
}
```

Specific exception types may be wrapped by the SDK per version; the test verifies **final stored data**, not just the exception. Use an error inside the callback for a deterministic abort outcome; **never use a simulated disconnect during commit to prove rollback**.

## 28. Reactive Testing with `StepVerifier`

Reactor Test provides `StepVerifier` to subscribe and assert Publisher signals.

### 28.1. Reactive Happy Path

```java
@Test
void reactiveTransferCommitsBothDocuments() {
    TransferCommand command = new TransferCommand(
            "tenant-a",
            "account::tenant-a::A101",
            "account::tenant-a::A102",
            40);

    StepVerifier.create(reactiveService.transfer(command))
            .assertNext(receipt -> {
                assertEquals(110L, receipt.sourceBalance());
                assertEquals(90L, receipt.targetBalance());
            })
            .verifyComplete();

    // Verify after completion on isolated fixture:
    Account source = blockingRepository.findById(
            "account::tenant-a::A101").orElseThrow();
    Account target = blockingRepository.findById(
            "account::tenant-a::A102").orElseThrow();

    assertEquals(110L, source.getRewardPoints());
    assertEquals(90L, target.getRewardPoints());
}
```

Use the blocking repository **in tests after the Publisher completes**, never inside a production event loop. The test assumes JUnit 5, `StepVerifier` imports, and corresponding beans/fixtures configured.

### 28.2. Reactive Forced Abort

Test-only method:

```java
public Mono<Void> subtractThenFailReactive(
        String sourceKey, long amount) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(sourceKey)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Source does not exist")))
                    .flatMap(source -> {
                        if (source.getRewardPoints() < amount) {
                            return Mono.error(
                                    new IllegalStateException(
                                            "Insufficient points"));
                        }

                        source.setRewardPoints(
                                source.getRewardPoints() - amount);

                        return template.replaceById(Account.class)
                                .one(source)
                                .then(Mono.error(
                                        new IllegalStateException(
                                                "FORCED_ABORT_TEST_ONLY")));
                    }))
            .then();
}
```

Test:

```java
@Test
void reactiveAbortDoesNotCommitFirstMutation() {
    StepVerifier.create(
            reactiveService.subtractThenFailReactive(
                    "account::tenant-a::A101", 40))
            .expectError(IllegalStateException.class)
            .verify();

    Account source = blockingRepository.findById(
            "account::tenant-a::A101").orElseThrow();
    Account target = blockingRepository.findById(
            "account::tenant-a::A102").orElseThrow();

    assertEquals(150L, source.getRewardPoints());
    assertEquals(50L, target.getRewardPoints());
}
```

This test proves **the tested reactive path** does not leave the source mutation committed alone if the transaction aborts. It **does not yet prove** every other Repository derived query, SDK call, or bulk operation is transaction-aware.

### 28.3. Do Not Mistake `expectError` for Rollback Proof

A passing `StepVerifier.expectError(...)` only confirms the Publisher emitted an error. You must **re-read the documents** to verify stored state, because a non-transactional pipeline can also emit an error after already writing the first document.

## 29. Pre-Production Test Matrix

| Scenario | Synchronous | Reactive | Expected Outcome |
| --- | --- | --- | --- |
| Commit two accounts | `run(...)`/service method | `StepVerifier.verifyComplete()` | 110/90, total 200 |
| Abort after first mutation | Throw inside callback | `Mono.error` inside scope | 150/50 |
| Two transfers on same source | Competing threads/tasks | Concurrently subscribed Publishers | Non-negative, no lost updates |
| Insufficient points | Business exception | `Mono.error` | No mutations |
| Wrong tenant | Validate inside transaction | Validate inside pipeline/context | Rejected |
| Duplicate `transferId` | Insert-only / reconcile | Reactive insert-only / reconcile | Points not transferred twice |
| Pre-commit timeout | Deadline/SDK error | `timeout`/cancel | Classify, do not infer commit |
| Ambiguous commit | Handle corresponding exception | Classify corresponding `onError` | Look up/reconcile |
| Client retry | Re-call service | Resubscribe/HTTP retry | Idempotent |
| Out-of-context SDK call | `collection.upsert` | Out-of-scope reactive SDK call | Test catches missing atomicity |
| Attribute query | SQL++/index | Reactive SQL++/index | Proper query context |
| Document TTL expired | KV read/mutation | Reactive read/mutation | Clear expiration rules |
| Missing ATR permissions | Transaction error | Publisher error | RBAC diagnostics |
| Callback side effect | Verify >1 attempt execution | Resubscribe/callback retry | No unintended duplicate emissions |

Concurrency tests must wait for all transactions to finish before verifying invariants. Two independent KV reads while another transaction is running **are not a global snapshot**, so do not use them as proof of isolation at arbitrary points in time.

## 30. Architecture Selection Flowchart

```mermaid
flowchart TD
    A["Does the app need a multi-document transaction?"] -->|"No"| B["Single-doc KV, CAS, or idempotent batch"]
    A -->|"Yes"| C{"Does the app use WebFlux/reactive end-to-end?"}
    C -->|"No"| D{"Need specialized SDK options?"}
    D -->|"Yes"| E["SDK synchronous transaction callback"]
    D -->|"No"| F["Spring @Transactional for supported Repository/Template"]
    C -->|"Yes"| G{"Use Spring Data mapping/reactive template?"}
    G -->|"Yes"| H["CouchbaseTransactionalOperator / reactive @Transactional"]
    G -->|"No"| I["Reactive SDK transactions API"]
    E --> J["Integration test invariants, aborts, conflicts, idempotency"]
    F --> J
    H --> J
    I --> J
```

This diagram is **advisory**, not a rigid law. A Spring MVC app can still use reactive APIs in an adapter; a WebFlux app may need to talk to blocking systems. When mixing models, explicitly decide **transaction boundaries, context propagation, threads, and awaiting outcomes**, rather than expecting the compiler to guard invariants.

### 30.1. Weighing Simplicity

Choose synchronous when:

- The app is Spring MVC/imperative, workflows are moderate, and synchronous SDK transactions meet requirements.
- Connection counts/I/O waits are measured and acceptable.
- You want sequential code with straightforward context and exception control.

Choose reactive when:

- The app runs WebFlux/reactive end-to-end.
- Heavy async I/O and thread-efficiency goals are backed by real measurements.
- The team understands subscription, backpressure, cancellation, retries, and testing Publishers.

**Never choose reactive thinking it makes transactions more atomic.**

## 31. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Reactive automatically equals transactional" | Reactive is just an execution model; a transaction context is required |
| "`Mono.when` is all-or-nothing" | It coordinates completion, not atomic commits |
| "With `@Transactional`, every Publisher is transactional" | Requires the right manager, proxy/context, and supported operations |
| "`run(ctx -> ...)` lets you freely call `collection.upsert`" | Regular SDK KV does not automatically join `ctx` |
| "`@Version` suffices for a two-account transfer" | CAS protects each document individually |
| "Creating a `Mono` means data was written" | Cold Publishers typically await subscription |
| "`onNext` means committed" | Must rely on the operator's outcome/terminal contract |
| "You can `subscribe()` one branch and return another" | Easily detaches mutations from the transaction lifecycle |
| "`Flux.next()` is always safe" | Can cancel upstream before completion |
| "`retryWhen` is always safe after timeout" | Can replay an already-committed use case |
| "Client disconnect proves rollback" | Outcome may be `UNKNOWN` |
| "`doOnSuccess` is a post-commit hook" | May run before commit or on retried attempts |
| "Reactive calling a blocking Repository stays non-blocking" | Blocking I/O still blocks the calling thread |
| "`REQUEST_PLUS` is an ACID transaction" | It is SQL++ scan consistency |
| "TTL automatically updates quota documents" | Expiration does not alter other counter/guard docs |
| "Spring `@Transactional` covers both Couchbase and JPA" | Does not create distributed transactions across datastores |
| "Transactions eliminate all conflicts" | Conflicts/retries/aborts can still occur |
| "Increasing transaction timeout fixes all errors" | Can mask slow queries/hot keys and tie up resources |

## 32. Hands-On Exercises

Prepare a test Couchbase cluster with `appdata.loyalty.accounts` and two accounts A101 = 150, A102 = 50.

**Exercise 1 — Analyze Semantics.** Write two `getAccount` methods: one returning `Account`, one returning `Mono<Account>`. State precisely when I/O normally runs and where exceptions appear.

**Exercise 2 — Synchronous SDK.** Use `cluster.transactions().run(ctx -> ...)` to transfer 40 points. Verify both balances and total.

**Exercise 3 — Forced Abort.** Throw an error after the first `ctx.replace`; verify both source and target remain unchanged.

**Exercise 4 — Spring Service.** Create a `@Transactional` public method calling Repository, ensuring callers go through the Spring proxy and right Couchbase manager. Use a forced-abort test to prove operations join the context.

**Exercise 5 — Reactive Operator.** Wire `ReactiveCouchbaseTemplate` and `CouchbaseTransactionalOperator`; build a transfer pipeline using `execute` and `then`.

**Exercise 6 — StepVerifier.** Subscribe, wait for `verifyComplete()`, and re-read persisted data. Do not assert only that the Publisher emitted a receipt.

**Exercise 7 — Reactive Failure.** Emit `Mono.error` after replacing source and verify rollback on real data.

**Exercise 8 — Detached Subscription.** In a test environment, create a broken variant that manually calls `subscribe()` on one branch and analyze the out-of-context risk.

**Exercise 9 — `Mono.when` and `zip`.** Compare against sequential `flatMap`/`then`; explain why they do not replace transactions.

**Exercise 10 — Cancellation.** Induce a caller-side timeout and move the outcome to a reconciliation-needed state instead of immediately re-transferring.

**Exercise 11 — Retries.** Test `retryWhen` with a stable `transferId` and verify mutations are not applied twice.

**Exercise 12 — Concurrency.** Run two concurrent requests transferring from a source with 100 points whose combined amount exceeds 100; after both finish, verify the invariant holds.

**Exercise 13 — SQL++.** Create a tenant/status index, distinguishing KV `findById` from derived queries and version-dependent `ctx.query`.

**Exercise 14 — TTL/Quota.** Design a reservation workflow with expiration and a quota guard; explain how to reconcile counters when TTL fires.

**Exercise 15 — Observability.** Measure latency from `subscribe` to completion, retry counts, conflicts, aborts, timeouts, and ambiguous commits, comparing with synchronous under representative load.

Never deliberately inject faults or delete metadata in production. Never treat a unit test mocking Repository as proof that Couchbase transactions work.

## 33. Self-Check Questions

1. Do synchronous and reactive transactions differ in execution mechanics or in defining the business invariant?
2. Is `Mono<Account>` an already-fetched `Account`?
3. Why is `Mono.when(saveA, saveB)` insufficient for atomicity?
4. Which operations does synchronous `cluster.transactions().run(ctx -> ...)` protect?
5. Why does `collection.upsert` inside an SDK lambda not automatically join `ctx`?
6. In reactive code, why must all mutations belong to the same Publisher/context?
7. Why should you not call `subscribe()` manually inside a callback?
8. How does `single()` differ from `next()` when awaiting Publisher completion?
9. What risk does `onErrorResume` swallowing an error after the first mutation introduce?
10. Does client disconnect or `timeout` prove the transaction aborted?
11. How many layers of retry exist, and why must they coordinate?
12. How must `transferId` be issued and protected?
13. What does `@Version Long`/CAS protect, and what does it fail to protect?
14. Do transactions eliminate the need for indexes on derived SQL++ queries?
15. Can `REQUEST_PLUS` replace a transaction context?
16. Why does checking quota with `COUNT` and then inserting carry a race condition?
17. Is `@Transactional` on a method called via `this.method()` guaranteed to be intercepted?
18. Why shouldn't a blocking repository be called on a WebFlux event loop?
19. When should you prefer synchronous SDK transactions over Spring Data's reactive operator?
20. Which side effects must strictly be avoided inside a retryable callback?
21. How can an `expectError` test pass while partial data was already persisted?
22. Which factors outside application code affect transactions: metadata, timeouts, RBAC, topology, durability?
23. How can a Spring Data entity read before an SDK transaction become stale?
24. Why can a very long transaction reduce throughput instead of improving it?
25. Which metrics are needed to compare synchronous and reactive fairly?

## 34. Key Takeaways

**Synchronous and reactive transactions protect the same class of invariants, yet follow different execution lifecycles.** Synchronous SDK calls `run(ctx -> ...)` and awaits the result; reactive requires a complete Publisher orchestrated by a transaction operator or reactive SDK context, subscribed to and completed per contract.

In both approaches, **atomicity comes from the right transaction context and supported operations**, not from keywords like `lambda`, `@Transactional`, `Mono`, `Flux`, or `saveAll`. Keep read–check–write steps in the same scope; never emit external side effects inside a retryable callback; never treat timeouts/cancellations as confirmed rollbacks; and design idempotency and reconciliation around `transferId`.

When combining Spring Data Repositories, `CouchbaseTemplate`, SQL++, CAS/`@Version`, TTL, and the SDK, verify **exact versions, exact keyspaces, exact managers, exact transaction contexts, and exact operation support**. Only integration tests against real Couchbase data—covering commits, forced aborts, conflicts, and retries—prove your design protects the business invariant as intended.
