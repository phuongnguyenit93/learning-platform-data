# Version Requirements, Cluster Configuration, and the Entity @Version Field

In the **Transactions** chapter of the **SPRING_DATA_COUCHBASE** module, writing a snippet that transfers points between two documents is only part of the problem. For the result to actually be protected, the environment must also meet **Couchbase Server and Java SDK transaction support**, connection configuration to the right **bucket/scope/collection**, permissions for data and transaction metadata, as well as timeout, durability, and conflict-handling choices.

At the same time, Spring Data Couchbase provides the `@Version` annotation to integrate **CAS (Compare-And-Swap)** into entity writes. This is an important mechanism to prevent overwriting stale data, but **single-document CAS does not automatically create an atomic transaction across multiple documents**. You must clearly distinguish between software versions, entity version fields, and transaction contexts.

This lesson guides you on preparing the environment, correctly interpreting the role of `@Version`, and verifying actual guarantees when combining `CouchbaseRepository`, `CouchbaseTemplate`, the Couchbase Java SDK, SQL++, and the reactive API.

## 1. Learning Objectives

After this lesson, you will be able to:

- List the **compatibility components to check** before using transactions: Couchbase Server, Java SDK, Spring Data Couchbase, Spring Boot, and Java.
- Distinguish support for **KV transactions**, **scope/collection**, and **SQL++ in transactions** according to each version's capabilities.
- Identify the Data, Query, and Index services, buckets, collections, and RBAC permissions required for a transactional flow.
- Explain the role of **transaction metadata/ATR**, durability, timeouts, cleanup, and operational factors affecting transactions.
- Declare `@Version Long` in an entity, read the CAS value managed by Spring Data, and recognize optimistic locking conflicts.
- Point out the difference between **entity version/CAS** and **transaction atomicity** across two or more documents.
- Avoid accidentally placing regular repository calls **outside the transaction context** when using Couchbase Java SDK transactions.
- Design tests for compatibility, CAS, access permissions, conflicts, TTL, ambiguous commits, and retries.

## 2. Three Different Things All Called "Version"

In a Spring Data Couchbase system, the word "version" can refer to three distinct concepts:

| Name | Example | Function |
| --- | --- | --- |
| **Software version** | Couchbase Server 7.x, Java SDK 3.x, Spring Data Couchbase 5.x | Determines APIs, features, and compatibility |
| **Document version/CAS** | Metadata value returned by Couchbase | Detects whether a document has changed since it was read |
| **Business version** | `schemaVersion = 3`, `eventSequence = 24` | Represents schema evolution or event ordering defined by the application |

Do not mix them up:

- Upgrading the server version does not turn `@Version` into a business field counting edits.
- `@Version` does not guarantee that all documents are written together.
- An application's JSON `schemaVersion` field does not replace CAS.
- A system whose versions support transactions still needs **the proper transaction API calls and proper configuration**.

Loyalty points account example:

```text
Document key: account::tenant-a::A101

JSON payload:
  tenantId      = tenant-a
  accountCode   = A101
  rewardPoints  = 150
  schemaVersion = 2

Couchbase-managed metadata:
  CAS           = <opaque token>
```

`schemaVersion` is managed by the application; CAS is document metadata. Do not assume CAS lives inside the JSON and do not manually increment `schemaVersion` to simulate CAS.

## 3. Version Requirements: Check by Feature Used

Lesson examples use **Couchbase Java SDK 3.x** and modern Spring Data Couchbase syntax. For implementation, check the **official compatibility matrix for your specific version set**, rather than arbitrarily pairing the latest versions of each component.

### 3.1. Key Technology Milestones

- **Couchbase Server 6.5** introduced multi-document distributed transactions for KV access. This **does not mean** a 6.5 environment supports all scope/collection or transactional SQL++ examples in this lesson.
- **Couchbase Server 7.0 and later** added the **scope and collection** model. Transactional capabilities related to SQL++ must also be checked separately against the server line and corresponding API.
- **Couchbase Java SDK 3.x** provides a transaction API in the form `cluster.transactions().run(...)`. Class names, options, and configuration methods may differ between minor versions.
- **Spring Data Couchbase 5.x** is commonly used with the Spring Boot 3.x/Java 17+ ecosystem. If your application uses a different Spring Data or Spring Boot line, verify SDK compatibility and the repository/template/transaction APIs.

These milestones serve as learning orientation, **not a guarantee that every version combination within a line is supported**. Production use cases with custom collections and SQL++ inside transactions must be verified against the compatibility matrix of the deployed server/SDK/Spring Data versions.

### 3.2. Pre-Run Verification Matrix

| Component | What to Record | Verification Question |
| --- | --- | --- |
| Couchbase Server | Cluster version and patch level | Does it support the transaction type and keyspace in use? |
| Java SDK | Artifact and version selected by dependency resolution | Does the Transaction API match the code signatures? |
| Spring Data Couchbase | Version in the dependency tree | Do `@Version`, Template, and transaction integration behave as expected? |
| Spring Boot | BOM/auto-configuration version | Does it auto-configure the appropriate Cluster, template, and transaction manager? |
| Java runtime | JDK version | Does it meet the minimum requirement for Spring Boot/Spring Data? |
| Query/Index Service | Topology and server version | Does the transaction require SQL++ queries/secondary indexes? |
| Cluster config | Timeouts, durability, metadata collection | Could the transaction expire or lack metadata permissions? |

