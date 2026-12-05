# CouchbaseTransactionManager and Enabling Transaction Management

In the **SPRING_DATA_COUCHBASE** module, calling two `repository.save(...)` methods in sequence is not enough to guarantee "either both documents are modified, or neither document is modified." When business logic has an invariant spanning multiple documents, the application needs a **real transaction context** to coordinate the operations. One way to integrate with Spring is to use Spring Data Couchbase's transaction manager mechanism together with `@EnableTransactionManagement` and `@Transactional`.

The name **CouchbaseTransactionManager** often appears in documentation descriptions as a generic term for the Couchbase transaction manager. However, in current Spring Data Couchbase API lines, the concrete published class is **`org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager`**; the default bean is typically named **`couchbaseTransactionManager`**. This is a distinction between **functional/bean name** and **Java class name** that requires special attention when importing.

This lesson belongs to the **Transactions** chapter. We will move from enabling transaction management in Spring, understanding the proxy/interceptor flow, selecting the right transaction manager when multiple datastores exist, and using `CouchbaseRepository` or `CouchbaseTemplate` within supported scopes, to reactive transactions, error handling, CAS, TTL, SQL++, and real rollback testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the roles of **`CouchbaseCallbackTransactionManager`**, the `couchbaseTransactionManager` bean, `@EnableTransactionManagement`, and `@Transactional`.
- Distinguish between **enabling Spring transaction interception** and **having Couchbase operations actually participate in a transaction**.
- Configure a sample application based on `AbstractCouchbaseConfiguration`, while knowing when to rely on auto-configuration instead of declaring duplicate beans.
- Apply `@Transactional` on **public service methods called through a Spring proxy**, recognizing self-invocation pitfalls.
- Coordinate **supported** Spring Data Couchbase operations within the same transaction; avoid confusing them with arbitrary SDK/SQL++/JPA operations.
- Use `CouchbaseTransactionalOperator` when programmatic transaction scope management is needed, especially in reactive pipelines.
- Explain requirements for `@Version Long`, CAS, keyspaces, transaction metadata, timeouts, durability, and rollback/isolation limitations.
- Verify atomicity with **integration tests using controlled failure injection**, handling conflicts, callback retries, and ambiguous commit states.

## 2. The Problem: Transferring Points Between Two Documents

Suppose a loyalty system has two documents at:

```text
Bucket:     appdata
Scope:      loyalty
Collection: accounts

account::tenant-a::A101   rewardPoints = 150
account::tenant-a::A102   rewardPoints =  50
```

The requirement is to transfer 40 points from A101 to A102, with the invariant:

\[A101 \ge 0,\qquad A101 + A102 = 200\]

Upon a successful transfer, the data must be:

```text
account::tenant-a::A101   rewardPoints = 110
account::tenant-a::A102   rewardPoints =  90
```

If the deduction succeeds but the addition fails, total points become 160. For this business operation, a partially completed result must never be published as successful.

Code **without a transaction**:

```java
Account source = repository.findById(sourceKey).orElseThrow();
Account target = repository.findById(targetKey).orElseThrow();

source.setRewardPoints(source.getRewardPoints() - 40);
repository.save(source); // May have already committed.

target.setRewardPoints(target.getRewardPoints() + 40);
repository.save(target); // May fail.
```

Having `@Version` on both entities only protects **each document's individual CAS**; a conflict on the target document does not automatically revert the write already performed on the source document.

We need to place the related operations inside **a transaction boundary genuinely supported by Spring Data Couchbase**, or use the Couchbase Java SDK transactions API directly.

## 3. Components of a Spring Transaction

```mermaid
flowchart TD
    A["Caller invokes Spring bean"] --> B["Spring AOP proxy"]
    B --> C["@Transactional interceptor"]
    C --> D["Couchbase transaction manager"]
    D --> E["Transaction context"]
    E --> F["CouchbaseOperations / Repository"]
    F --> G["KV operations inside transaction"]
    G --> H{"Callback finishes"}
    H -->|Success| I["Commit per transaction API"]
    H -->|Error/abort| J["Do not publish commit as successful"]
```

In this flow:

1. `@EnableTransactionManagement` allows Spring to configure the necessary **interception**.
2. `@Transactional` marks a method to run inside a transaction.
3. The Spring AOP proxy intercepts calls from other beans and selects the right transaction manager.
4. **`CouchbaseCallbackTransactionManager`** integrates Couchbase's callback-based transaction mechanism.
5. **Supported** Spring Data Couchbase operations **within the context** participate in the transaction unit.
6. The transaction mechanism performs commit/abort, conflict handling, and retries per the supported API.

**Not every Java call placed inside the same method automatically becomes transactional.** Sending an email, performing JDBC/JPA operations, making HTTP calls, or executing out-of-context SDK operations is not automatically managed by the Couchbase transaction manager.

## 4. Distinguishing the Name `CouchbaseTransactionManager` from the Actual Class

One common source of compilation errors is copying a class name from prose without checking the Java API.

