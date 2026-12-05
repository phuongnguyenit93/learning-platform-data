# `CouchbaseTransactionalOperator` for Programmatic Transactions

In the **Transactions** chapter of **SPRING_DATA_COUCHBASE**, we often encounter `@Transactional` on service methods. This is a familiar declarative way to mark transaction boundaries, but it is not always suitable: a reactive workflow may be built from multiple `Mono`/`Flux` stages, a block of code may want to decide transaction scope programmatically, or the system may isolate transaction logic inside a dedicated adapter rather than spanning an entire method.

Spring Data Couchbase provides **`CouchbaseTransactionalOperator`**, a programmatic tool to wrap supported Couchbase operations inside a **transaction scope**. The operator's goal is to **express transaction boundaries directly where the pipeline is constructed**, rather than relying solely on annotations and Spring AOP proxies.

Key point: **the operator does not turn every Publisher, every SDK call, or every external system outside Couchbase into a transaction**. It is only useful when created from appropriate Couchbase transaction infrastructure and **all operations needing protection actually join the transaction context**. Developers must still understand entity mapping, `@Version`/CAS, bucket/scope/collection, SQL++, timeouts, ambiguous commit errors, and idempotency.

This lesson focuses on using the operator, contrasting it with `@Transactional`, explaining the reactive transaction lifecycle, presenting a two-document points transfer example, and testing it.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain **programmatic transactions** and the role of `CouchbaseTransactionalOperator` in Spring Data Couchbase.
- Know the required infrastructure conditions: compatible Couchbase Server/Java SDK, transaction manager, properly configured template/repository, and permissions for transaction metadata.
- Write a reactive pipeline with an **explicit transaction scope** using `operator.execute(...)`.
- Understand why **assembly, subscription, completion, error, and cancellation** are distinct moments in Reactor.
- Ensure read–check–write steps of a business invariant run inside **the same transaction context**.
- Distinguish `CouchbaseTransactionalOperator` from `@Transactional`, Spring's generic `TransactionalOperator`, and Couchbase Java SDK's `cluster.transactions().run(...)`.
- Recognize the limitations of `Mono.when`, `retryWhen`, `block()`, side effects inside callbacks, and calling `subscribe()` manually.
- Separate **`@Version`/CAS** on one document from **multi-document atomicity**, and distinguish transactions from SQL++ scan consistency.
- Test **successful commits, error rollbacks, contention, ambiguous commit outcomes, and idempotency** on a test Couchbase environment.

## 2. How Do Programmatic Transactions Differ from Declarative Transactions?

A business transaction is only valid if the mutations needing protection **are committed as a single unit**.

Example transferring 40 points from account A101 to A102:

```text
Initial:
  account::tenant-a::A101 = 150
  account::tenant-a::A102 =  50

When transaction succeeds:
  account::tenant-a::A101 = 110
  account::tenant-a::A102 =  90

Invariant:
  Source points are non-negative.
  Total points across both accounts always equal 200 in committed state.
```

If source is deducted and an error happens before crediting target, the transfer must not be published as successful.

There are two transaction management styles at the Spring layer:

| Style | Boundary Definition Point | Strengths | What Requires Caution |
| --- | --- | --- | --- |
| **Declarative** with `@Transactional` | Annotation on service method; Spring transaction advice | Concise, use-case boundary easy to read | Spring proxy, picking right manager, method actually intercepted |
| **Programmatic** with `CouchbaseTransactionalOperator` | Publisher segment wrapped in `operator.execute(...)` | Clear transaction scope directly in code, fits reactive pipelines | Must understand subscription, context propagation, error/cancel/retry |
| **SDK callback** with `cluster.transactions().run(...)` | Callback receiving `ctx` from SDK | Explicit KV/SQL++ transaction operations per SDK API | Does not auto-use Spring Data converters/entity mapping, does not coordinate with JPA |

**All three approaches can be valid**, depending on version and API path. None automatically replaces the need to design business invariants, permissions, idempotency, or tests.

## 3. When Should You Use `CouchbaseTransactionalOperator`?

### 3.1. Appropriate Scenarios

- A service wants to return `Mono<Result>` or `Flux<Result>`, and the transaction boundary must enclose a **specific pipeline segment**.
- An adapter executing a multi-document operation will be called from multiple use cases; you want to **encapsulate scope** so callers do not have to declare `@Transactional`.
- You need to explicitly open a transaction for one step in a larger workflow, while keeping steps like HTTP calls, event publishing, or reporting **outside the transaction**.
- You want to avoid relying on Spring AOP proxies where inappropriate, such as building a pipeline in a dedicated helper with the operator injected from context.
- You want to test clearly which publishers are **inside** and which are **outside** the transaction.

### 3.2. When the Operator Is Not Needed

- Only reading one document via `findById`, with no consistency requirement spanning multiple mutations.
- Only updating one document with appropriate CAS/`@Version`; a multi-document transaction may be unnecessary.
- A batch of many independent documents where partial success is allowed, handled via checkpoints and retries.
- An imperative use case already has a working, integration-tested `@Transactional` service method; no need to wrap an operator just to add another abstraction.
- Wanting ACID transactions spanning Couchbase and PostgreSQL, Kafka, email, or a payment gateway: the operator **does not** solve distributed transactions.

**The choice starts from the invariant**, not from whether the application already uses Reactor or Spring Data.

## 4. Three Questions to Answer Before Using the Operator

Before writing `operator.execute(...)`, verify:

1. **Are the Couchbase operations transaction-supported?** KV find/insert/replace/remove are the primary group to consider first; SQL++ queries, derived queries, and bulk operations have version-specific limits.
2. **Do those operations share the same transaction-aware infrastructure?** Template, repository, manager, and cluster must be properly configured; do not mix in an SDK Collection obtained from another cluster.
3. **Does the read/write set cover the business invariant?** If a transfer must update source, target, and a transfer record simultaneously, all three mutations belong in the designed consistency boundary.