**Do not mix SDK 2.x and 3.x examples.** If using `cluster.transactions().run` or `ctx.replace` snippets, verify that the actual dependency provides this API and the server satisfies the required capabilities.

### 3.3. Distinguishing Features from Compatibility

A combination may **connect successfully and perform normal KV reads** yet still be insufficient for the required transaction, for example:

1. `repository.findById(key)` works, but the transaction fails because the server feature is unsupported or metadata configuration is unsuitable.
2. KV transactions work, but queries inside the transaction lack the Query/Index service or required indexes.
3. Entity mapping works, but the application's `@Transactional` selects the **JPA transaction manager**, not a mechanism joining a Couchbase transaction.
4. The SDK supports transactions, but the application user lacks permissions on the transactional collection or metadata collection.

Therefore, a "Couchbase connection succeeded" test only validates the **connection layer**, not that "transactions are configured properly."

## 4. Preparing the Couchbase Cluster for Transactions

Suppose the practice environment is:

```text
Cluster:     couchbase.example.internal
Bucket:      appdata
Scope:       loyalty
Collections:
  - accounts
  - transfers
```

Where:

- `accounts` holds account point balances.
- `transfers` records transfer traces or idempotency keys.
- Transaction metadata can be placed in an appropriate collection based on SDK configuration capabilities and operational requirements.

### 4.1. Services That Must Be Running

| Service | Role | When Needed |
| --- | --- | --- |
| **Data Service** | Reads/writes KV documents; transactions stage/commit supported changes | Essential for KV transactions |
| **Query Service** | Executes SQL++ when a transaction uses queries | Needed if the transactional flow invokes SQL++ |
| **Index Service** | Serves secondary indexes used by SQL++ | Needed when queries rely on indexes |
| **Management/Monitoring services** | Observes status, resources, errors, and latency | Needed for operations and diagnostics |

Do not assume that **Query Service and Index Service must be used in every KV transaction**: a transaction operating solely on known keys may not need SQL++ queries. Conversely, when a use case searches for documents by predicate within a transaction, ensure the corresponding services and indexes are operational.

### 4.2. Bucket, Scope, and Collection

A Couchbase document key is unique **within a collection**, not globally unique across the cluster. Therefore:

```text
appdata.loyalty.accounts:
    account::tenant-a::A101

appdata.loyalty.transfers:
    transfer::tenant-a::T9001
```

are two documents serving different purposes. The application must open the right bucket, scope, and collection, especially when a transaction touches multiple collections.

If `AccountRepository` maps to `loyalty.accounts` while the SDK transaction grabs `bucket.defaultCollection()`, those operations are **not in the same keyspace** even if the key strings match. Collection selection must be verified before concluding a transaction protects the intended data.

### 4.3. Is a Multi-Node Cluster Required?

Do not treat "multiple nodes" as a single syntactic prerequisite to invoke transactions in every environment. A development environment may be deployed differently from production; however, **durability levels, fault tolerance, and topology** will differ.

In production, evaluate node count, service distribution, replicas, storage resources, failover, and required durability levels. A passing test on a simple cluster **does not prove** the availability and resilience of a production cluster.

## 5. RBAC Permissions and Transaction Metadata (ATR)

### 5.1. What Is an ATR?

Couchbase transactions use metadata to track and coordinate transaction state. A key concept is the **Active Transaction Record (ATR)**.

Conceptually:

```mermaid
flowchart LR
    A["Transaction context"] --> B["Read/write business documents"]
    A --> C["Record transaction metadata"]
    C --> D["Track commit/abort status"]
    D --> E["Cleanup / recovery"]
```

ATRs and related metadata help the system manage commit, abort, and cleanup according to Couchbase's transaction mechanism. Applications must never manually edit or delete those metadata documents to "clean up errors" without understanding operational procedures and documentation.

Depending on configuration and SDK version, **transaction metadata may reside in a chosen collection or use the SDK default**. Never assume metadata always resides in the same collection as the business documents being updated.

### 5.2. Access Permissions

The application account needs sufficient permissions to:

1. Read the accounts to be processed.
2. Write or replace accounts inside the transaction.
3. Create/read transfer records if the workflow uses `transfers`.
4. Access transaction/ATR metadata per the SDK mechanism.
5. Execute SQL++ queries if the transaction includes a query step.
6. Access indexes/keyspaces relevant to queries if required by permission policies.

Grant permissions following the **principle of least privilege** on the exact bucket/scope/collection. When a transaction fails due to missing permissions, do not check only the `accounts` collection: also check where the SDK writes metadata and check the `transfers` collection if used.

### 5.3. Metadata Operations and Cleanup

A transaction can be interrupted by process crashes, timeouts, failovers, or lost connections. The transaction SDK/server cleanup mechanism handles incomplete states according to supported policies. You should:

