# Entity-Level and Per-Operation Durability Configuration in Spring Data Couchbase

> **Chapter:** Write Durability  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; applying bucket/scope/collection design, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify the three places affecting a write's durability: **entity annotations**, **per-mutation options**, and **bucket minimum durability**.
2. Declare `@Document(durabilityLevel = ...)`, `@Durability`, and `durabilityExpression` in Spring Data Couchbase.
3. Use the fluent `CouchbaseTemplate.withDurability(...)` API to set a different level for a specific operation.
4. Use `InsertOptions`, `ReplaceOptions`, and `UpsertOptions` in the Couchbase Java SDK when direct control is needed.
5. Explain why entity annotations do not automatically affect raw SDK commands and are not properties stored in JSON.
6. Distinguish durability from CAS/`@Version`, TTL, SQL++ scan consistency, and transactions.
7. Handle durability errors, timeouts with uncertain outcomes, and retries via idempotency.
8. Test, measure latency, and verify the actual level applied in production.

## 2. Problem: Same OrderDocument, Yet Not All Writes Are Equal

Suppose `commerce.sales.orders` is a collection in an e-commerce system.

~~~json
{
  "tenantId": "42",
  "status": "NEW",
  "total": 1490000,
  "note": "Deliver during business hours"
}
~~~

Different APIs have different needs:

| API | Mutation | What needs confirmation |
|---|---|---|
| `POST /orders` | Create order | No duplicate creation, durability level per RPO |
| `PATCH /orders/{id}/note` | Edit note | Prevent unintended overwrites, reasonable latency |
| `POST /orders/{id}/pay` | Confirm PAID | Valid business transition, prevent lost update, appropriate durability |
| `DELETE /orders/{id}` | Delete per policy | Error handling and idempotency when response is lost |
| `GET /orders?status=PAID` | SQL++ | Index freshness, **not durability** |

You can pick a **default level on the entity** for most operations, then **override** it at critical write points. If the bucket has a minimum durability, the server-side policy is still enforced.

Design is not just picking the strongest enum; you must clarify **which operations**, **what data-loss requirements**, **which timeouts**, and **which retry rules**.

## 3. Three Configuration Layers for Durability

~~~mermaid
flowchart TD
    A["Entity metadata<br/>@Document or @Durability"]
    B["Specific mutation<br/>Template.withDurability or SDK Options"]
    C["Minimum durability on bucket<br/>if version and bucket type support it"]
    D["Couchbase Data Service<br/>durable write protocol"]
    A -->|"Default for Spring Data path"| B
    B -->|"Client request"| C
    C -->|"Effective level"| D
~~~

| Layer | Where is it set? | What does it apply to? |
|---|---|---|
| **Entity** | Spring Data `@Document`/`@Durability` | Mutations using the entity's mapping metadata |
| **Per-operation** | Fluent `CouchbaseTemplate` or SDK `*.durability(...)` | The specific operation invoked, not all writes in the service |
| **Bucket minimum** | Couchbase Server/Capella configuration | All mutations in the bucket per policy semantics |

Spring Data templates can use durability from the entity as a default; `withDurability(...)` lets you choose a specific level at the call site. Bucket minimum is a server-side requirement that cannot be bypassed by a weaker client call. On modern supported versions, Couchbase documentation notes that **the stronger level between client and bucket** is enforced.

The diagram above shows **request resolution**, not three sequential mutations. The server executes the durable-write protocol corresponding to the effective level.

## 4. Recap of DurabilityLevel Values

The Couchbase Java SDK uses the enum in package:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
~~~

