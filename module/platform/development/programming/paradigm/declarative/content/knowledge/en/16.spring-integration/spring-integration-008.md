# Declaring Transactions, Caching, or Retries and Their Actual Guarantee Scope

Spring allows describing several application policies using annotations instead of writing full coordination code everywhere. For example, `@Transactional` declares transaction boundaries, `@Cacheable` declares that a method's result can be served from cache, and `@Retryable` declares that a call may be retried on matching failures.

This is a form of declarative programming: source code states the desired policy, while Spring infrastructure, proxies, transaction managers, cache providers, or retry interceptors execute that policy. Annotations do not create every guarantee by themselves. Actual outcomes depend on whether the bean is Spring-managed, whether calls pass through proxies, the resource types used, provider configuration, and distributed system limits.

This lesson focuses on three common mechanisms and the more important question: what does an annotation actually guarantee, what still requires explicit design, and how should we test so we do not mistake a declaration for a promise beyond the runtime's capabilities?

## 1. Annotations Declare Policy; Spring Executes via Infrastructure

Example service:

```java
@Service
public class ProductService {

    @Transactional
    public void updatePrice(String productId, BigDecimal price) {
        // Load product, validate and save changes.
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public Product findProduct(String productId) {
        // Load product from the repository.
        return repository.findById(productId).orElseThrow();
    }
}
```

Looking at the annotations, a reader sees the intent: update price inside a transaction and optionally retrieve product info from cache. However, for these policies to work, the application needs transaction management, caching infrastructure, and related beans configured.

In Spring AOP's default proxy mode, Spring creates a proxy wrapping the bean. When a call passes through the proxy, interceptors read metadata and execute logic before/after calling the target method.

```text
Caller
  |
  v
Spring proxy
  |
  +--> Transaction / Cache / Retry interceptor
  |
  v
Target bean method
  |
  v
Repository / Provider / External service
```

This is a general model. Interceptor order, proxy type, and specific infrastructure depend on application configuration.

### 1.1. General Conditions for Annotations to Take Effect

- The class normally must be a container-managed Spring bean.
- The corresponding mechanism must be enabled, e.g., `@EnableTransactionManagement`, `@EnableCaching`, or `@EnableRetry`, or equivalently configured by the framework.
- A suitable transaction manager, cache manager, or retry infrastructure must be present.
- Calls must pass through the interception point of the mechanism in use.
- Annotations must be placed on elements and methods supported by that mechanism.
- Configuration must match the real resource type: JDBC/JPA, reactive database, local/distributed cache, or HTTP calls.

An annotation can compile cleanly yet have no effect if infrastructure is not configured or calls bypass the proxy.

## 2. `@Transactional`: Declaring Transaction Boundaries

`@Transactional` states that a method or class needs to run within a Spring-managed transaction context.

```java
@Service
public class OrderService {

    @Transactional
    public Order placeOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(Order.create(command));
        inventoryRepository.reserve(command.items());
        return order;
    }
}
```

The intent is that data operations participating in the same transaction commit or roll back together based on the transaction's outcome. This is an important contract, but the scope of guarantees is bounded by the transaction manager and participating resources.

### 2.1. The Transaction Manager Determines Which Resources Are Managed

Spring's transaction abstraction does not automatically turn every statement in a method into an atomic transaction. `PlatformTransactionManager` or `ReactiveTransactionManager` manages a specific type of resource according to configuration.

For example:

- `DataSourceTransactionManager` manages JDBC transactions for a `DataSource`.
- `JpaTransactionManager` coordinates JPA transactions with the persistence context and corresponding datasource.
- Reactive transaction managers use reactive context instead of traditional thread-bound binding.

If a method writes to a database and then makes an HTTP call to a payment service, a normal database transaction cannot roll back the HTTP call. If HTTP succeeds while the database rolls back, the system can end up in an inconsistent state. A separate coordination protocol is needed, such as outbox, saga, compensation, or idempotent APIs.

### 2.2. Default Rollback and Checked Exceptions

Under Spring's common default rule, a transaction rolls back when a method throws a `RuntimeException` or `Error`. Checked exceptions do not automatically trigger rollback by default.

