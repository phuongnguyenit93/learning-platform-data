# Which Repository and Template Operations Can Join a Transaction

In the **Transactions** chapter of **SPRING_DATA_COUCHBASE**, a question that is very easy to answer too quickly is: "If I put `@Transactional` on a service, do all `CouchbaseRepository` and `CouchbaseTemplate` calls inside it automatically become a single transaction?"

**You cannot conclude that solely from the annotation or method name.** For an operation to participate in a Couchbase transaction, it must satisfy three conditions simultaneously:

1. **Supported** by the Spring Data Couchbase transaction integration mechanism in your exact version.
2. **Executed inside the right transaction context** via the corresponding Spring transaction manager, operator, or SDK transaction API.
3. **Accessing the exact data and scope** of the business invariant, including bucket, scope, collection, keys, and write conditions needing protection.

Repositories offer a concise API for CRUD and declarative queries; Template lets you select more explicit operations. Both can be used in the same architecture, yet **not every bulk operation, derived query, SQL++ statement, or direct SDK call shares the same ability to join a transaction**.

This lesson guides you in classifying common operations, building multi-mutation use cases, spotting access paths that risk escaping the transaction, and testing commit/abort outcomes on real Couchbase.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a **transaction-capable API** and **a call actually participating in a transaction**.
- Identify key-based KV operations on Repository and Template suitable for verification inside a Spring-managed transaction.
- Distinguish `findById` from derived queries, `@Query`, `findByQuery`, `countBy...`, and SQL++ executed outside the context.
- Understand why `saveAll`, `deleteAllById`, and "batch"-named methods **do not automatically guarantee all-or-nothing**.
- Combine Repository and `CouchbaseTemplate` in a controlled way when both share the same client infrastructure/transaction context.
- Identify direct Couchbase Java SDK calls that can **bypass a Spring-managed transaction**.
- Use `@Version Long` to support CAS/optimistic locking and distinguish it from multi-document transactions.
- Explain the roles of the Spring proxy, `CouchbaseCallbackTransactionManager`, and `CouchbaseTransactionalOperator`.
- Design integration tests proving that **a failure between two mutations leaves no partially completed state**.
- Classify ambiguous commit errors, missing indexes, TTL issues, wrong collections, and unsafe retries.

## 2. Running Scenario: Transferring Points Between Two Accounts

Suppose tenant A's customer has two loyalty point accounts in Couchbase:

```text
Bucket:     appdata
Scope:      loyalty
Collection: accounts

Key account::tenant-a::A101
  rewardPoints: 150
  status: OPEN

Key account::tenant-a::A102
  rewardPoints: 50
  status: OPEN
```

The user requests to transfer **40 points** from A101 to A102.

Valid completion state:

```text
A101 = 110
A102 = 90
Total points = 200
```

Invariant:

\[
P_{\text{A101}} \ge 0,\qquad
P_{\text{A101}} + P_{\text{A102}} = 200
\]

If only A101 is updated while A102 stays at 50, the total becomes 160. In that state, the system must not declare the points transfer completed successfully.

To protect this business rule, every step affecting total points must reside inside **a single commit unit** supported by Couchbase. You cannot rely merely on two methods being called sequentially in the same service method.

## 3. Three Layers to Distinguish: Method, Context, Invariant

```mermaid
flowchart TB
    A["Use case: points transfer"] --> B["Repository or Template operation"]
    B --> C{"Operation supported\nin transaction?"}
    C -->|"No / unverified"| D["Must not assume atomicity"]
    C -->|"Yes"| E{"Shares the same transaction context?"}
    E -->|"No"| D
    E -->|"Yes"| F{"All mutations of the\ninvariant inside context?"}
    F -->|"No"| D
    F -->|"Yes"| G["Test commit / abort / conflict"]
```

### 3.1. Method-Level Support

An API may exist and succeed in normal mode, yet not be supported identically by transaction integration. For instance, a key-based KV operation executes differently from a derived query over JSON attributes.

### 3.2. Joining the Transaction Context

The exact same `repository.save(entity)` call can:

- Execute an independent mutation when no transaction is active.
- Be coordinated by transaction integration when running inside a supported context.
- Be invoked on another thread/publisher and fall outside the context the developer believes is active.

**API support** and **actual participation** are two separate properties.

### 3.3. Protecting the Full Invariant

Even if two operations are wrapped in a transaction, if a third operation writes an out-of-context document or sends a side effect to another system, the overall workflow still lacks atomicity across all systems involved.

A transaction protects **the supported set of operations within its scope**; it does not automatically form a distributed transaction with PostgreSQL, email, Kafka, or a payment gateway.

## 4. Spring Data Couchbase Entity with `@Version`

The `Account` entity mapped to `appdata.loyalty.accounts`:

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
            String id, String tenantId,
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
    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Components to understand:

- `@Id` maps the **document key**, e.g., `account::tenant-a::A101`. It is not the JSON property `accountCode`.
- `@Scope` and `@Collection` select the keyspace; they **do not auto-create** the scope/collection on the server.
- `@Version Long` allows Spring Data Couchbase to carry the document's **CAS** metadata and use it in supported write operations.
- CAS is an opaque token managed by Couchbase, **not a sequential counter** and not a replacement for a business `schemaVersion` field.
- Having two entities with `@Version` still **does not automatically create a transaction**; CAS is a per-document write condition.

Spring Data Couchbase transaction documentation for lines with Spring transaction integration specifies the `@Version Long` field requirement for participating entities. Always verify requirements and data types against your **actual Spring Data Couchbase version** before deploying.

## 5. Repository: APIs to Classify

Example interface:

```java
package com.example.loyalty;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {

    List<Account> findByTenantIdAndStatus(
            String tenantId, String status);

    long countByTenantIdAndStatus(
            String tenantId, String status);
}
```

`CouchbaseRepository` enables entity CRUD and derived queries. However, do not treat every method as the same kind of operation.

### 5.1. Operations by Document Key