```mermaid
flowchart TD
    A["Business invariant"] --> B["Which documents are read and written?"]
    B --> C{"All operations supported?"}
    C -->|"Unverified"| D["Check version/API, write tests"]
    C -->|"Yes"| E{"Same transaction context?"}
    E -->|"No"| F["Fix wiring / API path"]
    E -->|"Yes"| G["operator.execute(...)"]
    G --> H["Subscribe and await completion"]
    H --> I["Test commit, abort, conflict"]
```

**Never put a critical mutation inside an operator and assume it is transactional simply because it compiles without errors.**

## 5. Required Spring Data Couchbase Infrastructure

Example Spring Boot application using bucket `appdata`:

```yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: loyalty_app
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

This is an **illustrative connection config for a test environment**, not complete for production. Passwords must not be hard-coded; real systems require TLS, least-privilege RBAC, a secret manager, timeout/durability configuration, and monitoring.

To use transactions, verify:

- **Couchbase Server, Java SDK, Spring Data Couchbase, Spring Boot, and JDK** form a version set compatible with the transaction mechanism in use.
- Data Service can access the bucket/collection. Query/Index Services and secondary indexes are needed if the transaction uses SQL++.
- Transaction metadata, typically involving **Active Transaction Records (ATR)**, has an appropriate storage location and granted permissions.
- Spring Data has configured **`CouchbaseTemplate`, `ReactiveCouchbaseTemplate`, repositories, and transaction manager/operator** beans matching the version.
- Related documents of the same or different types target the right bucket/scope/collection with read/write permissions.
- The transaction mechanism is actually tested: working KV CRUD **is not sufficient** to prove transactions can commit/abort properly.

### 5.1. Do Not Create Duplicate Transaction Configurations

`AbstractCouchbaseConfiguration` or Spring Boot auto-configuration may already register infrastructure beans depending on version. Never manually create multiple transaction managers/operators of the same kind without inspecting the application context.

If a project uses multiple Couchbase clusters or buckets, identify **which operator/manager corresponds to which operations**. A template pointing to cluster A does not implicitly share a transaction context with an operator built for cluster B.

### 5.2. Selecting the Right Manager

In Spring Data Couchbase lines with callback-based transaction integration, the API publishes class **`org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager`**, and the bean is typically named **`couchbaseTransactionManager`**.

The Java class name and bean name differ. The generic phrase "CouchbaseTransactionManager" in docs does not mean an identically named importable class always exists.

When the app also uses JPA, avoid confusing the Couchbase manager with `JpaTransactionManager`. A JPA manager does not automatically roll back Couchbase mutations, and vice versa.

## 6. Creating or Injecting `CouchbaseTransactionalOperator`

The preferred approach in a properly configured Spring Data application is **injecting the operator bean**:

```java
package com.example.loyalty;

import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.stereotype.Service;

@Service
public class LoyaltyTransactionAdapter {

    private final CouchbaseTransactionalOperator operator;

    public LoyaltyTransactionAdapter(
            CouchbaseTransactionalOperator operator) {
        this.operator = operator;
    }
}
```

When creating the operator programmatically and the API line supports the corresponding factory, you can use:

```java
import org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;

// Manager must be configured on the same Couchbase infrastructure.
CouchbaseTransactionalOperator operator =
        CouchbaseTransactionalOperator.create(
                couchbaseCallbackTransactionManager);
```

Here `couchbaseCallbackTransactionManager` is **an injected variable/bean**, not a constructor to instantiate arbitrarily inside a method. Exact class names, `create(...)` overloads, and bean provisioning must be checked against the **Javadoc of the Spring Data Couchbase version you use**.

Do not confuse with:

```java
// Do not assume this generic operator is equivalent:
org.springframework.transaction.reactive.TransactionalOperator
```

Couchbase has specialized callback integration and a dedicated operator; you cannot substitute an arbitrary operator merely because both contain the word "Transactional."

## 7. Sample Entity with `@Version`: What Data Is Protected?

In bucket `appdata`, scope `loyalty`, and collection `accounts`:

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

    public Account(
            String id,
            String tenantId,
            String accountCode,
            long rewardPoints,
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
    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

- `@Id` is the document key, e.g., `account::tenant-a::A101`.
- `@Scope("loyalty")` and `@Collection("accounts")` identify the keyspace; they do not auto-create namespaces on the server.
- `@Version Long` binds to **CAS** metadata; in Spring Data Couchbase transaction integration lines, this field is an important requirement for mapping participating entities properly.
- Do not manually increment `version + 1` because CAS is not a business counter.
- `@Version` is only a **per-document** optimistic locking mechanism; multi-document transactions require the operator/SDK context.

If the application adds a JSON `schemaVersion` field to version data structures, keep it **independent** from CAS.

## 8. What Is `ReactiveCouchbaseTemplate` in This Example?

`ReactiveCouchbaseTemplate` provides a reactive Spring Data API for reading and writing entities:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Mono;

public Mono<Account> read(
        ReactiveCouchbaseTemplate template,
        String key) {
    return template.findById(Account.class)
            .one(key);
}
```

Corresponding operations can include:

- `findById(Account.class).one(key)`: read by document key.
- `insertById(Account.class).one(entity)`: insert-only by key.
- `replaceById(Account.class).one(entity)`: replace an existing document.
- `removeById(Account.class).one(key)`: remove document by key.
- `findByQuery(Account.class).matching(query).all()`: SQL++ query using entity mapping.

Fluent API signatures and **the exact set of operations supporting transactions** must be checked per version. In particular, `findByQuery`/SQL++, bulk operations, expiration options, or specialized operations may have different limits than KV find/replace.

