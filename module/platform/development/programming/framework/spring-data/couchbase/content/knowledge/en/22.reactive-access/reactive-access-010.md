# Reactive Transactions and Lifecycle-Scoped Context Propagation

In **SPRING_DATA_COUCHBASE**, a business workflow can span multiple asynchronous operations: reading a document, checking tenant permissions, updating state, writing history, and emitting results to WebFlux. Because `Mono`/`Flux` can hop across multiple threads and schedulers without staying on a single fixed thread, **lifecycle-scoped context propagation** is essential. If the second operation executes outside the transaction context, or if a service calls `subscribe()` and spawns a separate subscription, code that looks "inside a transaction" can still write partial data.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_COUCHBASE** module. The scope covers building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, and SQL++; understanding buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to balance performance, consistency, and operability. This lesson focuses on **the lifecycle of a transaction**, **composing publishers so every operation participates in the right context**, **differences between Reactor Context and transaction attempt context**, and **handling rollbacks, retries, timeouts, and cancellations without overclaiming guarantees**.

> **Foundational principle:** `flatMap`, `then`, `Mono.when`, and `concatMap` only establish **relationships between publishers**; they do not open a Couchbase transaction. To place operations inside the same transaction, use a **transaction API/transaction manager genuinely compatible with your running Spring Data Couchbase and SDK versions**, pass the attempt context properly, never split off separate subscriptions, and conclude commit only when the transaction boundary confirms it.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish *reactive composition*, optimistic locking via CAS, and multi-document transactions.
2. Describe the phases **start → execute attempt → commit/rollback or unknown outcome → cleanup**.
3. Explain why reactive transaction context cannot rely solely on `ThreadLocal` in Reactor applications.
4. Use `Context`, `ContextView`, `contextWrite`, and `deferContextual` to pass subscription-scoped application metadata.
5. Distinguish **Reactor Context**, **Spring reactive transaction context** (when a compatible transaction manager exists), and **Couchbase SDK transaction attempt context**.
6. Structure transaction callbacks so every KV/SQL++ operation goes through a transaction-aware interface.
7. Avoid `subscribe()`, `block()`, orphaned async callbacks, or helpers opening unintended nested transactions.
8. Understand the role of `@Transactional`/`TransactionalOperator` **only when** a compatible `ReactiveTransactionManager` is configured and operations bind to the same resource.
9. Handle CAS conflicts, bounded retries, callback re-executions, timeouts/cancellations, and unknown commit states.
10. Avoid accidentally executing external non-database side effects multiple times inside transaction callbacks.
11. Verify scan consistency, indexes, and SQL++ queries when reading inside or outside transactions.
12. Write `StepVerifier` and integration tests verifying actual backend state after commit, abort, conflict, and cancellation.

## 2. Why Are Transactions Needed? Two-Document Consistency Example

Suppose a CRM system requires:

> Transfer 50 loyalty points from account A to B while recording a transfer ledger document. Deducting points from A without crediting B must never occur.

A non-transactional implementation:

```java
Mono<Void> transfer = accountRepository.findById(fromId)
    .flatMap(from -> {
        from.setPoints(from.getPoints() - 50);
        return accountRepository.save(from);
    })
    .then(accountRepository.findById(toId))
    .flatMap(to -> {
        to.setPoints(to.getPoints() + 50);
        return accountRepository.save(to);
    })
    .then();
```

This is an **anti-pattern for atomicity requirements**; it also lacks balance checks, tenant checks, ID validation, and auditing. More importantly: if the first write succeeds and the second fails, chaining with `then` does not roll back the first write.

### 2.1. Reactive Composition Guarantees Signal Order Only

| Mechanism | Primary guarantee | What it does **not** guarantee |
| --- | --- | --- |
| `flatMap` | Chains next publisher after previous step emits. | Atomicity across multiple Couchbase documents. |
| `then` | Waits for normal completion before subscribing next. | Rolling back earlier source if later source errors. |
| `Mono.when` | Coordinates completion of multiple sources, possibly concurrently. | A shared transaction. |
| `concatMap` | Processes inners sequentially within one subscription. | Locking data across requests/workers. |
| CAS/`@Version` | Detects update conflicts on **one document** when using the right API. | All-or-nothing across three documents. |
| Couchbase transaction API | Coordinates participating mutations under the transaction protocol. | Automatically covering systems outside Couchbase. |

**Publisher ordering does not equal data atomicity.** This is the single most critical distinction before choosing transactions.

### 2.2. When Are Transactions Necessary?

A transaction can fit when:

- A point transfer must atomically update **two account documents** and a **ledger document**.
- An order status change must commit together with reservation/inventory within a supported transaction scope.
- Multiple documents must uphold a shared invariant on commit.
- A state transition must not leave half-written data on ordinary failures.

Transactions are **not** automatically best for every CRUD operation. When modifying a single document, CAS and conditional mutations are usually lighter and simpler. When sending emails or calling external payment services, Couchbase transactions cannot automatically make those external services atomic with database writes.

## 3. Illustrative Data Model

Suppose bucket `app`, scope `crm` has two collections: `accounts` and `point_transfers`. Names are illustrative; configure real namespaces in your app.

Account document:

```json
{
  "tenant_id": "tenant-a",
  "account_code": "A001",
  "status": "ACTIVE",
  "points": 500
}
```

Ledger document:

```json
{
  "tenant_id": "tenant-a",
  "transfer_id": "tr-2026-001",
  "from_account": "A001",
  "to_account": "A002",
  "amount": 50,
  "status": "COMPLETED"
}
```

Document IDs may be `account::tenant-a::A001` and `transfer::tenant-a::tr-2026-001`. IDs are KV metadata and do not have to appear as JSON `id`.

### 3.1. Spring Data Couchbase Entity

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("accounts")
public class LoyaltyAccount {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("account_code")
    private String accountCode;

    @Field
    private String status;

    @Field
    private Long points;

    @Version
    private Long version;

    protected LoyaltyAccount() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public Long getPoints() { return points; }

    public void setPoints(Long points) {
        this.points = points;
    }
}
```

`@Field` specifies mapping between Java properties and JSON; `@Id` maps document ID. `@Version` relates to optimistic locking/CAS in Spring Data Couchbase for your **exact release and mutation path**, without creating transactions or an arbitrary JSON `version` field.

Repository:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface LoyaltyAccountRepository
        extends ReactiveCouchbaseRepository<LoyaltyAccount, String> {
}
```

**Important note:** The repository above is a standard reactive API. Declaring it **does not prove** every repository method automatically joins a **Couchbase SDK transaction callback**. When transactions run through the SDK, use operations supported by the attempt context; when using a Spring transaction manager, verify the manager and repository/template genuinely bind to the same transaction.

## 4. Lifecycle of a Reactive Transaction

A design-level view:

```mermaid
flowchart TD
    A[Subscriber starts workflow] --> B[Transaction runner creates attempt/context]
    B --> C[Read and validate invariants]
    C --> D[Execute operations via transaction-aware API]
    D --> E{Attempt failed?}
    E -- No --> F[Commit per transaction protocol]
    F --> G{Commit outcome?}
    G -- Confirmed --> H[Emit success to caller]
    G -- Unknown --> I[Reconcile idempotency / state]
    E -- Yes --> J[Abort/rollback attempt per API]
    J --> K{Transaction retry policy allows?}
    K -- Yes --> B
    K -- No --> L[Emit error to caller]
```

