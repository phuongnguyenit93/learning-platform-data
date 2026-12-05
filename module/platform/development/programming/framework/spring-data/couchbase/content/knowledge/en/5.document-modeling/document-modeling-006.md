# Multiple Entity Types and Type Discriminators in JSON with Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **a single Couchbase collection can store multiple document types** and why Spring Data Couchbase needs a type discriminator when mapping back to Java.
2. Identify the roles of the type metadata field (commonly `_class`), `@TypeAlias`, `@Document`, `@Id`, and `@Field`.
3. Design **multiple entities in the same collection** or **polymorphic nested values**, choosing structures suited to the business scope.
4. Write SQL++ queries that distinguish document types, design indexes, and understand the difference between ID lookups and attribute queries.
5. Plan compatibility when renaming Java classes, changing type aliases, evolving schemas, and handling documents missing type metadata.
6. Test write–read round-trips for each entity type, including cases using repositories, `CouchbaseTemplate`, CAS, TTL, and reactive APIs.

This lesson belongs to the **Document Modeling** chapter of the **SPRING_DATA_COUCHBASE** module. Spring Data Couchbase provides document mapping, repositories, `CouchbaseTemplate`, and SQL++; choices across bucket/scope/collection, indexes, TTL, and transactions still need to be grounded in the actual data model.

## 1. One Collection Can Hold Multiple JSON Shapes

Couchbase does not force every document in the same collection to share one schema. For instance, the collection `shop.audit.events` can store different event types:

Document key `event::order::001`:

~~~json
{
  "event_type": "ORDER_CREATED",
  "schema_version": 1,
  "order_id": "order::125",
  "occurred_at": "2026-11-25T08:00:00Z"
}
~~~

Document key `event::payment::002`:

~~~json
{
  "event_type": "PAYMENT_CAPTURED",
  "schema_version": 1,
  "order_id": "order::125",
  "amount_vnd": 350000,
  "occurred_at": "2026-11-25T08:03:00Z"
}
~~~

Both are valid JSON, yet their business fields differ. At the Java layer, we can create `OrderCreatedEvent` and `PaymentCapturedEvent` instead of a single class holding every field as nullable.

Unlike relational databases with fixed table schemas, Couchbase lets the same collection store multiple structures. **That does not automatically provide a mechanism for determining the Java class when reading a document.** Spring Data Couchbase needs a mapping between JSON and the target type. For polymorphism or selecting a subtype from stored data, a **type discriminator** is essential metadata.

~~~mermaid
flowchart LR
    A["OrderCreatedEvent"] -->|"mapping"| C["shop.audit.events"]
    B["PaymentCapturedEvent"] -->|"mapping"| C
    C --> D["JSON: _class = order-created"]
    C --> E["JSON: _class = payment-captured"]
    D -->|"read/mapping"| A
    E -->|"read/mapping"| B
~~~

In practice, sharing one collection versus splitting collections must be weighed against lifecycles, access permissions, indexes, TTL, document counts, and query shapes. Having two classes share a collection is simply **one architectural option**.

## 2. What Is a Type Discriminator?

A **type discriminator** is a value in stored data that lets a mapping system identify which object type to instantiate. Spring Data Couchbase defaults to using a type key such as **`_class`** in the JSON body to store type metadata when the mapper requires it.

Default example without a declared alias:

~~~json
{
  "_class": "com.example.shop.audit.OrderCreatedEvent",
  "event_type": "ORDER_CREATED",
  "schema_version": 1,
  "order_id": "order::125"
}
~~~

A fully qualified class name with its package is a Java implementation detail. If you rename a package or class, legacy documents may hold a name that no longer corresponds to a current type. Therefore, **`@TypeAlias`** provides a shorter, more stable type name in JSON:

~~~java
import org.springframework.data.annotation.TypeAlias;

@TypeAlias("order-created")
public class OrderCreatedEvent {
    // Persistent properties...
}
~~~

When the mapper writes type metadata, the JSON example becomes:

~~~json
{
  "_class": "order-created",
  "event_type": "ORDER_CREATED",
  "schema_version": 1,
  "order_id": "order::125"
}
~~~

Note three points:

- `@TypeAlias` **specifies the type name for Spring Data mapping**; it does not automatically create business fields, indexes, foreign-key constraints, or schema validators.
- The type key can be customized via converter configuration. Do not hardcode `_class` in SQL++ if the project has changed the type key.
- An alias can only be resolved to its class when the **mapping context knows about that class**. Ensure entities and subtypes are scanned or registered with Spring Data before reading legacy data, especially classes that only appear inside polymorphic fields.

### Four Easily Confused Concepts

| Concept | Example | Purpose |
| --- | --- | --- |
| **Type discriminator** | `"_class": "order-created"` | Enables Spring Data to recognize the Java type when materializing data |
| **Business type** | `"event_type": "ORDER_CREATED"` | Enables business consumers to decide how to process the event |
| **Schema version** | `"schema_version": 1` | Distinguishes old/new payload formats for transformation |
| **CAS / `@Version`** | CAS in document metadata | Detects conflicts when multiple writers update the same document |

Do not use CAS as a schema version, and do not use `@TypeAlias` in place of a business type field if the data is also read by other services or non-Spring Data SDKs. An application may use **all four**, each with a distinct meaning.

## 3. Annotations and Storage Locations

| Annotation | Package | Role |
| --- | --- | --- |
| `@Document` | `org.springframework.data.couchbase.core.mapping.Document` | Marks an entity persisted as a document |
| `@Id` | `org.springframework.data.annotation.Id` | Maps the Couchbase **document key**, outside the JSON body |
| `@Field` | `org.springframework.data.couchbase.core.mapping.Field` | Marks a persisted field, optionally with a JSON name different from Java |
| `@TypeAlias` | `org.springframework.data.annotation.TypeAlias` | Sets the type name Spring Data writes/reads in the discriminator |
| `@Scope`, `@Collection` | `org.springframework.data.couchbase.core.mapping` | Selects scope and collection for the entity |
| `@Version` | `org.springframework.data.annotation.Version` | CAS/optimistic locking, not schema version |
| `@Transient` | `org.springframework.data.annotation.Transient` | Excludes a property from persistence mapping |

**A document key is different from a discriminator.** For example, a document with key `event::order::001` and field `_class: "order-created"`: the key identifies a **specific document** in the collection, while the discriminator describes the **object type**. Two documents may share a discriminator, but cannot share a key within the same collection.

## 4. Example: Two Different Entities in the Same Collection

Suppose the bucket is `shop`, scope `audit`, collection `events`. The bucket is configured via connection settings; `@Scope` and `@Collection` set the keyspace for both entities.

### 4.1. OrderCreatedEvent.java

~~~java
package com.example.shop.audit;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("audit")
@Collection("events")
@TypeAlias("order-created")
public class OrderCreatedEvent {

    @Id
    private String id;

    @Field("event_type")
    private String eventType;

    @Field("schema_version")
    private int schemaVersion;

    @Field("order_id")
    private String orderId;

    @Field("occurred_at")
    private Instant occurredAt;

    protected OrderCreatedEvent() {
        // Constructor for Spring Data to materialize the entity.
    }

    public OrderCreatedEvent(String id, String orderId, Instant occurredAt) {
        if (id == null || id.isBlank() ||
                orderId == null || orderId.isBlank() ||
                occurredAt == null) {
            throw new IllegalArgumentException("Missing event data");
        }
        this.id = id;
        this.eventType = "ORDER_CREATED";
        this.schemaVersion = 1;
        this.orderId = orderId;
        this.occurredAt = occurredAt;
    }

    public String getId() { return id; }
    public String getOrderId() { return orderId; }
    public Instant getOccurredAt() { return occurredAt; }
}
~~~

### 4.2. PaymentCapturedEvent.java