Common values: `NONE`, `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, `PERSIST_TO_MAJORITY`.

| Level | Core acknowledgment requirement | What should not be assumed |
|---|---|---|
| `NONE` | No additional synchronous durability requested by client | Replicas received or persisted |
| `MAJORITY` | Mutation acknowledged by a majority of relevant data copies | Active persisted |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Majority **and** persistence on active | Every replica persisted |
| `PERSIST_TO_MAJORITY` | Persistence on a majority of relevant copies | Backups and all failure domains have the data |

In Couchbase, each document maps to a **vBucket**. A vBucket has one active on a Data node and may have replicas on other nodes. Durability requires acknowledgment across those relevant copies, **not** waiting for every node in the cluster.

**Replication** and **persistence** are different: a replica receiving a mutation in memory has not necessarily persisted it. For levels requiring persistence, the bucket type/storage engine must support it.

## 5. Declaring Defaults with @Document

Modern versions of Spring Data Couchbase support the `durabilityLevel` attribute on `@Document`:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors, getters, and setters omitted.
}
~~~

Accurate interpretation:

- `@Document` marks the object to be mapped as a Couchbase document.
- `durabilityLevel` is the **default level for mutation operations via Spring Data mapping** for this entity.
- `@Scope` and `@Collection` identify the keyspace; the bucket usually resides in connection configuration.
- `@Id` is the document ID.
- `@Version` uses CAS/optimistic locking, **not durability level**.

The annotation value is Java-side class metadata. It does not automatically write a `durabilityLevel` field into the JSON body, nor does it alter bucket policy.

### 5.1. Repositories using the annotation

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

~~~java
OrderDocument saved = orderRepository.save(order);
~~~

When the repository uses Spring Data's mapping path for `OrderDocument`, the level on the annotation is used as the default by the framework per supported APIs.

However, looking at `save(order)` alone does not let you conclude the actual level applied by the server. You must check the version, whether the entity is recognized properly, whether another layer overrides it, and what the bucket minimum is.

### 5.2. Annotations do not determine mutation type

`save` may use insert, replace, or upsert depending on `@Version` metadata, entity state, and transaction context. Setting `MAJORITY` does not make `upsert` behave as `insert-only` or automatically detect business duplicates.

Check **write operation semantics** separately from **write acknowledgment level**.

## 6. The @Durability Annotation and Its Relationship to @Document

Spring Data Couchbase also provides the annotation:

~~~java
import org.springframework.data.couchbase.core.mapping.Durability;
~~~

In supported versions, `@Durability` has `durabilityLevel` and `durabilityExpression`; `@Document` provides corresponding alias attributes.

Standalone declaration example:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Durability;

@Document
@Durability(durabilityLevel = DurabilityLevel.MAJORITY)
public class AuditEventDocument {
    // @Id, fields, and accessors...
}
~~~

In a typical codebase, `@Document(durabilityLevel = ...)` may be preferred so the contract is easy to see. Do not configure annotations of the same kind with conflicting values and expect Spring Data to merge them by an unverified rule.

### 6.1. Pay attention to packages

- `org.springframework.data.couchbase.core.mapping.Durability` is a **Spring Data annotation**.
- `com.couchbase.client.core.msg.kv.DurabilityLevel` is an **SDK enum**.

An entity annotated with `@Durability` does not make `Collection.insert(id, JsonObject)` from the raw SDK read Spring's metadata; the direct SDK uses its own options.

## 7. Configuring from a Property Source with durabilityExpression

When you want the same code with different levels per runtime environment, you can use `durabilityExpression`.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(durabilityExpression = "${app.couchbase.order-durability}")
public class OrderDocument {

    @Id
    private String id;

    private String status;

    // Other fields/accessors...
}
~~~

Example `application.yml`:

~~~yaml
app:
  couchbase:
    order-durability: MAJORITY
~~~

The property value can be configured via profiles or secret/configuration management workflows.

**Limitations from Spring Data Couchbase Javadoc:**

- `durabilityExpression` supports **Spring property placeholder resolution** via `PropertyResolver`.
- **SpEL is not supported** for this attribute.
- Configure **only one of**: `durabilityLevel` or `durabilityExpression`.
- A missing or malformed enum property can cause invalid configuration; test startup and actual writes.

Correct: `"${app.couchbase.order-durability}"`. Do not try to use an expression like `"#{someBean.choose(order)}"` to choose per entity instance—that is not a per-request durability API.

### 7.1. Dynamic configuration vs. dynamic per-request

Property sources separate values across environments/deployments. It is **not** a mechanism that automatically raises the level when `order.status` transitions to `PAID`. To select per use case, use per-operation options or appropriate entity/keyspace design.

## 8. Limitations of Repository save When Overriding

`CouchbaseRepository.save(entity)` does not take a `DurabilityLevel` parameter in its standard call signature. If you only need a uniform default, an annotation is concise.

If a critical endpoint needs a level different from the default, practical choices are:

1. Use fluent `CouchbaseTemplate` to set `withDurability(...)` for the operation.
2. Use the corresponding reactive template if the application uses Reactor.
3. Use Java SDK mutation options when lower-level metadata/semantics are required.
4. Design separate keyspaces/policies if the requirements of two data types differ significantly.

Do not try placing `@Durability` on **an arbitrary method** and assume Spring Data will switch levels per call: check the annotation's target and mechanism. `@Durability` is designed for types/annotation types, not arbitrary service methods.

## 9. Per-Operation with CouchbaseTemplate

The fluent template API provides `withDurability(...)`:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public class OrderWriter {

    private final CouchbaseTemplate template;

    public OrderWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument upsertOrder(OrderDocument order) {
        return template
                .upsertById(OrderDocument.class)
                .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
                .one(order);
    }
}
~~~

The pattern `upsertById(Entity.class).withDurability(level).one(entity)` expresses a specific level for **one operation** in Spring Data Couchbase. According to template documentation, if not overridden, the default durability from `@Document` is used.

### 9.1. With insert-only

~~~java
OrderDocument created = template
        .insertById(OrderDocument.class)
        .withDurability(DurabilityLevel.MAJORITY)
        .one(order);
~~~

`insertById` targets creation and rejects duplicate IDs per operation semantics. `upsertById` can replace an existing document; do not use unconditional upsert for APIs needing duplicate prevention.

### 9.2. With replace/update

Fluent APIs `replaceById`, `removeById`, and `mutateInById` may support `withDurability(...)` depending on the Spring Data version. When replacing an entity that has `@Version`, you must also check CAS and how the framework applies optimistic locking.

Nothing in `withDurability(PERSIST_TO_MAJORITY)` checks whether the `NEW → PAID` state transition is valid. **Durability, CAS, and business rules** are three independent concerns.

### 9.3. Scope of an override

An override does not change the class annotation and does not carry over to the next repository call. If you want to protect the entire workload, evaluate entity defaults or bucket minimum with DBA/SRE.

## 10. Matrix for Choosing Defaults and Overrides

| Case | Entity default | Override to consider |
|---|---|---|
| Regenerable draft order | Per order type's RPO | Likely unnecessary |
| Critical PAID confirmation | `MAJORITY` if suitable for whole entity | `PERSIST_TO_MAJORITY` or another level after evaluation |
| Notes/tags | Per entity contract | Only if a separate SLA exists |
| Audit events | Can use separate entity/keyspace | When individual events have different risk levels |
| Temporary session/cache | Per lower data-loss cost | Do not default to the strongest level |

These are examples for decision-making, not a rule that all payments must use one fixed level. Explicitly state **failure scenarios, RPO, latency SLOs, backups, and retryability**.

### 10.1. Entity defaults work well when

- Mutations on the entity share similar value and RPO.
- You want to reduce repeated configuration across multiple repositories.
- You have tested that the framework version applies the annotation properly.
- Reviews catch any direct SDK paths that bypass metadata.

### 10.2. Per-operation overrides work well when

- Only a few critical events need to wait for a stronger level.
- You want reading the call site to make the durability contract obvious.
- Different endpoints have separate monitoring and retry policies.
- Bucket minimum does not impose unexpected extra requirements.

## 11. Java SDK: Direct Mutation Options

Couchbase Java SDK 3.x has `InsertOptions`, `ReplaceOptions`, `UpsertOptions`, and corresponding options for other mutations.

Assume `orders` is a `com.couchbase.client.java.Collection` connected to `commerce.sales.orders`.

### 11.1. Insert with durability

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import com.couchbase.client.java.json.JsonObject;

String id = "tenant::42::order::1001";

JsonObject body = JsonObject.create()
        .put("tenantId", "42")
        .put("status", "NEW")
        .put("total", 1490000);

var inserted = orders.insert(
        id, body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

This is a **create-only** mutation; duplicate IDs raise an error. Using durability does not automatically add an idempotency key, so a stable ID design is still required.

### 11.2. Replace with CAS

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var old = orders.get(id);
var next = old.contentAsObject().put("status", "PAID");

var saved = orders.replace(
        id,
        next,
        replaceOptions()
                .cas(old.cas())
                .durability(DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
);
~~~

- `cas(old.cas())` prevents replacing based on a version that has already changed.
- `durability(...)` requires majority and active persistence conditions.
- Business logic must still verify whether `NEW` is allowed to transition to `PAID`.

### 11.3. Upsert with a different level

~~~java
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

orders.upsert(
        "tenant::42::order::summary-1001",
        summaryBody,
        upsertOptions().durability(DurabilityLevel.PERSIST_TO_MAJORITY)
);
~~~

Upsert is not equivalent to insert-only. If the operation must avoid overwriting existing data, use the appropriate operation and CAS.

### 11.4. Delete is also a mutation

~~~java
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

orders.remove(
        id,
        removeOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

Do not assume remove needs no durability just because there is no new body; confirming a deletion and ensuring it survives failures is also a data requirement.

## 12. Annotations Do Not Affect Direct Java SDK Calls

Consider:

~~~java
@Document(durabilityLevel = DurabilityLevel.PERSIST_TO_MAJORITY)
public class OrderDocument {
    // ...
}
~~~

And another call:

~~~java
// Using Couchbase Java SDK Collection with a JsonObject body.
orders.insert(id, jsonBody);
~~~

The raw SDK call **does not read** annotations on `OrderDocument`. It is governed by the mutation options passed, SDK/server defaults, and bucket minimum.

If the application mixes repositories with direct SDK calls:

1. Ensure the same bucket/scope/collection and document ID.
2. Ensure the JSON body matches mapping conventions, including discriminator fields such as `_class` if present.
3. Determine which path manages CAS/expiry.
4. Test requested durability for each path.
5. Avoid two writers using different serialization mechanisms, which can cause lost fields or mismatched repository reads.

## 13. Bucket Minimum Durability

Supported Couchbase Server/Capella versions can enforce **minimum durability** at the bucket level.

~~~text
Bucket commerce: minimum MAJORITY
OrderDocument: default MAJORITY

Operation A: repository.save -> entity default
Operation B: template.withDurability(PERSIST_TO_MAJORITY)
Operation C: SDK upsert(...NONE)
~~~

On the server, the minimum policy still binds. A client cannot pass `NONE` to guarantee that a write is acked more weakly than the bucket setting.

| Entity default | Operation override | Bucket minimum | What to understand |
|---|---|---|---|
| `MAJORITY` | None | Not separately set | Uses Spring Data default if via mapping path |
| `MAJORITY` | `PERSIST_TO_MAJORITY` | `MAJORITY` | Operation requests a stronger level |
| `PERSIST_TO_MAJORITY` | `MAJORITY` | `MAJORITY` | Override is selected; review whether downgrading below default is permitted |
| `NONE` | None | `MAJORITY` | Server policy enforces minimum level |
| `MAJORITY` | `NONE` | `PERSIST_TO_MAJORITY` | Must not conclude effective level is NONE |

This is a logical evaluation table. Always verify support and actual behavior for your version, bucket type, and SDK.

### 13.1. Why can bucket policy have a wide impact?

A bucket may contain multiple collections used by multiple services. Raising minimum durability changes the cost of **every affected mutation**, not just one checkout endpoint.

Before changing it:

- List services and mutation rates.
- Check replica availability and storage engine.
- Measure write p95/p99, error rates, and throughput.
- Clarify business RPO.
- Have a rollout/rollback plan and notify workload owners.

## 14. Legacy persistTo/replicateTo Configurations

The `@Document` Javadoc also mentions `persistTo` and `replicateTo` from legacy systems. These relate to a replica-count acknowledgment model with **client-verified durability**.

On modern servers supporting Sync Writes, Spring Data documentation guides users toward `durabilityLevel()`. Do not conflate the two configuration models:

~~~text
Legacy:
  persistTo / replicateTo

Modern:
  durabilityLevel / durabilityExpression
~~~

When upgrading an older project:

1. Identify Spring Data, SDK, and server versions.
2. Map legacy code/annotations to server-enforced durability mechanisms.
3. Do not merely rename properties and assume timeout/visibility behavior stays identical.
4. Test on a supported environment with rollback ready.
5. Do not combine conflicting options if the API does not define the desired semantics.

For new applications, prefer **synchronous durability via `DurabilityLevel`** when supported by the bucket type and server.

## 15. CAS and `@Version` Differ from DurabilityLevel

A document can be edited by two requests:

~~~text
T0: order.status = NEW, CAS = V1
T1: A reads V1, plans PAID
T2: B reads V1, plans CANCELLED
T3: A replaces with CAS V1 -> success, CAS V2
T4: B replaces with CAS V1 -> CAS mismatch
~~~

`@Version`/CAS helps prevent lost updates when code checks the version. Durability helps an **accepted** mutation satisfy replica/persistence acknowledgment conditions. Neither automatically validates that the `NEW → PAID` transition satisfies business rules.

| Mechanism | Solves | Does NOT replace |
|---|---|---|
| `@Version` / CAS | Concurrent updates on a single document | Replication/persistence |
| `DurabilityLevel` | Mutation acknowledgment conditions | CAS and validation |
| `insert` + stable ID | Preventing duplicate IDs on create-only | Durability |
| Couchbase Transactions | Atomicity for a group of multi-document mutations | Backups/external side effects |

On a CAS conflict, you must **re-read the document and re-evaluate business rules**, rather than blindly retrying the same body with the new CAS. High durability cannot fix broken business invariants.

## 16. TTL/Expiry Remains Independent

A session can be written with `MAJORITY` yet still expire after 30 minutes. TTL is lifecycle metadata, not a durability level.

~~~java
import java.time.Duration;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

sessions.upsert(
        "session::abc123",
        sessionBody,
        upsertOptions()
                .expiry(Duration.ofMinutes(30))
                .durability(DurabilityLevel.MAJORITY)
);
~~~

Distinguish:

- `expiry(...)`: when the document expires.
- `preserveExpiry`/`touch` when supported: keeps or modifies expiration.
- `durability(...)`: write acknowledgment condition.
- `@Version`/CAS: version-based write protection.
- Backup/restore: recovery after failures beyond replica scope.

A Spring Data mapping path may manage TTL differently from an SDK JSON path. Verify **actual expiry metadata** when mixing both write paths, rather than inferring solely from a JSON `expiresAt` field.

## 17. SQL++/GSI Freshness Is Not Write Durability

~~~text
T0: insert order::1001 with PERSIST_TO_MAJORITY -> success
T1: SQL++ WHERE status = "PAID" -> order not visible yet
T2: Index Service catches up with mutation
T3: Subsequent query sees the order
~~~

GSI can be updated asynchronously. A mutation durable at a given level does not make SQL++ indexes catch up immediately.

~~~sql
SELECT META(o).id AS id, o.status
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = "42"
  AND o.status = "PAID";
~~~

| Need | Right mechanism |
|---|---|
| ID already known | KV `get(id)` or repository `findById` |
| List tolerates delayed updates | SQL++ `not_bounded` |
| Wait for index to catch up to mutations before query | `request_plus` |
| Wait for one or a few known mutations | `consistentWith(MutationState)` |

Do not enable strong durability to fix index lag; nor use `request_plus` to turn a mutation into persist-on-majority.

## 18. Reactive Template and SDK

The Spring Data Couchbase reactive template provides a similar fluent API on supported versions:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Mono;

public class ReactiveOrderWriter {
    private final ReactiveCouchbaseTemplate template;

    public ReactiveOrderWriter(ReactiveCouchbaseTemplate template) {
        this.template = template;
    }

    public Mono<OrderDocument> persist(OrderDocument order) {
        return template
                .upsertById(OrderDocument.class)
                .withDurability(DurabilityLevel.MAJORITY)
                .one(order);
    }
}
~~~

The direct Reactive Java SDK also accepts options:

~~~java
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> write = orders.reactive().insert(
        id, body,
        insertOptions().durability(DurabilityLevel.MAJORITY)
);
~~~

The two write paths may differ in JSON mapping, CAS, and TTL. Reactive execution does not change server-enforced durability.

### 18.1. Retry/resubscribe

`retryWhen` can re-subscribe to the write publisher. If the server committed the first attempt yet the response was lost, the next subscription can cause duplicates or CAS conflicts.

You need stable IDs, bounded retries, clear deadlines, idempotency, reconciliation, and concurrency limits. Backpressure helps manage load—it does **not** automatically provide durability or transactions.

## 19. Multi-Document Transactions Have Separate Configuration

Suppose a workflow needs:

~~~text
- insert order::1001
- replace inventory::sku-A1
- insert payment-record::1001
~~~

Three separate mutations, even if all use `PERSIST_TO_MAJORITY`, **are not a transaction**. If the third mutation fails, the first two changes may still remain.

Couchbase Transactions have their own durability, timeout, isolation, and retry APIs/configurations per version. Do not assume a transaction picks the "strongest level" by reading different `@Document` annotations.

When using transactions:

1. Confirm the actual transaction manager/SDK Transactions API.
2. Check which mutations fall inside the boundary.
3. Cross-check transaction durability and bucket minimum.
4. Handle retries/conflicts; the callback may execute again.
5. Do not call payment gateways, send emails, or publish non-idempotent events inside the callback.
6. Use saga/outbox/idempotency for side effects outside Couchbase as appropriate.

Durability does not replace multi-document atomicity, nor does it make external systems part of the transaction.

## 20. Exceptions and Timeouts at Two API Layers

Spring Data may translate errors via the `DataAccessException` hierarchy; the direct SDK has its own exception hierarchy. Therefore, check the error types received at the abstraction you use, rather than assuming catching SDK exceptions works identically everywhere.

| Outcome | Meaning | Handling |
|---|---|---|
| Success | Mutation completed per contract/effective level | Continue workflow |
| Duplicate on insert | ID already exists | Reconcile idempotency; do not arbitrarily change ID |
| CAS mismatch | Stale read | Re-read and check state transition |
| Durability impossible/unavailable | Level or cluster cannot satisfy | Check bucket/replicas, notify DBA/SRE |
| Timeout/ambiguous | May have committed while response was lost | Read back by ID, reconciliation |
| SQL++ doesn't see write | GSI hasn't caught up or wrong query | Check KV, index, and scan consistency |

Never assume timeout equals failed mutation. Equally, never treat a durability error as success without verifying confirmation evidence.

### 20.1. Do not auto-downgrade levels

If a write requires `PERSIST_TO_MAJORITY` and cannot complete, immediately retrying with `NONE` can alter business RPO. This must be an explicit policy-approved decision, not a default error-handling branch.

## 21. Ambiguous Outcomes and Idempotency

A response can be lost after the server commits:

~~~mermaid
sequenceDiagram
    participant App as order-service
    participant SDK as Couchbase SDK
    participant A as Active vBucket
    participant R as Replica
    App->>SDK: INSERT + MAJORITY
    SDK->>A: KV Mutation
    A->>R: Replicate/confirm
    R-->>A: Condition satisfied
    Note over A,R: Mutation may have committed
    A--xSDK: Response lost over network
    SDK-->>App: Timeout / ambiguous outcome
~~~

If the API catches a timeout and generates a new ID to retry, it can create two orders for one checkout even when the first mutation was very durable.

~~~text
POST /checkout
Idempotency-Key: checkout-abc
Order ID: tenant::42::checkout::checkout-abc

All retries of the same checkout reuse the Order ID.
~~~

~~~mermaid
flowchart TD
    A["Receive request + idempotency key"]
    B["Create stable document ID"]
    C["INSERT with chosen durability"]
    D{"Outcome?"}
    S["Success"]
    E["Duplicate -> read and reconcile payload"]
    X["Ambiguous -> check state by ID"]
    H{"Document matches request?"}
    Y["Return existing result"]
    N["Bounded retry or reconciliation"]
    A --> B --> C --> D
    D -->|"Success"| S
    D -->|"Duplicate"| E
    D -->|"Ambiguous"| X
    E --> H
    X --> H
    H -->|"Yes"| Y
    H -->|"No/unclear"| N
~~~

Besides a stable ID, verify the **fingerprint of the business request**, because two different payloads must not share an idempotency key and be unconditionally accepted.

If the operation involves a charge outside Couchbase, idempotency is needed at the payment gateway; database durability does not automatically ensure an external charge happens only once.

## 22. Versions, Bucket Types, and Replicas

Valid code may still fail to run if the environment does not support the chosen level.

| Layer | What to verify |
|---|---|
| Spring Data | Annotations and fluent template API in the current version |
| Java SDK | Overloads/options of the mutations used |
| Couchbase Server | Synchronous durability feature and supported protocol |
| Bucket type | Persistence capability if the level requires storage persistence |
| Storage engine | Support for the corresponding level |
| Replica topology | Copy count/ability to satisfy majority |
| Bucket minimum | Whether server-side policy is stronger |
| Capella/self-managed | Deployment options, region/tier, configuration permissions |
| Network/TLS/RBAC | Can the app connect and write to the right collection? |

**No annotation automatically increases replica count or turns a non-persistent bucket into one that can persist.**

When changing Spring Data, SDK, or server versions, re-test entity metadata, template overrides, exception translation, bucket minimum, and performance before rollout.

## 23. Performance: Defaults and Overrides Based on Measurements

Higher durability can increase wait time for replication/persistence. Measure:

- KV mutation latency p50/p95/p99 per endpoint.
- Requested durability, timeouts, and ambiguous outcome counts.
- Replica health, disk I/O, network, failover/rebalance.
- Throughput and in-flight requests.
- Retry rate, CAS conflicts, duplicates, and reconciliation backlog.
- Business SLOs, not just database time.

### 23.1. Fair benchmarking

When comparing `@Document(MAJORITY)` with `withDurability(PERSIST_TO_MAJORITY)`:

1. Keep the same keyspace and document sizes.
2. Use comparable insert/replace workloads and concurrency.
3. Measure p95/p99, throughput, and timeouts, not only average latency.
4. Check resource bottlenecks on Data/replicas/storage/network.
5. Run controlled failure scenarios on a test cluster.
6. Evaluate results alongside RPO, rather than merely choosing the faster value.

## 24. Illustrative Design: Entity Default and Override

Entity:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document(durabilityLevel = DurabilityLevel.MAJORITY)
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String status;
    private Long total;

    // Constructors/accessors...
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

Service override:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public class CriticalOrderWriter {
    private final CouchbaseTemplate template;

    public CriticalOrderWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public OrderDocument persistCriticalOrder(OrderDocument order) {
        return template
                .upsertById(OrderDocument.class)
                .withDurability(DurabilityLevel.PERSIST_TO_MAJORITY)
                .one(order);
    }
}
~~~

**Limitation:** the pattern above only illustrates choosing durability. `upsert` does not prevent duplicates or validate state transitions on its own. In production, use `insert` for create-once, CAS/replace for read-modify-write, transactions for multi-document invariants, and idempotency for retries.

A clear contract:

~~~text
createDraft:
  - stable ID / insert-only
  - entity default MAJORITY
  - duplicate -> reconcile idempotency

recordPayment:
  - verify valid state transition
  - CAS or transaction if needed
  - durability override per RPO
  - ambiguous -> reconciliation

listPaid:
  - SQL++ and GSI
  - scan consistency per SLA
  - do not use query freshness as durability proof
~~~

## 25. Testing Defaults, Overrides, and Minimums

| Test | What to verify |
|---|---|
| Annotation | `@Document` has the right level |
| Repository save | Mapping path uses the right default |
| `durabilityExpression` | Property resolves; level and expression are not both set |
| Template override | `withDurability` takes effect on the operation |
| SDK bypass | SDK does not read entity annotations automatically |
| Bucket minimum | Client cannot bypass policy with `NONE` |
| CAS conflict | Two writers do not overwrite each other |
| Replica unavailable | Durability reports appropriate error/timeout |
| Ambiguous response | Retries do not create duplicates |
| Reactive resubscribe | Idempotency and deadlines are preserved |
| SQL++ | Do not substitute GSI freshness for write durability verification |

### 25.1. Unit testing annotations is not enough

Reading annotations via reflection only proves the class carries metadata. It does not prove the server accepts the level, replicas meet quorum, or other SDK paths apply it.

Integration tests on a compatible environment and failure drills on an authorized test cluster are required. Never hard-failover production just to test a lesson.

## 26. Common Mistakes

| Mistake | Why it is wrong |
|---|---|
| `@Version` already provides durability | CAS only handles concurrency |
| Annotation automatically applies to SDK JSON writes | SDK does not read Spring metadata |
| `withDurability` changes class annotation | Override is per-operation only |
| `durabilityExpression` uses SpEL | API uses property placeholders |
| Client `NONE` bypasses bucket minimum | Server still enforces policy |
| `save` returning entity proves persist majority | Effective level must be verified |
| Durability makes SQL++ see documents immediately | GSI updates asynchronously |
| Timeout always means not written | Response can be lost after commit |
| Retrying with a new ID is safe | Can create duplicates |
| Highest level makes backups unnecessary | Backups solve recovery beyond replicas |
| Reactive makes writes more durable | Server protocol does not change |
| Transactions automatically pick levels from each entity | Transactions have separate config |

## 27. Exercises and Checklist

### Exercise A — Entity annotation

Write `OrderDocument` with `@Document(durabilityLevel = MAJORITY)`, `@Version`, and keyspace `sales.orders`. Explain which risks each annotation protects against.

### Exercise B — Property source

Replace the hard-coded level with `durabilityExpression = "${app.couchbase.order-durability}"`. Explain why SpEL is not used and why both expression and level must not be set together.

### Exercise C — Per-operation

Use `CouchbaseTemplate.upsertById(...).withDurability(PERSIST_TO_MAJORITY)`. Contrast it with entity default and bucket minimum.

### Exercise D — Create-once

Why is `insertById`/`insert` better suited than unconditional upsert when an API receives an idempotency key? Does durability prevent duplicates?

### Exercise E — Repository and SDK

A repository uses entity default `MAJORITY`, yet an import job calls SDK `upsert` with no options. Identify the layers affecting the actual level and how to test.

### Exercise F — CAS

Two requests concurrently transition `NEW → PAID` and `NEW → CANCELLED`. Does setting `PERSIST_TO_MAJORITY` solve lost updates? Design the proper retry.

### Exercise G — Bucket minimum

A bucket sets minimum `MAJORITY`, and the client sends `NONE`. Can you conclude an operation succeeded right after active ack?

### Exercise H — Reactive retry

`retryWhen` re-runs a mutation that committed while its response was lost. Present stable IDs, exception classification, and reconciliation.

### Exercise I — Consistency

An order writes durably with success, yet SQL++ by `status` does not see it yet. Why, and when do you choose KV/`request_plus`/MutationState?

### Pre-production checklist

- [ ] Verify Spring Data, SDK, and server versions.
- [ ] Set entity defaults where appropriate; review per-operation overrides.
- [ ] Do not set both `durabilityLevel` and `durabilityExpression`.
- [ ] Do not use SpEL in `durabilityExpression`.
- [ ] Check whether direct SDK writes bypass annotations.
- [ ] Cross-check bucket minimum, bucket type, and replica topology.
- [ ] Use CAS/`@Version` for concurrent updates.
- [ ] Separate durability from TTL, SQL++ freshness, transactions, and backups.
- [ ] Implement idempotency for retries/ambiguous outcomes.
- [ ] Bound reactive retries, concurrency, and deadlines.
- [ ] Measure write p95/p99, timeouts, ambiguous counts, and server health.
- [ ] Have integration tests and a rollout/rollback plan.

## 28. Summary

Spring Data Couchbase supports setting default durability on entities via `@Document(durabilityLevel = ...)` or `@Durability`. `durabilityExpression` uses Spring property sources; `CouchbaseTemplate.withDurability(...)` and Couchbase Java SDK mutation options allow selecting **a separate level per operation**.

Distinguish **entity metadata**, **per-operation options**, and **bucket minimum durability**. The raw SDK does not read Spring annotations automatically; client options cannot bypass the server's minimum. Likewise, CAS, TTL, SQL++ scan consistency, transactions, backups, and idempotency solve different goals.

Good design must explicitly define **acknowledgment level, tolerated failure types, RPO, latency SLOs, and behavior when the write outcome is undetermined**. Verify with integration tests, telemetry, and controlled failure drills, rather than inferring from every successful `save` call.

## Official References

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/template.html): fluent `withDurability` and entity defaults.
- [Spring Data Couchbase — Javadoc @Document](https://docs.spring.io/spring-data/couchbase/reference/5.5/api/java/org/springframework/data/couchbase/core/mapping/Document.html): `durabilityLevel`, `durabilityExpression`.
- [Spring Data Couchbase — Javadoc @Durability](https://docs.spring.io/spring-data/couchbase/docs/5.5.x/api/org/springframework/data/couchbase/core/mapping/Durability.html): property placeholders and annotation API.
- [Couchbase Java SDK — Data Modelling, Durability, and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): synchronous durability and bucket policies.

Cross-check documentation against your **actual Spring Data, SDK, server versions, and bucket type** before applying examples to an application.