This diagram is a **conceptual model**, not a literal state machine or callback naming guaranteed by an SDK. Depending on API and error, the transaction engine may perform internal retries or return states needing recovery.

A valid transaction requires:

1. **Boundaries** defining when it starts and ends.
2. **Context** propagated to every participating operation.
3. **Authorization and invariant checks** inside the right attempt scope.
4. **Commit/abort semantics** from a real transaction API, never inferred from an inner operation's `onComplete`.
5. **Cleanup** on completion, error, cancellation, or process shutdown.
6. **Idempotency** for callback retries and unknown final outcomes.

## 5. A Major Pitfall: Reactive Has No Fixed "Transaction Thread"

In imperative systems, many transaction managers pass state via `ThreadLocal` because operations execute on the same thread within a synchronous call stack.

In Reactor, operators can switch execution threads:

```java
Mono<LoyaltyAccount> result = repository.findById(id)
    .publishOn(reactor.core.scheduler.Schedulers.parallel())
    .map(account -> {
        // A value-processing step that may run on another scheduler.
        return account;
    });
```

**Do not** rely on an application-managed `ThreadLocal<Transaction>` expecting async callbacks to see the same value. Context-to-ThreadLocal bridges exist, yet require explicit configuration and scoping and never activate automatically just by using `publishOn`.

In Spring reactive transaction infrastructure, **Reactor subscriber context** is the primary mechanism for attaching transaction state of a matching `ReactiveTransactionManager` when configured. Meanwhile, Couchbase SDK transaction APIs provide an **explicit attempt context** that must be passed to the right operations.

### 5.1. Three Contexts That Must Not Be Conflated

| Context type | What is it for? | Does it open a Couchbase transaction automatically? |
| --- | --- | --- |
| **Reactor `Context`** | Subscription-scoped data: correlation IDs, metadata, framework-attached state. | **No.** |
| **Spring reactive transaction context** | Transaction state managed by Spring's transaction infrastructure with a compatible `ReactiveTransactionManager`. | Only with a supported manager and resource integration. |
| **Couchbase SDK transaction attempt context** | Executes KV/SQL++ operations participating in one Couchbase transaction attempt. | Part of the real transaction API, provided operations use that context. |
| **Security context** | Principal/permissions within a reactive request. | **No.** |
| **Trace/MDC context** | Attaching request/trace IDs to logs/traces. | **No.** |

Adding a `"tx"` key to Reactor Context yourself **does not make `repository.save()` transactional**. Context data only matters if a transaction-aware component reads and acts on it.

## 6. Reactor Context Basics: `contextWrite` and `deferContextual`

Reactor `Context` holds data attached to a **subscription**, read via `ContextView`. It differs from globals and `ThreadLocal`.

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> action = Mono.deferContextual(ctx -> {
    String requestId = ctx.get("requestId");
    return Mono.just("request=" + requestId);
});

Mono<String> result = action.contextWrite(
    Context.of("requestId", "req-123")
);
```

When subscribed, `result` emits `"request=req-123"`. `deferContextual` reads context **at subscription time**, not as a ThreadLocal snapshot at assembly time.

### 6.1. `contextWrite` Position Is Scoped

`contextWrite` affects the context observed by **operators upstream of that position** within that subscription chain:

```java
Mono<String> operation = Mono.deferContextual(ctx ->
    Mono.just(ctx.<String>get("requestId"))
);

Mono<String> withContext = operation
    .map(value -> "observed:" + value)
    .contextWrite(Context.of("requestId", "req-456"));
```

Because `contextWrite` sits downstream of `deferContextual`, upstream operators can read the key. If you place context on an unrelated publisher branch or subscribe a separate independent publisher, **never assume** context flows across automatically.

### 6.2. Never Use String Keys for Authorization When Security Mechanisms Exist

`"requestId"` is fine for learning. For tenants and principals, rely on **Spring Security reactive context** or a trusted authentication layer—never let clients pass an arbitrary `"tenant"` key and treat it as authorization.

An explicit helper can look like:

```java
public Mono<String> currentRequestId() {
    return Mono.deferContextual(ctx -> {
        if (!ctx.hasKey("requestId")) {
            return Mono.error(new IllegalStateException(
                "Missing request correlation ID"
            ));
        }
        return Mono.just(ctx.<String>get("requestId"));
    });
}
```

When a required key is missing, **fail explicitly** rather than silently assigning a default tenant or new transaction. For non-sensitive correlation IDs, an app may generate a fallback ID, yet never do the same for security contexts.

### 6.3. Context Is Per-Subscription Data, Not Long-Lived Resource Storage

Never store passwords, raw tokens, or short-lived transaction attempt objects in caches/global static maps expecting safety. Reactor Context can carry **object references**, yet it does not manage transaction lifecycles or make an object safe across subscriptions.

## 7. Propagating Context Through `flatMap`, `then`, and Schedulers

A workflow composed within one subscription:

```java
Mono<String> workflow = currentRequestId()
    .flatMap(id -> repository.findById(documentId)
        .map(account -> id + ":" + account.getId())
    )
    .contextWrite(Context.of("requestId", "req-789"));
```

All publishers **returned and composed** via `flatMap` belong to the shared pipeline; Reactor propagates subscriber Context across compatible operators. This does not create a Couchbase transaction, yet carries subscription metadata to helpers that need it.

### 7.1. `publishOn`/`subscribeOn` and Context

`publishOn`/`subscribeOn` can switch threads/schedulers, while **Reactor Context** stays attached to the subscription rather than a fixed thread. Thus code reading via `deferContextual` still sees context in properly composed pipelines. By contrast, code reading arbitrary `ThreadLocal`/MDC values **is not guaranteed** to see earlier values after thread hops.

### 7.2. Never Use ThreadLocal to Check Transactions

Wrong:

```java
// Anti-pattern: relies on a custom ThreadLocal.
String txId = customTransactionThreadLocal.get();
```

In a scheduled Reactor pipeline, `txId` can be null or belong to another request if misdesigned. When using Spring transaction infrastructure, inspect state via the official framework API; when using SDK transaction callbacks, use the callback's attempt context directly.

### 7.3. Each Subscription Is Its Own Lifecycle

If the same `Mono` is subscribed twice, cold upstream operations can run **twice**. Context is also established separately per subscription. Never keep a transaction attempt context to reuse on a second subscription.

## 8. Security Context: Tenant Must Come from a Trusted Source

A transaction can update multiple accounts; without tenant checks, data can transfer across tenants inside an otherwise atomic transaction.

In apps using Spring Security reactive, access security context via its reactive API:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> principalName =
    ReactiveSecurityContextHolder.getContext()
        .map(securityContext ->
            securityContext.getAuthentication().getName()
        );
```

This only reads the **principal name**; it does not assert that it is the tenant. The app must map/verify the tenant from authenticated claims/identity and enforce RBAC/ABAC per policy.

Inside a transaction:

1. Extract trusted tenant at the request boundary or authenticated context.
2. Determine authorized document IDs/keyspaces.
3. Read documents via the transaction-aware API.
4. Verify tenant and status **where the transaction enforces invariants**.
5. Write only after checks pass; never trust client-supplied tenants.

A document ID containing a tenant prefix helps key partitioning, yet **an ID string alone is not proof of authorization**.

## 9. Which Transaction API Is Actually Used?

Two approaches must be distinguished in Spring apps:

**Approach A — Couchbase SDK transaction API:** the transaction runner manages callbacks/attempt contexts; operations must use **APIs bound to that attempt context**, never mixing arbitrary repository/SDK calls alongside them.

**Approach B — Spring reactive transaction infrastructure:** a genuinely resource-compatible `ReactiveTransactionManager`, paired with `TransactionalOperator` or `@Transactional` on publisher-returning methods, managing transactions via Reactor context.

**Never assume Approach B exists or covers Couchbase across every Spring Data Couchbase release.** Spring has generic transaction infrastructure; actual support depends on Couchbase integration, dependencies, and configuration. If the app only has Couchbase SDK transactions, use **Approach A or an explicit adapter**, never sprinkling `@Transactional` like magic dust.

### 9.1. Questions to Verify on Your Running Release

- Which Spring Data Couchbase version is used?
- Which Couchbase Java SDK/transactions version is used?
- Which API starts transactions, supplies attempt context, and signals commit?
- Which KV/SQL++ operations are supported inside an attempt?
- Is a real reactive transaction manager configured?
- Do repository/template operations actually join that manager?
- Do transactional queries use the right query context/collection?
- How many times and under which failures can the transaction callback retry?
- How are timeouts/cancellations mid-commit reported and recovered?
- Which collections/keyspaces may participate per version/server config?

Without concrete answers, the solution remains an **intended design**, not a verified transaction.

## 10. SDK Transaction Callbacks Must Keep Context Inside the Callback

Conceptual pattern of a transaction runner:

```text
transactions.run(attempt -> {
    // Only operate through transaction-aware APIs accepting this attempt.
    // Every Publisher must be RETURNED from the callback.
    return attempt.get(accountCollection, fromId)
        .flatMap(fromDoc -> attempt.get(accountCollection, toId)
            .flatMap(toDoc -> {
                validateAndCompute(...);
                return attempt.replace(fromDoc, updatedFrom)
                    .then(attempt.replace(toDoc, updatedTo))
                    .then(attempt.insert(ledgerCollection, transferId, ledger));
            }));
});
```

This is **structural pseudocode**, not compilable Java API: exact signatures of `transactions.run`, collection arguments, transaction document types, operations, and query calls **depend on your Couchbase SDK release**. Consult your version's transaction reference before implementing.

**Key takeaways:**

- The transaction runner creates a fresh **attempt context** per its lifecycle.
- `get`/`replace`/`insert` inside the attempt use that exact context.
- The callback **returns** a publisher representing **all** work.
- Never construct and abandon publishers; never call `subscribe()`; never run non-transactional KV writes mid-attempt assuming they join the transaction.
- The transaction engine decides commit/retry/abort via its protocol, not via the app's `then()`.

### 10.1. Never Store Attempt Context in a Singleton

Broken lifecycle:

```java
// Anti-pattern: transaction context retained outside the callback.
this.currentAttempt = attempt;
return Mono.empty();
```

An attempt can commit/abort and terminate; its object is not a long-lived resource. Singletons get overwritten by overlapping requests, causing later requests to touch stale contexts or another tenant's context. Pass context strictly within **callback scope** or lifecycle-safe adapters.

## 11. Structuring Code with a Transaction-Aware Gateway

To decouple business logic from SDK syntax, define an **application port** whose implementation enforces transaction-aware APIs.

```java
package example.crm;

import java.util.function.Function;
import reactor.core.publisher.Mono;

// Application-defined interface, NOT a Spring Data API.
public interface CustomerTransactionGateway {

    <T> Mono<T> execute(
        Function<CustomerAttempt, Mono<T>> work
    );

    interface CustomerAttempt {
        Mono<LoyaltyAccount> getAccount(String documentId);

        Mono<Void> replaceAccount(LoyaltyAccount account);

        Mono<Void> insertLedger(TransferLedger ledger);
    }
}
```

`TransferLedger` is a domain DTO/document to be defined by the project. This is an **illustrative port**: its implementation maps operations to transaction-aware KV/SQL++ calls in the right context and ensures the transaction completes only after SDK commit confirmation.

### 11.1. Point Transfer Service Using a Consistent Context

```java
import reactor.core.publisher.Mono;

public Mono<Void> transferPoints(
        String authenticatedTenant,
        String fromId,
        String toId,
        long amount,
        String transferId) {

    if (amount <= 0 || fromId.equals(toId)) {
        return Mono.error(new IllegalArgumentException(
            "Invalid transfer"
        ));
    }

    return transactionGateway.execute(tx ->
        tx.getAccount(fromId)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Source missing")
            ))
            .flatMap(from -> tx.getAccount(toId)
                .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Target missing")
                ))
                .flatMap(to -> {
                    if (!authenticatedTenant.equals(from.getTenantId())
                            || !authenticatedTenant.equals(to.getTenantId())) {
                        return Mono.error(new SecurityException(
                            "Account does not belong to tenant"
                        ));
                    }
                    if (!"ACTIVE".equals(from.getStatus())
                            || !"ACTIVE".equals(to.getStatus())) {
                        return Mono.error(new IllegalStateException(
                            "Account is not active"
                        ));
                    }
                    if (from.getPoints() == null
                            || to.getPoints() == null
                            || from.getPoints() < amount) {
                        return Mono.error(new IllegalStateException(
                            "Invalid balance"
                        ));
                    }

                    long targetPoints;
                    try {
                        targetPoints = Math.addExact(
                            to.getPoints(), amount
                        );
                    } catch (ArithmeticException overflow) {
                        return Mono.error(overflow);
                    }

                    from.setPoints(from.getPoints() - amount);
                    to.setPoints(targetPoints);

                    TransferLedger ledger = TransferLedger.completed(
                        transferId, authenticatedTenant,
                        fromId, toId, amount
                    );

                    return tx.replaceAccount(from)
                        .then(tx.replaceAccount(to))
                        .then(tx.insertLedger(ledger));
                })
            )
    );
}
```

Here `transactionGateway` is an injected service field and `TransferLedger.completed` is an **application-implemented** factory. The snippet shows business flow, **not full production readiness**: you still need deterministic ledger IDs, idempotency, duplicate transfer ID handling, transaction-boundary authorization, timeouts, and integration tests.

**Critical condition:** All three writes must be executed by `CustomerAttempt`'s implementation **within the same attempt**. If `replaceAccount` secretly calls plain `repository.save`, the intended transaction breaks.

### 11.2. Why Does a Port Clarify Boundaries?

Methods on `CustomerAttempt` exist only while the callback runs. Service authors immediately see "this is a transaction-aware operation" instead of mixing repository and SDK calls without knowing which ones carry context.