If business logic requires rollback on a checked exception, declare it explicitly:

```java
@Transactional(rollbackFor = PaymentRejectedException.class)
public void confirmPayment(PaymentCommand command)
        throws PaymentRejectedException {
    // Database work.
}
```

`noRollbackFor` can be used for certain exceptions where the application wants to commit even though an exception was thrown. Design according to the actual error contract rather than guessing that every exception rolls back.

If code catches an exception and does not rethrow it, the interceptor may see the method complete normally and commit. When rollback is required, either throw an appropriate exception or mark the transaction rollback-only via the corresponding API.

### 2.3. Propagation: Which Transaction to Participate In?

Propagation defines how a call handles an existing transaction.

| Propagation | General Meaning | Notes |
| --- | --- | --- |
| `REQUIRED` | Join current transaction; create a new one if none exists | Common default. |
| `REQUIRES_NEW` | Suspend current transaction and create a new transaction | Needs extra connection resources; outer transaction can roll back while inner transaction has already committed. |
| `SUPPORTS` | Join if one exists; otherwise run non-transactionally | Behavior depends on resource and transaction manager. |
| `MANDATORY` | Require an existing transaction | Throws an error if none exists. |
| `NOT_SUPPORTED` | Suspend current transaction and run outside a transaction | Can affect desired atomicity. |
| `NEVER` | Require no active transaction | Throws an error if one is active. |
| `NESTED` | Use nested transaction/savepoint if supported | Not an independent nested transaction on every platform. |

Example:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditRecord(AuditRecord record) {
    auditRepository.save(record);
}
```

If an audit record commits in its own transaction, an outer transaction rolling back will not erase that audit record. That may be intentional, but consider whether audit data is allowed to persist when the primary business operation fails.

### 2.4. Isolation and Consistency

`isolation` declares the desired isolation level, such as `READ_COMMITTED` or `SERIALIZABLE`. Actual guarantees depend on the database, driver, transaction manager, and active configuration. Different database engines implement the same isolation level name differently.

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void reserveInventory(...) {
    // Read and update inventory under the configured isolation level.
}
```

Merely adding `isolation = SERIALIZABLE` does not prove the whole system is free of race conditions. You must understand how the transaction manager applies that level, whether retries happen on serialization failures, and whether other write paths follow the same protocol.

### 2.5. `readOnly = true` Is Not an Absolute Write Lock

```java
@Transactional(readOnly = true)
public ProductDetails loadDetails(String productId) {
    return repository.loadDetails(productId);
}
```

`readOnly` is a hint or transaction attribute that the framework/provider can leverage for optimization. It is not a universal guarantee that all write commands will be blocked. Enforcement depends on the persistence provider, driver, and database.

If the application needs to prohibit writes, use database permissions, read-only APIs, or appropriate guards instead of relying solely on `readOnly = true`.

## 3. Proxies and Self-Invocation: Why `@Transactional` Might Not Run

In proxy mode, Spring applies advice only when calls pass through the proxy. If one method in the same object calls another method directly via `this`, that call never goes back through the proxy.

```java
@Service
public class BillingService {

    public void runBilling() {
        this.persistInvoice();
    }

    @Transactional
    public void persistInvoice() {
        // This self-invocation does not pass through the proxy.
    }
}
```

If `runBilling()` is called through the proxy, it itself is intercepted if appropriately annotated. However, calling `this.persistInvoice()` is a direct internal call, so `@Transactional` on `persistInvoice()` is not applied in proxy mode.

### 3.1. Structuring Code So Calls Pass Through Proxies

A clean approach is moving the transaction boundary into a separate bean:

```java
@Service
public class InvoiceWriter {
    @Transactional
    public void persistInvoice(Invoice invoice) {
        // Persist invoice.
    }
}

@Service
public class BillingService {
    private final InvoiceWriter invoiceWriter;

    public BillingService(InvoiceWriter invoiceWriter) {
        this.invoiceWriter = invoiceWriter;
    }

    public void runBilling(Invoice invoice) {
        invoiceWriter.persistInvoice(invoice);
    }
}
```

Calls through an injected bean normally pass through `InvoiceWriter`'s proxy.