- `findById(id)`: finds **one document by key**.
- `save(entity)`: persists an entity per Spring Data semantics, including new/existing detection and version mapping.
- `deleteById(id)`: deletes one document by key.
- `delete(entity)`: deletes the document identified by the entity, potentially involving state/version depending on the write path.
- `existsById(id)`: checks existence of a key.

This is the **priority group to test** when building transactions on top of Spring Data-supported KV operations. For any specific method, transaction participation must be verified against **the version and implementation path**, not inferred from its name alone.

### 5.2. Operations by JSON Attributes

- `findByTenantIdAndStatus(...)`: queries by `tenantId` and `status`.
- `countByTenantIdAndStatus(...)`: counts matching conditions.
- `@Query`: custom SQL++ queries.
- Paging, sorting, projections, and complex derived methods.

This group typically requires the **SQL++ Query Service** and suitable indexes. It must be evaluated separately: an ordinary SQL++ query **does not automatically become transactional SQL++** simply because the outer service has an annotation.

### 5.3. Multi-Object Operations

- `saveAll(entities)`.
- `deleteAllById(ids)`.
- `deleteAll(entities)`.
- `deleteAll()`.

**Without a transaction context**, a batch can complete partially when a failure occurs midway. **With a transaction context**, you must still verify whether the implementation routes each mutation through supported transaction-aware operations in that context; never infer atomicity from the `All` suffix.

## 6. Template: Operations to Classify

`CouchbaseTemplate` is a lower-level API than Repository while preserving Spring Data entity mapping, converters, and annotations.

Common operation groups:

| Group | Example | Purpose |
| --- | --- | --- |
| Read by key | `findById(Account.class).one(id)` | Read one document |
| Insert by key | `insertById(Account.class).one(entity)` | Insert-only; key must not yet exist |
| Replace by key | `replaceById(Account.class).one(entity)` | Replace an existing document |
| Remove by key | `removeById(Account.class).one(id)` | Remove the identified document |
| General save | Save/upsert operations supported by version | Understand insert/update/upsert semantics |
| Query by attributes | `findByQuery(Account.class).matching(query).all()` | SQL++ via query API |
| Conditional count/check | Query/count operations | May use the Query Service |
| Advanced operations | Expiration, CAS, scope/collection options | Must verify API and supported context |

**Key point:** transaction integration may support a **subset** of `CouchbaseTemplate` operations. Just because a template offers a fluent method does not prove that method has a transactional execution path; pay special attention to SQL++, batch, bulk, and specialized option operations.

## 7. Decision Matrix by Operation and Scope

The following table is for **design and test planning**, not a promise of support for every method in every version. The "Assessment" column indicates **primary candidate** vs. **requires further verification**.

| API | Common Operation Type | Assessment Before Putting in a Transaction |
| --- | --- | --- |
| Repository `findById` | KV read one key | **Primary candidate**; verify context in your version |
| Repository `save` | Write one entity per mapping | **Primary candidate**; verify `@Version`, new/existing state |
| Repository `deleteById` | KV remove one key | **Primary candidate**; test rollback on delete |
| Repository `delete(entity)` | Delete one entity | Check implementation, version/CAS, and context |
| Repository `existsById` | Existence check by key | Usable for checks, **does not prevent TOCTOU** |
| Repository `saveAll` | Multiple write operations | **Do not infer all-or-nothing**; verify each write path |
| Repository `deleteAllById` | Multiple keys | **Do not infer all-or-nothing**; verify by version |
| Repository `deleteAll()` | Broad scope | Avoid in regular use cases; check keyspace |
| Derived `findBy...` | SQL++ by attributes | **Must verify transactional query support** |
| `countBy...`, `count()` | SQL++/aggregation per implementation | Do not treat count as a predicate/quota lock |
| `@Query` | Custom SQL++ | **Must verify query path in context** |
| Template `findById` | KV read entity by key | **Primary candidate** if using transaction-aware operations |
| Template `insertById` | KV insert-only | **Primary candidate**; test duplicate-key/rollback |
| Template `replaceById` | KV replace | **Primary candidate**; check CAS and context |
| Template `removeById` | KV remove | **Primary candidate**; check keyspace/rollback |
| Template `findByQuery` | Query Service | **Must verify separately** SQL++ in transactions |
| SDK `collection.upsert` | Raw SDK KV outside Spring mapping | **Does not by default** join Spring-managed transactions |
| SDK `cluster.query` | Standalone SQL++ | **Does not by default** join SDK transactions |
| SDK `ctx.get`/`ctx.insert`/`ctx.replace`/`ctx.remove` | KV inside SDK transaction callback | **Designed to participate** in that `ctx` context |
| SDK `ctx.query` | SQL++ inside SDK transaction callback | Subject to SDK/server capabilities and transactional query limits |

### How to Use This Table

For each operation you want to use in a use case:

1. **Identify the data path**: KV by document key or SQL++ by attributes.
2. **Read the API reference for your exact dependency**: is that method supported by transaction integration in your version?
3. **Check the context**: Spring-managed manager, operator, or SDK callback? Does any operation escape the context?
4. **Test success and abort**: if A is written and an error is forced before B, what does the final data look like?
5. **Test concurrency**: do CAS/transaction conflicts prevent lost updates and invariant violations?
6. **Test keyspace**: do all operations point to the right bucket/scope/collection?

An integration test on one version combination **does not automatically prove** every other method in the table carries the same guarantee.

## 8. Enabling Spring-Managed Couchbase Transactions

In Spring Data Couchbase lines supporting Spring transaction integration, the manager component is typically **`CouchbaseCallbackTransactionManager`** with a bean named **`couchbaseTransactionManager`**.

```java
import org.springframework.data.couchbase.transaction.CouchbaseCallbackTransactionManager;
import org.springframework.transaction.annotation.Transactional;
```

The descriptive name "CouchbaseTransactionManager" in prose is not necessarily a real importable class name. Check Javadoc and the beans in your context.