- Configure a stable metadata collection with sufficient permissions and resources.
- Let cleanup processes run according to the SDK-supported mechanism.
- Monitor timed-out/aborted transactions, retries, and abnormal metadata states.
- Never run manual metadata deletion commands as a "quick fix."
- Review migration/cleanup requirements before changing the metadata collection location.

## 6. Spring Boot Configuration: Connection and Keyspace Identification

Example `application.yml`:

```yaml
spring:
  couchbase:
    connection-string: couchbase://couchbase.example.internal
    username: loyalty_app
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: appdata
```

In this example, sensitive credentials come from environment variables; in production, use TLS connections, a secret manager, least-privilege permissions, and certificate configuration per organizational policy. Property names and timeout configuration options may vary by Spring Boot version.

**This is not yet a complete transaction configuration.** It primarily defines the Couchbase connection and bucket. For transactions to run properly, the application must also verify:

- Couchbase Server and the SDK support the chosen transaction type.
- The transaction context is created properly from the cluster/manager.
- Transaction metadata has an appropriate location and permissions.
- Timeouts, durability, and retry/cleanup are configured or intentionally accepted as defaults.
- Repository/Template operations actually participate in the transaction.

### 6.1. Obtaining the Properly Scoped Collection via the SDK

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Scope;

public Collection accountCollection(Cluster cluster) {
    Bucket bucket = cluster.bucket("appdata");
    Scope scope = bucket.scope("loyalty");
    return scope.collection("accounts");
}
```

This pattern is useful when a transaction adapter uses the Java SDK directly inside an application that otherwise uses Spring Data repositories. Verify that the cluster is ready for the bucket and access permissions are granted; the `Cluster` lifecycle should be managed by application configuration rather than opening and closing a new connection per request.

### 6.2. Do Not Use `defaultCollection()` Out of Habit

For an entity annotated with `@Scope("loyalty")` and `@Collection("accounts")`, KV transaction operations must target that exact collection. Avoid:

```java
// Wrong scope if the Account entity is stored in loyalty.accounts:
Collection wrong = cluster.bucket("appdata")
        .defaultCollection();
```

The key `account::tenant-a::A101` in the default collection (if it exists) and in `loyalty.accounts` represent **two different keyspaces**.

## 7. Timeouts, Durability, and SDK Transaction Configuration

Transactions involve multiple steps and must coordinate state. Two critical parameters are **timeout** and **durability**.

### 7.1. Transaction Timeout/Expiration

The transaction timeout limits how long a transaction is allowed to execute according to SDK semantics. In production, account for:

- Network latency between the application and Couchbase.
- Number of documents read/written.
- Conflicts and retries.
- SQL++ queries along with index wait time, if applicable.
- Cluster load and resources.

Setting the timeout too low causes frequent aborts; setting it too high can hold resources and lengthen recovery time. Do not set all transactions to the same huge value to mask slow queries or missing indexes.

### 7.2. Durability Is Not Atomicity

A transaction can have a durability configuration. Durability reflects the acknowledgment and persistence guarantee when failures occur; atomicity reflects that **either all mutations in the transaction are committed, or none are committed as a unit**.

Higher durability can increase cost/latency and has topology requirements. Choose a value based on data loss policy and fault tolerance; do not copy dev configurations to production without verifying replicas and topology.

### 7.3. Configuration Must Be Cross-Checked Against the Exact SDK Version

Transaction options may include:

```text
- transaction timeout/expiration
- durability level
- metadata collection/ATR location
- cleanup behavior
- retry policy and operational thresholds
```

Depending on the version, these options are configured at the SDK/cluster level or via corresponding transaction options. **Do not invent `spring.*` properties assuming Spring Boot will pass them into the Transaction SDK.** Before deploying, inspect the exact API in the dependency you use, test failures/timeouts, and observe the active configuration.

### 7.4. Account for Both Query and KV Timeouts

A transaction might read two keys quickly yet stall because of a SQL++ query lacking an appropriate index. Define both the overall transaction timeout and operation/query timeouts, avoiding conflicting settings that cut off tasks earlier than expected.

## 8. What Is the Couchbase Entity `@Version`?

Spring Data Couchbase supports the annotation:

```java
import org.springframework.data.annotation.Version;
```

When `@Version` is placed on a compatible property in an entity, Spring Data can map the document's **CAS metadata** to the version property and use this value when executing write operations that support optimistic locking.

**CAS (Compare-And-Swap)** is a token enforcing the condition "only modify the document if it has not been modified between the read and the write." CAS is managed by Couchbase, not an application-incremented field.

### 8.1. Example Entity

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
            String id, String tenantId, String accountCode,
            long rewardPoints, String status) {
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

Key details to understand:

- `@Id` holds the **document key**; `@Version` holds the document's **CAS metadata**.
- `Long` is chosen for the example to represent the unversioned state of a new entity; supported types and new-entity detection depend on the Spring Data version.
- Do not add `@Field` and treat the version as a regular JSON attribute.
- Do not manually compute `version + 1` after each edit. CAS is an **opaque token**, with no contract for sequential increments like `1, 2, 3`.
- `@Version` does not replace `schemaVersion` if the application needs JSON data migration.

## 9. Optimistic Locking Flow with `@Version`

Repository:

```java
package com.example.loyalty;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AccountRepository
        extends CouchbaseRepository<Account, String> {
}
```

Typical update flow:

```java
String key = "account::tenant-a::A101";