### 3.2. Limits by Proxy Type and Method

With JDK dynamic proxies, calls typically go through interfaces implemented by the proxy. With class-based proxies, Spring creates a subclass for interception; `final` methods cannot be overridden, and `private` methods cannot be overridden and intercepted by a proxy subclass.

Method visibility support rules can vary by proxy type and Spring version. Public methods on Spring beans are therefore the most predictable choice for declarative entry points; if protected/package-private methods or special proxy configs are needed, check the documentation for your version and write integration tests.

AspectJ weaving can apply at broader join points than proxy mode, but that is a different mechanism requiring weaving setup. Do not assume an application uses AspectJ just because annotations are present.

## 4. Transactions Do Not Automatically Propagate to Every Execution Thread

Spring's imperative transactions are normally bound to the current thread. Spawning a new thread, using an executor, or calling `@Async` does not automatically carry thread-bound transactions to the new thread.

```java
@Transactional
public void createOrder() {
    orderRepository.save(...);
    asyncExecutor.execute(() -> notificationRepository.save(...));
}
```

Work inside the executor may run outside the original transaction. If an asynchronous task needs its own transaction, place the transaction boundary on a bean invoked inside the worker and design data handoff explicitly.

In reactive stacks, transaction context is managed via reactive context. Reactive methods must use a reactive transaction manager and a proper publisher chain; behavior cannot be inferred solely from the current thread.

## 5. `@Cacheable`: Declaring Result Reusability

`@Cacheable` asks Spring to check the cache before calling the method. If a matching entry exists, the framework returns the cached result; otherwise, the method is called and its result can be stored.

```java
@Service
public class ProductQueryService {

    @Cacheable(cacheNames = "products", key = "#productId")
    public Product findById(String productId) {
        return productRepository.findById(productId).orElseThrow();
    }
}
```

The annotation describes a method-level caching policy. It does not itself decide the backend, time-to-live, distribution, eviction policy, or cache consistency.

### 5.1. Cache Keys and Storage Conditions

Spring Cache can generate a default key from method parameters. For important APIs, declare keys explicitly to avoid collisions or when the cache must distinguish tenants, locales, data versions, or access permissions.

```java
@Cacheable(
    cacheNames = "products",
    key = "#tenantId + ':' + #productId",
    condition = "#productId != null",
    unless = "#result == null"
)
public Product findForTenant(String tenantId, String productId) {
    return productRepository.findForTenant(tenantId, productId);
}
```

- `condition` is evaluated before executing the method; if `false`, the cache abstraction is skipped for that call.
- `unless` is evaluated after a result is obtained; if `true`, the result is not stored in cache.
- `key` identifies the entry to read/write.

SpEL can reference parameters, results, and contextual invocation metadata. Test expressions and ensure keys include all factors needed to isolate data.

### 5.2. `@CachePut` and `@CacheEvict`

`@CachePut` always executes the method and then updates the cache with the result. It fits when you must guarantee the logic runs and refresh the entry.

`@CacheEvict` removes an entry or an entire cache according to key/configuration. Example:

```java
@CacheEvict(cacheNames = "products", key = "#productId")
public void updateProduct(String productId, UpdateProductCommand command) {
    productRepository.update(productId, command);
}
```

Eviction is normally required when source data changes. Forgetting to delete or update cache entries can leave users reading stale data.

### 5.3. Cache Providers Determine Many Crucial Characteristics

Spring's Cache abstraction can integrate with many providers, such as simple in-memory caches, Caffeine, Redis, or others. The provider determines or configures characteristics such as:

- TTL/expiry.
- Size limits and eviction policies.
- Distribution across multiple instances.
- Serialization and supported stored types.
- Atomicity or synchronization across nodes.
- Behavior when the cache is unavailable.

`@Cacheable` does not automatically turn a local cache into a distributed cache. Nor does it guarantee that all instances immediately observe the same value.

## 6. Guarantee Scope and Consistency Risks of Caching

A cache is a copy or derived representation of source data. A cache hit proves an entry exists for a key; it does not prove the entry is fresh relative to the database.

Common issues:

- Data changes in the database, yet the cache entry is not evicted.
- Two instances hold local caches and invalidation is unsynchronized.
- Keys omit tenant or access scope, returning data from the wrong context.
- Overly long TTL keeps stale data alive too long.
- Cache provider restart or eviction causes cache misses and load spikes on the database.
- A method caches results depending on time, user, or locale without including them in the key.

### 6.1. Cache Does Not Replace Database Constraints or Authorization

Do not rely on caches to enforce uniqueness, balances, or access permissions. Data governing critical transactions must be verified at the authoritative source and at the appropriate enforcement point.

In particular, if results depend on the user or tenant, cache keys must isolate scopes properly. Otherwise, one user may receive data cached for another.

### 6.2. Eviction Before or After the Method Runs?

By default, `@CacheEvict` performs eviction after the method finishes successfully. `beforeInvocation = true` can evict before calling the method, even if the method throws an exception.

The two options have different meanings:

- Evict after execution: if the method fails, the old entry may remain.
- Evict before execution: the old entry is deleted even if updating the source fails.

When combining caching with transactions, advice ordering can affect when the cache updates relative to commit. If cache updates must happen only after a transaction commits successfully, configure a transaction-aware cache mechanism or publish a post-commit event. Do not assume annotations automatically guarantee atomic synchronization between cache and database.

## 7. `@Retryable`: Declaring Retries on Matching Failures

Retries help when errors are transient, such as brief network timeouts, momentary database connection blips, or a downstream service returning a retryable status.

Spring Retry provides the `@Retryable` annotation and retry enablement. Example:

```java
@Configuration
@EnableRetry
class RetryConfiguration {
}

@Service
public class CatalogClient {

    @Retryable(
        include = TransientDataAccessException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 200,
            multiplier = 2.0,
            maxDelay = 2000
        )
    )
    public CatalogItem loadItem(String itemId) {
        return remoteCatalog.fetch(itemId);
    }
}
```

This example requires the Spring Retry dependency and matching retry setup. `maxAttempts = 3` means at most three total calls including the first attempt, not three retries after the first failure. `include` specifies exception types to retry; `@Backoff` describes increasing wait intervals.

### 7.1. Only Retry Recoverable Failures

Do not retry every exception. Validation errors, permission errors, missing data, or permanent business errors do not disappear after waiting.

Specify clearly:

- Which exceptions are retryable.
- Which exceptions must fail immediately.
- Maximum number of attempts.
- Delay, multiplier, and cap.
- Overall request timeout.
- Stopping condition when a deadline expires.
- Whether a fallback or `@Recover` is needed.

### 7.2. Backoff and Jitter

Backoff reduces call frequency while a dependency is failing. Exponential backoff increases wait times between attempts. Jitter adds randomness so multiple clients do not retry simultaneously in lockstep when a service recovers.

If all instances retry on identical schedules, the system can cause a retry storm and overload the dependency. Limit retries, apply timeouts, and consider circuit breakers/bulkheads per architecture.

### 7.3. Retries Do Not Guarantee the Previous Call Had No Side Effects

This is a critical risk with HTTP or payment APIs. The remote server may have processed the request while the response was lost. The client sees a timeout and sends again; if the operation is not idempotent, the transaction can execute twice.

For instance, `chargeCard(100)` timing out does not prove the card was not charged. Before retrying, use an idempotency key, unique transaction ID, or status-lookup API to verify the prior outcome.

### 7.4. Idempotency and Retries

An idempotent operation can be executed repeatedly with a final effect equivalent to a single execution under its contract. With payment APIs, sending the same idempotency key typically lets the provider return the result of the prior logical transaction instead of charging again.

Retries should go hand in hand with idempotency design at boundaries with side effects. Merely increasing `maxAttempts` does not make a non-idempotent operation safe.

## 8. Retries and Transactions: Interceptor Order Matters Greatly

A method can carry both `@Retryable` and `@Transactional`. In that case, you need to know which interceptor wraps which.

Two arrangements have different meanings:

```text
Retry -> Transaction -> Method
```

In this arrangement, each retry can pass through transaction advice and obtain a fresh transaction per attempt, if proxy/advisor configuration permits.