Spring transaction management can be enabled via configuration appropriate to the application:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement
public class TransactionConfiguration {
}
```

The configuration above **only illustrates enabling interception**. It does not create the cluster, bucket, operations, or transaction manager if the application lacks the corresponding Spring Data/Boot configuration.

To have a service method use the Couchbase manager:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void performBusinessOperation() {
    // Supported Couchbase operations.
}
```

When multiple managers exist (e.g., Couchbase and JPA), the qualifier selects the bean explicitly. However, **having the annotation and manager bean is still not enough**: the method must be intercepted by the Spring proxy and the operations must share the same context.

### 8.1. When Not to Declare an Extra Manager Yourself

Spring Boot or `AbstractCouchbaseConfiguration` may already provide infrastructure beans in your version. Do not add a new manager just because an old article shows a constructor call; doing so can create duplicate beans or manage a different client factory than the one used by repositories.

Inspect your current application context, `CouchbaseTemplate`/repository wiring, and SDK compatibility before customizing beans.

## 9. Repository Example: Transferring Points at the Service Boundary

```java
package com.example.loyalty;

import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {

    private final AccountRepository accounts;

    public TransferService(AccountRepository accounts) {
        this.accounts = accounts;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenantId,
            String fromKey,
            String toKey,
            long points) {

        if (points <= 0 || Objects.equals(fromKey, toKey)) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }

        Account from = accounts.findById(fromKey)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Source account does not exist"));
        Account to = accounts.findById(toKey)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Target account does not exist"));

        if (!authorizedTenantId.equals(from.getTenantId())
                || !authorizedTenantId.equals(to.getTenantId())) {
            throw new IllegalStateException(
                    "Account does not belong to an authorized tenant");
        }

        if (!"OPEN".equals(from.getStatus())
                || !"OPEN".equals(to.getStatus())) {
            throw new IllegalStateException(
                    "Account is not ready");
        }

        if (from.getRewardPoints() < points) {
            throw new IllegalStateException(
                    "Insufficient points");
        }

        long newTarget = Math.addExact(
                to.getRewardPoints(), points);
        long newSource =
                from.getRewardPoints() - points;

        from.setRewardPoints(newSource);
        to.setRewardPoints(newTarget);

        accounts.save(from);
        accounts.save(to);
    }
}
```

**Conditions for this example:**

- `authorizedTenantId` comes from an **authenticated/authorized context**, never trusting a client-declared tenant string.
- Method `transfer` is **called through the Spring bean/proxy**.
- Bean `couchbaseTransactionManager` is valid and capable of coordinating these repository operations in the deployed version.
- `AccountRepository` maps to `appdata.loyalty.accounts`.
- The `findById`/`save` operations **actually join the same context**, not inferred simply from residing in one Java method.
- Idempotency handling is present if clients may resend the same transfer request.
- A test intentionally throwing after `accounts.save(from)` must show that the source mutation **was not committed as part of an aborted transaction**.

Do not use code examples as proof of atomicity without running integration tests. Some operations or versions have specific limits; if the current combination does not support it, use a documented, verified transactions API path.

## 10. Template Example: Reading and Replacing Two Documents

`CouchbaseTemplate` provides a fluent API for key-based operations. The example below cleanly separates the access path using entity mapping:

```java
package com.example.loyalty;

import java.util.Objects;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TemplateTransferService {

    private final CouchbaseOperations operations;

    public TemplateTransferService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transfer(
            String authorizedTenantId,
            String fromKey,
            String toKey,
            long points) {

        if (points <= 0 || Objects.equals(fromKey, toKey)) {
            throw new IllegalArgumentException(
                    "Invalid request");
        }

        Account from = operations.findById(Account.class)
                .one(fromKey);
        Account to = operations.findById(Account.class)
                .one(toKey);

        if (from == null || to == null) {
            throw new IllegalStateException(
                    "Account does not exist");
        }

        if (!authorizedTenantId.equals(from.getTenantId())
                || !authorizedTenantId.equals(to.getTenantId())) {
            throw new IllegalStateException(
                    "Wrong tenant");
        }

        if (!"OPEN".equals(from.getStatus())
                || !"OPEN".equals(to.getStatus())) {
            throw new IllegalStateException(
                    "Invalid status");
        }

        if (from.getRewardPoints() < points) {
            throw new IllegalStateException(
                    "Insufficient points");
        }

        long newTarget = Math.addExact(
                to.getRewardPoints(), points);
        long newSource =
                from.getRewardPoints() - points;

        from.setRewardPoints(newSource);
        to.setRewardPoints(newTarget);

        operations.replaceById(Account.class).one(from);
        operations.replaceById(Account.class).one(to);
    }
}
```

This snippet illustrates `findById` and `replaceById` on Spring Data Couchbase operations. **Fluent API signatures and the set of transaction-supported operations must be verified per version.** The injected `CouchbaseOperations` must be the one wired with the transaction infrastructure, not a manually created template pointing to another cluster.

### 10.1. When to Choose Template

- Need to express **insert-only**, replace, or remove by key explicitly.
- Need mutation options exposed on Template.
- Want to build a custom repository fragment containing specialized operations.
- Need an adapter testable per use case.

**Do not switch to Template solely to "get transactions."** Repository and Template can share the same Spring Data transaction infrastructure; what matters is **supported operations and context**.

## 11. Combining Repository and Template in One Transaction

A use case can read via Repository and write via Template:

```java
@Service
public class MixedAccountService {

    private final AccountRepository repository;
    private final CouchbaseOperations operations;

    public MixedAccountService(
            AccountRepository repository,
            CouchbaseOperations operations) {
        this.repository = repository;
        this.operations = operations;
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void suspendTwo(String firstKey, String secondKey) {
        Account first = repository.findById(firstKey)
                .orElseThrow();
        Account second = repository.findById(secondKey)
                .orElseThrow();

        first.setStatus("SUSPENDED");
        second.setStatus("SUSPENDED");

        operations.replaceById(Account.class).one(first);
        operations.replaceById(Account.class).one(second);
    }
}
```