The port also enables unit testing with a fake attempt, though **fake tests only verify orchestration**. Real integration tests against the SDK and cluster are still mandatory to verify backend transaction behavior.

## 12. `@Transactional` and `TransactionalOperator`: When Are They Valid?

Spring Framework provides `@Transactional` and `TransactionalOperator` for reactive models. However, annotations and utilities do not automatically add transaction support for arbitrary databases/drivers.

### 12.1. Valid Only with a Compatible Manager

```java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

// Assumes a configured ReactiveTransactionManager that genuinely
// supports the operations of the resource used here.
Mono<Void> transactional = stepsUsingManagedResource()
    .as(transactionalOperator::transactional);
```

`stepsUsingManagedResource` and `transactionalOperator` are application components. This shows **where the Reactor boundary sits**, not a claim that `ReactiveCouchbaseRepository` in any arbitrary version participates automatically.

### 12.2. Annotated Pattern Also Has Preconditions

```java
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Transactional
public Mono<Void> updateBusinessState(String id) {
    return stepsUsingManagedResource(id);
}
```

Use only when:

1. A compatible reactive transaction manager exists and is configured.
2. Inner operations belong to the resource managed by that manager.
3. Calls go through the proper proxy/aspect rather than bypassing interception.
4. The composed `Publisher` is returned without calling `subscribe()` or `block()` inside.
5. Commit/rollback/cancel semantics of the resource have been verified.

If transactions are managed only through the **Couchbase SDK callback API**, calling `repository.save()` inside a `@Transactional` method **must not be assumed** to share a transaction. This is a prime place for "illusory transactions" when migrating from JPA to reactive Couchbase.

### 12.3. Self-Invocation Can Bypass Proxies

With Spring AOP/proxy transactions, calling `this.someTransactionalMethod()` inside the same bean can bypass interception depending on proxy configuration. An annotation on a helper is not proof a transaction started. Verify at runtime rather than relying solely on reading annotations.

## 13. Passing Context to Helpers: Compose Instead of Subscribing Yourself

Wrong:

```java
public Mono<Void> wrongWorkflow(String id) {
    Mono<Void> audit = auditRepository.save(
        new AuditRecord(id)
    ).then();

    audit.subscribe();  // Independent subscription, likely outside transaction.
    return repository.findById(id).then();
}
```

`AuditRecord`/`auditRepository` are illustrative components. Here audit and lookup run as **two separate subscriptions**; a transaction boundary around the returned publisher does not govern the audit subscription.

Proper publisher composition:

```java
public Mono<Void> composedWorkflow(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Missing document")
        ))
        .flatMap(customer ->
            auditRepository.save(new AuditRecord(id)).then()
        )
        .then();
}
```

Still, this snippet **only demonstrates composition**. To place both read and audit inside one transaction, use a transaction-aware API or manager proven to enlist both operations. Never confuse "no extra `subscribe()`" with "transactional."

### 13.1. `Mono.when` Creates Concurrency, Not Shared Transaction Context

```java
Mono<Void> both = Mono.when(
    repository.save(first),
    repository.save(second)
);
```

Both publishers can run concurrently. If one fails, the other may already have committed; `when` does not roll back. Inside a transaction callback, also never assume the transaction attempt API allows unbounded concurrent calls; that **depends on the SDK transaction contract**.

### 13.2. Every Step Must Be Returned or Composed

Another mistake:

```java
// Anti-pattern: creates audit Mono and discards it.
return tx.replaceAccount(account)
    .doOnSuccess(v -> auditService.recordChange(account.getId()));
```

If `auditService.recordChange` returns `Mono<Void>` without being subscribed/composed, the audit **is not guaranteed to run**. Outside transactions, side effects risk being silently dropped. Use `then`/`flatMap` with the right API and keep audits inside the proper transaction boundary when required.

## 14. Context Breaks When Opening Subscriptions Outside the Lifecycle

One of the most dangerous bugs:

```java
return txGateway.execute(tx -> {
    tx.replaceAccount(account).subscribe(); // Never do this.
    return Mono.empty();                    // Runner thinks work is done.
});
```

The transaction callback returns `Mono.empty()` immediately; the runner thinks the attempt finished and starts committing while the detached mutation runs asynchronously, possibly against an expired context.

The fix is **not** "add `subscribeOn` to the mutation." The fix is **returning the mutation publisher**:

```java
return txGateway.execute(tx ->
    tx.replaceAccount(account)
);
```

With additional steps:

```java
return txGateway.execute(tx ->
    tx.replaceAccount(account)
        .then(tx.insertLedger(ledger))
);
```

`txGateway`/`ledger` are illustrative adapters and data. Both calls must still execute through the exact attempt context.

### 14.1. `block()` Also Breaks the Reactive Model

```java
// Anti-pattern: blocks thread and runs transaction imperatively.
txGateway.execute(tx -> tx.replaceAccount(account)).block();
```

In WebFlux/event loops, `block()` stalls or throws and complicates cancellation/context management. Return `Mono`/`Flux` to the caller; if integrating a blocking API, isolate it explicitly with clear bounds and transaction boundaries rather than mixing blocking calls into reactive transactions.

## 15. Inside an Attempt, Avoid Parallelizing Dependent Operations

Ordering-unsafe example:

```java
Mono<Void> mutations = Mono.when(
    tx.replaceAccount(from),
    tx.replaceAccount(to),
    tx.insertLedger(ledger)
);
```

Even when three steps touch separate documents, whether the transaction attempt API supports running these operations **in parallel** and enforcing invariants properly must be verified for your SDK release. Never use `Mono.when` just to "speed up transactions" without checking attempt rules.

For causally related steps, explicit chaining is safer to review:

```java
Mono<Void> mutations = tx.replaceAccount(from)
    .then(tx.replaceAccount(to))
    .then(tx.insertLedger(ledger));
```

Still, **chaining does not create a transaction**: this is valid only when `tx` is a real transactional attempt interface. With non-transactional operations, a later failure leaves earlier writes behind.

### 15.1. `flatMap`/`concatMap` and Same-Document Updates

`Flux.flatMap` runs inners concurrently, risking CAS conflicts when multiple events target the same document. `concatMap` serializes within **one pipeline**, yet does not order across multiple HTTP requests or app instances. To protect invariants across workers, use key partitioning/transactions/CAS and idempotency.

## 16. Transaction Retries Differ from Single-Query Retries

A transaction runner may automatically retry **attempts** on certain transient/conflict failures depending on SDK/version. The transaction callback can therefore execute **more than once**.

```text
Transaction run
   attempt #1 -> conflict -> abort/retry
   attempt #2 -> success -> commit
```

This carries major consequences for side effects.

### 16.1. Callbacks Must Be Safe to Re-Execute

**Never** place inside a transaction callback:

- Sending confirmation emails directly.
- Calling external payment APIs without idempotency.
- Publishing broker messages without a transaction/outbox.
- Incrementing an in-memory counter used to pick IDs.
- Logging "transfer succeeded" as a final business event before commit.
- Reading volatile external sources assuming retries see the same values.

Couchbase reads, validations, and mutations inside the attempt can retry per protocol; side effects outside Couchbase **do not roll back** when an attempt retries.