**Template is not raw SDK**: it applies Spring Data entity mapping. Conversely, calling `Collection.upsert(id, JsonObject)` via the Java SDK does not automatically apply Spring Data converters or join the operator.

## 9. How `operator.execute(...)` Works

Basic code:

```java
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<Account> suspendAccounts(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Account does not exist")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }));
}
```

In versions with an `execute(...)` API as shown, the operator accepts a callback that constructs a **Publisher**. The result is exposed as a publisher for the caller to subscribe to.

`status` in the callback represents transaction state/context per the API; this example does not need to interact directly with that object. Do not mistake `status` for an `EntityManager` or an SDK SQL++ query context.

### 9.1. What Belongs to the Transaction Scope?

In the example:

1. Read `Account` via reactive template.
2. If not found, emit an error.
3. Update status in the Java object.
4. Replace the document via reactive template.
5. When the pipeline completes per contract, the transaction can commit.

This is only valid if the template/operations used **join the context managed by the operator**, beans are configured compatibly, and the publisher is not improperly short-circuited.

### 9.2. `Flux<T>` and `Mono<T>`

Some variants of `execute(...)` return `Flux<T>` even when the inner callback builds a `Mono<T>`. If the service wants to return a single result, it can use:

```java
public Mono<Account> suspendOne(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String key) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Account not found")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }))
            .single();
}
```

`single()` requires exactly one element and must wait for publisher completion. Do not mechanically use `next()` to grab the first element of a transactional `Flux`, as it may **cancel the subscription early** before the rest completes.

**Version note:** if another API version returns a different type or signature, adjust to the actual Javadoc. The key is **never emitting success to the caller before knowing the transaction has finished per contract**.

## 10. Assembly, Subscription, and Completion Are Distinct Moments

Reactor typically follows **lazy subscription**.

```java
Mono<Account> workflow = suspendOne(
        operator, template, accountKey);

// Only constructs the publisher; does not prove mutations executed.
```

Only when the caller subscribes does the pipeline run:

```java
workflow.subscribe(
        result -> System.out.println(result.getStatus()),
        error -> System.err.println(error.getMessage()));
```

That `subscribe(...)` snippet is only to illustrate lifecycle. In a WebFlux service, **do not typically call `subscribe()` manually**; **return the publisher** to the framework or an orchestration layer responsible for subscribing and handling results. Manually subscribing and returning immediately often lets the transaction run detached from the request, losing visibility into commit timing and errors.

### 10.1. Why Not Call `subscribe()` Manually Inside a Transaction?

Wrong pattern:

```java
return operator.execute(status -> {
    template.replaceById(Account.class)
            .one(accountA)
            .subscribe(); // Detached subscription!

    return template.replaceById(Account.class)
            .one(accountB);
});
```

The first publisher is subscribed independently, potentially executing **outside the coordination scope managed by the operator** or finishing after the main publisher completes. Therefore, the two mutations must not be considered a single transaction.

The right way is **returning a single composed pipeline** chaining all required operations.

### 10.2. Using `flatMap` and `then` to Chain Sequentially

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(accountA)
                .then(Mono.defer(() ->
                        template.replaceById(Account.class)
                                .one(accountB)))
);
```

`then(...)` executes the next step only after the previous step completes successfully; `Mono.defer(...)` defers constructing the next publisher until needed. This chaining ensures all errors flow through the same pipeline and transaction scope, **provided the operations and context are supported**.

For mutations depending on freshly read state, prefer placing **validation and calculation** inside a `flatMap` executed within the pipeline, rather than reading ahead of time in a non-transactional method and using a stale object.

## 11. Complete Example: Transferring Points via `CouchbaseTransactionalOperator`

### 11.1. Business Interface

Suppose the application has authenticated the caller and supplies the authorized tenant, source key, target key, and points amount:

```java
package com.example.loyalty;

public record TransferCommand(
        String authorizedTenantId,
        String sourceKey,
        String targetKey,
        long amount) {
}
```

To keep the example focused on transactions, we return a simple result record:

```java
package com.example.loyalty;

public record TransferReceipt(
        String sourceKey,
        String targetKey,
        long amount,
        long sourceBalance,
        long targetBalance) {
}
```

In production, you need a stable **`transferId`/idempotency key** to handle retries and ambiguous commits. The example below is not yet a complete production financial transaction implementation.

### 11.2. Reactive Service Using the Operator

```java
package com.example.loyalty;