Account account = repository.findById(key)
        .orElseThrow();

account.setRewardPoints(
        account.getRewardPoints() + 20);

Account saved = repository.save(account);
```

When `findById` reads the document, Spring Data maps the appropriate version/CAS onto the entity. When `save` executes a CAS-protected write, the mutation succeeds only if the document still matches the expected version. After a successful write, the entity/result has its version metadata updated according to the operation.

### 9.1. Two Requests Updating the Same Key Concurrently

```mermaid
sequenceDiagram
    participant A as Request A
    participant C as Couchbase
    participant B as Request B
    A->>C: findById(K)
    C-->>A: points=100, CAS=v1
    B->>C: findById(K)
    C-->>B: points=100, CAS=v1
    A->>C: save(points=110, CAS=v1)
    C-->>A: OK, CAS=v2
    B->>C: save(points=120, CAS=v1)
    C--xB: Optimistic locking conflict
```

After A saves, B holds a **stale version**. If Spring Data applies the CAS condition on step B, B's operation must be rejected instead of overwriting A's change.

In Spring Data, the error is translated into the optimistic locking exception family, commonly `OptimisticLockingFailureException` or a variant depending on the write path. When using the SDK directly, the CAS mismatch exception type may differ. Check and write tests for your exact version.

### 9.2. How to Handle Conflicts

Options depend on the business logic:

1. **Report conflict:** return an error to the client, asking it to reload the latest version before editing.
2. **Recalculate and retry cleanly:** re-read the document, compute from the new state, and attempt to write with the new CAS.
3. **Use another atomic operation:** for an independent counter, consider KV sub-document/counter operations supported by the API.
4. **Switch to a transaction:** when the operation must protect an invariant across multiple documents, not just a single key.

Do not infinitely retry using **the same object holding the old version**. Especially with point additions, enforce idempotency so a single request is not applied twice upon timeouts or retries.

## 10. `@Version` Is Not a Multi-Document Transaction

Suppose you transfer 20 points from A101 to A102 using the repository:

```java
Account from = repository.findById(fromKey).orElseThrow();
Account to = repository.findById(toKey).orElseThrow();

from.setRewardPoints(from.getRewardPoints() - 20);
to.setRewardPoints(to.getRewardPoints() + 20);

repository.save(from);
repository.save(to);
```

Both entities have `@Version`. This only allows detecting **write conflicts on each document individually**. If `save(from)` succeeds and `save(to)` hits a CAS conflict, the change on `from` **does not automatically roll back**.

| Question | `@Version`/CAS | Multi-Document Transaction |
| --- | --- | --- |
| Detects if one document changed since read? | Yes, on CAS-supported operations | Has its own coordination/conflict mechanism |
| Prevents overwriting with a stale copy? | Yes | Possible, per transaction isolation/conflict rules |
| If A wrote successfully and B fails, does A auto-revert? | **No** | Transaction protects atomic commit per contract |
| Protects total points invariant A + B at commit? | **No, only individual CAS** | **Yes**, if all mutations are inside a proper transaction |
| Replaces tenant authorization checks? | No | No |
| Replaces idempotency keys on client retries? | No | No |
| Automatically creates SQL++ indexes? | No | No |

**Both concepts are needed, but at different layers:** CAS can suffice for a single-document update; a transaction is needed when a business invariant requires multiple mutations to commit together.

## 11. Common Mistakes with `@Version`

### 11.1. Manually Setting a Version Value When Creating an Entity

Avoid:

```java
Account fresh = new Account(
        "account::tenant-a::A103",
        "tenant-a", "A103", 0, "OPEN");