~~~java
package com.example.shop.audit;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("audit")
@Collection("events")
@TypeAlias("payment-captured")
public class PaymentCapturedEvent {

    @Id
    private String id;

    @Field("event_type")
    private String eventType;

    @Field("schema_version")
    private int schemaVersion;

    @Field("order_id")
    private String orderId;

    @Field("amount_vnd")
    private long amountVnd;

    @Field("occurred_at")
    private Instant occurredAt;

    protected PaymentCapturedEvent() {}

    public PaymentCapturedEvent(
            String id, String orderId, long amountVnd, Instant occurredAt) {
        if (id == null || id.isBlank() ||
                orderId == null || orderId.isBlank() ||
                amountVnd < 0 || occurredAt == null) {
            throw new IllegalArgumentException("Invalid payment data");
        }
        this.id = id;
        this.eventType = "PAYMENT_CAPTURED";
        this.schemaVersion = 1;
        this.orderId = orderId;
        this.amountVnd = amountVnd;
        this.occurredAt = occurredAt;
    }

    public String getId() { return id; }
    public long getAmountVnd() { return amountVnd; }
}
~~~

The examples place the two Java classes in **two separate files**. If the event log is append-only in a real system, use **insert-only** operations and event ID/idempotency conventions; do not allow arbitrary overwrites of historical events.

### 4.3. Both JSON Documents After Saving

Document `event::order::001`:

~~~json
{
  "_class": "order-created",
  "event_type": "ORDER_CREATED",
  "schema_version": 1,
  "order_id": "order::125",
  "occurred_at": "2026-11-25T08:00:00Z"
}
~~~

Document `event::payment::002`:

~~~json
{
  "_class": "payment-captured",
  "event_type": "PAYMENT_CAPTURED",
  "schema_version": 1,
  "order_id": "order::125",
  "amount_vnd": 350000,
  "occurred_at": "2026-11-25T08:03:00Z"
}
~~~

Both documents live in `shop.audit.events`. However, their Java classes, aliases, and field sets differ; `_class` helps the mapper distinguish them when materializing the right type. How `Instant` is represented depends on the mapping/converter of the Spring Data version and actual configuration, so inspect the JSON after writing.

## 5. Using Repositories and CouchbaseTemplate with Multiple Entities

Each type can have its own repository even when sharing a collection:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderCreatedEventRepository
        extends CouchbaseRepository<OrderCreatedEvent, String> {
}

public interface PaymentCapturedEventRepository
        extends CouchbaseRepository<PaymentCapturedEvent, String> {
}
~~~

In a service:

~~~java
import java.time.Instant;

OrderCreatedEvent created = new OrderCreatedEvent(
    "event::order::001",
    "order::125",
    Instant.parse("2026-11-25T08:00:00Z")
);
orderCreatedEventRepository.save(created);

OrderCreatedEvent loaded = orderCreatedEventRepository
    .findById("event::order::001")
    .orElseThrow();
~~~

`findById` uses the **document key** and normally goes through Key-Value (KV). No secondary index is needed merely to fetch an event whose ID is known. Query methods such as `findByOrderId(...)` follow the attribute query path and require an appropriate index.

**Do not read a document through an arbitrary repository type.** For example, calling `OrderCreatedEventRepository.findById("event::payment::002")` is a design mistake: the key exists, yet the document carries a different type. Depending on converters and invocation style, you may encounter mapping errors, unexpected results, or an object that fails to reflect the real payload. The service layer must know the expected type or have an explicit polymorphic read strategy.

`CouchbaseTemplate` uses the same mapping metadata:

~~~java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public OrderCreatedEvent loadEvent(CouchbaseTemplate template, String id) {
    return template.findById(OrderCreatedEvent.class).one(id);
}
~~~

The template is well suited when fine-grained control over complex operations/conditions is needed; it **does not automatically turn every document in a collection into a common superclass** unless the design and mapping context support it. If you need to read multiple types into a shared model, define a parent class/interface, pay attention to each subtype's discriminator, and test querying/materialization with your framework version.