### 16.2. Move Side Effects After Commit or Use an Outbox

When notifications must fire once a transfer commits, two patterns work:

1. **Outbox document** written inside the same Couchbase transaction (where supported), read by an independent worker publishing events idempotently.
2. After the transaction **confirms commit**, publish events idempotently with recovery if the app crashes between commit and publish.

No Couchbase transaction makes an external email/HTTP/broker call atomic simply by placing it inside the callback.

### 16.3. Never Wrap Transaction Runners Blindly in `retryWhen`

```java
// Anti-pattern without understanding the runner's built-in retries.
txGateway.execute(tx -> businessSteps(tx))
    .retryWhen(Retry.max(10));
```

This can repeat **the entire transaction** after an ambiguous outcome, not just retry one internal attempt. If the earlier run already committed and only the response was lost, retrying can apply business effects twice. Rely on the SDK's transaction retry protocol and **request-ID idempotency**.

## 17. Idempotency: Protecting Against Transaction Retries and Lost Responses

Suppose a transfer has `transferId = tr-2026-001`. Never generate a new ID on **each retry attempt**. Keep one stable transfer ID for the same business request.

A rule:

```text
request idempotency key: tr-2026-001
  -> if ledger for this key is already CONFIRMED:
         return prior result or completed status
  -> if not yet present:
         transaction: check invariants, update accounts, insert ledger
  -> if outcome UNKNOWN:
         reconcile state by transferId before re-executing
```

Depending on transaction version and schema, an insert-only ledger with a deterministic document ID can detect duplicates; yet **a duplicate ID alone does not prove it came from the same business request**. Compare stored tenant, source/target, amount, and request fingerprint.

### 17.1. Conflict Retries Differ from Unknown-Outcome Retries

| Scenario | What can be done? |
| --- | --- |
| Attempt aborted by transaction engine on conflict | Runner may retry per protocol. |
| Validation/business rule failed | Do not retry if inputs/state cannot succeed. |
| Timeout while commit outcome is unknown | Mark unknown; reconcile via transfer ID. |
| Duplicate ledger ID | Verify whether it matches the prior request; do not assume success blindly. |
| Customer changed tenant/permissions/status | Re-verify per policy. |

Idempotency and transactions serve complementary roles: transactions protect invariants across participating resources, while idempotency protects **a business request** from running twice.

## 18. Timeouts and Deadlines at the Right Lifecycle Points

A transaction flow may include:

```text
HTTP request
  -> authentication/authorization
  -> wait for admission slot
  -> transaction attempt(s)
  -> commit confirmation
  -> map response
```

If the whole request has a 3-second SLA while the transaction callback retries repeatedly without an overall deadline, the client can time out before the transaction engine finishes reporting.

### 18.1. `Mono.timeout` Is Only a Subscriber Deadline

```java
Mono<Void> result = txGateway.execute(tx ->
        tx.replaceAccount(account)
    )
    .timeout(java.time.Duration.ofSeconds(3));
```

When the deadline expires, Reactor emits a timeout error and cancels upstream. Yet **never conclude** the transaction aborted/rolled back on the Server. The transaction API has its own expiry/timeout and recovery mechanisms; configure and verify them on your real version.

### 18.2. Overall Deadlines and Retry Budgets

A policy should bound:

- Admission wait time.
- Total time for the transaction runner and attempts.
- Number of retries supported by the transaction API.
- Time reserved for commit confirmation and response serialization.
- Behavior on client disconnect.
- Reconciliation for unknown transaction outcomes.

Never stack `timeout(3s)` across sequential steps expecting the overall SLA to stay 3 seconds.

### 18.3. `Flux.timeout` Can Act as a Gap Timeout

In common `Flux.timeout(Duration)` overloads, timeout checks wait time until item one and gaps between items. A steady Flux can run past the threshold in total time. For transactions, configure **expiry/deadlines on the transaction runner and overall request**, not just an operator gap timeout.

## 19. Cancellation While a Transaction Is In Flight

A WebFlux client can disconnect while a transaction is preparing to commit.

```text
T0: Transaction runner starts attempt
T1: Mutations staged/executed via context
T2: Caller disconnects -> Reactor cancels
T3: Transaction subsystem handles cancellation per API
T4: Commit may not have started, may be in flight, or may have succeeded
T5: App may never receive final outcome
```

A proper transaction manager/runner may run cleanup/rollback on cancel, yet **never infer from `doFinally(CANCEL)` that the backend confirmed rollback**. If cancellation races after commit, data may have changed.

### 19.1. Never Hand Off an Attempt Context to an Independent Job

```java
// Anti-pattern: subscribing inside a transaction callback.
return txGateway.execute(tx -> {
    tx.replaceAccount(account).subscribe();
    return Mono.empty();
});
```

Once the callback returns, the attempt context may become invalid. If a job must survive HTTP disconnects, create a **job record** and let a worker start a **new transaction** with the same idempotency key rather than passing an old attempt context across threads/background jobs.

### 19.2. Distinguish Three Termination Types

| Observation | What you can conclude | What you cannot conclude |
| --- | --- | --- |
| Subscriber sees `CANCEL` | Caller stopped waiting. | Server rolled back cleanly. |
| Transaction runner reports commit success | Per API contract, commit is confirmed. | External non-DB events also succeeded. |
| Transaction runner reports timeout/unknown | Caller lacks final confirmation. | Data definitely did not commit. |

For financial or loyalty-point flows, reconcile unknown states by business ID rather than retrying blindly.

## 20. Cleanup and Resource Lifecycles

A transaction runner manages its own resources. Applications must avoid two opposite mistakes:

1. **Failing to clean up** temporary resources on exception/cancel.
2. **Cleaning up shared resources** after each request.

### 20.1. `doFinally` for Metrics or Permits, Not Commit/Rollback

```java
Mono<Void> tracked = txGateway.execute(tx ->
        tx.replaceAccount(account)
    )
    .doFinally(signal ->
        metrics.recordTransactionSubscriberSignal(signal)
    );
```

`metrics` is an application helper. `ON_COMPLETE`, `ON_ERROR`, and `CANCEL` are signals at **that operator position**, not a Couchbase commit ledger. To know commit vs. abort, rely on the transaction runner's result/status.

### 20.2. `usingWhen` Only for Resources Truly Owned by the Subscription

Reactor provides `usingWhen` for async acquire/use/release:

```java
Mono<String> result = Mono.usingWhen(
    leaseService.acquire(),
    lease -> performWork(lease),
    lease -> leaseService.release(lease),
    (lease, error) -> leaseService.release(lease),
    lease -> leaseService.release(lease)
);
```

`leaseService` is an **illustrative application lease source**; `performWork` returns a publisher. This is a cleanup pattern, **not a way to roll your own Couchbase transaction**. Never use `usingWhen` assuming `release` rolls back a committed transaction.

### 20.3. Never Close the SDK Cluster on Every HTTP Request

The `Cluster`/Couchbase SDK connection belongs to the application lifecycle. Never call `cluster.disconnect()` in a per-query/transaction `doFinally` when the cluster is a shared bean. Clean up only resources truly owned by that subscription/attempt per SDK contract.

### 20.4. Avoid Double Cleanup