```text
Transaction -> Retry -> Method
```

In this arrangement, multiple attempts can run inside the same transaction. If one attempt marks the transaction rollback-only or the database flags the transaction as failed, subsequent retries cannot salvage that transaction.

Do not assume order based solely on the source-code order of annotations on the method. Advisor order depends on infrastructure configuration and ordering. If each attempt requires a separate transaction, configure retry to wrap outside transaction explicitly and test with a real database or integration environment.

Another easy-to-understand layout is separating a retry-orchestration bean that calls a transactional worker bean. Then the retry and transaction boundaries are explicit in the bean structure.

### 8.1. Each Attempt Can Start a New Transaction

If retry wraps outside transaction, each call to the target method can open a new transaction, roll back failed attempts, and try again. This helps when transient errors render the current transaction unusable.

However, consider:

- Non-database operations from earlier attempts may already have occurred.
- A transaction may commit yet a failure in returning the response can trigger duplicate retries.
- Some exceptions must not be retried because data or state is already invalid.
- Total retry duration must fit within the request or job deadline.

### 8.2. `REQUIRES_NEW` Is Not a Substitute for Retry Ordering

`REQUIRES_NEW` starts a separate transaction when a call crosses the transaction interceptor, but does not by itself resolve all advice-ordering or side-effect issues. Use propagation only when business semantics require an independent transaction, not as a default patch for all retries.

## 9. Combining Transactions, Caching, and Retries Requires Explicit Contracts

All three annotations can coexist in an application, but each guards a different scope.

| Mechanism | Declarative Intent | Actual Guarantee Depends On |
| --- | --- | --- |
| `@Transactional` | Group resource operations into a transaction | Transaction manager, resource, database, propagation, isolation, and proxy interception. |
| `@Cacheable` | Reuse results by key | Cache manager/provider, key, TTL, eviction, and consistency. |
| `@Retryable` | Retry calls on selected exceptions | Retry policy, proxy, exception classification, backoff, deadline, and idempotency. |

None of these annotations substitutes for the others. Transactions do not automatically synchronize caches; caches do not protect database invariants; retries do not make transactions recover from arbitrary failures.

### 9.1. Example Order Placement Workflow

A workflow might:

1. Read product info from cache for display.
2. Receive an order placement command.
3. Inside a transaction, verify inventory and create the order/reservation.
4. Write an outbox event in the same transaction.
5. Have a worker send the event or call external services with an idempotency key.
6. Retry suitable transient errors while bounding deadlines.
7. Evict or update the cache after source data commits.

This is an illustrative design. You must explicitly decide when to reserve inventory, capture payment, issue the order, and handle compensation; the full workflow cannot be inferred simply by attaching three annotations.

## 10. Common Limits of Proxy-Based Declarative Annotations

Transaction, cache, and retry annotations typically use Spring AOP proxies in common configurations. As a result, they share several limits:

- Self-invocation does not pass through the proxy.
- Beans constructed with `new` outside the container lack Spring proxies.
- Methods that cannot be intercepted under the proxy strategy do not receive advice.
- Asynchronous calls or new threads do not automatically inherit thread-bound transaction contexts.
- Ordering among multiple advisors can change combined semantics.
- Annotations only declare policy; providers and resources determine actual execution capabilities.

If a method appears to ignore an annotation, check bean lifecycle, proxy type, call path, method visibility, self-invocation, and infrastructure before concluding the annotation does not work.

## 11. Testing to Verify Actual Guarantees

Do not merely assert via reflection that annotations are present. Test behavior through a Spring context and real resources or appropriate test containers.

### 11.1. Testing Transactions

- Invoke methods through an injected Spring bean.
- Trigger a `RuntimeException` after a write operation and verify rollback.
- Trigger a checked exception and verify behavior per `rollbackFor`.
- Test `REQUIRED`, `REQUIRES_NEW`, and any propagations used.
- Verify self-invocation is not relied upon as a transaction boundary.
- Test behavior when methods run inside executors or reactive pipelines.
- Verify commit/rollback against a database, not just mock repositories.

### 11.2. Testing Caching