| Term | Role | What to Check |
| --- | --- | --- |
| *Couchbase transaction manager* | Generic description of the Couchbase transaction management component | Not always the exact class name to import |
| `CouchbaseCallbackTransactionManager` | Class in package `org.springframework.data.couchbase.transaction` in current API lines | Published class in Javadoc; implements `CallbackPreferringPlatformTransactionManager` |
| `couchbaseTransactionManager` | Spring bean name used in typical configurations | Verify the bean actually exists before using it as a qualifier |
| `@EnableTransactionManagement` | Enables Spring transaction interceptor/proxy infrastructure | Does not automatically create clusters, buckets, permissions, or indexes |
| `@Transactional` | Declares transaction boundaries on a method/class | Must select the right manager and go through a proxy |
| `CouchbaseTransactionalOperator` | Programmatic API to build a transaction scope in Spring Data Couchbase | Use the Couchbase-specific operator per your version |
| `cluster.transactions().run(...)` | Couchbase Java SDK transaction API | Does not require Spring `@Transactional` to work |

When encountering an import example like:

```java
// Do not blindly copy this class name if your dependency lacks it:
import org.springframework.data.couchbase.transaction.CouchbaseTransactionManager;
```

check the real package/class in the **Javadoc of the version you use**. For APIs with `CouchbaseCallbackTransactionManager`, the right import is:

```java
import org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager;
```

Note: bean names and how beans are provided may depend on the Spring Data/Boot version and application customizations. Avoid concluding a Java class or bean exists merely from seeing a phrase in an older article.

## 5. Version and Infrastructure Requirements Before Enabling Transaction Management

Spring Data Couchbase documentation for Spring transaction integration lists requirements such as:

- Couchbase Server supporting distributed transactions, with specific baselines depending on the documentation line (e.g., **6.6.1 or later** in modern Spring Data guides).
- Spring Data Couchbase from a version with Spring transaction integration, e.g., **5.0.0-M5 or later** in the corresponding documentation.
- Couchbase nodes synchronized in time via **NTP**, especially helpful for metadata cleanup processing.
- Entities used through Spring Data transactions having **`@Version Long`** to hold CAS.
- Java SDK, Spring Boot, and Spring Data forming a **compatible version set**, without arbitrarily mixing major versions.

**Do not treat the milestones above as a complete compatibility matrix.** Before operating, inspect the release notes and API reference of the exact Couchbase Server, SDK, Spring Data, Spring Boot, and Java runtime versions deployed.

### 5.1. Checking Each Layer of Responsibility

| Component | Responsibility | What to Verify |
| --- | --- | --- |
| Couchbase Server | Provides KV and transaction engine | Version, topology, transaction capabilities |
| Data Service | Reads/writes documents by key | Access to source/target collections |
| Query/Index Service | Serves SQL++ when the use case uses queries | Indexes and permissions on exact collections |
| Java SDK | Communicates with cluster, transactions API | Compatible version, timeouts, and transaction options |
| Spring Data Couchbase | Mapping, Repository/Template, and Spring transaction integration | Manager bean, `@Version`, supported operations |
| Spring transaction infrastructure | `@EnableTransactionManagement`, proxy/interceptor | Method actually runs through proxy and right manager |
| RBAC/metadata | Operational permissions and transaction metadata/ATR | No missing permissions on metadata collection |
| Application | Invariants, idempotency, tenant authorization | No external side effects outside Couchbase inside callback |

`@EnableTransactionManagement` cannot fix missing permissions, wrong collections, missing secondary indexes, or an incompatible SDK. It handles only one piece of the entire flow.

## 6. Declaring an Entity with `@Version Long`

Example using bucket `appdata`, scope `loyalty`, collection `accounts`:

```java
package com.example.loyalty.domain;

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
    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

Points to remember:

- `@Id` maps the **document key**; e.g., `account::tenant-a::A101`.
- `@Scope`/`@Collection` point to the storage target; they **do not automatically create** the bucket/scope/collection.
- Spring Data's `@Version` maps **CAS metadata** to support optimistic locking and transaction integration.
- `Long` is the type required by Spring Data Couchbase transaction documentation in the corresponding lines. Do not change it to `Integer` assuming equivalence.
- CAS is an **opaque token**, not an application-incremented `1, 2, 3` counter.
- JSON `schemaVersion`, if present, is a separate business/migration field; it does not replace `@Version`.

Repository:

```java
package com.example.loyalty.repository;

import com.example.loyalty.domain.Account;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

`findById` typically uses KV by full key; queries by JSON fields may use SQL++ and require indexes. Whether an operation runs inside a transaction depends on the context, **not** merely on extending `CouchbaseRepository`.

## 7. Enabling Spring Transactions with Java Configuration

An explicit configuration approach uses `AbstractCouchbaseConfiguration` and `@EnableTransactionManagement`.

```java
package com.example.loyalty.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.config.AbstractCouchbaseConfiguration;
import org.springframework.data.couchbase.repository.config.EnableCouchbaseRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
@EnableCouchbaseRepositories(
        basePackages = "com.example.loyalty.repository")
public class CouchbaseDataConfiguration
        extends AbstractCouchbaseConfiguration {

    @Value("${spring.couchbase.connection-string}")
    private String connectionString;

    @Value("${spring.couchbase.username}")
    private String username;

    @Value("${spring.couchbase.password}")
    private String password;

    @Value("${spring.data.couchbase.bucket-name}")
    private String bucketName;

    @Override
    public String getConnectionString() {
        return connectionString;
    }

    @Override
    public String getUserName() {
        return username;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public String getBucketName() {
        return bucketName;
    }
}
```