If the same semaphore permit is released in both `doOnCancel` and `doFinally`, cancellation releases **twice**, corrupting concurrency limits. Implement single-path cleanup and test complete/error/cancel cases.

## 21. Multi-Document Transactions Have Workload Limits

Avoid long-running transactions that:

- Read hundreds of thousands of documents before updating a few.
- Export CSV/PDF files inside the callback.
- Wait for user confirmation over HTTP.
- Call slow non-idempotent external services.
- Run unbounded `flatMap` concurrency loops.
- Retry endlessly after timeouts.

Transactions should have **a tight set of operations, bounded resources, deadlines, and attempt limits** aligned with your Couchbase Server/SDK release constraints.

### 21.1. Queries Inside Transactions Differ from Regular Queries

When SQL++ is needed inside a transaction attempt, use the **transaction-aware query API** supported by your SDK/version—never assume:

```java
// Never assume this joins an SDK transaction attempt automatically.
repository.findByTenantIdAndStatus(tenantId, "ACTIVE");
```

joins the transaction just because it was called inside the runner's callback.

Similarly, invoking a `@Query` method or regular `ReactiveCouchbaseTemplate` inside an SDK callback **does not guarantee** context propagation. For Spring-managed reactive transaction integration, verify actual enlistment with the manager and context.

### 21.2. Never Use Out-of-Band N1QL/SQL++ DML to "Supplement" a Transaction

If part of a mutation uses transaction-aware KV APIs while another runs ordinary `UPDATE`/`DELETE` SQL++ via the Query Service outside the transaction, all-or-nothing breaks. Keep all participating operations within the same supported transaction mechanism and context.

## 22. Indexes, Scan Consistency, and "Reading Accurately" Around Transactions

Ordinary field queries:

```sql
SELECT c.*
FROM `app`.`crm`.`accounts` AS c
WHERE c.`tenant_id` = $tenantId
  AND c.`status` = "ACTIVE";
```

may need a secondary index. The example query is not literal generated Spring Data Couchbase SQL++; for entity mapping, ID/CAS/type metadata also matter.

### 22.1. Illustrative Index

```sql
CREATE INDEX ix_accounts_tenant_status
ON `app`.`crm`.`accounts` (
    `tenant_id`,
    `status`
);
```

Verify actual queries and `EXPLAIN`, including discriminators, field mappings, projections, and representative data. Indexes neither create transactions nor automatically guarantee read-your-own-write consistency.

### 22.2. Never Confuse Three Read Scenarios

1. **KV read by ID:** generally needs no secondary index for key lookup.
2. **Ordinary SQL++ query:** subject to query scan consistency and secondary-index visibility; post-mutation visibility may lag at default consistency.
3. **Read inside a transaction attempt:** follows **transaction-aware API** semantics; verify read-your-own-writes and query support within attempts on your real SDK/Server version.

If an **out-of-transaction** SQL++ query right after a committed transaction misses the new document, check index lag and scan consistency. Never conclude the commit rolled back solely because an external query has not caught up yet.

### 22.3. `REQUEST_PLUS` Is a Read Policy, Not a Transaction Substitute

When a use case needs read-after-write via SQL++, evaluate scan consistency equivalent to `REQUEST_PLUS` or mutation-state options where supported. This governs index freshness and latency; **it does not make two separate mutations atomic without a transaction**.

## 23. CAS/Optimistic Locking and Transactions: Complementary, Not Interchangeable

`@Version`/CAS helps when two requests modify **one document**. In a non-transactional service, read–modify–save detects stale versions when Spring Data Couchbase enforces CAS.

```java
Mono<LoyaltyAccount> updated = accountRepository.findById(id)
    .flatMap(account -> {
        account.setPoints(account.getPoints() + 10);
        return accountRepository.save(account);
    });
```

This illustration is **not a transaction** and lacks idempotency. If another writer modified the account, CAS conflicts can occur; retries must re-read and re-check invariants rather than resending the stale instance endlessly.

| Need | Mechanism to consider |
| --- | --- |
| Read by key, change one field with version check | CAS/optimistic locking. |
| Lossless increment on a single document | API-supported atomic/conditional mutation; idempotency on retry. |
| Debit A + credit B + ledger within supported Couchbase scope | Transaction API and idempotency. |
| Update Couchbase and call external payment service | Saga/outbox/compensation/idempotency, not Couchbase txn alone. |

### 23.1. CAS Conflicts Differ from Unknown Transaction Outcomes

A confirmed CAS conflict means an attempt failed to write due to a version mismatch (per API). A commit timeout signals an unknown outcome. **Retrying a callback** on conflict and **reconciling idempotency after timeout** are distinct workflows.

## 24. TTL, Expiration, and Durability in Transactions

Documents with TTL can expire while waiting for admission or mid-attempt. A document visible in attempt one and missing in attempt two is not Reactor dropping items.

Verify:

- Expiration of documents read/modified inside transactions.
- TTL of ledger/outbox documents vs. business retention policies.
- Whether mutations preserve or reset expiry per API/version.
- Behavior when a document expires mid-attempt.
- Durability/commit semantics supported by your transaction API/Server, rather than assuming an ordinary `save` equals transactional durable commit.
- Whether idempotency records live long enough to cover client retries and delayed events.

**Never set an overly short TTL on ledger/idempotency records** just because customer sessions expire soon. Retention is a business and compliance rule separate from reactive mechanics.

## 25. Observability: Measure Transaction Boundaries, Not Just Publisher Signals

A dashboard counting only completed `Mono`s cannot tell whether transactions truly committed, how many times callbacks retried, or whether clients received responses.

| Layer | Signals needed |
| --- | --- |
| HTTP/WebFlux | Correlation ID, client timeout/disconnect, status/latency. |
| Reactor | Subscribe, error, cancel, retries outside the runner. |
| Transaction runner | Attempts, commit confirmed, abort/failure, unknown outcome per capability. |
| SDK | KV/query request IDs, timeouts, operations context, error diagnostics. |
| Query Service/Index | Plans, scans, latency, post-commit visibility. |
| Business ledger | Transfer ID, idempotency state, reconciliation results. |
| Security | Authenticated tenant, authorization results, zero cross-tenant exposure. |
| Operations | Transaction expiry, retry storms, in-flight counts, p95/p99. |

Specific metric names depend on Spring Data, SDK, Server, Micrometer, and telemetry setup. This table describes **questions to measure**, not built-in metric names guaranteed across all releases.

### 25.1. Correlation ID Is Not Transaction ID

An HTTP request ID links logs usefully. Transaction SDKs have their own attempt/transaction identifiers. Never cite an app-generated request ID as proof a server transaction started or committed.

### 25.2. Protect Data in Logs

Never log document JSON with personal info, tokens, credentials, sensitive bind values, or raw transaction context objects. Log safe transaction/transfer IDs, phases, error codes, elapsed times, and versions/namespaces per operational policy.

## 26. Testing Reactor Context with `StepVerifier`