### What Happens When Multiple Repositories Share a Collection?

In a system with multiple entity types, an attribute-based repository query may have a **type-filtering predicate** added by Spring Data based on type metadata. Custom queries and some converter configurations may behave differently. Therefore:

- Inspect the actual SQL++ generated by repositories and verify results when the collection contains multiple types.
- If writing a manual `@Query`, **specify the desired type** or explicitly define how materialization works.
- Do not assume `findAll()` on one repository returns the exact polymorphic set you want.
- Each type sharing a collection must avoid document key collisions and standardize prefix/ID conventions.

## 6. Distinguishing Types in SQL++ and Designing Indexes

In the example above using default type key `_class` and aliases, the SQL++ query filtering order-created events is:

~~~sql
SELECT META(e).id AS eventId,
       e.event_type,
       e.order_id,
       e.occurred_at
FROM `shop`.`audit`.`events` AS e
WHERE e._class = "order-created"
  AND e.order_id = $orderId
ORDER BY e.occurred_at DESC
LIMIT 50;
~~~

Candidate index:

~~~sql
CREATE INDEX ix_events_type_order_time
ON `shop`.`audit`.`events`(
    `_class`,
    order_id,
    occurred_at DESC
);
~~~

Here:

- `_class` is simply the type mapper's JSON field (if configuration uses another name, update both query and index).
- `order_id` and `occurred_at` are JSON names specified by `@Field`.
- The alias `order-created` is the **stored string value**, not the Java class name.
- Indexes must be verified with `EXPLAIN` and real workloads. Indexes add storage and mutation overhead.

If another application is unaware of `@TypeAlias`, it can still filter on the **business field**:

~~~sql
SELECT META(e).id AS eventId, e.event_type, e.schema_version
FROM `shop`.`audit`.`events` AS e
WHERE e.event_type = "PAYMENT_CAPTURED";
~~~

When this query runs frequently, consider an index tailored to `event_type` and other filter/sort fields. Avoid creating redundant indexes on both `_class` and `event_type` unless required by workloads. If multiple consumers share access, an explicit business field is usually easier to maintain than forcing every consumer to understand Spring Data's internal metadata.

### Type Metadata Does Not Create Access Boundaries

Sharing one collection across types can simplify unified queries, but it also makes every type share collection-level access policies and index budgets. If a document type holds sensitive data, different TTL/retention, or very heavy write load, consider **splitting collections** rather than relying on `_class` for authorization.

## 7. Polymorphism in Nested Objects

Beyond multiple root entities in one collection, a **nested field** can be declared as an interface or superclass while the actual data is one of several subtypes.

For example, order fulfillment can choose **home delivery** or **store pickup**:

~~~java
package com.example.shop.sales;

public interface FulfillmentChoice {
}
~~~

Two value objects implementing the interface (placed in their respective Java files):

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Field;

@TypeAlias("home-delivery")
public class HomeDelivery implements FulfillmentChoice {

    @Field
    private String city;

    @Field
    private String addressLine;

    protected HomeDelivery() {}

    public HomeDelivery(String city, String addressLine) {
        if (city == null || city.isBlank() ||
                addressLine == null || addressLine.isBlank()) {
            throw new IllegalArgumentException("Invalid address");
        }
        this.city = city;
        this.addressLine = addressLine;
    }
}
~~~

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Field;

@TypeAlias("store-pickup")
public class StorePickup implements FulfillmentChoice {

    @Field("store_id")
    private String storeId;

    protected StorePickup() {}

    public StorePickup(String storeId) {
        if (storeId == null || storeId.isBlank()) {
            throw new IllegalArgumentException("Invalid Store ID");
        }
        this.storeId = storeId;
    }
}
~~~

Root containing the interface field:

~~~java
package com.example.shop.sales;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Fulfillment {
    @Id
    private String id;

    @Field
    private FulfillmentChoice choice;

    protected Fulfillment() {}

    public Fulfillment(String id, FulfillmentChoice choice) {
        if (id == null || id.isBlank() || choice == null) {
            throw new IllegalArgumentException("Missing data");
        }
        this.id = id;
        this.choice = choice;
    }

    public FulfillmentChoice getChoice() { return choice; }
}
~~~

When configured mapping writes subtype metadata, the body can look like:

~~~json
{
  "_class": "com.example.shop.sales.Fulfillment",
  "choice": {
    "_class": "store-pickup",
    "store_id": "store::hcm01"
  }
}
~~~

At the root level, `_class` identifies the document type `Fulfillment`. Inside `choice`, the discriminator shows the object has type `StorePickup`, allowing the exact subtype to be restored instead of trying to instantiate the `FulfillmentChoice` interface.

**Must verify with real write–read round-trips:** type mapper settings, custom converters, entity scanning, and Spring Data versions can alter when and how type hints are formatted. If the runtime does not know the alias `store-pickup`, the mapper cannot deduce the class from the alias string alone. Register subtypes in the mapping context or ensure they are discovered via entity scanning configuration.

### What If No Discriminator Is Stored on Polymorphic Objects?

A JSON payload like:

~~~json
{
  "choice": {
    "store_id": "store::hcm01"
  }
}
~~~

may not give the mapper enough information to decide between `StorePickup` and another subtype, especially when subtypes share overlapping fields. For abstract interfaces, materialization without a concrete type hint can fail.

There are three design options:

1. Persist Spring Data type hints and ensure subtypes are registered.
2. Persist a **business field `kind`** and write an explicit converter/factory to construct subtypes from an allowlist.
3. Avoid persistence-level polymorphism; persist a POJO/DTO with a stable flat schema and convert to domain classes in the service layer.

Choose based on cross-language usage, long-term schema requirements, and maintainability. For data exchanged across multiple services, an explicit business field with schema versioning is usually more resilient than depending on Java class names.

## 8. @TypeAlias and Refactoring Compatibility

Suppose on day one a class is named:

~~~text
com.example.shop.audit.OrderCreatedEvent
~~~

Without `@TypeAlias`, JSON may contain:

~~~json
{"_class": "com.example.shop.audit.OrderCreatedEvent"}
~~~

After refactoring, the class moves to:

~~~text
com.example.shop.events.OrderCreatedEvent
~~~

**Legacy JSON does not automatically update `_class`** to match source code. If the mapper looks up the class by the old name and it no longer exists or is unregistered, reading may fail to restore the proper type.

Using an alias from the start keeps stored values stable:

~~~java
@TypeAlias("order-created")
public class OrderCreatedEvent {
}
~~~

Later you can move packages while keeping `"order-created"` in JSON, as long as the mapping context knows that alias belongs to the new class. However:

- **Adding `@TypeAlias` after data already exists** does not transform documents still storing the fully qualified class name.
- **Changing the alias itself** (e.g., from `order-created` to `order-created-v2`) is also a data change requiring a compatibility plan.
- **Renaming business fields** (`orderId` to `order_id`) is a separate migration; type aliases do not migrate fields.
- Aliases must be **unique and clear** across the types the mapper distinguishes; two different classes sharing an alias causes ambiguity.

### Safe Migration Roadmap

1. **Audit:** tabulate each `_class` value, the rate of documents missing a type key, JSON shapes, and active clients/workers reading them.
2. **Define the contract:** pick stable aliases and decide whether `event_type` and `schema_version` are needed for inter-service communication.
3. **Roll out compatibility phase:** ensure readers understand both old and new data via mapping context, converters, or batch migration before writing only the new alias.
4. **Controlled data updates:** update discriminators or business fields in batches with exact predicates; watch concurrent writes, CAS, and permissions.
5. **Update queries/indexes:** any SQL++ filtering `_class` must account for actual values present during the transition window.
6. **Reconcile:** run round-trip tests, verify document counts per type, monitor mapping error rates, and preserve rollback capability.