// Do not set an arbitrary version number to simulate CAS:
fresh.setVersion(1L);
repository.save(fresh);
```

"New" entity state may be determined by Spring Data partly based on `@Version`, ID, and entity state rules. An arbitrarily assigned version value can cause the framework to choose unexpected behavior or encounter conflicts.

For newly created entities, let Spring Data/the operation create and manage metadata; when **insert-only** semantics are needed, use an API explicitly expressing that the key must not already exist rather than guessing `save` semantics.

### 11.2. Manually Incrementing Version After Editing

```java
// Wrong: version is not an application-side +1 counter.
account.setVersion(account.getVersion() + 1);
```

CAS has no contract as a sequential counter. Manual modification can cause the write to be rejected or corrupt the metadata carried by the entity.

### 11.3. Reusing a Stale Entity After a Mutation Outside Spring Data

Scenario:

```text
T1: Repository reads Account(K), version = CAS1
T2: SDK upsert/replace(Account K) succeeds, CAS changes
T3: Repository save(old entity CAS1)
```

At T3, the stale entity does not reflect the persisted version. Spring Data can detect a conflict based on CAS. When mixing Repository, Template, and SDK, clearly decide which adapter owns **the write** and when the version must be reloaded.

### 11.4. Omitting Version in a DTO and Constructing an Update Entity as New

If a client sends a DTO containing only `id` and `rewardPoints` and the server builds a new entity without a version, you may lose the intended stale-update detection. One solution is for the **server to read the latest entity** by key, check authorization, and apply changes onto the entity carrying the current CAS. If you want to detect whether the **client edited based on an old version**, design a version token/ETag and conditional check policy, rather than just reading the latest and overwriting.

Do not expose CAS tokens as strings with business meaning or let clients infer update ordering. If exposing CAS in an API, control exact serialization/deserialization, access permissions, and verification logic.

### 11.5. Confusing `@Version` with an Event Sequence Number

A system needing a history of "the 10th update" should have a dedicated business field, event log, or sequence. CAS can change due to internal Couchbase conditions and is not an event sequence for every document.

## 12. SDK Transaction Pattern Across Two Accounts

The following example illustrates **Couchbase Java SDK transactions** updating two documents in one transaction context. It does not call `repository.save` inside the callback, because a regular repository does not implicitly join an SDK transaction.

```java
package com.example.loyalty;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public class RewardTransferService {

    private final Cluster cluster;
    private final Collection accounts;

    public RewardTransferService(
            Cluster cluster, Collection accounts) {
        this.cluster = cluster;
        this.accounts = accounts;
    }

    public void transfer(
            String authorizedTenantId,
            String sourceKey,
            String targetKey,
            long points) {

        if (points <= 0 || sourceKey.equals(targetKey)) {
            throw new IllegalArgumentException(
                    "Invalid points transfer request");
        }

        // Tenant must be authenticated/authorized before execution.
        cluster.transactions().run(ctx -> {
            TransactionGetResult source =
                    ctx.get(accounts, sourceKey);
            TransactionGetResult target =
                    ctx.get(accounts, targetKey);

            JsonObject sourceJson = source.contentAsObject();
            JsonObject targetJson = target.contentAsObject();

            if (!authorizedTenantId.equals(
                    sourceJson.getString("tenantId"))
                    || !authorizedTenantId.equals(
                    targetJson.getString("tenantId"))) {
                throw new IllegalStateException(
                        "Account does not belong to an authorized tenant");
            }

            if (!"OPEN".equals(sourceJson.getString("status"))
                    || !"OPEN".equals(targetJson.getString("status"))) {
                throw new IllegalStateException(
                        "Account is not in OPEN status");
            }

            Long sourcePoints =
                    sourceJson.getLong("rewardPoints");
            Long targetPoints =
                    targetJson.getLong("rewardPoints");

            if (sourcePoints == null || targetPoints == null
                    || sourcePoints < points) {
                throw new IllegalStateException(
                        "Invalid source points balance");
            }

            long newTarget = Math.addExact(
                    targetPoints, points);
            long newSource = sourcePoints - points;

            ctx.replace(source,
                    sourceJson.put("rewardPoints", newSource));
            ctx.replace(target,
                    targetJson.put("rewardPoints", newTarget));
        });
    }
}
```

**Conditions for this example to be valid in production business logic:**

- `accounts` points to the `appdata.loyalty.accounts` collection, not the default collection.
- Transactions are supported by the server/SDK and the application account has appropriate permissions.
- The two keys are distinct and belong to the authorized tenant.
- Every operation needing protection uses **`ctx.get`/`ctx.replace` inside the same callback**.
- Do not send emails or messages inside a callback that may be retried by the SDK.
- If the transfer must prevent duplicate execution, include a **`transferId`/idempotency** mechanism and appropriate trace storage boundary.
- The example uses SDK `JsonObject`, which does not automatically apply Spring Data entity converters or `@Version` annotations.

### 12.1. SDK Transactions Do Not Automatically Use Entity `@Version`

`TransactionGetResult` is a read result within an SDK transaction; `ctx.replace` uses the transaction's conflict/conditional mechanism. It **does not go through Spring Data converters** and does not automatically synchronize the `Account.version` property in a previously read Spring Data Java object.

If after the transaction another service needs to update an account via the repository, that service should **re-read the entity** to get the new version/CAS. Do not reuse an old object carrying the pre-transaction CAS.

### 12.2. Do Transactions Require `@Version`?

**Not necessarily.** An SDK transaction can execute via `ctx.get`/`ctx.replace` without a Spring Data entity annotated with `@Version`. Transactions have their own coordination and conflict-handling mechanisms per the supported API.

Conversely, having a repository entity with `@Version` does not mean every `saveAll` or sequence of `save` calls has become a transaction. The two tools solve problems at two different levels.

## 13. `@Transactional`: Must Use the Right Transaction Manager and Execution Path

In Spring applications, `@Transactional` may be very familiar from JPA. However, Couchbase has its own transaction mechanism.

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void transferThroughRepositories() {
    // Do not assume every repository.save()
    // here will join a Couchbase transaction.
}
```

To claim a method has a real Couchbase transaction, verify:

1. Your Spring Data Couchbase version has **transaction integration** suitable for the operations being used.
2. The transaction manager is configured and properly selected by `@Transactional`.
3. Repository/Template operations **join the same transaction context** under that integration.
4. Whether any direct SDK calls sit **outside** the context.
5. Whether exception/rollback rules, timeouts, and reactive/imperative modes match.
6. Whether all touched collections/queries are supported by the transaction API.

