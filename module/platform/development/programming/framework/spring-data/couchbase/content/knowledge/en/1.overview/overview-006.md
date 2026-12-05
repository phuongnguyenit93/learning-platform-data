# How Object Mapping Differs from JPA ORM and Persistence Context

## 1. Objectives and Core Question

When moving from **Spring Data JPA** to **Spring Data Couchbase**, developers immediately recognize familiar elements: Java entities, `@Id`, `@Version`, Repositories, `save`, and `findById`. However, **similar syntax does not mean identical object lifecycles or change-persistence behavior**.

In JPA, ORM maps Java objects to tables/rows and works alongside a **persistence context**: a managed scope tracking active entities, providing an identity map, dirty checking, and change synchronization on flush. Spring Data Couchbase maps Java objects to **JSON documents** on top of the Couchbase Java SDK; an entity just read from a Repository is an ordinary Java object and **is not automatically tracked to persist every field mutation**.

After this lesson, you will be able to:

- Explain the difference between **Object–Relational Mapping (ORM)** and **Object–Document Mapping (ODM)** in Couchbase.
- Distinguish JPA's `managed` / `detached` entity lifecycle from entity lifecycles in Spring Data Couchbase.
- Understand why JPA has dirty checking/flush, whereas modifying a document via Spring Data Couchbase generally requires **an explicit save operation**.
- Compare relational table associations with nested JSON, and key-based access plus SQL++ with relational SQL.
- Choose CAS, TTL, index, transaction, and reactive API strategies without carrying JPA assumptions into Couchbase.

This lesson belongs to the **Overview** chapter of the **SPRING_DATA_COUCHBASE** module, laying the groundwork for building a Couchbase data access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++.

## 2. ORM vs. Object–Document Mapping: Both Map Objects, Different Data Models

**ORM** typically maps a Java object graph to a relational model of tables, rows, primary keys, foreign keys, and relationships. In JPA, `@Entity` can map to a table; `@ManyToOne` or `@OneToMany` describes associations between entities. ORM handles the translation details between objects and the relational model.

Spring Data Couchbase's **Object–Document Mapping** maps Java objects to JSON documents accessed by **document ID** inside a collection under a bucket/scope. A document can contain nested objects or arrays right inside the same JSON body.

| Perspective | Spring Data JPA / ORM | Spring Data Couchbase / Document Mapping |
| --- | --- | --- |
| Typical storage unit | Table row | JSON document with its own key |
| Identity | Primary key | Metadata Document ID within a collection |
| Relationship model | Foreign keys, JOINs, association mapping | Embed data or reference by application-designed IDs; SQL++ also supports JOINs under appropriate conditions |
| Java mapping | `@Entity`, `@Table`, `@Column`… | `@Document`, `@Id`, `@Field`… |
| Typical APIs | `EntityManager`, JPA Repository | Couchbase Repository, `CouchbaseTemplate` |
| Common access mechanism | SQL via JDBC/JPA provider | KV by ID, SQL++ via Query/Index Service |
| Tracking changes on loaded objects | Yes, for `managed` entities in persistence context | No JPA persistence context or corresponding dirty checking |
| Concurrency | JPA `@Version` typically uses a version column | Spring Data Couchbase `@Version` binds to CAS metadata |
| Transactions | JPA flush/persistence context tied to transaction manager | Couchbase has its own transaction model; no JPA dirty checking via transactions |
| Schema flexibility | Relational schema and migrations | JSON documents can vary in fields; schema evolution still must be managed |

Do not overgeneralize: **Couchbase has SQL++ and supports JOINs**, so claiming "document databases have no queries" is wrong. The key difference lies in data modeling, access paths, and the lifecycle of framework-managed Java objects.

## 3. One Business Domain: Two Ways to Represent Data

Suppose a system stores a customer profile along with display preferences and a list of addresses.

### 3.1. In a Relational Database

You might design three tables:

~~~text
customers
  id (PK)
  full_name
  email
  locale

customer_addresses
  id (PK)
  customer_id (FK -> customers.id)
  label
  city

customer_preferences
  customer_id (PK/FK -> customers.id)
  receive_email
  theme
~~~

A `Customer` object can link `addresses` and `preferences` via JPA associations. When rendering a profile page, the ORM coordinates reading the relevant tables via JOINs or secondary queries depending on fetch strategy.

### 3.2. In Couchbase