This is a **reference configuration** for Spring Data Couchbase when managing configuration explicitly. Spring Boot lines may already auto-configure the cluster, template, repositories, and transaction manager. **Do not copy manual configuration alongside auto-configuration causing duplicate beans** without checking your current application.

Corresponding development environment properties:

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

Never commit real passwords; production requires TLS, a secret manager, least-privilege RBAC accounts, and appropriate timeouts and durability.

### 7.1. What Does `AbstractCouchbaseConfiguration` Provide?

In supporting Spring Data lines, this base configuration creates or registers beans for:

- Couchbase SDK cluster/client factory.
- Mapping context and converters.
- `CouchbaseTemplate` and corresponding operations.
- Repository operations mapping.
- Couchbase transaction manager and `CouchbaseTransactionalOperator` per that version's API.

Do not manually declare another `new CouchbaseCallbackTransactionManager(...)` when an equivalent bean already exists without checking its name, configuration, and override needs. Multiple transaction manager beans of the same type increase the risk of picking the wrong one.

### 7.2. What Does `@EnableTransactionManagement` Do?

This annotation enables Spring transaction advice, typically based on **AOP proxies**. It does not automatically:

- Create a transaction for every method on every bean.
- Bring out-of-context SDK operations into a transaction.
- Merge JPA/PostgreSQL calls with Couchbase into a single distributed transaction.
- Create buckets/scopes/collections or indexes.
- Grant transaction metadata permissions or handle missing data.

For a transactional method to actually work, it must **be Spring-managed** and **called through the proxy**. Versions may use specialized interception for callback transactions, so verify with an integration test.

## 8. Selecting the Right Manager When the Application Has Multiple Datastores

An application might use both `CouchbaseRepository` and `JpaRepository`. In that case, there can be multiple `PlatformTransactionManager` or other transaction management beans.

Example service explicitly selecting the Couchbase manager:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(transactionManager = "couchbaseTransactionManager")
public void transferPoints(...) {
    // Supported Couchbase operations.
}
```

The name `couchbaseTransactionManager` above is the standard bean name commonly published by Spring Data Couchbase; inspect the actual context if the project customizes bean names.

If no manager is specified:

```java
@Transactional
public void transferPoints(...) {
    // Which manager gets selected?
}
```

Spring must resolve a transaction manager from the configuration. When multiple beans exist, ambiguity, picking the wrong default manager, or misconfiguration can occur.

### 8.1. Boundaries That Cannot Be Crossed by Annotation Alone

```text
CheckoutService
   +-- OrderRepository (PostgreSQL/JPA)
   +-- AccountRepository (Couchbase)
```

Putting `@Transactional(transactionManager = "couchbaseTransactionManager")` on the whole method **does not** cause the JPA transaction manager to join the Couchbase transaction. Selecting the JPA manager on the annotation does not cause Couchbase mutations to automatically roll back with JPA either.

If the business operation needs coordination across two datastores, consider **outbox, sagas, idempotency, reconciliation**, or redesigning the source of truth; do not promise ACID across two systems merely because an annotation is present.

### 8.2. Verifying the Actual Manager Bean

You can inspect transaction managers with an integration test that boots the application context:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.transaction.TransactionManager;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class TransactionManagerBootstrapTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void couchbaseTransactionManagerExists() {
        Map<String, TransactionManager> managers =
                applicationContext.getBeansOfType(
                        TransactionManager.class);

        assertTrue(
                managers.containsKey("couchbaseTransactionManager"));
    }
}
```

This test only verifies **the bean is present and properly named** in the context. It does not prove operations actually commit/abort atomically; you must write integration tests manipulating data.

## 9. `@Transactional` Must Go Through a Spring Proxy

This is a common reason developers believe transactions are enabled when in fact no interception runs.

### 9.1. Right Way: Caller Obtains the Service Bean from Spring

```java
@Service
public class RewardControllerService {

    private final TransferService transfers;

    public RewardControllerService(TransferService transfers) {
        this.transfers = transfers;
    }

    public void handleTransfer(
            String tenantId, String sourceKey,
            String targetKey, long amount) {

        transfers.transfer(
                tenantId, sourceKey, targetKey, amount);
    }
}
```

If `TransferService.transfer` is a public method annotated with `@Transactional` and called on the Spring bean/proxy, the interceptor has the opportunity to establish the transaction.

### 9.2. Wrong Way: Self-Invocation

```java
@Service
public class TransferService {

    public void handleRequest() {
        // Direct call within the same class, bypassing the Spring proxy.
        transferInternal();
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transferInternal() {
        // Do not assume the interceptor ran.
    }
}
```

In the default proxy model, `this.transferInternal()` **does not pass through the proxy**. Therefore, do not treat an annotation on an internally invoked method as proof of a transaction.

The usual fix is to move the transactional method into a separate injected Spring service, or use an appropriate verified interception mechanism. Avoid patching it by manually calling `new TransferService()`; that object is not Spring-managed and receives no transaction advice.