If the application simultaneously has a JPA transaction manager and a Couchbase transaction manager, selecting the manager must also be specified explicitly; a JPA transaction cannot implicitly roll back Couchbase mutations.

**Reliable verification method:** write an integration test that intentionally triggers a failure after the first mutation and verify the first document **was not committed as part of an aborted transaction**. Checking that the annotation exists in code is not enough proof.

## 14. SQL++ Inside Transactions Requires the Right Version and Services

An application does not always know every document key upfront; sometimes it needs to look up accounts/reservations by JSON fields.

```sql
SELECT META(r).id AS documentKey,
       r.tenantId,
       r.status
FROM `appdata`.`loyalty`.`reservations` AS r
WHERE r.tenantId = $tenantId
  AND r.status = "ACTIVE";
```

Example index:

```sql
CREATE INDEX ix_reservations_tenant_status
ON `appdata`.`loyalty`.`reservations`(
    tenantId,
    status
);
```

When using SQL++ in relation to transactions:

- **Server/SDK support for transactional queries** is required—do not infer it from KV transactions working.
- Query Service/Index Service and indexes matching the predicate are required; transactions do not create indexes automatically.
- Normal queries via `cluster.query` do not automatically become queries inside an SDK transaction.
- With a supporting SDK, use the transaction-context query API, e.g., `ctx.query(...)` per the signature of your deployed version.
- Repository derived queries outside the transaction context may observe data with different scan consistency and must not be assumed part of the same transaction.
- Read set, write set, conflicts, and predicates must be analyzed against actual isolation semantics, especially when the invariant is a count limit or JSON-field uniqueness.

### 14.1. `REQUEST_PLUS` Is Not a Transaction

In Couchbase, a SQL++ query typically relies on asynchronously updated secondary indexes. A scan consistency level like `REQUEST_PLUS` helps wait for the index to catch up according to query semantics, but **it does not create an atomic commit across multiple documents**.

A sequence like:

```text
COUNT reservation ACTIVE
IF count < quota
    INSERT reservation
```

can still suffer a race condition when two requests run concurrently. If the quota is a mandatory invariant, you may need a transaction updating a **quota guard document** alongside the reservation so competing requests touch a shared coordination document; incrementing a counter with CAS separately and then inserting the reservation separately does not protect the entire workflow.

## 15. Timeouts, Conflicts, Retries, and Ambiguous Commits

A transaction can fail to return success for many reasons:

| Symptom | Cause Category | Action |
| --- | --- | --- |
| SDK reports transactions unsupported | Server/SDK/API incompatibility | Check version and feature matrix |
| Transaction fails before commit | Missing document, invalid business condition, conflict | Classify error and preserve invariant |
| CAS/optimistic locking conflict in repository | Entity holds stale version | Re-read version and recompute if retrying |
| Transaction timeout | Long callback, slow query, high load, many retries | Measure latency, shrink read/write set, optimize queries |
| Metadata/ATR permission error | Account lacks permissions on metadata collection | Audit RBAC on exact keyspaces |
| Transaction commit ambiguous | Client did not receive a clear commit outcome | **Reconcile**, do not assume rollback |
| SQL++ error inside transaction | Missing Query Service/Index or unsupported query | Check indexes, versions, permissions, timeouts |
| Callback sent an event before transaction aborted | External side effect outside transaction | Route events via outbox/idempotency |

### 15.1. The SDK Transaction May Retry the Callback

An SDK transaction can retry the callback per policy when encountering conflicts or certain recoverable errors. Therefore, the callback must be safe to execute **multiple times**:

```java
cluster.transactions().run(ctx -> {
    // Allowed: read/write via ctx per supported API.

    // Do not put here:
    // emailService.sendReceipt();
    // paymentGateway.chargeCard();
    // externalCounter.increment();
});
```

An email or payment charge outside Couchbase does not automatically roll back when a transaction aborts, and may repeat if the callback retries.

### 15.2. A Timeout Does Not Prove Rollback

If connectivity drops during the commit phase, the caller may not know whether the transaction committed or not. Immediately re-running a points transfer can **deduct/credit twice**.

A practical design uses a unique `transferId`, stores a trace/idempotency key within a consistent boundary, and exposes a status lookup API. When encountering an uncertain outcome, reconcile by business key instead of retrying blindly.

### 15.3. Do Not Create Infinite Retry Loops

Retries must have bounds, backoff, and clear error conditions. For invariant errors (insufficient points, wrong tenant, missing data), reject without automatic retries. For transient infrastructure errors, assess mutation safety and outcome clarity before retrying.

## 16. TTL, Durability, and Versioning Under Concurrent Changes

### 16.1. TTL Can Cause Documents to Disappear Mid-Flow

If an account/reservation has a TTL, the document can expire while the application is processing. `findById` returning empty due to expiration differs from an optimistic lock conflict, though both affect the workflow.