import java.util.Objects;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveTransferService {

    private final CouchbaseTransactionalOperator operator;
    private final ReactiveCouchbaseTemplate template;

    public ReactiveTransferService(
            CouchbaseTransactionalOperator operator,
            ReactiveCouchbaseTemplate template) {
        this.operator = operator;
        this.template = template;
    }

    public Mono<TransferReceipt> transfer(TransferCommand command) {
        if (command.amount() <= 0 ||
                Objects.equals(
                        command.sourceKey(), command.targetKey())) {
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
                                                stageTransfer(
                                                        command,
                                                        source,
                                                        target))))
                .single();
    }

    private Mono<TransferReceipt> stageTransfer(
            TransferCommand command,
            Account source,
            Account target) {

        String tenantId = command.authorizedTenantId();

        if (!tenantId.equals(source.getTenantId())
                || !tenantId.equals(target.getTenantId())) {
            return Mono.error(new IllegalStateException(
                    "Wrong authorized tenant"));
        }

        if (!"OPEN".equals(source.getStatus())
                || !"OPEN".equals(target.getStatus())) {
            return Mono.error(new IllegalStateException(
                    "Account is not ready"));
        }

        if (source.getRewardPoints() < command.amount()) {
            return Mono.error(new IllegalStateException(
                    "Insufficient source points"));
        }

        final long newSource =
                source.getRewardPoints() - command.amount();
        final long newTarget;
        try {
            newTarget = Math.addExact(
                    target.getRewardPoints(), command.amount());
        } catch (ArithmeticException ex) {
            return Mono.error(new IllegalStateException(
                    "Target points overflow", ex));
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

### 11.3. Tracing the Execution Flow

- `transfer(...)` validates basic formatting before creating the transaction scope.
- `operator.execute(...)` establishes a scope containing **reading source, reading target, checking invariants, and modifying both documents**.
- The two reads are chained sequentially, avoiding implicit assumptions about concurrent mutations inside a transaction.
- `stageTransfer` computes on **the entities just read inside the pipeline**.
- `replaceById` for source runs before target; if the later step emits an error, **the transaction must abort per supported contract**, rather than committing the source as an independent write.
- `thenReturn(...)` only emits the receipt when both write Publishers have completed in the stream; the operator must also finalize the transaction per its own semantics.
- `single()` awaits one result and completion instead of truncating the publisher after the first element.

**Mandatory condition:** `ReactiveCouchbaseTemplate`, `CouchbaseTransactionalOperator`, transaction manager, and Couchbase client factory must be compatibly configured. The specific fluent operation paths must have **transaction support in your version**. Before production, prove abort behavior with an integration test on real Couchbase.

### 11.4. Do Not Put Blind Faith in a Code Example

The example does not yet solve every concern:

- No `transferId` yet to prevent client retries from transferring twice.
- No handling yet for `UNKNOWN` state when the commit response is lost.
- No ledger/audit record written in the same transaction yet.
- No workload analysis of durability/timeouts and retry policy yet.
- No defined HTTP error mapping and reconciliation mechanism yet.
- Not yet proven by integration tests that your exact version supports every operation.

This is a **pipeline-construction pattern**, not a drop-in production financial transaction.

## 12. Why Doesn't `Mono.when` Automatically Create a Transaction?

Wrong example without a transaction context:

```java
Mono<Void> workflow = Mono.when(
        template.replaceById(Account.class).one(accountA).then(),
        template.replaceById(Account.class).one(accountB).then());
```

`Mono.when(...)` only awaits publisher completion; it **does not create atomicity**. If A writes and B errors, A does not automatically roll back.

Even inside an operator, distinguish clearly:

- `operator.execute(...)` is the API expressing the transaction scope.
- `Mono.when(...)` merely coordinates multiple publishers.
- Parallel operations within the same transaction context can increase conflicts or violate version-specific transaction API limits.

For state-dependent read–check–write workflows, **prefer sequential chaining** with `flatMap`/`then` so ordering and error paths stay clear. Do not use concurrency as a default optimization inside multi-document transactions.

## 13. Errors in the Publisher Determine the Abort Path

A reactive pipeline has these signal types:

| Signal | Meaning at Reactor Level | Meaning to Check with Transactions |
| --- | --- | --- |
| `onNext(value)` | Emits a value | Does not necessarily mean commit is confirmed |
| `onComplete()` | Publisher finished successfully | Operator can finalize commit per contract |
| `onError(error)` | Publisher failed | Operator/manager must handle abort per supported API |
| `cancel()` | Subscription was cancelled | Check version's cancellation/cleanup semantics; do not assume confirmed rollback |
| No subscription | Publisher never ran | Do not consider the transaction executed |

### 13.1. Propagate Errors; Do Not Silently Replace with Success

Dangerous example:

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(source)
                .then(template.replaceById(Account.class).one(target))
                .onErrorResume(error -> {
                    logger.warn("Failed", error);
                    return Mono.just(source); // Swallows the error!
                }));
```

If the target mutation fails yet the callback converts it into a success signal, the operator may not receive the expected error signal. Some SDK errors may have already marked the transaction failed, but **never rely on ambiguity**.

Instead:

```java
return operator.execute(status ->
        template.replaceById(Account.class)
                .one(source)
                .then(template.replaceById(Account.class).one(target))
                .doOnError(error ->
                        logger.warn("Transaction operation failed", error))
);
```

`doOnError` logs in a controlled way without **swallowing the error signal**. Translating errors into business responses should happen after the transaction outcome has been properly determined.

### 13.2. `onErrorResume` Is Not Always Wrong

`onErrorResume` can be appropriate when handling an error **before any mutation** and deliberately rejecting the use case, or when recovering under guaranteed rules. However, never turn a mutation failure after staging changes into a "success" result expecting the operator to somehow know to roll back.

## 14. Cancellation and Timeouts: Outcomes May Be Unknown

Example:

```java
return transferService.transfer(command)
        .timeout(Duration.ofSeconds(3));
```

`timeout` can cancel the upstream subscription when the threshold is exceeded. Depending on timing, a transaction may:

- Not have started.
- Be executing and eligible for abort/cleanup.
- Be committing while the caller does not know the outcome.

Therefore, **a caller-side timeout does not prove the transaction rolled back**. For points transfers, look up by `transferId` or run reconciliation before retrying.

### 14.1. Client Disconnect

An HTTP client disconnecting can trigger cancellation in a WebFlux pipeline. Never conclude "the client received no response, so the transaction did not commit." API design must support querying transaction status by a stable business identifier.

### 14.2. Timeouts Inside vs. Outside the Transaction

Multiple timeouts can coexist:

- SDK transaction expiration.
- KV/query operation timeouts.
- Service/HTTP gateway timeouts.
- Outer Reactor `timeout` operator.

These timeouts **are not uniform**. Configure them in clear order and policy, measure latency, and account for unknown states when the network drops during commit.

## 15. Retries Exist at Two Layers and Easily Cause Duplicate Processing

The transaction SDK may retry the callback on supported conflicts/errors. Reactor also has `retry`/`retryWhen` to resubscribe to a publisher.

```java
return transferService.transfer(command)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100)));
```

This snippet only illustrates Reactor syntax, **not a recommendation to apply as-is to points transfers**. If the prior attempt committed yet the acknowledgment was lost, resubscribing can transfer points **a second time**.

Distinguish:

1. **Internal transaction retry:** the SDK/manager may re-run the callback per contract.
2. **Reactive resubscribe:** `retryWhen` re-runs the entire source publisher.
3. **External request retry:** client or message broker resends the business command.

A sound solution needs a stable **idempotency key** across all three layers.

### 15.1. The `transferId` Record

Example document:

```json
{
  "transferId": "T9001",
  "tenantId": "tenant-a",
  "sourceKey": "account::tenant-a::A101",
  "targetKey": "account::tenant-a::A102",
  "amount": 40,
  "status": "COMMITTED"
}
```

It can use key `transfer::tenant-a::T9001` in collection `transfers`.

To guarantee once-only processing:

- Use insert-only or conditional write at mutation time, not just a prior `existsById`.
- Record the transfer record within a **supported transaction boundary** alongside balance updates.
- If the client retries with the same `transferId`, return the determined outcome; never credit/deduct again.
- For ambiguous commits, apply lookup/reconciliation logic rather than inferring rollback from an exception.

## 16. Retryable Callbacks: Keep External Side Effects Out

Avoid:

```java
return operator.execute(status ->
        doCouchbaseTransfer()
                .doOnSuccess(receipt ->
                        emailService.sendReceipt(receipt)));