Example query to discover types currently stored in a collection:

~~~sql
SELECT e._class AS storedType, COUNT(1) AS total
FROM `shop`.`audit`.`events` AS e
GROUP BY e._class;
~~~

Aggregation queries may need indexes or scan strategies suited to the dataset. Never run a broad `UPDATE` based solely on assumptions about document types, especially when a collection mixes multiple schemas.

## 9. Documents Missing a Type Discriminator or Having Wrong Metadata

Documents may be written by another Couchbase SDK, SQL++ queries, or bulk imports, so not every JSON payload contains `_class`. Two cases arise:

**(A) Reading with a known concrete type.** When calling a repository for an explicit entity and the JSON has the matching fields, the mapper can construct the target type. However, behavior still depends on converters and configuration; do not assume a missing `_class` is always harmless.

**(B) Reading as a parent type/interface.** Without a type hint and with multiple valid subtypes, the mapper usually lacks enough information to pick a class. You need a business discriminator and converter, or must backfill type hints via migration.

A wrong `_class` value can cause Java to instantiate the wrong type, drop fields, or throw conversion errors. If documents originate outside Spring Data, treat them as **untrusted input to validate**: check kind/schema version, validate required fields, and never let user-supplied payloads dictate arbitrary classes to instantiate.

Scenario table:

| Stored JSON | On Read | Handling Strategy |
| --- | --- | --- |
| `_class` matches registered alias | Instantiates correct entity/subtype | Validate business fields and version |
| `_class` holds old Java class name | May fail to resolve after refactoring | Maintain compatibility or migrate |
| `_class` missing, concrete target type known | May read depending on converter | Test explicitly on your framework version |
| `_class` missing, property typed as interface | Insufficient info to pick subtype | Use type hints, converters, or explicit schema |
| `_class` collides with another class's alias | May instantiate wrong type | Design unique aliases and audit data |
| `_class` valid, `schema_version` old | Mapping may still miss/mismatch fields | Handle payload migration separately |

## 10. One Collection or Multiple Collections?

Couchbase organizes **bucket/scope/collection** to manage data and resources. The type discriminator lives in the JSON body, whereas the collection defines storage space, authorization, and indexing scope.

| Criterion | Multiple Types in **One Collection** | **Separate Collections** per Group |
| --- | --- | --- |
| Unified queries | Easy to query across types in one keyspace | May require `UNION` or multi-collection reads |
| Indexes | May need indexes on `_class` or `event_type`; types share index budget | Indexes tailored to each collection's workload |
| Access control | Shared collection permission boundary; must filter in app layer if needed | Easier to enforce distinct permissions per collection |
| TTL/retention | Must carefully manage per-type differences | Cleaner separation by retention group |
| Traffic distribution | Types share collection resources | Clearer operational isolation and observability per group |
| Schema evolution | Multiple schemas coexist; requires discriminators and compatibility | Per-collection schemas tend to stay more uniform |

For example, append-only **domain events** sharing the same lifecycle and access policies fit well together in `shop.audit.events`. Conversely, customer profiles, payments, and temporary carts typically have different lifecycles, permissions, and retention rules; forcing them all into one collection solely because `_class` exists creates unnecessary friction.

**Do not use a type discriminator in place of authorization.** A SQL++ predicate on `_class` only filters rows within a query; it does not establish collection-level security boundaries.

## 11. Impact of CAS, TTL, Transactions, and Reactive APIs

These operational mechanisms **do not change the meaning of `_class`**:

| Mechanism | Meaning in Multi-Entity Models |
| --- | --- |
| **CAS / `@Version`** | Detects conflicts when the same document is written concurrently; belongs to the document, not the entity type |
| **TTL / expiry** | Documents expire per policy; independent of discriminator and never drops just a nested subtype inside the body |
| **Transactions** | When an operation must commit multiple documents together, use transactions; sharing a collection does not make two documents atomic |
| **SQL++ indexes** | Support filtering by type/fields; must be designed for real workloads |
| **KV** | Reads by key without secondary indexes; still requires the appropriate target class mapping |
| **Reactive API** | Non-blocking I/O; does not infer subtypes or repair missing metadata |