One option is storing data with tightly coupled lifecycles in one JSON document under `shop.crm.customers`, with metadata ID `customer::c-1001`:

~~~json
{
  "fullName": "Nguyen An",
  "email": "an@example.com",
  "preferences": {
    "locale": "vi-VN",
    "receiveEmail": true,
    "theme": "dark"
  },
  "addresses": [
    { "label": "home", "city": "Da Nang" },
    { "label": "work", "city": "Ha Noi" }
  ]
}
~~~

In this example, the document key lives **outside the JSON body**. Spring Data Couchbase maps the Java field annotated with `@Id` to the metadata ID; do not confuse it with an `"id"` field that happens to appear inside JSON.

~~~mermaid
flowchart TB
    A["Java Customer object"] --> B{"Mapping?"}
    B -->|JPA ORM| C["customers row"]
    C --> D["customer_addresses rows via FK"]
    C --> E["customer_preferences row via FK"]
    B -->|Spring Data Couchbase| F["One JSON document"]
    F --> G["preferences object"]
    F --> H["addresses array"]
    F --> I["Document ID metadata"]
~~~

Embedding lets you read co-accessed parts together, but it does not fit all data. For example, **all historical orders** of a customer can grow without bound; do not stuff them all into one profile document. When related items have independent lifecycles or high cardinality, splitting them into separate documents referenced by ID is usually easier to operate.

## 4. What Does a JPA Persistence Context Actually Do?

A **persistence context** is an environment that manages a set of entity instances by identity within the scope of a JPA `EntityManager`. Its typical characteristics include:

1. **Identity map:** within the same persistence context, fetching the same entity by primary key through standard operations guarantees Java object identity for the managed entity.
2. **Managed state:** entities attached to the context have their state tracked by JPA.
3. **Dirty checking:** when properties of a managed entity change, the provider detects differences and emits update statements on flush.
4. **Flush:** synchronizes pending changes from the persistence context to the database at points governed by flush mode and transaction boundaries.
5. **Lifecycle transitions:** an entity can be `new`, `managed`, `detached`, or `removed`. `persist`, `merge`, `detach`, and `remove` operate on these states.
6. **Association handling:** JPA can handle cascading, fetch strategies, and lazy proxies based on mappings and persistence context scope.