Inside a transaction, understand how the API handles deleted/expired documents or out-of-band mutations. Never treat TTL as a mechanism to maintain a quota/counter in another document: Couchbase does not automatically decrement a `quota::tenant-a` document just because a reservation expired.

### 16.2. Setting TTL on Save Can Alter Policy

When moving from Repository to Template or SDK, insert/upsert/replace operations may have separate expiration options. Whether TTL is preserved or reset depends on the respective API and configuration; do not assume `save` or a transaction preserves prior expiration in all cases.

### 16.3. Durability and Version Are Independent

- `@Version` checks whether data has changed.
- Durability specifies storage acknowledgment and fault-tolerance levels.
- Transactions control atomic commit across a set of supported mutations.

None of these mechanisms completely replaces the other two. For instance, a mutation with strong durability and a matching CAS still does not guarantee another mutation succeeds if they are outside a transaction.

## 17. Deployment Model: Repositories for Normal CRUD, SDK Transactions for Special Use Cases

A Spring Data Couchbase application can combine layers:

```text
LoyaltyController
       |
       v
LoyaltyService
       |
       +------------------------+
       |                        |
       v                        v
AccountRepository        TransferTransactionAdapter
(CRUD by key)             (Java SDK transactions)
       |                        |
       +-----------+------------+
                   |
                   v
       appdata.loyalty.accounts
```

Principles:

- Simple profile reads, key lookups, pagination: Repository.
- Single-account update with CAS: Repository or Template with `@Version`.
- Two-account points transfer as one unit: transaction adapter with verified SDK/integration.
- SQL++ queries by attributes: Repository `@Query`/derived query or Template; still requires indexes.
- Side effects outside Couchbase: outbox/events or recovery flow with idempotency.

This separates **business rules** from SDK details while keeping transaction boundaries explicit. There is no need to replace all Repositories with raw SDK just because one use case spans multiple documents.

## 18. Pre-Flight Checklist Before Enabling Transactions

### 18.1. Technical Pre-Flight

1. **Lock down dependencies:** record exact Spring Boot, Spring Data Couchbase, Java SDK, and Java runtime versions.
2. **Verify Couchbase Server:** confirm server version/patch and support for the needed transactions, scopes/collections, and SQL++.
3. **Verify topology:** Data Service; Query/Index if using SQL++; replicas/durability suitable for production.
4. **Verify namespaces:** bucket `appdata`, scope `loyalty`, and collections `accounts`/`transfers` actually exist.
5. **Verify RBAC:** user has read/write permissions on collections and transaction metadata/ATR.
6. **Verify config:** timeouts, durability, metadata collection/cleanup take effect.
7. **Verify mapping:** `@Document`, `@Id`, `@Version Long` use the right imports and data types.
8. **Verify transaction context:** every operation requiring atomicity actually runs inside the context.
9. **Verify SQL++:** proper indexes and query plans; do not treat `REQUEST_PLUS` as a transaction.
10. **Verify failure modes:** conflicts, timeouts, callback retries, and ambiguous commits have handling policies.

### 18.2. Verification Matrix

| Test | Expected Outcome |
| --- | --- |
| `findById` by key in right collection | Entity is read and version/CAS is mapped |
| Write with `save` using valid version | Succeeds, version is updated per Spring Data |
| Two requests hold same CAS then write sequentially | First succeeds, write with stale CAS is rejected |
| Manually increment version `+1` | Never used as a valid mechanism |
| Transaction transferring 40 points A → B | Total points remain unchanged after commit |
| Trigger error before commit | No state is reported as half-completed |
| Transaction uses wrong collection | Test catches wrong keyspace instead of silently writing a different document |
| Missing ATR/metadata permissions | Produces diagnosable error, not treated as "data not found" |
| Transaction query missing index | Test catches Query Service/index error |
| Lost commit acknowledgment | Reconciliation mechanism exists via `transferId` |
| Callback re-runs | External side effects outside Couchbase are not sent multiple times |
| Documents with TTL | Expiration/recovery policy is verified |

## 19. Common Configuration and Mapping Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Repository CRUD works, but transaction fails immediately | Incompatible SDK/server, missing metadata permissions, or wrong context | Check compatibility, RBAC, and actual exception |
| `findById` misses a document visible in Workbench | Wrong bucket/scope/collection or full key | Check `@Scope`/`@Collection` and SDK collection |
| Permission error during commit/cleanup | Missing permissions on metadata/ATR collection | Verify metadata location and RBAC |
| SDK write succeeds, subsequent repository save conflicts | Entity holds stale CAS | Re-read entity/version after SDK mutation |
| `@Version` is always null after read | Wrong mapping/annotation import or incorrect converter | Check entity, data, and repository version |
| Saving a new entity is treated as an update | Manually assigned version/ID and mismatched state detection | Let Spring Data manage it; use insert-only when needed |
| Callback is invoked multiple times | Transaction retry due to conflicts/other conditions | Keep external side effects out of callbacks |
| Slow transactions, rising timeouts | Many documents, high contention, slow queries/indexes | Shrink scope, optimize indexes, measure topology |
| SQL++ query misses recent mutations | Scan consistency/index has not caught up | Distinguish `NOT_BOUNDED`/`REQUEST_PLUS` |
| Transaction committed, yet client reports timeout | Lost commit acknowledgment | Reconcile via idempotency/`transferId` |
| `@Transactional` does not roll back Couchbase | Wrong transaction manager or non-participating operations | Verify manager, integration, and real rollback test |
| CAS has "strange" or non-sequential values | CAS is an internal token, not a counter | Do not perform arithmetic on CAS |
| Dev test passes, production fails durability | Different topology/replicas/durability | Verify cluster tier and config |