- On initial cache miss, verify the method is called.
- On subsequent calls with the same key, verify the method may not be called again.
- Different tenants or parameters must produce distinct entries when required by business rules.
- Verify `condition` and `unless` behave as expected.
- Verify `@CachePut` always invokes the method and updates the entry.
- Verify `@CacheEvict` deletes the right key at the right time.
- Test stale data, TTL, provider restarts, and multi-instance behavior if using a distributed cache.
- Test interaction between cache eviction and transaction commit.

### 11.3. Testing Retries

- For retryable exceptions, verify attempt counts respect the limit.
- For non-retryable exceptions, verify only one call is made.
- Verify backoff and total timeout remain within bounds.
- When a later attempt succeeds, verify the result is returned properly.
- When attempts are exhausted, verify the final error or recovery handler runs properly.
- Ensure calls with side effects are protected by idempotency.
- Verify retry advisor and transaction advisor in their actual configured order.

### 11.4. Testing Through Proxies

Tests should fetch beans from the Spring application context rather than instantiating classes manually. If you need to verify proxying, you can assert the bean is proxied and invoke through that bean. However, testing actual rollback/cache/retry behavior is far more valuable than merely asserting a bean is a proxy.

## 12. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| Having `@Transactional` makes every statement in the method atomic. | Only resources managed by the transaction manager fall within that transaction's scope. |
| Every exception rolls back. | Common defaults roll back on unchecked exceptions and `Error`; checked exceptions require configuration to roll back. |
| Self-invocation still triggers annotations. | Proxy mode does not intercept internal calls through `this`. |
| `readOnly = true` forbids all writes. | It is usually a hint; enforcement depends on provider/database. |
| `@Cacheable` guarantees fresh data. | Caches can go stale; keys, TTL, eviction, and consistency strategies are needed. |
| The cache abstraction creates a distributed cache by itself. | The provider determines whether caching is local or distributed and what guarantees it offers. |
| `@Retryable` makes any operation safe to resend. | Side effects may already have occurred before a timeout; idempotency or state checks are needed. |
| Three annotations execute in the order written on the method. | Interceptor/advisor order depends on configuration and must be tested. |
| Transactions automatically propagate into `@Async`. | Thread-bound transactions do not transfer automatically to new threads. |
| Annotations are guarantees independent of infrastructure. | Proxies, transaction managers, cache providers, databases, and remote services determine real scope. |

## 13. Process for Designing Declarative Policies in Spring

When choosing annotations for a service, clarify:

1. **Identify bean and call boundaries:** which methods are called through proxies, and is there any self-invocation?
2. **Identify transaction resources:** which database or resource does the transaction manager manage?
3. **State the rollback contract:** which exception types roll back and which do not?
4. **Choose propagation/isolation:** are independent transactions, nested savepoints, or special isolation levels genuinely needed?
5. **Define cache semantics:** what goes into the key, which provider manages TTL/eviction, and how much staleness is acceptable?
6. **Choose retryable failures:** which errors are transient, and what are the attempt limit, backoff, jitter, and deadline?
7. **Guard side effects:** is the operation idempotent, or does it need an outbox, reservation, or compensation?
8. **Verify advice order:** in what order do retry, transaction, and cache interact?
9. **Write integration tests:** confirm behavior with proxies and real resources.
10. **Observe production:** track transaction failures, cache hit/miss/eviction, retry counts, and latency without exposing sensitive data.

## Conclusion

`@Transactional`, `@Cacheable`, and `@Retryable` help express policies declaratively, reduce boilerplate coordination code, and make service intent easier to read. Yet annotations are only declaration points for infrastructure. Transactions cover only resources managed by the transaction manager; caching depends on providers, keys, and invalidation; retries depend on exception policies, backoff, deadlines, and operation idempotency.

In proxy mode, self-invocation, non-interceptable methods, new threads, and advisor ordering can produce behavior different from what a reader infers from annotations alone. To achieve reliable guarantees, design resource boundaries, side effects, and concurrency explicitly, then test through a Spring context with suitable databases, caches, and providers. Understanding this scope keeps annotations as policy descriptors rather than promises beyond the system's capabilities.