Simple example with Spring Data JPA:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class CustomerJpa {
    @Id
    private String id;

    private String email;

    @Version
    private Long version;

    protected CustomerJpa() {}

    public String getId() { return id; }

    public String getEmail() { return email; }

    public void setEmail(String email) {
        this.email = email;
    }
}
~~~

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerJpaRepository
        extends JpaRepository<CustomerJpa, String> {
}
~~~

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class JpaCustomerService {
    private final CustomerJpaRepository repository;

    public JpaCustomerService(CustomerJpaRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void changeEmail(String id, String newEmail) {
        CustomerJpa customer = repository.findById(id)
                .orElseThrow();

        customer.setEmail(newEmail);

        // Not strictly necessary to call repository.save(customer):
        // customer is managed in the persistence context.
        // The JPA provider dirty-checks and flushes the change.
    }
}
~~~

In this snippet, `@Transactional` establishes a transaction scope backed by an active JPA persistence context. After `findById`, `customer` is a managed entity within that context. Calling the setter alters managed state; upon flush (typically before transaction commit), the JPA provider can issue an `UPDATE`.

**Boundary to understand:** Not every `@Entity` Java object is automatically saved. If an entity is `detached` or you mutate an object constructed outside the persistence context, changes are not dirty-checked this way. Spring Data JPA's `save` still matters for new/detached entities depending on the case.

### 4.1. Dirty Checking Differs from an Immediate Update Call

~~~mermaid
sequenceDiagram
    participant S as JpaCustomerService
    participant PC as JPA Persistence Context
    participant DB as RDBMS
    S->>PC: findById(id)
    PC->>DB: SELECT if needed
    DB-->>PC: Row
    PC-->>S: Managed entity
    S->>S: customer.setEmail(...)
    Note over PC: State tracking / dirty checking
    S->>PC: End transaction / flush
    PC->>DB: UPDATE when changes need to be written
~~~

Never assume a Java setter immediately fires SQL. JPA typically batches or defers writes until flush; exact timing depends on the provider and flush mode. Likewise, using transactions and a persistence context does not automatically make all concurrent updates safe: appropriate isolation, locking, and database constraints are still required.

## 5. Spring Data Couchbase Has No JPA-Style Persistence Context

In Spring Data Couchbase, reading a document deserializes JSON into a Java object; the returned object **is not tracked by a JPA EntityManager**. Consequently:

- Mutating a field on a loaded object **does not automatically write back to Couchbase**.
- There is no JPA `managed/detached` lifecycle for ordinary Couchbase entities.
- There is no persistence-context identity map guaranteeing that two reads of the same key return the exact same Java instance.
- There is no JPA-style `flush()` collecting modified objects to sync at transaction end.
- The `@Transactional` annotation **does not bring JPA dirty checking to Couchbase**, even when Couchbase transactions are configured.

Entity example for Spring Data Couchbase:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class CustomerDocument {
    @Id
    private String id;

    @Field
    private String email;

    @Field
    private String fullName;

    @Version
    private Long version;

    public CustomerDocument() {}

    public CustomerDocument(String id, String email, String fullName) {
        this.id = id;
        this.email = email;
        this.fullName = fullName;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
~~~

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerDocumentRepository
        extends CouchbaseRepository<CustomerDocument, String> {
}
~~~

~~~java
import org.springframework.stereotype.Service;

@Service
public class CouchbaseCustomerService {
    private final CustomerDocumentRepository repository;

    public CouchbaseCustomerService(CustomerDocumentRepository repository) {
        this.repository = repository;
    }

    public CustomerDocument changeEmail(
            String customerId, String newEmail) {

        CustomerDocument customer = repository.findById(
                "customer::" + customerId
        ).orElseThrow();

        customer.setEmail(newEmail);

        // Explicit write operation: must call save.
        return repository.save(customer);
    }
}
~~~

**The decisive step is `repository.save(customer)`**. If the service calls `customer.setEmail(newEmail)` and returns without saving, Java memory changed, yet Couchbase has no awareness of the mutation to persist it. For conditional updates, use CAS/optimistic locking or an appropriate specific operation.

Minimal lifecycle diagram:

~~~mermaid
sequenceDiagram
    participant S as CouchbaseCustomerService
    participant R as Spring Data Couchbase
    participant DB as Couchbase Data Service
    S->>R: findById(key)
    R->>DB: KV get(key)
    DB-->>R: JSON + metadata (CAS)
    R-->>S: CustomerDocument POJO
    S->>S: setEmail(newEmail)
    Note over S: No database write yet
    S->>R: save(customer)
    R->>DB: KV write per mapping/version
    DB-->>R: Write result
    R-->>S: Resulting entity
~~~

When Spring Data maps an entity, type-discriminator metadata (such as a `_class` field depending on configuration) may appear. This is not dirty checking. Both Repository and `CouchbaseTemplate` apply this mapping mechanism on their respective operations.

## 6. Five Differences That Cause Bugs When Moving from JPA to Couchbase

| Assumption Carried from JPA | What Happens in Couchbase | Better Practice |
| --- | --- | --- |
| "Modifying an entity inside a transaction saves automatically" | No JPA persistence context/dirty checking | Call `save` or an explicit update operation |
| "Reading the same ID twice always returns the same object in a Unit of Work" | No default JPA identity map | Do not rely on Java reference equality; design explicit caching if needed |
| "`@OneToMany` will automatically JOIN/lazy-load" | No JPA-style association handling | Embed or reference IDs; design KV/SQL++ access paths |
| "`@Version` is an incrementing numeric version column" | In Couchbase, version ties to CAS metadata | Understand CAS and handle optimistic locking |
| "`@Transactional` wraps every `save` into a JPA-like unit" | Different transaction semantics; no JPA flush | Check stack transaction support and define clear boundaries |
| "If lookup by ID works, filtering by fields needs no index" | KV and SQL++ are separate access paths | Design secondary indexes for field queries |
| "Right after `save`, index queries definitely see it immediately" | Secondary indexes can lag behind writes | Configure query consistency to match requirements |

These misconceptions frequently cause **lost updates**, slow queries, stale search views, or unexpected transaction behavior.

## 7. Relationships and Aggregates: Do Not Copy JPA Mappings Verbatim

In JPA, a relationship can be expressed via annotations such as:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private CustomerJpa customer;
~~~

Such an association can be resolved on demand by the JPA provider inside a persistence context, depending on fetch settings and connection state. Touching a lazy property after the context closes can fail or require a different fetch strategy. That is central to relational ORM.

In Couchbase, you decide document boundaries: which data **belongs together** for co-reading/co-updating, and which data **should be split** and referenced by document ID.

### 7.1. Embed When Parts Are Read and Updated Together

Example cart under ID `cart::customer-42`:

~~~json
{
  "customerId": "customer-42",
  "currency": "VND",
  "items": [
    { "sku": "sku-100", "quantity": 2, "unitPrice": 85000 },
    { "sku": "sku-200", "quantity": 1, "unitPrice": 120000 }
  ]
}
~~~

The cart screen can fetch all needed data with one KV get. `items` belong to one aggregate updated alongside the cart; embedding feels natural when item counts stay bounded.

**Trade-off:** when multiple browser tabs update one document concurrently, contention must be resolved. Bloated documents with unbounded arrays increase read/write overhead.

### 7.2. Reference by ID When Lifecycles Are Independent

Suppose a customer account accumulates tens of thousands of orders over time. Instead of embedding order history inside the customer document, each order gets its own ID:

~~~json
{
  "orderId": "ord-2049",
  "customerId": "customer-42",
  "createdAt": "2026-11-25T03:00:00Z",
  "status": "PAID"
}
~~~

The order document's metadata key might be `order::ord-2049`. The `customerId` field allows querying a customer's orders, though it is **not a foreign-key constraint enforced automatically by Couchbase**. Listing orders by customer typically uses SQL++ with an appropriate index.

~~~sql
SELECT META(o).id AS documentId, o.customerId, o.createdAt, o.status
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Illustrative starter index:

~~~sql
CREATE INDEX ix_orders_customer_date
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);
~~~

Final syntax and query plans should be verified against your Couchbase version, data, and workload. Queries generated by Spring Data may add entity-type predicates and specific projections.

### 7.3. Why Design from Access Patterns?

| Need | Relational/ORM Instinct | Document Modeling Consideration |
| --- | --- | --- |
| View order details with line items | JOIN/fetch order and order items | Embed bounded item snapshots |
| List orders by customer and date | SQL filter, join/index | SQL++ + index on `customerId`/`createdAt` |
| Change user's current address | UPDATE address table | Update profile document |
| Preserve historical shipping address | Reference/snapshot per model | Embed snapshot inside order document |
| Continuously growing data | Separate child table | Separate documents, ID references, and pagination |

Document modeling is not necessarily "simpler than ORM" in all cases. It shifts focus toward **read/write paths, document size, concurrent updates, and consistency** rather than relational diagrams alone.

## 8. `@Id` and `@Version`: Same Names, Different Storage Semantics

### 8.1. `@Id`

In JPA, `@Id` typically maps a Java property to a table's primary key column. In Spring Data Couchbase, `@Id` represents **document ID metadata** belonging to a specific collection.

Example:

~~~text
JPA:
  customers.id = "c-1001"

Couchbase:
  bucket: shop
  scope: crm
  collection: customers
  document ID: customer::c-1001
  JSON body: { "email": "an@example.com", ... }
~~~

The same key string in two different Couchbase collections still refers to two distinct documents. The `customer::` prefix is only an application convention, not a Couchbase requirement.

### 8.2. `@Version` and Optimistic Locking

In JPA, `@Version` is typically a field mapped to a version column. The provider uses it to detect concurrent updates via conditional `UPDATE` statements matching the old version and incrementing it for optimistic locking.

In Spring Data Couchbase, `@Version` enables optimistic locking backed by the document's **Compare-And-Swap (CAS)** value. CAS is server-managed metadata in Couchbase; do not treat it as an application-maintained sequential integer inside JSON.

~~~text
T0: A reads customer::c-1001, CAS=C1
T1: B reads customer::c-1001, CAS=C1
T2: A changes email, save -> succeeds, document gets CAS=C2
T3: B changes tier on stale copy, save with CAS=C1 -> conflict
~~~

Spring Data can translate version conflicts into corresponding exceptions. The application must decide how to handle them: return a conflict error, ask the user to reload, or re-read and perform a **bounded retry**. Never retry blindly if the action has external side effects, especially payments, permissions, or notifications.

CAS is suited for detecting competing writes on a single document. It **does not provide multi-document atomicity** and does not replace transactions across multiple documents.

## 9. How Do JPA Transactions Differ from Couchbase Transactions?

A `@Transactional` boundary typically ties to a JPA transaction and persistence context where managed entities flush together. Couchbase does not use a JPA EntityManager and does not collect mutations made to unsaved Java objects.

That does not mean Couchbase "has no transactions": Couchbase supports multi-document transactions, and the SDK/Spring Data ecosystem provides integrations depending on **version, configuration, and API**. Still, similar annotation syntax or method names do not guarantee identical semantics or scope to JPA.

| Question | JPA | Spring Data Couchbase / SDK |
| --- | --- | --- |
| Mutating a managed entity and exiting transaction writes to DB? | Potentially, via dirty checking and flush | No, if only mutating a POJO without calling a write |
| Does a single `save` represent a whole transaction? | No | No |
| Does a single-document update have an atomic boundary? | Per database transaction and SQL statement | Single-document KV mutation is atomic per operation semantics |
| Must multiple entity/document updates succeed together? | Requires an appropriate transaction | Requires Couchbase transactions or a compensating workflow |
| Do transactions guarantee query indexes reflect writes instantaneously? | Depends on isolation, flush, and query semantics | Do not infer from commit; account for SQL++/Search index consistency |

Consider creating an order and decrementing stock across two documents: read stock, verify sufficiency, write order, update stock. That involves multiple objects, race conditions, and commit/rollback requirements. Do not simply invoke `repository.save(order)` followed by `repository.save(stock)` and call it transactional without verifying proper transaction manager/API setup.

In distributed multi-service architectures, also account for idempotency, retries, and compensation; choosing JPA or Couchbase alone does not solve distributed consistency.

## 10. SQL++ Queries and Indexes Differ from Default JPA Queries Too

In JPA, developers write JPQL/Criteria, and the provider generates SQL against mapped tables. In Spring Data Couchbase, derived queries or `@Query` can generate **SQL++** accessing JSON fields and secondary indexes.

Repository example:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerDocumentRepository
        extends CouchbaseRepository<CustomerDocument, String> {

    List<CustomerDocument> findByEmail(String email);
}
~~~

- `findById(id)` typically uses KV and needs no secondary index.
- `findByEmail(email)` searches a JSON attribute and typically runs SQL++ with an index.
- `@Query` or `CouchbaseTemplate` can express more complex queries.
- Direct SDK calls can run SQL++/Search when specialized options are required.

Example email index in `shop.crm.customers`:

~~~sql
CREATE INDEX ix_customers_email
ON `shop`.`crm`.`customers`(email);
~~~

**Note on generated queries:** Spring Data may add entity-type discriminator predicates and mapping metadata. Queries and indexes must be verified against the **actual** query using `EXPLAIN` and runtime metrics, not guessed from method names alone. If email must be unique per business rules, an ordinary secondary index **does not automatically enforce email uniqueness**.

### 10.1. Write-Then-Query Freshness

~~~text
repository.save(customer)      -> writes document
repository.findById(id)        -> reads via KV
repository.findByEmail(email)  -> reads via SQL++/index
~~~

Secondary indexes can lag behind mutations. Thus, immediately after saving, `findById` can return the newest data while `findByEmail` under default consistency may temporarily miss it. When read-your-writes is required in queries, evaluate scan consistency options like `request_plus` or mutation-token consistency if supported by your stack, and measure the index-wait latency cost.

This is an **index/query consistency** concern, unrelated to JPA persistence contexts or entity dirty checking.

## 11. Where Do `CouchbaseTemplate` and the Java SDK Sit Without an `EntityManager`?

When a JPA project needs deeper control, developers reach for `EntityManager`. In Spring Data Couchbase, the roughly analogous flexible layer in terms of **usage role** is `CouchbaseTemplate`. However, **Template is not a renamed `EntityManager`**.

Example reading a document with Template:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerLookup {
    private final CouchbaseTemplate template;

    public CustomerLookup(CouchbaseTemplate template) {
        this.template = template;
    }

    public CustomerDocument findOne(String id) {
        return template.findById(CustomerDocument.class)
                .one("customer::" + id);
    }
}
~~~

Template retains benefits such as mappers, converters, and entity operations, but it has no tracking context that flushes dirty changes like JPA. After `findOne`, if you mutate properties and want them persisted, you still must call an explicit write operation.

### 11.1. When Is the Direct Java SDK Needed?

The Couchbase Java SDK provides KV, SQL++, Search, and specialized operations such as sub-document, CAS options, expiry options, and durability options. You can wrap the SDK in a Spring-managed gateway, for example:

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import org.springframework.stereotype.Component;

@Component
public class CustomerRawGateway {
    private final Collection collection;

    public CustomerRawGateway(Cluster cluster) {
        this.collection = cluster.bucket("shop")
                .scope("crm")
                .collection("customers");
    }

    public JsonObject getBody(String documentId) {
        return collection.get(documentId).contentAsObject();
    }
}
~~~

The SDK returns raw JSON bodies; it **does not automatically run all Spring Data mapping annotations and converters**. If a Repository stores entity-type metadata such as `_class`, an SDK `upsert` with only a subset of fields can wipe out that metadata and remaining fields.

Avoid calling `Cluster.connect` per request. In Spring applications, reuse the centrally configured and lifecycle-managed client/cluster. Both Repository and Template use the SDK underneath; switching APIs does not replace query/index optimization.

## 12. TTL, CAS, and Schema Evolution Without Dirty Checking

Document mapping does not automatically solve every data behavior. Distinguish:

| Mechanism | Purpose | Included Automatically with `@Document`? |
| --- | --- | --- |
| `@Id` | Identify document key | Requires declaring an ID field and generation strategy |
| `@Version` / CAS | Prevent lost updates between competing requests | Must enable mechanism and handle conflicts |
| TTL/expiry | Auto-expire documents | No; must configure expiry appropriately |
| Durability | Define write persistence acknowledgment level | Must select appropriate level per mutation |
| Secondary index | Search JSON fields via SQL++ | Optimal indexes are not created automatically |
| Transactions | Multiple documents needing atomicity/rollback | Cannot be assumed merely from using a Repository |
| Schema evolution | Read documents written by older versions | Requires conventions, validation, and migrations |

### 12.1. TTL Is Not a JSON `expiresAt` Field

Storing a session with an `"expiresAt"` field in its body does not make Couchbase delete the document automatically. **Expiry is document lifecycle metadata** set through supported APIs. When multiple code paths use Repository, Template, or the SDK to update the same session, align on whether TTL is preserved or refreshed so sessions do not expire prematurely or linger indefinitely.

### 12.2. Flexible Schemas Still Need Contracts

Two documents in the same collection can differ in fields. An older version may have `phoneNumber` while a newer version uses `phone`; if Java code only reads `phone`, older documents will miss expected values. Unlike relational DDL migrations, document databases may require batch migrations or multi-version tolerant readers.

Never skip mapping tests just because there is no persistence context. Changes to field names, data types, enums, nested objects, and type discriminators affect Repositories, Templates, queries, and SDK gateways.

## 13. Reactive Does Not Add a Persistence Context

Spring Data Couchbase also provides `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`. These APIs return Reactor publishers `Mono` and `Flux`, useful for building non-blocking I/O pipelines.

Example:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<CustomerDocument, String> {

    Mono<CustomerDocument> findByEmail(String email);
}
~~~

If email is **not unique**, the signature above is not a safe result contract; use `Flux<CustomerDocument>` when multiple documents can match and handle cardinality explicitly.

Reactive does not alter the core rules:

- After receiving an object from `Mono<CustomerDocument>`, calling a setter **does not save automatically**; compose a `save` step to persist changes.
- An unindexed SQL++ query remains slow even when wrapped in a `Flux`.
- CAS/TTL/transactions still follow Couchbase APIs and business rules.
- Never call `block()` inside a WebFlux pipeline; keep the entire flow reactive to maximize I/O efficiency.

Example illustrating explicit reactive writes:

~~~java
import reactor.core.publisher.Mono;

public Mono<CustomerDocument> changeEmail(
        ReactiveCustomerRepository repository,
        String id, String newEmail) {

    return repository.findById("customer::" + id)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Customer not found")))
            .flatMap(customer -> {
                customer.setEmail(newEmail);
                return repository.save(customer);
            });
}
~~~

`flatMap` chains the asynchronous write; there is no JPA persistence context behind the scenes to auto-flush object mutations.

## 14. Practice: Migrating a JPA Service to Couchbase

An application has a JPA service method:

~~~java
@Transactional
public void updateProfile(String id, String email) {
    CustomerJpa customer = jpaRepository.findById(id).orElseThrow();
    customer.setEmail(email);
    // JPA dirty checking within the persistence context.
}
~~~

When migrating to Couchbase, the work goes beyond swapping `JpaRepository` for `CouchbaseRepository`:

1. **Redesign aggregates:** Which document represents a profile, and should preferences/addresses be embedded or referenced?
2. **Design keyspace:** Which bucket/scope/collection stores customers, and can IDs derive from business keys?
3. **Update mapping annotations:** Use `@Document`, `@Id`, `@Field`, and `@Version` properly.
4. **Update write semantics:** Call `save` or an explicit update operation; do not wait for JPA flush.
5. **Update concurrency handling:** Choose `@Version`/CAS and a conflict resolution strategy.
6. **Design queries:** `findByEmail` needs SQL++/secondary indexes, distinct from KV-based `findById`.
7. **Evaluate transactions:** If multiple documents must succeed atomically, design Couchbase transactions supported by your stack.
8. **Operational controls:** TTL, durability, timeouts, retries, metrics, query plans, and access control.

Converted Couchbase service example:

~~~java
public CustomerDocument updateProfile(String id, String email) {
    CustomerDocument customer = couchbaseRepository
            .findById("customer::" + id)
            .orElseThrow();

    customer.setEmail(email);
    return couchbaseRepository.save(customer);
}
~~~

This snippet assumes `couchbaseRepository` is an injected `CustomerDocumentRepository`. With `@Version`, if a conflict occurs on save, the service should handle the optimistic locking failure or apply bounded retries per business rules. A successful save also does not mean every index-backed SQL++ query sees the change immediately under default consistency.

### 14.1. Typical Mistakes

| Mistake | Why It Happens | How to Fix |
| --- | --- | --- |
| Java object mutated, database unchanged | Assuming Couchbase has JPA dirty checking | Call `save` or an explicit update operation |
| Two requests overwrite each other | No CAS/optimistic locking | Use `@Version` or SDK CAS with conflict handling |
| Repository read misses fields after SDK write | Incomplete SDK upsert body or lost mapping metadata | Align converters, schema, and write logic |
| Slow email query | Missing secondary index or poor query plan | Inspect generated SQL++, `EXPLAIN`, and indexes |
| Query misses newly written record | Secondary index has not caught up with mutation | Choose appropriate query consistency |
| Bugs after splitting JPA associations | Expecting JPA fetch/cascade to remain | Design explicit embed/reference boundaries and read flows |
| Sessions never expire | Only added an `expiresAt` JSON field | Set expiry metadata via the proper API |
| Still slow after switching to reactive | Query/index or blocking I/O remains the bottleneck | Analyze query plans and end-to-end pipeline |

## 15. Self-Check Questions

**Question 1.** In JPA, why can calling a setter on a managed entity update the database without calling `save`?

*Hint:* The persistence context tracks managed state, performs dirty checking, and flushes changes.

**Question 2.** In Spring Data Couchbase, if you load an entity with `findById`, change its email, and never call `save`, what happens?

*Hint:* Only the in-memory Java object changes; there is no JPA dirty checking to write the document automatically.

**Question 3.** Does `@Version` have the exact same storage representation in both systems?

*Hint:* JPA typically uses a version column; Couchbase uses CAS metadata through the mapping layer.

**Question 4.** Why should you not embed hundreds of thousands of orders inside a customer document?

*Hint:* Unbounded growth, write hotspots, and independent lifecycles. Split into separate documents and use IDs/queries.

**Question 5.** Does adding `@Transactional` cause Couchbase to auto-save every loaded POJO modified via setters?

*Hint:* No. Couchbase transactions and JPA persistence contexts are separate concepts.

**Question 6.** Do `findById` and `findByEmail` use the same index?

*Hint:* Key lookups typically use KV, whereas JSON field queries typically use SQL++/secondary indexes.

## 16. Conclusion

**Spring Data Couchbase performs object–document mapping; it is not a JPA ORM with a persistence context.** Repositories and `CouchbaseTemplate` let applications work with Java entities, converters, and JSON documents, but loaded objects do not receive JPA-style dirty checking or flush. To persist changes, invoke an explicit save/update operation and manage CAS, TTL, and transaction rules deliberately.

When designing the data layer, start with **bucket/scope/collection, document IDs, JSON structure, and access patterns**: use KV when the ID is known, SQL++ with indexes when filtering by fields, CAS for concurrent updates, transactions or workflows for multi-document invariants, and reactive APIs for high-I/O non-blocking pipelines. Understanding the boundary between mapping and persistence context keeps JPA assumptions out of Couchbase and leads to a performant, consistent, and operable data access layer.