## 20. Guided Hands-On Exercises

Prepare a test cluster with bucket `appdata`, scope `loyalty`, and collection `accounts`. Create:

```text
account::tenant-a::A101   rewardPoints = 150, status = OPEN
account::tenant-a::A102   rewardPoints =  50, status = OPEN
```

### Exercise 1 — Record System Versions

List the server version/patch, Java SDK version, Spring Data Couchbase version, Spring Boot version, and JDK. Based on that version's compatibility, confirm support for KV transactions and the example's collections. If using SQL++ in transactions, confirm that capability as well.

### Exercise 2 — Test Optimistic Locking

Read A101 into two entities across two independent requests. Update A first, then use entity B carrying the stale CAS to save. Observe the optimistic locking conflict and verify A's update is not lost.

### Exercise 3 — Distinguish Version from Business Data

Add `schemaVersion = 2` to the JSON. Explain why changing `schemaVersion` does not create an optimistic locking mechanism equivalent to `@Version`. Do not manually increment CAS.

### Exercise 4 — Test Wrong Collection

Intentionally point the SDK to the default collection in a test environment (without writing critical data), while the entity maps to `loyalty.accounts`. Observe the error or data discrepancy and restore the proper collection.

### Exercise 5 — Points Transfer Transaction

Use an SDK transaction to update A101/A102, transferring 40 points, and verify A101 = 110 and A102 = 90. Compare with two consecutive `repository.save` calls and explain the atomicity limitation.

### Exercise 6 — Controlled Failure Injection

Inside the transaction callback, throw an exception after staging the first mutation and before the second mutation. Verify the system does not confirm a half-completed transfer.

### Exercise 7 — RBAC and Metadata

In an authorized test environment, verify the user has permissions on business collections and transaction metadata. Record the error type when permissions are missing and do not treat it as "document does not exist."

### Exercise 8 — Indexes and SQL++

Create an appropriate index for querying reservations by tenant/status and run `EXPLAIN`. Distinguish a missing-index query error from a KV transaction error. Explain why changing scan consistency does not create atomicity.

### Exercise 9 — Retries and Idempotency

Design `transferId = T9001` and a workflow to check whether a transfer has completed after a timeout. Explain why emails should not be sent inside a transaction callback.

### Exercise 10 — Reactive

Sketch a points transfer using a reactive repository. Point out why `Mono.when(saveA, saveB)` is not a transaction; propose using a reactive transaction context supported by the SDK version.

Perform exercises involving writes, deletes, or fault injection only on a dedicated test environment, without interfering with production transaction metadata.

## 21. Self-Check Questions

1. Why might an application succeed at KV reads/writes yet still fail to run transactions as required?
2. Which version components must be cross-checked besides Couchbase Server?
3. Why might the scopes/collections in the examples not work by default on older server lines?
4. What do ATR/transaction metadata serve for, and why does the user need appropriate permissions?
5. Does `@Version` map JSON `schemaVersion` data or CAS metadata?
6. Why must CAS not be treated as a `+1` version counter?
7. If two requests read the same CAS, what happens to the second request when it writes after the first?
8. If `save(from)` succeeds while `save(to)` hits an optimistic locking conflict, is the total points balance automatically restored?
9. Why is `@Version` not a prerequisite for an SDK transaction to operate?
10. Inside `cluster.transactions().run(ctx -> ...)`, why must you not call a regular `repository.save` assuming it belongs to the transaction?
11. When does `@Transactional` take effect in an application using both Couchbase and JPA?
12. Are Query Service and Index Service required for every KV transaction, or only when SQL++ is used?
13. What does `REQUEST_PLUS` guarantee, and what does it not guarantee?
14. Why does an ambiguous commit require reconciliation via `transferId` before retrying?
15. What happens if a transaction callback sends an email and the SDK executes the callback multiple times?
16. How does TTL affect a document used to maintain a business quota?

## 22. Key Takeaways

**Multi-document transactions are only reliable when software versions, cluster configuration, metadata permissions, keyspaces, and the transaction context all meet requirements.** Verify Couchbase Server, SDK, Spring Data, Spring Boot, Java, and Query/Index services for your specific use case. Choose appropriate timeouts/durability and prepare for conflicts, cleanup, retries, and ambiguous commits.

In Spring Data Couchbase, **`@Version` is an optimistic locking mechanism based on a single document's CAS**, not a business counter or a multi-document transaction. Use Repository/Template with `@Version` to detect stale copies; use a **transaction API/context** when multiple mutations must commit together. Do not mix SDK and out-of-context repository calls, do not manually increment CAS, do not treat `@Transactional` as proof that transactions are active, and always test both error paths and concurrency before deploying.