When using `@Version`, the version value corresponds to **Couchbase's CAS**, not `schema_version` in JSON. Also avoid changing `_class` directly on a live entity as a shortcut for a workflow "state transition"; domain kind changes should be modeled with explicit statuses/events and dedicated migration rules if an entity type truly changes.

## 12. Testing Multi-Type Data on Real Couchbase

Because writing/reading discriminators depends on mapping context and framework version, an integration test is far more valuable than testing Java constructors alone.

### Scenarios to Verify

1. **Correct writes:** save `OrderCreatedEvent` and `PaymentCapturedEvent` to the same collection, inspect the JSON body, and verify the `_class` alias.
2. **Correct reads:** read via each respective repository by document key; verify every field and object type.
3. **Wrong-type reads:** attempt to read a Payment document via the Order repository and observe actual behavior so the service layer handles it safely.
4. **Type-filtered queries:** create required indexes, run `_class` and `event_type` queries, inspect results/`EXPLAIN`, and review SQL++ generated by repositories.
5. **Nested polymorphism:** save `Fulfillment` with `HomeDelivery` and `StorePickup`; reload and assert `choice instanceof ...`.
6. **Compatibility:** read legacy documents containing FQCNs, old aliases, missing type keys, or pre-migration `schema_version`s.
7. **Updates:** if using `@Version`, have two writers modify the same document and verify CAS behavior; for append-only events, verify duplicate keys are rejected under insert semantics.
8. **Malformed data:** missing required fields, unknown aliases, incompatible field types, and JSON written by external systems.

An explicit type check:

~~~java
Fulfillment stored = fulfillmentRepository.save(
    new Fulfillment("fulfillment::125",
        new StorePickup("store::hcm01"))
);

Fulfillment loaded = fulfillmentRepository
    .findById("fulfillment::125")
    .orElseThrow();

if (!(loaded.getChoice() instanceof StorePickup)) {
    throw new AssertionError("Incorrect subtype mapping");
}
~~~

This snippet assumes you have declared `FulfillmentRepository extends CouchbaseRepository<Fulfillment, String>` in your project. The test's goal is **reloading from real Couchbase**, not just checking values on the in-memory object before `save`.

### Error Symptoms and Diagnostics

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Class materializes as unexpected type | Duplicate alias, wrong type hint, or unregistered target class | JSON body, `@TypeAlias`, mapping context |
| Repository query omits expected type | Auto-added type discriminator predicate or alias mismatch | Generated SQL++, actual `_class`, indexes |
| Load errors appear after refactoring | Legacy JSON stores old FQCN or changed alias | Distribution of `_class` values, migration plan |
| Reading interface property fails | Missing subtype discriminator or mapping context unaware of subtype | Nested JSON, converter/type alias registration |
| Query returns unwanted mixed types | SQL++ lacks `_class`/`event_type` filter | `WHERE` predicates and projections |
| Changed `schema_version` yet code still fails | Missing payload schema conversion logic | Old/new fields, converters, historical data tests |
| Reading by ID from wrong-type repository | Valid ID but wrong expected entity type | Key prefix, collection, and discriminator |
| Data has `_class` yet REST API drops fields | HTTP serialization differs from persistence mapper | DTOs, Jackson annotations, projections |

## 13. Practice Exercise: Storing Multiple Notification Types in One Collection

A system has collection `shop.communication.notifications`, containing:

- `EmailNotification`: `notificationId`, `recipientEmail`, `subject`.
- `PushNotification`: `notificationId`, `deviceId`, `title`.
- Both have `createdAt`, `status`, and `schemaVersion`.
- An admin screen filters by notification type, status, and timestamp; regular users may only view their own notifications.

**Tasks:**