```

`doOnSuccess` **inside the scope** can execute before final commit or be called again if the callback/publisher is retried by the transaction mechanism. Emails do not roll back and may be sent multiple times.

Similarly, avoid:

- Calling a payment gateway.
- Writing to PostgreSQL outside the Couchbase transaction.
- Publishing Kafka/RabbitMQ messages unprotected by an outbox.
- Incrementing an external counter.
- Calling external APIs with side effects.

A better design is **transactionally writing an event/outbox record** in Couchbase alongside the business mutations, then dispatching messages **after the transaction is confirmed** via a retryable dispatcher and idempotent consumers.

### 16.1. Logs and Metrics Must Also Be Placed Carefully

A retryable callback causes metrics like "transaction started" or logs like "transfer completed" to overcount if emitted on every callback attempt. Distinguish:

- **Attempt count:** number of callback/transaction attempts.
- **Committed count:** number of use cases confirmed committed.
- **Unknown count:** number of outcomes requiring reconciliation.
- **Rejected count:** number of requests rejected by business rules.

Never log sensitive data such as account numbers or full document bodies.

## 17. Multi-Collection and Keyspace Scenarios

The `Account` entity maps to:

```java
@Document
@Scope("loyalty")
@Collection("accounts")
class Account {
    // ...
}
```

Suppose there is also a `TransferRecord` in collection `transfers`. Two different collections may live in the same bucket or different scopes/buckets depending on architecture.

A transaction might need:

```text
Transaction:
    read source account in loyalty.accounts
    read target account in loyalty.accounts
    replace both accounts
    insert transfer record in loyalty.transfers
Commit
```

Verify SDK/version support for the intended keyspace scope, RBAC permissions on both collections, and the transaction metadata/ATR location. Identical document keys in two collections are **two distinct documents**.

**Never concatenate bucket/scope/collection names from untrusted input into SQL++.** If a multi-tenant system uses multiple collections, select them via controlled configuration/allowlists. The operator does not automatically enforce caller tenant authorization.

## 18. CAS and `@Version` Inside Transactions

`@Version Long` maps CAS metadata, detecting updates against stale document copies in supported operations.

Example outside a transaction:

```java
Account account = repository.findById(key)
        .orElseThrow();

account.setRewardPoints(account.getRewardPoints() + 10);
repository.save(account);
```

If another request modified the document after the read, `save` with stale CAS can be rejected with an optimistic locking conflict.

**CAS does not replace the operator**:

- CAS protects one document against the read version.
- The operator coordinates supported operations across **multiple documents** in one transaction context.
- Having CAS on both documents still does not guarantee `saveAll` or two independent `save` calls are all-or-nothing.
- SDK transactions have their own conflict/rollback mechanism; do not reuse a Spring Data object carrying stale CAS after an SDK mutation without re-reading.
- When conflicts occur, the callback may retry and **must re-check business state** on the new attempt.

### 18.1. Do Not Write Version as an Auto-Incrementing JSON Field

CAS is a metadata token. Do not write:

```java
account.setVersion(account.getVersion() + 1);
```

Let mapping/SDK manage CAS. If you need schema versioning or event sequence numbers, use a separate business field.

## 19. SQL++ in Programmatic Transactions

A pipeline may need to find documents by JSON attributes instead of ID. For example:

```java
Flux<Account> openAccounts =
        reactiveRepository.findByTenantIdAndStatus(
                "tenant-a", "OPEN");
```

This is typically a SQL++ query, distinct from KV `findById`. With bucket `appdata`, scope `loyalty`, collection `accounts`, the corresponding query could be:

```sql
SELECT META(a).id AS documentKey,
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

If this query is used inside a transaction:

- Verify **transactional query** support in your Couchbase Server/SDK/Spring Data versions.
- `@Query`/derived queries do not automatically guarantee participation in the operator context across every implementation.
- Query Service/Index Service and indexes must still be operational.
- `REQUEST_PLUS` is a SQL++ scan consistency mechanism, **not** a transaction mechanism.
- If an invariant relies on a predicate such as "at most 100 ACTIVE reservations," evaluate isolation and how to prevent write skew. A quota guard document updated inside the transaction typically gives competing requests a shared conflict point.