### 9.3. Other Structural Traps

- The method is on a class not managed as a Spring bean.
- Placing `@Transactional` on a method that is not proxied/intercepted under the actual configuration.
- Throwing an exception and then catching and **swallowing it inside the method**, allowing the transaction callback to finish "normally."
- Moving write operations onto a thread/asynchronous callback that does not carry the transaction context.
- Using a different transaction manager bean than the Couchbase operations bean used by the repository.
- In reactive code, mixing blocking `block()` or manual subscriptions so the pipeline is no longer in the proper scope.

**The safest approach:** write a rollback integration test and check persisted data after failure, rather than just looking at annotations.

## 10. Transactional Service Example Using `CouchbaseOperations`

`CouchbaseTemplate`/`CouchbaseOperations` provides entity read/write operations mapped by Spring Data. Supported insert, find, replace, and delete operations can join a transaction when executed inside the proper context.

Example using `findById` and `replaceById` to transfer points:

```java
package com.example.loyalty.service;

import com.example.loyalty.domain.Account;
import java.util.Objects;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {

    private final CouchbaseOperations operations;

    public TransferService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long amount) {

        if (amount <= 0 || Objects.equals(
                sourceKey, targetKey)) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }

        Account source = operations.findById(Account.class)
                .one(sourceKey);
        Account target = operations.findById(Account.class)
                .one(targetKey);

        if (source == null || target == null) {
            throw new IllegalStateException(
                    "Missing source or target account");
        }

        if (!authorizedTenantId.equals(source.getTenantId())
                || !authorizedTenantId.equals(
                        target.getTenantId())) {
            throw new IllegalStateException(
                    "Account does not belong to an authorized tenant");
        }

        if (!"OPEN".equals(source.getStatus())
                || !"OPEN".equals(target.getStatus())) {
            throw new IllegalStateException(
                    "Account is not ready");
        }

        if (source.getRewardPoints() < amount) {
            throw new IllegalStateException(
                    "Insufficient points");
        }

        long newTargetPoints = Math.addExact(
                target.getRewardPoints(), amount);
        long newSourcePoints =
                source.getRewardPoints() - amount;

        source.setRewardPoints(newSourcePoints);
        target.setRewardPoints(newTargetPoints);

        operations.replaceById(Account.class).one(source);
        operations.replaceById(Account.class).one(target);
    }
}
```

Explanation:

- `authorizedTenantId` must come from an **authorized authentication context**, never blindly trusting client query parameters.
- Reads and replaces execute **inside a transactional method called through the proxy**.
- Spring Data transaction integration must be configured properly so both operations join the same Couchbase transaction; `@Version Long` maps CAS as documented.
- Do not call `repository.save` or SDK `collection.upsert` outside the context assuming they commit together.
- Place invariant checks and calculations inside the scope that the transaction callback can **retry** upon conflict.
- When the transaction commits successfully, the 110/90 result preserves the 200 total. Without a real transaction, the code risks partial completion.

**Compatibility note:** `CouchbaseOperations`, `findById(...).one(...)`, `replaceById(...).one(...)`, and the transaction manager name must be verified against your deployed Spring Data Couchbase version. The snippet assumes infrastructure beans and repositories are configured accordingly.

## 11. Extending with Repositories Inside an Active Transaction Context

Not every transactional use case must be written purely with Template. Spring Data Couchbase supports a set of repository methods routed through transaction-integrated operations.

Example service structure:

```java
@Service
public class AccountMaintenanceService {

    private final AccountRepository accounts;

    public AccountMaintenanceService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void changeTwoStatuses(
            String accountA, String accountB) {

        Account a = accounts.findById(accountA)
                .orElseThrow();
        Account b = accounts.findById(accountB)
                .orElseThrow();

        a.setStatus("SUSPENDED");
        b.setStatus("SUSPENDED");

        accounts.save(a);
        accounts.save(b);
    }
}
```

**Do not equate "having `@Transactional`" with "every repository method supports transactions."** Verify the version, the actual operation invoked by the repository, and how Spring Data binds it to the transaction context. Special APIs, bulk/stream methods, custom SDK calls, or SQL++ queries may have their own rules and limitations.

If `save` performs an operation different from what `replaceById` expects, or your current module/version does not support that transactional path, use a documented supported operation or switch to an explicit SDK transaction adapter. A rollback test is mandatory before relying on atomicity guarantees in business logic.

## 12. Callback Manager and Rollback Attributes

**`CouchbaseCallbackTransactionManager`** integrates with Spring via a callback transaction model. This introduces several differences compared to the traditional JPA `PlatformTransactionManager`.

Spring Data Couchbase documentation for transaction integration notes:

- Transactions provide **read-committed isolation** within supported scope.
- Custom rollback attributes on `@Transactional` may **not apply the way users expect from JPA**; some docs explicitly state `rollback attributes` are ignored in those releases.
- The callback/method body can be **re-executed** when a transaction fails in retryable situations.

Therefore, **do not** assume you can use `rollbackFor` or `noRollbackFor` with exact JPA semantics across every Couchbase transaction integration version.

Misleading example:

```java
@Transactional(
    transactionManager = "couchbaseTransactionManager",
    noRollbackFor = IllegalStateException.class
)
public void riskyOperation() {
    // Do not infer from this annotation that Couchbase will
    // commit staged mutations when throwing this exception.
}
```

Check your exact version's docs and empirically test actual behavior. For mandatory invariants, design transactional methods so **business or system errors mean never publishing a commit as successful**, and build a reconciliation flow when commit outcomes are uncertain.

### 12.1. Catching Exceptions Inside the Method Can Defeat Rollback Semantics

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void dangerousWorkflow() {
    try {
        performFirstMutation();
        performSecondMutation();
    } catch (RuntimeException e) {
        logger.warn("Failed", e);
        // Swallowing the error makes the method return normally!
    }
}
```

This pattern **should not be used** for an all-or-nothing invariant. The callback may return normally even though the last operation failed; exact semantics depend on the SDK/context. It is better to classify the error and **rethrow** or mark/abort via the corresponding transaction API, then handle the response in an outer layer.

For production code, decide explicitly whether an exception converts to a business error, requires aborting the transaction, or represents an ambiguous commit state.

## 13. Do Not Put External Side Effects Inside a Retryable Callback

Dangerous example:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transferAndNotify(...) {
    // Update two accounts.
    emailService.sendTransferNotice(); // Unsafe!
}
```

If the method body is re-executed by the transaction infrastructure due to a conflict, the email may be sent multiple times or sent before the transaction ultimately aborts. The same applies to:

- Charging through an external payment service.
- Sending Kafka/RabbitMQ messages without deduplication.
- Calling an order-creation API in another system.
- Writing to a JPA datasource outside the transaction.
- Incrementing counters outside Couchbase.

For events that must be emitted **after commit**, consider an **outbox** managed within the source system's consistency boundary and an idempotent consumer; or a saga workflow with compensation. A retryable callback must not contain irreversible side effects.

### 13.1. Idempotency Key for Transfer Commands

A `transferId` such as `transfer::tenant-a::T9001` can be recorded with an insert-only document within the same protected workflow. If the client retries after a timeout, the system looks up the status by ID and does not deduct/credit points again.

Merely checking `existsById(transferId)` before writing is insufficient to prevent race conditions between two concurrent requests; unique recording must be protected **at the mutation itself** and bound to the appropriate transfer logic.

## 14. `CouchbaseTransactionalOperator` for Programmatic Transaction Scopes

Where annotations on service methods are inconvenient, Spring Data Couchbase provides **`CouchbaseTransactionalOperator`**.

Key point: use the **Couchbase-specific operator**, do not assume a generic `org.springframework.transaction.reactive.TransactionalOperator` is equivalent for callback-based transaction integration.

### 14.1. Example with Reactive Operations

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import reactor.core.publisher.Flux;

public Flux<Account> suspend(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String accountId) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(accountId)
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }));
}
```

This snippet demonstrates **wrapping a publisher in the Couchbase transaction operator**, using reactive template operations. `execute(...)` returns a publisher per the corresponding API; subscription activates the pipeline and can re-trigger on resubscribe/retry.

If creating the operator manually, Spring Data docs instruct using:

```java
CouchbaseTransactionalOperator operator =
        CouchbaseTransactionalOperator.create(
                couchbaseCallbackTransactionManager);
```

Rather than forcing a generic reactive operator factory, check the **exact manager type and overloads in Javadoc**. When `AbstractCouchbaseConfiguration` already exposes an operator bean, prefer injecting that bean.

### 14.2. Reactive `@Transactional`

In supporting Spring Data lines, a method returning `Mono<T>` or `Flux<T>` can be annotated with `@Transactional` and participate in a Couchbase transaction via specialized interception. Still, distinguish:

- **Constructing/registering a publisher** differs from **executing/subscribing to a publisher**.
- Operators such as `Mono.when` or `Flux.merge` do not create a transaction by themselves.
- Retry/resubscribe can execute side effects multiple times.
- Never call `block()` on an event loop just to "wait for commit."
- Do not mix reactive APIs with imperative APIs outside the transaction context expecting them to commit together.

Example:

```java
@Service
public class ReactiveAccountService {

    private final ReactiveCouchbaseTemplate template;