1. Propose `@TypeAlias` values for both types and a business `channel` field.
2. Sketch the JSON body for each type.
3. Explain how to read by document key and how to query filtered lists.
4. Explain when to split into two collections.

### Reference Solution

Aliases: `email-notification` and `push-notification`. Business `channel` field independent of mapping: `EMAIL` / `PUSH`. Example JSON:

~~~json
{
  "_class": "email-notification",
  "channel": "EMAIL",
  "schema_version": 1,
  "recipient_email": "customer@example.test",
  "subject": "Order confirmation",
  "status": "QUEUED",
  "created_at": "2026-11-25T08:10:00Z"
}
~~~

~~~json
{
  "_class": "push-notification",
  "channel": "PUSH",
  "schema_version": 1,
  "device_id": "device::demo01",
  "title": "Order has been confirmed",
  "status": "QUEUED",
  "created_at": "2026-11-25T08:12:00Z"
}
~~~

Each document has its own key, such as `notification::email::001` or `notification::push::002`. When both key and target class are known, call the repository by ID (KV). The admin screen uses SQL++ filtering on `channel`, `status`, and `created_at` with pagination and indexes designed for the query. **Permission to view notifications** must be enforced at the API/recipient level; type aliases do not create authorization boundaries.

If Email and Push differ sharply in access policies, retention, TTL, or write volume, splitting collections makes sense even though common fields overlap. If unified queries are frequent and policies match, sharing one collection is also reasonable.

### Self-Check Questions

1. **Does `@TypeAlias` create a key for the entity?** No; the key is defined by `@Id`.
2. **Can two entities in the same collection have different field sets?** Yes; Couchbase stores flexible JSON.
3. **Is `_class` a stable business contract for every external consumer?** It should not be treated as one; it is mapper metadata and can vary with configuration or refactoring.
4. **Why keep `schema_version` when `_class` already exists?** Type identifies the kind of entity, while schema version identifies how the data format evolved over time.
5. **Does changing a package automatically update `_class` in legacy documents?** No; use stable aliases and/or migrations.
6. **Does reading by ID require an index on `_class`?** No secondary index is needed for key-based KV operations.
7. **Is reading an interface from JSON lacking a discriminator guaranteed to succeed?** No; a subtype selection mechanism is needed.
8. **Does using a reactive repository automatically determine document types?** No; mapping logic and type hints remain essential.

## 14. Project Adoption Checklist

- [ ] Verify whether entity types truly belong in one collection based on queries, retention, permissions, and write load.
- [ ] Declare `@Document`, `@Id`, and `@Field` from the right packages; consider stable `@TypeAlias` values across types.
- [ ] Standardize unique alias values and ensure the mapping context knows every subtype that may be loaded.
- [ ] Distinguish Spring Data's type hint, business type fields, schema version, and CAS.
- [ ] Establish stable keys and prevent key collisions between entities sharing a collection.
- [ ] Write queries and indexes against actual JSON field names; inspect type filters, auto-generated queries, and `EXPLAIN`.
- [ ] Prepare a strategy for reading legacy documents with FQCNs, old aliases, missing `_class`, or older schema versions.
- [ ] Run round-trip tests for every entity and nested polymorphic type against real Couchbase data.
- [ ] Never rely on `_class` as a security boundary or immutable integration protocol.
- [ ] Evaluate CAS, TTL, transactions, and reactive APIs based on workload rather than entity type alone.

## Official References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): type information, `@Document`, field mapping, and entity instantiation.
- [Spring Data Commons — Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): mapping metadata, constructors, and `@TypeAlias` for polymorphic data.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV access by key and repository-based queries.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): `@Scope`, `@Collection`, and entity storage targets.
- [Couchbase — The Couchbase Data Model](https://docs.couchbase.com/server/current/learn/data/document-data-model.html): JSON documents, bucket/scope/collection, and flexible data shapes.
- [Couchbase — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): creating SQL++ indexes on type keys and attributes.