This code is only transactionally sound when:

1. **Both Repository and Operations** belong to the same Spring Data Couchbase infrastructure/transaction context.
2. The methods used are operations **supported by transaction integration**.
3. Entities share the expected type and keyspace.
4. Callers invoke through the Spring proxy, the right manager is chosen, and no errors are swallowed.
5. Rollback and conflict tests are run on a suitable cluster.

**You cannot prove points 1–4 merely by compiling the code.** If `repository` uses client factory A while `operations` was manually constructed against cluster B, they may access different data or fall outside the shared transaction context.

### 11.1. Not Every Reference with the Same Key Name Is the Same Document

```text
appdata.loyalty.accounts:
    account::tenant-a::A101

appdata.loyalty.archived_accounts:
    account::tenant-a::A101
```

Two identical key strings in two collections are **two separate documents**. The transaction must target the exact bucket/scope/collection and have permissions on every collection touched.

## 12. Creation: `save` and `insertById` Have Different Meanings

When business logic requires creating a new account **only if the key does not yet exist**, do not merely check `existsById` first and then call `save`.

```java
// Race condition between check and write:
if (!repository.existsById(newAccount.getId())) {
    repository.save(newAccount);
}
```

Two requests can simultaneously observe the key absent. If you need the "key must be empty" condition **at write time**, use an insert-only operation supported by transaction integration:

```java
Account created = operations.insertById(Account.class)
        .one(newAccount);
```

In a workflow needing **account + transfer record** created in the same commit, verify the insert-only operation actually executes inside the transaction context. If a duplicate-key insert causes the transaction to fail, handle it as a business error rather than silently falling back to upsert.

### 12.1. Meaning of `upsert`

`upsert` can insert a new document or overwrite an existing one. That is not semantically equivalent to `insert` or `replace`. Never assume a standalone upsert API joins transactions the same way transaction-SDK-supported insert/replace APIs do.

When a transaction needs to distinguish "already exists" from "does not exist," pick the right operation rather than relying on an `existsById` precheck.

### 12.2. CAS-Conditional Updates

`@Version` on an entity lets Spring Data maintain CAS for appropriate write paths. If you need specialized CAS conditions or SDK options not exposed by Template, use a transaction-aware SDK adapter **within a supported context**, rather than calling standalone `collection.replace(...)` between two Repository calls assuming everything is atomic.

## 13. Deletion in Transactions: By Key vs. By Condition

### 13.1. Deleting by Document Key

`repository.deleteById(id)` and Template remove-by-ID are operations to evaluate in the single-document KV group.

Example business flow "move current document to archive and delete original" involves:

```text
1. Read account in main collection
2. Create archive document
3. Delete source account document
4. Commit if both changes are valid
```

If all three data steps belong to one transaction, ensure the API supports **both inserting the archive and removing the source** inside the same context, even across two different collections. Verify permissions, bucket/scope/collection, and transaction metadata.

### 13.2. Conditional Deletion with SQL++

A `DELETE ... WHERE` statement differs from deleting by a single key:

```sql
DELETE FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = "CLOSED";
```

This is a SQL++ operation over **a predicate-matched set of documents**, not a key-based KV remove. If you want it to join a transaction, verify **transactional query** support in your version and use the proper API/query context.

Do not assume a multi-document SQL++ mutation is always an atomic transaction for **the entire workflow**. In particular, never combine an out-of-context `DELETE WHERE` with an in-context `repository.save` believing both will roll back together.

### 13.3. Pre-Checking Conditions Before Deleting Is Insufficient

```java
if (repository.existsById(id)) {
    repository.deleteById(id);
}
```

Between the check and the delete, the document may be modified or deleted by another request. If business rules require **deleting only an approved version**, you need CAS/conditional writes or an appropriate transaction, not two adjacent API calls.

## 14. `saveAll` and Bulk Operations: Analyzing Scope Accurately

Example:

```java
List<Account> accountsToUpdate = List.of(a101, a102, a103);
repository.saveAll(accountsToUpdate);
```

This method is convenient for writing multiple entities, but there are two very different cases.

**Without a transaction context:**

- Some documents may commit successfully before a subsequent mutation fails.
- Ordering and execution mechanics depend on the implementation.
- An exception does not automatically restore already-written documents.

**With an appropriate transaction context:**

- Verify whether the `saveAll` implementation in your version routes **all mutations** through transaction-aware operations.
- Understand document count limits, timeouts, retries, and conflicts.
- Test failures mid-batch and verify **no partial commits occur**.

### 14.1. Bulk Is Not the Default Transaction Optimization

Do not push 10,000 independent documents into **one giant transaction** merely because `saveAll` is available. That increases latency, conflicts, and resource usage when business rules allow each document to finish independently.

If partial outcomes are acceptable, processing with batches/checkpoints/idempotency and reconciliation is usually more sensible. **Transaction scope must derive from the invariant**, not from the size of a list passed to an API.

### 14.2. `deleteAll()` Has No Tenant Filter

`repository.deleteAll()` may have broad scope depending on entity mapping/implementation. Do not use it assuming it safely deletes only the current tenant's documents.

For bulk deletion in a use case, strictly scope keyspaces, tenant/type conditions, and key sets; design backups/recovery and verify transaction support. Do not treat a transaction as a "shield" against deleting the wrong scope.

## 15. Derived Queries, `@Query`, SQL++, and Transactions

The following queries look like ordinary Repository operations:

```java
List<Account> openAccounts =
        repository.findByTenantIdAndStatus(
                "tenant-a", "OPEN");

long count = repository.countByTenantIdAndStatus(
        "tenant-a", "OPEN");
```

Yet they differ from key-based `findById`: attribute queries typically require SQL++ and secondary indexes.

Example index:

```sql
CREATE INDEX ix_accounts_tenant_status
ON `appdata`.`loyalty`.`accounts`(
    tenantId,
    status
);
```

Corresponding query:

```sql
SELECT META(a).id, a.rewardPoints
FROM `appdata`.`loyalty`.`accounts` AS a
WHERE a.tenantId = $tenantId
  AND a.status = $status;
```

If you want to use these results **to make decisions inside a transaction**, check carefully:

1. Does the query participate in the **transaction context** in your current Spring Data/SDK version?
2. Are the Query Service, Index Service, and an appropriate index present?
3. To what extent does transaction isolation protect the required predicate?
4. Can concurrent mutations alter the result set simultaneously?
5. Are the bucket/scope/collection names and tenant/type filters accurate?

**A derived query syntactically located inside a `@Transactional` method does not prove itself to be transactional SQL++.**

### 15.1. `@Query` Does Not Solve the Context Problem Automatically

```java
import org.springframework.data.couchbase.repository.Query;

@Query("#{#n1ql.selectEntity} " +
       "WHERE #{#n1ql.filter} " +
       "AND tenantId = $1 AND status = $2")
List<Account> findOpenAccounts(String tenantId, String status);
```

The `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` macros assist mapping/type filtering in Spring Data versions supporting this syntax. **They are not transaction-enabling annotations.** For a query to join a transaction, the query path must execute through a supported context API.

### 15.2. SQL++ Inside an SDK Transaction

The Couchbase Java SDK supports querying inside a transaction via a transaction-context API in supporting versions, e.g., `ctx.query(...)`. It differs from calling standalone `cluster.query(...)`.

```java
cluster.transactions().run(ctx -> {
    // Use ctx.get/ctx.replace/ctx.insert/ctx.remove for KV.
    // If SQL++ is needed, use the ctx.query API supported by SDK/server.
});
```

Details on API, isolation, indexes, and supported statements must be checked per version. Never call `cluster.query(...)` inside the callback assuming it automatically attaches to `ctx`.

## 16. Quota Rules: Even Transactional Counts Need Invariant Evaluation

Suppose a tenant may have at most 100 ACTIVE reservations:

\[
N_{\mathrm{ACTIVE}}(\text{tenant-a}) \le 100
\]

Common pattern:

```java
long count = reservationRepository
        .countByTenantIdAndStatus("tenant-a", "ACTIVE");

if (count < 100) {
    reservationRepository.save(newReservation);
}
```

Two concurrent requests can both see `count = 99` and insert two reservations with distinct keys. A stronger SQL++ scan consistency level does not lock the gap between `COUNT` and `INSERT`.

Even if the query and insert execute within a transaction context, evaluate **isolation and conflict detection for set predicates**. A design using a shared **quota guard document** is usually much clearer:

```text
quota::tenant-a
  limit = 100
  occupied = 99

Inside a transaction:
  read quota::tenant-a
  check occupied < limit
  increment occupied
  insert reservation::R501
  commit
```

Requests for the same tenant contend on one quota document, creating a shared conflict point. When a reservation expires via TTL, the workflow must handle decrementing/reconciling the quota; Couchbase does not automatically update a guard document merely because another document expires.

**The transaction API protects participating mutations, but the business invariant must still be modeled properly.**

## 17. Direct SDK Calls Can Escape a Spring-Managed Transaction

When an application uses a Spring Data repository alongside a direct SDK call:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void unsafeMixedWorkflow() {
    repository.save(accountA);

    sdkCollection.upsert(
            accountB.getId(),
            JsonObject.create()
                    .put("rewardPoints", accountB.getRewardPoints()));
}
```

This code is an **anti-pattern** when atomicity is needed: `sdkCollection.upsert` is a direct SDK KV call and **does not by default** join a Spring-managed transaction just because the method has an annotation.

In the Couchbase Java SDK, operations that actually join an SDK transaction are expressed explicitly via `ctx`:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public void suspendTwoSdk(
        Cluster cluster, Collection collection,
        String firstKey, String secondKey) {

    cluster.transactions().run(ctx -> {
        TransactionGetResult first =
                ctx.get(collection, firstKey);
        TransactionGetResult second =
                ctx.get(collection, secondKey);

        JsonObject firstJson = first.contentAsObject();
        JsonObject secondJson = second.contentAsObject();

        ctx.replace(
                first,
                firstJson.put("status", "SUSPENDED"));
        ctx.replace(
                second,
                secondJson.put("status", "SUSPENDED"));
    });
}
```

In this example, all KV mutations belong to **the same SDK transaction context**. However, the SDK works directly with `JsonObject`; it **does not automatically apply** Spring Data converters, annotations, and `Account` entity mapping.

### 17.1. Can Spring Data Operations Be Mixed Inside an SDK Callback?

Some Spring Data Couchbase lines provide transaction integration allowing **supported** Spring Data operations to participate in the SDK context. However, verify the capability in the exact API/version and on the same Couchbase infrastructure.

Never rely on "being inside the lambda" to conclude an arbitrary Repository/Template/SDK operation shares the same context. The safe path is to **choose one documented, verified API path per use case**, then write a rollback test.

### 17.2. Do Not Create a Different Cluster Mid-Transaction

If the repository uses the Spring-configured cluster while a custom SDK adapter builds a new cluster pointing to another bucket, they may not share transaction infrastructure. A method may still read/write documents without errors yet **fail to protect the intended document set**.

Use dependency injection, manage cluster lifecycle centrally, select namespaces from trusted configuration, and verify context propagation.

## 18. Spring Proxy, Self-Invocation, and Transaction Boundaries

A transactional method typically must be **invoked through a Spring AOP proxy**:

```java
@Service
public class TransferEntryPoint {

    private final TransferService transferService;

    public TransferEntryPoint(
            TransferService transferService) {
        this.transferService = transferService;
    }

    public void handleTransfer(
            String tenantId, String fromKey,
            String toKey, long amount) {

        transferService.transfer(
                tenantId, fromKey, toKey, amount);
    }
}
```

The caller injects the `TransferService` Spring bean, allowing the call to pass through transaction advice.

Conversely:

```java
@Service
public class WrongBoundary {

    public void execute() {
        this.transferInternal(); // Self-invocation.
    }

    @Transactional(transactionManager = "couchbaseTransactionManager")
    public void transferInternal() {
        // Annotation may not be intercepted by proxy.
    }
}
```

With default proxy-based Spring AOP, `this.transferInternal()` goes directly to the target, **bypassing the proxy**. An object created via `new WrongBoundary()` is not Spring-managed either.

Other traps:

- `private` methods or `final` methods/classes are not intercepted as expected.
- Calling a transactional method inside a constructor or `@PostConstruct`.
- `@Async`/new threads change execution context and timing.
- Calling repository operations outside the transactional method expecting them to commit together.
- Catching/swallowing exceptions so the callback returns normally.

Transaction boundaries should sit on **public application-service methods** representing a use case, not necessarily every repository method.

## 19. Reactive Repository and Reactive Template

Spring Data Couchbase provides reactive APIs, such as `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`.

```java
package com.example.loyalty;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveAccountRepository
        extends ReactiveCouchbaseRepository<Account, String> {
}
```

When a method returns `Mono` or `Flux`, the publisher may only execute when **subscribed**. You cannot copy imperative thread/context assumptions straight into reactive code.

### 19.1. Coordinating Publishers Does Not Mean a Transaction

```java
Mono<Void> workflow = Mono.when(
        reactiveRepository.save(accountA).then(),
        reactiveRepository.save(accountB).then()
);
```

`Mono.when` coordinates two publishers; **it does not create a transaction**. If one mutation completes while the other fails, there is no automatic rollback guarantee, especially if they are not executed within a reactive transaction context.

### 19.2. Reactive Transactions Must Use a Supported Mechanism

In Spring Data Couchbase lines integrating reactive transactions, `CouchbaseTransactionalOperator` and appropriate interception for reactive service methods are available.

Conceptual example:

```java
import org.springframework.data.couchbase.transaction.CouchbaseTransactionalOperator;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Flux;

public Flux<Account> suspendOne(
        CouchbaseTransactionalOperator operator,
        ReactiveCouchbaseTemplate template,
        String id) {

    return operator.execute(status ->
            template.findById(Account.class)
                    .one(id)
                    .flatMap(account -> {
                        account.setStatus("SUSPENDED");
                        return template.replaceById(Account.class)
                                .one(account);
                    }));
}
```

This snippet **illustrates the transaction operator scope**. Exact `execute` signatures, return types, reactive transaction manager, and supported operations **must be verified per version**; never copy a snippet from another version treating it as a contract.

For multiple documents, all required publishers must reside **inside the same scope managed by the operator**. Do not subscribe to one branch in another service or arbitrarily call `block()` on an event loop.

### 19.3. Reactive Does Not Broaden the Supported API Set

Switching from imperative Repository to Reactive Template does not automatically make `findByQuery` or out-of-context SQL++ statements transactional. Check the **exact reactive operations**, infrastructure, transaction manager, and SDK limits.

Also, retry/resubscribe can cause mutations to re-execute; use idempotency keys and clear error classification.

## 20. `@Version`, CAS, and Concurrency Errors

Suppose two requests both read A101 with initial CAS `v1`:

```mermaid
sequenceDiagram
    participant X as Request X
    participant DB as Couchbase
    participant Y as Request Y
    X->>DB: findById(A101)
    DB-->>X: points=150, CAS=v1
    Y->>DB: findById(A101)
    DB-->>Y: points=150, CAS=v1
    X->>DB: save(points=130, CAS=v1)
    DB-->>X: Success, new CAS
    Y->>DB: save(points=140, CAS=v1)
    DB--xY: Optimistic locking conflict
```

`@Version` helps detect stale copies in CAS-supported Spring Data operations. However:

- CAS **does not** automatically revert a mutation on B when A's write succeeded.
- A transaction has its own conflict/retry detection per SDK and manager.
- Do not increment `version` arithmetically.
- Upon conflict, re-read state and **recompute business logic**, rather than retrying infinitely with an object holding stale CAS.
- For points transfers, retrying the entire request must also check **`transferId`/idempotency** to avoid transferring twice.

Especially when mixing direct SDK calls and Spring Data entities, an SDK mutation can alter CAS and render a previously read `Account` object stale. Re-read or use the proper transaction API.

## 21. Commit, Rollback, Exceptions, and Ambiguous Outcomes

### 21.1. An Exception Does Not Automatically Mean Everything Rolled Back

A `@Transactional` service method can fail due to:

- A business exception before any mutation.
- A CAS conflict or transaction conflict.
- An error between mutations.
- A missing-index query error or timeout.
- An RBAC/metadata error.
- A timeout/lost response during **the commit phase**.

Only when a real transaction context exists and the outcome is determined can we state what committed or aborted. **A single exception does not prove all operations rolled back**, especially with timeouts during commit.

### 21.2. Do Not Swallow Exceptions After the First Mutation

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void unsafeTransfer() {
    try {
        accounts.save(source);
        accounts.save(target);
    } catch (RuntimeException ex) {
        logger.warn("Partial failure?", ex);
        // Wrong: callback/method may exit normally.
    }
}
```

If the framework sees the method finish normally, the state may not match expectations. Some transaction SDKs have mechanisms to auto-mark failure; however, **never build business guarantees on ambiguous error behavior**. Classify and propagate error/abort signals per supported API.

`@Transactional` attributes `rollbackFor`/`noRollbackFor` must be checked per Spring Data Couchbase version because callback-based managers may not apply them identically to JPA managers. Do not use JPA exception rules as evidence for Couchbase rollback behavior.

### 21.3. Ambiguous Commits

When connectivity drops during commit, the caller may not know whether the transaction completed. For a points transfer, blind retries risk **deducting and crediting a second time**.

A production design needs:

```text
transferId = transfer::tenant-a::T9001