    public ReactiveAccountService(
            ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public reactor.core.publisher.Mono<Account> suspend(String key) {
        return template.findById(Account.class)
                .one(key)
                .flatMap(account -> {
                    account.setStatus("SUSPENDED");
                    return template.replaceById(Account.class)
                            .one(account);
                });
    }
}
```

This is a single-document example focused on the interception mechanism. For multiple documents, ensure **all participating publishers** are constructed inside the same supported transaction scope and test failures between mutations.

## 15. Direct Couchbase SDK Transaction API as an Alternative

Not every use case must use Spring `@Transactional`. The Couchbase Java SDK has its own API:

```java
import com.couchbase.client.java.Cluster;

cluster.transactions().run(ctx -> {
    // Use supported SDK transaction operations,
    // e.g., ctx.get(), ctx.replace(), ctx.insert(), ctx.remove().
});
```

Spring Data Couchbase documentation also describes that **supported Spring Data operations can participate inside an SDK transaction lambda** thanks to library integration. For example:

```java
import com.couchbase.client.java.Cluster;
import org.springframework.data.couchbase.core.CouchbaseOperations;

cluster.transactions().run(ctx -> {
    Account account = operations.findById(Account.class)
            .one(accountKey);

    account.setStatus("SUSPENDED");
    operations.replaceById(Account.class).one(account);
});
```

This is a conceptual pattern assuming `cluster` and `operations` are injected/configured on the same Couchbase client infrastructure and the Spring Data version supports corresponding context propagation.

**Do not infer that every SDK call or every repository method automatically joins the transaction.** Operations outside the callback/context, or operation types not supported by transaction integration, may execute independently. For high-reliability code, verify the API and run integration tests on the exact version.

Comparison:

| Approach | Who Creates the Context? | When to Use? |
| --- | --- | --- |
| `@Transactional` + Couchbase manager | Spring transaction interception | Clear transactional services invoked via proxy |
| `CouchbaseTransactionalOperator` | Couchbase operator | Programmatic scope control, especially reactive |
| `cluster.transactions().run(...)` | Java SDK | Direct control over transaction callback/SDK operations |
| `repository.saveAll(...)` without transaction | No shared transaction context | Only when partial results are acceptable |
| Two consecutive `save(...)` calls | No shared transaction context | Does not satisfy cross-document invariants |

## 16. SQL++, Indexes, and Scan Consistency Inside a Transaction

When document keys are known, you can use KV find/replace inside the transaction. When searching by `tenantId`, `status`, or JSON predicates, you may need SQL++ with an appropriate index.

Example:

```sql
SELECT META(a).id AS documentKey, a.rewardPoints
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = "OPEN";
```

An illustrative index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts`(
    tenantId,
    status
);
```

**Distinguish clearly:**

- Standalone SQL++ queries via `cluster.query(...)` **do not automatically** join a Java SDK transaction.
- Queries inside a transaction must use **the API and context supported by your version**.
- Whether derived repository queries join a transaction depends on integration and the executed operation type.
- Secondary indexes still require Index/Query Services and scan consistency considerations; transactions **do not automatically create indexes**.
- `REQUEST_PLUS` helps the index catch up to a query consistency level; it does not turn an out-of-transaction `count` followed by `save` into a transaction.

If the business logic protects an invariant over **a predicate-defined document set** such as a quota, querying `COUNT(*)` and inserting a new key may also require a **quota guard document** or shared conflict design to prevent write skew given actual isolation semantics.

## 17. Timeouts, Durability, Metadata, and Cleanup

The transaction manager is only one piece of the transaction system; operational settings must still be chosen carefully.

### 17.1. Transaction Timeout

A transaction can include multiple KV operations, SQL++ queries, conflict retries, and commit. Too short a timeout causes frequent errors; too long holds resources longer.

Transaction timeout/durability can be configured via the **Couchbase SDK environment/transactions configuration** according to your version's API, not by inventing non-existent Spring properties expecting them to take effect.

A conceptual template:

```text
Cluster environment / transactions config
    timeout: duration suitable for workload
    durability: level meeting fault-tolerance requirements
    metadata location: collection per policy
```

Read the actual API before implementing; there is no single timeout value ideal for every topology.

### 17.2. Durability Does Not Create Atomicity

A mutation with high durability still does not pull another mutation into the same transaction. Atomicity comes from **running in the proper transaction context**; durability is part of the storage acknowledgment policy. Durability levels can impact latency and require adequate replicas/topology.

### 17.3. Metadata/ATR and Clock Synchronization

Couchbase transactions use metadata such as the **Active Transaction Record (ATR)**. The application account needs permissions on the configured metadata collection, not just the accounts collection. Cluster nodes should synchronize time via NTP so cleanup operates reliably.

Never manually delete transaction metadata/ATRs when timeouts occur. Rely on supported cleanup mechanisms and diagnostic tools documented for your version.

## 18. Ambiguous Commit Outcomes and Safe Retries

A client may fail to receive commit confirmation due to a timeout or connection drop during a sensitive phase. In that situation, you cannot infer "exception thrown" equals "everything rolled back."

| Scenario | Meaning | Action |
| --- | --- | --- |
| Transaction commit confirmed | Transaction completed successfully | Return success and `transferId` |
| Business condition rejected before commit | e.g., insufficient points, wrong tenant | Return business error; do not retry indefinitely |
| Confirmed conflict/abort | Eligible for retry per transaction policy | Re-evaluate data in a fresh callback |
| Ambiguous commit | Client does not know final outcome | Look up/reconcile by `transferId` |
| Query timeout or missing index | Infrastructure/query plan error | Optimize/configure; do not treat as "no data" |
| Callback sent side effect before retry | Risk of duplicated side effect | Move to outbox/idempotency |

In point-debit/credit workflows, **retrying the whole request after a timeout** is only safe when an idempotency key and duplicate-handling logic are protected at write time.

A properly wired transaction manager cannot substitute for **business state design** when ambiguous commits occur or callers resend requests.

## 19. Integration Test: Proving `@Transactional` Is Actually Active

This is the most critical step after configuring the manager. Merely asserting the bean exists or seeing the annotation in source code **is not enough**.

### 19.1. Data Setup

In the test collection:

```text
account::tenant-a::A101   rewardPoints = 150, status = OPEN
account::tenant-a::A102   rewardPoints =  50, status = OPEN
```

Before each test, reset both documents in isolation and record their versions.

### 19.2. Add an Intentional Failure Path in the Service

For example, another method on `TransferService`, using the same `CouchbaseOperations`:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void transferThenFail(
        String tenantId, String sourceKey,
        String targetKey, long amount) {

    Account source = operations.findById(Account.class)
            .one(sourceKey);

    if (source == null
            || !tenantId.equals(source.getTenantId())) {
        throw new IllegalArgumentException(
                "Invalid account");
    }

    source.setRewardPoints(
            source.getRewardPoints() - amount);
    operations.replaceById(Account.class).one(source);

    // Inject failure after first mutation, before second mutation.
    throw new IllegalStateException("FORCED_ABORT_FOR_TEST");
}
```

This snippet is for **testing only**; never place an intentional abort path in a production service.

### 19.3. Call Through the Spring Bean/Proxy and Re-Read

```java
@SpringBootTest
class TransferTransactionIntegrationTest {

    @Autowired
    TransferService transfers;

    @Autowired
    AccountRepository accounts;

    @Test
    void abortDoesNotCommitOnlySourceDeduction() {
        assertThrows(
                IllegalStateException.class,
                () -> transfers.transferThenFail(
                        "tenant-a",
                        "account::tenant-a::A101",
                        "account::tenant-a::A102",
                        40));

        Account source = accounts.findById(
                "account::tenant-a::A101").orElseThrow();

        Account target = accounts.findById(
                "account::tenant-a::A102").orElseThrow();

        assertEquals(150L, source.getRewardPoints());
        assertEquals(50L, target.getRewardPoints());
    }
}
```

The example assumes corresponding JUnit 5/Spring Boot Test imports (`Test`, `Autowired`, `SpringBootTest`, `assertThrows`, `assertEquals`). The test must run against **a real Couchbase instance or compatible test container** with transaction support and permissions. Rollback after failure must be verified against persisted storage state, not just in-memory Java objects.

If the test fails (source was deducted by 40), investigate **the selected manager, proxy, operation support, transaction context, and bean wiring** before proceeding with production use cases.

### 19.4. Mandatory Additional Business Tests

1. **Happy path:** transfer 40, result 110/90, total 200.
2. **Insufficient points:** neither account changes.
3. **Cross-tenant:** rejected even if keys exist.
4. **Conflict:** two transfers modify the source concurrently; verify non-negative balance and no duplicated points.
5. **Self-invocation:** prove internal calls bypass interception under proxy configuration.
6. **Multiple managers:** enable JPA and Couchbase, verify the qualifier picks the right one.
7. **Ambiguous commit:** verify `transferId` and safe reconciliation path.
8. **Reactive:** subscribe through operator/context; verify rollback and resubscribe behavior.
9. **Wrong keyspace:** SDK/repository pointing to a different scope/collection must be caught.
10. **Wrong metadata permissions:** error surfaces clearly, not swallowed.

## 20. Common Errors When Enabling Spring Transactions

| Symptom | Possible Cause | Diagnostic Direction |
| --- | --- | --- |
| Importing `CouchbaseTransactionManager` fails to compile | Docs use generic name; API provides `CouchbaseCallbackTransactionManager` | Check Javadoc/dependency for your version |
| `@Transactional` fails to protect two writes | Interception did not run or wrong manager/context | Check `@EnableTransactionManagement`, proxy, and rollback test |
| Internal method call does not trigger transaction | Self-invocation bypasses proxy | Extract to separate service, invoke via Spring bean |
| Manager bean does not exist | Missing configuration/auto-configuration or different version | Check application context and `AbstractCouchbaseConfiguration` |
| Multiple transaction managers | JPA + Couchbase or duplicate beans | Specify manager via qualifier, separate boundaries |
| Service throws exception yet mutation committed | Operation outside context or error swallowed | Check execution path and persisted data |
| `@Version` is null on read entity | Wrong mapping or mismatched entity/operation | Check `@Version Long`, converters, keyspace |
| `save` hits optimistic lock conflict | Stale CAS | Re-read and handle conflict; do not retry infinitely |
| Transactional query hits index error | Missing Query/Index Service or index | Run `EXPLAIN`, check keyspace and query |
| SQL++ just after write misses document | Index not caught up per scan consistency | Choose appropriate consistency, do not confuse with transaction |
| Callback sends email twice | Callback retry or app retry | Use outbox/idempotency |
| Frequent transaction timeouts | Long duration, contention, resource limits, or slow queries | Shrink read/write set, optimize indexes and config |
| Metadata/ATR errors | Wrong RBAC/metadata collection | Verify permissions and transaction cleanup |
| Reactive publisher errors or does not commit | Wrong context, subscribe/resubscribe, or mixed blocking | Use Couchbase operator, test end-to-end |
| `@Transactional` over Couchbase and JPA in same method | No shared distributed transaction | Design outbox/saga/reconciliation |

## 21. Hands-On Exercises

Prepare a Spring Boot app with a test Couchbase instance, bucket `appdata`, scope `loyalty`, collection `accounts`, and two documents A101/A102 initially at 150/50.

**Exercise 1 — Inspect the Manager.** Check your Spring Data version and Javadoc. Identify the actual transaction manager class and bean name created in the application context. Explain the difference between `CouchbaseTransactionManager` (descriptive name) and `CouchbaseCallbackTransactionManager` (class).

**Exercise 2 — Enable Transactions.** Use `@EnableTransactionManagement` with the appropriate Spring Data configuration. Ensure the account repository, template, and manager use the right client factory and bucket.

**Exercise 3 — Implement Service.** Write a public `@Transactional(transactionManager="couchbaseTransactionManager")` method to transfer 40 points, validating tenant, OPEN status, and non-negative balance.

**Exercise 4 — Rollback Test.** Throw a controlled exception after modifying A101 and before A102. Invoke the method from another bean and verify neither value changed after abort.

**Exercise 5 — Self-Invocation.** Call the transactional method from another method in the same class and observe the difference compared to calling through a Spring proxy. Explain the cause.

**Exercise 6 — Multiple Managers.** Add a test JPA datasource. Explicitly select the manager for the Couchbase transaction and verify the JPA manager does not participate in a distributed commit.

**Exercise 7 — Reactive.** Use `ReactiveCouchbaseTemplate` and `CouchbaseTransactionalOperator` to update an account, with an error branch causing abort and a publisher integration test.

**Exercise 8 — CAS.** Have two requests read the same account's version and then save; observe the optimistic locking conflict and explain why CAS alone is insufficient for a two-account transfer.

**Exercise 9 — SQL++.** Create a tenant/status index, test derived queries by status inside/outside a transaction per supported API; distinguish index errors from scan consistency issues.

**Exercise 10 — Side Effects.** Sketch an outbox event for a points transfer; demonstrate why sending an email directly inside the callback can repeat upon retries.

Practice only in a dedicated environment where data can be recreated. Never intentionally fail transactions, delete metadata, or generate high-contention loads on a production cluster.

## 22. Self-Check Questions

1. What is `@EnableTransactionManagement` responsible for, and what is it not responsible for?
2. Is `CouchbaseTransactionManager` always the exact Java import class name in current APIs?
3. How does `CouchbaseCallbackTransactionManager` differ in role from `CouchbaseTransactionalOperator`?
4. Why should you verify the `couchbaseTransactionManager` bean name when using `@Transactional(transactionManager = "...")`?
5. Does a `@Transactional` method called from inside its own class go through the proxy?
6. Are two entities with `@Version Long` sufficient to guarantee an all-or-nothing points transfer?
7. Why does `@Transactional` bound to a JPA manager not automatically roll back Couchbase?
8. Which Spring Data Couchbase operations can typically participate in transaction integration?
9. Does every SDK call inside a Spring transactional method automatically join the same context?
10. Why must Couchbase `rollbackFor`/`noRollbackFor` behavior be checked per version instead of mechanically applying JPA assumptions?
11. Why shouldn't emails be sent inside a retryable callback?
12. When should you use `CouchbaseTransactionalOperator` instead of annotations?
13. Why does `Mono.when(saveA, saveB)` not create a transaction?
14. Does `REQUEST_PLUS` replace a transaction context?
15. Why is an integration test needed after intentionally throwing an error between two mutations?
16. How should ambiguous commits be handled via `transferId`?
17. Why do timeouts, durability, ATRs, and RBAC still affect transactions even after the manager bean is created?
18. When another datastore is involved, how should atomicity boundaries be managed?

## 23. Key Takeaways

**Enabling Couchbase transaction management involves two separate concerns:** turning on Spring transaction interception with `@EnableTransactionManagement`/`@Transactional`, and ensuring **the transaction manager and Couchbase operations join a genuinely supported context**. In current Spring Data Couchbase lines, the Java class is typically **`CouchbaseCallbackTransactionManager`**, while the bean name is commonly `couchbaseTransactionManager`; do not infer the Java import class solely from the generic name.

Declare entities with **`@Version Long`**, invoke transactional methods **through a Spring proxy**, select the right manager when multiple datastores are present, never swallow errors inside the callback, and keep external side effects out of retryable sections. **Repositories, Templates, and the SDK** can be combined in your architecture, but verify which operation paths actually participate in transactions. Ultimately, a rollback integration test under controlled faults—not the mere presence of annotations or beans in source code—proves your configuration protects invariants.

### Reference Documentation to Cross-Check by Version

- [Spring Data Couchbase — Couchbase Transactions](https://docs.spring.io/spring-data/couchbase/reference/6.1/couchbase/transactions.html): requirements, `@EnableTransactionManagement` config, `@Transactional`, operator, and SDK callbacks.
- [JavaDoc — CouchbaseCallbackTransactionManager](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/transaction/CouchbaseCallbackTransactionManager.html): class name, interfaces, and constructors.
- [JavaDoc — AbstractCouchbaseConfiguration](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/config/AbstractCouchbaseConfiguration.html): manager bean, template, and transactional operator.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.spring.com/java-sdk/current/concept-docs/transactions.html): transaction context, retries, durability, cleanup, and SDK limits.

Always select **documentation matching your project's actual dependencies**; never copy APIs or configurations from another version without testing.