**Do not replace a KV read with a SQL++ query just to "put it inside the operator."** When the key is known, KV is usually simpler and cheaper; SQL++ fits attribute-based lookups.

## 20. Can Reactive Repositories Work with the Operator?

Example:

```java
package com.example.loyalty;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveAccountRepository
        extends ReactiveCouchbaseRepository<Account, String> {

    Flux<Account> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

In Spring Data Couchbase versions with corresponding integration, **supported** repository methods can join the operator's transaction context.

Pattern using a repository:

```java
public Mono<Account> suspend(
        CouchbaseTransactionalOperator operator,
        ReactiveAccountRepository repository,
        String key) {

    return operator.execute(status ->
            repository.findById(key)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException("Missing account")))
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return repository.save(account);
                    }))
            .single();
}
```

**Not every repository method carries equal transaction guarantees.** Especially `saveAll`, bulk methods, derived SQL++ queries, `@Query`, or custom fragments calling the SDK require separate verification. If a custom fragment opens its own client or invokes standalone `cluster.query`, the operator does not automatically bind it to the right context.

Repository and Template can be combined in the same transaction **if configured on the same transaction-aware infrastructure and each operation is supported**. Prove it with integration tests, not merely by compiling code.

## 21. Distinguishing `CouchbaseTransactionalOperator` from `@Transactional`

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public Mono<Account> suspend(String key) {
    return reactiveTemplate.findById(Account.class)
            .one(key)
            .flatMap(account -> {
                account.setStatus("SUSPENDED");
                return reactiveTemplate.replaceById(Account.class)
                        .one(account);
            });
}
```

With `@Transactional`, transaction advice is typically applied when the method is **called through a Spring proxy**. If a method is called via `this.suspend(...)` inside the same class, the proxy may be bypassed.

With the operator:

```java
return operator.execute(status ->
        reactiveTemplate.findById(Account.class)
                .one(key)
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return reactiveTemplate.replaceById(Account.class)
                            .one(account);
                }));
```

The transaction scope is expressed directly in code. This is advantageous when dealing with self-invocation or when a specific pipeline segment needs a local transaction.

### 21.1. The Operator Does Not Require the Outer Method to Be Annotated

If `operator` is injected and the pipeline is properly returned, the method building the pipeline **does not need `@Transactional`** just to enclose that scope. Avoid arbitrarily nesting both the annotation and the operator without checking context reuse/nesting rules.

### 21.2. Nesting Transactions Does Not Mean Savepoints

If a service already has an active Couchbase transaction and then calls `operator.execute(...)`, verify your version's behavior: is the context reused, is a nested transaction disallowed, or is a new boundary unsupported?

Do not assume **nested transactions/savepoints** similar to certain RDBMS mechanisms. For multi-document invariants, prefer **one clear boundary** joined by all participating mutations.

## 22. Programmatic Operator vs. SDK Transaction Callback

The Couchbase Java SDK provides an alternative API path:

```java
cluster.transactions().run(ctx -> {
    TransactionGetResult a = ctx.get(collection, firstKey);
    TransactionGetResult b = ctx.get(collection, secondKey);

    JsonObject aBody = a.contentAsObject();
    JsonObject bBody = b.contentAsObject();

    ctx.replace(a, aBody.put("status", "SUSPENDED"));
    ctx.replace(b, bBody.put("status", "SUSPENDED"));
});
```

This example assumes appropriate SDK imports for `TransactionGetResult` and `JsonObject`, and `collection` pointing to the right keyspace.

Comparison:

| Criterion | `CouchbaseTransactionalOperator` | SDK `transactions().run(ctx -> ...)` |
| --- | --- | --- |
| API | Spring Data transaction integration | Couchbase Java SDK |
| Expression | Wraps reactive Publisher in `execute` | Callback using `ctx` |
| Entity mapping | Can use Spring Data converters via Template/Repository | SDK `JsonObject` does not auto-apply Spring Data mapping |
| Context management | Configured operator/manager | SDK transaction context |
| Async model | Reactor `Mono`/`Flux` | SDK offers imperative and reactive transaction APIs per version |
| Out-of-context SDK KV calls | Not implicitly protected | Never use raw calls outside `ctx` when atomicity is needed |
| SQL++ | Requires Spring Data/SDK support per version | Uses supported query API on `ctx` |
| Retries/ambiguous commits | Still must be handled | Still must be handled |

**Do not mix the two models randomly.** A raw `collection.upsert(...)` on a standalone SDK Collection does not automatically join `CouchbaseTransactionalOperator`. If specialized SDK features are required, consider a unified SDK transaction adapter for the entire use case.

## 23. Cancellation, Rollback, and Cleanup on Failure

Transaction metadata such as the **Active Transaction Record (ATR)** coordinates commit/abort and cleanup. If a process crashes or the network fails, the SDK/server has mechanisms to clean up incomplete states within supported scope.

Never manually delete ATR/metadata to "guarantee rollback." Instead:

- Configure metadata location and RBAC appropriately.
- Check timeouts, cleanup, and durability.
- Monitor transaction abort/retry/timeout counts.
- Safely record transaction IDs/business `transferId`s for reconciliation.
- Never promise that `cancel()` or a `timeout` return always means rollback is confirmed.

A transfer that failed before commit and a transfer that committed yet **lost its acknowledgment** require different handling. Classify **COMMITTED**, **REJECTED**, and **UNKNOWN** instead of mapping every exception to "not executed."

## 24. Integration Testing: Happy Path and Abort Between Two Writes

### 24.1. Fixture

Prepare a test Couchbase instance with:

```text
appdata.loyalty.accounts

account::tenant-a::A101 -> rewardPoints = 150, status = OPEN
account::tenant-a::A102 -> rewardPoints =  50, status = OPEN
```

Use the matching server, SDK, Spring Data, metadata RBAC, and collection configuration; reset fixtures before each test so tests remain isolated from one another.

### 24.2. Happy Path

```java
@Test
void transferShouldUpdateBothBalances() {
    TransferCommand command = new TransferCommand(
            "tenant-a",
            "account::tenant-a::A101",
            "account::tenant-a::A102",
            40);

    StepVerifier.create(transferService.transfer(command))
            .assertNext(receipt -> {
                assertEquals(110L, receipt.sourceBalance());
                assertEquals(90L, receipt.targetBalance());
            })
            .verifyComplete();

    Account source = blockingRepository.findById(
            "account::tenant-a::A101").orElseThrow();
    Account target = blockingRepository.findById(
            "account::tenant-a::A102").orElseThrow();

    assertEquals(110L, source.getRewardPoints());
    assertEquals(90L, target.getRewardPoints());
}
```

The test assumes JUnit 5 and Reactor Test `StepVerifier` imports, with `transferService`/`blockingRepository` configured on test Couchbase. Using an imperative repository to verify **after the publisher completes** is an observation technique; never call a blocking repository on an event loop.

### 24.3. Intentional Failure After the First Mutation

Create a test-only method using the same operator/template:

```java
public Mono<Void> subtractThenFailForTest(
        String sourceKey, long amount) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(sourceKey)
                    .switchIfEmpty(Mono.error(
                            new IllegalArgumentException(
                                    "Source does not exist")))
                    .flatMap(source -> {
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

`Mono.error(...)` is emitted **after the replace step completes in the pipeline**. If the operation joins the transaction properly, the transaction must abort rather than committing the source mutation as an independent write.

Test:

```java
@Test
void errorAfterFirstReplaceMustNotCommitPartialTransfer() {
    StepVerifier.create(
            transferService.subtractThenFailForTest(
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

This is a **crucial verification**: if source stays at 110 after the error, the transaction boundary, context, or operation support is not behaving as expected. Never expose this intentional abort path in public production APIs.

### 24.4. Why Test Outcomes Against Real Data?

A test asserting only:

```java
assertNotNull(couchbaseTransactionalOperator);
```

proves the bean exists; it **does not prove atomicity**. Similarly, tests mocking `ReactiveCouchbaseTemplate` only verify method-call flow, not that the cluster actually staged/committed/aborted properly.

An integration test against a server/SDK/keyspace representative of production is required.

## 25. Deep Testing for Reactive Lifecycle and Concurrency

Besides happy path and forced-abort, include these tests:

| Test Case | Goal |
| --- | --- |
| Build publisher only, do not subscribe | Confirm operations are not treated as executed |
| Subscribe once, await completion | Ensure results are published only after flow completes |
| Manually subscribe to a branch inside callback | Demonstrate the risk of operations escaping scope |
| Attach `retryWhen` to a non-idempotent transfer | Observe duplicate-processing risk, then fix with `transferId` |
| Cancel subscription while waiting | Classify cancellation and states needing reconciliation |
| Timeout right before/during commit | Do not assume rollback; reconcile via `transferId` |
| Two transactions deducting from same source concurrently | Conflicts/retries must keep source non-negative |
| Transaction with insert-only transfer record | Two requests with same `transferId` do not transfer twice |
| Reactive repository + template inside one operator | Verify shared transaction-aware infrastructure |
| Derived SQL++ query inside operator | Verify support, indexes, Query Service, and consistency |
| Wrong collection | Detect mismatch between `@Collection` mapping and SDK collection |
| Missing ATR/metadata permissions | Transaction fails diagnosably |
| TTL expiration between steps | Must not skew invariant, or has reconciliation mechanism |

Tests must use **recreatable data**, never forcing contention or changing metadata configuration in production.

## 26. Operations: Measuring the Right Transaction Phenomena

A transaction must be observed at both the application and Couchbase layers:

- **Latency**: total time from subscribe to completion/confirmed commit, p50/p95/p99.
- **Abort/conflict**: rate of transactions failing due to contention.
- **Retries**: callback retry counts and resent business request counts.
- **Ambiguous commits**: number of outcomes requiring reconciliation; never lump them into "rolled back."
- **Timeouts**: separate transaction, KV/query, HTTP gateway, and Reactor timeouts.
- **Transaction size**: read/write document counts per use case, fan-out, and hot keys.
- **Query plans**: SQL++ indexes, `EXPLAIN`, and scan cost.
- **Metadata/cleanup**: ATRs, permissions, abnormal states, and cleanup lag.
- **Idempotency effectiveness**: duplicate requests recognized without re-applying mutations.
- **TTL**: expiration of documents participating in invariants, especially quotas/reservations.

There is no single optimal latency or throughput figure across all clusters. Test with representative topology, networking, document sizes, and concurrency.

## 27. Common Error Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Importing `CouchbaseTransactionalOperator` fails to compile | Version/API package mismatch | Check dependencies and Spring Data Javadoc |
| Operator bean does not exist | Missing transaction infra config or different Boot version | Check `AbstractCouchbaseConfiguration`, bean factory |
| Operator present yet two mutations do not roll back together | Out-of-context or unsupported operation | Check wiring, forced-abort integration test |
| `Mono.when` writes partially | No transaction, or publishers outside scope | Use `execute` and sequential pipeline |
| `Flux.next()` returns result yet transaction behaves wrongly | Subscription cancelled after first element | Await completion; use right result type/contract |
| `subscribe()` inside callback | Subscription detached from scope | Return one composed Publisher |
| `onErrorResume` swallows error | Callback looks as if it succeeded | Propagate error/abort per API |
| `retryWhen` transfers points twice | Resubscribe repeats non-idempotent business logic | `transferId` and reconciliation |
| Client times out yet points changed | Commit succeeded, response was lost | `UNKNOWN` state and `transferId` lookup |
| `@Version` present yet two accounts go out of balance | Individual CAS does not create multi-document transaction | Place all mutations inside context |
| Status query hits index error | SQL++ missing index | `EXPLAIN`, Query/Index Service |
| SDK `upsert` does not roll back with operator | SDK call outside transaction context | Use supported transaction API |
| Entity and SDK use different keyspaces | Wrong bucket/scope/collection | Verify mapping and client factory |
| Callback sends email twice | Retry or resubscribe | Outbox/idempotency |
| Slow transactions | Large read/write set, contention, slow queries | Measure latency, shrink scope, optimize indexes |
| Transactions rejected even though CRUD works | Missing metadata/ATR permissions or unsupported version | Verify RBAC, server/SDK |

## 28. Hands-On Exercises

Prepare Spring Boot/WebFlux and test Couchbase with bucket `appdata`, scope `loyalty`, collection `accounts`, and two accounts at 150/50.

1. **Verify dependencies:** record exact Spring Boot, Spring Data Couchbase, Java SDK, and JDK versions; confirm `CouchbaseTransactionalOperator` API for your version.
2. **Verify infrastructure:** check transaction manager, operator bean, `ReactiveCouchbaseTemplate`, RBAC, and transaction metadata.
3. **Read one document:** invoke reactive `findById`, observing the difference between creating the publisher and subscribing.
4. **Wrap with operator:** write `operator.execute(...)` to read an account, change its status, and replace it.
5. **Two-account transfer:** build a flow reading source/target, checking tenant/points, and sequentially replacing both documents.
6. **Happy path:** verify 110/90 and total points 200.
7. **Forced abort:** emit an error after source replace and before target replace; verify 150/50 after abort.
8. **Wrong control case:** build a `Mono.when` publisher outside a transaction and analyze partial-write risk.
9. **Self-subscribe control case:** manually `subscribe()` to a mutation inside the callback and explain why it is unsafe.
10. **Error handling:** compare `doOnError` with `onErrorResume` swallowing an error after mutation.
11. **Resubscription:** attach `retryWhen` to a transfer, demonstrating the need for `transferId`/idempotency.
12. **Cancellation:** apply an outer `timeout`, and build a transaction status lookup path for uncertain outcomes.
13. **Reactive repository:** move some Template operations to Repository and verify transaction support with an integration test.
14. **SQL++:** add a derived query by tenant/status, create an index, and verify behavior inside a transaction.
15. **Multiple collections:** extend with a transfer record in `loyalty.transfers`, checking permissions and atomicity.
16. **Concurrency:** run two competing requests deducting source points, ensuring the invariant is never violated in final outcomes.
17. **Observability:** track counts for commits, aborts, retries, conflicts, timeouts, and `UNKNOWN` outcomes.

Run exercises only on a test cluster with recreatable data. Never manually delete ATRs, inject high-load faults, or alter timeouts/durability in production.

## 29. Self-Assessment Questions

1. What problem do programmatic transactions solve compared to `@Transactional` on a service?
2. How does `CouchbaseTransactionalOperator` differ from Spring's generic reactive operator?
3. Why must you verify that the operator and template share the same transaction-aware infrastructure?
4. How does `execute(status -> publisher)` express a transaction boundary?
5. Why does merely creating a `Mono<...>` not mean mutations have executed?
6. Why should you not call `subscribe()` manually on an operation inside the callback?
7. How do `flatMap` and `then` help express operation order inside a transaction?
8. Why can `Flux.next()` be inappropriate when awaiting transaction completion?
9. When a Publisher emits an error between two mutations, what must be verified via integration test?
10. Why can `onErrorResume` returning a success value after a write error be dangerous?
11. Does subscription cancellation from an HTTP client disconnect prove transaction rollback?
12. What risk does `retryWhen` introduce for a points transfer command lacking an idempotency key?
13. Why should email/Kafka side effects not sit inside a retryable callback?
14. What does `@Version Long` protect, and does it replace multi-document transactions?
15. Does the transaction operator automatically create SQL++ indexes?
16. How do you protect a predicate-based quota when two requests simultaneously observe count 99?
17. Can the transaction operator commit across Couchbase and PostgreSQL together?
18. Why is Repository `saveAll` not automatically a transaction?
19. When should a use case move from the operator to an SDK transaction callback?
20. How does a test checking only that the operator bean exists differ from a forced-abort test?
21. How should ambiguous commits be handled using `transferId`?
22. Which metrics help distinguish internal retries from resent business requests?

## 30. Key Takeaways

**`CouchbaseTransactionalOperator` is the programmatic way to define a transaction scope for supported Couchbase Publishers.** It is useful when you want explicit boundary control inside a reactive pipeline, but it only works when templates/repositories, transaction manager, Couchbase SDK, and all operations use the right context.

Remember four principles:

1. **Protect the invariant:** every mutation that must commit together belongs inside the operator-managed scope.
2. **Respect the Reactor lifecycle:** publishers must be subscribed to and allowed to complete; do not manually subscribe side branches, cut short with `next()`, or treat cancellation as rollback.
3. **Design safe retries:** callback retries, `retryWhen`, and client retries are distinct layers; use `transferId`, idempotency, outbox, and reconciliation for ambiguous commits.
4. **Test on real data:** forced-abort after the first mutation, concurrent conflicts, wrong keyspaces, SQL++/indexes, and permissions/ATR are what prove business guarantees.

Repositories, Templates, SQL++, and CAS each still have their own roles. **Transactions do not come from an API name, but from a properly configured, used, and verified transaction context.**