COMMITTED: outcome confirmed
REJECTED: business condition not met
UNKNOWN: commit outcome unclear, must reconcile
```

Use a stable `transferId` and a trace/idempotency record protected at mutation time. Do not rely solely on `existsById(transferId)` before writing, as two requests can concurrently see the key absent.

### 21.4. External Side Effects Outside the Transaction

Never send emails, call payment gateways, or emit non-idempotent messages **inside a retryable callback**. Those side effects do not roll back with Couchbase. Consider outbox/sagas and idempotent consumers if they must follow a commit.

## 22. TTL, Namespaces, Indexes, and Transaction Metadata

### 22.1. TTL

A reservation with a TTL can expire while another workflow is updating quota. Couchbase does not automatically decrement another counter/quota document when a document expires. If an invariant requires exact counts, design expiration handling and reconciliation.

Write operations may preserve, update, or reset TTL depending on the API/options. Do not assume `repository.save`, Template replace, and SDK upsert always apply the same expiration policy.

### 22.2. Bucket/Scope/Collection

A transaction protects **only the exact documents the operations actually access**. Identical keys in two different collections are two independent documents.

Verify:

- Do the account repository and Template share the same `appdata` bucket?
- Are `@Scope("loyalty")`/`@Collection("accounts")` mappings applied?
- Does an SDK adapter use `bucket.scope("loyalty").collection("accounts")` or accidentally use `defaultCollection()`?
- When another archive/guard/transfer collection is involved, does the manager have permissions and does the transaction API support accessing it?

### 22.3. SQL++ Indexes

Key-based `findById` generally does not need a secondary index. `findByTenantIdAndStatus` requires a proper SQL++ Query/Index path. Transactions do not auto-create indexes and do not guarantee queries never wait on secondary indexes.

`REQUEST_PLUS` is a query scan consistency option, **not a command to start a transaction**.

### 22.4. ATR, Timeouts, and Durability

Couchbase transactions use metadata such as the **Active Transaction Record (ATR)**. Transactions require appropriate permissions on both business data and metadata. Timeouts, durability, cleanup, networking, and topology all affect commit/abort behavior.

A test checking only that `repository.findById` works does not prove transaction metadata is properly configured.

## 23. Integration Test: Proving an Operation Joined a Transaction

A proper test for a points transfer must inject an error **after the first mutation**, then verify **no partially completed state exists**.

### 23.1. Create an Isolated Fixture

```text
account::tenant-a::A101  rewardPoints = 150
account::tenant-a::A102  rewardPoints = 50
```

Use a test cluster with server/SDK transaction support, existing bucket/scope/collection, and proper metadata permissions. Each test must reset fixtures so it does not depend on other tests.

### 23.2. Test Method Intentionally Aborting

Supplemental example in `TransferService` strictly for testing:

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void subtractThenFail(String sourceKey, long amount) {
    Account source = accounts.findById(sourceKey)
            .orElseThrow();

    if (amount <= 0 || source.getRewardPoints() < amount) {
        throw new IllegalArgumentException("Insufficient points");
    }

    source.setRewardPoints(
            source.getRewardPoints() - amount);

    accounts.save(source);

    // Simulate failure after the first mutation.
    throw new IllegalStateException("FORCED_ABORT_TEST_ONLY");
}
```

Include this method only in test fixtures or test environments; **never expose a failure-inducing public endpoint in production**.

### 23.3. Integration Test Calling Through the Proxy

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
class TransferTransactionIntegrationTest {

    @Autowired
    TransferService transfers;

    @Autowired
    AccountRepository accounts;