### 26.1. Reading Context at Subscription Time

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class ReactiveContextTest {

    @Test
    void readsRequestIdFromSubscriberContext() {
        Mono<String> readRequestId =
            Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get("requestId"))
            );

        StepVerifier.create(
                readRequestId.contextWrite(
                    Context.of("requestId", "req-1001")
                )
            )
            .expectNext("req-1001")
            .verifyComplete();
    }

    @Test
    void failsWhenRequiredContextIsMissing() {
        Mono<String> required = Mono.deferContextual(ctx -> {
            if (!ctx.hasKey("requestId")) {
                return Mono.error(new IllegalStateException(
                    "requestId required"
                ));
            }
            return Mono.just(ctx.<String>get("requestId"));
        });

        StepVerifier.create(required)
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

This verifies **Reactor Context** propagation, not that a manager opened a Couchbase transaction.

### 26.2. Testing That Each Subscription Gets Its Own Context

```java
Mono<String> source = Mono.deferContextual(ctx ->
    Mono.just(ctx.<String>get("requestId"))
);

StepVerifier.create(
        source.contextWrite(
            Context.of("requestId", "request-A")
        )
    )
    .expectNext("request-A")
    .verifyComplete();

StepVerifier.create(
        source.contextWrite(
            Context.of("requestId", "request-B")
        )
    )
    .expectNext("request-B")
    .verifyComplete();
```

Two subscriptions read distinct values. There is no global `ThreadLocal` or singleton attempt context shared between them.

## 27. Testing Cancellation and Cleanup Without Assuming Rollback

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CancellationLifecycleTest {

    @Test
    void cancellationReachesUpstream() {
        AtomicBoolean cancelled = new AtomicBoolean();

        Mono<String> pending = Mono.<String>never()
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(pending)
            .thenCancel()
            .verify();

        assertThat(cancelled.get()).isTrue();
    }
}
```

This is a **Reactor unit test**. It does not verify that a Couchbase transaction aborted; it only proves the source received cancel.

### 27.1. When Using Spring Transaction Infrastructure

A `TransactionalOperator` test (when a compatible resource manager exists) must verify **DB state** after the pipeline errors/cancels, not just inspect `doFinally(SignalType.CANCEL)`. During certain commit windows, outcomes can be ambiguous; tests must reflect exact transaction semantics.

### 27.2. Using a Fake Gateway to Test Orchestration

You can write a fake `CustomerTransactionGateway` to confirm callbacks **do not fire external audits** and compose all methods properly. Yet a fake **lacks a real transaction protocol**; passing fake success/error tests never proves Couchbase rolls back. Only integration tests with the real SDK and cluster confirm backend behavior.

## 28. Couchbase Integration Tests: What Is Mandatory?

Test against a **test-dedicated** bucket/scope/collections matching production SDK/Server versions, with transaction metadata, indexes, and permissions configured as required by the API.

### 28.1. Successful Commit Test

1. Seed two accounts in the same tenant with starting balances 500 and 100.
2. Execute `transferPoints` with deterministic `transferId` and amount 50.
3. Subscribe/await completion with `StepVerifier`.
4. Re-read via KV after commit.
5. Assert A=450, B=150, exactly one ledger document exists, and tenant/status are right.
6. Resend **the same transfer ID** and verify no second 50-point transfer occurs.

```java
import reactor.test.StepVerifier;

// Illustrative skeleton: gateway, seed/fixtures, and port provided by project.
StepVerifier.create(
        service.transferPoints(
            "tenant-a",
            "account::tenant-a::A001",
            "account::tenant-a::A002",
            50,
            "tr-2026-001"
        )
    )
    .verifyComplete();

// Then re-read A/B/ledger and assert invariants in test code.
```

### 28.2. Business-Error Abort Test

1. Seed A with only 10 points and B with 100.
2. Run a transfer of amount 50.
3. Verify the publisher emits the business error.
4. Re-read A/B and ledger: verify zero mutations from the failed transfer.
5. Verify the transfer ID is not recorded as completed.

If fixtures change across test steps, never conclude atomicity from `verifyError()` alone; **always read back backend state**.

### 28.3. Conflict and Retry Test

Create two contending attempts on the target account using controlled coordination in the **test environment**. Verify one of the contracted outcomes: conflict/abort/retry per transaction SDK, total points conserved, and no duplicate ledger.

Never use `Thread.sleep(1000)` hoping to "force a conflict." Use test hooks, fault injection, or proper coordination.

### 28.4. Timeout/Cancellation Test

Simulate lost responses or cancellation at a controlled point, then reconcile DB state by transfer ID. Never assert "cancel → data definitely rolled back" unless the API explicitly guarantees it. Tests should prove **reconciliation** and **idempotency** handle both committed and uncommitted outcomes.

### 28.5. Context Propagation Test

With a verified Spring manager:

- Invoke the transactional method through its real proxy.
- Run reactive `flatMap`/`then` steps in one subscription.
- Avoid nested `subscribe()`.
- Execute across scheduler switches if the use case uses schedulers.
- Inject a mid-flow error and inspect DB state to confirm rollback behavior.
- Contrast with an intentionally out-of-transaction operation **in tests only** to confirm the difference—never leave the anti-pattern in production.

With SDK transaction callbacks, use the real adapter and verify **every operation** goes through the attempt context rather than regular repositories.

## 29. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| "Chaining two `save`s with `then` is a transaction." | Partial write if the second fails. | Real transaction API, or compensation per use case. |
| Adding `@Transactional` without a compatible reactive Couchbase manager. | False sense of safety. | Verify manager/resource integration. |
| Calling raw repositories inside an SDK transaction callback. | Operations may run outside the attempt. | Transaction-aware API/context. |
| Creating a publisher without returning/composing it. | Operations may never run or escape boundary. | Return full composed publishers via `flatMap`/`then`. |
| Calling `subscribe()` inside a callback. | Detaches lifecycle/context; commits out of order. | Let the runner own subscriptions. |
| Calling `block()` inside WebFlux/transactions. | Blocks threads, breaks lifecycle, risks deadlocks/errors. | Compose reactively end to end. |
| Storing attempt context in a singleton. | Expired context, races, data leaks. | Keep strictly inside callback/attempt scope. |
| Relying on `ThreadLocal` across schedulers. | Lost or cross-request context. | Reactor Context or official API context. |
| Adding `Context.of("tx", ...)` thinking a transaction opened. | No transaction engine runs. | Real manager/SDK runner. |
| Parallelizing all writes inside an attempt. | SDK-dependent; invariants/order hard to preserve. | Verify support; sequence when needed. |
| Retrying whole transaction on ambiguous commit timeout. | Can apply business action twice. | Idempotency and reconciliation. |
| Sending emails inside retriable callbacks. | Duplicate side effects. | Outbox or post-commit idempotent publishing. |
| Treating cancel as rollback. | Mutations may already have committed. | Verify transaction outcome. |
| Treating `doFinally(ON_COMPLETE)` as DB commit. | Signal does not mean commit if adapter is broken. | Transaction runner result and readback. |
| Treating regular SQL++ as transactional queries. | Reads/writes lack shared transaction context. | Transaction-aware query API. |
| Substituting CAS for multi-document transactions. | No all-or-nothing guarantee. | Match mechanism to invariant. |
| Stretching transactions across external HTTP/APIs. | Holds resources; timeouts/retries hard to control. | Split steps; use saga/outbox as needed. |
| Testing only `StepVerifier.verifyComplete()`. | Misses partial commits. | Read back A/B/ledger on real Couchbase. |

## 30. Practice Exercises

### Exercise A — Is `flatMap` a Transaction?

A service calls `repository.save(A).then(repository.save(B))`. A saves successfully and B errors. Does the transaction guarantee A rolled back?

**Answer:** No. That only chains publishers. Use a compatible transaction-aware API/manager when all-or-nothing is required.

### Exercise B — Does Reactor Context Open a Couchbase Transaction?

An app adds `contextWrite(Context.of("transactionId","tx-1"))` and calls a repository. Is the data inside a transaction?

**Answer:** No. That is subscription metadata only. Only a real transaction infrastructure/SDK runner manages transactions.

### Exercise C — ThreadLocal and Schedulers

A helper reads the tenant from `ThreadLocal` after `publishOn`. Is it guaranteed to read the right request's tenant?

**Answer:** No. Threads can change; use Spring Security reactive context or Reactor Context per design, never relying on ThreadLocal carrying across automatically.

### Exercise D — Transaction Callback Calling `subscribe()`

Inside an SDK callback, a developer calls `attempt.insert(...).subscribe()` and returns `Mono.empty()`. What goes wrong?

**Answer:** The insert detaches from the runner-managed publisher; the runner can commit/complete before the insert finishes. Return and compose every operation inside the callback.

### Exercise E — Spring `@Transactional`

A reactive method carries `@Transactional`, yet the app lacks a `ReactiveTransactionManager` compatible with Couchbase SDK transactions. Are two `save` calls atomic?

**Answer:** No. A generic annotation does not create resource integration. Verify manager, proxy, and actual operation enlistment.

### Exercise F — Retried Callbacks

Transaction attempt #1 hits a conflict; the SDK retries callback #2. The callback sends an email directly. What can happen?

**Answer:** The email can be sent twice even though only one transaction commits. Use an outbox/idempotency and keep side effects outside the attempt.

### Exercise G — Unknown Commit Outcome

A caller times out after a transaction sent commit. Can you immediately submit a new transfer with a different ID?

**Answer:** No. The transaction may already have committed. Keep a deterministic transferId, reconcile the ledger, and replay safely.

### Exercise H — CAS with Two Documents

Does `@Version` on A and B replace a transaction for transferring points A→B?

**Answer:** No. CAS protects each document per operation; it does not make writing both succeed atomically together.

### Exercise I — Read-After-Write

After a successful commit, an out-of-transaction SQL++ query does not yet see the ledger. Is that enough to prove the transaction rolled back?

**Answer:** No. It may involve secondary-index lag/scan consistency, projections, or filters. Read by ID and check query/index/options first.

### Exercise J — Context of Two Subscriptions

Two subscribers share a cold `Mono` with `contextWrite` setting different request IDs. Are they forced to share one transaction?

**Answer:** No. Context is per subscription; an individual transaction is started and lifecycle-owned by the runner/manager.

### Exercise K — Cancel During Commit

`StepVerifier.thenCancel()` cancels the returned transaction publisher. Can you conclude the backend aborted?

**Answer:** No. The test only proves cancellation at Reactor. Check transaction SDK status/readback to verify outcomes.

### Exercise L — TTL on Idempotency Ledger

The ledger expires before the client retry window ends. What is the risk?

**Answer:** Stale replayed requests lose proof they already ran, causing duplicate business execution. Ledger/idempotency retention must cover the retry window and audit rules.

### Exercise M — `Mono.when` Inside an Attempt

Can you run three transaction-aware mutations in parallel just by using `Mono.when`?

**Answer:** Not safely assumed. Check how the transaction attempt API handles concurrency and protect invariants/ordering; compose sequentially when steps depend on each other.

### Exercise N — Transactions with Systems Outside Couchbase

You transfer points and simultaneously make an HTTP call issuing an external voucher. Can a Couchbase transaction roll back an already-issued voucher?

**Answer:** No. Use saga/outbox/compensation or an idempotent distributed protocol rather than putting HTTP calls inside the callback.

## 31. Pre-Deployment Checklist for Reactive Transactions

| Question | Required evidence |
| --- | --- |
| Which invariants truly require transactions? | Before/after spec and partial-failure scenarios. |
| Could single-document CAS solve it instead? | Comparison of simplicity vs. consistency needs. |
| Did you choose an SDK transaction runner or Spring manager? | Architecture and version support matrix. |
| Does `@Transactional` have a real compatible reactive manager? | Bean/config/proxy and integration tests. |
| Are all operations transaction-aware? | No mixing ordinary repository/SDK calls into attempts. |
| Is attempt context kept strictly inside the callback? | No singletons/ThreadLocals/out-of-lifecycle handoffs. |
| Are all operation publishers returned/composed? | No nested `subscribe()` or fire-and-forget. |
| Is `block()` absent from WebFlux/transactions? | Code review and event-loop tests. |
| Does context metadata propagate per subscription? | `deferContextual`/`contextWrite` tests. |
| Does tenant come from a trusted security context? | Cross-tenant integration tests. |
| Is there incompatible concurrency inside attempts? | SDK contract and orchestration tests. |
| Can callbacks retry safely? | No non-idempotent external side effects inside callbacks. |
| Are transfer/request IDs deterministic? | Ledger/idempotency replay tests. |
| Do timeouts/unknown commits have reconciliation? | Tested for both committed and uncommitted states. |
| Is cancel avoided as proof of rollback? | Outcome tests and incident runbooks. |
| Are transaction expiry and retry budgets tuned? | Benchmarks/metrics and SDK configs. |
| Does SQL++ inside transactions use the right API? | Query context/namespace and integration tests. |
| Are indexes and scan consistency verified? | `EXPLAIN` and read-after-write tests. |
| Is ledger TTL/retention long enough? | Retention and idempotency policy alignment. |
| Do transaction integration tests cover commit/abort/conflict? | Multi-document and ledger readbacks. |
| Are external calls covered by outbox/compensation? | Durable-ID side-effect workflows. |
| Are attempt/commit/abort/unknown metrics tracked? | Observability beyond `doFinally` alone. |

## 32. Summary

**Reactive transactions** are not created by chaining `Mono`/`Flux`. They require a **transaction runner/manager** that genuinely supports Couchbase and ensures every operation participates in **the same transaction context** across its lifecycle. `Reactor Context` propagates subscription-scoped metadata and underpins certain Spring reactive transaction infrastructures, yet **does not automatically open** a Couchbase SDK attempt context or transaction.

Sound design **returns/composes the full publisher**, avoids `subscribe()`/`block()`, never stores attempt contexts in singletons or relies blindly on `ThreadLocal`, and enforces tenant authorization, CAS, and invariants at the right boundaries. Transaction callbacks can retry, and timeouts/cancellations can leave commit outcomes unknown; thus **idempotency, ledgers/outboxes, recovery, and readbacks** are integral to correctness, not optional operational polish. Only after testing commit, abort, conflict, and cancel against your **real Couchbase SDK/Server versions** can you confirm a reactive workflow preserves data as required by the business.