    @Test
    void failureAfterFirstSaveDoesNotCommitPartialResult() {
        String sourceKey = "account::tenant-a::A101";
        String targetKey = "account::tenant-a::A102";

        assertThrows(
                IllegalStateException.class,
                () -> transfers.subtractThenFail(sourceKey, 40));

        Account source = accounts.findById(sourceKey)
                .orElseThrow();
        Account target = accounts.findById(targetKey)
                .orElseThrow();

        assertEquals(150L, source.getRewardPoints());
        assertEquals(50L, target.getRewardPoints());
    }
}
```

This test is only meaningful if the initial data was created in an isolated fixture. It confirms **the tested call does not commit the source mutation when the transaction aborts**; it does not yet prove every `@Query`, `saveAll`, or other SDK call also joins the transaction.

### 23.4. Add Tests for Template and Mixed APIs

- Execute `findById`/`replaceById` twice via Template, throwing after the first replace.
- If mixing Repository + Template, throw after one side stages a mutation; verify no partial commit.
- Test `insertById` of a new document alongside another mutation, aborting at the next step; the new key must not be published as created.
- Test remove-by-ID in a transaction then abort; the document must remain once abort is confirmed.
- Test `saveAll` or bulk APIs **separately** if production use cases need them inside a transaction.
- If using `@Query` or `findByQuery` in a transaction, test the SQL++ context and indexes separately.
- Induce concurrent conflicts and verify invariants after all tasks finish.

**Do not check only that the transaction manager bean exists**; the decisive proof is real data state after commit/abort.

## 24. Quick Diagnostic Table

| Symptom | Possible Cause | Action to Take |
| --- | --- | --- |
| `@Transactional` present yet partial write occurs | Method bypassed proxy, wrong manager, or out-of-context operation | Check call path, manager, and abort test |
| Repository `save` joins yet `@Query` does not | KV and SQL++ paths have different transaction support | Verify transactional query support in your version |
| `saveAll` fails mid-batch leaving written docs | No transaction or bulk API did not join context as expected | Check individual mutations, change implementation |
| `findById` works yet derived query fails | Missing secondary index or Query Service | Create index on exact collection, run `EXPLAIN` |
| Template reads/writes different doc than Repository | Wrong bucket/scope/collection or client factory | Check mapping/keyspace/wiring |
| SDK `upsert` still commits when Spring transaction aborts | Standalone SDK call outside context | Use `ctx` or supported integration |
| `@Version` conflict | Entity CAS is stale | Re-read and recompute change if retry is safe |
| Two requests still exceed quota | Count predicate not protected at invariant level | Use guard/counter document and transaction |
| Reactive `Mono.when` writes partially | No reactive transaction context | Use supported operator/manager and test |
| Callback sends email twice | Transaction retry or application retry | Outbox/idempotency |
| Timeout during commit | Outcome may be unknown | Reconcile by `transferId` |
| Transactions fail while KV CRUD works | Incompatible SDK/version/metadata RBAC/ATR/timeout | Check cluster and transaction config |
| `deleteAll()` affects too broadly | Uncontrolled repository scope or conditions | Constrain keyspace/tenant and preflight |
| SQL++ query misses just-written doc | Index/scan consistency | Choose suitable consistency, do not confuse with atomicity |
| TTL skews quota count | Expiration does not update guard document | Build reconciliation/expiry workflow |

## 25. Hands-On Exercises

Prepare a test Couchbase instance at `appdata.loyalty.accounts` with two accounts A101 = 150 and A102 = 50.

**Exercise 1 — Classify APIs.** Create a table from your own code: `findById`, `save`, `deleteById`, `saveAll`, `countBy...`, Template `replaceById`, `findByQuery`, and SDK `collection.upsert`. Label KV, SQL++, bulk, or direct SDK.

**Exercise 2 — Enable Manager.** Verify the application has the appropriate `couchbaseTransactionManager`/manager bean for your version, and `TransferService.transfer` is called through a Spring proxy.

**Exercise 3 — Repository Transaction.** Write a service transferring 40 points via `findById`/`save`. Verify invariant 110 + 90 = 200 after commit.

**Exercise 4 — Intentional Abort.** Throw an exception after the first `save`. Verify A101 remains 150 and A102 remains 50 after abort.

**Exercise 5 — Template Transaction.** Replace the operation path with `CouchbaseTemplate`'s `findById`/`replaceById`. Repeat the abort test.

**Exercise 6 — Mixed Operations.** Read via Repository, replace via Template. Verify shared context and shared collection.

**Exercise 7 — Bulk.** Use `saveAll` with three test accounts; engineer a single-item error and check behavior outside and inside a supported transaction context.

**Exercise 8 — SQL++.** Invoke derived query `findByTenantIdAndStatus` and run `EXPLAIN`; test in-context querying per supported API. Point out differences vs. KV `findById`.

**Exercise 9 — Direct SDK.** Write a snippet intentionally calling `collection.upsert` between two Spring Data calls, proving why atomicity cannot be claimed for the whole workflow. Rewrite using SDK `ctx` where appropriate.

**Exercise 10 — CAS.** Have two requests read A101 simultaneously, one writing first. Observe the optimistic locking conflict with `@Version` and explain why it does not replace a two-account transaction.

**Exercise 11 — Quota.** Have two requests count 99 reservations simultaneously and insert separate documents. Design a quota guard and transaction to enforce the limit of 100.

**Exercise 12 — Reactive.** Compare `Mono.when` with the Couchbase transaction operator. Test failure after the first mutation and verify results via real subscription.

**Exercise 13 — Idempotency.** Create a stable `transferId`, simulate a client timeout, and resend the same request. Prove points are not transferred twice.

**Exercise 14 — Operations.** Record real limits: timeouts, metadata permissions, CAS conflicts, transaction document counts, indexes, and keyspace boundaries.

Practice only on recreatable test data. Never intentionally delete data, drop indexes, or disrupt production transactions.

## 26. Self-Check Questions

1. Why does a method being capable of joining a transaction not mean the current call is actually participating in a transaction?
2. What are the three minimum conditions to protect a multi-document invariant?
3. Which access path does `repository.findById` typically use, and how does it differ from derived `findByStatus`?
4. Why does `saveAll` not equate to all-or-nothing without a transaction context?
5. When is Template `insertById` more appropriate than `save`?
6. What does `@Version Long` help with, and what does it not help with?
7. Why does placing `@Query` on a Repository interface not automatically trigger transactional SQL++?
8. Does `REQUEST_PLUS` replace a transaction context?
9. What happens if the repository uses `loyalty.accounts` while the SDK adapter uses the default collection?
10. Why can a direct SDK `collection.upsert` escape a Spring-managed transaction?
11. How do `ctx.get`/`ctx.replace` differ from ordinary SDK KV calls?
12. When can Repository and Template be combined inside a transactional service?
13. Why can `this.transfer()` bypass `@Transactional`?
14. When both Couchbase and JPA managers exist, why should the manager be specified explicitly?
15. Why can counting 99 reservations and then inserting exceed the quota under concurrency?
16. Does `deleteAll()` automatically scope to the caller's tenant?
17. Does `Mono.when(saveA, saveB)` guarantee an atomic commit?
18. Why shouldn't emails be sent inside a transaction callback that can retry?
19. Does a timeout during commit prove the transaction rolled back?
20. How does a "manager bean exists" test differ from a test that throws after the first mutation?
21. If a Repository test passes while Template is untested, can you conclude another Template operation is also transactional?
22. When should you choose a checkpointed batch instead of a massive transaction?

## 27. Key Takeaways

**Repository and Template do not inherently carry atomicity; only a supported transaction context determines which group of operations can commit together.** Single-document KV paths like `findById`, `save`, `insertById`, `replaceById`, and `removeById` are the primary candidates to evaluate; derived queries, `@Query`, `findByQuery`, counts, bulk calls, and direct SDK calls must be verified individually by version and execution path.

When using **`@Transactional`**, verify that the method is called through a Spring proxy, the right Couchbase manager is used, and operations share the same infrastructure, keyspace, and context. **`@Version`/CAS** detects stale-document overwrites but does not replace multi-document transactions. **SQL++ indexes/scan consistency** address data lookup and visibility, not transactions. In reactive code, merely coordinating `Mono`/`Flux` does not guarantee all-or-nothing.

Before taking a multi-document use case to production, test **successful commits, abort after the first mutation, concurrent conflicts, retries/idempotency, metadata/RBAC, and ambiguous commits**. Only after these verifications can you confirm that specific Repository and Template operations genuinely protect your business invariant.
